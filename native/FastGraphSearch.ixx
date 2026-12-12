module;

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
 * @brief C++23 原生 A* / Dijkstra 优先队列条目（零 QueueEntry Python 对象分配）。
 */
struct GraphHeapEntry
{
    /** @brief 双精度启发式总代价 f = g + h（当 hasNumericF 为真时有效）。 */
    double fCost {};
    /** @brief 非数值代价对象兜底引用（极少数自定义代价类型时拥有 1 个引用，常规为 nullptr）。 */
    PyObjectPtr fObj {};
    /** @brief 入堆单调序号，保证相等代价时稳定有序。 */
    std::uint64_t order {};
    /** @brief 节点对象或 algos.Path 对象（本结构体拥有 1 个引用）。 */
    PyObjectPtr item {};
    /** @brief 是否为已构造的终点 Path 对象。 */
    bool isPath {};
    /** @brief 是否采用零分配双精度浮点比较快路径。 */
    bool hasNumericF { true };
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
    if (lhs.hasNumericF && rhs.hasNumericF)
    {
        // NaN 严格全序化：所有有限值严格小于 NaN，同为 NaN 时按入堆序号破平
        const auto lNan { std::isnan(lhs.fCost) };
        const auto rNan { std::isnan(rhs.fCost) };
        if (lNan != rNan)
            return rNan;
        if (!lNan && lhs.fCost != rhs.fCost)
            return lhs.fCost < rhs.fCost;
        return lhs.order < rhs.order;
    }

    auto lhsObjRef { lhs.hasNumericF ? PyRef::Adopt(PyFloat_FromDouble(lhs.fCost)) : PyRef::Borrow(lhs.fObj) };
    auto rhsObjRef { rhs.hasNumericF ? PyRef::Adopt(PyFloat_FromDouble(rhs.fCost)) : PyRef::Borrow(rhs.fObj) };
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
    return lhs.order < rhs.order;
}

/**
 * @brief 持有底层 C++ 连续二叉堆与回溯缓冲的迭代器内部状态。
 */
struct ShortestPathState
{
    /** @brief 连续内存二叉最小堆。 */
    std::vector<GraphHeapEntry> heap {};
    /** @brief 回溯路径节点临时缓冲（复用避免重复堆分配）。 */
    std::vector<PyObjectPtr> backtrackBuf {};
    /** @brief 单调递增入堆序号。 */
    std::uint64_t nextOrder {};

    /** @brief 析构时精确释放堆中残余的全部 Python 引用，保证 0 泄漏。 */
    ~ShortestPathState() noexcept
    {
        for (auto& entry : heap)
        {
            PyDecRef(entry.item);
            PyDecRef(entry.fObj);
        }
        heap.clear();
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
 * @brief 将两个 Python 代价相加（优先零分配 double 快路径，非数值无缝回退 PyNumber_Add）。
 * @param aNum a 是否为数值。
 * @param aVal a 的双精度值。
 * @param aObj a 的原始对象。
 * @param bObj b 的原始对象（可为 nullptr，表示使用默认数值 bDefault）。
 * @param bDefault 当 bObj 为 nullptr 时使用的默认增量。
 * @param outNum 输出结果是否为数值。
 * @param outVal 输出双精度结果。
 * @param outObj 当结果为非数值时写入新引用。
 * @returns 无异常返回 true。
 */
[[nodiscard]] inline auto AddCosts(
    bool aNum,
    double aVal,
    PyObjectPtr aObj,
    PyObjectPtr bObj,
    double bDefault,
    bool& outNum,
    double& outVal,
    PyRef& outObj
) noexcept -> bool
{
    auto bVal { bDefault };
    auto bNum { true };
    if (bObj != nullptr)
        bNum = TryFastExtractDouble(bObj, bVal);

    if (aNum && bNum)
    {
        outNum = true;
        outVal = aVal + bVal;
        outObj.Reset();
        return true;
    }

    auto aRef { aObj != nullptr ? PyRef::Borrow(aObj) : PyRef::Adopt(PyFloat_FromDouble(aVal)) };
    auto bRef { bObj != nullptr ? PyRef::Borrow(bObj) : PyRef::Adopt(PyFloat_FromDouble(bDefault)) };
    if (!aRef || !bRef)
        return false;

    auto sumRef { PyRef::Adopt(PyNumber_Add(aRef.Get(), bRef.Get())) };
    if (!sumRef)
        return false;

    double sumDouble {};
    if (TryFastExtractDouble(sumRef.Get(), sumDouble))
    {
        outNum = true;
        outVal = sumDouble;
        outObj.Reset();
        return true;
    }

    outNum = false;
    outVal = 0.0;
    outObj = std::move(sumRef);
    return true;
}

/**
 * @brief 计算节点启发式代价并构造堆条目压入最小堆。
 * @param self 迭代器对象。
 * @param itemObj 节点或 Path 对象（借用，内部会 PyIncRef）。
 * @param isPath 是否为 Path。
 * @param gNum g 是否为双精度数值。
 * @param gVal g 的双精度值。
 * @param gObj g 的对象引用（非数值时非空）。
 * @returns 无异常返回 true。
 */
[[nodiscard]] inline auto PushWithHeuristic(
    RawPtr<FastShortestPathIterObject> self,
    PyObjectPtr itemObj,
    PyObjectPtr heuristicNode,
    bool isPath,
    bool gNum,
    double gVal,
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

    auto fNum { true };
    auto fVal { 0.0 };
    PyRef fObj {};
    if (!AddCosts(gNum, gVal, gObj, hRef.Get(), 0.0, fNum, fVal, fObj))
        return false;

    GraphHeapEntry entry {};
    entry.fCost = fVal;
    entry.fObj = fNum ? nullptr : fObj.Release();
    entry.order = self->state->nextOrder++;
    entry.item = itemObj;
    PyIncRef(itemObj);
    entry.isPath = isPath;
    entry.hasNumericF = fNum;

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
    auto& buf { self->state->backtrackBuf };
    buf.clear();
    buf.push_back(goalNode);

    const auto maxSteps { static_cast<std::size_t>(std::max<PySsize>(PyDict_Size(self->prevMap), 0)) + 1 };
    auto* curr { goalNode };
    while (buf.size() <= maxSteps)
    {
        auto* prev { PyDict_GetItemWithError(self->prevMap, curr) };
        if (prev == nullptr)
        {
            if (PyErr_Occurred() != nullptr)
                return nullptr;
            break;
        }
        buf.push_back(prev);
        curr = prev;
    }

    const auto count { static_cast<PySsize>(buf.size()) };
    auto listRef { PyRef::Adopt(PyList_New(count)) };
    if (!listRef)
        return nullptr;

    for (PySsize i {}; i < count; ++i)
    {
        auto* node { buf[static_cast<std::size_t>(count - 1 - i)] };
        PyIncRef(node);
        PyList_SetItem(listRef.Get(), i, node);
    }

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
    delete self->state;
    self->state = nullptr;
    return ReturnPyNone();
}

/** @brief FastShortestPathIter 方法表。 */
inline PyMethodDef fastShortestPathMethods[] {
    { "close", &FastShortestPathIterClose, methNoargs, "Close iterator and release search state." },
    { nullptr, nullptr, 0, nullptr }
};

/**
 * @brief FastShortestPathIter 析构函数：遵循 Py_CLEAR 顺序严格释放全部 Python 引用与 C++ 状态对象。
 */
auto FastShortestPathIterDealloc(PyObjectPtr selfObj) noexcept -> void
{
    auto* self { reinterpret_cast<RawPtr<FastShortestPathIterObject>>(selfObj) };
    delete self->state;
    self->state = nullptr;
    PyClear(self->isDestFn);
    PyClear(self->getNeighborsFn);
    PyClear(self->costFn);
    PyClear(self->heuristicFn);
    PyClear(self->pathCls);
    PyClear(self->minCosts);
    PyClear(self->prevMap);
    PyClear(self->visitedSet);
    PyObject_Free(selfObj);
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

    struct RunningGuard final
    {
        bool& flag;
        explicit RunningGuard(bool& f) noexcept : flag { f } { flag = true; }
        ~RunningGuard() noexcept { flag = false; }
    };
    RunningGuard runGuard { self->running };

    try
    {
    auto* state { self->state };
    while (!state->heap.empty())
    {
        if (self->iterations >= self->maxIterations)
        {
            self->exhausted = true;
            PyErr_Format(PyExc_RuntimeError, "get_shortest_path() exceeded the maximum %lld iterations.", self->maxIterations);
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

        // 3. 读取当前最小已知代价（使用 PyDict_GetItemWithError 不吞异常）
        auto* currCostBorrowed { PyDict_GetItemWithError(self->minCosts, curr) };
        if (currCostBorrowed == nullptr)
        {
            self->exhausted = true;
            return nullptr;
        }
        auto currCostRef { PyRef::Borrow(currCostBorrowed) };
        double currCostVal {};
        const auto currCostNum { TryFastExtractDouble(currCostRef.Get(), currCostVal) };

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
            auto totalNum { true };
            auto totalVal { 0.0 };
            PyRef totalObjRef {};
            if (!AddCosts(currCostNum, currCostVal, currCostRef.Get(), endEdgeRef.Get(), 0.0, totalNum, totalVal, totalObjRef))
            {
                self->exhausted = true;
                return nullptr;
            }
            auto pathCostObj { totalNum ? PyRef::Adopt(PyFloat_FromDouble(totalVal)) : PyRef::Borrow(totalObjRef.Get()) };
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
            if (!PushWithHeuristic(self, pathRef.Get(), curr, true, totalNum, totalVal, pathCostObj.Get()))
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

            auto newNum { true };
            auto newVal { 0.0 };
            PyRef newObjRef {};
            if (!AddCosts(currCostNum, currCostVal, currCostRef.Get(), edgeRef.Get(), 1.0, newNum, newVal, newObjRef))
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
                double prevVal {};
                if (newNum && TryFastExtractDouble(prevMinBorrowed, prevVal))
                {
                    shouldRelax = (newVal < prevVal);
                }
                else
                {
                    auto newCmpObj { newNum ? PyRef::Adopt(PyFloat_FromDouble(newVal)) : PyRef::Borrow(newObjRef.Get()) };
                    if (!newCmpObj)
                    {
                        self->exhausted = true;
                        return nullptr;
                    }
                    const auto lt { PyObject_RichCompareBool(newCmpObj.Get(), prevMinBorrowed, pyLt) };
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
                auto storeCostObj { newNum ? PyRef::Adopt(PyFloat_FromDouble(newVal)) : PyRef::Borrow(newObjRef.Get()) };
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
                if (!PushWithHeuristic(self, succ, succ, false, newNum, newVal, storeCostObj.Get()))
                {
                    self->exhausted = true;
                    return nullptr;
                }
            }
        }
    }

    self->exhausted = true;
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
    tpFlagsDefault,
    "BBXY C++23 native A* / Dijkstra shortest_path_gen iterator.",
    nullptr, nullptr, nullptr,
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
    self->exhausted = false;
    self->running = false;

    if (self->minCosts == nullptr || self->prevMap == nullptr || self->visitedSet == nullptr || self->state == nullptr)
    {
        if (PyErr_Occurred() == nullptr)
            PyErr_NoMemory();
        return nullptr;
    }

    self->state->heap.reserve(128);
    self->state->backtrackBuf.reserve(32);

    // 填充初始起点集合并建堆（先将 sources 完整快照入私有 minCosts，防止回调中途修改外部字典引发 UAF）
    const auto isDict { PyObject_IsInstance(sources, reinterpret_cast<PyObjectPtr>(&PyDict_Type)) };
    if (isDict < 0)
        return nullptr;

    if (isDict != 0)
    {
        if (sources->obType == &PyDict_Type)
        {
            PySsize pos {};
            PyObjectPtr key {};
            PyObjectPtr val {};
            while (PyDict_Next(sources, &pos, &key, &val) != 0)
            {
                if (PyDict_SetItem(self->minCosts, key, val) != 0)
                    return nullptr;
            }
            pos = 0;
            while (PyDict_Next(self->minCosts, &pos, &key, &val) != 0)
            {
                auto kHold { PyRef::Borrow(key) };
                auto vHold { PyRef::Borrow(val) };
                double cVal {};
                const auto cNum { TryFastExtractDouble(vHold.Get(), cVal) };
                if (!PushWithHeuristic(self, kHold.Get(), kHold.Get(), false, cNum, cVal, vHold.Get()))
                    return nullptr;
            }
        }
        else
        {
            // dict 子类兼容路径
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
                if (pairRef.Get()->obType != &PyTuple_Type || PyTuple_Size(pairRef.Get()) != 2)
                {
                    PyErr_SetString(PyExc_ValueError, "Expected (source, cost) pairs from sources.items().");
                    return nullptr;
                }
                auto* key { PyTuple_GetItem(pairRef.Get(), 0) };
                auto* val { PyTuple_GetItem(pairRef.Get(), 1) };
                if (PyDict_SetItem(self->minCosts, key, val) != 0)
                    return nullptr;
                double cVal {};
                const auto cNum { TryFastExtractDouble(val, cVal) };
                if (!PushWithHeuristic(self, key, key, false, cNum, cVal, val))
                    return nullptr;
            }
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
        // 遵循 EA 语义：对去重后的 min_costs.items() 建初始堆
        PySsize pos {};
        PyObjectPtr key {};
        PyObjectPtr val {};
        while (PyDict_Next(self->minCosts, &pos, &key, &val) != 0)
        {
            if (!PushWithHeuristic(self, key, key, false, true, 0.0, val))
                return nullptr;
        }
    }

    return objRef.Release();
}
}
