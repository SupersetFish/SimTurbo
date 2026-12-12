module;

#include <immintrin.h>
#include <malloc.h>

#include <algorithm>
#include <bit>
#include <cmath>
#include <concepts>
#include <cstddef>
#include <cstdint>
#include <exception>
#include <limits>
#include <memory>
#include <new>
#include <span>
#include <thread>
#include <utility>
#include <vector>

export module BBXY.SimTurbo.SpatialKernel;

export namespace BBXY::SimTurbo
{
/**
 * @brief 约束浮点标量类型的概念。
 * @tparam T 待检查类型。
 */
template <typename T>
concept FloatingScalar = std::floating_point<T>;

/**
 * @brief 约束 2D 平方距离比较策略的概念。
 * @tparam TComparator 比较器类型。
 * @tparam TItem 待比较元素类型。
 */
template <typename TComparator, typename TItem>
concept DistanceComparator =
    requires(const TComparator& comp, const TItem& lhs, const TItem& rhs)
    {
        { comp(lhs, rhs) } -> std::convertible_to<bool>;
    };

/**
 * @brief 32 字节（AVX2 缓存行友好）对齐释放器，匹配 _aligned_malloc。
 * @tparam T 元素类型。
 */
template <typename T>
struct AlignedDeleter
{
    /**
     * @brief 释放对齐内存块。
     * @param ptr 指向数组首元素的指针。
     */
    auto operator()(std::add_pointer_t<T> ptr) const noexcept -> void
    {
        if (ptr != nullptr)
            _aligned_free(ptr);
    }
};

/**
 * @brief 32 字节对齐的连续 SoA 缓冲区（独占 RAII 所有权，零初始化浪费）。
 * @tparam T 平凡可复制的数值类型。
 */
template <typename T>
    requires std::is_trivially_copyable_v<T>
class AlignedBuffer final
{
public:
    /** @brief 默认构造空缓冲。 */
    constexpr AlignedBuffer() noexcept = default;

    /**
     * @brief 分配指定元素数量的 32 字节对齐内存。
     * @param elementCount 元素个数。
     */
    explicit AlignedBuffer(std::size_t elementCount)
    {
        if (!EnsureCapacity(elementCount))
            throw std::bad_alloc {};
    }

    /**
     * @brief 确保缓冲容量不少于 elementCount；容量已足够时零分配原地复用。
     * @param elementCount 所需元素个数。
     * @returns 分配或复用成功返回 true，OOM 返回 false。
     */
    [[nodiscard]] auto EnsureCapacity(std::size_t elementCount) noexcept -> bool
    {
        if (elementCount <= capacity)
        {
            count = elementCount;
            return true;
        }
        constexpr auto maxPowerOfTwo { std::size_t { 1 } << (sizeof(std::size_t) * 8 - 1) };
        constexpr auto maxElements { std::numeric_limits<std::size_t>::max() / sizeof(T) };
        if (elementCount > maxPowerOfTwo || elementCount > maxElements)
            return false;
        const auto newCap { std::bit_ceil(std::max<std::size_t>(elementCount, 64)) };
        if (newCap > maxElements)
            return false;
        const auto bytes { newCap * sizeof(T) };
        auto* raw { static_cast<std::add_pointer_t<T>>(_aligned_malloc(bytes, alignmentBytes)) };
        if (raw == nullptr)
            return false;
        storage.reset(raw);
        capacity = newCap;
        count = elementCount;
        return true;
    }

    /**
     * @brief 获取可写数据首指针。
     * @returns 指向连续内存的指针。
     */
    [[nodiscard]] auto Data() noexcept -> std::add_pointer_t<T>
    {
        return storage.get();
    }

    /**
     * @brief 获取只读数据首指针。
     * @returns 指向只读连续内存的指针。
     */
    [[nodiscard]] auto Data() const noexcept -> std::add_pointer_t<const T>
    {
        return storage.get();
    }

    /**
     * @brief 获取元素数量。
     * @returns 元素个数。
     */
    [[nodiscard]] constexpr auto Size() const noexcept -> std::size_t
    {
        return count;
    }

    /**
     * @brief 以 std::span 视图暴露连续区间。
     * @returns 对应只读 span。
     */
    [[nodiscard]] auto Span() const noexcept -> std::span<const T>
    {
        return { storage.get(), count };
    }

private:
    /** @brief AVX2 要求的 32 字节对齐常量。 */
    static constexpr std::size_t alignmentBytes { 32 };
    /** @brief 独占对齐内存智能指针。 */
    std::unique_ptr<T[], AlignedDeleter<T>> storage {};
    /** @brief 当前有效元素数。 */
    std::size_t count {};
    /** @brief 已分配最大元素容量。 */
    std::size_t capacity {};
};

/**
 * @brief 广播源属性位标志（紧凑打包，便于缓存预取）。
 */
enum class BroadcasterFlags : std::uint8_t
{
    /** @brief 无标志。 */
    None = 0x00,
    /** @brief 允许作用于 Sim。 */
    AllowSims = 0x01,
    /** @brief 允许作用于普通物体。 */
    AllowObjects = 0x02,
    /** @brief 拥有有限 2D 包围圆边界（可进行 AVX2 超距短路）。 */
    HasBounds = 0x04
};

/**
 * @brief 检查广播源标志位是否置位。
 * @param mask 标志掩码。
 * @param bit 待测标志位。
 * @returns 置位返回 true。
 */
[[nodiscard]] constexpr auto HasFlag(std::uint8_t mask, BroadcasterFlags bit) noexcept -> bool
{
    return (mask & static_cast<std::uint8_t>(bit)) != 0;
}

/**
 * @brief 命中的 (物体索引, 广播源索引) 配对。
 */
struct BroadcasterHitPair
{
    /** @brief 目标物体在输入数组中的下标。 */
    std::uint32_t objIndex {};
    /** @brief 广播源在输入数组中的下标。 */
    std::uint32_t bcIndex {};
};

/**
 * @brief 广播空间批量筛查输出汇总。
 */
struct BroadcasterFilterResult
{
    /** @brief 通过类型与包围圆筛选的候选配对列表。 */
    std::vector<BroadcasterHitPair> hits {};
    /** @brief 被 2D 包围圆短路跳过的无效配对总数。 */
    std::uint64_t skippedPairs {};
};

/**
 * @brief 广播空间批量筛查的只读 SoA 输入视图。
 */
struct BroadcasterBatchView
{
    /** @brief 物体 X 坐标数组。 */
    std::span<const double> objX {};
    /** @brief 物体 Z 坐标数组（Sims 4 水平平面为 XZ）。 */
    std::span<const double> objZ {};
    /** @brief 物体是否为 Sim（1=Sim, 0=Object）。 */
    std::span<const std::uint8_t> objIsSim {};
    /** @brief 广播源中心 X 坐标数组。 */
    std::span<const double> bcX {};
    /** @brief 广播源中心 Z 坐标数组。 */
    std::span<const double> bcZ {};
    /** @brief 广播源带安全余量的半径平方数组。 */
    std::span<const double> bcRadSq {};
    /** @brief 广播源位标志数组（见 BroadcasterFlags）。 */
    std::span<const std::uint8_t> bcFlags {};
};

/**
 * @brief 利用 AVX2 SIMD 指令对指定物体区间执行广播源批量空间短路筛选。
 * @param view 只读 SoA 输入视图。
 * @param startObj 起始物体下标（含）。
 * @param endObj 结束物体下标（不含）。
 * @param outHits 追加命中对的输出向量。
 * @returns 本区间内被超距短路跳过的配对数。
 */
[[nodiscard]] auto FilterBroadcasterRangeAvx2(
    const BroadcasterBatchView& view,
    std::size_t startObj,
    std::size_t endObj,
    std::vector<BroadcasterHitPair>& outHits
) -> std::uint64_t
{
    const auto bcCount { view.bcFlags.size() };
    const auto* objXPtr { view.objX.data() };
    const auto* objZPtr { view.objZ.data() };
    const auto* objSimPtr { view.objIsSim.data() };

    std::uint64_t skipped {};
    const auto rangeSize { endObj - startObj };
    std::size_t simCount {};
    auto countedSims { false };

    // 按广播源外层扫描以充分利用寄存器驻留 (bcX, bcZ, bcRadSq) 并对物体数组做 4 路 AVX2 连续读取
    for (std::size_t b {}; b < bcCount; ++b)
    {
        const auto flags { view.bcFlags[b] };
        const auto allowSims { HasFlag(flags, BroadcasterFlags::AllowSims) };
        const auto allowObjs { HasFlag(flags, BroadcasterFlags::AllowObjects) };
        if (!allowSims && !allowObjs)
            continue;

        const auto bcIdx { static_cast<std::uint32_t>(b) };
        const auto hasBounds { HasFlag(flags, BroadcasterFlags::HasBounds) };
        const auto bothAllowed { allowSims && allowObjs };

        if (!hasBounds)
        {
            for (auto i { startObj }; i < endObj; ++i)
            {
                const auto isSim { objSimPtr[i] != 0 };
                if (bothAllowed || (isSim ? allowSims : allowObjs))
                    outHits.push_back({ static_cast<std::uint32_t>(i), bcIdx });
            }
            continue;
        }

        // 跳过数 = 可参与配对的物体数 - 实际命中数。每片至多统计一次类型，
        // 整组超距时不再对每个广播源重复访问四个物体的类别标记。
        if (!bothAllowed && !countedSims)
        {
            simCount = static_cast<std::size_t>(std::count_if(objSimPtr + startObj, objSimPtr + endObj,
                [](auto flag) { return flag != 0; }));
            countedSims = true;
        }
        const auto eligible { bothAllowed ? rangeSize : (allowSims ? simCount : rangeSize - simCount) };
        if (eligible == 0)
            continue;
        const auto hitStart { outHits.size() };

        const auto cx { view.bcX[b] };
        const auto cz { view.bcZ[b] };
        const auto rSq { view.bcRadSq[b] };

        const auto vCx { _mm256_set1_pd(cx) };
        const auto vCz { _mm256_set1_pd(cz) };
        const auto vRSq { _mm256_set1_pd(rSq) };

        auto i { startObj };
        const auto vecEnd { startObj + ((endObj - startObj) & ~std::size_t { 3 }) };

        for (; i < vecEnd; i += 4)
        {
            const auto vOx { _mm256_loadu_pd(objXPtr + i) };
            const auto vOz { _mm256_loadu_pd(objZPtr + i) };
            const auto vDx { _mm256_sub_pd(vOx, vCx) };
            const auto vDz { _mm256_sub_pd(vOz, vCz) };
            const auto vDistSq { _mm256_add_pd(_mm256_mul_pd(vDx, vDx), _mm256_mul_pd(vDz, vDz)) };
            // 使用 _CMP_NGT_UQ (!(distSq > rSq))：对 NaN 保守放行，与 Python `if dist_sq > r_sq: continue` 100% 等价
            const auto vMask { _mm256_cmp_pd(vDistSq, vRSq, _CMP_NGT_UQ) };
            const auto hitBits { static_cast<unsigned int>(_mm256_movemask_pd(vMask)) };

            for (auto bits { hitBits }; bits != 0; bits &= bits - 1)
            {
                const auto idx { i + static_cast<std::size_t>(std::countr_zero(bits)) };
                if (bothAllowed || (objSimPtr[idx] != 0 ? allowSims : allowObjs))
                    outHits.push_back({ static_cast<std::uint32_t>(idx), bcIdx });
            }
        }

        // 标量尾处理（剩余 0~3 个物体）
        for (; i < endObj; ++i)
        {
            const auto isSim { objSimPtr[i] != 0 };
            if (!bothAllowed && !(isSim ? allowSims : allowObjs))
                continue;
            const auto dx { objXPtr[i] - cx };
            const auto dz { objZPtr[i] - cz };
            if (!((dx * dx + dz * dz) > rSq))
                outHits.push_back({ static_cast<std::uint32_t>(i), bcIdx });
        }
        skipped += eligible - (outHits.size() - hitStart);
    }

    return skipped;
}

/**
 * @brief 恢复原版按物体、再按广播源的副作用顺序。分片内部按广播源扫描，
 *        每个物体只属于一个分片，因此按物体稳定分组即可。
 */
inline auto GroupHitsByObject(std::vector<BroadcasterHitPair>& hits, std::size_t objectCount, std::size_t broadcasterCount) -> void
{
    if (std::is_sorted(hits.begin(), hits.end(), [](const auto& a, const auto& b) { return a.objIndex < b.objIndex; }))
        return;

    // 全部命中时已知完整笛卡尔积，原位生成目标顺序，不再分配等长缓冲区。
    const auto sourceCount { hits.size() / objectCount };
    if (hits.size() % objectCount == 0 && sourceCount == broadcasterCount)
    {
        auto entry { hits.begin() };
        for (std::size_t obj {}; obj < objectCount; ++obj)
            for (std::size_t source {}; source < sourceCount; ++source)
                *entry++ = { static_cast<std::uint32_t>(obj), static_cast<std::uint32_t>(source) };
        return;
    }

    std::vector<std::size_t> endOffsets(objectCount);
    for (const auto& hit : hits)
        ++endOffsets[hit.objIndex];
    for (std::size_t i { 1 }; i < objectCount; ++i)
        endOffsets[i] += endOffsets[i - 1];

    std::vector<BroadcasterHitPair> grouped(hits.size());
    for (auto it { hits.rbegin() }; it != hits.rend(); ++it)
        grouped[--endOffsets[it->objIndex]] = *it;
    hits.swap(grouped);
}

/**
 * @brief 执行广播空间批量筛选；当配对总数达到阈值时自动拆分到多核并行执行（需在释放 GIL 后调用）。
 * @param view 只读 SoA 输入视图。
 * @param parallelPairThreshold 启动多线程并行的最小配对数阈值。
 * @returns 汇总后的命中配对列表与跳过计数。
 */
[[nodiscard]] auto FilterBroadcasterBatch(
    const BroadcasterBatchView& view,
    std::size_t parallelPairThreshold = 1048576
) -> BroadcasterFilterResult
{
    BroadcasterFilterResult result {};
    const auto objCount { view.objX.size() };
    const auto bcCount { view.bcFlags.size() };
    if (objCount == 0 || bcCount == 0)
        return result;

    const auto totalPairs {
        (objCount > (std::numeric_limits<std::size_t>::max() / bcCount))
            ? std::numeric_limits<std::size_t>::max()
            : (objCount * bcCount)
    };
    // 小地段直接在调用线程完成 AVX2 扫描，避免每帧为几十微秒的任务创建线程。
    static const auto hwThreads { std::max<unsigned int>(1U, std::thread::hardware_concurrency()) };
    const auto workerCount {
        (totalPairs >= parallelPairThreshold && objCount >= 256 && hwThreads >= 2U)
            ? std::min<std::size_t>(4, hwThreads)
            : std::size_t { 1 }
    };

    if (workerCount == 1)
    {
        result.hits.reserve(std::min<std::size_t>(totalPairs / 4 + 32, 8192));
        result.skippedPairs = FilterBroadcasterRangeAvx2(view, 0, objCount, result.hits);
        GroupHitsByObject(result.hits, objCount, bcCount);
        return result;
    }

    // 多核无锁分片：每线程写入独立局部向量，采用 std::jthread 保证异常时自动 join 绝不 terminate
    std::vector<std::vector<BroadcasterHitPair>> localHits(workerCount);
    std::vector<std::uint64_t> localSkipped(workerCount, 0);
    std::vector<std::exception_ptr> localErrs(workerCount);
    {
        std::vector<std::jthread> workers {};
        workers.reserve(workerCount - 1);

        // 按 4 物体对齐切分，确保每个分片保持 AVX2 4 路对齐
        const auto rawChunk { (objCount + workerCount - 1) / workerCount };
        const auto alignedChunk { (rawChunk + 3) & ~std::size_t { 3 } };

        for (std::size_t w { 1 }; w < workerCount; ++w)
        {
            const auto beginIdx { std::min(w * alignedChunk, objCount) };
            const auto endIdx { std::min(beginIdx + alignedChunk, objCount) };
            workers.emplace_back([&, w, beginIdx, endIdx]()
            {
                try
                {
                    if (beginIdx < endIdx)
                        localSkipped[w] = FilterBroadcasterRangeAvx2(view, beginIdx, endIdx, localHits[w]);
                }
                catch (...)
                {
                    localErrs[w] = std::current_exception();
                }
            });
        }

        // 当前调用线程同时承担第 0 分片，零空闲浪费
        const auto firstEnd { std::min(alignedChunk, objCount) };
        localSkipped[0] = FilterBroadcasterRangeAvx2(view, 0, firstEnd, localHits[0]);
    }

    for (const auto& ep : localErrs)
    {
        if (ep)
            std::rethrow_exception(ep);
    }

    std::size_t totalHits {};
    for (std::size_t w {}; w < workerCount; ++w)
    {
        totalHits += localHits[w].size();
        result.skippedPairs += localSkipped[w];
    }
    result.hits.reserve(totalHits);
    for (auto& chunk : localHits)
        result.hits.insert(result.hits.end(), chunk.begin(), chunk.end());
    GroupHitsByObject(result.hits, objCount, bcCount);

    return result;
}

/**
 * @brief 候选物体的 (平方距离, 原始下标) 轻量记录。
 */
struct DistIndexEntry
{
    /** @brief 到目标 Sim 的 2D 水平平方距离。 */
    double distSq {};
    /** @brief 原始输入列表下标。 */
    std::uint32_t index {};
};

/**
 * @brief 自主家具 Top-K 分桶剪枝结果。
 */
struct PruneTopKResult
{
    /** @brief 剪枝后保留下来的原始下标列表。 */
    std::vector<std::uint32_t> keptIndices {};
    /** @brief 被剪除的冗余同款家具总数。 */
    std::uint32_t prunedCount {};
};

/**
 * @brief 可复用的无堆分配 Top-K 分桶临时工作台（开放寻址哈希表 + 侵入式数组链表，100% 缓存友好）。
 */
struct TopKScratchBuffer
{
    /** @brief AVX2 32 字节对齐平方距离暂存缓冲。 */
    AlignedBuffer<double> distSqBuf {};
    /** @brief 开放寻址哈希桶键数组。 */
    std::vector<std::uint64_t> slotKeys {};
    /** @brief 开放寻址哈希桶侵入式链头下标（-1 表示空桶）。 */
    std::vector<std::int32_t> slotHead {};
    /** @brief 每个活跃桶内元素计数。 */
    std::vector<std::uint32_t> slotCount {};
    /** @brief 本轮触碰到的活跃哈希桶下标列表，用于 O(buckets) 精确清零。 */
    std::vector<std::size_t> touchedSlots {};
    /** @brief 侵入式链表 next 下标数组（-1 表示链尾）。 */
    std::vector<std::int32_t> nextNode {};
    /** @brief 超限桶做 std::nth_element 时的连续排序缓冲。 */
    std::vector<DistIndexEntry> bucketWork {};

    /**
     * @brief 确保开放寻址表容量满足负载因子 <= 0.5（2 的幂对齐）。
     * @param count 本次输入物体数量。
     */
    auto Prepare(std::size_t count) -> void
    {
        constexpr auto maxSafeCount { std::size_t { 1 } << (sizeof(std::size_t) * 8 - 3) };
        if (count > maxSafeCount)
            throw std::bad_alloc {};
        if (!distSqBuf.EnsureCapacity(count))
            throw std::bad_alloc {};
        if (nextNode.size() < count)
            nextNode.resize(count);
        touchedSlots.clear();

        const auto requiredTable { std::bit_ceil(std::max<std::size_t>(count * 2 + 4, 32)) };
        if (slotKeys.size() < requiredTable || slotHead.size() < requiredTable || slotCount.size() < requiredTable)
        {
            std::vector<std::uint64_t> nextKeys(requiredTable, 0);
            std::vector<std::int32_t> nextHead(requiredTable, -1);
            std::vector<std::uint32_t> nextCount(requiredTable, 0);
            slotKeys.swap(nextKeys);
            slotHead.swap(nextHead);
            slotCount.swap(nextCount);
        }
    }
};

/**
 * @brief 零额外堆分配地使用 AVX2 + 扁平侵入式分桶 + O(n) nth_element 将每桶最近的 Top-K 下标写入 outKept。
 * @note 非 inline 导出函数，确保所有 AVX2 指令严格隔离于 SpatialKernel.obj 中，不泄漏至 SSE2 入口模块。
 */
[[nodiscard]] auto SelectTopKIndicesByBucketInto(
    std::span<const std::uint64_t> bucketIds,
    std::span<const double> objX,
    std::span<const double> objZ,
    double simX,
    double simZ,
    std::size_t topK,
    TopKScratchBuffer& scratch,
    std::vector<std::uint32_t>& outKept
) -> std::uint32_t
{
    outKept.clear();
    const auto count { bucketIds.size() };
    if (count == 0 || topK == 0 || count > static_cast<std::size_t>(std::numeric_limits<std::int32_t>::max()))
        return 0;

    scratch.Prepare(count);

    // Step 1: AVX2 向量化一次算出全部物体到 Sim 的 2D 平方距离（将非有限/NaN 规范化为 +Inf 保严格弱序）
    auto* distPtr { scratch.distSqBuf.Data() };
    const auto* xPtr { objX.data() };
    const auto* zPtr { objZ.data() };

    const auto vSx { _mm256_set1_pd(simX) };
    const auto vSz { _mm256_set1_pd(simZ) };
    std::size_t i {};
    const auto vecEnd { count & ~std::size_t { 3 } };
    for (; i < vecEnd; i += 4)
    {
        const auto vDx { _mm256_sub_pd(_mm256_loadu_pd(xPtr + i), vSx) };
        const auto vDz { _mm256_sub_pd(_mm256_loadu_pd(zPtr + i), vSz) };
        const auto vD2 { _mm256_add_pd(_mm256_mul_pd(vDx, vDx), _mm256_mul_pd(vDz, vDz)) };
        _mm256_store_pd(distPtr + i, vD2);
    }
    for (; i < count; ++i)
    {
        const auto dx { xPtr[i] - simX };
        const auto dz { zPtr[i] - simZ };
        distPtr[i] = dx * dx + dz * dz;
    }

    // RAII 异常清理守卫：确保任何异常中途退出时均复原所有 touchedSlots，绝不污染工作台
    struct ScratchResetGuard final
    {
        TopKScratchBuffer& buf;
        ~ScratchResetGuard() noexcept
        {
            auto* h { buf.slotHead.data() };
            auto* c { buf.slotCount.data() };
            for (const auto p : buf.touchedSlots)
            {
                h[p] = -1;
                c[p] = 0;
            }
            buf.touchedSlots.clear();
        }
    };
    ScratchResetGuard resetGuard { scratch };

    // Step 2: 扁平开放寻址表 + 侵入式数组链表 O(N) 无堆分配聚合分桶
    const auto mask { scratch.slotHead.size() - 1 };
    auto* keysPtr { scratch.slotKeys.data() };
    auto* headPtr { scratch.slotHead.data() };
    auto* cntPtr { scratch.slotCount.data() };
    auto* nextPtr { scratch.nextNode.data() };
    const auto* bucketPtr { bucketIds.data() };

    for (std::size_t idx {}; idx < count; ++idx)
    {
        const auto key { bucketPtr[idx] };
        auto pos { static_cast<std::size_t>((key ^ (key >> 33)) * 0xFF51AFD7ED558CCDULL) & mask };
        while (headPtr[pos] != -1 && keysPtr[pos] != key)
            pos = (pos + 1) & mask;

        if (headPtr[pos] == -1)
        {
            keysPtr[pos] = key;
            cntPtr[pos] = 0;
            scratch.touchedSlots.push_back(pos);
        }
        nextPtr[idx] = headPtr[pos];
        headPtr[pos] = static_cast<std::int32_t>(idx);
        ++cntPtr[pos];
    }

    // Step 3: 仅遍历活跃桶并 O(buckets) 即时复原空槽
    outKept.reserve(count);
    std::uint32_t prunedCount {};
    const auto infVal { std::numeric_limits<double>::infinity() };
    constexpr auto distLess { [](const DistIndexEntry& a, const DistIndexEntry& b) noexcept {
        return a.distSq < b.distSq;
    } };

    for (const auto pos : scratch.touchedSlots)
    {
        auto cur { headPtr[pos] };
        const auto n { static_cast<std::size_t>(cntPtr[pos]) };
        headPtr[pos] = -1;
        cntPtr[pos] = 0;

        if (n <= topK)
        {
            while (cur != -1)
            {
                outKept.push_back(static_cast<std::uint32_t>(cur));
                cur = nextPtr[static_cast<std::size_t>(cur)];
            }
        }
        else
        {
            scratch.bucketWork.clear();
            while (cur != -1)
            {
                const auto uIdx { static_cast<std::size_t>(cur) };
                const auto rawD { distPtr[uIdx] };
                const auto safeD { std::isfinite(rawD) ? rawD : infVal };
                scratch.bucketWork.push_back({ safeD, static_cast<std::uint32_t>(uIdx) });
                cur = nextPtr[uIdx];
            }
            std::nth_element(
                scratch.bucketWork.begin(),
                scratch.bucketWork.begin() + static_cast<std::ptrdiff_t>(topK),
                scratch.bucketWork.end(),
                distLess
            );
            for (std::size_t k {}; k < topK; ++k)
                outKept.push_back(scratch.bucketWork[k].index);
            prunedCount += static_cast<std::uint32_t>(n - topK);
        }
    }
    scratch.touchedSlots.clear();
    return prunedCount;
}

/**
 * @brief 利用 AVX2 批量计算 2D 水平平方距离，并按 bucketId 用 O(n) nth_element 保留每桶最近的 Top-K 家具。
 */
[[nodiscard]] auto SelectTopKIndicesByBucket(
    std::span<const std::uint64_t> bucketIds,
    std::span<const double> objX,
    std::span<const double> objZ,
    double simX,
    double simZ,
    std::size_t topK
) -> PruneTopKResult
{
    thread_local TopKScratchBuffer localScratch {};
    PruneTopKResult result {};
    result.prunedCount = SelectTopKIndicesByBucketInto(
        bucketIds, objX, objZ, simX, simZ, topK, localScratch, result.keptIndices
    );
    return result;
}
}
