module;

#include <cstddef>
#include <cstdint>
#include <memory>
#include <new>
#include <utility>

export module BBXY.SimTurbo.FastCache;

import BBXY.SimTurbo.CPythonAbi;

export namespace BBXY::SimTurbo
{
/**
 * @brief 缓存包装器共享的驻留属性键（进程生命周期内初始化一次，避免每次查字典构造临时字符串）。
 */
struct CacheInternedKeys
{
    /** @brief "skip_cache" 驻留字符串。 */
    PyObjectPtr skipCache {};
    /** @brief "skip_cache_once" 驻留字符串。 */
    PyObjectPtr skipCacheOnce {};
    /** @brief "global_cache_version" 驻留字符串。 */
    PyObjectPtr globalCacheVersion {};
    /** @brief "qualifies_for_cache_clear" 驻留字符串。 */
    PyObjectPtr qualifiesForClear {};
    /** @brief "all_cached_functions" 驻留字符串。 */
    PyObjectPtr allCachedFunctions {};
    /** @brief "add" 驻留字符串。 */
    PyObjectPtr add {};
    /** @brief 复用的空位置参数元组 ()。 */
    PyObjectPtr emptyTuple {};
    /** @brief 标记字典值类型：关键字参数分隔哨兵。 */
    PyObjectPtr kwMarker {};

    /**
     * @brief 校验全部驻留键均初始化成功。
     * @returns 全部非空返回 true。
     */
    [[nodiscard]] constexpr auto IsReady() const noexcept -> bool
    {
        return skipCache != nullptr && skipCacheOnce != nullptr && globalCacheVersion != nullptr
            && qualifiesForClear != nullptr && allCachedFunctions != nullptr && add != nullptr
            && emptyTuple != nullptr && kwMarker != nullptr;
    }
};

/**
 * @brief 获取全局驻留键集合（首次调用惰性初始化）。
 * @returns CacheInternedKeys 引用。
 */
[[nodiscard]] inline auto GetInternedKeys() noexcept -> CacheInternedKeys&
{
    static CacheInternedKeys keys {};
    if (keys.skipCache == nullptr)
    {
        keys.skipCache = PyUnicode_InternFromString("skip_cache");
        keys.skipCacheOnce = PyUnicode_InternFromString("skip_cache_once");
        keys.globalCacheVersion = PyUnicode_InternFromString("global_cache_version");
        keys.qualifiesForClear = PyUnicode_InternFromString("qualifies_for_cache_clear");
        keys.allCachedFunctions = PyUnicode_InternFromString("all_cached_functions");
        keys.add = PyUnicode_InternFromString("add");
        keys.emptyTuple = PyTuple_New(0);
        // 分配独立唯一的 object() 实例作关键字哨兵，确保任何用户字符串都绝不可能与之碰撞
        keys.kwMarker = PyType_GenericAlloc(&PyBaseObject_Type, 0);
    }
    return keys;
}

/**
 * @brief 零字节码原生 C++ 实现的 @cached_test 可调用描述符对象。
 * @note 完整支持 weakref.WeakSet、描述符绑定、cache/cache_version/__wrapped__ 属性及 EA 全部缓存失效语义。
 */
struct FastCachedTestObject
{
    /** @brief 标准 CPython 对象头。 */
    PyObject obBase;
    /** @brief 被包装的原始未缓存函数（拥有引用）。 */
    PyObjectPtr origFn;
    /** @brief caches 模块字典的借用/拥有引用（用于 O(1) 读取 global_cache_version）。 */
    PyObjectPtr cachesDict;
    /** @brief 内部缓存字典（拥有引用）。 */
    PyObjectPtr cacheDict;
    /** @brief 本地记录的缓存版本号。 */
    long long cacheVersion;
    /** @brief 弱引用链表头（支持加入 caches.all_cached_functions WeakSet）。 */
    PyObjectPtr weakrefList;
};

/**
 * @brief 零字节码原生 C++ 实现的普通 @cached 可调用描述符对象（支持 maxsize 与不可哈希回退）。
 */
struct FastCachedObject
{
    /** @brief 标准 CPython 对象头。 */
    PyObject obBase;
    /** @brief 被包装的原始未缓存函数（拥有引用）。 */
    PyObjectPtr origFn;
    /** @brief caches 模块字典（拥有引用）。 */
    PyObjectPtr cachesDict;
    /** @brief 内部缓存字典（拥有引用）。 */
    PyObjectPtr cacheDict;
    /** @brief 可选自定义缓存键函数（可为 nullptr）。 */
    PyObjectPtr keyFn;
    /** @brief 最大缓存容量（<= 0 表示无限制）。 */
    PySsize maxSize;
    /** @brief 本地记录的缓存版本号。 */
    long long cacheVersion;
    /** @brief 弱引用链表头（支持加入 caches.all_cached_functions WeakSet）。 */
    PyObjectPtr weakrefList;
};

/**
 * @brief 校验关键字字典全部键均为 Python 字符串（str 或其子类，等价 CPython CALL_FUNCTION_EX 键类型校验）。
 */
[[nodiscard]] inline auto AreAllCacheKwKeysStrings(PyObjectPtr kwargs, PyTypePtr strType) noexcept -> bool
{
    PySsize pos {};
    PyObjectPtr k {};
    PyObjectPtr v {};
    while (PyDict_Next(kwargs, &pos, &k, &v) != 0)
    {
        if (k == nullptr || (k->obType != strType && PyType_IsSubtype(k->obType, strType) == 0))
            return false;
    }
    return true;
}

/**
 * @brief 从已隔离的私有 kwargs 快照构造无碰撞且与关键字顺序无关的规范扁平键元组：
 *        (prefixObj, kwMarker, k0, v0, k1, v1, ...)。
 * @param prefixObj 主键对象（如 test 实例或 args 元组）。
 * @param kwargs 可选关键字参数字典快照（可为空）。
 * @returns 拥有引用的新键对象；若无 kwargs 则直接返回 prefixObj 的新增引用；失败返回空 PyRef 并已设异常。
 * @note 推迟 PyTuple_New 至全部采集与 __lt__ 排序完成之后，确保零 <NULL> 元组槽位跨越任何 Python/GC 回调窗口。
 */
[[nodiscard]] inline auto BuildFlatKey(PyObjectPtr prefixObj, PyObjectPtr kwargs) noexcept -> PyRef
{
    const auto kwLen { (kwargs != nullptr) ? PyDict_Size(kwargs) : PySsize { 0 } };
    if (kwLen <= 0)
        return PyRef::Borrow(prefixObj);

    const auto& keys { GetInternedKeys() };
    if (keys.kwMarker == nullptr)
    {
        static_cast<void>(PyErr_NoMemory());
        return {};
    }

    if (kwLen == 1)
    {
        PySsize pos {};
        PyObjectPtr rawK {};
        PyObjectPtr rawV {};
        if (PyDict_Next(kwargs, &pos, &rawK, &rawV) == 0)
            return PyRef::Borrow(prefixObj);
        auto kHold { PyRef::Borrow(rawK) };
        auto vHold { PyRef::Borrow(rawV) };

        auto keyTuple { PyRef::Adopt(PyTuple_New(4)) };
        if (!keyTuple)
            return {};
        PyIncRef(prefixObj);
        PyTuple_SetItem(keyTuple.Get(), 0, prefixObj);
        PyIncRef(keys.kwMarker);
        PyTuple_SetItem(keyTuple.Get(), 1, keys.kwMarker);
        PyTuple_SetItem(keyTuple.Get(), 2, kHold.Release());
        PyTuple_SetItem(keyTuple.Get(), 3, vHold.Release());
        return keyTuple;
    }

    using KvPair = std::pair<PyRef, PyRef>;
    constexpr PySsize stackCap { 16 };
    KvPair stackPairs[stackCap] {};
    std::unique_ptr<KvPair[]> heapPairs {};
    RawPtr<KvPair> pairs { stackPairs };

    if (kwLen > stackCap)
    {
        heapPairs.reset(new (std::nothrow) KvPair[static_cast<std::size_t>(kwLen)] {});
        if (!heapPairs)
        {
            static_cast<void>(PyErr_NoMemory());
            return {};
        }
        pairs = heapPairs.get();
    }

    PySsize pos {};
    PySsize count {};
    PyObjectPtr k {};
    PyObjectPtr v {};
    while (PyDict_Next(kwargs, &pos, &k, &v) != 0 && count < kwLen)
        pairs[count++] = { PyRef::Borrow(k), PyRef::Borrow(v) };

    if (count == 0)
        return PyRef::Borrow(prefixObj);

    // 按关键字键名进行稳定插入排序（尚未分配结果元组，彻底免疫 __lt__/GC 窗口暴露 <NULL> 元组）
    for (PySsize i { 1 }; i < count; ++i)
    {
        auto cur { std::move(pairs[i]) };
        PySsize j { i - 1 };
        while (j >= 0)
        {
            const auto lt { PyObject_RichCompareBool(cur.first.Get(), pairs[j].first.Get(), pyLt) };
            if (lt < 0)
                return {};
            if (lt == 0)
                break;
            pairs[j + 1] = std::move(pairs[j]);
            --j;
        }
        pairs[j + 1] = std::move(cur);
    }

    auto keyTuple { PyRef::Adopt(PyTuple_New(2 + count * 2)) };
    if (!keyTuple)
        return {};
    PyIncRef(prefixObj);
    PyTuple_SetItem(keyTuple.Get(), 0, prefixObj);
    PyIncRef(keys.kwMarker);
    PyTuple_SetItem(keyTuple.Get(), 1, keys.kwMarker);

    PySsize slot { 2 };
    for (PySsize i {}; i < count; ++i)
    {
        PyTuple_SetItem(keyTuple.Get(), slot++, pairs[i].first.Release());
        PyTuple_SetItem(keyTuple.Get(), slot++, pairs[i].second.Release());
    }
    return keyTuple;
}

/**
 * @brief 从 caches 模块字典快速读取布尔开关值。
 * @param dict caches.__dict__ 指针。
 * @param key 驻留键对象。
 * @returns 1=真，0=假或不存在，-1=读取出错且已设异常。
 */
[[nodiscard]] inline auto ReadBoolFlag(PyObjectPtr dict, PyObjectPtr key) noexcept -> int
{
    auto* val { PyDict_GetItemWithError(dict, key) };
    if (val == nullptr)
        return PyErr_Occurred() != nullptr ? -1 : 0;
    auto valHold { PyRef::Borrow(val) };
    return PyObject_IsTrue(valHold.Get());
}

/**
 * @brief 从 caches 模块字典快速读取整数版本号。
 * @param dict caches.__dict__ 指针。
 * @param key 驻留键对象。
 * @returns 当前版本号（读取异常时返回 -1 并清除错误）。
 */
[[nodiscard]] inline auto ReadGlobalVersion(PyObjectPtr dict, PyObjectPtr key) noexcept -> long long
{
    auto* val { PyDict_GetItemWithError(dict, key) };
    if (val == nullptr)
    {
        if (PyErr_Occurred() != nullptr)
        {
            PyErr_Clear();
            return -1;
        }
        return 0;
    }
    auto valHold { PyRef::Borrow(val) };
    const auto ver { PyLong_AsLongLong(valHold.Get()) };
    if (ver == -1 && PyErr_Occurred() != nullptr)
    {
        PyErr_Clear();
        return -1;
    }
    return ver;
}

/**
 * @brief 将对象自身安全注册进 caches.all_cached_functions WeakSet。
 * @param self 待注册的可调用包装对象。
 * @param cachesDict caches.__dict__。
 */
inline auto RegisterInAllCachedFunctions(PyObjectPtr self, PyObjectPtr cachesDict) noexcept -> void
{
    auto& keys { GetInternedKeys() };
    auto* allSet { PyDict_GetItem(cachesDict, keys.allCachedFunctions) };
    if (allSet == nullptr)
        return;
    auto allSetHold { PyRef::Borrow(allSet) };
    auto addMethod { PyRef::Adopt(PyObject_GetAttr(allSetHold.Get(), keys.add)) };
    if (!addMethod)
    {
        PyErr_Clear();
        return;
    }
    auto argTuple { PyRef::Adopt(PyTuple_New(1)) };
    if (!argTuple)
    {
        PyErr_Clear();
        return;
    }
    PyIncRef(self);
    PyTuple_SetItem(argTuple.Get(), 0, self);
    auto ignored { PyRef::Adopt(PyObject_Call(addMethod.Get(), argTuple.Get(), nullptr)) };
    if (!ignored)
        PyErr_Clear();
}

/** @brief FastCachedTest 循环 GC 遍历槽。 */
[[nodiscard]] inline auto FastCachedTestTraverse(
    PyObjectPtr rawSelf,
    RawPtr<VisitProc> visit,
    RawPtr<void> arg
) noexcept -> int
{
    auto* self { reinterpret_cast<RawPtr<FastCachedTestObject>>(rawSelf) };
    if (const auto r { PyVisit(self->origFn, visit, arg) }; r != 0) return r;
    if (const auto r { PyVisit(self->cachesDict, visit, arg) }; r != 0) return r;
    if (const auto r { PyVisit(self->cacheDict, visit, arg) }; r != 0) return r;
    return 0;
}

/** @brief FastCachedTest 循环 GC 清理槽。 */
[[nodiscard]] inline auto FastCachedTestClear(PyObjectPtr rawSelf) noexcept -> int
{
    auto* self { reinterpret_cast<RawPtr<FastCachedTestObject>>(rawSelf) };
    PyClear(self->origFn);
    PyClear(self->cachesDict);
    PyClear(self->cacheDict);
    return 0;
}

/** @brief FastCachedTest 析构函数（遵循 CPython 循环 GC 销毁顺序）。 */
inline auto FastCachedTestDealloc(PyObjectPtr rawSelf) noexcept -> void
{
    auto* self { reinterpret_cast<RawPtr<FastCachedTestObject>>(rawSelf) };
    PyObject_GC_UnTrack(rawSelf);
    if (self->weakrefList != nullptr)
        PyObject_ClearWeakRefs(rawSelf);
    static_cast<void>(FastCachedTestClear(rawSelf));
    PyObject_GC_Del(rawSelf);
}

/** @brief FastCachedTest 描述符绑定协议（确保挂在类属性上时自动绑定 self）。 */
[[nodiscard]] inline auto FastCachedTestDescrGet(PyObjectPtr self, PyObjectPtr obj, PyObjectPtr /*type*/) noexcept -> PyObjectPtr
{
    if (obj == nullptr || obj == PyNone())
    {
        PyIncRef(self);
        return self;
    }
    return PyMethod_New(self, obj);
}

/** @brief FastCachedTest 热路径调用入口（零 Python 字节码、零 KeyError 异常、零 frozenset 分配）。 */
[[nodiscard]] inline auto FastCachedTestCall(PyObjectPtr rawSelf, PyObjectPtr args, PyObjectPtr kwargs) noexcept -> PyObjectPtr
{
    auto* self { reinterpret_cast<RawPtr<FastCachedTestObject>>(rawSelf) };
    if (self->origFn == nullptr || self->cachesDict == nullptr || self->cacheDict == nullptr)
    {
        PyErr_SetString(PyExc_RuntimeError, "FastCachedTest has been cleared by GC.");
        return nullptr;
    }
    auto& keys { GetInternedKeys() };

    // 先拷贝私有 kwargs 快照再校验非字符串键（杜绝 PyDict_Copy GC 竞态注入且先于任何 skip_cache/skip_cache_once 副作用）
    PyRef kwSnap {};
    if (kwargs != nullptr && PyDict_Size(kwargs) > 0)
    {
        kwSnap = PyRef::Adopt(PyDict_Copy(kwargs));
        if (!kwSnap)
            return nullptr;
        if (!AreAllCacheKwKeysStrings(kwSnap.Get(), keys.skipCache->obType))
        {
            PyErr_SetString(PyExc_TypeError, "keywords must be strings");
            return nullptr;
        }
    }
    auto* kwPtr { (kwSnap && PyDict_Size(kwSnap.Get()) > 0) ? kwSnap.Get() : nullptr };

    const auto skipFlag { ReadBoolFlag(self->cachesDict, keys.skipCache) };
    if (skipFlag < 0)
        return nullptr;
    if (skipFlag != 0)
        return PyObject_Call(self->origFn, args, kwPtr);

    if (PyTuple_Size(args) < 1)
        return PyObject_Call(self->origFn, args, kwPtr);

    auto* testObj { PyTuple_GetItem(args, 0) };
    const auto gv { ReadGlobalVersion(self->cachesDict, keys.globalCacheVersion) };
    const auto skipOnceFlag { ReadBoolFlag(self->cachesDict, keys.skipCacheOnce) };
    if (skipOnceFlag < 0)
        return nullptr;

    if (skipOnceFlag != 0)
    {
        // 严格对齐 EA caches.py：skip_cache_once 无条件清缓存并重置标志，不调用 qualifies_for_cache_clear()
        if (PyDict_SetItem(self->cachesDict, keys.skipCacheOnce, PyFalse()) != 0)
            return nullptr;
        PyDict_Clear(self->cacheDict);
        self->cacheVersion = gv;
    }
    else if (gv != self->cacheVersion)
    {
        // 严格遵守 EA qualifies_for_cache_clear() 契约
        auto qualMethod { PyRef::Adopt(PyObject_GetAttr(testObj, keys.qualifiesForClear)) };
        auto shouldClear { false };
        if (qualMethod)
        {
            auto qualRes { PyRef::Adopt(PyObject_Call(qualMethod.Get(), keys.emptyTuple, nullptr)) };
            if (!qualRes)
                return nullptr;
            const auto qt { PyObject_IsTrue(qualRes.Get()) };
            if (qt < 0)
                return nullptr;
            shouldClear = (qt != 0);
        }
        else
        {
            if (PyErr_ExceptionMatches(PyExc_AttributeError) == 0)
                return nullptr;
            PyErr_Clear();
            shouldClear = true;
        }

        if (shouldClear)
        {
            PyDict_Clear(self->cacheDict);
            self->cacheVersion = gv;
        }
    }

    // 统一以位置参数元组 args + 私有 kwargs 快照建键，杜绝键碰撞与回调字典变异毒害
    auto keyRef { BuildFlatKey(args, kwPtr) };
    if (!keyRef)
        return nullptr;

    // PyDict_GetItemWithError 区分“未命中”与“哈希/比较异常”：仅 TypeError 不可哈希跳过缓存，其余异常如实传播
    auto* hit { PyDict_GetItemWithError(self->cacheDict, keyRef.Get()) };
    if (hit != nullptr)
    {
        PyIncRef(hit);
        return hit;
    }
    if (PyErr_Occurred() != nullptr)
    {
        if (PyErr_ExceptionMatches(PyExc_TypeError) != 0)
        {
            PyErr_Clear();
            return PyObject_Call(self->origFn, args, kwPtr);
        }
        return nullptr;
    }

    auto computed { PyRef::Adopt(PyObject_Call(self->origFn, args, kwPtr)) };
    if (!computed)
        return nullptr;

    if (PyDict_SetItem(self->cacheDict, keyRef.Get(), computed.Get()) != 0)
    {
        if (PyErr_ExceptionMatches(PyExc_TypeError) != 0)
            PyErr_Clear();
        else
            return nullptr;
    }

    return computed.Release();
}

/** @brief 读取 FastCachedTest.cache 属性。 */
[[nodiscard]] inline auto FastCachedTestGetCache(PyObjectPtr rawSelf, RawPtr<void>) noexcept -> PyObjectPtr
{
    auto* self { reinterpret_cast<RawPtr<FastCachedTestObject>>(rawSelf) };
    if (self->cacheDict == nullptr)
        return ReturnPyNone();
    PyIncRef(self->cacheDict);
    return self->cacheDict;
}

/** @brief 读取 FastCachedTest.cache_version 属性。 */
[[nodiscard]] inline auto FastCachedTestGetVersion(PyObjectPtr rawSelf, RawPtr<void>) noexcept -> PyObjectPtr
{
    auto* self { reinterpret_cast<RawPtr<FastCachedTestObject>>(rawSelf) };
    return PyLong_FromLongLong(self->cacheVersion);
}

/** @brief 写入 FastCachedTest.cache_version 属性。 */
[[nodiscard]] inline auto FastCachedTestSetVersion(PyObjectPtr rawSelf, PyObjectPtr val, RawPtr<void>) noexcept -> int
{
    if (val == nullptr)
    {
        PyErr_SetString(PyExc_AttributeError, "can't delete attribute 'cache_version'");
        return -1;
    }
    auto* self { reinterpret_cast<RawPtr<FastCachedTestObject>>(rawSelf) };
    const auto v { PyLong_AsLongLong(val) };
    if (v == -1 && PyErr_Occurred() != nullptr)
        return -1;
    self->cacheVersion = v;
    return 0;
}

/** @brief 读取 FastCachedTest.__wrapped__ 属性。 */
[[nodiscard]] inline auto FastCachedTestGetWrapped(PyObjectPtr rawSelf, RawPtr<void>) noexcept -> PyObjectPtr
{
    auto* self { reinterpret_cast<RawPtr<FastCachedTestObject>>(rawSelf) };
    if (self->origFn == nullptr)
        return ReturnPyNone();
    PyIncRef(self->origFn);
    return self->origFn;
}

/** @brief 读取原生加速标记属性 _simturbo_l1_fast_test。 */
[[nodiscard]] inline auto FastCachedTestGetMarker(PyObjectPtr, RawPtr<void>) noexcept -> PyObjectPtr
{
    return PyBool_FromLong(1);
}

/** @brief FastCachedTest 属性定义表。 */
inline PyGetSetDef fastCachedTestGetSet[] {
    { "cache", &FastCachedTestGetCache, nullptr, "Underlying cache dict.", nullptr },
    { "cache_version", &FastCachedTestGetVersion, &FastCachedTestSetVersion, "Synchronized global cache version.", nullptr },
    { "__wrapped__", &FastCachedTestGetWrapped, nullptr, "Original unwrapped function.", nullptr },
    { "_simturbo_l1_fast_test", &FastCachedTestGetMarker, nullptr, "SimTurbo L2 native marker.", nullptr },
    { nullptr, nullptr, nullptr, nullptr, nullptr }
};

/**
 * @brief 获取并确保初始化的 FastCachedTest 类型对象。
 * @returns 就绪的 PyTypePtr。
 */
[[nodiscard]] inline auto GetFastCachedTestType() noexcept -> PyTypePtr
{
    static PyTypeObject typeObj {
        .obBase = { { 1, nullptr }, 0 },
        .tpName = "simturbo_native_x64.FastCachedTest",
        .tpBasicsize = static_cast<PySsize>(sizeof(FastCachedTestObject)),
        .tpItemsize = 0,
        .tpDealloc = &FastCachedTestDealloc,
        .tpCall = &FastCachedTestCall,
        .tpFlags = tpFlagsDefaultGc,
        .tpDoc = "BBXY C++23 native zero-exception @cached_test callable descriptor.",
        .tpTraverse = &FastCachedTestTraverse,
        .tpClear = &FastCachedTestClear,
        .tpWeaklistoffset = static_cast<PySsize>(offsetof(FastCachedTestObject, weakrefList)),
        .tpGetset = fastCachedTestGetSet,
        .tpDescrGet = &FastCachedTestDescrGet
    };
    return &typeObj;
}

/** @brief FastCached 循环 GC 遍历槽。 */
[[nodiscard]] inline auto FastCachedTraverse(
    PyObjectPtr rawSelf,
    RawPtr<VisitProc> visit,
    RawPtr<void> arg
) noexcept -> int
{
    auto* self { reinterpret_cast<RawPtr<FastCachedObject>>(rawSelf) };
    if (const auto r { PyVisit(self->origFn, visit, arg) }; r != 0) return r;
    if (const auto r { PyVisit(self->cachesDict, visit, arg) }; r != 0) return r;
    if (const auto r { PyVisit(self->cacheDict, visit, arg) }; r != 0) return r;
    if (const auto r { PyVisit(self->keyFn, visit, arg) }; r != 0) return r;
    return 0;
}

/** @brief FastCached 循环 GC 清理槽。 */
[[nodiscard]] inline auto FastCachedClear(PyObjectPtr rawSelf) noexcept -> int
{
    auto* self { reinterpret_cast<RawPtr<FastCachedObject>>(rawSelf) };
    PyClear(self->origFn);
    PyClear(self->cachesDict);
    PyClear(self->cacheDict);
    PyClear(self->keyFn);
    return 0;
}

/** @brief FastCached（普通 @cached）析构函数（遵循 CPython 循环 GC 销毁顺序）。 */
inline auto FastCachedDealloc(PyObjectPtr rawSelf) noexcept -> void
{
    auto* self { reinterpret_cast<RawPtr<FastCachedObject>>(rawSelf) };
    PyObject_GC_UnTrack(rawSelf);
    if (self->weakrefList != nullptr)
        PyObject_ClearWeakRefs(rawSelf);
    static_cast<void>(FastCachedClear(rawSelf));
    PyObject_GC_Del(rawSelf);
}

/** @brief FastCached 热路径调用入口（对应 EA caches.py:133 普通 @cached）。 */
[[nodiscard]] inline auto FastCachedCall(PyObjectPtr rawSelf, PyObjectPtr args, PyObjectPtr kwargs) noexcept -> PyObjectPtr
{
    auto* self { reinterpret_cast<RawPtr<FastCachedObject>>(rawSelf) };
    if (self->origFn == nullptr || self->cachesDict == nullptr || self->cacheDict == nullptr)
    {
        PyErr_SetString(PyExc_RuntimeError, "FastCached has been cleared by GC.");
        return nullptr;
    }
    auto& keys { GetInternedKeys() };

    // 先拷贝私有 kwargs 快照再校验非字符串键（杜绝 PyDict_Copy GC 竞态注入且先于任何 skip_cache/版本清理副作用）
    PyRef kwSnap {};
    if (kwargs != nullptr && PyDict_Size(kwargs) > 0)
    {
        kwSnap = PyRef::Adopt(PyDict_Copy(kwargs));
        if (!kwSnap)
            return nullptr;
        if (!AreAllCacheKwKeysStrings(kwSnap.Get(), keys.skipCache->obType))
        {
            PyErr_SetString(PyExc_TypeError, "keywords must be strings");
            return nullptr;
        }
    }
    auto* kwPtr { (kwSnap && PyDict_Size(kwSnap.Get()) > 0) ? kwSnap.Get() : nullptr };

    const auto skipFlag { ReadBoolFlag(self->cachesDict, keys.skipCache) };
    if (skipFlag < 0)
        return nullptr;
    if (skipFlag != 0)
        return PyObject_Call(self->origFn, args, kwPtr);

    const auto gv { ReadGlobalVersion(self->cachesDict, keys.globalCacheVersion) };
    if (gv != self->cacheVersion)
    {
        PyDict_Clear(self->cacheDict);
        self->cacheVersion = gv;
    }

    auto keyRef {
        (self->keyFn != nullptr)
            ? PyRef::Adopt(PyObject_Call(self->keyFn, args, kwPtr))
            : BuildFlatKey(args, kwPtr)
    };
    if (!keyRef)
        return nullptr;

    auto* hit { PyDict_GetItemWithError(self->cacheDict, keyRef.Get()) };
    if (hit != nullptr)
    {
        PyIncRef(hit);
        return hit;
    }
    if (PyErr_Occurred() != nullptr)
    {
        if (PyErr_ExceptionMatches(PyExc_TypeError) != 0)
        {
            PyErr_Clear();
            return PyObject_Call(self->origFn, args, kwPtr);
        }
        return nullptr;
    }

    auto computed { PyRef::Adopt(PyObject_Call(self->origFn, args, kwPtr)) };
    if (!computed)
        return nullptr;

    // 先写入缓存，确认成功后再按 maxsize 淘汰最老项，避免写入失败时误驱逐有效缓存
    if (PyDict_SetItem(self->cacheDict, keyRef.Get(), computed.Get()) != 0)
    {
        if (PyErr_ExceptionMatches(PyExc_TypeError) != 0)
            PyErr_Clear();
        else
            return nullptr;
    }
    else if (self->maxSize > 0)
    {
        while (PyDict_Size(self->cacheDict) > self->maxSize)
        {
            PySsize pos {};
            PyObjectPtr oldestKey {};
            PyObjectPtr oldestVal {};
            if (PyDict_Next(self->cacheDict, &pos, &oldestKey, &oldestVal) == 0)
                break;
            // 保活借用键引用，防止 PyDict_DelItem 内部 __hash__/__eq__ 或析构导致 UAF
            auto oldestKeyHold { PyRef::Borrow(oldestKey) };
            if (PyDict_DelItem(self->cacheDict, oldestKeyHold.Get()) != 0)
            {
                PyErr_Clear();
                break;
            }
        }
    }

    return computed.Release();
}

/** @brief 读取 FastCached.cache 属性。 */
[[nodiscard]] inline auto FastCachedGetCache(PyObjectPtr rawSelf, RawPtr<void>) noexcept -> PyObjectPtr
{
    auto* self { reinterpret_cast<RawPtr<FastCachedObject>>(rawSelf) };
    if (self->cacheDict == nullptr)
        return ReturnPyNone();
    PyIncRef(self->cacheDict);
    return self->cacheDict;
}

/** @brief 读取 FastCached.cache_version 属性。 */
[[nodiscard]] inline auto FastCachedGetVersion(PyObjectPtr rawSelf, RawPtr<void>) noexcept -> PyObjectPtr
{
    auto* self { reinterpret_cast<RawPtr<FastCachedObject>>(rawSelf) };
    return PyLong_FromLongLong(self->cacheVersion);
}

/** @brief 写入 FastCached.cache_version 属性。 */
[[nodiscard]] inline auto FastCachedSetVersion(PyObjectPtr rawSelf, PyObjectPtr val, RawPtr<void>) noexcept -> int
{
    if (val == nullptr)
    {
        PyErr_SetString(PyExc_AttributeError, "can't delete attribute 'cache_version'");
        return -1;
    }
    auto* self { reinterpret_cast<RawPtr<FastCachedObject>>(rawSelf) };
    const auto v { PyLong_AsLongLong(val) };
    if (v == -1 && PyErr_Occurred() != nullptr)
        return -1;
    self->cacheVersion = v;
    return 0;
}

/** @brief 读取 FastCached.__wrapped__ / uncached_function 属性。 */
[[nodiscard]] inline auto FastCachedGetWrapped(PyObjectPtr rawSelf, RawPtr<void>) noexcept -> PyObjectPtr
{
    auto* self { reinterpret_cast<RawPtr<FastCachedObject>>(rawSelf) };
    if (self->origFn == nullptr)
        return ReturnPyNone();
    PyIncRef(self->origFn);
    return self->origFn;
}

/** @brief 读取 FastCached 原生标记属性。 */
[[nodiscard]] inline auto FastCachedGetMarker(PyObjectPtr, RawPtr<void>) noexcept -> PyObjectPtr
{
    return PyBool_FromLong(1);
}

/** @brief FastCached 属性定义表。 */
inline PyGetSetDef fastCachedGetSet[] {
    { "cache", &FastCachedGetCache, nullptr, "Underlying cache dict.", nullptr },
    { "cache_version", &FastCachedGetVersion, &FastCachedSetVersion, "Synchronized global cache version.", nullptr },
    { "__wrapped__", &FastCachedGetWrapped, nullptr, "Original unwrapped function.", nullptr },
    { "uncached_function", &FastCachedGetWrapped, nullptr, "EA caches.uncached compatibility alias.", nullptr },
    { "_simturbo_l1_fast_cached", &FastCachedGetMarker, nullptr, "SimTurbo L2 native marker.", nullptr },
    { nullptr, nullptr, nullptr, nullptr, nullptr }
};

/**
 * @brief 获取 FastCached 类型对象。
 * @returns 就绪的 PyTypePtr。
 */
[[nodiscard]] inline auto GetFastCachedType() noexcept -> PyTypePtr
{
    static PyTypeObject typeObj {
        .obBase = { { 1, nullptr }, 0 },
        .tpName = "simturbo_native_x64.FastCached",
        .tpBasicsize = static_cast<PySsize>(sizeof(FastCachedObject)),
        .tpItemsize = 0,
        .tpDealloc = &FastCachedDealloc,
        .tpCall = &FastCachedCall,
        .tpFlags = tpFlagsDefaultGc,
        .tpDoc = "BBXY C++23 native zero-exception @cached callable descriptor.",
        .tpTraverse = &FastCachedTraverse,
        .tpClear = &FastCachedClear,
        .tpWeaklistoffset = static_cast<PySsize>(offsetof(FastCachedObject, weakrefList)),
        .tpGetset = fastCachedGetSet,
        .tpDescrGet = &FastCachedTestDescrGet
    };
    return &typeObj;
}

/**
 * @brief 工厂函数：构造并注册一个原生 FastCachedTest 实例。
 * @param origFn 原始未缓存函数。
 * @param cachesMod caches 模块或带有 __dict__ 的模拟对象。
 * @returns 拥有引用的新 FastCachedTest 对象。
 */
[[nodiscard]] inline auto CreateFastCachedTest(PyObjectPtr origFn, PyObjectPtr cachesMod) noexcept -> PyObjectPtr
{
    auto cachesDictRef { PyRef::Borrow(PyModule_GetDict(cachesMod)) };
    if (!cachesDictRef)
    {
        PyErr_Clear();
        auto dictAttrName { PyRef::Adopt(PyUnicode_FromString("__dict__")) };
        if (!dictAttrName)
            return nullptr;
        cachesDictRef = PyRef::Adopt(PyObject_GetAttr(cachesMod, dictAttrName.Get()));
        if (!cachesDictRef)
            return nullptr;
    }
    if (PyType_IsSubtype(cachesDictRef.Get()->obType, &PyDict_Type) == 0)
    {
        PyErr_SetString(PyExc_TypeError, "cachesMod.__dict__ must be a dict.");
        return nullptr;
    }

    auto cacheDictRef { PyRef::Adopt(PyDict_New()) };
    if (!cacheDictRef)
        return nullptr;

    auto objRef { PyRef::Adopt(PyType_GenericAlloc(GetFastCachedTestType(), 0)) };
    if (!objRef)
        return nullptr;

    auto* self { reinterpret_cast<RawPtr<FastCachedTestObject>>(objRef.Get()) };
    PyIncRef(origFn);
    self->origFn = origFn;
    self->cachesDict = cachesDictRef.Release();
    self->cacheDict = cacheDictRef.Release();
    self->cacheVersion = ReadGlobalVersion(self->cachesDict, GetInternedKeys().globalCacheVersion);
    self->weakrefList = nullptr;

    RegisterInAllCachedFunctions(objRef.Get(), self->cachesDict);
    return objRef.Release();
}

/**
 * @brief 工厂函数：构造并注册一个原生 FastCached 实例（可选支持自定义 key_fn）。
 * @param origFn 原始未缓存函数。
 * @param cachesMod caches 模块对象。
 * @param maxSize 最大容量（<=0 表示不限）。
 * @param keyFn 可选自定义键构造函数（nullptr 或 Py_None 表示标准扁平键）。
 * @returns 拥有引用的新 FastCached 对象。
 */
[[nodiscard]] inline auto CreateFastCached(
    PyObjectPtr origFn,
    PyObjectPtr cachesMod,
    PySsize maxSize,
    PyObjectPtr keyFn = nullptr
) noexcept -> PyObjectPtr
{
    auto cachesDictRef { PyRef::Borrow(PyModule_GetDict(cachesMod)) };
    if (!cachesDictRef)
    {
        PyErr_Clear();
        auto dictAttrName { PyRef::Adopt(PyUnicode_FromString("__dict__")) };
        if (!dictAttrName)
            return nullptr;
        cachesDictRef = PyRef::Adopt(PyObject_GetAttr(cachesMod, dictAttrName.Get()));
        if (!cachesDictRef)
            return nullptr;
    }
    if (PyType_IsSubtype(cachesDictRef.Get()->obType, &PyDict_Type) == 0)
    {
        PyErr_SetString(PyExc_TypeError, "cachesMod.__dict__ must be a dict.");
        return nullptr;
    }

    auto cacheDictRef { PyRef::Adopt(PyDict_New()) };
    if (!cacheDictRef)
        return nullptr;

    auto objRef { PyRef::Adopt(PyType_GenericAlloc(GetFastCachedType(), 0)) };
    if (!objRef)
        return nullptr;

    auto* self { reinterpret_cast<RawPtr<FastCachedObject>>(objRef.Get()) };
    PyIncRef(origFn);
    self->origFn = origFn;
    self->cachesDict = cachesDictRef.Release();
    self->cacheDict = cacheDictRef.Release();
    if (keyFn != nullptr && keyFn != PyNone())
    {
        PyIncRef(keyFn);
        self->keyFn = keyFn;
    }
    else
    {
        self->keyFn = nullptr;
    }
    self->maxSize = maxSize;
    self->cacheVersion = ReadGlobalVersion(self->cachesDict, GetInternedKeys().globalCacheVersion);
    self->weakrefList = nullptr;

    RegisterInAllCachedFunctions(objRef.Get(), self->cachesDict);
    return objRef.Release();
}
}
