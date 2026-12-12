module;

#include <algorithm>
#include <array>
#include <cstddef>
#include <cstdint>
#include <new>
#include <unordered_map>
#include <vector>

export module BBXY.SimTurbo.FastAopPipeline;

import BBXY.SimTurbo.CPythonAbi;

export namespace BBXY::SimTurbo
{
/**
 * @brief 4.0 互动枚举、AOP 零帧构造与不可变二元记忆化的驻留属性表。
 */
struct AopPipelineAttrs
{
    /** @brief "rallyable" */
    PyObjectPtr attrRallyable {};
    /** @brief "only_available_as_rally" */
    PyObjectPtr attrOnlyRally {};
    /** @brief "allow_forward_from_inventory" */
    PyObjectPtr attrAllowFwdInv {};
    /** @brief "from_inventory_to_owner" */
    PyObjectPtr attrFromInvOwner {};
    /** @brief "generate_aop" */
    PyObjectPtr attrGenerateAop {};
    /** @brief "__func__" */
    PyObjectPtr attrFunc {};
    /** @brief "sim" */
    PyObjectPtr attrSim {};
    /** @brief "source" */
    PyObjectPtr attrSource {};
    /** @brief "shift_held" */
    PyObjectPtr attrShiftHeld {};
    /** @brief "debug" */
    PyObjectPtr attrDebug {};
    /** @brief "cheat" */
    PyObjectPtr attrCheat {};
    /** @brief "context" */
    PyObjectPtr attrContext {};
    /** @brief "_super_affordances" */
    PyObjectPtr attrPrivSuperAffs {};
    /** @brief "component_super_affordances_gen" */
    PyObjectPtr attrCompSaGen {};
    /** @brief "_potential_behavior_affordances_gen" */
    PyObjectPtr attrPotBehGen {};
    /** @brief "is_affordance_available" */
    PyObjectPtr attrIsAffAvail {};
    /** @brief "affordance" */
    PyObjectPtr attrAffordance {};
    /** @brief "super_affordance" */
    PyObjectPtr attrSuperAffordance {};
    /** @brief "aop_id" */
    PyObjectPtr attrAopId {};
    /** @brief "_constraint_cache" */
    PyObjectPtr attrConstraintCache {};
    /** @brief "super_interaction" */
    PyObjectPtr attrSuperInteraction {};
    /** @brief "_target" */
    PyObjectPtr attrPrivTarget {};
    /** @brief "ref" */
    PyObjectPtr attrRef {};
    /** @brief "content_score" */
    PyObjectPtr attrContentScore {};
    /** @brief "autonomy_selection_time" */
    PyObjectPtr attrAutonomySelTime {};
    /** @brief "lifetime_in_steps" */
    PyObjectPtr attrLifetimeSteps {};
    /** @brief "_liabilities" */
    PyObjectPtr attrLiabilities {};
    /** @brief "skip_safe_tests" */
    PyObjectPtr attrSkipSafeTests {};
    /** @brief "skip_test_on_execute" */
    PyObjectPtr attrSkipTestExec {};
    /** @brief "show_posture_incompatible_icon" */
    PyObjectPtr attrShowPostureIcon {};
    /** @brief "_kwargs" */
    PyObjectPtr attrKwargs {};
    /** @brief "__init__" */
    PyObjectPtr attrInit {};
    /** @brief "liabilities" */
    PyObjectPtr attrLiabilitiesKw {};
    /** @brief "target" */
    PyObjectPtr attrTargetKw {};
    /** @brief 复用的全局整数 0。 */
    PyObjectPtr intZero {};
    /** @brief 复用的全局整数 1。 */
    PyObjectPtr intOne {};
    /** @brief 复用的全局空元组 ()。 */
    PyObjectPtr emptyTuple {};
    /** @brief 复用的全局空字典（仅用于校验，构造 AOP 时需独立新字典）。 */
    PyObjectPtr kwContextDictKey {};
};

/**
 * @brief 获取并惰性初始化 AOP 管线驻留属性表。
 * @returns AopPipelineAttrs 引用。
 */
[[nodiscard]] inline auto GetAopAttrs() noexcept -> AopPipelineAttrs&
{
    static AopPipelineAttrs attrs {};
    if (attrs.attrRallyable == nullptr)
    {
        attrs.attrRallyable = PyUnicode_InternFromString("rallyable");
        attrs.attrOnlyRally = PyUnicode_InternFromString("only_available_as_rally");
        attrs.attrAllowFwdInv = PyUnicode_InternFromString("allow_forward_from_inventory");
        attrs.attrFromInvOwner = PyUnicode_InternFromString("from_inventory_to_owner");
        attrs.attrGenerateAop = PyUnicode_InternFromString("generate_aop");
        attrs.attrFunc = PyUnicode_InternFromString("__func__");
        attrs.attrSim = PyUnicode_InternFromString("sim");
        attrs.attrSource = PyUnicode_InternFromString("source");
        attrs.attrShiftHeld = PyUnicode_InternFromString("shift_held");
        attrs.attrDebug = PyUnicode_InternFromString("debug");
        attrs.attrCheat = PyUnicode_InternFromString("cheat");
        attrs.attrContext = PyUnicode_InternFromString("context");
        attrs.attrPrivSuperAffs = PyUnicode_InternFromString("_super_affordances");
        attrs.attrCompSaGen = PyUnicode_InternFromString("component_super_affordances_gen");
        attrs.attrPotBehGen = PyUnicode_InternFromString("_potential_behavior_affordances_gen");
        attrs.attrIsAffAvail = PyUnicode_InternFromString("is_affordance_available");
        attrs.attrAffordance = PyUnicode_InternFromString("affordance");
        attrs.attrSuperAffordance = PyUnicode_InternFromString("super_affordance");
        attrs.attrAopId = PyUnicode_InternFromString("aop_id");
        attrs.attrConstraintCache = PyUnicode_InternFromString("_constraint_cache");
        attrs.attrSuperInteraction = PyUnicode_InternFromString("super_interaction");
        attrs.attrPrivTarget = PyUnicode_InternFromString("_target");
        attrs.attrRef = PyUnicode_InternFromString("ref");
        attrs.attrContentScore = PyUnicode_InternFromString("content_score");
        attrs.attrAutonomySelTime = PyUnicode_InternFromString("autonomy_selection_time");
        attrs.attrLifetimeSteps = PyUnicode_InternFromString("lifetime_in_steps");
        attrs.attrLiabilities = PyUnicode_InternFromString("_liabilities");
        attrs.attrSkipSafeTests = PyUnicode_InternFromString("skip_safe_tests");
        attrs.attrSkipTestExec = PyUnicode_InternFromString("skip_test_on_execute");
        attrs.attrShowPostureIcon = PyUnicode_InternFromString("show_posture_incompatible_icon");
        attrs.attrKwargs = PyUnicode_InternFromString("_kwargs");
        attrs.attrInit = PyUnicode_InternFromString("__init__");
        attrs.attrLiabilitiesKw = PyUnicode_InternFromString("liabilities");
        attrs.attrTargetKw = PyUnicode_InternFromString("target");
        attrs.intZero = PyLong_FromLongLong(0);
        attrs.intOne = PyLong_FromLongLong(1);
        attrs.emptyTuple = PyTuple_New(0);
        attrs.kwContextDictKey = attrs.attrContext;
    }
    return attrs;
}

/** @brief 统一单调递增的 uint16 AOP ID 计数器（由 Python 与 C++ 共享，杜绝与 EA 原生成器碰撞）。 */
inline std::uint32_t nextAopIdCounter { 1 };

/**
 * @brief 获取下一个 1..65535 范围内的 AOP ID（等价 EA UniqueIdGenerator(max_num=MAX_UINT16)）。
 * @returns 新 PyLong 对象（拥有引用）。
 */
[[nodiscard]] inline auto NextAopIdPy() noexcept -> PyObjectPtr
{
    const auto id { nextAopIdCounter };
    nextAopIdCounter = (id >= 65535U) ? 1U : (id + 1U);
    return PyLong_FromLongLong(static_cast<long long>(id));
}

/**
 * @brief 将原生 AOP ID 计数器与 EA 原 UniqueIdGenerator 同步。
 * @param nextVal 下一个待分配的 ID（1..65535，越界时归一化到 1..65535）。
 */
inline auto SyncAopIdCounter(std::uint32_t nextVal) noexcept -> void
{
    if (nextVal == 0U || nextVal > 65535U)
        nextAopIdCounter = 1U;
    else
        nextAopIdCounter = nextVal;
}

/**
 * @brief 读取当前原生 AOP ID 计数器下一个待分配值（供停用还原时回写 EA 原生成器）。
 * @returns 1..65535 范围内的当前计数值。
 */
[[nodiscard]] inline auto GetAopIdCounter() noexcept -> std::uint32_t
{
    return nextAopIdCounter;
}

// ============================================================================
// 1. 池化单元素迭代器 SingleItemIter & 空迭代器 EmptyIter（100% 兼容 for/next/iter）
// ============================================================================

/**
 * @brief 池化 1 元素 C 迭代器，替代 Python 单次 yield 生成器帧分配。
 */
struct SingleItemIterObject
{
    /** @brief CPython 标准对象头。 */
    PyObject obBase;
    /** @brief 待产出的唯一元素（产出后置 nullptr）。 */
    PyObjectPtr item;
};

/** @brief SingleItemIter 静态空闲池容量。 */
inline constexpr std::size_t singleIterPoolCap { 32 };

/** @brief SingleItemIter 静态空闲池。 */
inline std::array<RawPtr<SingleItemIterObject>, singleIterPoolCap> singleIterPool {};

/** @brief 空闲池当前元素数。 */
inline std::size_t singleIterPoolCount {};

/** @brief SingleItemIter 析构（归还静态空闲池）。 */
auto SingleItemIterDealloc(PyObjectPtr selfObj) noexcept -> void
{
    auto* self { reinterpret_cast<RawPtr<SingleItemIterObject>>(selfObj) };
    PyClear(self->item);
    if (singleIterPoolCount < singleIterPoolCap)
    {
        singleIterPool[singleIterPoolCount++] = self;
        return;
    }
    PyObject_Free(selfObj);
}

/** @brief SingleItemIter tp_iternext：首次返回 item，后续返回 nullptr 触发 StopIteration。 */
[[nodiscard]] auto SingleItemIterNext(PyObjectPtr selfObj) noexcept -> PyObjectPtr
{
    auto* self { reinterpret_cast<RawPtr<SingleItemIterObject>>(selfObj) };
    auto* out { self->item };
    self->item = nullptr;
    return out;
}

/** @brief SingleItemIter CPython 类型对象。 */
inline PyTypeObject SingleItemIterType {
    { { 1, nullptr }, 0 },
    "simturbo_native_x64.SingleItemIter",
    static_cast<PySsize>(sizeof(SingleItemIterObject)),
    0,
    SingleItemIterDealloc,
    nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, nullptr, nullptr, nullptr,
    nullptr,
    nullptr, nullptr, nullptr, nullptr,
    tpFlagsDefault,
    "Pooled single-item C++23 iterator replacing 1-yield Python generators.",
    nullptr, nullptr, nullptr,
    0,
    PyObject_SelfIter,
    SingleItemIterNext,
    nullptr, nullptr, nullptr,
    nullptr, nullptr, nullptr, nullptr,
    0, nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, 0, nullptr
};

/**
 * @brief 从静态池分配一个 SingleItemIter（接管 ownedItem 所有权）。
 * @param ownedItem 已拥有引用的元素对象（失败时自动释放）。
 * @returns 新 SingleItemIter 对象（拥有引用）。
 */
[[nodiscard]] inline auto AllocSingleItemIter(PyObjectPtr ownedItem) noexcept -> PyObjectPtr
{
    RawPtr<SingleItemIterObject> obj {};
    if (singleIterPoolCount > 0)
    {
        obj = singleIterPool[--singleIterPoolCount];
        obj->obBase.obRefcnt = 1;
        obj->obBase.obType = &SingleItemIterType;
    }
    else
    {
        auto* raw { PyType_GenericAlloc(&SingleItemIterType, 0) };
        if (raw == nullptr)
        {
            PyDecRef(ownedItem);
            return nullptr;
        }
        obj = reinterpret_cast<RawPtr<SingleItemIterObject>>(raw);
    }
    obj->item = ownedItem;
    return reinterpret_cast<PyObjectPtr>(obj);
}

/**
 * @brief 零开销空迭代器对象（永远直接返回 nullptr）。
 */
struct EmptyIterObject
{
    /** @brief CPython 标准对象头。 */
    PyObject obBase;
};

/** @brief EmptyIter 析构。 */
auto EmptyIterDealloc(PyObjectPtr selfObj) noexcept -> void
{
    PyObject_Free(selfObj);
}

/** @brief EmptyIter tp_iternext：立即结束迭代。 */
[[nodiscard]] auto EmptyIterNext(PyObjectPtr) noexcept -> PyObjectPtr
{
    return nullptr;
}

/** @brief EmptyIter CPython 类型对象。 */
inline PyTypeObject EmptyIterType {
    { { 1, nullptr }, 0 },
    "simturbo_native_x64.EmptyIter",
    static_cast<PySsize>(sizeof(EmptyIterObject)),
    0,
    EmptyIterDealloc,
    nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, nullptr, nullptr, nullptr,
    nullptr,
    nullptr, nullptr, nullptr, nullptr,
    tpFlagsDefault,
    "Zero-allocation empty C++23 iterator.",
    nullptr, nullptr, nullptr,
    0,
    PyObject_SelfIter,
    EmptyIterNext,
    nullptr, nullptr, nullptr,
    nullptr, nullptr, nullptr, nullptr,
    0, nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, 0, nullptr
};

/** @brief 返回拥有新引用的 EmptyIter 实例（全局单例复用，零分配）。 */
[[nodiscard]] inline auto GetSharedEmptyIter() noexcept -> PyObjectPtr
{
    static PyObjectPtr singleton {};
    if (singleton == nullptr)
        singleton = PyType_GenericAlloc(&EmptyIterType, 0);
    PyIncRef(singleton);
    return singleton;
}

// ============================================================================
// 2. C++23 直接构造 AffordanceObjectPair + FastAopInit + FastPotentialInteractions
// ============================================================================

/**
 * @brief 将目标对象的弱引用写入 AOP._target（优先 PyWeakref_NewRef 零帧直造）。
 * @param aopObj AffordanceObjectPair 实例。
 * @param target 目标对象（可为 Py_None）。
 * @param fastBaseRef 已知安全的无参 BaseObject.ref 实现（可为 nullptr）。
 * @returns 成功返回 true。
 */
[[nodiscard]] inline auto SetAopTargetWeakref(
    PyObjectPtr aopObj,
    PyObjectPtr target,
    PyObjectPtr fastBaseRef
) noexcept -> bool
{
    const auto& attrs { GetAopAttrs() };
    if (target == nullptr || target == PyNone())
        return PyObject_SetAttr(aopObj, attrs.attrPrivTarget, PyNone()) == 0;

    if (fastBaseRef != nullptr)
    {
        auto refAttr { PyRef::Adopt(PyObject_GetAttr(reinterpret_cast<PyObjectPtr>(target->obType), attrs.attrRef)) };
        if (refAttr && refAttr.Get() == fastBaseRef)
        {
            auto wref { PyRef::Adopt(PyWeakref_NewRef(target, PyNone())) };
            if (!wref)
                return false;
            return PyObject_SetAttr(aopObj, attrs.attrPrivTarget, wref.Get()) == 0;
        }
        if (!refAttr)
            PyErr_Clear();
    }

    auto refMethod { PyRef::Adopt(PyObject_GetAttr(target, attrs.attrRef)) };
    if (!refMethod)
        return false;
    auto wref { PyRef::Adopt(PyObject_Call(refMethod.Get(), attrs.emptyTuple, nullptr)) };
    if (!wref)
        return false;
    return PyObject_SetAttr(aopObj, attrs.attrPrivTarget, wref.Get()) == 0;
}

/**
 * @brief 在 C++23 中直接填充 AffordanceObjectPair 的全部 14 个 EA 契约属性。
 * @param aopObj 新建或待初始化的 AffordanceObjectPair 实例。
 * @param affordance 互动类。
 * @param target 目标对象。
 * @param sa super_affordance。
 * @param si super_interaction。
 * @param liabilities 责任集合或 None。
 * @param skipSafeTests skip_safe_tests 布尔值。
 * @param skipTestExec skip_test_on_execute 布尔值。
 * @param kwargsDict 其余关键字参数字典（可为 nullptr，将新建空字典）。
 * @param fastBaseRef 安全快速 ref 函数指针（可为 nullptr）。
 * @returns 成功返回 true。
 */
[[nodiscard]] inline auto PopulateAopFields(
    PyObjectPtr aopObj,
    PyObjectPtr affordance,
    PyObjectPtr target,
    PyObjectPtr sa,
    PyObjectPtr si,
    PyObjectPtr liabilities,
    PyObjectPtr skipSafeTests,
    PyObjectPtr skipTestExec,
    PyObjectPtr kwargsDict,
    PyObjectPtr fastBaseRef
) noexcept -> bool
{
    const auto& attrs { GetAopAttrs() };
    auto idRef { PyRef::Adopt(NextAopIdPy()) };
    if (!idRef)
        return false;

    PyRef kwCopy {};
    if (kwargsDict == nullptr || PyDict_Size(kwargsDict) == 0)
    {
        kwCopy = PyRef::Adopt(PyDict_New());
        if (!kwCopy)
            return false;
    }
    else
    {
        kwCopy = PyRef::Adopt(PyDict_New());
        if (!kwCopy)
            return false;
        PySsize pos {};
        PyObjectPtr k {};
        PyObjectPtr v {};
        while (PyDict_Next(kwargsDict, &pos, &k, &v) != 0)
        {
            if (PyDict_SetItem(kwCopy.Get(), k, v) != 0)
                return false;
        }
    }

    auto* noneObj { PyNone() };
    auto* falseObj { PyFalse() };

    if (PyObject_SetAttr(aopObj, attrs.attrAffordance, affordance) != 0
        || PyObject_SetAttr(aopObj, attrs.attrSuperAffordance, sa) != 0
        || PyObject_SetAttr(aopObj, attrs.attrAopId, idRef.Get()) != 0
        || PyObject_SetAttr(aopObj, attrs.attrConstraintCache, noneObj) != 0
        || PyObject_SetAttr(aopObj, attrs.attrSuperInteraction, si) != 0
        || !SetAopTargetWeakref(aopObj, target, fastBaseRef)
        || PyObject_SetAttr(aopObj, attrs.attrContentScore, noneObj) != 0
        || PyObject_SetAttr(aopObj, attrs.attrAutonomySelTime, attrs.intZero) != 0
        || PyObject_SetAttr(aopObj, attrs.attrLifetimeSteps, attrs.intOne) != 0
        || PyObject_SetAttr(aopObj, attrs.attrLiabilities, liabilities) != 0
        || PyObject_SetAttr(aopObj, attrs.attrSkipSafeTests, skipSafeTests) != 0
        || PyObject_SetAttr(aopObj, attrs.attrSkipTestExec, skipTestExec) != 0
        || PyObject_SetAttr(aopObj, attrs.attrShowPostureIcon, falseObj) != 0
        || PyObject_SetAttr(aopObj, attrs.attrKwargs, kwCopy.Get()) != 0)
    {
        return false;
    }
    return true;
}

/**
 * @brief SuperInteraction.potential_interactions 原生零帧描述符（消除 74 万次生成器分配）。
 */
struct FastPotentialInterObject
{
    /** @brief CPython 标准对象头。 */
    PyObject obBase;
    /** @brief AffordanceObjectPair 类型对象。 */
    PyTypePtr aopType;
    /** @brief InteractionContext.SOURCE_AUTONOMY 常量。 */
    PyObjectPtr sourceAutonomy;
    /** @brief 原版 SuperInteraction.potential_interactions 函数。 */
    PyObjectPtr origPotFn;
    /** @brief 原版 SuperInteraction.generate_aop 底层函数（用于检测子类是否覆写）。 */
    PyObjectPtr origGenAopFn;
    /** @brief 安全无参 BaseObject.ref 函数（可为 nullptr）。 */
    PyObjectPtr fastBaseRef;
    /** @brief 原版 AffordanceObjectPair.__init__（用于感知外部 Mod 是否覆写 __init__，可为 nullptr）。 */
    PyObjectPtr origAopInit;
};

/** @brief 带 tp_version_tag 校验的 generate_aop 缓存项，自动感知运行期热补丁与类回收。 */
struct StockGenAopEntry
{
    unsigned int versionTag {};
    bool isStock {};
};

/** @brief 缓存每个 SuperInteraction 子类是否使用原版 generate_aop（O(1) 判定覆写）。 */
inline std::unordered_map<PyObjectPtr, StockGenAopEntry> stockGenAopCache {};

/**
 * @brief 检测指定互动类是否直接使用 EA 原版 SuperInteraction.generate_aop。
 * @param clsObj 互动类。
 * @param origGenAopFn 原版 generate_aop 底层函数对象。
 * @returns 使用原版返回 true，自定义覆写返回 false。
 */
[[nodiscard]] inline auto UsesStockGenerateAop(PyObjectPtr clsObj, PyObjectPtr origGenAopFn) noexcept -> bool
{
    if (origGenAopFn == nullptr)
        return false;

    const auto isType { IsPyTypeObject(clsObj) };
    const auto verTag { isType ? reinterpret_cast<PyTypePtr>(clsObj)->tpVersionTag : 0U };
    if (verTag != 0U)
    {
        if (const auto it { stockGenAopCache.find(clsObj) }; it != stockGenAopCache.end() && it->second.versionTag == verTag)
            return it->second.isStock;
    }

    auto genMethod { PyRef::Adopt(PyObject_GetAttr(clsObj, GetAopAttrs().attrGenerateAop)) };
    auto isStock { false };
    if (genMethod)
    {
        if (genMethod.Get() == origGenAopFn)
        {
            isStock = true;
        }
        else
        {
            auto fnRef { PyRef::Adopt(PyObject_GetAttr(genMethod.Get(), GetAopAttrs().attrFunc)) };
            if (fnRef)
                isStock = (fnRef.Get() == origGenAopFn);
            else
                PyErr_Clear();
        }
    }
    else
    {
        PyErr_Clear();
    }

    if (verTag != 0U)
    {
        try
        {
            if (stockGenAopCache.size() >= 8192)
                stockGenAopCache.clear();
            stockGenAopCache[clsObj] = StockGenAopEntry { verTag, isStock };
        }
        catch (const std::bad_alloc&)
        {
        }
    }
    return isStock;
}

/**
 * @brief 轻量绑定对象：将类方法/flexmethod 绑定到目标对象。
 */
struct AopBoundMethodObject
{
    /** @brief CPython 标准对象头。 */
    PyObject obBase;
    /** @brief 所属描述符。 */
    PyObjectPtr descr;
    /** @brief 绑定主对象（cls 或 owner）。 */
    PyObjectPtr primary;
    /** @brief 次对象（flexmethod 的 inst，可为 nullptr）。 */
    PyObjectPtr secondary;
    /** @brief 执行回调。 */
    RawPtr<auto(PyObjectPtr, PyObjectPtr, PyObjectPtr, PyObjectPtr, PyObjectPtr) noexcept -> PyObjectPtr> execFn;
};

/** @brief AopBoundMethod 池容量。 */
inline constexpr std::size_t aopBoundPoolCap { 32 };
/** @brief AopBoundMethod 静态池。 */
inline std::array<RawPtr<AopBoundMethodObject>, aopBoundPoolCap> aopBoundPool {};
/** @brief 池中空闲数量。 */
inline std::size_t aopBoundPoolCount {};

/** @brief AopBoundMethod 析构。 */
auto AopBoundMethodDealloc(PyObjectPtr selfObj) noexcept -> void
{
    auto* self { reinterpret_cast<RawPtr<AopBoundMethodObject>>(selfObj) };
    PyClear(self->descr);
    PyClear(self->primary);
    PyClear(self->secondary);
    self->execFn = nullptr;
    if (aopBoundPoolCount < aopBoundPoolCap)
    {
        aopBoundPool[aopBoundPoolCount++] = self;
        return;
    }
    PyObject_Free(selfObj);
}

/** @brief AopBoundMethod tp_call。 */
[[nodiscard]] auto AopBoundMethodCall(PyObjectPtr selfObj, PyObjectPtr args, PyObjectPtr kwargs) noexcept -> PyObjectPtr
{
    auto* self { reinterpret_cast<RawPtr<AopBoundMethodObject>>(selfObj) };
    return self->execFn(self->descr, self->primary, self->secondary, args, kwargs);
}

/** @brief AopBoundMethod CPython 类型对象。 */
inline PyTypeObject AopBoundMethodType {
    { { 1, nullptr }, 0 },
    "simturbo_native_x64.AopBoundMethod",
    static_cast<PySsize>(sizeof(AopBoundMethodObject)),
    0,
    AopBoundMethodDealloc,
    nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, nullptr, nullptr, nullptr,
    AopBoundMethodCall,
    nullptr, nullptr, nullptr, nullptr,
    tpFlagsDefault,
    "Pooled bound method for SimTurbo v1.0.0 AOP pipeline.",
    nullptr, nullptr, nullptr,
    0, nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, nullptr, nullptr, nullptr,
    0, nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, 0, nullptr
};

/** @brief 从静态池分配 AopBoundMethod。 */
[[nodiscard]] inline auto AllocAopBound(
    PyObjectPtr descr,
    PyObjectPtr primary,
    PyObjectPtr secondary,
    RawPtr<auto(PyObjectPtr, PyObjectPtr, PyObjectPtr, PyObjectPtr, PyObjectPtr) noexcept -> PyObjectPtr> execFn
) noexcept -> PyObjectPtr
{
    RawPtr<AopBoundMethodObject> obj {};
    if (aopBoundPoolCount > 0)
    {
        obj = aopBoundPool[--aopBoundPoolCount];
        obj->obBase.obRefcnt = 1;
        obj->obBase.obType = &AopBoundMethodType;
    }
    else
    {
        auto* raw { PyType_GenericAlloc(&AopBoundMethodType, 0) };
        if (raw == nullptr)
            return nullptr;
        obj = reinterpret_cast<RawPtr<AopBoundMethodObject>>(raw);
    }
    obj->descr = descr;
    PyIncRef(descr);
    obj->primary = primary;
    PyIncRef(primary);
    obj->secondary = secondary;
    PyIncRef(secondary);
    obj->execFn = execFn;
    return reinterpret_cast<PyObjectPtr>(obj);
}

/**
 * @brief SuperInteraction.potential_interactions 原生零帧执行体。
 */
[[nodiscard]] auto ExecPotentialInter(
    PyObjectPtr descrObj,
    PyObjectPtr clsObj,
    PyObjectPtr,
    PyObjectPtr args,
    PyObjectPtr kwargs
) noexcept -> PyObjectPtr
{
    auto* descr { reinterpret_cast<RawPtr<FastPotentialInterObject>>(descrObj) };
    const auto& attrs { GetAopAttrs() };
    const auto nArgs { PyTuple_Size(args) };
    if (nArgs != 2)
    {
        // 非常规位置参数签名安全转发原版
        auto fullArgs { PyRef::Adopt(PyTuple_New(nArgs + 1)) };
        if (!fullArgs)
            return nullptr;
        PyIncRef(clsObj);
        PyTuple_SetItem(fullArgs.Get(), 0, clsObj);
        for (PySsize i {}; i < nArgs; ++i)
        {
            auto* it { PyTuple_GetItem(args, i) };
            PyIncRef(it);
            PyTuple_SetItem(fullArgs.Get(), i + 1, it);
        }
        return PyObject_Call(descr->origPotFn, fullArgs.Get(), kwargs);
    }

    auto* target { PyTuple_GetItem(args, 0) };
    auto* context { PyTuple_GetItem(args, 1) };

    // 1. 判定是否可能触发 Rally（自主模式或非 rallyable 100% 跳过）
    auto rallyRef { PyRef::Adopt(PyObject_GetAttr(clsObj, attrs.attrRallyable)) };
    if (!rallyRef)
        return nullptr;
    const auto rallyTrue { PyObject_IsTrue(rallyRef.Get()) };
    if (rallyTrue < 0)
        return nullptr;

    if (rallyTrue != 0 && context != nullptr && context != PyNone())
    {
        auto simRef { PyRef::Adopt(PyObject_GetAttr(context, attrs.attrSim)) };
        if (!simRef)
            return nullptr;
        if (simRef.Get() != PyNone())
        {
            auto srcRef { PyRef::Adopt(PyObject_GetAttr(context, attrs.attrSource)) };
            if (!srcRef)
                return nullptr;
            const auto isAuto {
                srcRef.Get() == descr->sourceAutonomy
                    ? 1
                    : PyObject_RichCompareBool(srcRef.Get(), descr->sourceAutonomy, pyEq)
            };
            if (isAuto < 0)
                return nullptr;
            if (isAuto == 0)
            {
                // 可能是玩家点击发起的 Rally 互动：100% 透传原版生成器
                auto fullArgs { PyRef::Adopt(PyTuple_New(3)) };
                if (!fullArgs)
                    return nullptr;
                PyIncRef(clsObj);
                PyIncRef(target);
                PyIncRef(context);
                PyTuple_SetItem(fullArgs.Get(), 0, clsObj);
                PyTuple_SetItem(fullArgs.Get(), 1, target);
                PyTuple_SetItem(fullArgs.Get(), 2, context);
                return PyObject_Call(descr->origPotFn, fullArgs.Get(), kwargs);
            }
        }
    }

    // 2. only_available_as_rally 检查
    auto onlyRallyRef { PyRef::Adopt(PyObject_GetAttr(clsObj, attrs.attrOnlyRally)) };
    if (!onlyRallyRef)
        return nullptr;
    const auto onlyRallyTrue { PyObject_IsTrue(onlyRallyRef.Get()) };
    if (onlyRallyTrue < 0)
        return nullptr;
    if (onlyRallyTrue != 0)
        return GetSharedEmptyIter();

    // 3. from_inventory_to_owner 检查
    if (kwargs != nullptr && PyDict_Size(kwargs) > 0)
    {
        auto* fromInv { PyDict_GetItem(kwargs, attrs.attrFromInvOwner) };
        if (fromInv != nullptr)
        {
            const auto fiTrue { PyObject_IsTrue(fromInv) };
            if (fiTrue < 0)
                return nullptr;
            if (fiTrue != 0)
            {
                auto allowFwdRef { PyRef::Adopt(PyObject_GetAttr(clsObj, attrs.attrAllowFwdInv)) };
                if (!allowFwdRef)
                    return nullptr;
                const auto afTrue { PyObject_IsTrue(allowFwdRef.Get()) };
                if (afTrue < 0)
                    return nullptr;
                if (afTrue == 0)
                    return GetSharedEmptyIter();
            }
        }
    }

    // 4. 零帧直接构造 AffordanceObjectPair（若子类覆写 generate_aop 或外部 Mod 替换了 __init__ 则安全透传）
    if (UsesStockGenerateAop(clsObj, descr->origGenAopFn))
    {
        auto aopInitStock { true };
        if (descr->origAopInit != nullptr)
        {
            auto curInitRef { PyRef::Adopt(PyObject_GetAttr(reinterpret_cast<PyObjectPtr>(descr->aopType), attrs.attrInit)) };
            if (!curInitRef)
            {
                PyErr_Clear();
                aopInitStock = false;
            }
            else
            {
                aopInitStock = (curInitRef.Get() == descr->origAopInit);
            }
        }

        // 检查 kwargs 是否包含 AffordanceObjectPair.__init__ 的显式位置/命名参数
        auto hasInitKw { !aopInitStock };
        if (!hasInitKw && kwargs != nullptr && PyDict_Size(kwargs) > 0)
        {
            hasInitKw = (PyDict_GetItem(kwargs, attrs.attrSkipSafeTests) != nullptr
                || PyDict_GetItem(kwargs, attrs.attrSkipTestExec) != nullptr
                || PyDict_GetItem(kwargs, attrs.attrLiabilitiesKw) != nullptr
                || PyDict_GetItem(kwargs, attrs.attrAffordance) != nullptr
                || PyDict_GetItem(kwargs, attrs.attrTargetKw) != nullptr
                || PyDict_GetItem(kwargs, attrs.attrSuperAffordance) != nullptr
                || PyDict_GetItem(kwargs, attrs.attrSuperInteraction) != nullptr);
        }
        if (!hasInitKw)
        {
            auto aopRef { PyRef::Adopt(PyType_GenericAlloc(descr->aopType, 0)) };
            if (!aopRef)
                return nullptr;
            if (!PopulateAopFields(
                    aopRef.Get(),
                    clsObj,
                    target,
                    clsObj,
                    PyNone(),
                    PyNone(),
                    PyFalse(),
                    PyFalse(),
                    kwargs,
                    descr->fastBaseRef
                ))
            {
                return nullptr;
            }
            return AllocSingleItemIter(aopRef.Release());
        }
    }

    // 自定义 generate_aop 或特殊初始化关键字参数安全路径
    auto genFn { PyRef::Adopt(PyObject_GetAttr(clsObj, attrs.attrGenerateAop)) };
    if (!genFn)
        return nullptr;
    auto aopRef { PyRef::Adopt(PyObject_Call(genFn.Get(), args, kwargs)) };
    if (!aopRef)
        return nullptr;
    return AllocSingleItemIter(aopRef.Release());
}

/** @brief FastPotentialInter 析构。 */
auto FastPotentialInterDealloc(PyObjectPtr selfObj) noexcept -> void
{
    auto* self { reinterpret_cast<RawPtr<FastPotentialInterObject>>(selfObj) };
    auto* aopTypeObj { reinterpret_cast<PyObjectPtr>(self->aopType) };
    self->aopType = nullptr;
    PyDecRef(aopTypeObj);
    PyClear(self->sourceAutonomy);
    PyClear(self->origPotFn);
    PyClear(self->origGenAopFn);
    PyClear(self->fastBaseRef);
    PyClear(self->origAopInit);
    PyObject_Free(selfObj);
}

/** @brief FastPotentialInter 描述符绑定（类方法语义）。 */
[[nodiscard]] auto FastPotentialInterDescrGet(PyObjectPtr selfObj, PyObjectPtr inst, PyObjectPtr owner) noexcept -> PyObjectPtr
{
    auto* clsObj { (owner != nullptr && owner != PyNone()) ? owner : (inst != nullptr ? reinterpret_cast<PyObjectPtr>(inst->obType) : nullptr) };
    if (clsObj == nullptr)
    {
        PyIncRef(selfObj);
        return selfObj;
    }
    return AllocAopBound(selfObj, clsObj, nullptr, ExecPotentialInter);
}

/** @brief FastPotentialInter 非绑定调用。 */
[[nodiscard]] auto FastPotentialInterCall(PyObjectPtr selfObj, PyObjectPtr args, PyObjectPtr kwargs) noexcept -> PyObjectPtr
{
    const auto nArgs { PyTuple_Size(args) };
    if (nArgs < 1)
    {
        auto* self { reinterpret_cast<RawPtr<FastPotentialInterObject>>(selfObj) };
        return PyObject_Call(self->origPotFn, args, kwargs);
    }
    auto* clsObj { PyTuple_GetItem(args, 0) };
    auto subArgs { PyRef::Adopt(PyTuple_New(nArgs - 1)) };
    if (!subArgs)
        return nullptr;
    for (PySsize i { 1 }; i < nArgs; ++i)
    {
        auto* it { PyTuple_GetItem(args, i) };
        PyIncRef(it);
        PyTuple_SetItem(subArgs.Get(), i - 1, it);
    }
    return ExecPotentialInter(selfObj, clsObj, nullptr, subArgs.Get(), kwargs);
}

/** @brief FastPotentialInter CPython 类型对象。 */
inline PyTypeObject FastPotentialInterType {
    { { 1, nullptr }, 0 },
    "simturbo_native_x64.FastPotentialInteractions",
    static_cast<PySsize>(sizeof(FastPotentialInterObject)),
    0,
    FastPotentialInterDealloc,
    nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, nullptr, nullptr, nullptr,
    FastPotentialInterCall,
    nullptr, nullptr, nullptr, nullptr,
    tpFlagsDefault,
    "Zero-generator native SuperInteraction.potential_interactions + C++23 AOP factory.",
    nullptr, nullptr, nullptr,
    0, nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, nullptr,
    FastPotentialInterDescrGet, nullptr,
    0, nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, 0, nullptr
};

// ============================================================================
// 3. FastSuperAffordances (ScriptObject.super_affordances — 静态过滤缓存 + 零帧 C 迭代器)
// ============================================================================

/** @brief ScriptObject.super_affordances 静态非调试/非作弊互动元组缓存（键=原 _super_affordances 元组指针）。 */
struct StaticSaCacheEntry
{
    /** @brief 原 _super_affordances 元组强引用（确保指针不被回收复用）。 */
    PyObjectPtr rawTuple {};
    /** @brief 预过滤后的可用互动元组强引用。 */
    PyObjectPtr filteredTuple {};
};

/** @brief 静态互动过滤缓存表（上限 4096 项，防无界增长）。 */
inline std::unordered_map<PyObjectPtr, StaticSaCacheEntry> staticSaCache {};

/** @brief 清空静态互动过滤缓存。 */
inline auto ClearStaticSaCache() noexcept -> void
{
    for (auto& kv : staticSaCache)
    {
        PyDecRef(kv.second.rawTuple);
        PyDecRef(kv.second.filteredTuple);
    }
    staticSaCache.clear();
}

/**
 * @brief 检查互动类 sa 是否覆写了自定义 is_affordance_available。
 * @param sa 互动类或对象。
 * @param expectedAvailFn 已知安全的原生/原版 is_affordance_available（可为 nullptr）。
 * @returns 1=标准未覆写（可安全走 debug/cheat 静态过滤），0=自定义覆写，-1=出错。
 */
[[nodiscard]] inline auto UsesStockIsAffordanceAvailable(PyObjectPtr sa, PyObjectPtr expectedAvailFn) noexcept -> int
{
    if (expectedAvailFn == nullptr)
        return 1;
    const auto& attrs { GetAopAttrs() };
    auto availAttr { PyRef::Adopt(PyObject_GetAttr(sa, attrs.attrIsAffAvail)) };
    if (!availAttr)
        return -1;
    if (availAttr.Get() == expectedAvailFn)
        return 1;
    auto fnRef { PyRef::Adopt(PyObject_GetAttr(availAttr.Get(), attrs.attrFunc)) };
    if (fnRef)
        return (fnRef.Get() == expectedAvailFn) ? 1 : 0;
    PyErr_Clear();
    return 0;
}

/**
 * @brief 获取（或首次构建）静态 _super_affordances 的常规非 debug/非 cheat 过滤元组。
 * @param rawTuple 对象类的 _super_affordances 元组。
 * @param expectedAvailFn 已知标准 is_affordance_available（若检测到自定义覆写则置 outHasCustomAvail=true 并放弃缓存）。
 * @param outHasCustomAvail 输出是否包含覆写了 is_affordance_available 的互动。
 * @returns 拥有引用的过滤元组（调用方释放），异常或需回退时返回空 PyRef。
 */
[[nodiscard]] inline auto GetOrBuildFilteredStaticSa(
    PyObjectPtr rawTuple,
    PyObjectPtr expectedAvailFn,
    bool& outHasCustomAvail
) noexcept -> PyRef
{
    outHasCustomAvail = false;
    if (const auto it { staticSaCache.find(rawTuple) }; it != staticSaCache.end())
        return PyRef::Borrow(it->second.filteredTuple);

    const auto& attrs { GetAopAttrs() };
    const auto n { PyTuple_Size(rawTuple) };
    if (n < 0)
        return {};

    auto keepList { PyRef::Adopt(PyList_New(0)) };
    if (!keepList)
        return {};

    for (PySsize i {}; i < n; ++i)
    {
        auto* sa { PyTuple_GetItem(rawTuple, i) };
        const auto stockAvail { UsesStockIsAffordanceAvailable(sa, expectedAvailFn) };
        if (stockAvail < 0)
            return {};
        if (stockAvail == 0)
        {
            outHasCustomAvail = true;
            return {};
        }

        auto dbgRef { PyRef::Adopt(PyObject_GetAttr(sa, attrs.attrDebug)) };
        if (!dbgRef)
            return {};
        const auto dTrue { PyObject_IsTrue(dbgRef.Get()) };
        if (dTrue < 0)
            return {};
        if (dTrue != 0)
            continue;

        auto chRef { PyRef::Adopt(PyObject_GetAttr(sa, attrs.attrCheat)) };
        if (!chRef)
            return {};
        const auto cTrue { PyObject_IsTrue(chRef.Get()) };
        if (cTrue < 0)
            return {};
        if (cTrue != 0)
            continue;

        if (PyList_Append(keepList.Get(), sa) != 0)
            return {};
    }

    const auto kept { PyList_Size(keepList.Get()) };
    PyRef outTuple {};
    if (kept == n)
    {
        // 全部可用时直接复用原元组，零额外内存占用！
        outTuple = PyRef::Borrow(rawTuple);
    }
    else
    {
        outTuple = PyRef::Adopt(PyTuple_New(kept));
        if (!outTuple)
            return {};
        for (PySsize i {}; i < kept; ++i)
        {
            auto* sa { PyList_GetItem(keepList.Get(), i) };
            PyIncRef(sa);
            PyTuple_SetItem(outTuple.Get(), i, sa);
        }
    }

    try
    {
        if (staticSaCache.size() >= 4096)
            ClearStaticSaCache();

        auto [it, inserted] { staticSaCache.emplace(rawTuple, StaticSaCacheEntry { nullptr, nullptr }) };
        if (inserted)
        {
            PyIncRef(rawTuple);
            auto* filteredOwned { outTuple.Get() };
            PyIncRef(filteredOwned);
            it->second.rawTuple = rawTuple;
            it->second.filteredTuple = filteredOwned;
        }
    }
    catch (const std::bad_alloc&)
    {
    }
    return outTuple;
}

/**
 * @brief ScriptObject.super_affordances 三阶段原生零帧迭代器。
 */
struct FastSuperAffIterObject
{
    /** @brief CPython 标准对象头。 */
    PyObject obBase;
    /** @brief 预过滤后的静态 _super_affordances 元组。 */
    PyObjectPtr staticTuple;
    /** @brief 实例对象（类调用时为 nullptr）。 */
    PyObjectPtr inst;
    /** @brief 调用上下文（可为 nullptr）。 */
    PyObjectPtr context;
    /** @brief 当前活跃子迭代器（Stage 1 component_sa / Stage 2 behavior_sa）。 */
    PyObjectPtr subIter;
    /** @brief 已知标准 is_affordance_available 指针（可为 nullptr）。 */
    PyObjectPtr expectedAvailFn;
    /** @brief 静态元组当前下标。 */
    PySsize staticIdx;
    /** @brief 静态元组长度。 */
    PySsize staticLen;
    /** @brief 当前阶段：0=静态元组，1=组件互动，2=动态行为互动，3=结束。 */
    int stage;
};

/** @brief FastSuperAffIter 析构。 */
auto FastSuperAffIterDealloc(PyObjectPtr selfObj) noexcept -> void
{
    auto* self { reinterpret_cast<RawPtr<FastSuperAffIterObject>>(selfObj) };
    PyClear(self->staticTuple);
    PyClear(self->inst);
    PyClear(self->context);
    PyClear(self->subIter);
    PyClear(self->expectedAvailFn);
    PyObject_Free(selfObj);
}

/** @brief FastSuperAffIter tp_iternext。 */
[[nodiscard]] auto FastSuperAffIterNext(PyObjectPtr selfObj) noexcept -> PyObjectPtr
{
    auto* self { reinterpret_cast<RawPtr<FastSuperAffIterObject>>(selfObj) };
    const auto& attrs { GetAopAttrs() };

    while (self->stage < 3)
    {
        if (self->stage == 0)
        {
            if (self->staticIdx < self->staticLen)
            {
                auto* sa { PyTuple_GetItem(self->staticTuple, self->staticIdx++) };
                PyIncRef(sa);
                return sa;
            }
            if (self->inst == nullptr)
            {
                self->stage = 3;
                return nullptr;
            }
            // 进入 Stage 1: component_super_affordances_gen(context=context)
            auto compMethod { PyRef::Adopt(PyObject_GetAttr(self->inst, attrs.attrCompSaGen)) };
            if (!compMethod)
            {
                self->stage = 3;
                return nullptr;
            }
            auto kwDict { PyRef::Adopt(PyDict_New()) };
            if (!kwDict)
            {
                self->stage = 3;
                return nullptr;
            }
            auto* ctxVal { self->context != nullptr ? self->context : PyNone() };
            if (PyDict_SetItem(kwDict.Get(), attrs.attrContext, ctxVal) != 0)
            {
                self->stage = 3;
                return nullptr;
            }
            auto genRef { PyRef::Adopt(PyObject_Call(compMethod.Get(), attrs.emptyTuple, kwDict.Get())) };
            if (!genRef)
            {
                self->stage = 3;
                return nullptr;
            }
            auto itRef { PyRef::Adopt(PyObject_GetIter(genRef.Get())) };
            if (!itRef)
            {
                self->stage = 3;
                return nullptr;
            }
            self->subIter = itRef.Release();
            self->stage = 1;
            continue;
        }

        if (self->stage == 1)
        {
            while (true)
            {
                auto saRef { PyRef::Adopt(PyIter_Next(self->subIter)) };
                if (!saRef)
                {
                    if (PyErr_Occurred() != nullptr)
                    {
                        self->stage = 3;
                        return nullptr;
                    }
                    break;
                }
                // 若组件互动覆写了自定义 is_affordance_available 则如实调用；否则走零帧 debug/cheat 快路径
                const auto stockAvail { UsesStockIsAffordanceAvailable(saRef.Get(), self->expectedAvailFn) };
                if (stockAvail < 0)
                {
                    self->stage = 3;
                    return nullptr;
                }
                if (stockAvail == 0)
                {
                    auto availFn { PyRef::Adopt(PyObject_GetAttr(saRef.Get(), attrs.attrIsAffAvail)) };
                    if (!availFn)
                    {
                        self->stage = 3;
                        return nullptr;
                    }
                    auto kwDict { PyRef::Adopt(PyDict_New()) };
                    if (!kwDict)
                    {
                        self->stage = 3;
                        return nullptr;
                    }
                    auto* ctxVal { self->context != nullptr ? self->context : PyNone() };
                    if (PyDict_SetItem(kwDict.Get(), attrs.attrContext, ctxVal) != 0)
                    {
                        self->stage = 3;
                        return nullptr;
                    }
                    auto okRef { PyRef::Adopt(PyObject_Call(availFn.Get(), attrs.emptyTuple, kwDict.Get())) };
                    if (!okRef)
                    {
                        self->stage = 3;
                        return nullptr;
                    }
                    const auto okTruth { PyObject_IsTrue(okRef.Get()) };
                    if (okTruth < 0)
                    {
                        self->stage = 3;
                        return nullptr;
                    }
                    if (okTruth == 0)
                        continue;
                    return saRef.Release();
                }

                // 常规模式（非 shift）直接检 debug/cheat（避免进 is_affordance_available 帧）
                auto dbgRef { PyRef::Adopt(PyObject_GetAttr(saRef.Get(), attrs.attrDebug)) };
                if (!dbgRef)
                {
                    self->stage = 3;
                    return nullptr;
                }
                const auto dTrue { PyObject_IsTrue(dbgRef.Get()) };
                if (dTrue < 0)
                {
                    self->stage = 3;
                    return nullptr;
                }
                if (dTrue != 0)
                    continue;

                auto chRef { PyRef::Adopt(PyObject_GetAttr(saRef.Get(), attrs.attrCheat)) };
                if (!chRef)
                {
                    self->stage = 3;
                    return nullptr;
                }
                const auto cTrue { PyObject_IsTrue(chRef.Get()) };
                if (cTrue < 0)
                {
                    self->stage = 3;
                    return nullptr;
                }
                if (cTrue != 0)
                    continue;
                return saRef.Release();
            }

            PyClear(self->subIter);

            // 进入 Stage 2: inst._potential_behavior_affordances_gen(context)
            auto behMethod { PyRef::Adopt(PyObject_GetAttr(self->inst, attrs.attrPotBehGen)) };
            if (!behMethod)
            {
                self->stage = 3;
                return nullptr;
            }
            auto* ctxVal { self->context != nullptr ? self->context : PyNone() };
            auto genRef { PyRef::Adopt(PyObject_CallFunctionObjArgs(behMethod.Get(), ctxVal, nullptr)) };
            if (!genRef)
            {
                self->stage = 3;
                return nullptr;
            }
            auto itRef { PyRef::Adopt(PyObject_GetIter(genRef.Get())) };
            if (!itRef)
            {
                self->stage = 3;
                return nullptr;
            }
            self->subIter = itRef.Release();
            self->stage = 2;
            continue;
        }

        // Stage 2: 直接透传 _potential_behavior_affordances_gen 产出
        auto saRef { PyRef::Adopt(PyIter_Next(self->subIter)) };
        if (!saRef)
        {
            self->stage = 3;
            return nullptr;
        }
        return saRef.Release();
    }
    return nullptr;
}

/** @brief FastSuperAffIter CPython 类型对象。 */
inline PyTypeObject FastSuperAffIterType {
    { { 1, nullptr }, 0 },
    "simturbo_native_x64.FastSuperAffordancesIter",
    static_cast<PySsize>(sizeof(FastSuperAffIterObject)),
    0,
    FastSuperAffIterDealloc,
    nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, nullptr, nullptr, nullptr,
    nullptr,
    nullptr, nullptr, nullptr, nullptr,
    tpFlagsDefault,
    "Three-stage zero-frame native iterator for ScriptObject.super_affordances.",
    nullptr, nullptr, nullptr,
    0,
    PyObject_SelfIter,
    FastSuperAffIterNext,
    nullptr, nullptr, nullptr,
    nullptr, nullptr, nullptr, nullptr,
    0, nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, 0, nullptr
};

/**
 * @brief ScriptObject.super_affordances 的 flexmethod 语义原生描述符。
 */
struct FastSuperAffDescrObject
{
    /** @brief CPython 标准对象头。 */
    PyObject obBase;
    /** @brief 原版 ScriptObject.super_affordances 底层函数（shift_held 或自定义 avail 时无损回退）。 */
    PyObjectPtr origFn;
    /** @brief 已知标准 is_affordance_available 底层函数（可为 nullptr）。 */
    PyObjectPtr expectedAvailFn;
};

/** @brief FastSuperAffDescr 执行体：(cls, inst, context=None)。 */
[[nodiscard]] auto ExecSuperAff(
    PyObjectPtr descrObj,
    PyObjectPtr clsObj,
    PyObjectPtr instObj,
    PyObjectPtr args,
    PyObjectPtr kwargs
) noexcept -> PyObjectPtr
{
    auto* descr { reinterpret_cast<RawPtr<FastSuperAffDescrObject>>(descrObj) };
    const auto& attrs { GetAopAttrs() };

    auto forwardOrig { [&]() noexcept -> PyObjectPtr {
        const auto nArgs { PyTuple_Size(args) };
        auto full { PyRef::Adopt(PyTuple_New(nArgs + 2)) };
        if (!full)
            return nullptr;
        auto* instVal { instObj != nullptr ? instObj : PyNone() };
        PyIncRef(clsObj);
        PyIncRef(instVal);
        PyTuple_SetItem(full.Get(), 0, clsObj);
        PyTuple_SetItem(full.Get(), 1, instVal);
        for (PySsize i {}; i < nArgs; ++i)
        {
            auto* it { PyTuple_GetItem(args, i) };
            PyIncRef(it);
            PyTuple_SetItem(full.Get(), i + 2, it);
        }
        return PyObject_Call(descr->origFn, full.Get(), kwargs);
    } };

    PyObjectPtr ctxObj { PyNone() };
    const auto nArgs { PyTuple_Size(args) };
    if (nArgs == 1 && (kwargs == nullptr || PyDict_Size(kwargs) == 0))
    {
        ctxObj = PyTuple_GetItem(args, 0);
    }
    else if (nArgs == 0 && kwargs != nullptr && PyDict_Size(kwargs) == 1)
    {
        auto* kwCtx { PyDict_GetItem(kwargs, attrs.attrContext) };
        if (kwCtx == nullptr)
            return forwardOrig();
        ctxObj = kwCtx;
    }
    else if (nArgs != 0 || (kwargs != nullptr && PyDict_Size(kwargs) != 0))
    {
        return forwardOrig();
    }

    // shift_held 为真时 100% 透传原版（作弊/调试菜单）
    if (ctxObj != nullptr && ctxObj != PyNone())
    {
        auto shRef { PyRef::Adopt(PyObject_GetAttr(ctxObj, attrs.attrShiftHeld)) };
        if (!shRef)
            return nullptr;
        const auto shTrue { PyObject_IsTrue(shRef.Get()) };
        if (shTrue < 0)
            return nullptr;
        if (shTrue != 0)
            return forwardOrig();
    }

    auto* instReal { (instObj != nullptr && instObj != PyNone()) ? instObj : nullptr };
    auto* targetOrCls { instReal != nullptr ? instReal : clsObj };

    auto rawSaRef { PyRef::Adopt(PyObject_GetAttr(targetOrCls, attrs.attrPrivSuperAffs)) };
    if (!rawSaRef)
        return nullptr;
    if (rawSaRef.Get()->obType != &PyTuple_Type)
        return forwardOrig();

    auto hasCustomAvail { false };
    auto filteredRef { GetOrBuildFilteredStaticSa(rawSaRef.Get(), descr->expectedAvailFn, hasCustomAvail) };
    if (!filteredRef)
    {
        if (hasCustomAvail)
            return forwardOrig();
        return nullptr;
    }

    auto* rawIter { PyType_GenericAlloc(&FastSuperAffIterType, 0) };
    if (rawIter == nullptr)
        return nullptr;
    auto* itObj { reinterpret_cast<RawPtr<FastSuperAffIterObject>>(rawIter) };
    itObj->staticTuple = filteredRef.Release();
    itObj->inst = instReal;
    PyIncRef(instReal);
    itObj->context = (ctxObj != PyNone()) ? ctxObj : nullptr;
    PyIncRef(itObj->context);
    itObj->subIter = nullptr;
    itObj->expectedAvailFn = descr->expectedAvailFn;
    PyIncRef(itObj->expectedAvailFn);
    itObj->staticIdx = 0;
    itObj->staticLen = PyTuple_Size(itObj->staticTuple);
    itObj->stage = 0;
    return rawIter;
}

/** @brief FastSuperAffDescr 析构。 */
auto FastSuperAffDescrDealloc(PyObjectPtr selfObj) noexcept -> void
{
    auto* self { reinterpret_cast<RawPtr<FastSuperAffDescrObject>>(selfObj) };
    PyClear(self->origFn);
    PyClear(self->expectedAvailFn);
    PyObject_Free(selfObj);
}

/** @brief FastSuperAffDescr 描述符绑定（精确复现 flexmethod 绑定 (owner, inst) 语义）。 */
[[nodiscard]] auto FastSuperAffDescrGet(PyObjectPtr selfObj, PyObjectPtr inst, PyObjectPtr owner) noexcept -> PyObjectPtr
{
    auto* clsObj { (owner != nullptr && owner != PyNone()) ? owner : (inst != nullptr ? reinterpret_cast<PyObjectPtr>(inst->obType) : nullptr) };
    if (clsObj == nullptr)
    {
        PyIncRef(selfObj);
        return selfObj;
    }
    return AllocAopBound(selfObj, clsObj, inst, ExecSuperAff);
}

/** @brief FastSuperAffDescr CPython 类型对象。 */
inline PyTypeObject FastSuperAffDescrType {
    { { 1, nullptr }, 0 },
    "simturbo_native_x64.FastSuperAffordances",
    static_cast<PySsize>(sizeof(FastSuperAffDescrObject)),
    0,
    FastSuperAffDescrDealloc,
    nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, nullptr, nullptr, nullptr,
    nullptr,
    nullptr, nullptr, nullptr, nullptr,
    tpFlagsDefault,
    "Flexmethod-compatible C++23 cached accelerator for ScriptObject.super_affordances.",
    nullptr, nullptr, nullptr,
    0, nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, nullptr,
    FastSuperAffDescrGet, nullptr,
    0, nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, 0, nullptr
};

// ============================================================================
// 4. FastPairMemo (PostureManifestEntry.intersect — 不可变纯函数 O(1) 8192 项记忆化)
// ============================================================================

/**
 * @brief 不可变双参数纯函数原生 C++23 记忆化描述符（如 PostureManifestEntry.intersect）。
 */
struct FastPairMemoObject
{
    /** @brief CPython 标准对象头。 */
    PyObject obBase;
    /** @brief 原版纯函数。 */
    PyObjectPtr origFn;
    /** @brief 有界结果缓存字典 (self, other) -> result。 */
    PyObjectPtr cacheDict;
    /** @brief 缓存上限（默认 8192）。 */
    PySsize maxSize;
};

/** @brief 跟踪所有存活 FastPairMemo 实例，便于切图或关闭热路径时统一释放缓存引用。 */
inline std::vector<RawPtr<FastPairMemoObject>> activePairMemos {};

/** @brief FastPairMemo 执行体。 */
[[nodiscard]] auto ExecPairMemo(
    PyObjectPtr descrObj,
    PyObjectPtr selfObj,
    PyObjectPtr,
    PyObjectPtr args,
    PyObjectPtr kwargs
) noexcept -> PyObjectPtr
{
    auto* descr { reinterpret_cast<RawPtr<FastPairMemoObject>>(descrObj) };
    if (PyTuple_Size(args) != 1 || (kwargs != nullptr && PyDict_Size(kwargs) != 0))
    {
        const auto nArgs { PyTuple_Size(args) };
        auto full { PyRef::Adopt(PyTuple_New(nArgs + 1)) };
        if (!full)
            return nullptr;
        PyIncRef(selfObj);
        PyTuple_SetItem(full.Get(), 0, selfObj);
        for (PySsize i {}; i < nArgs; ++i)
        {
            auto* it { PyTuple_GetItem(args, i) };
            PyIncRef(it);
            PyTuple_SetItem(full.Get(), i + 1, it);
        }
        return PyObject_Call(descr->origFn, full.Get(), kwargs);
    }

    auto* other { PyTuple_GetItem(args, 0) };
    // 键包含双方精确类型 (type(self), self, type(other), other)，彻底避免跨类型值相等（如 1 == True 或子类）串味
    auto keyRef { PyRef::Adopt(PyTuple_New(4)) };
    if (!keyRef)
        return nullptr;
    auto* selfTypeObj { reinterpret_cast<PyObjectPtr>(selfObj->obType) };
    auto* otherTypeObj { reinterpret_cast<PyObjectPtr>(other->obType) };
    PyIncRef(selfTypeObj);
    PyIncRef(selfObj);
    PyIncRef(otherTypeObj);
    PyIncRef(other);
    PyTuple_SetItem(keyRef.Get(), 0, selfTypeObj);
    PyTuple_SetItem(keyRef.Get(), 1, selfObj);
    PyTuple_SetItem(keyRef.Get(), 2, otherTypeObj);
    PyTuple_SetItem(keyRef.Get(), 3, other);

    auto* hit { PyDict_GetItemWithError(descr->cacheDict, keyRef.Get()) };
    if (hit != nullptr)
    {
        PyIncRef(hit);
        return hit;
    }
    if (PyErr_Occurred() != nullptr)
    {
        if (PyErr_ExceptionMatches(PyExc_TypeError) != 0)
        {
            // 不可哈希参数：清错直算，绝不清空既有缓存
            PyErr_Clear();
            return PyObject_CallFunctionObjArgs(descr->origFn, selfObj, other, nullptr);
        }
        return nullptr;
    }

    auto resRef { PyRef::Adopt(PyObject_CallFunctionObjArgs(descr->origFn, selfObj, other, nullptr)) };
    if (!resRef)
        return nullptr;

    if (PyDict_Size(descr->cacheDict) >= descr->maxSize)
        PyDict_Clear(descr->cacheDict);

    if (PyDict_SetItem(descr->cacheDict, keyRef.Get(), resRef.Get()) != 0)
    {
        if (PyErr_ExceptionMatches(PyExc_TypeError) != 0)
            PyErr_Clear();
        else
            return nullptr;
    }

    return resRef.Release();
}

/** @brief FastPairMemo 析构。 */
auto FastPairMemoDealloc(PyObjectPtr selfObj) noexcept -> void
{
    auto* self { reinterpret_cast<RawPtr<FastPairMemoObject>>(selfObj) };
    std::erase(activePairMemos, self);
    PyClear(self->origFn);
    PyClear(self->cacheDict);
    PyObject_Free(selfObj);
}

/** @brief FastPairMemo 描述符绑定。 */
[[nodiscard]] auto FastPairMemoDescrGet(PyObjectPtr selfObj, PyObjectPtr inst, PyObjectPtr) noexcept -> PyObjectPtr
{
    if (inst == nullptr || inst == PyNone())
    {
        PyIncRef(selfObj);
        return selfObj;
    }
    return AllocAopBound(selfObj, inst, nullptr, ExecPairMemo);
}

/** @brief FastPairMemo 非绑定调用。 */
[[nodiscard]] auto FastPairMemoCall(PyObjectPtr selfObj, PyObjectPtr args, PyObjectPtr kwargs) noexcept -> PyObjectPtr
{
    if (PyTuple_Size(args) != 2 || (kwargs != nullptr && PyDict_Size(kwargs) != 0))
    {
        auto* self { reinterpret_cast<RawPtr<FastPairMemoObject>>(selfObj) };
        return PyObject_Call(self->origFn, args, kwargs);
    }
    auto* inst { PyTuple_GetItem(args, 0) };
    auto subArgs { PyRef::Adopt(PyTuple_New(1)) };
    if (!subArgs)
        return nullptr;
    auto* other { PyTuple_GetItem(args, 1) };
    PyIncRef(other);
    PyTuple_SetItem(subArgs.Get(), 0, other);
    return ExecPairMemo(selfObj, inst, nullptr, subArgs.Get(), nullptr);
}

/** @brief FastPairMemo CPython 类型对象。 */
inline PyTypeObject FastPairMemoType {
    { { 1, nullptr }, 0 },
    "simturbo_native_x64.FastPairMemo",
    static_cast<PySsize>(sizeof(FastPairMemoObject)),
    0,
    FastPairMemoDealloc,
    nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, nullptr, nullptr, nullptr,
    FastPairMemoCall,
    nullptr, nullptr, nullptr, nullptr,
    tpFlagsDefault,
    "Bounded O(1) C++23 pair memoizer for immutable PostureManifestEntry.intersect.",
    nullptr, nullptr, nullptr,
    0, nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, nullptr,
    FastPairMemoDescrGet, nullptr,
    0, nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, 0, nullptr
};

// ============================================================================
// 类型注册与工厂函数
// ============================================================================

/**
 * @brief 注册 4.0 FastAopPipeline 全部原生 CPython 类型。
 * @returns 成功返回 true。
 */
[[nodiscard]] inline auto ReadyFastAopPipelineTypes() noexcept -> bool
{
    return PyType_Ready(&SingleItemIterType) == 0
        && PyType_Ready(&EmptyIterType) == 0
        && PyType_Ready(&AopBoundMethodType) == 0
        && PyType_Ready(&FastPotentialInterType) == 0
        && PyType_Ready(&FastSuperAffIterType) == 0
        && PyType_Ready(&FastSuperAffDescrType) == 0
        && PyType_Ready(&FastPairMemoType) == 0;
}

/** @brief 构造 FastPotentialInteractions 描述符。 */
[[nodiscard]] inline auto CreateFastPotentialInter(
    PyTypePtr aopType,
    PyObjectPtr sourceAutonomy,
    PyObjectPtr origPotFn,
    PyObjectPtr origGenAopFn,
    PyObjectPtr fastBaseRef,
    PyObjectPtr origAopInit = nullptr
) noexcept -> PyObjectPtr
{
    auto* raw { PyType_GenericAlloc(&FastPotentialInterType, 0) };
    if (raw == nullptr)
        return nullptr;
    auto* self { reinterpret_cast<RawPtr<FastPotentialInterObject>>(raw) };
    self->aopType = aopType;
    PyIncRef(reinterpret_cast<PyObjectPtr>(aopType));
    self->sourceAutonomy = sourceAutonomy;
    PyIncRef(sourceAutonomy);
    self->origPotFn = origPotFn;
    PyIncRef(origPotFn);
    self->origGenAopFn = (origGenAopFn != nullptr && origGenAopFn != PyNone()) ? origGenAopFn : nullptr;
    PyIncRef(self->origGenAopFn);
    self->fastBaseRef = (fastBaseRef != nullptr && fastBaseRef != PyNone()) ? fastBaseRef : nullptr;
    PyIncRef(self->fastBaseRef);
    self->origAopInit = (origAopInit != nullptr && origAopInit != PyNone()) ? origAopInit : nullptr;
    PyIncRef(self->origAopInit);
    return raw;
}

/** @brief 构造 FastSuperAffordances 描述符。 */
[[nodiscard]] inline auto CreateFastSuperAffordances(
    PyObjectPtr origFn,
    PyObjectPtr expectedAvailFn = nullptr
) noexcept -> PyObjectPtr
{
    auto* raw { PyType_GenericAlloc(&FastSuperAffDescrType, 0) };
    if (raw == nullptr)
        return nullptr;
    auto* self { reinterpret_cast<RawPtr<FastSuperAffDescrObject>>(raw) };
    self->origFn = origFn;
    PyIncRef(origFn);
    self->expectedAvailFn = (expectedAvailFn != nullptr && expectedAvailFn != PyNone()) ? expectedAvailFn : nullptr;
    PyIncRef(self->expectedAvailFn);
    return raw;
}

/** @brief 构造 FastPairMemo 描述符。 */
[[nodiscard]] inline auto CreateFastPairMemo(PyObjectPtr origFn, PySsize maxSize) noexcept -> PyObjectPtr
{
    auto* raw { PyType_GenericAlloc(&FastPairMemoType, 0) };
    if (raw == nullptr)
        return nullptr;
    auto* self { reinterpret_cast<RawPtr<FastPairMemoObject>>(raw) };
    self->origFn = origFn;
    PyIncRef(origFn);
    self->cacheDict = PyDict_New();
    if (self->cacheDict == nullptr)
    {
        PyDecRef(raw);
        return nullptr;
    }
    self->maxSize = maxSize > 64 ? maxSize : 8192;
    try
    {
        activePairMemos.push_back(self);
    }
    catch (const std::bad_alloc&)
    {
    }
    return raw;
}

/**
 * @brief 清空 4.0 FastAopPipeline 全部模块级静态缓存与存活 PairMemo 字典（切图或关闭热路径时释放强引用）。
 */
inline auto ClearAopPipelineCaches() noexcept -> void
{
    stockGenAopCache.clear();
    ClearStaticSaCache();
    for (auto* memo : activePairMemos)
    {
        if (memo != nullptr && memo->cacheDict != nullptr)
            PyDict_Clear(memo->cacheDict);
    }
}
}
