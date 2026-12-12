module;

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <new>
#include <utility>
#include <vector>

export module BBXY.SimTurbo.FastGraphSearch;

import BBXY.SimTurbo.CPythonAbi;

export namespace BBXY::SimTurbo
{
/**
 * @brief 图搜索代价三态类别（严格区分精确整数、双精度浮点与任意 Python 代价对象，兼顾零分配与 Decimal/大整数精确语义）。
 */
enum class CostKind : std::uint8_t
{
    ExactInt = 0,
    ExactFloat = 1,
    Object = 2
};

/** @brief 精确整数快路径绝对值上限（2^52：任意两数之和 <= 2^53，既不溢出 int64 亦无损转 double 比较）。 */
inline constexpr std::int64_t safeExactIntLimit { std::int64_t { 1 } << 52 };

/**
 * @brief 将 Python 代价对象分类为 ExactInt / ExactFloat / Object（零异常残留）。
 */
inline auto ClassifyCost(
    PyObjectPtr obj,
    CostKind& outKind,
    std::int64_t& outInt,
    double& outFloat
) noexcept -> void
{
    if (obj != nullptr)
    {
        if (obj->obType == &PyFloat_Type)
        {
            outKind = CostKind::ExactFloat;
            outInt = 0;
            outFloat = reinterpret_cast<RawPtr<const PyFloatObject>>(obj)->obFval;
            return;
        }
        if (obj->obType == &PyLong_Type)
        {
            const auto v { PyLong_AsLongLong(obj) };
            if (v == -1 && PyErr_Occurred() != nullptr)
            {
                PyErr_Clear();
            }
            else if (v >= -safeExactIntLimit && v <= safeExactIntLimit)
            {
                outKind = CostKind::ExactInt;
                outInt = static_cast<std::int64_t>(v);
                outFloat = 0.0;
                return;
            }
        }
    }
    outKind = CostKind::Object;
    outInt = 0;
    outFloat = 0.0;
}

/**
 * @brief 按精确类别将代价物化为 Python 对象（ExactInt -> PyLong，ExactFloat -> PyFloat，Object -> Borrow）。
 */
[[nodiscard]] inline auto MaterializeCost(
    CostKind kind,
    std::int64_t intVal,
    double floatVal,
    PyObjectPtr objPtr
) noexcept -> PyRef
{
    if (kind == CostKind::ExactInt)
        return PyRef::Adopt(PyLong_FromLongLong(static_cast<long long>(intVal)));
    if (kind == CostKind::ExactFloat)
        return PyRef::Adopt(PyFloat_FromDouble(floatVal));
    return PyRef::Borrow(objPtr);
}

/**
 * @brief C++23 原生 A* / Dijkstra 优先队列条目（零 QueueEntry Python 对象分配）。
 */
struct GraphHeapEntry
{
    /** @brief 双精度启发式总代价 f = g + h（当 fKind == ExactFloat 时有效）。 */
    double fFloat {};
    /** @brief 精确整数启发式总代价（当 fKind == ExactInt 时有效）。 */
    std::int64_t fInt {};
    /** @brief 通用 Python 代价对象兜底引用（当 fKind == Object 时拥有 1 个引用，否则 nullptr）。 */
    PyObjectPtr fObj {};
    /** @brief 入堆单调序号，保证相等代价时稳定有序。 */
    std::uint64_t order {};
    /** @brief 节点对象或 algos.Path 对象（本结构体拥有 1 个引用）。 */
    PyObjectPtr item {};
    /** @brief 是否为已构造的终点 Path 对象。 */
    bool isPath {};
    /** @brief 当前总代价的精确三态类别。 */
    CostKind fKind { CostKind::ExactFloat };
};

/**
 * @brief 检测三态代价或已物化 Python 浮点对象是否为 IEEE 754 NaN。
 * @param kind 三态类别。
 * @param fVal 原始双精度值（ExactFloat 时有效）。
 * @param obj 已物化的 Python 对象（Object 时检查 float 子类）。
 * @returns 为浮点 NaN 返回 true。
 */
[[nodiscard]] inline auto IsFloatNan(CostKind kind, double fVal, PyObjectPtr obj) noexcept -> bool
{
    if (kind == CostKind::ExactFloat)
        return std::isnan(fVal);
    if (kind == CostKind::Object && obj != nullptr && PyType_IsSubtype(obj->obType, &PyFloat_Type) != 0)
        return std::isnan(reinterpret_cast<RawPtr<PyFloatObject>>(obj)->obFval);
    return false;
}

/**
 * @brief 迭代器执行期重入保护守卫（同时覆盖构造期建堆与迭代期推进）。
 */
struct ShortestPathRunningGuard final
{
    bool& flag;
    explicit ShortestPathRunningGuard(bool& f) noexcept : flag { f } { flag = true; }
    ~ShortestPathRunningGuard() noexcept { flag = false; }
};

/**
 * @brief 比较两个优先队列条目，判断 lhs 是否严格优先于 rhs（最小堆顺序）。
 * @param lhs 左条目。
 * @param rhs 右条目。
 * @param outError 若非数值自定义比较抛出 Python 异常则置 true。
 * @returns lhs < rhs 时返回 true。
 */
[[nodiscard]] inline auto GraphHeapLess(
    const GraphHeapEntry& lhs,
    const GraphHeapEntry& rhs,
    bool& outError
) noexcept -> bool
{
    if (lhs.fKind == CostKind::ExactInt && rhs.fKind == CostKind::ExactInt)
    {
        if (lhs.fInt != rhs.fInt)
            return lhs.fInt < rhs.fInt;
        return lhs.order < rhs.order;
    }

    if (lhs.fKind != CostKind::Object && rhs.fKind != CostKind::Object)
    {
        // ExactInt 满足 |v| <= 2^52，转 double 精确无损；NaN 严格全序化置于末尾
        const auto lVal { lhs.fKind == CostKind::ExactFloat ? lhs.fFloat : static_cast<double>(lhs.fInt) };
        const auto rVal { rhs.fKind == CostKind::ExactFloat ? rhs.fFloat : static_cast<double>(rhs.fInt) };
        const auto lNan { std::isnan(lVal) };
        const auto rNan { std::isnan(rVal) };
        if (lNan != rNan)
            return rNan;
        if (!lNan && lVal != rVal)
            return lVal < rVal;
        return lhs.order < rhs.order;
    }

    auto lhsObjRef { MaterializeCost(lhs.fKind, lhs.fInt, lhs.fFloat, lhs.fObj) };
    auto rhsObjRef { MaterializeCost(rhs.fKind, rhs.fInt, rhs.fFloat, rhs.fObj) };
    if (!lhsObjRef || !rhsObjRef)
    {
        outError = true;
        return false;
    }

    const auto lt { PyObject_RichCompareBool(lhsObjRef.Get(), rhsObjRef.Get(), pyLt) };
    if (lt < 0)
    {
        outError = true;
        return false;
    }
    if (lt != 0)
        return true;

    const auto gt { PyObject_RichCompareBool(rhsObjRef.Get(), lhsObjRef.Get(), pyLt) };
    if (gt < 0)
    {
        outError = true;
        return false;
    }
    if (gt != 0)
        return false;
    // 在双方可比较且互不小于之后，将 float / float 子类 NaN 严格全序化置于末尾，杜绝与 Object(大整数/bool) 形成比较环
    const auto lNan { IsFloatNan(lhs.fKind, lhs.fFloat, lhsObjRef.Get()) };
    const auto rNan { IsFloatNan(rhs.fKind, rhs.fFloat, rhsObjRef.Get()) };
    if (lNan != rNan)
        return rNan;
    return lhs.order < rhs.order;
}

/**
 * @brief 持有底层 C++ 连续二叉堆与回溯缓冲的迭代器内部状态。
 */
struct ShortestPathState
{
    /** @brief 连续内存二叉最小堆。 */
    std::vector<GraphHeapEntry> heap {};
    /** @brief 单调递增入堆序号。 */
    std::uint64_t nextOrder {};

    /** @brief 析构时按安全快照顺序释放堆中残余的全部 Python 引用，彻底防止回调重入 UAF。 */
    ~ShortestPathState() noexcept
    {
        auto localHeap { std::move(heap) };
        heap.clear();
        for (auto& entry : localHeap)
        {
            PyClear(entry.item);
            PyClear(entry.fObj);
        }
    }

    /**
     * @brief 向最小堆压入一个条目（接管 item 与 fObj 的所有权）。
     * @param entry 待压入条目。
     * @returns 无异常返回 true。
     */
    [[nodiscard]] auto Push(GraphHeapEntry entry) -> bool
    {
        try
        {
            heap.push_back(entry);
        }
        catch (const std::bad_alloc&)
        {
            PyDecRef(entry.item);
            PyDecRef(entry.fObj);
            PyErr_NoMemory();
            return false;
        }
        auto idx { heap.size() - 1 };
        auto err { false };
        while (idx > 0)
        {
            const auto parent { (idx - 1) >> 1 };
            const auto less { GraphHeapLess(heap[idx], heap[parent], err) };
            if (err)
                return false;
            if (!less)
                break;
            std::swap(heap[idx], heap[parent]);
            idx = parent;
        }
        return true;
    }

    /**
     * @brief 从最小堆弹出代价最小条目（调用方仅在返回 true 时接管引用所有权；失败时内部自动释放防止泄漏）。
     */
    [[nodiscard]] auto Pop(GraphHeapEntry& outEntry) noexcept -> bool
    {
        outEntry = heap[0];
        if (heap.size() == 1)
        {
            heap.pop_back();
            return true;
        }

        heap[0] = heap.back();
        heap.pop_back();

        const auto n { heap.size() };
        std::size_t idx {};
        auto err { false };
        while (true)
        {
            const auto left { (idx << 1) + 1 };
            if (left >= n)
                break;
            auto smallest { left };
            const auto right { left + 1 };
            if (right < n)
            {
                const auto rightSmaller { GraphHeapLess(heap[right], heap[left], err) };
                if (err)
                {
                    PyClear(outEntry.item);
                    PyClear(outEntry.fObj);
                    return false;
                }
                if (rightSmaller)
                    smallest = right;
            }
            const auto childSmaller { GraphHeapLess(heap[smallest], heap[idx], err) };
            if (err)
            {
                PyClear(outEntry.item);
                PyClear(outEntry.fObj);
                return false;
            }
            if (!childSmaller)
                break;
            std::swap(heap[idx], heap[smallest]);
            idx = smallest;
        }
        return true;
    }
};

/**
 * @brief C++23 原生 A* / Dijkstra 最短路径迭代器对象（100% 语义等价 EA algos.shortest_path_gen）。
 */
struct FastShortestPathIterObject
{
    /** @brief CPython 标准对象头。 */
    PyObject obBase;
    /** @brief 终点判定回调 is_destination_fn。 */
    PyObjectPtr isDestFn;
    /** @brief 邻居展开回调 get_neighbors_fn。 */
    PyObjectPtr getNeighborsFn;
    /** @brief 边权代价回调 cost_fn（可为 nullptr）。 */
    PyObjectPtr costFn;
    /** @brief 启发式估价回调 heuristic_fn（可为 nullptr）。 */
    PyObjectPtr heuristicFn;
    /** @brief EA algos.Path 类型对象。 */
    PyObjectPtr pathCls;
    /** @brief 节点最小已知代价映射（node -> cost）。 */
    PyObjectPtr minCosts;
    /** @brief 前驱节点映射（node -> prev_node）。 */
    PyObjectPtr prevMap;
    /** @brief 已扩展节点集合。 */
    PyObjectPtr visitedSet;
    /** @brief 内部 C++ 堆与回溯状态指针（堆分配，析构时显式 delete）。 */
    RawPtr<ShortestPathState> state;
    /** @brief 最大允许迭代次数。 */
    long long maxIterations;
    /** @brief 已消耗迭代次数。 */
    long long iterations;
    /** @brief 迭代是否已自然结束或异常终止。 */
    bool exhausted;
    /** @brief 重入防护标志（等价 Python 生成器 running）。 */
    bool running;
};

/**
 * @brief 将两个 Python 代价相加（三态精确保留 int / float / 自定义对象类型，零分配高速路径 + 完整大整数/Decimal 兼容）。
 */
[[nodiscard]] inline auto AddCosts(
    CostKind aKind,
    std::int64_t aInt,
    double aFloat,
    PyObjectPtr aObj,
    PyObjectPtr bObj,
    std::int64_t bDefaultInt,
    CostKind& outKind,
    std::int64_t& outInt,
    double& outFloat,
    PyRef& outObj
) noexcept -> bool
{
    CostKind bKind { CostKind::ExactInt };
    std::int64_t bInt { bDefaultInt };
    double bFloat {};
    if (bObj != nullptr)
        ClassifyCost(bObj, bKind, bInt, bFloat);

    if (aKind == CostKind::ExactInt && bKind == CostKind::ExactInt)
    {
        const auto sum { aInt + bInt };
        if (sum >= -safeExactIntLimit && sum <= safeExactIntLimit)
        {
            outKind = CostKind::ExactInt;
            outInt = sum;
            outFloat = 0.0;
            outObj.Reset();
            return true;
        }
    }
    else if (aKind != CostKind::Object && bKind != CostKind::Object)
    {
        const auto lVal { aKind == CostKind::ExactFloat ? aFloat : static_cast<double>(aInt) };
        const auto rVal { bKind == CostKind::ExactFloat ? bFloat : static_cast<double>(bInt) };
        outKind = CostKind::ExactFloat;
        outInt = 0;
        outFloat = lVal + rVal;
        outObj.Reset();
        return true;
    }

    auto aRef { aObj != nullptr ? PyRef::Borrow(aObj) : MaterializeCost(aKind, aInt, aFloat, nullptr) };
    auto bRef {
        bObj != nullptr
            ? PyRef::Borrow(bObj)
            : PyRef::Adopt(PyLong_FromLongLong(static_cast<long long>(bDefaultInt)))
    };
    if (!aRef || !bRef)
        return false;

    auto sumRef { PyRef::Adopt(PyNumber_Add(aRef.Get(), bRef.Get())) };
    if (!sumRef)
        return false;

    CostKind resKind {};
    std::int64_t resInt {};
    double resFloat {};
    ClassifyCost(sumRef.Get(), resKind, resInt, resFloat);
    outKind = resKind;
    outInt = resInt;
    outFloat = resFloat;
    if (resKind == CostKind::Object)
        outObj = std::move(sumRef);
    else
        outObj.Reset();
    return true;
}

/**
 * @brief 计算节点启发式代价并构造堆条目压入最小堆。
 */
[[nodiscard]] inline auto PushWithHeuristic(
    RawPtr<FastShortestPathIterObject> self,
    PyObjectPtr itemObj,
    PyObjectPtr heuristicNode,
    bool isPath,
    CostKind gKind,
    std::int64_t gInt,
    double gFloat,
    PyObjectPtr gObj
) noexcept -> bool
{
    PyRef hRef {};
    if (self->heuristicFn != nullptr)
    {
        hRef = PyRef::Adopt(PyObject_CallFunctionObjArgs(self->heuristicFn, heuristicNode, nullptr));
        if (!hRef)
            return false;
    }

    CostKind fKind { CostKind::ExactInt };
    std::int64_t fInt {};
    double fFloat {};
    PyRef fObj {};
    if (!AddCosts(gKind, gInt, gFloat, gObj, hRef.Get(), 0, fKind, fInt, fFloat, fObj))
        return false;

    GraphHeapEntry entry {};
    entry.fFloat = fFloat;
    entry.fInt = fInt;
    entry.fObj = (fKind == CostKind::Object) ? fObj.Release() : nullptr;
    entry.order = self->state->nextOrder++;
    entry.item = itemObj;
    PyIncRef(itemObj);
    entry.isPath = isPath;
    entry.fKind = fKind;

    if (!self->state->Push(entry))
    {
        // Push 失败时条目已在堆中，由析构统一释放
        return false;
    }
    return true;
}

/**
 * @brief 原生 C 回溯路径并构造 EA algos.Path(nodes, cost) 对象。
 * @param self 迭代器对象。
 * @param goalNode 终点节点。
 * @param costObj 总代价对象。
 * @returns 新构造的 algos.Path 对象（拥有引用），失败返回 nullptr。
 */
[[nodiscard]] inline auto BuildBacktrackedPath(
    RawPtr<FastShortestPathIterObject> self,
    PyObjectPtr goalNode,
    PyObjectPtr costObj
) -> PyObjectPtr
{
    std::vector<PyRef> pathNodes {};
    pathNodes.reserve(32);
    pathNodes.push_back(PyRef::Borrow(goalNode));

    const auto maxSteps { static_cast<std::size_t>(std::max<PySsize>(PyDict_Size(self->prevMap), 0)) + 1 };
    auto* curr { pathNodes.back().Get() };
    while (pathNodes.size() <= maxSteps)
    {
        auto* prev { PyDict_GetItemWithError(self->prevMap, curr) };
        if (prev == nullptr)
        {
            if (PyErr_Occurred() != nullptr)
                return nullptr;
            break;
        }
        auto prevHold { PyRef::Borrow(prev) };
        curr = prevHold.Get();
        pathNodes.push_back(std::move(prevHold));
    }

    const auto count { static_cast<PySsize>(pathNodes.size()) };
    auto listRef { PyRef::Adopt(PyList_New(count)) };
    if (!listRef)
        return nullptr;

    for (PySsize i {}; i < count; ++i)
        PyList_SetItem(listRef.Get(), i, pathNodes[static_cast<std::size_t>(count - 1 - i)].Release());

    return PyObject_CallFunctionObjArgs(self->pathCls, listRef.Get(), costObj, nullptr);
}

/**
 * @brief FastShortestPathIter.close()：支持标准生成器 close() 协议主动释放内部堆与引用。
 */
[[nodiscard]] auto FastShortestPathIterClose(PyObjectPtr selfObj, PyObjectPtr) noexcept -> PyObjectPtr
{
    auto* self { reinterpret_cast<RawPtr<FastShortestPathIterObject>>(selfObj) };
    if (self->running)
    {
        PyErr_SetString(PyExc_ValueError, "generator already executing");
        return nullptr;
    }
    self->exhausted = true;
    auto* oldState { std::exchange(self->state, nullptr) };
    delete oldState;
    return ReturnPyNone();
}

/** @brief FastShortestPathIter 方法表。 */
inline PyMethodDef fastShortestPathMethods[] {
    { "close", &FastShortestPathIterClose, methNoargs, "Close iterator and release search state." },
    { nullptr, nullptr, 0, nullptr }
};

/**
 * @brief FastShortestPathIter 循环 GC 遍历槽，向 CPython GC 暴露所有内部 Python 对象与堆条目引用。
 */
[[nodiscard]] auto FastShortestPathIterTraverse(
    PyObjectPtr selfObj,
    RawPtr<VisitProc> visit,
    RawPtr<void> arg
) noexcept -> int
{
    auto* self { reinterpret_cast<RawPtr<FastShortestPathIterObject>>(selfObj) };
    if (const auto r { PyVisit(self->isDestFn, visit, arg) }; r != 0) return r;
    if (const auto r { PyVisit(self->getNeighborsFn, visit, arg) }; r != 0) return r;
    if (const auto r { PyVisit(self->costFn, visit, arg) }; r != 0) return r;
    if (const auto r { PyVisit(self->heuristicFn, visit, arg) }; r != 0) return r;
    if (const auto r { PyVisit(self->pathCls, visit, arg) }; r != 0) return r;
    if (const auto r { PyVisit(self->minCosts, visit, arg) }; r != 0) return r;
    if (const auto r { PyVisit(self->prevMap, visit, arg) }; r != 0) return r;
    if (const auto r { PyVisit(self->visitedSet, visit, arg) }; r != 0) return r;
    if (self->state != nullptr)
    {
        for (const auto& entry : self->state->heap)
        {
            if (const auto r { PyVisit(entry.item, visit, arg) }; r != 0) return r;
            if (const auto r { PyVisit(entry.fObj, visit, arg) }; r != 0) return r;
        }
    }
    return 0;
}

/**
 * @brief FastShortestPathIter 循环 GC 清理槽，打破可能由闭包或节点回调构成的强引用环。
 */
[[nodiscard]] auto FastShortestPathIterClear(PyObjectPtr selfObj) noexcept -> int
{
    auto* self { reinterpret_cast<RawPtr<FastShortestPathIterObject>>(selfObj) };
    self->exhausted = true;
    auto* oldState { std::exchange(self->state, nullptr) };
    delete oldState;
    PyClear(self->isDestFn);
    PyClear(self->getNeighborsFn);
    PyClear(self->costFn);
    PyClear(self->heuristicFn);
    PyClear(self->pathCls);
    PyClear(self->minCosts);
    PyClear(self->prevMap);
    PyClear(self->visitedSet);
    return 0;
}

/**
 * @brief FastShortestPathIter 析构函数：先移出 GC 追踪再按 Py_CLEAR 顺序严格释放全部资源。
 */
auto FastShortestPathIterDealloc(PyObjectPtr selfObj) noexcept -> void
{
    PyObject_GC_UnTrack(selfObj);
    static_cast<void>(FastShortestPathIterClear(selfObj));
    PyObject_GC_Del(selfObj);
}

/**
 * @brief FastShortestPathIter 核心步进函数（tp_iternext），100% 等价 EA algos.shortest_path_gen 主循环。
 */
[[nodiscard]] auto FastShortestPathIterNext(PyObjectPtr selfObj) noexcept -> PyObjectPtr
{
    auto* self { reinterpret_cast<RawPtr<FastShortestPathIterObject>>(selfObj) };
    if (self->running)
    {
        PyErr_SetString(PyExc_ValueError, "generator already executing");
        return nullptr;
    }
    if (self->exhausted || self->state == nullptr)
        return nullptr;

    ShortestPathRunningGuard runGuard { self->running };

    try
    {
    auto* state { self->state };
    while (self->iterations < self->maxIterations)
    {
        if (state->heap.empty())
        {
            self->exhausted = true;
            return nullptr;
        }
        ++self->iterations;

        GraphHeapEntry top {};
        if (!state->Pop(top))
        {
            self->exhausted = true;
            return nullptr;
        }
        auto currRef { PyRef::Adopt(top.item) };
        auto fObjGuard { PyRef::Adopt(top.fObj) };
        auto* curr { currRef.Get() };

        // 1. 若堆顶为已构造的最短 Path 对象，直接 yield 返回
        if (top.isPath)
            return currRef.Release();

        // 2. 跳过已访问节点
        const auto inVisited { PySet_Contains(self->visitedSet, curr) };
        if (inVisited < 0)
        {
            self->exhausted = true;
            return nullptr;
        }
        if (inVisited != 0)
            continue;

        if (PySet_Add(self->visitedSet, curr) != 0)
        {
            self->exhausted = true;
            return nullptr;
        }

        // 3. 读取当前最小已知代价（使用 PyDict_GetItemWithError 不吞异常，缺失时显式抛 KeyError）
        auto* currCostBorrowed { PyDict_GetItemWithError(self->minCosts, curr) };
        if (currCostBorrowed == nullptr)
        {
            self->exhausted = true;
            if (PyErr_Occurred() == nullptr)
                PyErr_SetString(PyExc_KeyError, "Node missing from min_costs.");
            return nullptr;
        }
        auto currCostRef { PyRef::Borrow(currCostBorrowed) };
        CostKind currCostKind {};
        std::int64_t currCostInt {};
        double currCostFloat {};
        ClassifyCost(currCostRef.Get(), currCostKind, currCostInt, currCostFloat);

        // 4. 终点检测：匹配则回溯 Path 并重新入堆（与 EA 多路径最优排序语义 100% 一致）
        auto destRes { PyRef::Adopt(PyObject_CallFunctionObjArgs(self->isDestFn, curr, nullptr)) };
        if (!destRes)
        {
            self->exhausted = true;
            return nullptr;
        }
        const auto isDest { PyObject_IsTrue(destRes.Get()) };
        if (isDest < 0)
        {
            self->exhausted = true;
            return nullptr;
        }
        if (isDest != 0)
        {
            PyRef endEdgeRef {};
            if (self->costFn != nullptr)
            {
                endEdgeRef = PyRef::Adopt(PyObject_CallFunctionObjArgs(self->costFn, curr, PyNone(), nullptr));
                if (!endEdgeRef)
                {
                    self->exhausted = true;
                    return nullptr;
                }
            }
            CostKind totalKind {};
            std::int64_t totalInt {};
            double totalFloat {};
            PyRef totalObjRef {};
            if (!AddCosts(currCostKind, currCostInt, currCostFloat, currCostRef.Get(), endEdgeRef.Get(), 0, totalKind, totalInt, totalFloat, totalObjRef))
            {
                self->exhausted = true;
                return nullptr;
            }
            auto pathCostObj { MaterializeCost(totalKind, totalInt, totalFloat, totalObjRef.Get()) };
            if (!pathCostObj)
            {
                self->exhausted = true;
                return nullptr;
            }
            auto pathRef { PyRef::Adopt(BuildBacktrackedPath(self, curr, pathCostObj.Get())) };
            if (!pathRef)
            {
                self->exhausted = true;
                return nullptr;
            }
            if (!PushWithHeuristic(self, pathRef.Get(), curr, true, totalKind, totalInt, totalFloat, pathCostObj.Get()))
            {
                self->exhausted = true;
                return nullptr;
            }
        }

        // 5. 展开邻接后继节点并执行松弛
        auto neighborsObj { PyRef::Adopt(PyObject_CallFunctionObjArgs(self->getNeighborsFn, curr, nullptr)) };
        if (!neighborsObj)
        {
            self->exhausted = true;
            return nullptr;
        }
        auto iterRef { PyRef::Adopt(PyObject_GetIter(neighborsObj.Get())) };
        if (!iterRef)
        {
            self->exhausted = true;
            return nullptr;
        }

        while (true)
        {
            auto succRef { PyRef::Adopt(PyIter_Next(iterRef.Get())) };
            if (!succRef)
            {
                if (PyErr_Occurred() != nullptr)
                {
                    self->exhausted = true;
                    return nullptr;
                }
                break;
            }
            auto* succ { succRef.Get() };

            PyRef edgeRef {};
            if (self->costFn != nullptr)
            {
                edgeRef = PyRef::Adopt(PyObject_CallFunctionObjArgs(self->costFn, curr, succ, nullptr));
                if (!edgeRef)
                {
                    self->exhausted = true;
                    return nullptr;
                }
            }

            CostKind newKind {};
            std::int64_t newInt {};
            double newFloat {};
            PyRef newObjRef {};
            if (!AddCosts(currCostKind, currCostInt, currCostFloat, currCostRef.Get(), edgeRef.Get(), 1, newKind, newInt, newFloat, newObjRef))
            {
                self->exhausted = true;
                return nullptr;
            }

            auto* prevMinBorrowed { PyDict_GetItemWithError(self->minCosts, succ) };
            if (prevMinBorrowed == nullptr && PyErr_Occurred() != nullptr)
            {
                self->exhausted = true;
                return nullptr;
            }
            auto shouldRelax { prevMinBorrowed == nullptr };
            if (!shouldRelax)
            {
                // 保活借用指针，免疫 PyObject_RichCompareBool 内回调修改 minCosts 引发的 UAF
                auto prevMinHold { PyRef::Borrow(prevMinBorrowed) };
                CostKind prevKind {};
                std::int64_t prevInt {};
                double prevFloat {};
                ClassifyCost(prevMinHold.Get(), prevKind, prevInt, prevFloat);
                if (newKind == CostKind::ExactInt && prevKind == CostKind::ExactInt)
                {
                    shouldRelax = (newInt < prevInt);
                }
                else if (newKind != CostKind::Object && prevKind != CostKind::Object)
                {
                    const auto nv { newKind == CostKind::ExactFloat ? newFloat : static_cast<double>(newInt) };
                    const auto pv { prevKind == CostKind::ExactFloat ? prevFloat : static_cast<double>(prevInt) };
                    shouldRelax = (nv < pv);
                }
                else
                {
                    auto newCmpObj { MaterializeCost(newKind, newInt, newFloat, newObjRef.Get()) };
                    if (!newCmpObj)
                    {
                        self->exhausted = true;
                        return nullptr;
                    }
                    const auto lt { PyObject_RichCompareBool(newCmpObj.Get(), prevMinHold.Get(), pyLt) };
                    if (lt < 0)
                    {
                        self->exhausted = true;
                        return nullptr;
                    }
                    shouldRelax = (lt != 0);
                }
            }

            if (shouldRelax)
            {
                auto storeCostObj { MaterializeCost(newKind, newInt, newFloat, newObjRef.Get()) };
                if (!storeCostObj)
                {
                    self->exhausted = true;
                    return nullptr;
                }
                if (PyDict_SetItem(self->minCosts, succ, storeCostObj.Get()) != 0
                    || PyDict_SetItem(self->prevMap, succ, curr) != 0)
                {
                    self->exhausted = true;
                    return nullptr;
                }
                if (!PushWithHeuristic(self, succ, succ, false, newKind, newInt, newFloat, storeCostObj.Get()))
                {
                    self->exhausted = true;
                    return nullptr;
                }
            }
        }
    }

    self->exhausted = true;
    PyErr_Format(PyExc_RuntimeError, "get_shortest_path() exceeded the maximum %lld iterations.", self->maxIterations);
    return nullptr;
    }
    catch (const std::bad_alloc&)
    {
        self->exhausted = true;
        PyErr_NoMemory();
        return nullptr;
    }
}

/** @brief FastShortestPathIter CPython 类型对象。 */
inline PyTypeObject FastShortestPathIterType {
    { { 1, nullptr }, 0 },
    "simturbo_native_x64.FastShortestPathIter",
    static_cast<PySsize>(sizeof(FastShortestPathIterObject)),
    0,
    FastShortestPathIterDealloc,
    nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, nullptr, nullptr, nullptr,
    nullptr,
    nullptr, nullptr, nullptr, nullptr,
    tpFlagsDefaultGc,
    "BBXY C++23 native A* / Dijkstra shortest_path_gen iterator.",
    FastShortestPathIterTraverse, FastShortestPathIterClear, nullptr,
    0,
    PyObject_SelfIter,
    FastShortestPathIterNext,
    fastShortestPathMethods, nullptr, nullptr,
    nullptr, nullptr,
    nullptr, nullptr,
    0,
    nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, 0, nullptr
};

/**
 * @brief 注册 C++23 原生最短路径搜索类型。
 * @returns 成功返回 true。
 */
[[nodiscard]] inline auto ReadyFastGraphSearchTypes() noexcept -> bool
{
    return PyType_Ready(&FastShortestPathIterType) == 0;
}

/**
 * @brief 创建并初始化 C++23 原生 A* / Dijkstra 最短路径迭代器。
 * @param sources 起点字典 {node: cost} 或起点可迭代对象。
 * @param isDestFn 终点判定函数。
 * @param getNeighborsFn 邻居生成函数。
 * @param costFn 边权函数或 None。
 * @param heuristicFn 启发式函数或 None。
 * @param maxIterations 最大迭代次数。
 * @param pathCls EA algos.Path 类对象。
 * @returns 新的 FastShortestPathIter 实例（拥有引用），异常返回 nullptr。
 */
[[nodiscard]] inline auto CreateFastShortestPathIter(
    PyObjectPtr sources,
    PyObjectPtr isDestFn,
    PyObjectPtr getNeighborsFn,
    PyObjectPtr costFn,
    PyObjectPtr heuristicFn,
    long long maxIterations,
    PyObjectPtr pathCls
) -> PyObjectPtr
{
    auto* raw { PyType_GenericAlloc(&FastShortestPathIterType, 0) };
    if (raw == nullptr)
        return nullptr;

    auto objRef { PyRef::Adopt(raw) };
    auto* self { reinterpret_cast<RawPtr<FastShortestPathIterObject>>(raw) };

    self->isDestFn = isDestFn;
    PyIncRef(isDestFn);
    self->getNeighborsFn = getNeighborsFn;
    PyIncRef(getNeighborsFn);
    self->costFn = (costFn != nullptr && costFn != PyNone()) ? costFn : nullptr;
    PyIncRef(self->costFn);
    self->heuristicFn = (heuristicFn != nullptr && heuristicFn != PyNone()) ? heuristicFn : nullptr;
    PyIncRef(self->heuristicFn);
    self->pathCls = pathCls;
    PyIncRef(pathCls);
    self->minCosts = PyDict_New();
    self->prevMap = PyDict_New();
    self->visitedSet = PySet_New(nullptr);
    self->state = new (std::nothrow) ShortestPathState {};
    self->maxIterations = maxIterations;
    self->iterations = 0;
    // 构造完全成功前保持 exhausted = true，防止回调经 gc.get_objects() 留存构造失败的半成品堆继续被迭代
    self->exhausted = true;
    self->running = false;

    if (self->minCosts == nullptr || self->prevMap == nullptr || self->visitedSet == nullptr || self->state == nullptr)
    {
        if (PyErr_Occurred() == nullptr)
            PyErr_NoMemory();
        return nullptr;
    }

    self->state->heap.reserve(128);

    // 构造期亦启用重入守卫：防止用户回调经 gc.get_objects() 获取半成品迭代器并调用 close()/next() 引发 UAF 或并发破坏
    // 声明顺序位于 objRef 之后，确保任意异常退出时先恢复 running=false 再由 objRef 析构安全释放 self
    ShortestPathRunningGuard initRunGuard { self->running };

    // 填充初始起点集合并建堆（先将 sources 完整快照入私有 minCosts，防止回调中途修改外部字典引发 UAF）
    const auto isDict { PyObject_IsInstance(sources, reinterpret_cast<PyObjectPtr>(&PyDict_Type)) };
    if (isDict < 0)
        return nullptr;

    if (isDict != 0)
    {
        if (sources->obType == &PyDict_Type)
        {
            // 先拷贝 sources 快照，防止 PyDict_SetItem 内 __hash__/__eq__ 回调修改外部字典导致游标 UAF
            auto snapSourcesRef { PyRef::Adopt(PyDict_Copy(sources)) };
            if (!snapSourcesRef)
                return nullptr;
            PySsize pos {};
            PyObjectPtr key {};
            PyObjectPtr val {};
            while (PyDict_Next(snapSourcesRef.Get(), &pos, &key, &val) != 0)
            {
                auto kHold { PyRef::Borrow(key) };
                auto vHold { PyRef::Borrow(val) };
                if (PyDict_SetItem(self->minCosts, kHold.Get(), vHold.Get()) != 0)
                    return nullptr;
            }
        }
        else
        {
            // dict 子类兼容路径（两阶段：先完整消费 items() 落入私有 minCosts，兼容任意 2 元素序列，再统一建堆）
            auto itemsRef { PyRef::Adopt(PyObject_CallMethod(sources, "items", nullptr)) };
            if (!itemsRef)
                return nullptr;
            auto iterRef { PyRef::Adopt(PyObject_GetIter(itemsRef.Get())) };
            if (!iterRef)
                return nullptr;
            while (true)
            {
                auto pairRef { PyRef::Adopt(PyIter_Next(iterRef.Get())) };
                if (!pairRef)
                {
                    if (PyErr_Occurred() != nullptr)
                        return nullptr;
                    break;
                }
                PyRef kHold {};
                PyRef vHold {};
                auto* pObj { pairRef.Get() };
                if (pObj->obType == &PyTuple_Type)
                {
                    if (PyTuple_Size(pObj) != 2)
                    {
                        PyErr_SetString(PyExc_ValueError, "Expected 2-item (source, cost) pairs from sources.items().");
                        return nullptr;
                    }
                    kHold = PyRef::Borrow(PyTuple_GetItem(pObj, 0));
                    vHold = PyRef::Borrow(PyTuple_GetItem(pObj, 1));
                }
                else if (pObj->obType == &PyList_Type)
                {
                    if (PyList_Size(pObj) != 2)
                    {
                        PyErr_SetString(PyExc_ValueError, "Expected 2-item (source, cost) pairs from sources.items().");
                        return nullptr;
                    }
                    auto* kItem { PyList_GetItem(pObj, 0) };
                    auto* vItem { PyList_GetItem(pObj, 1) };
                    if (kItem == nullptr || vItem == nullptr)
                        return nullptr;
                    kHold = PyRef::Borrow(kItem);
                    vHold = PyRef::Borrow(vItem);
                }
                else
                {
                    auto pairIter { PyRef::Adopt(PyObject_GetIter(pObj)) };
                    if (!pairIter)
                        return nullptr;
                    kHold = PyRef::Adopt(PyIter_Next(pairIter.Get()));
                    if (!kHold)
                    {
                        if (PyErr_Occurred() == nullptr)
                            PyErr_SetString(PyExc_ValueError, "Expected 2-item (source, cost) pairs from sources.items().");
                        return nullptr;
                    }
                    vHold = PyRef::Adopt(PyIter_Next(pairIter.Get()));
                    if (!vHold)
                    {
                        if (PyErr_Occurred() == nullptr)
                            PyErr_SetString(PyExc_ValueError, "Expected 2-item (source, cost) pairs from sources.items().");
                        return nullptr;
                    }
                    auto extra { PyRef::Adopt(PyIter_Next(pairIter.Get())) };
                    if (extra || PyErr_Occurred() != nullptr)
                    {
                        if (PyErr_Occurred() == nullptr)
                            PyErr_SetString(PyExc_ValueError, "Expected 2-item (source, cost) pairs from sources.items().");
                        return nullptr;
                    }
                }
                if (PyDict_SetItem(self->minCosts, kHold.Get(), vHold.Get()) != 0)
                    return nullptr;
            }
        }

        // 第二阶段：从私有去重快照 self->minCosts 统一调用 heuristicFn 并建堆（免疫回调变异外部字典）
        PySsize pos {};
        PyObjectPtr key {};
        PyObjectPtr val {};
        while (PyDict_Next(self->minCosts, &pos, &key, &val) != 0)
        {
            auto kHold { PyRef::Borrow(key) };
            auto vHold { PyRef::Borrow(val) };
            CostKind cKind {};
            std::int64_t cInt {};
            double cFloat {};
            ClassifyCost(vHold.Get(), cKind, cInt, cFloat);
            if (!PushWithHeuristic(self, kHold.Get(), kHold.Get(), false, cKind, cInt, cFloat, vHold.Get()))
                return nullptr;
        }
    }
    else
    {
        auto iterRef { PyRef::Adopt(PyObject_GetIter(sources)) };
        if (!iterRef)
            return nullptr;
        auto zeroRef { PyRef::Adopt(PyLong_FromLongLong(0)) };
        if (!zeroRef)
            return nullptr;
        while (true)
        {
            auto srcRef { PyRef::Adopt(PyIter_Next(iterRef.Get())) };
            if (!srcRef)
            {
                if (PyErr_Occurred() != nullptr)
                    return nullptr;
                break;
            }
            if (PyDict_SetItem(self->minCosts, srcRef.Get(), zeroRef.Get()) != 0)
                return nullptr;
        }
        // 遵循 EA 语义：对去重后的 min_costs.items() 建初始堆（跨回调保活借用引用，保留 ExactInt(0) 类型）
        PySsize pos {};
        PyObjectPtr key {};
        PyObjectPtr val {};
        while (PyDict_Next(self->minCosts, &pos, &key, &val) != 0)
        {
            auto kHold { PyRef::Borrow(key) };
            auto vHold { PyRef::Borrow(val) };
            if (!PushWithHeuristic(self, kHold.Get(), kHold.Get(), false, CostKind::ExactInt, 0, 0.0, vHold.Get()))
                return nullptr;
        }
    }

    self->exhausted = false;
    return objRef.Release();
}
}
