module;

#include <cstddef>
#include <cstdint>
#include <vector>
#include <type_traits>

export module BBXY.SimTurbo.FastDispatch;

import BBXY.SimTurbo.CPythonAbi;

export namespace BBXY::SimTurbo
{
/**
 * @brief 原生热路径调度器使用的 CPython 驻留属性键表。
 */
struct DispatchInternedAttrs
{
    /** @brief "_key_maps" */
    PyObjectPtr attrKeyMaps {};
    /** @brief "_key_type" */
    PyObjectPtr attrKeyType {};
    /** @brief "_values" */
    PyObjectPtr attrValues {};
    /** @brief "_enumdict__unset" */
    PyObjectPtr attrEnumUnset {};
    /** @brief "safe_to_skip" */
    PyObjectPtr attrSafeToSkip {};
    /** @brief "result" */
    PyObjectPtr attrResult {};
    /** @brief "skip_safe_tests" */
    PyObjectPtr attrSkipSafeTests {};
    /** @brief "search_for_tooltip" */
    PyObjectPtr attrSearchForTooltip {};
    /** @brief "self" */
    PyObjectPtr attrSelf {};

    /**
     * @brief 校验全部驻留属性键均初始化成功。
     * @returns 全部非空返回 true。
     */
    [[nodiscard]] constexpr auto IsReady() const noexcept -> bool
    {
        return attrKeyMaps != nullptr && attrKeyType != nullptr && attrValues != nullptr
            && attrEnumUnset != nullptr && attrSafeToSkip != nullptr && attrResult != nullptr
            && attrSkipSafeTests != nullptr && attrSearchForTooltip != nullptr && attrSelf != nullptr;
    }
};

/**
 * @brief 获取并惰性初始化热路径调度驻留属性键表。
 * @returns DispatchInternedAttrs 引用。
 */
[[nodiscard]] inline auto GetDispatchAttrs() noexcept -> DispatchInternedAttrs&
{
    static DispatchInternedAttrs attrs {};
    if (attrs.attrKeyMaps == nullptr)
    {
        attrs.attrKeyMaps = PyUnicode_InternFromString("_key_maps");
        attrs.attrKeyType = PyUnicode_InternFromString("_key_type");
        attrs.attrValues = PyUnicode_InternFromString("_values");
        attrs.attrEnumUnset = PyUnicode_InternFromString("_enumdict__unset");
        attrs.attrSafeToSkip = PyUnicode_InternFromString("safe_to_skip");
        attrs.attrResult = PyUnicode_InternFromString("result");
        attrs.attrSkipSafeTests = PyUnicode_InternFromString("skip_safe_tests");
        attrs.attrSearchForTooltip = PyUnicode_InternFromString("search_for_tooltip");
        attrs.attrSelf = PyUnicode_InternFromString("self");
    }
    return attrs;
}

/**
 * @brief 校验关键字字典全部键均为精确 Python str（无自定义 str 子类 __hash__/__eq__ 覆写）。
 */
[[nodiscard]] inline auto AreAllDispatchKwKeysExactStrings(PyObjectPtr kwargs, PyTypePtr strType) noexcept -> bool
{
    PySsize pos {};
    PyObjectPtr k {};
    PyObjectPtr v {};
    while (PyDict_Next(kwargs, &pos, &k, &v) != 0)
    {
        if (k == nullptr || k->obType != strType)
            return false;
    }
    return true;
}

/**
 * @brief 零切片、零生成器地执行 CallableTestList 全部断言函数（栈快照保证 100% 迭代期间修改安全）。
 * @param listObj CallableTestList（list 子类）实例指针；传 nullptr 表示未绑定无位置参数调用，需按 CPython 3.7 单遍语义从 kwargs 提取 'self'。
 * @param args 透传位置参数元组。
 * @param kwargs 透传关键字参数字典（可为 nullptr）。
 * @returns 所有断言均真返回 Py_True，任一为假短路返回 Py_False；异常返回 nullptr。
 */
[[nodiscard]] inline auto ExecuteCallableTestList(
    PyObjectPtr listObj,
    PyObjectPtr args,
    PyObjectPtr kwargs
) noexcept -> PyObjectPtr
{
    const auto& attrs { GetDispatchAttrs() };
    PyRef selfHold {};
    PyRef kwSnap {};
    PyRef restKw {};
    PyObjectPtr kwPtr { nullptr };
    const auto needExtractSelf { listObj == nullptr };
    if (kwargs != nullptr && PyDict_Size(kwargs) > 0)
    {
        // 先完成私有快照拷贝再按 CPython 3.7 单遍语义解析，杜绝 GC 竞态、非 str 提前截断及 **kwargs 跳过 PyDict_SetItem
        kwSnap = PyRef::Adopt(PyDict_Copy(kwargs));
        if (!kwSnap)
            return nullptr;
        const auto nKwSnap { PyDict_Size(kwSnap.Get()) };
        if (nKwSnap > 0)
        {
            auto* strType { attrs.attrSelf->obType };
            if (AreAllDispatchKwKeysExactStrings(kwSnap.Get(), strType))
            {
                auto* rawSelf { PyDict_GetItemWithError(kwSnap.Get(), attrs.attrSelf) };
                if (rawSelf == nullptr && PyErr_Occurred() != nullptr)
                    return nullptr;
                if (needExtractSelf)
                {
                    if (rawSelf == nullptr)
                    {
                        PyErr_SetString(PyExc_TypeError, "CallableTestList.__call__() missing required argument 'self'.");
                        return nullptr;
                    }
                    selfHold = PyRef::Borrow(rawSelf);
                    listObj = selfHold.Get();
                    if (nKwSnap > 1)
                    {
                        if (PyDict_DelItem(kwSnap.Get(), attrs.attrSelf) != 0)
                            return nullptr;
                        kwPtr = kwSnap.Get();
                    }
                }
                else
                {
                    if (rawSelf != nullptr)
                    {
                        PyErr_SetString(PyExc_TypeError, "CallableTestList.__call__() got multiple values for argument 'self'");
                        return nullptr;
                    }
                    kwPtr = kwSnap.Get();
                }
            }
            else
            {
                PySsize pos {};
                PyObjectPtr k {};
                PyObjectPtr v {};
                while (PyDict_Next(kwSnap.Get(), &pos, &k, &v) != 0)
                {
                    if (k == nullptr || (k->obType != strType && PyType_IsSubtype(k->obType, strType) == 0))
                    {
                        PyErr_SetString(PyExc_TypeError, "CallableTestList.__call__() keywords must be strings");
                        return nullptr;
                    }
                    auto kRef { PyRef::Borrow(k) };
                    auto vRef { PyRef::Borrow(v) };
                    const auto eq {
                        (kRef.Get() == attrs.attrSelf)
                            ? 1
                            : PyObject_RichCompareBool(kRef.Get(), attrs.attrSelf, pyEq)
                    };
                    if (eq < 0)
                        return nullptr;
                    if (eq != 0)
                    {
                        if (listObj != nullptr)
                        {
                            PyErr_SetString(PyExc_TypeError, "CallableTestList.__call__() got multiple values for argument 'self'");
                            return nullptr;
                        }
                        selfHold = std::move(vRef);
                        listObj = selfHold.Get();
                        continue;
                    }
                    // 对齐 CPython 3.7 CO_VARKEYWORDS：无论绑定或未绑定，所有非 self 键均立即写入新 kwdict 触发完整哈希与碰撞校验
                    if (!restKw)
                    {
                        restKw = PyRef::Adopt(PyDict_New());
                        if (!restKw)
                            return nullptr;
                    }
                    if (PyDict_SetItem(restKw.Get(), kRef.Get(), vRef.Get()) != 0)
                        return nullptr;
                }
                kwPtr = restKw ? restKw.Get() : nullptr;
            }
        }
    }

    if (listObj == nullptr)
    {
        PyErr_SetString(PyExc_TypeError, "CallableTestList.__call__() missing required argument 'self'.");
        return nullptr;
    }
    if (PyType_IsSubtype(listObj->obType, &PyList_Type) == 0)
    {
        PyErr_SetString(PyExc_TypeError, "CallableTestList self must be a list.");
        return nullptr;
    }
    const auto n { PyList_Size(listObj) };
    if (n < 0)
        return nullptr;
    if (n == 0)
        return PyBool_FromLong(1);

    if (n == 1)
    {
        auto* item0 { PyList_GetItem(listObj, 0) };
        if (item0 == nullptr)
            return nullptr;
        auto fnRef { PyRef::Borrow(item0) };
        auto resRef { PyRef::Adopt(PyObject_Call(fnRef.Get(), args, kwPtr)) };
        if (!resRef)
            return nullptr;
        const auto truth { PyObject_IsTrue(resRef.Get()) };
        if (truth < 0)
            return nullptr;
        return PyBool_FromLong(truth != 0 ? 1 : 0);
    }

    constexpr PySsize stackCap { 16 };
    if (n <= stackCap)
    {
        // 栈内快照等价于 EA 的 self[:]，零堆分配且完全免疫回调中增删列表元素
        PyRef stackSnap[stackCap] {};
        for (PySsize i {}; i < n; ++i)
        {
            auto* item { PyList_GetItem(listObj, i) };
            if (item == nullptr)
                return nullptr;
            stackSnap[i] = PyRef::Borrow(item);
        }

        for (PySsize i {}; i < n; ++i)
        {
            auto resRef { PyRef::Adopt(PyObject_Call(stackSnap[i].Get(), args, kwPtr)) };
            if (!resRef)
                return nullptr;
            const auto truth { PyObject_IsTrue(resRef.Get()) };
            if (truth < 0)
                return nullptr;
            if (truth == 0)
                return PyBool_FromLong(0);
        }
        return PyBool_FromLong(1);
    }

    // 超过 16 项使用 PyTuple 做异常安全快照，并在 PyTuple_New 触发 GC 导致列表变长/变短时先释放未填充元组再重采收敛
    PyRef heapSnap {};
    PySsize snapLen { n };
    auto filledByTupleCtor { false };
    for (int attempt {}; ; ++attempt)
    {
        if (snapLen == 0)
            return PyBool_FromLong(1);
        if (attempt >= 8)
        {
            heapSnap = PyRef::Adopt(PyObject_CallFunctionObjArgs(
                reinterpret_cast<PyObjectPtr>(&PyTuple_Type), listObj, nullptr
            ));
            if (!heapSnap)
                return nullptr;
            snapLen = PyTuple_Size(heapSnap.Get());
            filledByTupleCtor = true;
            break;
        }
        heapSnap = PyRef::Adopt(PyTuple_New(snapLen));
        if (!heapSnap)
            return nullptr;
        const auto curLen { PyList_Size(listObj) };
        if (curLen < 0)
        {
            heapSnap.Reset();
            return nullptr;
        }
        if (curLen == snapLen)
            break;
        // 必须在下一轮 PyTuple_New / tuple(listObj) 前释放当前未填满的 <NULL> 元组，杜绝 GC 扫描悬空槽位
        heapSnap.Reset();
        snapLen = curLen;
    }
    if (!filledByTupleCtor)
    {
        for (PySsize i {}; i < snapLen; ++i)
        {
            auto* item { PyList_GetItem(listObj, i) };
            if (item == nullptr)
                return nullptr;
            PyIncRef(item);
            PyTuple_SetItem(heapSnap.Get(), i, item);
        }
    }

    for (PySsize i {}; i < snapLen; ++i)
    {
        auto* fnPtr { PyTuple_GetItem(heapSnap.Get(), i) };
        auto resRef { PyRef::Adopt(PyObject_Call(fnPtr, args, kwPtr)) };
        if (!resRef)
            return nullptr;
        const auto truth { PyObject_IsTrue(resRef.Get()) };
        if (truth < 0)
            return nullptr;
        if (truth == 0)
            return PyBool_FromLong(0);
    }
    return PyBool_FromLong(1);
}

/**
 * @brief 绑定到单个 CallableTestList 实例的轻量原生可调用对象（使用静态空闲链实现零堆分配）。
 */
struct FastBoundTestListObject
{
    /** @brief 标准 CPython 对象头。 */
    PyObject obBase;
    /** @brief 绑定的目标 CallableTestList 对象（拥有引用）。 */
    PyObjectPtr targetList;
};

/**
 * @brief FastBoundTestList 固定容量可重入静态空闲池，彻底消灭高频 tp_descr_get 堆分配。
 */
struct BoundTestListPool
{
    /** @brief 池上限（足以覆盖深层递归嵌套调用）。 */
    static constexpr std::size_t capacity { 16 };
    /** @brief 回收对象指针栈。 */
    RawPtr<FastBoundTestListObject> slots[capacity] {};
    /** @brief 当前缓存对象数量。 */
    std::size_t count {};
};

/**
 * @brief 获取全局静态绑定对象空闲池。
 * @returns BoundTestListPool 引用。
 */
[[nodiscard]] inline auto GetBoundTestListPool() noexcept -> BoundTestListPool&
{
    static BoundTestListPool pool {};
    return pool;
}

/** @brief FastBoundTestList 循环 GC 遍历槽。 */
[[nodiscard]] inline auto FastBoundTestListTraverse(
    PyObjectPtr rawSelf,
    RawPtr<VisitProc> visit,
    RawPtr<void> arg
) noexcept -> int
{
    auto* self { reinterpret_cast<RawPtr<FastBoundTestListObject>>(rawSelf) };
    return PyVisit(self->targetList, visit, arg);
}

/** @brief FastBoundTestList 循环 GC 清理槽。 */
[[nodiscard]] inline auto FastBoundTestListClear(PyObjectPtr rawSelf) noexcept -> int
{
    auto* self { reinterpret_cast<RawPtr<FastBoundTestListObject>>(rawSelf) };
    PyClear(self->targetList);
    return 0;
}

/** @brief FastBoundTestList 析构回收函数（先移出 GC 追踪再入池或 GC_Del）。 */
inline auto FastBoundTestListDealloc(PyObjectPtr rawSelf) noexcept -> void
{
    auto* self { reinterpret_cast<RawPtr<FastBoundTestListObject>>(rawSelf) };
    PyObject_GC_UnTrack(rawSelf);
    PyClear(self->targetList);

    auto& pool { GetBoundTestListPool() };
    if (pool.count < BoundTestListPool::capacity)
        pool.slots[pool.count++] = self;
    else
        PyObject_GC_Del(rawSelf);
}

/** @brief FastBoundTestList 调用入口：直接透传原始 args/kwargs，零元组切片！ */
[[nodiscard]] inline auto FastBoundTestListCall(PyObjectPtr rawSelf, PyObjectPtr args, PyObjectPtr kwargs) noexcept -> PyObjectPtr
{
    auto* self { reinterpret_cast<RawPtr<FastBoundTestListObject>>(rawSelf) };
    if (self->targetList == nullptr)
    {
        PyErr_SetString(PyExc_RuntimeError, "FastBoundTestList has been cleared by GC.");
        return nullptr;
    }
    return ExecuteCallableTestList(self->targetList, args, kwargs);
}

/**
 * @brief 获取 FastBoundTestList 类型对象。
 * @returns PyTypePtr。
 */
[[nodiscard]] inline auto GetFastBoundTestListType() noexcept -> PyTypePtr
{
    static PyTypeObject typeObj {
        .obBase = { { 1, nullptr }, 0 },
        .tpName = "simturbo_native_x64.FastBoundTestList",
        .tpBasicsize = static_cast<PySsize>(sizeof(FastBoundTestListObject)),
        .tpItemsize = 0,
        .tpDealloc = &FastBoundTestListDealloc,
        .tpCall = &FastBoundTestListCall,
        .tpFlags = tpFlagsDefaultGc,
        .tpDoc = "BBXY C++23 zero-alloc bound CallableTestList invoker.",
        .tpTraverse = &FastBoundTestListTraverse,
        .tpClear = &FastBoundTestListClear
    };
    return &typeObj;
}

/**
 * @brief 挂载到 CallableTestList.__call__ 的无状态原生描述符对象。
 */
struct FastCallableTestListDescrObject
{
    /** @brief 标准 CPython 对象头。 */
    PyObject obBase;
};

/** @brief FastCallableTestListDescr 析构函数。 */
inline auto FastCallableTestListDescrDealloc(PyObjectPtr rawSelf) noexcept -> void
{
    PyObject_Free(rawSelf);
}

/** @brief 描述符绑定协议：从静态空闲池弹出 FastBoundTestList，零堆分配绑定目标列表。 */
[[nodiscard]] inline auto FastCallableTestListDescrGet(PyObjectPtr self, PyObjectPtr obj, PyObjectPtr /*type*/) noexcept -> PyObjectPtr
{
    if (obj == nullptr || obj == PyNone())
    {
        PyIncRef(self);
        return self;
    }

    auto& pool { GetBoundTestListPool() };
    RawPtr<FastBoundTestListObject> bound {};
    auto fromPool { false };
    if (pool.count > 0)
    {
        bound = pool.slots[--pool.count];
        bound->obBase.obRefcnt = 1;
        bound->obBase.obType = GetFastBoundTestListType();
        fromPool = true;
    }
    else
    {
        auto* raw { PyType_GenericAlloc(GetFastBoundTestListType(), 0) };
        if (raw == nullptr)
            return nullptr;
        bound = reinterpret_cast<RawPtr<FastBoundTestListObject>>(raw);
    }

    PyIncRef(obj);
    bound->targetList = obj;
    if (fromPool)
        PyObject_GC_Track(bound);
    return reinterpret_cast<PyObjectPtr>(bound);
}

/** @brief 支持以非绑定方式直接调用 CallableTestList.__call__(inst, *args, **kwargs) 或 self=inst。 */
[[nodiscard]] inline auto FastCallableTestListUnboundCall(PyObjectPtr /*self*/, PyObjectPtr args, PyObjectPtr kwargs) noexcept -> PyObjectPtr
{
    const auto argc { PyTuple_Size(args) };
    if (argc < 1)
        return ExecuteCallableTestList(nullptr, args, kwargs);
    auto* listObj { PyTuple_GetItem(args, 0) };
    auto subArgs { PyRef::Adopt(PyTuple_New(argc - 1)) };
    if (!subArgs)
        return nullptr;
    for (PySsize i { 1 }; i < argc; ++i)
    {
        auto* item { PyTuple_GetItem(args, i) };
        PyIncRef(item);
        PyTuple_SetItem(subArgs.Get(), i - 1, item);
    }
    return ExecuteCallableTestList(listObj, subArgs.Get(), kwargs);
}

/** @brief 标记属性 _simturbo_l2_fast_test_list。 */
[[nodiscard]] inline auto FastDispatchGetMarker(PyObjectPtr, RawPtr<void>) noexcept -> PyObjectPtr
{
    return PyBool_FromLong(1);
}

/** @brief FastCallableTestListDescr 属性表。 */
inline PyGetSetDef fastTestListDescrGetSet[] {
    { "_simturbo_l2_fast_test_list", &FastDispatchGetMarker, nullptr, "SimTurbo L2.3 native marker.", nullptr },
    { nullptr, nullptr, nullptr, nullptr, nullptr }
};

/**
 * @brief 获取 FastCallableTestListDescr 类型对象。
 * @returns PyTypePtr。
 */
[[nodiscard]] inline auto GetFastCallableTestListDescrType() noexcept -> PyTypePtr
{
    static PyTypeObject typeObj {
        .obBase = { { 1, nullptr }, 0 },
        .tpName = "simturbo_native_x64.FastCallableTestListCall",
        .tpBasicsize = static_cast<PySsize>(sizeof(FastCallableTestListDescrObject)),
        .tpItemsize = 0,
        .tpDealloc = &FastCallableTestListDescrDealloc,
        .tpCall = &FastCallableTestListUnboundCall,
        .tpFlags = tpFlagsDefault,
        .tpDoc = "BBXY C++23 native CallableTestList.__call__ descriptor.",
        .tpGetset = fastTestListDescrGetSet,
        .tpDescrGet = &FastCallableTestListDescrGet
    };
    return &typeObj;
}

/**
 * @brief 工厂函数：构造 CallableTestList.__call__ 原生描述符实例。
 * @returns 拥有引用的新描述符对象。
 */
[[nodiscard]] inline auto CreateFastCallableTestListDescr() noexcept -> PyObjectPtr
{
    return PyType_GenericAlloc(GetFastCallableTestListDescrType(), 0);
}

/**
 * @brief 原生 C++23 实现 sims4.collections.enumdict.items()：单次 C 扫描并返回标准 C list_iterator。
 * @param enumDictObj enumdict 实例指针。
 * @returns 支持 for 循环与 next() 的 C 迭代器对象；异常返回 nullptr。
 */
[[nodiscard]] inline auto FastEnumDictItems(PyObjectPtr enumDictObj) noexcept -> PyObjectPtr
{
    const auto& attrs { GetDispatchAttrs() };
    auto keyMapsRef { PyRef::Adopt(PyObject_GetAttr(enumDictObj, attrs.attrKeyMaps)) };
    if (!keyMapsRef)
        return nullptr;
    auto keyTypeRef { PyRef::Adopt(PyObject_GetAttr(enumDictObj, attrs.attrKeyType)) };
    if (!keyTypeRef)
        return nullptr;
    auto valuesRef { PyRef::Adopt(PyObject_GetAttr(enumDictObj, attrs.attrValues)) };
    if (!valuesRef)
        return nullptr;
    auto unsetRef { PyRef::Adopt(PyObject_GetAttr(enumDictObj, attrs.attrEnumUnset)) };
    if (!unsetRef)
        return nullptr;

    if (PyType_IsSubtype(keyMapsRef.Get()->obType, &PyDict_Type) == 0)
    {
        PyErr_SetString(PyExc_TypeError, "enumdict._key_maps must be a dict.");
        return nullptr;
    }
    if (PyType_IsSubtype(valuesRef.Get()->obType, &PyList_Type) == 0)
    {
        PyErr_SetString(PyExc_TypeError, "enumdict._values must be a list.");
        return nullptr;
    }

    auto* keyMap { PyDict_GetItemWithError(keyMapsRef.Get(), keyTypeRef.Get()) };
    if (keyMap == nullptr)
    {
        if (PyErr_Occurred() == nullptr)
            PyErr_SetString(PyExc_KeyError, "enumdict _key_type not found in _key_maps.");
        return nullptr;
    }
    if (PyType_IsSubtype(keyMap->obType, &PyDict_Type) == 0)
    {
        PyErr_SetString(PyExc_TypeError, "enumdict key map entry must be a dict.");
        return nullptr;
    }

    // 小表先在持有 GIL、无 Python 回调的区间收集命中，再创建 Python 对象。
    // 只接受精确 int 索引，避免转换钩子修改容器。其余情形走下方字典快照。
    constexpr PySsize smallLimit { 32 };
    const auto mapSize { PyDict_Size(keyMap) };
    if (mapSize < 0)
        return nullptr;
    if (mapSize <= smallLimit)
    {
        // 只初始化实际命中的槽位。快照阶段不会分配 Python 对象。
        PyObjectPtr keys[smallLimit];
        PyObjectPtr values[smallLimit];
        const auto length { PyList_Size(valuesRef.Get()) };
        if (length < 0)
            return nullptr;
        PySsize count {};
        PySsize cursor {};
        PyObjectPtr key {};
        PyObjectPtr index {};
        auto exactIndices { true };
        while (PyDict_Next(keyMap, &cursor, &key, &index))
        {
            if (index->obType != &PyLong_Type)
            {
                exactIndices = false;
                break;
            }
            const auto offset { PyLong_AsLongLong(index) };
            if (offset == -1 && PyErr_Occurred())
                return nullptr;
            if (offset < 0 || offset >= length)
                continue;
            auto* value { PyList_GetItem(valuesRef.Get(), static_cast<PySsize>(offset)) };
            if (!value)
                return nullptr;
            if (value != unsetRef.Get())
            {
                keys[count] = key;
                values[count++] = value;
            }
        }
        if (exactIndices)
        {
            // 分配元组可能触发 GC。保活全部命中项，失败时只释放还未移交的引用。
            struct Snapshot
            {
                /** @brief 尚未移交的首项。 */
                PySsize first;
                /** @brief 已保活的键值对数量。 */
                PySsize size;
                /** @brief 键引用数组。 */
                std::add_pointer_t<PyObjectPtr> keys;
                /** @brief 值引用数组。 */
                std::add_pointer_t<PyObjectPtr> values;
                /** @brief 清理异常出口尚未转移给元组的引用。 */
                ~Snapshot() noexcept
                {
                    for (; first < size; ++first)
                    {
                        PyDecRef(keys[first]);
                        PyDecRef(values[first]);
                    }
                }
            };
            for (PySsize i {}; i < count; ++i)
            {
                PyIncRef(keys[i]);
                PyIncRef(values[i]);
            }
            Snapshot held { 0, count, keys, values };
            auto result { PyRef::Adopt(PyList_New(0)) };
            if (!result)
                return nullptr;
            for (PySsize i {}; i < count; ++i)
            {
                auto pair { PyRef::Adopt(PyTuple_New(2)) };
                if (!pair)
                    return nullptr;
                PyTuple_SetItem(pair.Get(), 0, keys[i]);
                PyTuple_SetItem(pair.Get(), 1, values[i]);
                ++held.first;
                if (PyList_Append(result.Get(), pair.Get()) != 0)
                    return nullptr;
            }
            return PyObject_GetIter(result.Get());
        }
    }

    // 保活借用指针 keyMap 后再拷贝快照，防止 PyDict_Copy/PyLong_AsLongLong 触发 GC 回调清空 _key_maps 引发 UAF
    auto keyMapHold { PyRef::Borrow(keyMap) };
    auto keyMapSnap { PyRef::Adopt(PyDict_Copy(keyMapHold.Get())) };
    if (!keyMapSnap)
        return nullptr;

    auto* valuesList { valuesRef.Get() };
    auto* unsetSentinel { unsetRef.Get() };
    if (PyList_Size(valuesList) < 0)
        return nullptr;

    auto outList { PyRef::Adopt(PyList_New(0)) };
    if (!outList)
        return nullptr;

    PySsize pos {};
    PyObjectPtr k {};
    PyObjectPtr idxObj {};
    while (PyDict_Next(keyMapSnap.Get(), &pos, &k, &idxObj) != 0)
    {
        auto kHold { PyRef::Borrow(k) };
        auto idxHold { PyRef::Borrow(idxObj) };
        const auto idx { PyLong_AsLongLong(idxHold.Get()) };
        if (idx == -1 && PyErr_Occurred() != nullptr)
            return nullptr;
        const auto curValLen { PyList_Size(valuesList) };
        if (curValLen < 0)
            return nullptr;
        if (idx < 0 || idx >= curValLen)
            continue;
        auto* val { PyList_GetItem(valuesList, static_cast<PySsize>(idx)) };
        if (val == nullptr)
            return nullptr;
        if (val != unsetSentinel)
        {
            auto valHold { PyRef::Borrow(val) };
            auto pair { PyRef::Adopt(PyTuple_New(2)) };
            if (!pair)
                return nullptr;
            PyTuple_SetItem(pair.Get(), 0, kHold.Release());
            PyTuple_SetItem(pair.Get(), 1, valHold.Release());
            if (PyList_Append(outList.Get(), pair.Get()) != 0)
                return nullptr;
        }
    }

    return PyObject_GetIter(outList.Get());
}

/**
 * @brief 挂载到 enumdict.items 的无状态原生描述符对象（直接省去外层 Python 包装帧）。
 */
struct FastEnumDictItemsDescrObject
{
    /** @brief 标准 CPython 对象头。 */
    PyObject obBase;
};

/** @brief FastEnumDictItemsDescr 析构函数。 */
inline auto FastEnumDictItemsDescrDealloc(PyObjectPtr rawSelf) noexcept -> void
{
    PyObject_Free(rawSelf);
}

/** @brief 描述符绑定协议。 */
[[nodiscard]] inline auto FastEnumDictItemsDescrGet(PyObjectPtr self, PyObjectPtr obj, PyObjectPtr /*type*/) noexcept -> PyObjectPtr
{
    if (obj == nullptr || obj == PyNone())
    {
        PyIncRef(self);
        return self;
    }
    return PyMethod_New(self, obj);
}

/** @brief FastEnumDictItemsDescr 调用入口（单遍 CPython 3.7 语义，兼容位置参数、关键字 self=inst 及自定义 str 子类键 __eq__ 异常传播）。 */
[[nodiscard]] inline auto FastEnumDictItemsCall(PyObjectPtr /*self*/, PyObjectPtr args, PyObjectPtr kwargs) noexcept -> PyObjectPtr
{
    const auto argc { PyTuple_Size(args) };
    const auto nKw { kwargs != nullptr ? PyDict_Size(kwargs) : PySsize { 0 } };
    if (argc == 1 && nKw == 0)
        return FastEnumDictItems(PyTuple_GetItem(args, 0));

    if (nKw > 0)
    {
        const auto& attrs { GetDispatchAttrs() };
        auto kwSnap { PyRef::Adopt(PyDict_Copy(kwargs)) };
        if (!kwSnap)
            return nullptr;
        const auto nKwSnap { PyDict_Size(kwSnap.Get()) };
        if (nKwSnap > 0)
        {
            auto* strType { attrs.attrSelf->obType };
            if (argc == 0 && nKwSnap == 1 && AreAllDispatchKwKeysExactStrings(kwSnap.Get(), strType))
            {
                auto* rawSelf { PyDict_GetItemWithError(kwSnap.Get(), attrs.attrSelf) };
                if (rawSelf == nullptr)
                {
                    if (PyErr_Occurred() != nullptr)
                        return nullptr;
                    PyErr_SetString(PyExc_TypeError, "enumdict.items() got an unexpected keyword argument.");
                    return nullptr;
                }
                auto selfHold { PyRef::Borrow(rawSelf) };
                return FastEnumDictItems(selfHold.Get());
            }

            // 单遍遍历（统一承接 str 子类 / 非 str / 精确 str 报错）：按字典序首键即精确短路，100% 对齐 CPython 3.7
            PyRef selfHold {};
            auto seenSelf { argc >= 1 };
            PySsize pos {};
            PyObjectPtr k {};
            PyObjectPtr v {};
            while (PyDict_Next(kwSnap.Get(), &pos, &k, &v) != 0)
            {
                if (k == nullptr || (k->obType != strType && PyType_IsSubtype(k->obType, strType) == 0))
                {
                    PyErr_SetString(PyExc_TypeError, "enumdict.items() keywords must be strings");
                    return nullptr;
                }
                auto kRef { PyRef::Borrow(k) };
                auto vRef { PyRef::Borrow(v) };
                const auto eq {
                    (kRef.Get() == attrs.attrSelf) ? 1 : PyObject_RichCompareBool(kRef.Get(), attrs.attrSelf, pyEq)
                };
                if (eq < 0)
                    return nullptr;
                if (eq != 0)
                {
                    if (seenSelf)
                    {
                        PyErr_SetString(PyExc_TypeError, "enumdict.items() got multiple values for argument 'self'.");
                        return nullptr;
                    }
                    seenSelf = true;
                    selfHold = std::move(vRef);
                    continue;
                }
                PyErr_SetString(PyExc_TypeError, "enumdict.items() got an unexpected keyword argument.");
                return nullptr;
            }
            if (argc == 0 && selfHold)
                return FastEnumDictItems(selfHold.Get());
            PyErr_SetString(PyExc_TypeError, "enumdict.items() takes exactly one argument (self).");
            return nullptr;
        }
        if (argc == 1)
            return FastEnumDictItems(PyTuple_GetItem(args, 0));
    }

    PyErr_SetString(PyExc_TypeError, "enumdict.items() takes exactly one argument (self).");
    return nullptr;
}

/** @brief FastEnumDictItemsDescr 属性表。 */
inline PyGetSetDef fastEnumItemsDescrGetSet[] {
    { "_simturbo_l2_fast_enum_items", &FastDispatchGetMarker, nullptr, "SimTurbo L2.3 native marker.", nullptr },
    { nullptr, nullptr, nullptr, nullptr, nullptr }
};

/**
 * @brief 获取 FastEnumDictItemsDescr 类型对象。
 * @returns PyTypePtr。
 */
[[nodiscard]] inline auto GetFastEnumDictItemsDescrType() noexcept -> PyTypePtr
{
    static PyTypeObject typeObj {
        .obBase = { { 1, nullptr }, 0 },
        .tpName = "simturbo_native_x64.FastEnumDictItems",
        .tpBasicsize = static_cast<PySsize>(sizeof(FastEnumDictItemsDescrObject)),
        .tpItemsize = 0,
        .tpDealloc = &FastEnumDictItemsDescrDealloc,
        .tpCall = &FastEnumDictItemsCall,
        .tpFlags = tpFlagsDefault,
        .tpDoc = "BBXY C++23 native enumdict.items() descriptor.",
        .tpGetset = fastEnumItemsDescrGetSet,
        .tpDescrGet = &FastEnumDictItemsDescrGet
    };
    return &typeObj;
}

/**
 * @brief 工厂函数：构造 enumdict.items 原生描述符实例。
 * @returns 拥有引用的新描述符对象。
 */
[[nodiscard]] inline auto CreateFastEnumDictItemsDescr() noexcept -> PyObjectPtr
{
    return PyType_GenericAlloc(GetFastEnumDictItemsDescrType(), 0);
}

// ============================================================================
// L2.4 新增 1：FastAttrProperty（单跳零帧原生属性描述符，如 Sim.sim_info）
// ============================================================================

/**
 * @brief C 级单跳属性描述符：读取时零 Python 栈帧直取底层槽位，写入时完整透传原 setter。
 */
struct FastAttrPropertyObject
{
    /** @brief 标准 CPython 对象头。 */
    PyObject obBase;
    /** @brief 驻留的底层属性名（如 "_sim_info"，拥有引用）。 */
    PyObjectPtr attrName;
    /** @brief 异常回退原 getter（可为 nullptr，拥有引用）。 */
    PyObjectPtr origGetter;
    /** @brief 原 setter（可为 nullptr，拥有引用）。 */
    PyObjectPtr origSetter;
};

/** @brief FastAttrProperty 循环 GC 遍历槽。 */
[[nodiscard]] inline auto FastAttrPropertyTraverse(
    PyObjectPtr rawSelf,
    RawPtr<VisitProc> visit,
    RawPtr<void> arg
) noexcept -> int
{
    auto* self { reinterpret_cast<RawPtr<FastAttrPropertyObject>>(rawSelf) };
    if (const auto r { PyVisit(self->attrName, visit, arg) }; r != 0) return r;
    if (const auto r { PyVisit(self->origGetter, visit, arg) }; r != 0) return r;
    if (const auto r { PyVisit(self->origSetter, visit, arg) }; r != 0) return r;
    return 0;
}

/** @brief FastAttrProperty 循环 GC 清理槽。 */
[[nodiscard]] inline auto FastAttrPropertyClear(PyObjectPtr rawSelf) noexcept -> int
{
    auto* self { reinterpret_cast<RawPtr<FastAttrPropertyObject>>(rawSelf) };
    PyClear(self->attrName);
    PyClear(self->origGetter);
    PyClear(self->origSetter);
    return 0;
}

/** @brief FastAttrProperty 析构函数（遵循循环 GC 销毁顺序）。 */
inline auto FastAttrPropertyDealloc(PyObjectPtr rawSelf) noexcept -> void
{
    PyObject_GC_UnTrack(rawSelf);
    static_cast<void>(FastAttrPropertyClear(rawSelf));
    PyObject_GC_Del(rawSelf);
}

/** @brief FastAttrProperty 读取协议：有 origGetter 时零回调直取静态属性（遇 @property 0 预读直接回退杜绝双重求值）。 */
[[nodiscard]] inline auto FastAttrPropertyDescrGet(PyObjectPtr rawSelf, PyObjectPtr obj, PyObjectPtr /*type*/) noexcept -> PyObjectPtr
{
    if (obj == nullptr || obj == PyNone())
    {
        PyIncRef(rawSelf);
        return rawSelf;
    }
    auto* self { reinterpret_cast<RawPtr<FastAttrPropertyObject>>(rawSelf) };
    if (self->attrName == nullptr)
    {
        PyErr_SetString(PyExc_RuntimeError, "FastAttrProperty has been cleared by GC.");
        return nullptr;
    }
    if (self->origGetter != nullptr)
    {
        PyRef valRef {};
        if (TryPeekStaticInstanceAttr(obj, self->attrName, valRef, false))
            return valRef.Release();
        if (PyErr_Occurred() != nullptr)
            return nullptr;
        return PyObject_CallFunctionObjArgs(self->origGetter, obj, nullptr);
    }
    return PyObject_GetAttr(obj, self->attrName);
}

/** @brief FastAttrProperty 写入协议：100% 透传原 setter（保留 update_rig 等全部副作用）。 */
[[nodiscard]] inline auto FastAttrPropertyDescrSet(PyObjectPtr rawSelf, PyObjectPtr obj, PyObjectPtr value) noexcept -> int
{
    auto* self { reinterpret_cast<RawPtr<FastAttrPropertyObject>>(rawSelf) };
    if (value == nullptr)
    {
        PyErr_SetString(PyExc_AttributeError, "can't delete attribute");
        return -1;
    }
    if (self->origSetter == nullptr)
    {
        PyErr_SetString(PyExc_AttributeError, "can't set attribute");
        return -1;
    }
    auto resRef { PyRef::Adopt(PyObject_CallFunctionObjArgs(self->origSetter, obj, value, nullptr)) };
    return resRef ? 0 : -1;
}

/** @brief FastAttrProperty 类型对象。 */
[[nodiscard]] inline auto GetFastAttrPropertyType() noexcept -> PyTypePtr
{
    static PyTypeObject typeObj {
        .obBase = { { 1, nullptr }, 0 },
        .tpName = "simturbo_native_x64.FastAttrProperty",
        .tpBasicsize = static_cast<PySsize>(sizeof(FastAttrPropertyObject)),
        .tpItemsize = 0,
        .tpDealloc = &FastAttrPropertyDealloc,
        .tpFlags = tpFlagsDefaultGc,
        .tpDoc = "BBXY C++23 zero-frame single-hop property descriptor.",
        .tpTraverse = &FastAttrPropertyTraverse,
        .tpClear = &FastAttrPropertyClear,
        .tpDescrGet = &FastAttrPropertyDescrGet,
        .tpDescrSet = &FastAttrPropertyDescrSet
    };
    return &typeObj;
}

/**
 * @brief 工厂函数：构造单跳零帧属性描述符。
 * @param attrNameCstr 底层属性名 C 字符串（如 "_sim_info"）。
 * @param origGetter 原 getter 函数或 None。
 * @param origSetter 原 setter 函数或 None。
 * @returns 拥有引用的新描述符对象。
 */
[[nodiscard]] inline auto CreateFastAttrProperty(
    RawPtr<const char> attrNameCstr,
    PyObjectPtr origGetter,
    PyObjectPtr origSetter
) noexcept -> PyObjectPtr
{
    auto* raw { PyType_GenericAlloc(GetFastAttrPropertyType(), 0) };
    if (raw == nullptr)
        return nullptr;
    auto* self { reinterpret_cast<RawPtr<FastAttrPropertyObject>>(raw) };
    self->attrName = PyUnicode_InternFromString(attrNameCstr);
    if (self->attrName == nullptr)
    {
        PyDecRef(raw);
        return nullptr;
    }
    self->origGetter = (origGetter != nullptr && origGetter != PyNone()) ? origGetter : nullptr;
    PyIncRef(self->origGetter);
    self->origSetter = (origSetter != nullptr && origSetter != PyNone()) ? origSetter : nullptr;
    PyIncRef(self->origSetter);
    return raw;
}

// ============================================================================
// L2.4 新增 2：FastChainedAttrDescr（两跳零帧直通描述符，如 HasSimInfoBasicMixin.species）
// ============================================================================

/**
 * @brief C 级两跳属性直通描述符：obj.attr1.attr2 零 Python 栈帧直取，非标准对象自动回退 origGetter。
 */
struct FastChainedAttrDescrObject
{
    /** @brief 标准 CPython 对象头。 */
    PyObject obBase;
    /** @brief 第一跳驻留属性名（如 "_sim_info"，拥有引用）。 */
    PyObjectPtr attrFirst;
    /** @brief 第二跳驻留属性名（如 "_species"，拥有引用）。 */
    PyObjectPtr attrSecond;
    /** @brief 非标准对象或异常回退原 getter（拥有引用）。 */
    PyObjectPtr origGetter;
};

/** @brief 只读数据描述符通用写入/删除拒绝回调（保留原 @property 数据描述符语义）。 */
inline auto FastReadOnlyDescrSet(PyObjectPtr, PyObjectPtr, PyObjectPtr value) noexcept -> int
{
    PyErr_SetString(PyExc_AttributeError, value == nullptr ? "can't delete attribute" : "can't set attribute");
    return -1;
}

/** @brief FastChainedAttrDescr 循环 GC 遍历槽。 */
[[nodiscard]] inline auto FastChainedAttrDescrTraverse(
    PyObjectPtr rawSelf,
    RawPtr<VisitProc> visit,
    RawPtr<void> arg
) noexcept -> int
{
    auto* self { reinterpret_cast<RawPtr<FastChainedAttrDescrObject>>(rawSelf) };
    if (const auto r { PyVisit(self->attrFirst, visit, arg) }; r != 0) return r;
    if (const auto r { PyVisit(self->attrSecond, visit, arg) }; r != 0) return r;
    if (const auto r { PyVisit(self->origGetter, visit, arg) }; r != 0) return r;
    return 0;
}

/** @brief FastChainedAttrDescr 循环 GC 清理槽。 */
[[nodiscard]] inline auto FastChainedAttrDescrClear(PyObjectPtr rawSelf) noexcept -> int
{
    auto* self { reinterpret_cast<RawPtr<FastChainedAttrDescrObject>>(rawSelf) };
    PyClear(self->attrFirst);
    PyClear(self->attrSecond);
    PyClear(self->origGetter);
    return 0;
}

/** @brief FastChainedAttrDescr 析构函数（遵循循环 GC 销毁顺序）。 */
inline auto FastChainedAttrDescrDealloc(PyObjectPtr rawSelf) noexcept -> void
{
    PyObject_GC_UnTrack(rawSelf);
    static_cast<void>(FastChainedAttrDescrClear(rawSelf));
    PyObject_GC_Del(rawSelf);
}

/** @brief FastChainedAttrDescr 读取协议：有 origGetter 时两跳纯 C 零回调直通，失败 0 预读直接回退原 getter。 */
[[nodiscard]] inline auto FastChainedAttrDescrGet(PyObjectPtr rawSelf, PyObjectPtr obj, PyObjectPtr /*type*/) noexcept -> PyObjectPtr
{
    if (obj == nullptr || obj == PyNone())
    {
        PyIncRef(rawSelf);
        return rawSelf;
    }
    auto* self { reinterpret_cast<RawPtr<FastChainedAttrDescrObject>>(rawSelf) };
    if (self->attrFirst == nullptr || self->attrSecond == nullptr)
    {
        PyErr_SetString(PyExc_RuntimeError, "FastChainedAttrDescr has been cleared by GC.");
        return nullptr;
    }
    if (self->origGetter != nullptr)
    {
        PyRef midRef {};
        if (TryPeekStaticInstanceAttr(obj, self->attrFirst, midRef, false) && midRef.Get() != PyNone())
        {
            PyRef leafRef {};
            if (TryPeekStaticInstanceAttr(midRef.Get(), self->attrSecond, leafRef, false))
                return leafRef.Release();
        }
        if (PyErr_Occurred() != nullptr)
            return nullptr;
        return PyObject_CallFunctionObjArgs(self->origGetter, obj, nullptr);
    }
    auto midRef { PyRef::Adopt(PyObject_GetAttr(obj, self->attrFirst)) };
    if (midRef && midRef.Get() != PyNone())
    {
        auto* leaf { PyObject_GetAttr(midRef.Get(), self->attrSecond) };
        if (leaf != nullptr)
            return leaf;
    }
    if (PyErr_Occurred() != nullptr)
        return nullptr;
    PyErr_SetString(PyExc_AttributeError, "chained attribute lookup failed.");
    return nullptr;
}

/** @brief FastChainedAttrDescr 类型对象。 */
[[nodiscard]] inline auto GetFastChainedAttrDescrType() noexcept -> PyTypePtr
{
    static PyTypeObject typeObj {
        .obBase = { { 1, nullptr }, 0 },
        .tpName = "simturbo_native_x64.FastChainedAttrDescr",
        .tpBasicsize = static_cast<PySsize>(sizeof(FastChainedAttrDescrObject)),
        .tpItemsize = 0,
        .tpDealloc = &FastChainedAttrDescrDealloc,
        .tpFlags = tpFlagsDefaultGc,
        .tpDoc = "BBXY C++23 zero-frame two-hop attribute descriptor with safe fallback.",
        .tpTraverse = &FastChainedAttrDescrTraverse,
        .tpClear = &FastChainedAttrDescrClear,
        .tpDescrGet = &FastChainedAttrDescrGet,
        .tpDescrSet = &FastReadOnlyDescrSet
    };
    return &typeObj;
}

/**
 * @brief 工厂函数：构造两跳零帧直通描述符。
 * @param attr1 第一跳属性名。
 * @param attr2 第二跳属性名。
 * @param origGetter 回退原 getter。
 * @returns 拥有引用的新描述符对象。
 */
[[nodiscard]] inline auto CreateFastChainedAttrDescr(
    RawPtr<const char> attr1,
    RawPtr<const char> attr2,
    PyObjectPtr origGetter
) noexcept -> PyObjectPtr
{
    auto* raw { PyType_GenericAlloc(GetFastChainedAttrDescrType(), 0) };
    if (raw == nullptr)
        return nullptr;
    auto* self { reinterpret_cast<RawPtr<FastChainedAttrDescrObject>>(raw) };
    self->attrFirst = PyUnicode_InternFromString(attr1);
    if (self->attrFirst == nullptr)
    {
        PyDecRef(raw);
        return nullptr;
    }
    self->attrSecond = PyUnicode_InternFromString(attr2);
    if (self->attrSecond == nullptr)
    {
        PyDecRef(raw);
        return nullptr;
    }
    self->origGetter = (origGetter != nullptr && origGetter != PyNone()) ? origGetter : nullptr;
    PyIncRef(self->origGetter);
    return raw;
}

// ============================================================================
// L2.4 新增 3：256 槽 O(1) 枚举直映表（消灭 SimInfoBaseWrapper.age & sim.age 57万次 enum.__call__）
// ============================================================================

/** @brief 枚举直映查找表容量（完整覆盖 EA Age 1..128 及小型 IntEnum 枚举域）。 */
inline constexpr std::size_t enumLutSize { 256 };

/**
 * @brief 判断类型是否可安全用于 O(1) 整数枚举 LUT 查表（仅允许精确 int 及未覆写 __eq__/__hash__ 的非 bool int 子类）。
 */
[[nodiscard]] inline auto IsSafeIntForEnumLut(PyTypePtr tp) noexcept -> bool
{
    if (tp == &PyLong_Type)
        return true;
    if (tp == PyTrue()->obType || PyType_IsSubtype(tp, &PyLong_Type) == 0)
        return false;
    return tp->tpRichcompare == PyLong_Type.tpRichcompare && tp->tpHash == PyLong_Type.tpHash;
}

/**
 * @brief 从 Python Enum/IntEnum 类构建 256 槽 O(1) 整数->枚举成员直映表。
 * @param enumCls 目标枚举类。
 * @param lut 目标 256 槽指针数组（写入新拥有引用）。
 * @returns 填充的成员数（异常返回 -1）。
 */
[[nodiscard]] inline auto PopulateEnumLut(PyObjectPtr enumCls, RawPtr<PyObjectPtr> lut) noexcept -> int
{
    for (std::size_t i {}; i < enumLutSize; ++i)
        lut[i] = nullptr;

    auto iterRef { PyRef::Adopt(PyObject_GetIter(enumCls)) };
    if (!iterRef)
    {
        PyErr_Clear();
        return 0;
    }
    auto probeDict { PyRef::Adopt(PyDict_New()) };
    if (!probeDict)
    {
        PyErr_Clear();
        return 0;
    }
    int filled {};
    while (true)
    {
        auto itemRef { PyRef::Adopt(PyIter_Next(iterRef.Get())) };
        if (!itemRef)
        {
            if (PyErr_Occurred() != nullptr)
                PyErr_Clear();
            break;
        }
        // CPython 3.7 PyLong_AsLongLong 会对 float / 非整数对象调用 nb_int 静默截断，建表前必须校验 int 子类
        if (PyType_IsSubtype(itemRef.Get()->obType, &PyLong_Type) == 0)
            continue;
        const auto rawVal { PyLong_AsLongLong(itemRef.Get()) };
        if (rawVal == -1 && PyErr_Occurred() != nullptr)
        {
            PyErr_Clear();
            continue;
        }
        if (rawVal >= 0 && rawVal < static_cast<long long>(enumLutSize))
        {
            const auto slot { static_cast<std::size_t>(rawVal) };
            if (lut[slot] != nullptr)
                continue;
            auto intKeyRef { PyRef::Adopt(PyLong_FromLongLong(rawVal)) };
            if (!intKeyRef)
            {
                PyErr_Clear();
                continue;
            }
            // 二重查表等价校验：
            // 1. 字典试探 {item: item}[intKey] is item（同时验证 __hash__ 与 __eq__ 与 int 等价）
            // 2. enumCls(intKey) is item（验证枚举构造查找语义与 LUT 100% 一致）
            PyDict_Clear(probeDict.Get());
            if (PyDict_SetItem(probeDict.Get(), itemRef.Get(), itemRef.Get()) != 0)
            {
                PyErr_Clear();
                continue;
            }
            auto* foundByInt { PyDict_GetItemWithError(probeDict.Get(), intKeyRef.Get()) };
            if (foundByInt != itemRef.Get())
            {
                PyErr_Clear();
                continue;
            }
            auto callRes { PyRef::Adopt(PyObject_CallFunctionObjArgs(enumCls, intKeyRef.Get(), nullptr)) };
            if (!callRes || callRes.Get() != itemRef.Get())
            {
                PyErr_Clear();
                continue;
            }
            lut[slot] = itemRef.Release();
            ++filled;
        }
    }
    return filled;
}

/**
 * @brief 替换 SimInfoBaseWrapper.age._get 的原生可调用对象：O(1) 数组查表跳过 enum.__call__，保留 Field 本体。
 */
struct FastBaseEnumGetterObject
{
    /** @brief 标准 CPython 对象头。 */
    PyObject obBase;
    /** @brief 基础数据容器属性名（如 "_base"，拥有引用）。 */
    PyObjectPtr attrBase;
    /** @brief 整数值字段属性名（如 "age"，拥有引用）。 */
    PyObjectPtr attrField;
    /** @brief 回退原 getter（拥有引用）。 */
    PyObjectPtr origGetter;
    /** @brief 256 槽 O(1) 枚举单例直映表（每个非空槽拥有引用）。 */
    PyObjectPtr lut[enumLutSize];
};

/** @brief FastBaseEnumGetter 循环 GC 遍历槽。 */
[[nodiscard]] inline auto FastBaseEnumGetterTraverse(
    PyObjectPtr rawSelf,
    RawPtr<VisitProc> visit,
    RawPtr<void> arg
) noexcept -> int
{
    auto* self { reinterpret_cast<RawPtr<FastBaseEnumGetterObject>>(rawSelf) };
    if (const auto r { PyVisit(self->attrBase, visit, arg) }; r != 0) return r;
    if (const auto r { PyVisit(self->attrField, visit, arg) }; r != 0) return r;
    if (const auto r { PyVisit(self->origGetter, visit, arg) }; r != 0) return r;
    for (std::size_t i {}; i < enumLutSize; ++i)
    {
        if (const auto r { PyVisit(self->lut[i], visit, arg) }; r != 0)
            return r;
    }
    return 0;
}

/** @brief FastBaseEnumGetter 循环 GC 清理槽。 */
[[nodiscard]] inline auto FastBaseEnumGetterClear(PyObjectPtr rawSelf) noexcept -> int
{
    auto* self { reinterpret_cast<RawPtr<FastBaseEnumGetterObject>>(rawSelf) };
    PyClear(self->attrBase);
    PyClear(self->attrField);
    PyClear(self->origGetter);
    for (std::size_t i {}; i < enumLutSize; ++i)
        PyClear(self->lut[i]);
    return 0;
}

/** @brief FastBaseEnumGetter 析构函数（遵循循环 GC 销毁顺序）。 */
inline auto FastBaseEnumGetterDealloc(PyObjectPtr rawSelf) noexcept -> void
{
    PyObject_GC_UnTrack(rawSelf);
    static_cast<void>(FastBaseEnumGetterClear(rawSelf));
    PyObject_GC_Del(rawSelf);
}

/**
 * @brief 共享 O(1) 查表辅助：从 obj 读取 baseAttr->fieldAttr 并通过 lut 返回枚举单例。
 * @param obj SimInfo 实例。
 * @param attrBase 第一层属性名（"_base"）。
 * @param attrField 第二层整数属性名（"age"）。
 * @param lut 256 槽直映表。
 * @param zeroCallbackOnly 为 true 时仅走纯 C 零 Python 回调读取（放行 __dict__/__slots__ 与原生 C PyGetSetDescr_Type），杜绝回退 origGetter 前双重求值。
 * @returns 命中返回带新引用的枚举成员，未命中返回 nullptr（仅保留非 AttributeError 异常）。
 */
[[nodiscard]] inline auto LookupEnumFromBaseObj(
    PyObjectPtr obj,
    PyObjectPtr attrBase,
    PyObjectPtr attrField,
    RawPtr<PyObjectPtr const> lut,
    bool zeroCallbackOnly
) noexcept -> PyObjectPtr
{
    PyRef baseRef {};
    if (zeroCallbackOnly)
    {
        if (!TryPeekStaticInstanceAttr(obj, attrBase, baseRef, false) || baseRef.Get() == PyNone())
            return nullptr;
    }
    else
    {
        baseRef = PyRef::Adopt(PyObject_GetAttr(obj, attrBase));
        if (!baseRef || baseRef.Get() == PyNone())
        {
            if (PyErr_Occurred() != nullptr && PyErr_ExceptionMatches(PyExc_AttributeError) != 0)
                PyErr_Clear();
            return nullptr;
        }
    }

    PyRef valRef {};
    if (zeroCallbackOnly)
    {
        if (!TryPeekStaticInstanceAttr(baseRef.Get(), attrField, valRef, true))
            return nullptr;
    }
    else
    {
        valRef = PyRef::Adopt(PyObject_GetAttr(baseRef.Get(), attrField));
        if (!valRef)
        {
            if (PyErr_Occurred() != nullptr && PyErr_ExceptionMatches(PyExc_AttributeError) != 0)
                PyErr_Clear();
            return nullptr;
        }
    }

    if (!IsSafeIntForEnumLut(valRef.Get()->obType))
        return nullptr;
    const auto rawVal { PyLong_AsLongLong(valRef.Get()) };
    if (rawVal == -1 && PyErr_Occurred() != nullptr)
    {
        PyErr_Clear();
        return nullptr;
    }
    if (rawVal >= 0 && rawVal < static_cast<long long>(enumLutSize))
    {
        auto* cached { lut[static_cast<std::size_t>(rawVal)] };
        if (cached != nullptr)
        {
            PyIncRef(cached);
            return cached;
        }
    }
    return nullptr;
}

/** @brief FastBaseEnumGetter 调用入口：供 Field.__get__ 作为 _get(inst) 直接调用，非常规/关键字调用透传 origGetter。 */
[[nodiscard]] inline auto FastBaseEnumGetterCall(PyObjectPtr rawSelf, PyObjectPtr args, PyObjectPtr kwargs) noexcept -> PyObjectPtr
{
    auto* self { reinterpret_cast<RawPtr<FastBaseEnumGetterObject>>(rawSelf) };
    if (self->attrBase == nullptr || self->attrField == nullptr)
    {
        PyErr_SetString(PyExc_RuntimeError, "FastBaseEnumGetter has been cleared by GC.");
        return nullptr;
    }
    if ((kwargs != nullptr && PyDict_Size(kwargs) != 0) || PyTuple_Size(args) != 1)
    {
        if (self->origGetter != nullptr)
            return PyObject_Call(self->origGetter, args, kwargs);
        PyErr_SetString(PyExc_TypeError, "FastBaseEnumGetter expects exactly 1 positional argument (inst).");
        return nullptr;
    }
    auto* inst { PyTuple_GetItem(args, 0) };
    auto* hit { LookupEnumFromBaseObj(inst, self->attrBase, self->attrField, self->lut, self->origGetter != nullptr) };
    if (hit != nullptr)
        return hit;
    if (PyErr_Occurred() != nullptr)
        return nullptr;
    if (self->origGetter != nullptr)
        return PyObject_CallFunctionObjArgs(self->origGetter, inst, nullptr);
    PyErr_SetString(PyExc_ValueError, "Enum lookup failed and no fallback getter configured.");
    return nullptr;
}

/** @brief FastBaseEnumGetter 类型对象。 */
[[nodiscard]] inline auto GetFastBaseEnumGetterType() noexcept -> PyTypePtr
{
    static PyTypeObject typeObj {
        .obBase = { { 1, nullptr }, 0 },
        .tpName = "simturbo_native_x64.FastBaseEnumGetter",
        .tpBasicsize = static_cast<PySsize>(sizeof(FastBaseEnumGetterObject)),
        .tpItemsize = 0,
        .tpDealloc = &FastBaseEnumGetterDealloc,
        .tpCall = &FastBaseEnumGetterCall,
        .tpFlags = tpFlagsDefaultGc,
        .tpDoc = "BBXY C++23 O(1) enum LUT getter replacing SimInfoBaseWrapper.age._get.",
        .tpTraverse = &FastBaseEnumGetterTraverse,
        .tpClear = &FastBaseEnumGetterClear
    };
    return &typeObj;
}

/**
 * @brief 工厂函数：构造 256 槽 O(1) 枚举直映 getter（挂载到 Field._get）。
 * @param enumCls 枚举类（如 Age）。
 * @param baseAttr 容器属性名（"_base"）。
 * @param fieldAttr 整数字段名（"age"）。
 * @param origGetter 回退原 getter。
 * @returns 拥有引用的新可调用对象。
 */
[[nodiscard]] inline auto CreateFastBaseEnumGetter(
    PyObjectPtr enumCls,
    RawPtr<const char> baseAttr,
    RawPtr<const char> fieldAttr,
    PyObjectPtr origGetter
) noexcept -> PyObjectPtr
{
    auto* raw { PyType_GenericAlloc(GetFastBaseEnumGetterType(), 0) };
    if (raw == nullptr)
        return nullptr;
    auto* self { reinterpret_cast<RawPtr<FastBaseEnumGetterObject>>(raw) };
    self->attrBase = PyUnicode_InternFromString(baseAttr);
    if (self->attrBase == nullptr)
    {
        PyDecRef(raw);
        return nullptr;
    }
    self->attrField = PyUnicode_InternFromString(fieldAttr);
    if (self->attrField == nullptr)
    {
        PyDecRef(raw);
        return nullptr;
    }
    self->origGetter = (origGetter != nullptr && origGetter != PyNone()) ? origGetter : nullptr;
    PyIncRef(self->origGetter);
    static_cast<void>(PopulateEnumLut(enumCls, self->lut));
    return raw;
}

/**
 * @brief 挂载到 HasSimInfoBasicMixin.age 的三跳直通 + O(1) 枚举直映描述符（跳过 5 层 Python 调用）。
 */
struct FastSimEnumDescrObject
{
    /** @brief 标准 CPython 对象头。 */
    PyObject obBase;
    /** @brief Sim->SimInfo 属性名（"_sim_info"，拥有引用）。 */
    PyObjectPtr attrSimInfo;
    /** @brief SimInfo->Base 属性名（"_base"，拥有引用）。 */
    PyObjectPtr attrBase;
    /** @brief Base->Field 属性名（"age"，拥有引用）。 */
    PyObjectPtr attrField;
    /** @brief 非标准对象或越界回退原 getter（拥有引用）。 */
    PyObjectPtr origGetter;
    /** @brief 256 槽 O(1) 枚举直映表（每个非空槽拥有引用）。 */
    PyObjectPtr lut[enumLutSize];
};

/** @brief FastSimEnumDescr 循环 GC 遍历槽。 */
[[nodiscard]] inline auto FastSimEnumDescrTraverse(
    PyObjectPtr rawSelf,
    RawPtr<VisitProc> visit,
    RawPtr<void> arg
) noexcept -> int
{
    auto* self { reinterpret_cast<RawPtr<FastSimEnumDescrObject>>(rawSelf) };
    if (const auto r { PyVisit(self->attrSimInfo, visit, arg) }; r != 0) return r;
    if (const auto r { PyVisit(self->attrBase, visit, arg) }; r != 0) return r;
    if (const auto r { PyVisit(self->attrField, visit, arg) }; r != 0) return r;
    if (const auto r { PyVisit(self->origGetter, visit, arg) }; r != 0) return r;
    for (std::size_t i {}; i < enumLutSize; ++i)
    {
        if (const auto r { PyVisit(self->lut[i], visit, arg) }; r != 0)
            return r;
    }
    return 0;
}

/** @brief FastSimEnumDescr 循环 GC 清理槽。 */
[[nodiscard]] inline auto FastSimEnumDescrClear(PyObjectPtr rawSelf) noexcept -> int
{
    auto* self { reinterpret_cast<RawPtr<FastSimEnumDescrObject>>(rawSelf) };
    PyClear(self->attrSimInfo);
    PyClear(self->attrBase);
    PyClear(self->attrField);
    PyClear(self->origGetter);
    for (std::size_t i {}; i < enumLutSize; ++i)
        PyClear(self->lut[i]);
    return 0;
}

/** @brief FastSimEnumDescr 析构函数（遵循循环 GC 销毁顺序）。 */
inline auto FastSimEnumDescrDealloc(PyObjectPtr rawSelf) noexcept -> void
{
    PyObject_GC_UnTrack(rawSelf);
    static_cast<void>(FastSimEnumDescrClear(rawSelf));
    PyObject_GC_Del(rawSelf);
}

/** @brief FastSimEnumDescr 读取协议：sim._sim_info._base.age -> O(1) LUT 一步直出。 */
[[nodiscard]] inline auto FastSimEnumDescrGet(PyObjectPtr rawSelf, PyObjectPtr obj, PyObjectPtr /*type*/) noexcept -> PyObjectPtr
{
    if (obj == nullptr || obj == PyNone())
    {
        PyIncRef(rawSelf);
        return rawSelf;
    }
    auto* self { reinterpret_cast<RawPtr<FastSimEnumDescrObject>>(rawSelf) };
    if (self->attrSimInfo == nullptr || self->attrBase == nullptr || self->attrField == nullptr)
    {
        PyErr_SetString(PyExc_RuntimeError, "FastSimEnumDescr has been cleared by GC.");
        return nullptr;
    }
    if (self->origGetter != nullptr)
    {
        PyRef siRef {};
        if (TryPeekStaticInstanceAttr(obj, self->attrSimInfo, siRef, false) && siRef.Get() != PyNone())
        {
            auto* hit { LookupEnumFromBaseObj(siRef.Get(), self->attrBase, self->attrField, self->lut, true) };
            if (hit != nullptr)
                return hit;
        }
        if (PyErr_Occurred() != nullptr)
            return nullptr;
        return PyObject_CallFunctionObjArgs(self->origGetter, obj, nullptr);
    }
    auto siRef { PyRef::Adopt(PyObject_GetAttr(obj, self->attrSimInfo)) };
    if (siRef && siRef.Get() != PyNone())
    {
        auto* hit { LookupEnumFromBaseObj(siRef.Get(), self->attrBase, self->attrField, self->lut, false) };
        if (hit != nullptr)
            return hit;
    }
    if (PyErr_Occurred() != nullptr)
        return nullptr;
    PyErr_SetString(PyExc_AttributeError, "sim enum lookup failed.");
    return nullptr;
}

/** @brief FastSimEnumDescr 类型对象。 */
[[nodiscard]] inline auto GetFastSimEnumDescrType() noexcept -> PyTypePtr
{
    static PyTypeObject typeObj {
        .obBase = { { 1, nullptr }, 0 },
        .tpName = "simturbo_native_x64.FastSimEnumDescr",
        .tpBasicsize = static_cast<PySsize>(sizeof(FastSimEnumDescrObject)),
        .tpItemsize = 0,
        .tpDealloc = &FastSimEnumDescrDealloc,
        .tpFlags = tpFlagsDefaultGc,
        .tpDoc = "BBXY C++23 3-hop O(1) enum LUT descriptor for HasSimInfoBasicMixin.age.",
        .tpTraverse = &FastSimEnumDescrTraverse,
        .tpClear = &FastSimEnumDescrClear,
        .tpDescrGet = &FastSimEnumDescrGet,
        .tpDescrSet = &FastReadOnlyDescrSet
    };
    return &typeObj;
}

/**
 * @brief 工厂函数：构造 Sim 三跳 O(1) 枚举直通描述符。
 * @param simInfoAttr Sim 上指向 SimInfo 的底层属性（"_sim_info"）。
 * @param baseAttr SimInfo 上指向 Base 的属性（"_base"）。
 * @param fieldAttr Base 上的整数字段名（"age"）。
 * @param enumCls 枚举类（Age）。
 * @param origGetter 回退原 getter。
 * @returns 拥有引用的新描述符对象。
 */
[[nodiscard]] inline auto CreateFastSimEnumDescr(
    RawPtr<const char> simInfoAttr,
    RawPtr<const char> baseAttr,
    RawPtr<const char> fieldAttr,
    PyObjectPtr enumCls,
    PyObjectPtr origGetter
) noexcept -> PyObjectPtr
{
    auto* raw { PyType_GenericAlloc(GetFastSimEnumDescrType(), 0) };
    if (raw == nullptr)
        return nullptr;
    auto* self { reinterpret_cast<RawPtr<FastSimEnumDescrObject>>(raw) };
    self->attrSimInfo = PyUnicode_InternFromString(simInfoAttr);
    if (self->attrSimInfo == nullptr)
    {
        PyDecRef(raw);
        return nullptr;
    }
    self->attrBase = PyUnicode_InternFromString(baseAttr);
    if (self->attrBase == nullptr)
    {
        PyDecRef(raw);
        return nullptr;
    }
    self->attrField = PyUnicode_InternFromString(fieldAttr);
    if (self->attrField == nullptr)
    {
        PyDecRef(raw);
        return nullptr;
    }
    self->origGetter = (origGetter != nullptr && origGetter != PyNone()) ? origGetter : nullptr;
    PyIncRef(self->origGetter);
    static_cast<void>(PopulateEnumLut(enumCls, self->lut));
    return raw;
}

// ============================================================================
// L2.4 新增 4：FastCompoundTestListRun（原生 C++23 CompoundTestList.run_tests）
// ============================================================================

/**
 * @brief 挂载到 event_testing.tests.CompoundTestList.run_tests 的无状态原生描述符。
 * @details 当 search_for_tooltip=False（99% 模拟热路径）时以纯 C 展开两层 OR/AND 短路循环，
 *          并使用指针直比跳过 TestResult.__bool__ Python 栈帧；search_for_tooltip=True 无损透传原版。
 */
struct FastCompoundTestListRunDescrObject
{
    /** @brief 标准 CPython 对象头。 */
    PyObject obBase;
    /** @brief TestResult.TRUE 单例（拥有引用）。 */
    PyObjectPtr testResultTrue;
    /** @brief TestResult 类型指针（拥有引用，用于快路径判断 res->obType == testResultType）。 */
    PyObjectPtr testResultCls;
    /** @brief 原版 CompoundTestList.run_tests 未绑定函数（拥有引用，供 search_for_tooltip=True 透传）。 */
    PyObjectPtr origRunTests;
};

/** @brief FastCompoundTestListRunDescr 循环 GC 遍历槽。 */
[[nodiscard]] inline auto FastCompoundTestListRunTraverse(
    PyObjectPtr rawSelf,
    RawPtr<VisitProc> visit,
    RawPtr<void> arg
) noexcept -> int
{
    auto* self { reinterpret_cast<RawPtr<FastCompoundTestListRunDescrObject>>(rawSelf) };
    if (const auto r { PyVisit(self->testResultTrue, visit, arg) }; r != 0) return r;
    if (const auto r { PyVisit(self->testResultCls, visit, arg) }; r != 0) return r;
    if (const auto r { PyVisit(self->origRunTests, visit, arg) }; r != 0) return r;
    return 0;
}

/** @brief FastCompoundTestListRunDescr 循环 GC 清理槽。 */
[[nodiscard]] inline auto FastCompoundTestListRunClear(PyObjectPtr rawSelf) noexcept -> int
{
    auto* self { reinterpret_cast<RawPtr<FastCompoundTestListRunDescrObject>>(rawSelf) };
    PyClear(self->testResultTrue);
    PyClear(self->testResultCls);
    PyClear(self->origRunTests);
    return 0;
}

/** @brief FastCompoundTestListRunDescr 析构函数（遵循循环 GC 销毁顺序）。 */
inline auto FastCompoundTestListRunDealloc(PyObjectPtr rawSelf) noexcept -> void
{
    PyObject_GC_UnTrack(rawSelf);
    static_cast<void>(FastCompoundTestListRunClear(rawSelf));
    PyObject_GC_Del(rawSelf);
}

/**
 * @brief 极速判别 TestResult 真值：指针直比 TestResult.TRUE，或直取 TestResult.result 跳过 __bool__ Python 帧。
 * @param resObj 待判别对象。
 * @param testResultTrue TestResult.TRUE 单例指针。
 * @param testResultType TestResult 类型指针。
 * @param attrResult 驻留属性名 "result"。
 * @returns 1=真，0=假，-1=异常。
 */
[[nodiscard]] inline auto FastTestResultIsTrue(
    PyObjectPtr resObj,
    PyObjectPtr testResultTrue,
    PyTypePtr testResultType,
    PyObjectPtr attrResult
) noexcept -> int
{
    if (resObj == testResultTrue || resObj == PyTrue())
        return 1;
    if (resObj == PyFalse())
        return 0;
    if (resObj->obType == testResultType)
    {
        // 纯 C 零回调直取静态 result（EA TestResult 使用 __slots__），遇 @property 0 预读跌落 PyObject_IsTrue 杜绝双重求值
        PyRef innerRef {};
        if (TryPeekStaticInstanceAttr(resObj, attrResult, innerRef, false))
        {
            if (innerRef.Get() == PyTrue())
                return 1;
            if (innerRef.Get() == PyFalse())
                return 0;
            // 非 bool 的 TestResult.result 跌落 PyObject_IsTrue(resObj)，触发 CPython 标准 __bool__ 返回类型检查
        }
        else if (PyErr_Occurred() != nullptr)
        {
            return -1;
        }
    }
    return PyObject_IsTrue(resObj);
}

/**
 * @brief 在纯 C++ 内执行单组 AND 测试，严格对齐 EA CompoundTestList.run_tests (search_for_tooltip=False)。
 * @param groupObj 单组 test_group（常见为 list 或 tuple）。
 * @param resolver 调用方传入的 resolver 可调用对象。
 * @param skipSafe 是否跳过 safe_to_skip 为真的测试。
 * @param descr 描述符配置（含 TestResult.TRUE / TestResult 类型）。
 * @param outResult 输出本组最终结果（带所有权）。
 * @returns 1=本组全部通过（可外层短路），0=本组失败，-1=异常。
 */
[[nodiscard]] inline auto RunSingleTestGroupFast(
    PyObjectPtr groupObj,
    PyObjectPtr resolver,
    bool skipSafe,
    RawPtr<const FastCompoundTestListRunDescrObject> descr,
    PyRef& outResult
) noexcept -> int
{
    const auto& attrs { GetDispatchAttrs() };
    auto* trTrue { descr->testResultTrue };
    auto* trType { reinterpret_cast<PyTypePtr>(descr->testResultCls) };

    const auto evalOne {
        [&](PyObjectPtr testObj) noexcept -> int
        {
            if (skipSafe)
            {
                auto safeRef { PyRef::Adopt(PyObject_GetAttr(testObj, attrs.attrSafeToSkip)) };
                if (!safeRef)
                    return -1;
                const auto isSafe { PyObject_IsTrue(safeRef.Get()) };
                if (isSafe < 0)
                    return -1;
                if (isSafe != 0)
                {
                    outResult = PyRef::Borrow(trTrue);
                    return 1;
                }
            }
            auto resRef { PyRef::Adopt(PyObject_CallFunctionObjArgs(resolver, testObj, nullptr)) };
            if (!resRef)
                return -1;
            const auto truth { FastTestResultIsTrue(resRef.Get(), trTrue, trType, attrs.attrResult) };
            if (truth < 0)
                return -1;
            outResult = std::move(resRef);
            return truth;
        }
    };

    auto ranAny { false };

    if (groupObj->obType == &PyList_Type)
    {
        for (PySsize j {}; j < PyList_Size(groupObj); ++j)
        {
            auto* rawTest { PyList_GetItem(groupObj, j) };
            if (rawTest == nullptr)
                return -1;
            ranAny = true;
            auto testRef { PyRef::Borrow(rawTest) };
            const auto st { evalOne(testRef.Get()) };
            if (st <= 0)
                return st;
        }
        return ranAny ? 1 : FastTestResultIsTrue(outResult.Get(), trTrue, trType, attrs.attrResult);
    }
    if (groupObj->obType == &PyTuple_Type)
    {
        const auto m { PyTuple_Size(groupObj) };
        for (PySsize j {}; j < m; ++j)
        {
            ranAny = true;
            auto testRef { PyRef::Borrow(PyTuple_GetItem(groupObj, j)) };
            const auto st { evalOne(testRef.Get()) };
            if (st <= 0)
                return st;
        }
        return ranAny ? 1 : FastTestResultIsTrue(outResult.Get(), trTrue, trType, attrs.attrResult);
    }

    auto iterRef { PyRef::Adopt(PyObject_GetIter(groupObj)) };
    if (!iterRef)
        return -1;
    while (true)
    {
        auto testRef { PyRef::Adopt(PyIter_Next(iterRef.Get())) };
        if (!testRef)
        {
            if (PyErr_Occurred() != nullptr)
                return -1;
            return ranAny ? 1 : FastTestResultIsTrue(outResult.Get(), trTrue, trType, attrs.attrResult);
        }
        ranAny = true;
        const auto st { evalOne(testRef.Get()) };
        if (st <= 0)
            return st;
    }
}

/** @brief FastCompoundTestListRun 核心执行体：兼容位置参数与关键字参数。 */
[[nodiscard]] inline auto ExecuteCompoundTestListRun(
    RawPtr<const FastCompoundTestListRunDescrObject> descr,
    PyObjectPtr listObj,
    PyObjectPtr args,
    PyObjectPtr kwargs
) noexcept -> PyObjectPtr
{
    if (descr == nullptr || descr->testResultTrue == nullptr || descr->testResultCls == nullptr || descr->origRunTests == nullptr)
    {
        PyErr_SetString(PyExc_RuntimeError, "FastCompoundTestListRun has been cleared by GC.");
        return nullptr;
    }
    const auto& attrs { GetDispatchAttrs() };
    const auto argc { PyTuple_Size(args) };
    const auto forwardOrig { [&](PyObjectPtr kwToPass) noexcept -> PyObjectPtr
    {
        auto fullArgs { PyRef::Adopt(PyTuple_New(argc + 1)) };
        if (!fullArgs)
            return nullptr;
        PyIncRef(listObj);
        PyTuple_SetItem(fullArgs.Get(), 0, listObj);
        for (PySsize i {}; i < argc; ++i)
        {
            auto* item { PyTuple_GetItem(args, i) };
            PyIncRef(item);
            PyTuple_SetItem(fullArgs.Get(), i + 1, item);
        }
        return PyObject_Call(descr->origRunTests, fullArgs.Get(), kwToPass);
    } };

    if (argc < 1 || argc > 3)
        return forwardOrig(kwargs);

    auto* resolver { PyTuple_GetItem(args, 0) };
    PyRef skipObjHold { argc >= 2 ? PyRef::Borrow(PyTuple_GetItem(args, 1)) : PyRef {} };
    PyRef tipObjHold { argc >= 3 ? PyRef::Borrow(PyTuple_GetItem(args, 2)) : PyRef {} };

    // 先隔离独立私有快照再校验精确 str 键（含非 str 或自定义 str 子类键时直接转发原版由 CPython 处理），杜绝 GC 竞态与 AltHash 绕过
    PyRef kwSnap {};
    if (kwargs != nullptr && PyDict_Size(kwargs) > 0)
    {
        kwSnap = PyRef::Adopt(PyDict_Copy(kwargs));
        if (!kwSnap)
            return nullptr;
        if (PyDict_Size(kwSnap.Get()) > 0)
        {
            if (!AreAllDispatchKwKeysExactStrings(kwSnap.Get(), attrs.attrSelf->obType))
                return forwardOrig(kwSnap.Get());

            PySsize recognized {};
            auto dupArg { false };
            auto* kwSkip { PyDict_GetItemWithError(kwSnap.Get(), attrs.attrSkipSafeTests) };
            if (kwSkip == nullptr && PyErr_Occurred() != nullptr)
                return nullptr;
            if (kwSkip != nullptr)
            {
                if (argc >= 2)
                    dupArg = true;
                else
                {
                    skipObjHold = PyRef::Borrow(kwSkip);
                    ++recognized;
                }
            }
            auto* kwTip { PyDict_GetItemWithError(kwSnap.Get(), attrs.attrSearchForTooltip) };
            if (kwTip == nullptr && PyErr_Occurred() != nullptr)
                return nullptr;
            if (kwTip != nullptr)
            {
                if (argc >= 3)
                    dupArg = true;
                else
                {
                    tipObjHold = PyRef::Borrow(kwTip);
                    ++recognized;
                }
            }
            if (dupArg || recognized != PyDict_Size(kwSnap.Get()))
                return forwardOrig(kwSnap.Get());
        }
    }

    // 零回调放行精确 False/None 的 search_for_tooltip；其余（含 True 与自定义 __bool__）0 预读直接透传原版，杜绝双重求值与字典别名污染
    if (tipObjHold && tipObjHold.Get() != PyFalse() && tipObjHold.Get() != PyNone())
        return forwardOrig(kwSnap ? kwSnap.Get() : nullptr);

    // 零回调放行精确 True/False/None 的 skip_safe_tests；其余自定义 __bool__ 对象 0 预读直接透传原版，
    // 严格对齐 EA 字节码“内层循环按需延迟求值”语义（空列表/不可迭代不求值，带状态 __bool__ 逐项求值）
    auto skipSafe { false };
    if (skipObjHold)
    {
        auto* rawSkip { skipObjHold.Get() };
        if (rawSkip == PyTrue())
            skipSafe = true;
        else if (rawSkip == PyFalse() || rawSkip == PyNone())
            skipSafe = false;
        else
            return forwardOrig(kwSnap ? kwSnap.Get() : nullptr);
    }

    // 热路径：search_for_tooltip == False，严格对齐 EA 字节码（外层 OR、内层 AND）
    auto resultRef { PyRef::Borrow(descr->testResultTrue) };

    if (PyType_IsSubtype(listObj->obType, &PyList_Type) != 0 && listObj->obType->tpIter == PyList_Type.tpIter)
    {
        for (PySsize i {}; i < PyList_Size(listObj); ++i)
        {
            auto* rawGroup { PyList_GetItem(listObj, i) };
            if (rawGroup == nullptr)
                return nullptr;
            auto groupRef { PyRef::Borrow(rawGroup) };
            const auto st { RunSingleTestGroupFast(groupRef.Get(), resolver, skipSafe, descr, resultRef) };
            if (st < 0)
                return nullptr;
            if (st > 0)
                return resultRef.Release();
        }
        return resultRef.Release();
    }

    auto iterRef { PyRef::Adopt(PyObject_GetIter(listObj)) };
    if (!iterRef)
        return nullptr;
    while (true)
    {
        auto groupRef { PyRef::Adopt(PyIter_Next(iterRef.Get())) };
        if (!groupRef)
            return PyErr_Occurred() != nullptr ? nullptr : resultRef.Release();
        const auto st { RunSingleTestGroupFast(groupRef.Get(), resolver, skipSafe, descr, resultRef) };
        if (st < 0)
            return nullptr;
        if (st > 0)
            return resultRef.Release();
    }
}

/** @brief 绑定到 CompoundTestList 实例的轻量原生调用对象（静态 16 槽空闲链零堆分配）。 */
struct FastBoundCompoundRunObject
{
    /** @brief 标准 CPython 对象头。 */
    PyObject obBase;
    /** @brief 目标 CompoundTestList 实例（拥有引用）。 */
    PyObjectPtr targetList;
    /** @brief 指向父描述符（拥有引用）。 */
    RawPtr<FastCompoundTestListRunDescrObject> descr;
};

/** @brief FastBoundCompoundRun 固定容量空闲池。 */
struct BoundCompoundRunPool
{
    /** @brief 池容量。 */
    static constexpr std::size_t capacity { 16 };
    /** @brief 回收对象栈。 */
    RawPtr<FastBoundCompoundRunObject> slots[capacity] {};
    /** @brief 当前缓存对象数。 */
    std::size_t count {};
};

/** @brief 获取全局 FastBoundCompoundRun 空闲池。 */
[[nodiscard]] inline auto GetBoundCompoundRunPool() noexcept -> BoundCompoundRunPool&
{
    static BoundCompoundRunPool pool {};
    return pool;
}

/** @brief FastBoundCompoundRun 循环 GC 遍历槽。 */
[[nodiscard]] inline auto FastBoundCompoundRunTraverse(
    PyObjectPtr rawSelf,
    RawPtr<VisitProc> visit,
    RawPtr<void> arg
) noexcept -> int
{
    auto* self { reinterpret_cast<RawPtr<FastBoundCompoundRunObject>>(rawSelf) };
    if (const auto r { PyVisit(self->targetList, visit, arg) }; r != 0) return r;
    if (const auto r { PyVisit(reinterpret_cast<PyObjectPtr>(self->descr), visit, arg) }; r != 0) return r;
    return 0;
}

/** @brief FastBoundCompoundRun 循环 GC 清理槽。 */
[[nodiscard]] inline auto FastBoundCompoundRunClear(PyObjectPtr rawSelf) noexcept -> int
{
    auto* self { reinterpret_cast<RawPtr<FastBoundCompoundRunObject>>(rawSelf) };
    PyClear(self->targetList);
    auto* descrObj { reinterpret_cast<PyObjectPtr>(self->descr) };
    self->descr = nullptr;
    PyDecRef(descrObj);
    return 0;
}

/** @brief FastBoundCompoundRun 析构回收函数（先移出 GC 追踪再入池或 GC_Del）。 */
inline auto FastBoundCompoundRunDealloc(PyObjectPtr rawSelf) noexcept -> void
{
    auto* self { reinterpret_cast<RawPtr<FastBoundCompoundRunObject>>(rawSelf) };
    PyObject_GC_UnTrack(rawSelf);
    static_cast<void>(FastBoundCompoundRunClear(rawSelf));

    auto& pool { GetBoundCompoundRunPool() };
    if (pool.count < BoundCompoundRunPool::capacity)
        pool.slots[pool.count++] = self;
    else
        PyObject_GC_Del(rawSelf);
}

/** @brief FastBoundCompoundRun 调用入口。 */
[[nodiscard]] inline auto FastBoundCompoundRunCall(PyObjectPtr rawSelf, PyObjectPtr args, PyObjectPtr kwargs) noexcept -> PyObjectPtr
{
    auto* self { reinterpret_cast<RawPtr<FastBoundCompoundRunObject>>(rawSelf) };
    if (self->descr == nullptr || self->targetList == nullptr)
    {
        PyErr_SetString(PyExc_RuntimeError, "FastBoundCompoundRun has been cleared by GC.");
        return nullptr;
    }
    return ExecuteCompoundTestListRun(self->descr, self->targetList, args, kwargs);
}

/** @brief FastBoundCompoundRun 类型对象。 */
[[nodiscard]] inline auto GetFastBoundCompoundRunType() noexcept -> PyTypePtr
{
    static PyTypeObject typeObj {
        .obBase = { { 1, nullptr }, 0 },
        .tpName = "simturbo_native_x64.FastBoundCompoundRun",
        .tpBasicsize = static_cast<PySsize>(sizeof(FastBoundCompoundRunObject)),
        .tpItemsize = 0,
        .tpDealloc = &FastBoundCompoundRunDealloc,
        .tpCall = &FastBoundCompoundRunCall,
        .tpFlags = tpFlagsDefaultGc,
        .tpDoc = "BBXY C++23 zero-alloc bound CompoundTestList.run_tests invoker.",
        .tpTraverse = &FastBoundCompoundRunTraverse,
        .tpClear = &FastBoundCompoundRunClear
    };
    return &typeObj;
}

/** @brief FastCompoundTestListRunDescr 绑定协议。 */
[[nodiscard]] inline auto FastCompoundTestListRunDescrGet(PyObjectPtr rawSelf, PyObjectPtr obj, PyObjectPtr /*type*/) noexcept -> PyObjectPtr
{
    if (obj == nullptr || obj == PyNone())
    {
        PyIncRef(rawSelf);
        return rawSelf;
    }
    auto& pool { GetBoundCompoundRunPool() };
    RawPtr<FastBoundCompoundRunObject> bound {};
    auto fromPool { false };
    if (pool.count > 0)
    {
        bound = pool.slots[--pool.count];
        bound->obBase.obRefcnt = 1;
        bound->obBase.obType = GetFastBoundCompoundRunType();
        fromPool = true;
    }
    else
    {
        auto* raw { PyType_GenericAlloc(GetFastBoundCompoundRunType(), 0) };
        if (raw == nullptr)
            return nullptr;
        bound = reinterpret_cast<RawPtr<FastBoundCompoundRunObject>>(raw);
    }
    PyIncRef(obj);
    PyIncRef(rawSelf);
    bound->targetList = obj;
    bound->descr = reinterpret_cast<RawPtr<FastCompoundTestListRunDescrObject>>(rawSelf);
    if (fromPool)
        PyObject_GC_Track(bound);
    return reinterpret_cast<PyObjectPtr>(bound);
}

/** @brief 支持以非绑定方式直接调用 CompoundTestList.run_tests(inst, resolver, ...) 或 self=inst。 */
[[nodiscard]] inline auto FastCompoundTestListRunUnboundCall(PyObjectPtr rawSelf, PyObjectPtr args, PyObjectPtr kwargs) noexcept -> PyObjectPtr
{
    auto* self { reinterpret_cast<RawPtr<FastCompoundTestListRunDescrObject>>(rawSelf) };
    const auto argc { PyTuple_Size(args) };
    if (argc < 1)
    {
        if (self == nullptr || self->origRunTests == nullptr)
        {
            PyErr_SetString(PyExc_RuntimeError, "FastCompoundTestListRun has been cleared by GC.");
            return nullptr;
        }
        return PyObject_Call(self->origRunTests, args, kwargs);
    }
    auto* listObj { PyTuple_GetItem(args, 0) };
    auto subArgs { PyRef::Adopt(PyTuple_New(argc - 1)) };
    if (!subArgs)
        return nullptr;
    for (PySsize i { 1 }; i < argc; ++i)
    {
        auto* item { PyTuple_GetItem(args, i) };
        PyIncRef(item);
        PyTuple_SetItem(subArgs.Get(), i - 1, item);
    }
    return ExecuteCompoundTestListRun(self, listObj, subArgs.Get(), kwargs);
}

/** @brief FastCompoundTestListRunDescr 属性表。 */
inline PyGetSetDef fastCompoundRunDescrGetSet[] {
    { "_simturbo_l2_fast_compound_run", &FastDispatchGetMarker, nullptr, "SimTurbo L2.4 native marker.", nullptr },
    { nullptr, nullptr, nullptr, nullptr, nullptr }
};

/** @brief FastCompoundTestListRunDescr 类型对象。 */
[[nodiscard]] inline auto GetFastCompoundTestListRunDescrType() noexcept -> PyTypePtr
{
    static PyTypeObject typeObj {
        .obBase = { { 1, nullptr }, 0 },
        .tpName = "simturbo_native_x64.FastCompoundTestListRun",
        .tpBasicsize = static_cast<PySsize>(sizeof(FastCompoundTestListRunDescrObject)),
        .tpItemsize = 0,
        .tpDealloc = &FastCompoundTestListRunDealloc,
        .tpCall = &FastCompoundTestListRunUnboundCall,
        .tpFlags = tpFlagsDefaultGc,
        .tpDoc = "BBXY C++23 native CompoundTestList.run_tests descriptor.",
        .tpTraverse = &FastCompoundTestListRunTraverse,
        .tpClear = &FastCompoundTestListRunClear,
        .tpGetset = fastCompoundRunDescrGetSet,
        .tpDescrGet = &FastCompoundTestListRunDescrGet
    };
    return &typeObj;
}

/**
 * @brief 工厂函数：构造 CompoundTestList.run_tests 原生描述符实例。
 * @param testResultTrue TestResult.TRUE 单例。
 * @param testResultCls TestResult 类对象。
 * @param origRunTests 原版未绑定 run_tests 函数。
 * @returns 拥有引用的新描述符对象。
 */
[[nodiscard]] inline auto CreateFastCompoundTestListRunDescr(
    PyObjectPtr testResultTrue,
    PyObjectPtr testResultCls,
    PyObjectPtr origRunTests
) noexcept -> PyObjectPtr
{
    if (!IsPyTypeObject(testResultCls))
    {
        PyErr_SetString(PyExc_TypeError, "test_result_cls must be a Python type object.");
        return nullptr;
    }
    auto* raw { PyType_GenericAlloc(GetFastCompoundTestListRunDescrType(), 0) };
    if (raw == nullptr)
        return nullptr;
    auto* self { reinterpret_cast<RawPtr<FastCompoundTestListRunDescrObject>>(raw) };
    PyIncRef(testResultTrue);
    PyIncRef(testResultCls);
    PyIncRef(origRunTests);
    self->testResultTrue = testResultTrue;
    self->testResultCls = testResultCls;
    self->origRunTests = origRunTests;
    return raw;
}
}
