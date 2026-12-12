module;

#include <immintrin.h>

#include <algorithm>
#include <cmath>
#include <concepts>
#include <cstddef>
#include <cstdint>
#include <limits>
#include <new>
#include <span>
#include <vector>

export module BBXY.SimTurbo.PostureHeuristic;

import BBXY.SimTurbo.CPythonAbi;
import BBXY.SimTurbo.SpatialKernel;

export namespace BBXY::SimTurbo
{
/**
 * @brief 约束三维坐标（水平 XZ + 楼层标量）点集启发策略的概念。
 * @tparam TMetric 距离度量函数对象类型。
 */
template <typename TMetric>
concept AdmissiblePointMetric =
    requires(const TMetric& metric, double x1, double z1, double l1, double x2, double z2, double l2)
    {
        { metric(x1, z1, l1, x2, z2, l2) } -> std::convertible_to<double>;
    };

/**
 * @brief 三维（水平 XZ + 楼层）只读 SoA 点集视图。
 */
struct PointSoAView
{
    /** @brief X 坐标连续数组。 */
    std::span<const double> x {};
    /** @brief Z 坐标连续数组（Sims 4 水平平面为 XZ）。 */
    std::span<const double> z {};
    /** @brief 楼层序号连续数组（routing_surface.secondary_id）。 */
    std::span<const double> lvl {};
};

/**
 * @brief 右向姿态 A* 批量启发计算的经停点（拾取地上/桌面物品三角路径）参数包。
 */
struct RightBatchParams
{
    /** @brief Sim 起点 X 坐标。 */
    double simX {};
    /** @brief Sim 起点 Z 坐标。 */
    double simZ {};
    /** @brief Sim 起点楼层。 */
    double simLvl {};
    /** @brief 经停模式：0=直达，1=单经停点，2=对象表面/世界表面双候选经停点。 */
    int viaMode {};
    /** @brief 第一经停点 X 坐标。 */
    double viaX1 {};
    /** @brief 第一经停点 Z 坐标。 */
    double viaZ1 {};
    /** @brief 第一经停点楼层。 */
    double viaLvl1 {};
    /** @brief 第二经停点（世界表面备选）X 坐标。 */
    double viaX2 {};
    /** @brief 第二经停点（世界表面备选）Z 坐标。 */
    double viaZ2 {};
    /** @brief 第二经停点（世界表面备选）楼层。 */
    double viaLvl2 {};
    /** @brief 是否属于 put_in_inventory 交互（影响移动端原地拾取短路）。 */
    bool isPutInInventory {};
    /** @brief EA PostureOperation.COST_STANDARD 基准步长（默认 1.0）。 */
    double costStandard { 1.0 };
    /** @brief 跨楼层严格可采纳最小垂直高度下界（Sims 4 最低墙高 3.0m）。 */
    double floorPenalty { 3.0 };
};

/**
 * @brief 姿态图节点属性提取使用的 CPython 驻留字符串表（初始化一次，全程指针直查）。
 */
struct PostureInternedAttrs
{
    /** @brief "graph_node" */
    PyObjectPtr attrGraphNode {};
    /** @brief "prev" */
    PyObjectPtr attrPrev {};
    /** @brief "body" */
    PyObjectPtr attrBody {};
    /** @brief "target" */
    PyObjectPtr attrTarget {};
    /** @brief "body_target" */
    PyObjectPtr attrBodyTarget {};
    /** @brief "surface_target" */
    PyObjectPtr attrSurfaceTarget {};
    /** @brief "body_posture" */
    PyObjectPtr attrBodyPosture {};
    /** @brief "mobile" */
    PyObjectPtr attrMobile {};
    /** @brief "get_locations_for_posture" */
    PyObjectPtr attrGetLocationsForPosture {};
    /** @brief "transform" */
    PyObjectPtr attrTransform {};
    /** @brief "translation" */
    PyObjectPtr attrTranslation {};
    /** @brief "routing_surface" */
    PyObjectPtr attrRoutingSurface {};
    /** @brief "secondary_id" */
    PyObjectPtr attrSecondaryId {};
    /** @brief "x" */
    PyObjectPtr attrX {};
    /** @brief "y" */
    PyObjectPtr attrY {};
    /** @brief "z" */
    PyObjectPtr attrZ {};

    /**
     * @brief 校验全部驻留属性键均初始化成功。
     * @returns 全部非空返回 true。
     */
    [[nodiscard]] constexpr auto IsReady() const noexcept -> bool
    {
        return attrGraphNode != nullptr && attrPrev != nullptr && attrBody != nullptr
            && attrTarget != nullptr && attrBodyTarget != nullptr && attrSurfaceTarget != nullptr
            && attrBodyPosture != nullptr && attrMobile != nullptr && attrGetLocationsForPosture != nullptr
            && attrTransform != nullptr && attrTranslation != nullptr && attrRoutingSurface != nullptr
            && attrSecondaryId != nullptr && attrX != nullptr && attrY != nullptr && attrZ != nullptr;
    }
};

/**
 * @brief 获取姿态启发引擎全局驻留属性键表。
 * @returns PostureInternedAttrs 引用。
 */
[[nodiscard]] inline auto GetPostureAttrs() noexcept -> PostureInternedAttrs&
{
    static PostureInternedAttrs attrs {};
    if (attrs.attrGraphNode == nullptr)
    {
        attrs.attrGraphNode = PyUnicode_InternFromString("graph_node");
        attrs.attrPrev = PyUnicode_InternFromString("prev");
        attrs.attrBody = PyUnicode_InternFromString("body");
        attrs.attrTarget = PyUnicode_InternFromString("target");
        attrs.attrBodyTarget = PyUnicode_InternFromString("body_target");
        attrs.attrSurfaceTarget = PyUnicode_InternFromString("surface_target");
        attrs.attrBodyPosture = PyUnicode_InternFromString("body_posture");
        attrs.attrMobile = PyUnicode_InternFromString("mobile");
        attrs.attrGetLocationsForPosture = PyUnicode_InternFromString("get_locations_for_posture");
        attrs.attrTransform = PyUnicode_InternFromString("transform");
        attrs.attrTranslation = PyUnicode_InternFromString("translation");
        attrs.attrRoutingSurface = PyUnicode_InternFromString("routing_surface");
        attrs.attrSecondaryId = PyUnicode_InternFromString("secondary_id");
        attrs.attrX = PyUnicode_InternFromString("x");
        attrs.attrY = PyUnicode_InternFromString("y");
        attrs.attrZ = PyUnicode_InternFromString("z");
    }
    return attrs;
}

/**
 * @brief 计算 4 路 AVX2 双精度向量的水平最小值（对单通道 NaN 免疫）。
 * @param vec 4 路双精度向量。
 * @returns 4 条通道中的有限最小值（全为 NaN 时返回 NaN）。
 */
[[nodiscard]] inline auto HorizontalMinPd(__m256d vec) noexcept -> double
{
    alignas(32) double lanes[4] {};
    _mm256_store_pd(lanes, vec);
    return std::fmin(std::fmin(lanes[0], lanes[1]), std::fmin(lanes[2], lanes[3]));
}

/**
 * @brief 标量严格可采纳距离下界：水平 XZ 欧氏距离 + 跨楼层最小高度罚值。
 * @param x1 起点 X。
 * @param z1 起点 Z。
 * @param l1 起点楼层。
 * @param x2 终点 X。
 * @param z2 终点 Z。
 * @param l2 终点楼层。
 * @param floorPenalty 单层高度下界（米）。
 * @returns 保证 <= 真实导航网格路径长度的距离下界。
 */
[[nodiscard]] inline auto ScalarAdmissibleDistance(
    double x1,
    double z1,
    double l1,
    double x2,
    double z2,
    double l2,
    double floorPenalty
) noexcept -> double
{
    const auto dx { x1 - x2 };
    const auto dz { z1 - z2 };
    return std::sqrt(dx * dx + dz * dz) + std::fabs(l1 - l2) * floorPenalty;
}

/**
 * @brief 使用 AVX2 4 路 SIMD 计算两组三维点集之间的最小严格可采纳距离（调用方应先释放 GIL）。
 * @note 刻意保持非 inline，确保全部 AVX2 指令隔离在本模块目标文件中，不会泄漏至纯 SSE2 的入口编译单元。
 * @param src 源点集 SoA 视图。
 * @param dst 目标点集 SoA 视图。
 * @param floorPenalty 单层高度下界（默认 3.0m）。
 * @returns 两点集间最小距离下界；任一集合为空时返回 0.0。
 */
[[nodiscard]] auto MinEuclideanPointSetDistance(
    const PointSoAView& src,
    const PointSoAView& dst,
    double floorPenalty = 3.0
) noexcept -> double
{
    const auto srcN { src.x.size() };
    const auto dstN { dst.x.size() };
    if (srcN == 0 || dstN == 0)
        return 0.0;

    // 距离度量对称，交换视角使内层 AVX2 始终扫描更长的连续数组以最大化吞吐
    const auto& outer { (srcN <= dstN) ? src : dst };
    const auto& inner { (srcN <= dstN) ? dst : src };
    const auto outerN { outer.x.size() };
    const auto innerN { inner.x.size() };

    const auto* oxPtr { outer.x.data() };
    const auto* ozPtr { outer.z.data() };
    const auto* olPtr { outer.lvl.data() };
    const auto* ixPtr { inner.x.data() };
    const auto* izPtr { inner.z.data() };
    const auto* ilPtr { inner.lvl.data() };

    const auto signMask { _mm256_set1_pd(-0.0) };
    const auto vFloorPen { _mm256_set1_pd(floorPenalty) };
    const auto vecEnd { innerN & ~std::size_t { 3 } };

    auto best { std::numeric_limits<double>::infinity() };

    for (std::size_t i {}; i < outerN; ++i)
    {
        const auto sx { oxPtr[i] };
        const auto sz { ozPtr[i] };
        const auto sl { olPtr[i] };

        const auto vSx { _mm256_set1_pd(sx) };
        const auto vSz { _mm256_set1_pd(sz) };
        const auto vSl { _mm256_set1_pd(sl) };
        auto vBest { _mm256_set1_pd(best) };

        std::size_t j {};
        for (; j < vecEnd; j += 4)
        {
            const auto vDx { _mm256_sub_pd(_mm256_loadu_pd(ixPtr + j), vSx) };
            const auto vDz { _mm256_sub_pd(_mm256_loadu_pd(izPtr + j), vSz) };
            const auto vDl { _mm256_andnot_pd(signMask, _mm256_sub_pd(_mm256_loadu_pd(ilPtr + j), vSl)) };
            const auto vDist2d { _mm256_sqrt_pd(_mm256_add_pd(_mm256_mul_pd(vDx, vDx), _mm256_mul_pd(vDz, vDz))) };
            const auto vTot { _mm256_add_pd(vDist2d, _mm256_mul_pd(vDl, vFloorPen)) };
            // VMINPD 在任一操作数为 NaN 时返回第二操作数：将 vBest 放第二操作数防止单点 NaN 毒化整条 lane
            vBest = _mm256_min_pd(vTot, vBest);
        }

        const auto vecMin { HorizontalMinPd(vBest) };
        if (vecMin < best)
            best = vecMin;

        for (; j < innerN; ++j)
        {
            const auto d { ScalarAdmissibleDistance(sx, sz, sl, ixPtr[j], izPtr[j], ilPtr[j], floorPenalty) };
            if (d < best)
                best = d;
        }
        if (best <= 0.0)
            return 0.0;
    }

    return std::isfinite(best) ? best : 0.0;
}

/**
 * @brief 单个提取完成的右向姿态节点元数据记录（紧凑连续布局）。
 */
struct RightNodeRecord
{
    /** @brief 原始 A* 节点借用指针（生命周期由输入 nodesList 在本调用内保活）。 */
    PyObjectPtr rawNode {};
    /** @brief body_target 位置在平铺点缓冲中的起始下标。 */
    std::uint32_t bodyStart {};
    /** @brief body_target 位置数量。 */
    std::uint32_t bodyCount {};
    /** @brief surface_target 位置在平铺点缓冲中的起始下标。 */
    std::uint32_t surfaceStart {};
    /** @brief surface_target 位置数量。 */
    std::uint32_t surfaceCount {};
    /** @brief 位标志：bit0=是否叠加 COST_STANDARD，bit1=body_posture.mobile。 */
    std::uint8_t flags {};
};

/**
 * @brief 通过 C-API 安全提取 routing.Location 的水平坐标 (x, z) 与楼层 secondary_id。
 * @param loc routing.Location 对象指针。
 * @param fallbackTarget 当 loc.routing_surface 为 None 时的备选目标对象（可为 nullptr）。
 * @param outX 输出 X 坐标。
 * @param outZ 输出 Z 坐标。
 * @param outLvl 输出楼层标量。
 * @returns 成功提取有效坐标返回 true。
 */
[[nodiscard]] inline auto ExtractLocationCoords(
    PyObjectPtr loc,
    PyObjectPtr fallbackTarget,
    double& outX,
    double& outZ,
    double& outLvl
) noexcept -> bool
{
    if (loc == nullptr || loc == PyNone())
        return false;

    const auto& attrs { GetPostureAttrs() };
    auto transObjRef { PyRef::Adopt(PyObject_GetAttr(loc, attrs.attrTransform)) };
    if (!transObjRef || transObjRef.Get() == PyNone())
    {
        PyErr_Clear();
        return false;
    }
    auto vecRef { PyRef::Adopt(PyObject_GetAttr(transObjRef.Get(), attrs.attrTranslation)) };
    if (!vecRef || vecRef.Get() == PyNone())
    {
        PyErr_Clear();
        return false;
    }

    auto xRef { PyRef::Adopt(PyObject_GetAttr(vecRef.Get(), attrs.attrX)) };
    if (!xRef)
    {
        PyErr_Clear();
        return false;
    }
    const auto vx { PyFloat_AsDouble(xRef.Get()) };
    if (PyErr_Occurred() != nullptr)
    {
        PyErr_Clear();
        return false;
    }

    double vz {};
    auto zRef { PyRef::Adopt(PyObject_GetAttr(vecRef.Get(), attrs.attrZ)) };
    if (zRef && zRef.Get() != PyNone())
    {
        vz = PyFloat_AsDouble(zRef.Get());
        if (PyErr_Occurred() != nullptr)
        {
            PyErr_Clear();
            return false;
        }
    }
    else
    {
        PyErr_Clear();
        auto yRef { PyRef::Adopt(PyObject_GetAttr(vecRef.Get(), attrs.attrY)) };
        if (!yRef)
        {
            PyErr_Clear();
            return false;
        }
        vz = PyFloat_AsDouble(yRef.Get());
        if (PyErr_Occurred() != nullptr)
        {
            PyErr_Clear();
            return false;
        }
    }

    double vlvl { 0.0 };
    auto rsRef { PyRef::Adopt(PyObject_GetAttr(loc, attrs.attrRoutingSurface)) };
    if (!rsRef || rsRef.Get() == PyNone())
    {
        PyErr_Clear();
        if (fallbackTarget != nullptr && fallbackTarget != PyNone())
            rsRef = PyRef::Adopt(PyObject_GetAttr(fallbackTarget, attrs.attrRoutingSurface));
    }
    if (rsRef && rsRef.Get() != PyNone())
    {
        auto secRef { PyRef::Adopt(PyObject_GetAttr(rsRef.Get(), attrs.attrSecondaryId)) };
        if (secRef)
        {
            const auto lvlVal { PyLong_AsLongLong(secRef.Get()) };
            if (PyErr_Occurred() == nullptr)
                vlvl = static_cast<double>(lvlVal);
            else
                PyErr_Clear();
        }
        else
        {
            PyErr_Clear();
            const auto lvlVal { PyLong_AsLongLong(rsRef.Get()) };
            if (PyErr_Occurred() == nullptr)
                vlvl = static_cast<double>(lvlVal);
            else
                PyErr_Clear();
        }
    }
    PyErr_Clear();

    outX = vx;
    outZ = vz;
    outLvl = vlvl;
    return true;
}

/**
 * @brief 零稳态堆分配的 PostureGraph 右向 A* 批量启发引擎（C++23 + AVX2 + 释 GIL）。
 * @note 内部复用全部 SoA 点数组与结果缓冲，绝不持有任何 Python 对象长期强引用。
 */
class PostureHeuristicEngine final
{
public:
    /**
     * @brief 获取全局唯一引擎实例。
     * @returns PostureHeuristicEngine 引用。
     */
    [[nodiscard]] static auto Instance() noexcept -> PostureHeuristicEngine&
    {
        static PostureHeuristicEngine engine {};
        return engine;
    }

    /**
     * @brief 批量预计算右向 A* 候选源节点的严格可采纳启发值并直接写入 outDict。
     * @param nodesList Python 节点列表（如 weighted_sources 的键列表）。
     * @param outDict 目标字典或其子类（如 _FastHeuristicCache），命中节点将被直接写入 float 启发值。
     * @param destTargetsSet 目标 body_target 的 Python set（命中时 dist_to_destinations 恒为 0.0）。
     * @param interactionSim interaction.sim 对象指针。
     * @param pathLeftLast path_left[-1] 节点指针。
     * @param mobileNodeType posture_graph._MobileNode 类型对象指针（可为 None）。
     * @param params Sim 坐标、经停点与代价常量参数包。
     * @returns 写入 outDict 的节点总数；出现致命参数错误返回 -1。
     */
    [[nodiscard]] auto ComputeRightBatchDirect(
        PyObjectPtr nodesList,
        PyObjectPtr outDict,
        PyObjectPtr destTargetsSet,
        PyObjectPtr interactionSim,
        PyObjectPtr pathLeftLast,
        PyObjectPtr mobileNodeType,
        const RightBatchParams& params
    ) -> PySsize
    {
        if (params.viaMode < 0 || params.viaMode > 2)
        {
            PyErr_SetString(PyExc_ValueError, "viaMode must be 0, 1, or 2.");
            return -1;
        }
        if (nodesList == nullptr || PyType_IsSubtype(nodesList->obType, &PyList_Type) == 0)
        {
            PyErr_SetString(PyExc_TypeError, "nodesList must be a list.");
            return -1;
        }
        if (outDict == nullptr || PyType_IsSubtype(outDict->obType, &PyDict_Type) == 0)
        {
            PyErr_SetString(PyExc_TypeError, "outDict must be a dict or dict subclass.");
            return -1;
        }
        if (destTargetsSet != nullptr && destTargetsSet != PyNone() && !IsAnySetObject(destTargetsSet))
        {
            PyErr_SetString(PyExc_TypeError, "destTargetsSet must be a set, frozenset, or None.");
            return -1;
        }

        const auto rawLen { PyList_Size(nodesList) };
        if (rawLen < 0)
            return -1;
        if (rawLen == 0)
            return 0;

        // 重入保护：若 Python 回调重入本方法，自动切换到栈局部工作区，绝不破坏外层缓冲
        struct ActiveGuard final
        {
            bool& flag;
            bool acquired {};
            explicit ActiveGuard(bool& f) noexcept : flag { f }
            {
                if (!flag)
                {
                    flag = true;
                    acquired = true;
                }
            }
            ~ActiveGuard() noexcept
            {
                if (acquired)
                    flag = false;
            }
            ActiveGuard(const ActiveGuard&) = delete;
            auto operator=(const ActiveGuard&) -> ActiveGuard& = delete;
        };

        ActiveGuard activeGuard { inUse };
        BatchWorkspace localWs {};
        auto& ws { activeGuard.acquired ? primaryWs : localWs };

        const auto& attrs { GetPostureAttrs() };
        const auto count { static_cast<std::size_t>(rawLen) };

        // 先对 nodesList 做拥有引用的快照，彻底免疫回调期间修改列表导致的 UAF / 越界
        std::vector<PyRef> snapNodes {};
        snapNodes.reserve(count);
        for (PySsize i {}; i < rawLen; ++i)
        {
            auto* item { PyList_GetItem(nodesList, i) };
            if (item != nullptr)
                snapNodes.push_back(PyRef::Borrow(item));
        }
        if (snapNodes.empty())
            return 0;

        ws.records.clear();
        ws.records.reserve(snapNodes.size());
        ws.rawX.clear();
        ws.rawZ.clear();
        ws.rawLvl.clear();
        ws.rawX.reserve(snapNodes.size() * 2);
        ws.rawZ.reserve(snapNodes.size() * 2);
        ws.rawLvl.reserve(snapNodes.size() * 2);

        const auto hasMobileType { IsPyTypeObject(mobileNodeType) };
        const auto hasDestSet { destTargetsSet != nullptr && destTargetsSet != PyNone() };
        const auto needMobileFlag { params.viaMode != 0 && params.isPutInInventory };

        PySsize writtenCount {};

        // 阶段 1 (持有 GIL)：一次性提取全部节点位置至连续 SoA，同时直接短路 body.target is interaction.sim
        for (const auto& rawNodeRef : snapNodes)
        {
            auto* rawNode { rawNodeRef.Get() };
            if (rawNode == nullptr)
                continue;

            PyRef graphNodeRef {};
            PyRef effNodeRef {};
            auto* graphNode { rawNode };
            auto* effNode { rawNode };

            if (hasMobileType && PyType_IsSubtype(rawNode->obType, reinterpret_cast<PyTypePtr>(mobileNodeType)) != 0)
            {
                graphNodeRef = PyRef::Adopt(PyObject_GetAttr(rawNode, attrs.attrGraphNode));
                if (!graphNodeRef)
                {
                    PyErr_Clear();
                    continue;
                }
                effNodeRef = PyRef::Adopt(PyObject_GetAttr(rawNode, attrs.attrPrev));
                if (!effNodeRef)
                {
                    PyErr_Clear();
                    continue;
                }
                graphNode = graphNodeRef.Get();
                effNode = effNodeRef.Get();
            }

            // 对应 EA L4904-4906：if node.body.target is interaction.sim: return COST_STANDARD
            auto bodyRef { PyRef::Adopt(PyObject_GetAttr(effNode, attrs.attrBody)) };
            if (bodyRef && bodyRef.Get() != PyNone())
            {
                auto innerTargetRef { PyRef::Adopt(PyObject_GetAttr(bodyRef.Get(), attrs.attrTarget)) };
                if (innerTargetRef && innerTargetRef.Get() == interactionSim)
                {
                    auto valRef { PyRef::Adopt(PyFloat_FromDouble(params.costStandard)) };
                    if (valRef && PyDict_SetItem(outDict, rawNode, valRef.Get()) == 0)
                        ++writtenCount;
                    else
                        PyErr_Clear();
                    continue;
                }
                PyErr_Clear();
            }
            else
            {
                PyErr_Clear();
            }

            // 对应 EA L4967：if graph_node != path_left[-1]: h += COST_STANDARD
            auto addStep { true };
            if (graphNode == pathLeftLast)
            {
                addStep = false;
            }
            else if (pathLeftLast != nullptr && pathLeftLast != PyNone())
            {
                const auto eq { PyObject_RichCompareBool(graphNode, pathLeftLast, pyEq) };
                if (eq == 1)
                    addStep = false;
                else if (eq < 0)
                {
                    PyErr_Clear();
                    continue;
                }
            }

            auto isMobile { false };
            if (needMobileFlag)
            {
                auto bpRef { PyRef::Adopt(PyObject_GetAttr(effNode, attrs.attrBodyPosture)) };
                if (bpRef && bpRef.Get() != PyNone())
                {
                    auto mobRef { PyRef::Adopt(PyObject_GetAttr(bpRef.Get(), attrs.attrMobile)) };
                    if (mobRef)
                        isMobile = (PyObject_IsTrue(mobRef.Get()) == 1);
                }
                PyErr_Clear();
            }

            const auto bodyStart { static_cast<std::uint32_t>(ws.rawX.size()) };
            std::uint32_t bodyCount {};
            auto skipToFallback { false };

            auto bodyTargetRef { PyRef::Adopt(PyObject_GetAttr(effNode, attrs.attrBodyTarget)) };
            if (bodyTargetRef && bodyTargetRef.Get() != PyNone())
            {
                // 仅当 body_target 在 destTargetsSet 中（dist_to_destinations 数学上恒为 0.0）时走批量快路径；
                // 否则留空交由 Python 懒缓存 destCoords 精确计算，绝不漏加目标集距离
                if (hasDestSet)
                {
                    const auto inDest { PySet_Contains(destTargetsSet, bodyTargetRef.Get()) };
                    if (inDest != 1)
                    {
                        PyErr_Clear();
                        skipToFallback = true;
                    }
                }
                if (!skipToFallback)
                    bodyCount = AppendTargetLocations(ws, bodyTargetRef.Get(), graphNode);
            }
            else
            {
                PyErr_Clear();
            }

            if (skipToFallback)
                continue;

            const auto surfaceStart { static_cast<std::uint32_t>(ws.rawX.size()) };
            std::uint32_t surfaceCount {};

            auto surfTargetRef { PyRef::Adopt(PyObject_GetAttr(effNode, attrs.attrSurfaceTarget)) };
            if (surfTargetRef && surfTargetRef.Get() != PyNone())
                surfaceCount = AppendTargetLocations(ws, surfTargetRef.Get(), graphNode);
            else
                PyErr_Clear();

            // 若 body 与 surface 均无位置（罕见 constraint 多边形回退路径），留给 Python 兜底
            if (bodyCount == 0 && surfaceCount == 0)
                continue;

            const auto nodeFlags { static_cast<std::uint8_t>((addStep ? 0x01U : 0x00U) | (isMobile ? 0x02U : 0x00U)) };
            ws.records.push_back({ rawNode, bodyStart, bodyCount, surfaceStart, surfaceCount, nodeFlags });
        }

        const auto recCount { ws.records.size() };
        const auto pointCount { ws.rawX.size() };
        if (recCount == 0 || pointCount == 0)
            return writtenCount;

        // 阶段 2 (释放 GIL)：使用 32 字节对齐 AVX2 一次算出全部候选点距离并规约至每节点最小值
        ws.nodeResults.resize(recCount);
        if (!ws.pointDistBuf.EnsureCapacity(pointCount))
        {
            static_cast<void>(PyErr_NoMemory());
            return -1;
        }

        {
            GilReleaseGuard gilFree {};
            ComputeAllPointDistancesAvx2(ws, params, pointCount);
            ReduceNodesFromPointDistances(ws, params);
        }

        // 阶段 3 (重新持有 GIL)：直接写入 outDict（零中间字典拷贝；snapNodes 保活所有 rawNode）
        for (std::size_t k {}; k < recCount; ++k)
        {
            auto valRef { PyRef::Adopt(PyFloat_FromDouble(ws.nodeResults[k])) };
            if (valRef && PyDict_SetItem(outDict, ws.records[k].rawNode, valRef.Get()) == 0)
                ++writtenCount;
            else
                PyErr_Clear();
        }

        return writtenCount;
    }

private:
    /** @brief 单次批量计算的完整工作区（主路径复用，重入时栈上隔离）。 */
    struct BatchWorkspace
    {
        std::vector<RightNodeRecord> records {};
        std::vector<double> rawX {};
        std::vector<double> rawZ {};
        std::vector<double> rawLvl {};
        AlignedBuffer<double> pointDistBuf {};
        std::vector<double> nodeResults {};
    };

    /**
     * @brief 调用 target.get_locations_for_posture(graphNode) 并将坐标追加到平铺点缓冲。
     * @param ws 当前调用所属工作区。
     * @param target body_target 或 surface_target 对象指针。
     * @param graphNode 当前姿态图节点。
     * @returns 本次成功追加的位置点个数。
     */
    [[nodiscard]] auto AppendTargetLocations(BatchWorkspace& ws, PyObjectPtr target, PyObjectPtr graphNode) -> std::uint32_t
    {
        const auto& attrs { GetPostureAttrs() };
        auto fnRef { PyRef::Adopt(PyObject_GetAttr(target, attrs.attrGetLocationsForPosture)) };
        if (!fnRef || PyCallable_Check(fnRef.Get()) == 0)
        {
            PyErr_Clear();
            return 0;
        }
        auto argTuple { PyRef::Adopt(PyTuple_New(1)) };
        if (!argTuple)
        {
            PyErr_Clear();
            return 0;
        }
        PyIncRef(graphNode);
        PyTuple_SetItem(argTuple.Get(), 0, graphNode);

        auto locsRef { PyRef::Adopt(PyObject_Call(fnRef.Get(), argTuple.Get(), nullptr)) };
        if (!locsRef || locsRef.Get() == PyNone())
        {
            PyErr_Clear();
            return 0;
        }

        auto iterRef { PyRef::Adopt(PyObject_GetIter(locsRef.Get())) };
        if (!iterRef)
        {
            PyErr_Clear();
            return 0;
        }

        std::uint32_t added {};
        while (auto locRef { PyRef::Adopt(PyIter_Next(iterRef.Get())) })
        {
            double x {};
            double z {};
            double lvl {};
            if (ExtractLocationCoords(locRef.Get(), target, x, z, lvl))
            {
                ws.rawX.push_back(x);
                ws.rawZ.push_back(z);
                ws.rawLvl.push_back(lvl);
                ++added;
            }
        }
        PyErr_Clear();
        return added;
    }

    /**
     * @brief 释 GIL 状态下的 AVX2 4 路批量点距内核（覆盖直达与单/双经停三角路径）。
     * @param ws 当前工作区。
     * @param params 参数包。
     * @param pointCount 平铺点总数。
     */
    auto ComputeAllPointDistancesAvx2(BatchWorkspace& ws, const RightBatchParams& params, std::size_t pointCount) noexcept -> void
    {
        const auto* xPtr { ws.rawX.data() };
        const auto* zPtr { ws.rawZ.data() };
        const auto* lPtr { ws.rawLvl.data() };
        auto* outPtr { ws.pointDistBuf.Data() };

        const auto signMask { _mm256_set1_pd(-0.0) };
        const auto vFloorPen { _mm256_set1_pd(params.floorPenalty) };
        const auto vecEnd { pointCount & ~std::size_t { 3 } };

        if (params.viaMode == 0)
        {
            const auto vSx { _mm256_set1_pd(params.simX) };
            const auto vSz { _mm256_set1_pd(params.simZ) };
            const auto vSl { _mm256_set1_pd(params.simLvl) };

            std::size_t i {};
            for (; i < vecEnd; i += 4)
            {
                const auto vDx { _mm256_sub_pd(_mm256_loadu_pd(xPtr + i), vSx) };
                const auto vDz { _mm256_sub_pd(_mm256_loadu_pd(zPtr + i), vSz) };
                const auto vDl { _mm256_andnot_pd(signMask, _mm256_sub_pd(_mm256_loadu_pd(lPtr + i), vSl)) };
                const auto vD2 { _mm256_sqrt_pd(_mm256_add_pd(_mm256_mul_pd(vDx, vDx), _mm256_mul_pd(vDz, vDz))) };
                _mm256_store_pd(outPtr + i, _mm256_add_pd(vD2, _mm256_mul_pd(vDl, vFloorPen)));
            }
            for (; i < pointCount; ++i)
                outPtr[i] = ScalarAdmissibleDistance(params.simX, params.simZ, params.simLvl, xPtr[i], zPtr[i], lPtr[i], params.floorPenalty);
            return;
        }

        const auto dSimVia1 { ScalarAdmissibleDistance(params.simX, params.simZ, params.simLvl, params.viaX1, params.viaZ1, params.viaLvl1, params.floorPenalty) };
        const auto vVx1 { _mm256_set1_pd(params.viaX1) };
        const auto vVz1 { _mm256_set1_pd(params.viaZ1) };
        const auto vVl1 { _mm256_set1_pd(params.viaLvl1) };
        const auto vBase1 { _mm256_set1_pd(dSimVia1) };

        if (params.viaMode == 1)
        {
            std::size_t i {};
            for (; i < vecEnd; i += 4)
            {
                const auto vDx { _mm256_sub_pd(_mm256_loadu_pd(xPtr + i), vVx1) };
                const auto vDz { _mm256_sub_pd(_mm256_loadu_pd(zPtr + i), vVz1) };
                const auto vDl { _mm256_andnot_pd(signMask, _mm256_sub_pd(_mm256_loadu_pd(lPtr + i), vVl1)) };
                const auto vLeg { _mm256_add_pd(_mm256_sqrt_pd(_mm256_add_pd(_mm256_mul_pd(vDx, vDx), _mm256_mul_pd(vDz, vDz))), _mm256_mul_pd(vDl, vFloorPen)) };
                _mm256_store_pd(outPtr + i, _mm256_add_pd(vBase1, vLeg));
            }
            for (; i < pointCount; ++i)
                outPtr[i] = dSimVia1 + ScalarAdmissibleDistance(params.viaX1, params.viaZ1, params.viaLvl1, xPtr[i], zPtr[i], lPtr[i], params.floorPenalty);
            return;
        }

        // viaMode == 2：对象表面与世界表面双经停候选取最小值
        const auto dSimVia2 { ScalarAdmissibleDistance(params.simX, params.simZ, params.simLvl, params.viaX2, params.viaZ2, params.viaLvl2, params.floorPenalty) };
        const auto vVx2 { _mm256_set1_pd(params.viaX2) };
        const auto vVz2 { _mm256_set1_pd(params.viaZ2) };
        const auto vVl2 { _mm256_set1_pd(params.viaLvl2) };
        const auto vBase2 { _mm256_set1_pd(dSimVia2) };

        std::size_t i {};
        for (; i < vecEnd; i += 4)
        {
            const auto vPx { _mm256_loadu_pd(xPtr + i) };
            const auto vPz { _mm256_loadu_pd(zPtr + i) };
            const auto vPl { _mm256_loadu_pd(lPtr + i) };

            const auto vDx1 { _mm256_sub_pd(vPx, vVx1) };
            const auto vDz1 { _mm256_sub_pd(vPz, vVz1) };
            const auto vDl1 { _mm256_andnot_pd(signMask, _mm256_sub_pd(vPl, vVl1)) };
            const auto vTot1 { _mm256_add_pd(vBase1, _mm256_add_pd(_mm256_sqrt_pd(_mm256_add_pd(_mm256_mul_pd(vDx1, vDx1), _mm256_mul_pd(vDz1, vDz1))), _mm256_mul_pd(vDl1, vFloorPen))) };

            const auto vDx2 { _mm256_sub_pd(vPx, vVx2) };
            const auto vDz2 { _mm256_sub_pd(vPz, vVz2) };
            const auto vDl2 { _mm256_andnot_pd(signMask, _mm256_sub_pd(vPl, vVl2)) };
            const auto vTot2 { _mm256_add_pd(vBase2, _mm256_add_pd(_mm256_sqrt_pd(_mm256_add_pd(_mm256_mul_pd(vDx2, vDx2), _mm256_mul_pd(vDz2, vDz2))), _mm256_mul_pd(vDl2, vFloorPen))) };

            // 双侧 NaN 安全最小值：若单侧经停点为 NaN，保留另一侧有限值
            const auto m1 { _mm256_min_pd(vTot1, vTot2) };
            const auto m2 { _mm256_min_pd(vTot2, vTot1) };
            const auto m1Valid { _mm256_cmp_pd(m1, m1, _CMP_ORD_Q) };
            _mm256_store_pd(outPtr + i, _mm256_blendv_pd(m2, m1, m1Valid));
        }
        for (; i < pointCount; ++i)
        {
            const auto t1 { dSimVia1 + ScalarAdmissibleDistance(params.viaX1, params.viaZ1, params.viaLvl1, xPtr[i], zPtr[i], lPtr[i], params.floorPenalty) };
            const auto t2 { dSimVia2 + ScalarAdmissibleDistance(params.viaX2, params.viaZ2, params.viaLvl2, xPtr[i], zPtr[i], lPtr[i], params.floorPenalty) };
            outPtr[i] = std::fmin(t1, t2);
        }
    }

    /**
     * @brief 从平铺点距数组规约出每个节点的最终可采纳启发值（含 put_in_inventory 原地短路与步长加成）。
     * @param ws 当前工作区。
     * @param params 参数包。
     */
    auto ReduceNodesFromPointDistances(BatchWorkspace& ws, const RightBatchParams& params) noexcept -> void
    {
        const auto* distPtr { ws.pointDistBuf.Data() };
        const auto* xPtr { ws.rawX.data() };
        const auto* zPtr { ws.rawZ.data() };
        const auto* lPtr { ws.rawLvl.data() };
        const auto recCount { ws.records.size() };

        const auto checkPutInInv { params.viaMode != 0 && params.isPutInInventory };
        auto putInInvShortcut { 0.0 };
        if (checkPutInInv)
        {
            putInInvShortcut = ScalarAdmissibleDistance(params.simX, params.simZ, params.simLvl, params.viaX1, params.viaZ1, params.viaLvl1, params.floorPenalty);
            if (params.viaMode == 2)
            {
                const auto alt { ScalarAdmissibleDistance(params.simX, params.simZ, params.simLvl, params.viaX2, params.viaZ2, params.viaLvl2, params.floorPenalty) };
                putInInvShortcut = std::fmin(putInInvShortcut, alt);
            }
        }

        for (std::size_t k {}; k < recCount; ++k)
        {
            const auto& rec { ws.records[k] };
            const auto addStep { (rec.flags & 0x01U) != 0 };
            const auto isMobile { (rec.flags & 0x02U) != 0 };
            const auto applyPutInInv { checkPutInInv && isMobile };

            auto best { std::numeric_limits<double>::infinity() };

            auto scanRange = [&](std::uint32_t start, std::uint32_t cnt) noexcept
            {
                const auto end { start + cnt };
                for (auto p { start }; p < end; ++p)
                {
                    auto d { distPtr[p] };
                    if (applyPutInInv)
                    {
                        const auto dx { xPtr[p] - params.simX };
                        const auto dz { zPtr[p] - params.simZ };
                        if ((dx * dx + dz * dz) <= 1e-10 && lPtr[p] == params.simLvl)
                            d = putInInvShortcut;
                    }
                    if (d < best)
                        best = d;
                }
            };

            if (rec.bodyCount > 0)
                scanRange(rec.bodyStart, rec.bodyCount);
            if (rec.surfaceCount > 0)
                scanRange(rec.surfaceStart, rec.surfaceCount);

            if (!std::isfinite(best))
                best = params.costStandard;
            if (addStep)
                best += params.costStandard;
            ws.nodeResults[k] = best;
        }
    }

    /** @brief 主路径复用的工作区。 */
    BatchWorkspace primaryWs {};
    /** @brief 重入防护标志。 */
    bool inUse {};
};

/**
 * @brief 非 inline 导出的右向 PostureGraph 批量启发入口（将 AVX2 代码隔离在本编译单元内）。
 */
[[nodiscard]] auto ComputePostureHeuristicsBatchDirect(
    PyObjectPtr nodesList,
    PyObjectPtr outDict,
    PyObjectPtr destTargetsSet,
    PyObjectPtr interactionSim,
    PyObjectPtr pathLeftLast,
    PyObjectPtr mobileNodeType,
    const RightBatchParams& params
) -> PySsize
{
    return PostureHeuristicEngine::Instance().ComputeRightBatchDirect(
        nodesList,
        outDict,
        destTargetsSet,
        interactionSim,
        pathLeftLast,
        mobileNodeType,
        params
    );
}
}
