module;

#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>

#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <span>
#include <string_view>

export module BBXY.SimTurbo.TimelineEngine;

import BBXY.SimTurbo.CPythonAbi;

export namespace BBXY::SimTurbo
{
/**
 * @brief Windows 高精度单调硬件时钟（基于 QueryPerformanceCounter，亚微秒级零分配）。
 */
class MonotonicClock final
{
public:
    /** @brief 获取当前单调毫秒时间戳（相对进程首次初始化时刻）。 */
    [[nodiscard]] static auto NowMs() noexcept -> double
    {
        static const auto state { InitClock() };
        LARGE_INTEGER counter {};
        QueryPerformanceCounter(&counter);
        return static_cast<double>(counter.QuadPart - state.origin) * state.invFreqMs;
    }

private:
    /** @brief 基准原点与换算系数。 */
    struct ClockState
    {
        std::int64_t origin {};
        double invFreqMs { 1.0 };
    };

    /** @brief 一次性初始化 QPC 频率与起点。 */
    [[nodiscard]] static auto InitClock() noexcept -> ClockState
    {
        LARGE_INTEGER freq {};
        LARGE_INTEGER now {};
        QueryPerformanceFrequency(&freq);
        QueryPerformanceCounter(&now);
        const auto denom { freq.QuadPart > 0 ? static_cast<double>(freq.QuadPart) : 1000.0 };
        return ClockState { now.QuadPart, 1000.0 / denom };
    }
};

/**
 * @brief 自适应节拍控制器遥测快照。
 */
struct PacingStats
{
    /** @brief 累计调度帧数。 */
    std::uint64_t totalTicks {};
    /** @brief 未在单次时间片内排空队列的帧数。 */
    std::uint64_t unfinishedTicks {};
    /** @brief 命中玩家指令 VIP 爆发窗的帧数。 */
    std::uint64_t playerBurstTicks {};
    /** @brief 触发防饿死排空脉冲的次数。 */
    std::uint64_t antiStarvePulses {};
    /** @brief 当前指数加权平均模拟帧耗时（毫秒）。 */
    double ewmaTickMs { 8.0 };
    /** @brief 最近一次实际模拟耗时（毫秒）。 */
    double lastTickMs {};
    /** @brief 最近一次下发的动态时间片预算（毫秒）。 */
    double lastBudgetMs { 22.0 };
    /** @brief 观测到的单帧峰值耗时（毫秒）。 */
    double peakTickMs {};
    /** @brief 当前连续未完成帧数。 */
    std::uint32_t unfinishedStreak {};
};

/**
 * @brief 原创 C++23 闭环自适应时间片节拍器（NativePacingController）。
 * @details 结合实时 QPC 耗时 EWMA、当前游戏倍速、玩家点击 1.5s VIP 爆发窗与防饿死脉冲，
 *          动态计算 TimeService.update 传给 sim_timeline.simulate 的 max_time_ms 预算。
 */
class NativePacingController final
{
public:
    /** @brief 获取进程全局单例。 */
    [[nodiscard]] static auto Instance() noexcept -> NativePacingController&
    {
        static NativePacingController inst {};
        return inst;
    }

    /**
     * @brief 通知玩家下达了主动指令，开启 VIP 响应爆发窗（若当前处于暂停状态则延迟至恢复播放首帧生效）。
     * @param durationMs 爆发窗持续时长（毫秒，默认 1500ms，上限 4000ms）。
     */
    auto NotifyPlayerBurst(double durationMs = 1500.0) noexcept -> void
    {
        const auto safeDuration { std::isfinite(durationMs) ? durationMs : 1500.0 };
        const auto clamped { std::clamp(safeDuration, 200.0, 4000.0) };
        if (isPaused_)
        {
            if (clamped > pendingBurstMs_)
                pendingBurstMs_ = clamped;
            return;
        }
        const auto nowMs { MonotonicClock::NowMs() };
        const auto targetUntil { nowMs + clamped };
        if (targetUntil > burstUntilMs_)
            burstUntilMs_ = targetUntil;
    }

    /**
     * @brief 计算本帧最优模拟时间片预算（毫秒）。
     * @param clockSpeed 当前游戏倍速枚举值（0=暂停，1=1x，2=2x，3=3x，>=4=超速）。
     * @param heapSize 当前 sim_timeline 堆中待执行元素数。
     * @param baseMs EA 默认时间片毫秒数（通常为 33.0）。
     * @returns 建议传给 sim_timeline.simulate(..., max_time_ms=...) 的预算毫秒数。
     */
    [[nodiscard]] auto ComputeBudgetMs(int clockSpeed, std::size_t heapSize, double baseMs = 33.0) noexcept -> double
    {
        const auto safeBase { (std::isfinite(baseMs) && baseMs > 4.0) ? baseMs : 33.0 };
        if (clockSpeed <= 0)
        {
            isPaused_ = true;
            const auto pausedBudget { std::clamp(safeBase, 16.0, 33.0) };
            stats_.lastBudgetMs = pausedBudget;
            return pausedBudget;
        }

        const auto nowMs { MonotonicClock::NowMs() };
        if (isPaused_)
            isPaused_ = false;
        if (pendingBurstMs_ > 0.0)
        {
            const auto targetUntil { nowMs + pendingBurstMs_ };
            if (targetUntil > burstUntilMs_)
                burstUntilMs_ = targetUntil;
            pendingBurstMs_ = 0.0;
        }
        const auto inPlayerBurst { nowMs < burstUntilMs_ };

        // 按倍速选定稳态 [minMs, nominalMs, maxMs] 区间
        double minMs { 14.0 };
        double nominalMs { 22.0 };
        double maxMs { 32.0 };
        if (clockSpeed == 2)
        {
            minMs = 18.0;
            nominalMs = 28.0;
            maxMs = 38.0;
        }
        else if (clockSpeed == 3)
        {
            minMs = 24.0;
            nominalMs = 35.0;
            maxMs = 46.0;
        }
        else if (clockSpeed >= 4)
        {
            minMs = 30.0;
            nominalMs = 42.0;
            maxMs = 55.0;
        }

        double budget { nominalMs };
        if (inPlayerBurst)
        {
            // 玩家刚点击菜单发出指令：VIP 预算随倍速单调非降，且上限高于当前倍速 maxMs（绝不压低 3x/4x）
            ++stats_.playerBurstTicks;
            const auto vipCap { std::max(52.0, maxMs + 4.0) };
            budget = std::max(nominalMs + 14.0, 42.0);
            if (heapSize > 250)
                budget = std::min(budget + 4.0, vipCap);
            if (stats_.ewmaTickMs > 38.0)
                budget = std::max(36.0, budget - (stats_.ewmaTickMs - 38.0) * 0.25);
            budget = std::clamp(budget, 34.0, vipCap);
        }
        else if (stats_.unfinishedStreak >= 6 && (stats_.unfinishedStreak % 6) == 0)
        {
            // 防饿死周期脉冲：始终高于当前倍速稳态上限 maxMs（+6ms，封顶 60ms），防止高倍速下反被压低
            ++stats_.antiStarvePulses;
            budget = std::min(maxMs + 6.0, 60.0);
        }
        else
        {
            // 队列积压前馈增益
            if (heapSize > 160)
                budget += std::min(4.0, static_cast<double>(heapSize - 160) * 0.02);
            if (stats_.unfinishedStreak > 0)
                budget += 2.5 * static_cast<double>(std::min<std::uint32_t>(stats_.unfinishedStreak, 4));

            // 闭环卡顿阻尼：当 EWMA 帧耗持续超出目标时平滑收敛预算，保住渲染帧率与视角流畅度
            if (stats_.ewmaTickMs > nominalMs * 1.15)
                budget -= (stats_.ewmaTickMs - nominalMs) * 0.35;

            budget = std::clamp(budget, minMs, maxMs);
        }

        stats_.lastBudgetMs = budget;
        return budget;
    }

    /**
     * @brief 反馈本帧 sim_timeline.simulate 的真实硬件执行耗时与完成状态。
     * @param elapsedMs 本次 simulate 实际墙钟耗时（毫秒）。
     * @param finished simulate 是否返回 True（所有到期事件已排空）。
     * @param clockSpeed 当前倍速（<= 0 表示暂停，暂停帧不洗零 EWMA 也不重置活跃连击）。
     */
    auto RecordTickResult(double elapsedMs, bool finished, int clockSpeed = 1) noexcept -> void
    {
        if (clockSpeed <= 0)
        {
            isPaused_ = true;
            return;
        }
        if (isPaused_)
        {
            isPaused_ = false;
            if (pendingBurstMs_ > 0.0)
            {
                const auto targetUntil { MonotonicClock::NowMs() + pendingBurstMs_ };
                if (targetUntil > burstUntilMs_)
                    burstUntilMs_ = targetUntil;
                pendingBurstMs_ = 0.0;
            }
        }

        const auto safeMs { (std::isfinite(elapsedMs) && elapsedMs >= 0.0) ? std::min(elapsedMs, 5000.0) : 0.0 };
        ++stats_.totalTicks;
        stats_.lastTickMs = safeMs;
        if (safeMs > stats_.peakTickMs)
            stats_.peakTickMs = safeMs;

        // 非对称 EWMA：尖刺快速感知（alpha=0.22），回落平滑释放（alpha=0.12）
        const auto cappedSample { std::min(safeMs, 200.0) };
        const auto alpha { cappedSample > stats_.ewmaTickMs ? 0.22 : 0.12 };
        stats_.ewmaTickMs = stats_.ewmaTickMs * (1.0 - alpha) + cappedSample * alpha;

        if (finished)
        {
            stats_.unfinishedStreak = 0;
        }
        else
        {
            ++stats_.unfinishedTicks;
            ++stats_.unfinishedStreak;
        }
    }

    /** @brief 获取当前只读遥测快照。 */
    [[nodiscard]] auto GetStats() const noexcept -> PacingStats
    {
        return stats_;
    }

    /** @brief 重置控制器状态（切图或关闭模块时调用）。 */
    auto Reset() noexcept -> void
    {
        stats_ = PacingStats {};
        burstUntilMs_ = 0.0;
        pendingBurstMs_ = 0.0;
        isPaused_ = false;
    }

private:
    PacingStats stats_ {};
    double burstUntilMs_ {};
    double pendingBurstMs_ {};
    bool isPaused_ {};
};

/**
 * @brief 确定性死锁卫士的判定结果码。
 */
enum class WatchdogVerdict : int
{
    Ok = 0,
    InterveneLivelock = 1,
    InterveneStallMs = 2
};

/**
 * @brief 按 RFC 3629 前向校验 UTF-8 码点并安全截断拷贝到定长缓冲。
 * @details 完整校验首字节、续字节、overlong、UTF-16 surrogate 与超 U+10FFFF 边界，
 *          遇到缓冲区边界或任意非法字节立即干净截停，确保输出 100% 合法 UTF-8。
 * @param src 源 UTF-8 视图。
 * @param dst 目标以 '\0' 结尾的字符缓冲。
 */
inline auto CopyUtf8Safe(std::string_view src, std::span<char> dst) noexcept -> void
{
    if (dst.empty())
        return;
    const auto limit { std::min(src.size(), dst.size() - 1) };
    const auto isCont { [](unsigned char b) noexcept -> bool { return (b & 0xC0U) == 0x80U; } };

    std::size_t pos {};
    while (pos < limit)
    {
        const auto b0 { static_cast<unsigned char>(src[pos]) };
        if (b0 <= 0x7FU)
        {
            ++pos;
            continue;
        }
        if (b0 >= 0xC2U && b0 <= 0xDFU)
        {
            if (pos + 1 >= limit || !isCont(static_cast<unsigned char>(src[pos + 1])))
                break;
            pos += 2;
            continue;
        }
        if (b0 >= 0xE0U && b0 <= 0xEFU)
        {
            if (pos + 2 >= limit)
                break;
            const auto b1 { static_cast<unsigned char>(src[pos + 1]) };
            const auto b2 { static_cast<unsigned char>(src[pos + 2]) };
            const auto validB1 {
                (b0 == 0xE0U) ? (b1 >= 0xA0U && b1 <= 0xBFU)
                    : ((b0 == 0xEDU) ? (b1 >= 0x80U && b1 <= 0x9FU) : isCont(b1))
            };
            if (!validB1 || !isCont(b2))
                break;
            pos += 3;
            continue;
        }
        if (b0 >= 0xF0U && b0 <= 0xF4U)
        {
            if (pos + 3 >= limit)
                break;
            const auto b1 { static_cast<unsigned char>(src[pos + 1]) };
            const auto b2 { static_cast<unsigned char>(src[pos + 2]) };
            const auto b3 { static_cast<unsigned char>(src[pos + 3]) };
            const auto validB1 {
                (b0 == 0xF0U) ? (b1 >= 0x90U && b1 <= 0xBFU)
                    : ((b0 == 0xF4U) ? (b1 >= 0x80U && b1 <= 0x8FU) : isCont(b1))
            };
            if (!validB1 || !isCont(b2) || !isCont(b3))
                break;
            pos += 4;
            continue;
        }
        break;
    }

    for (std::size_t i {}; i < pos; ++i)
        dst[i] = src[i];
    dst[pos] = '\0';
}

/**
 * @brief 单条熔断肇事元素诊断记录（定长零堆分配，UTF-8 安全，供 simturbo.diag 溯源坏 Mod）。
 */
struct CulpritRecord
{
    /** @brief 触发原因（1=LIVELOCK，2=STALL_MS）。 */
    int reasonCode {};
    /** @brief 肇事元素类名（UTF-8 定长缓冲）。 */
    std::array<char, 129> elemType {};
    /** @brief 肇事元素所属模块名（UTF-8 定长缓冲）。 */
    std::array<char, 161> modName {};
    /** @brief 附加描述（UTF-8 定长缓冲，如交互/生成器名）。 */
    std::array<char, 201> detail {};
    /** @brief 连续零推进帧数。 */
    std::uint32_t stuckTicks {};
    /** @brief 累计阻塞墙钟毫秒数。 */
    double stuckMs {};
    /** @brief 熔断发生时的单调毫秒时间戳。 */
    double timestampMs {};
};

/**
 * @brief 确定性零时间推进活锁卫士（DeterministicWatchdog）。
 * @details 按 (timelineId, headHandleId, simNowTicks) 追踪时间轴推进不变量：
 *          只有当同一队首句柄在同一游戏时刻 sim_now 下连续未完成 >= 40 ticks，
 *          或连续未完成 >= 3 ticks 且累计耗时 >= 2500ms 时，才判定为确定性活锁并允许安全 hard_stop。
 */
class DeterministicWatchdog final
{
public:
    /** @brief 连续同句柄同模拟时刻触发 LIVELOCK 的帧数阈值。 */
    static constexpr std::uint32_t livelockTickThreshold { 40 };
    /** @brief 连续同句柄同模拟时刻触发 STALL_MS 的最低帧数阈值。 */
    static constexpr std::uint32_t stallMinTicks { 3 };
    /** @brief 触发 STALL_MS 的累计耗时阈值（毫秒）。 */
    static constexpr double stallMsThreshold { 2500.0 };
    /** @brief 同时追踪的时间轴槽位数上限。 */
    static constexpr std::size_t maxTimelineSlots { 16 };
    /** @brief 环形肇事诊断记录容量。 */
    static constexpr std::size_t culpritRingCap { 16 };

    /** @brief 获取进程全局单例。 */
    [[nodiscard]] static auto Instance() noexcept -> DeterministicWatchdog&
    {
        static DeterministicWatchdog inst {};
        return inst;
    }

    /**
     * @brief 评估一次 Timeline.simulate 的推进健康度。
     * @param timelineId 时间轴唯一标识（如 id(timeline)）。
     * @param finished 本次 simulate 是否返回 True。
     * @param headHandleId 队首句柄标识（finished 为真或堆空时传 0）。
     * @param simNowTicks 当前时间轴模拟时刻绝对刻度（sim_now.absolute_ticks()）。
     * @param tickElapsedMs 本次 simulate 消耗的墙钟毫秒数。
     * @param outStuckTicks 输出当前连续卡死帧数（触发干预时保留熔断前峰值）。
     * @param outStuckMs 输出当前累计卡死耗时（触发干预时保留熔断前峰值）。
     * @returns WatchdogVerdict（Ok / InterveneLivelock / InterveneStallMs）。
     */
    [[nodiscard]] auto EvaluateTick(
        std::uint64_t timelineId,
        bool finished,
        std::uint64_t headHandleId,
        std::int64_t simNowTicks,
        double tickElapsedMs,
        std::uint32_t& outStuckTicks,
        double& outStuckMs
    ) noexcept -> WatchdogVerdict
    {
        ++evalTicks_;
        // 已完成或无到期存活队首时立刻归还已有槽位、绝不为短命子时间轴（get_sub_timeline）新占槽，
        // 彻底杜绝短命子时间轴 LRU 挤占并致盲主 sim_timeline 活锁监控
        if (finished || headHandleId == 0)
        {
            for (auto& s : slots_)
            {
                if (s.active && s.timelineId == timelineId)
                {
                    s = {};
                    break;
                }
            }
            outStuckTicks = 0;
            outStuckMs = 0.0;
            return WatchdogVerdict::Ok;
        }

        const auto nowMs { MonotonicClock::NowMs() };
        auto& slot { FindOrAllocSlot(timelineId, nowMs) };
        slot.lastSeenWallMs = nowMs;

        // 单帧最高按 1000ms 计入累计卡顿耗时，杜绝 Alt-Tab/系统挂起单次尖刺直接跨过 2500ms 阈值误杀正常协程
        const auto safeMs { (std::isfinite(tickElapsedMs) && tickElapsedMs >= 0.0) ? std::min(tickElapsedMs, 1000.0) : 0.0 };
        if (slot.lastHandleId == headHandleId && slot.lastSimNowTicks == simNowTicks)
        {
            ++slot.stuckTicks;
            slot.cumulativeStuckMs += safeMs;
        }
        else
        {
            // 队首句柄已变化或 sim_now 已向前推进：说明系统正在前进，绝不误杀！
            slot.lastHandleId = headHandleId;
            slot.lastSimNowTicks = simNowTicks;
            slot.stuckTicks = 1;
            slot.cumulativeStuckMs = safeMs;
        }

        outStuckTicks = slot.stuckTicks;
        outStuckMs = slot.cumulativeStuckMs;

        if (slot.stuckTicks >= livelockTickThreshold)
        {
            ++interventionsTotal_;
            ++interventionsLivelock_;
            slot = {};
            return WatchdogVerdict::InterveneLivelock;
        }

        if (slot.stuckTicks >= stallMinTicks && slot.cumulativeStuckMs >= stallMsThreshold)
        {
            ++interventionsTotal_;
            ++interventionsStallMs_;
            slot = {};
            return WatchdogVerdict::InterveneStallMs;
        }

        return WatchdogVerdict::Ok;
    }

    /**
     * @brief 将一次已触发的熔断事件写入环形诊断缓冲区（供 simturbo.diag 查错）。
     */
    auto RecordCulprit(
        int reasonCode,
        std::string_view elemType,
        std::string_view modName,
        std::string_view detail,
        std::uint32_t stuckTicks,
        double stuckMs
    ) noexcept -> void
    {
        auto& rec { ring_[ringHead_] };
        rec.reasonCode = reasonCode;
        CopyUtf8Safe(elemType, rec.elemType);
        CopyUtf8Safe(modName, rec.modName);
        CopyUtf8Safe(detail, rec.detail);
        rec.stuckTicks = stuckTicks;
        rec.stuckMs = (std::isfinite(stuckMs) && stuckMs >= 0.0) ? stuckMs : 0.0;
        rec.timestampMs = MonotonicClock::NowMs();

        ringHead_ = (ringHead_ + 1) % culpritRingCap;
        if (ringCount_ < culpritRingCap)
            ++ringCount_;
    }

    /**
     * @brief 构造返回给 Python 的完整诊断元组 (evalTicks, total, livelock, stallMs, recentList)。
     */
    [[nodiscard]] auto BuildDiagnosticsPy() const noexcept -> PyObjectPtr
    {
        const auto nowMs { MonotonicClock::NowMs() };
        auto listRef { PyRef::Adopt(PyList_New(0)) };
        if (!listRef)
            return nullptr;

        const auto oldestIdx { (ringCount_ == culpritRingCap) ? ringHead_ : 0 };
        for (std::size_t i {}; i < ringCount_; ++i)
        {
            // 按时间倒序输出（最新的事故排最前）
            const auto idx { (oldestIdx + (ringCount_ - 1 - i)) % culpritRingCap };
            const auto& r { ring_[idx] };
            const auto reasonStr {
                r.reasonCode == static_cast<int>(WatchdogVerdict::InterveneLivelock)
                    ? "LIVELOCK"
                    : (r.reasonCode == static_cast<int>(WatchdogVerdict::InterveneStallMs) ? "STALL_MS" : "UNKNOWN")
            };
            const auto ageSec { std::max(0.0, (nowMs - r.timestampMs) / 1000.0) };
            auto itemRef {
                PyRef::Adopt(Py_BuildValue(
                    "(ssssKdd)",
                    reasonStr,
                    r.elemType.data(),
                    r.modName.data(),
                    r.detail.data(),
                    static_cast<unsigned long long>(r.stuckTicks),
                    r.stuckMs,
                    ageSec
                ))
            };
            if (!itemRef)
                return nullptr;
            if (PyList_Append(listRef.Get(), itemRef.Get()) != 0)
                return nullptr;
        }

        auto outRef {
            PyRef::Adopt(Py_BuildValue(
                "(KKKKO)",
                static_cast<unsigned long long>(evalTicks_),
                static_cast<unsigned long long>(interventionsTotal_),
                static_cast<unsigned long long>(interventionsLivelock_),
                static_cast<unsigned long long>(interventionsStallMs_),
                listRef.Get()
            ))
        };
        return outRef.Release();
    }

    /** @brief 重置全部追踪槽位与统计（切图或关闭模块时调用）。 */
    auto ResetAll() noexcept -> void
    {
        slots_ = {};
        evalTicks_ = 0;
        interventionsTotal_ = 0;
        interventionsLivelock_ = 0;
        interventionsStallMs_ = 0;
        ringHead_ = 0;
        ringCount_ = 0;
    }

private:
    /** @brief 单个时间轴的零推进追踪状态槽。 */
    struct TimelineSlot
    {
        std::uint64_t timelineId {};
        std::uint64_t lastHandleId {};
        std::int64_t lastSimNowTicks {};
        std::uint32_t stuckTicks {};
        double cumulativeStuckMs {};
        double lastSeenWallMs {};
        bool active {};
    };

    /** @brief 查找或复用最久未活跃的槽位。 */
    [[nodiscard]] auto FindOrAllocSlot(std::uint64_t timelineId, double nowMs) noexcept -> TimelineSlot&
    {
        std::size_t emptyIdx { maxTimelineSlots };
        std::size_t oldestIdx { 0 };
        double oldestMs { 1e30 };

        for (std::size_t i {}; i < maxTimelineSlots; ++i)
        {
            if (slots_[i].active && slots_[i].timelineId == timelineId)
                return slots_[i];
            if (!slots_[i].active && emptyIdx == maxTimelineSlots)
                emptyIdx = i;
            if (slots_[i].active && slots_[i].lastSeenWallMs < oldestMs)
            {
                oldestMs = slots_[i].lastSeenWallMs;
                oldestIdx = i;
            }
        }

        const auto chosen { emptyIdx < maxTimelineSlots ? emptyIdx : oldestIdx };
        slots_[chosen] = TimelineSlot { timelineId, 0, 0, 0, 0.0, nowMs, true };
        return slots_[chosen];
    }

    std::array<TimelineSlot, maxTimelineSlots> slots_ {};
    std::array<CulpritRecord, culpritRingCap> ring_ {};
    std::size_t ringHead_ {};
    std::size_t ringCount_ {};
    std::uint64_t evalTicks_ {};
    std::uint64_t interventionsTotal_ {};
    std::uint64_t interventionsLivelock_ {};
    std::uint64_t interventionsStallMs_ {};
};
}
