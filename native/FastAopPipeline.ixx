module;

#include <algorithm>
#include <array>
#include <cstddef>
#include <cstdint>
#include <new>
#include <string_view>
#include <unordered_map>
#include <utility>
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
    /** @brief "_can_rally" */
    PyObjectPtr attrCanRally {};
    /** @brief "__func__" */
    PyObjectPtr attrFunc {};
    /** @brief "__self__" */
    PyObjectPtr attrSelf {};
    /** @brief "sim" */
    PyObjectPtr attrSim {};
    /** @brief "_sim" */
    PyObjectPtr attrPrivSim {};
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
    /** @brief "sa" */
    PyObjectPtr attrSaKw {};
    /** @brief "si" */
    PyObjectPtr attrSiKw {};
    /** @brief "self" */
    PyObjectPtr attrSelfKw {};
    /** @brief "cls" */
    PyObjectPtr attrClsKw {};
    /** @brief 复用的全局整数 0。 */
    PyObjectPtr intZero {};
    /** @brief 复用的全局整数 1。 */
    PyObjectPtr intOne {};
    /** @brief 复用的全局空元组 ()。 */
    PyObjectPtr emptyTuple {};
    /** @brief 复用的全局空字典（仅用于校验，构造 AOP 时需独立新字典）。 */
    PyObjectPtr kwContextDictKey {};

    /**
     * @brief 校验全部驻留属性键与常量均初始化成功。
     * @returns 全部非空返回 true。
     */
    [[nodiscard]] constexpr auto IsReady() const noexcept -> bool
    {
        return attrRallyable != nullptr && attrOnlyRally != nullptr && attrAllowFwdInv != nullptr
            && attrFromInvOwner != nullptr && attrGenerateAop != nullptr && attrCanRally != nullptr && attrFunc != nullptr
            && attrSelf != nullptr && attrSim != nullptr && attrPrivSim != nullptr && attrSource != nullptr && attrShiftHeld != nullptr
            && attrDebug != nullptr && attrCheat != nullptr && attrContext != nullptr
            && attrPrivSuperAffs != nullptr && attrCompSaGen != nullptr && attrPotBehGen != nullptr
            && attrIsAffAvail != nullptr && attrAffordance != nullptr && attrSuperAffordance != nullptr
            && attrAopId != nullptr && attrConstraintCache != nullptr && attrSuperInteraction != nullptr
            && attrPrivTarget != nullptr && attrRef != nullptr && attrContentScore != nullptr
            && attrAutonomySelTime != nullptr && attrLifetimeSteps != nullptr && attrLiabilities != nullptr
            && attrSkipSafeTests != nullptr && attrSkipTestExec != nullptr && attrShowPostureIcon != nullptr
            && attrKwargs != nullptr && attrInit != nullptr && attrLiabilitiesKw != nullptr
            && attrTargetKw != nullptr && attrSaKw != nullptr && attrSiKw != nullptr
            && attrSelfKw != nullptr && attrClsKw != nullptr && intZero != nullptr
            && intOne != nullptr && emptyTuple != nullptr && kwContextDictKey != nullptr;
    }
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
        attrs.attrCanRally = PyUnicode_InternFromString("_can_rally");
        attrs.attrFunc = PyUnicode_InternFromString("__func__");
        attrs.attrSelf = PyUnicode_InternFromString("__self__");
        attrs.attrSim = PyUnicode_InternFromString("sim");
        attrs.attrPrivSim = PyUnicode_InternFromString("_sim");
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
        attrs.attrSaKw = PyUnicode_InternFromString("sa");
        attrs.attrSiKw = PyUnicode_InternFromString("si");
        attrs.attrSelfKw = PyUnicode_InternFromString("self");
        attrs.attrClsKw = PyUnicode_InternFromString("cls");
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

/** @brief SingleItemIter 循环 GC 遍历槽。 */
[[nodiscard]] auto SingleItemIterTraverse(
    PyObjectPtr selfObj,
    RawPtr<VisitProc> visit,
    RawPtr<void> arg
) noexcept -> int
{
    auto* self { reinterpret_cast<RawPtr<SingleItemIterObject>>(selfObj) };
    return PyVisit(self->item, visit, arg);
}

/** @brief SingleItemIter 循环 GC 清理槽。 */
[[nodiscard]] auto SingleItemIterClear(PyObjectPtr selfObj) noexcept -> int
{
    auto* self { reinterpret_cast<RawPtr<SingleItemIterObject>>(selfObj) };
    PyClear(self->item);
    return 0;
}

/** @brief SingleItemIter 析构（移出 GC 追踪后归还静态空闲池或 GC_Del）。 */
auto SingleItemIterDealloc(PyObjectPtr selfObj) noexcept -> void
{
    auto* self { reinterpret_cast<RawPtr<SingleItemIterObject>>(selfObj) };
    PyObject_GC_UnTrack(selfObj);
    PyClear(self->item);
    if (singleIterPoolCount < singleIterPoolCap)
    {
        singleIterPool[singleIterPoolCount++] = self;
        return;
    }
    PyObject_GC_Del(selfObj);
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
    tpFlagsDefaultGc,
    "Pooled single-item C++23 iterator replacing 1-yield Python generators.",
    SingleItemIterTraverse, SingleItemIterClear, nullptr,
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
    auto fromPool { false };
    if (singleIterPoolCount > 0)
    {
        obj = singleIterPool[--singleIterPoolCount];
        obj->obBase.obRefcnt = 1;
        obj->obBase.obType = &SingleItemIterType;
        fromPool = true;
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
    if (fromPool)
        PyObject_GC_Track(obj);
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
 * @brief 获取类型的有效版本标签（CPython 3.7 的 PyType_Modified 仅清除 Py_TPFLAGS_VALID_VERSION_TAG 而不清零 tp_version_tag）。
 * @param tp 类型指针。
 * @returns 当且仅当 VALID_VERSION_TAG 置位且 tpVersionTag 非零时返回该版本号，否则返回 0。
 */
[[nodiscard]] inline auto GetValidTypeVersionTag(PyTypePtr tp) noexcept -> unsigned int
{
    if (tp == nullptr || (tp->tpFlags & tpFlagsValidVersionTag) == 0UL)
        return 0U;
    return tp->tpVersionTag;
}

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

    // 仅当未覆写 __getattribute__（兼容 EA ComponentContainer / ProxyObject 的 __getattr__）、实例 __dict__ 未遮蔽 ref、
    // 且 MRO 原始类字典查找直接命中 fastBaseRef 时直调 PyWeakref_NewRef（存在即命中绝不触发 __getattr__）
    if (fastBaseRef != nullptr && HasStandardObjectGetattro(target->obType))
    {
        auto hasInstOverride { false };
        auto* dictPtr { _PyObject_GetDictPtr(target) };
        if (dictPtr != nullptr && *dictPtr != nullptr)
        {
            auto* instRef { PyDict_GetItemWithError(*dictPtr, attrs.attrRef) };
            if (instRef != nullptr)
                hasInstOverride = true;
            else if (PyErr_Occurred() != nullptr)
                return false;
        }
        if (!hasInstOverride && _PyType_Lookup(target->obType, attrs.attrRef) == fastBaseRef)
        {
            auto wref { PyRef::Adopt(PyWeakref_NewRef(target, PyNone())) };
            if (!wref)
                return false;
            return PyObject_SetAttr(aopObj, attrs.attrPrivTarget, wref.Get()) == 0;
        }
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
        // 使用 CPython 内部安全拷贝 PyDict_Copy，彻底免疫 PyDict_Next 期间键回调变异 kwargsDict 导致的 UAF
        kwCopy = PyRef::Adopt(PyDict_Copy(kwargsDict));
        if (!kwCopy)
            return false;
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
    /** @brief 原版 SuperInteraction._can_rally 底层函数（用于检测子类是否覆写 _can_rally，可为 nullptr）。 */
    PyObjectPtr origCanRallyFn;
    /** @brief 原版 InteractionContext.sim @property 描述符对象（用于纯 C 零回调解析实机弱引用 _sim，可为 nullptr）。 */
    PyObjectPtr ctxSimProp;
};

/** @brief 静态类方法覆写检测复合键（绑定 clsObj、attrName 与 expectedFn 防止跨方法共享函数串味）。 */
struct StockGenAopKey
{
    PyObjectPtr clsObj {};
    PyObjectPtr attrName {};
    PyObjectPtr origGenAopFn {};
    auto operator==(const StockGenAopKey&) const noexcept -> bool = default;
};

/** @brief StockGenAopKey 哈希器。 */
struct StockGenAopKeyHash
{
    [[nodiscard]] auto operator()(const StockGenAopKey& k) const noexcept -> std::size_t
    {
        const auto h1 { reinterpret_cast<std::uintptr_t>(k.clsObj) >> 4 };
        const auto h2 { reinterpret_cast<std::uintptr_t>(k.attrName) >> 4 };
        const auto h3 { reinterpret_cast<std::uintptr_t>(k.origGenAopFn) >> 4 };
        auto h { static_cast<std::size_t>(h1 * 0x9E3779B97F4A7C15ULL) };
        h ^= static_cast<std::size_t>(h2 * 0xBF58476D1CE4E5B9ULL) + 0x9E3779B97F4A7C15ULL + (h << 6) + (h >> 2);
        h ^= static_cast<std::size_t>(h3 * 0x94D049BB133111EBULL) + 0x9E3779B97F4A7C15ULL + (h << 6) + (h >> 2);
        return h;
    }
};

/** @brief 带类与元类 tp_version_tag 双重校验的 generate_aop 缓存项，自动感知类/元类热补丁与元类切换。 */
struct StockGenAopEntry
{
    unsigned int versionTag {};
    PyTypePtr metaType {};
    unsigned int metaVersionTag {};
    bool isStock {};
};

/** @brief 缓存每个 (SuperInteraction 子类, origGenAopFn) 是否使用原版 generate_aop。 */
inline std::unordered_map<StockGenAopKey, StockGenAopEntry, StockGenAopKeyHash> stockGenAopCache {};

/**
 * @brief 严格检验对象上的类方法属性是否指向预期标准实现（拒绝裸函数、staticmethod、跨类绑定方法及非类实例遮蔽）。
 * @param targetObj 目标互动类或对象。
 * @param attrName 属性名驻留字符串（如 "generate_aop" 或 "is_affordance_available"）。
 * @param expectedFn 预期原版底层函数或 SimTurbo 原生 FastIsAffordanceAvailable 描述符。
 * @param outCacheable 若通过纯 C 无回调静态元类路径完成验证且结果仅依赖类/元类版本，则置 true。
 * @param outBoundAttr 可选输出：当走动态 PyObject_GetAttr 路径且未出错时移交已获取的属性对象，供调用方直接复用杜绝二次 GetAttr。
 * @param allowDynamicProbe 是否允许在静态路径未命中时执行动态 PyObject_GetAttr（静态过滤试探传入 false 以保零副作用回退原版）。
 * @returns 1=确认使用预期标准类方法，0=自定义覆写或不安全，-1=动态查找出错（已设置 Python 异常）。
 */
[[nodiscard]] inline auto InspectStockClassMethod(
    PyObjectPtr targetObj,
    PyObjectPtr attrName,
    PyObjectPtr expectedFn,
    bool& outCacheable,
    RawPtr<PyRef> outBoundAttr = nullptr,
    bool allowDynamicProbe = true
) noexcept -> int
{
    outCacheable = false;
    if (outBoundAttr != nullptr)
        outBoundAttr->Reset();
    if (targetObj == nullptr || expectedFn == nullptr)
        return 0;

    const auto& attrs { GetAopAttrs() };

    if (IsPyTypeObject(targetObj))
    {
        auto* clsType { reinterpret_cast<PyTypePtr>(targetObj) };
        auto* metaType { clsType->obBase.obBase.obType };
        if (metaType != nullptr && metaType->tpGetattro == PyType_Type.tpGetattro
            && _PyType_Lookup(metaType, attrName) == nullptr)
        {
            auto* rawDescr { _PyType_Lookup(clsType, attrName) };
            if (rawDescr != nullptr)
            {
                // 情况 1：标准 @classmethod（纯 C 成员读，零 Python 回调）
                if (rawDescr->obType == &PyClassMethod_Type)
                {
                    auto fnRef { PyRef::Adopt(PyObject_GetAttr(rawDescr, attrs.attrFunc)) };
                    if (!fnRef)
                        return -1;
                    outCacheable = true;
                    return (fnRef.Get() == expectedFn) ? 1 : 0;
                }
                // 情况 2：SimTurbo L3.0 #13 原生类方法描述符 FastIsAffordanceAvailable
                if (rawDescr == expectedFn
                    && rawDescr->obType != nullptr
                    && rawDescr->obType->tpName != nullptr
                    && std::string_view { rawDescr->obType->tpName } == "simturbo_native_x64.FastIsAffordanceAvailable")
                {
                    outCacheable = true;
                    return 1;
                }
                // 情况 3：类字典上直接存放已绑定方法（仅当 __func__ == expectedFn 且 __self__ == targetObj 才合法）
                if (rawDescr->obType == &PyMethod_Type)
                {
                    auto fnRef { PyRef::Adopt(PyObject_GetAttr(rawDescr, attrs.attrFunc)) };
                    if (!fnRef)
                        return -1;
                    auto selfRef { PyRef::Adopt(PyObject_GetAttr(rawDescr, attrs.attrSelf)) };
                    if (!selfRef)
                        return -1;
                    outCacheable = true;
                    return (fnRef.Get() == expectedFn && selfRef.Get() == targetObj) ? 1 : 0;
                }
                // 情况 4：无描述符协议的普通静态值（如直接赋裸函数、整数等）—— 绝不是合法类方法
                if (rawDescr->obType != nullptr && rawDescr->obType->tpDescrGet == nullptr)
                {
                    outCacheable = true;
                    return 0;
                }
            }
        }
    }

    if (!allowDynamicProbe)
        return 0;

    // 动态路径（自定义元类/描述符/非类实例/缺失属性）：绝不缓存，仅放行严格绑定到 targetObj 自身的 PyMethod，并移交结果免二次 GetAttr
    auto boundRef { PyRef::Adopt(PyObject_GetAttr(targetObj, attrName)) };
    if (!boundRef)
        return -1;
    auto isMatch { false };
    if (boundRef.Get()->obType == &PyMethod_Type)
    {
        auto fnRef { PyRef::Adopt(PyObject_GetAttr(boundRef.Get(), attrs.attrFunc)) };
        if (!fnRef)
            return -1;
        auto selfRef { PyRef::Adopt(PyObject_GetAttr(boundRef.Get(), attrs.attrSelf)) };
        if (!selfRef)
            return -1;
        isMatch = (fnRef.Get() == expectedFn && selfRef.Get() == targetObj);
    }
    if (outBoundAttr != nullptr)
        *outBoundAttr = std::move(boundRef);
    return isMatch ? 1 : 0;
}

/**
 * @brief 检测指定互动类是否直接使用 EA 原版 SuperInteraction.generate_aop（保留动态异常并复用已获取的方法对象）。
 * @param clsObj 互动类。
 * @param origGenAopFn 原版 generate_aop 底层函数对象。
 * @param outGenFn 若经动态路径获取了 generate_aop 属性则移交于此，供回退调用直接复用避免二次 GetAttr。
 * @returns 1=使用原版，0=自定义覆写，-1=属性访问抛出异常（已设置 Python 异常）。
 */
[[nodiscard]] inline auto UsesStockGenerateAop(
    PyObjectPtr clsObj,
    PyObjectPtr origGenAopFn,
    PyRef& outGenFn
) noexcept -> int
{
    outGenFn.Reset();
    if (origGenAopFn == nullptr)
        return 0;

    const auto cacheKey { StockGenAopKey { clsObj, GetAopAttrs().attrGenerateAop, origGenAopFn } };
    const auto isType { IsPyTypeObject(clsObj) };
    auto* clsType { isType ? reinterpret_cast<PyTypePtr>(clsObj) : nullptr };
    auto* metaType { clsType != nullptr ? clsType->obBase.obBase.obType : nullptr };
    const auto verTag { clsType != nullptr ? GetValidTypeVersionTag(clsType) : 0U };
    const auto metaVerTag { metaType != nullptr ? GetValidTypeVersionTag(metaType) : 0U };
    if (verTag != 0U && metaVerTag != 0U)
    {
        if (const auto it { stockGenAopCache.find(cacheKey) };
            it != stockGenAopCache.end()
            && it->second.versionTag == verTag
            && it->second.metaType == metaType
            && it->second.metaVersionTag == metaVerTag)
        {
            return it->second.isStock ? 1 : 0;
        }
    }

    auto cacheable { false };
    const auto inspectRes {
        InspectStockClassMethod(clsObj, GetAopAttrs().attrGenerateAop, origGenAopFn, cacheable, &outGenFn, true)
    };
    if (inspectRes < 0)
        return -1;
    const auto isStock { inspectRes == 1 };

    // 仅当经由零 Python 回调的纯 C 静态路径判定，且类与元类均具备有效版本号且未变更时才落盘
    if (isType && cacheable)
    {
        auto* postMeta { clsType->obBase.obBase.obType };
        const auto postVerTag { GetValidTypeVersionTag(clsType) };
        const auto postMetaVerTag { postMeta != nullptr ? GetValidTypeVersionTag(postMeta) : 0U };
        if (postMeta == metaType && postVerTag != 0U && postMetaVerTag != 0U
            && (verTag == 0U || postVerTag == verTag)
            && (metaVerTag == 0U || postMetaVerTag == metaVerTag))
        {
            try
            {
                if (stockGenAopCache.size() >= 8192)
                    stockGenAopCache.clear();
                stockGenAopCache[cacheKey] = StockGenAopEntry { postVerTag, postMeta, postMetaVerTag, isStock };
            }
            catch (const std::bad_alloc&)
            {
            }
        }
    }
    return isStock ? 1 : 0;
}

/**
 * @brief 纯 C 零回调校验互动类是否使用预期标准类方法（不触发动态 PyObject_GetAttr，共用 stockGenAopCache 缓存）。
 * @returns 确认静态匹配返回 true；覆写/动态元类/自定义描述符一律返回 false。
 */
[[nodiscard]] inline auto UsesStockStaticClassMethod(
    PyObjectPtr clsObj,
    PyObjectPtr attrName,
    PyObjectPtr expectedFn
) noexcept -> bool
{
    if (expectedFn == nullptr || !IsPyTypeObject(clsObj))
        return false;

    const auto cacheKey { StockGenAopKey { clsObj, attrName, expectedFn } };
    auto* clsType { reinterpret_cast<PyTypePtr>(clsObj) };
    auto* metaType { clsType->obBase.obBase.obType };
    const auto verTag { GetValidTypeVersionTag(clsType) };
    const auto metaVerTag { metaType != nullptr ? GetValidTypeVersionTag(metaType) : 0U };
    if (verTag != 0U && metaVerTag != 0U)
    {
        if (const auto it { stockGenAopCache.find(cacheKey) };
            it != stockGenAopCache.end()
            && it->second.versionTag == verTag
            && it->second.metaType == metaType
            && it->second.metaVersionTag == metaVerTag)
        {
            return it->second.isStock;
        }
    }

    auto cacheable { false };
    const auto res { InspectStockClassMethod(clsObj, attrName, expectedFn, cacheable, nullptr, false) };
    if (res < 0)
    {
        PyErr_Clear();
        return false;
    }
    const auto isStock { res == 1 };
    if (cacheable)
    {
        auto* postMeta { clsType->obBase.obBase.obType };
        const auto postVerTag { GetValidTypeVersionTag(clsType) };
        const auto postMetaVerTag { postMeta != nullptr ? GetValidTypeVersionTag(postMeta) : 0U };
        if (postMeta == metaType && postVerTag != 0U && postMetaVerTag != 0U
            && (verTag == 0U || postVerTag == verTag)
            && (metaVerTag == 0U || postMetaVerTag == metaVerTag))
        {
            try
            {
                if (stockGenAopCache.size() >= 8192)
                    stockGenAopCache.clear();
                stockGenAopCache[cacheKey] = StockGenAopEntry { postVerTag, postMeta, postMetaVerTag, isStock };
            }
            catch (const std::bad_alloc&)
            {
            }
        }
    }
    return isStock;
}

/**
 * @brief 纯 C 零回调读取实例静态属性（支持普通 __dict__、__slots__ member_descriptor 与非描述符类属性；遇动态描述符/自定义 __getattribute__/缺失返回 false）。
 */
[[nodiscard]] inline auto TryPeekAopStaticInstanceAttr(
    PyObjectPtr obj,
    PyObjectPtr attrName,
    PyRef& outVal
) noexcept -> bool
{
    outVal.Reset();
    if (obj == nullptr || !HasStandardObjectGetattro(obj->obType))
        return false;
    auto* descr { _PyType_Lookup(obj->obType, attrName) };
    if (descr != nullptr && descr->obType != nullptr)
    {
        if (descr->obType->tpDescrGet != nullptr || descr->obType->tpDescrSet != nullptr)
        {
            if (descr->obType == &PyMemberDescr_Type && descr->obType->tpDescrGet != nullptr)
            {
                auto slotVal { PyRef::Adopt(descr->obType->tpDescrGet(
                    descr, obj, reinterpret_cast<PyObjectPtr>(obj->obType)
                )) };
                if (!slotVal)
                {
                    PyErr_Clear();
                    return false;
                }
                outVal = std::move(slotVal);
                return true;
            }
            return false;
        }
    }
    auto* dictPtr { _PyObject_GetDictPtr(obj) };
    if (dictPtr != nullptr && *dictPtr != nullptr)
    {
        auto* instVal { PyDict_GetItemWithError(*dictPtr, attrName) };
        if (instVal == nullptr && PyErr_Occurred() != nullptr)
        {
            PyErr_Clear();
            return false;
        }
        if (instVal != nullptr)
        {
            outVal = PyRef::Borrow(instVal);
            return true;
        }
    }
    if (descr != nullptr)
    {
        outVal = PyRef::Borrow(descr);
        return true;
    }
    return false;
}

/**
 * @brief 纯 C 零回调读取类或实例上的精确静态 tuple 属性（如 _super_affordances）；动态属性或非 tuple 返回 false。
 */
[[nodiscard]] inline auto TryPeekStaticTupleAttr(
    PyObjectPtr targetOrCls,
    PyObjectPtr attrName,
    PyRef& outTuple
) noexcept -> bool
{
    outTuple.Reset();
    if (targetOrCls == nullptr)
        return false;
    if (IsPyTypeObject(targetOrCls))
    {
        auto* clsType { reinterpret_cast<PyTypePtr>(targetOrCls) };
        auto* metaType { clsType->obBase.obBase.obType };
        if (metaType == nullptr || metaType->tpGetattro != PyType_Type.tpGetattro
            || _PyType_Lookup(metaType, attrName) != nullptr)
        {
            return false;
        }
        auto* rawVal { _PyType_Lookup(clsType, attrName) };
        if (rawVal == nullptr || rawVal->obType != &PyTuple_Type)
            return false;
        outTuple = PyRef::Borrow(rawVal);
        return true;
    }
    PyRef valRef {};
    if (!TryPeekAopStaticInstanceAttr(targetOrCls, attrName, valRef) || valRef.Get()->obType != &PyTuple_Type)
        return false;
    outTuple = std::move(valRef);
    return true;
}

/**
 * @brief 纯 C 零回调读取类的静态不可变真值属性（支持精确 bool/None/tuple/frozenset/int，完全对齐 EA SuperInteraction.rallyable = () 实机 TunableList 契约；拒绝元类同名属性、@classproperty 描述符及带自定义 __bool__ 的子类）。
 */
[[nodiscard]] inline auto TryReadAopStaticClassBool(
    PyTypePtr clsType,
    PyTypePtr metaType,
    PyObjectPtr attrName,
    bool& outVal
) noexcept -> bool
{
    if (_PyType_Lookup(metaType, attrName) != nullptr)
        return false;
    auto* rawVal { _PyType_Lookup(clsType, attrName) };
    if (rawVal == nullptr)
        return false;
    if (rawVal == PyTrue())
    {
        outVal = true;
        return true;
    }
    if (rawVal == PyFalse() || rawVal == PyNone())
    {
        outVal = false;
        return true;
    }
    if (rawVal->obType == &PyTuple_Type)
    {
        outVal = (PyTuple_Size(rawVal) != 0);
        return true;
    }
    if (rawVal->obType == &PyFrozenSet_Type)
    {
        outVal = (PySet_Size(rawVal) != 0);
        return true;
    }
    if (rawVal->obType == &PyLong_Type)
    {
        const auto truth { PyObject_IsTrue(rawVal) };
        if (truth < 0)
        {
            PyErr_Clear();
            return false;
        }
        outVal = (truth != 0);
        return true;
    }
    return false;
}

/**
 * @brief 纯 C 零回调判定 cls._can_rally(context) 是否必然返回 False（否则交由 origPotFn 零预读单次求值）。
 * @note 完整支持 EA 实机双契约：SuperInteraction.rallyable 精确 tuple 与 InteractionContext.sim 标准 @property（底层弱引用 _sim）。
 */
[[nodiscard]] inline auto IsCanRallyProvablyFalse(
    PyObjectPtr clsObj,
    PyObjectPtr context,
    RawPtr<const FastPotentialInterObject> descr,
    const AopPipelineAttrs& attrs
) noexcept -> bool
{
    if (!IsPyTypeObject(clsObj))
        return false;
    if (descr->origCanRallyFn != nullptr
        && !UsesStockStaticClassMethod(clsObj, attrs.attrCanRally, descr->origCanRallyFn))
    {
        return false;
    }
    auto* clsType { reinterpret_cast<PyTypePtr>(clsObj) };
    auto* metaType { clsType->obBase.obBase.obType };
    if (metaType == nullptr || metaType->tpGetattro != PyType_Type.tpGetattro)
        return false;

    auto rallyStatic { false };
    if (!TryReadAopStaticClassBool(clsType, metaType, attrs.attrRallyable, rallyStatic))
        return false;
    if (!rallyStatic)
        return true;
    if (context == nullptr || context == PyNone())
        return true;

    // 路径 A：普通数据属性 / __slots__ sim；路径 B：EA 实机 InteractionContext.sim @property（return self._sim() if self._sim else None）
    PyRef simVal {};
    if (TryPeekAopStaticInstanceAttr(context, attrs.attrSim, simVal))
    {
        if (simVal.Get() == PyNone())
            return true;
    }
    else if (descr->ctxSimProp != nullptr
        && HasStandardObjectGetattro(context->obType)
        && _PyType_Lookup(context->obType, attrs.attrSim) == descr->ctxSimProp)
    {
        PyRef privSimVal {};
        if (!TryPeekAopStaticInstanceAttr(context, attrs.attrPrivSim, privSimVal))
            return false;
        if (privSimVal.Get() == PyNone())
            return true;
        if (privSimVal.Get()->obType != &_PyWeakref_RefType)
            return false;
        if (PyWeakref_GetObject(privSimVal.Get()) == PyNone())
            return true;
    }
    else
    {
        return false;
    }

    PyRef srcVal {};
    if (!TryPeekAopStaticInstanceAttr(context, attrs.attrSource, srcVal))
        return false;
    if (srcVal.Get() == descr->sourceAutonomy)
        return true;
    if (srcVal.Get()->obType == &PyLong_Type && descr->sourceAutonomy->obType == &PyLong_Type)
    {
        const auto a { PyLong_AsLongLong(srcVal.Get()) };
        if (a == -1 && PyErr_Occurred() != nullptr)
        {
            PyErr_Clear();
            return false;
        }
        const auto b { PyLong_AsLongLong(descr->sourceAutonomy) };
        if (b == -1 && PyErr_Occurred() != nullptr)
        {
            PyErr_Clear();
            return false;
        }
        return a == b;
    }
    return false;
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

/** @brief AopBoundMethod 循环 GC 遍历槽。 */
[[nodiscard]] auto AopBoundMethodTraverse(
    PyObjectPtr selfObj,
    RawPtr<VisitProc> visit,
    RawPtr<void> arg
) noexcept -> int
{
    auto* self { reinterpret_cast<RawPtr<AopBoundMethodObject>>(selfObj) };
    if (const auto r { PyVisit(self->descr, visit, arg) }; r != 0) return r;
    if (const auto r { PyVisit(self->primary, visit, arg) }; r != 0) return r;
    if (const auto r { PyVisit(self->secondary, visit, arg) }; r != 0) return r;
    return 0;
}

/** @brief AopBoundMethod 循环 GC 清理槽。 */
[[nodiscard]] auto AopBoundMethodClear(PyObjectPtr selfObj) noexcept -> int
{
    auto* self { reinterpret_cast<RawPtr<AopBoundMethodObject>>(selfObj) };
    PyClear(self->descr);
    PyClear(self->primary);
    PyClear(self->secondary);
    self->execFn = nullptr;
    return 0;
}

/** @brief AopBoundMethod 析构（移出 GC 追踪后入池或 GC_Del）。 */
auto AopBoundMethodDealloc(PyObjectPtr selfObj) noexcept -> void
{
    auto* self { reinterpret_cast<RawPtr<AopBoundMethodObject>>(selfObj) };
    PyObject_GC_UnTrack(selfObj);
    static_cast<void>(AopBoundMethodClear(selfObj));
    if (aopBoundPoolCount < aopBoundPoolCap)
    {
        aopBoundPool[aopBoundPoolCount++] = self;
        return;
    }
    PyObject_GC_Del(selfObj);
}

/** @brief 暴露 __func__ 只读属性，支持 Python 内省与子类覆写判定。 */
[[nodiscard]] auto AopBoundMethodGetFunc(PyObjectPtr selfObj, RawPtr<void>) noexcept -> PyObjectPtr
{
    auto* self { reinterpret_cast<RawPtr<AopBoundMethodObject>>(selfObj) };
    if (self->descr == nullptr)
        return ReturnPyNone();
    PyIncRef(self->descr);
    return self->descr;
}

/** @brief 暴露 __self__ 只读属性（flexmethod 优先返回 inst，类方法返回 cls）。 */
[[nodiscard]] auto AopBoundMethodGetSelf(PyObjectPtr selfObj, RawPtr<void>) noexcept -> PyObjectPtr
{
    auto* self { reinterpret_cast<RawPtr<AopBoundMethodObject>>(selfObj) };
    auto* target { (self->secondary != nullptr && self->secondary != PyNone()) ? self->secondary : self->primary };
    if (target == nullptr)
        return ReturnPyNone();
    PyIncRef(target);
    return target;
}

/** @brief AopBoundMethod 属性定义表。 */
inline PyGetSetDef aopBoundMethodGetSet[] {
    { "__func__", &AopBoundMethodGetFunc, nullptr, "Underlying native descriptor.", nullptr },
    { "__self__", &AopBoundMethodGetSelf, nullptr, "Bound instance or class.", nullptr },
    { nullptr, nullptr, nullptr, nullptr, nullptr }
};

/** @brief AopBoundMethod tp_call。 */
[[nodiscard]] auto AopBoundMethodCall(PyObjectPtr selfObj, PyObjectPtr args, PyObjectPtr kwargs) noexcept -> PyObjectPtr
{
    auto* self { reinterpret_cast<RawPtr<AopBoundMethodObject>>(selfObj) };
    if (self->execFn == nullptr || self->descr == nullptr || self->primary == nullptr)
    {
        PyErr_SetString(PyExc_RuntimeError, "AopBoundMethod has been cleared by GC.");
        return nullptr;
    }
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
    tpFlagsDefaultGc,
    "Pooled bound method for SimTurbo v1.0.1 AOP pipeline.",
    AopBoundMethodTraverse, AopBoundMethodClear, nullptr,
    0, nullptr, nullptr, nullptr, nullptr, aopBoundMethodGetSet,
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
    auto fromPool { false };
    if (aopBoundPoolCount > 0)
    {
        obj = aopBoundPool[--aopBoundPoolCount];
        obj->obBase.obRefcnt = 1;
        obj->obBase.obType = &AopBoundMethodType;
        fromPool = true;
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
    if (fromPool)
        PyObject_GC_Track(obj);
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
    if (descr->origPotFn == nullptr || descr->aopType == nullptr || descr->sourceAutonomy == nullptr)
    {
        PyErr_SetString(PyExc_RuntimeError, "FastPotentialInteractions has been cleared by GC.");
        return nullptr;
    }
    const auto& attrs { GetAopAttrs() };
    const auto dictHasKey {
        [](PyObjectPtr dict, PyObjectPtr key, bool& outErr) noexcept -> bool
        {
            if (outErr)
                return false;
            auto* v { PyDict_GetItemWithError(dict, key) };
            if (v != nullptr)
                return true;
            if (PyErr_Occurred() != nullptr)
                outErr = true;
            return false;
        }
    };

    const auto nArgs { PyTuple_Size(args) };
    // 先拷贝独立私有关键字快照再检验精确 str 键与冲突，彻底消除 PyDict_Copy GC 竞态注入与自定义 str 子类绕过
    PyRef kwSnap {};
    PySsize nKwSnap {};
    auto allExactKwStrings { true };
    if (kwargs != nullptr && PyDict_Size(kwargs) > 0)
    {
        kwSnap = PyRef::Adopt(PyDict_Copy(kwargs));
        if (!kwSnap)
            return nullptr;
        nKwSnap = PyDict_Size(kwSnap.Get());
        if (nKwSnap > 0)
        {
            auto* strType { attrs.attrClsKw->obType };
            PySsize kwPos {};
            PyObjectPtr kwK {};
            PyObjectPtr kwV {};
            while (PyDict_Next(kwSnap.Get(), &kwPos, &kwK, &kwV) != 0)
            {
                if (kwK == nullptr || kwK->obType != strType)
                {
                    allExactKwStrings = false;
                    break;
                }
            }
        }
    }
    if (nArgs != 2 || !allExactKwStrings)
    {
        // 非常规位置参数或非精确字符串关键字键安全转发原版（使用已隔离的私有快照）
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
        return PyObject_Call(descr->origPotFn, fullArgs.Get(), kwSnap ? kwSnap.Get() : kwargs);
    }

    if (nKwSnap > 0)
    {
        auto kwErr { false };
        const auto hasCallConflictKw {
            dictHasKey(kwSnap.Get(), attrs.attrClsKw, kwErr)
            || dictHasKey(kwSnap.Get(), attrs.attrTargetKw, kwErr)
            || dictHasKey(kwSnap.Get(), attrs.attrContext, kwErr)
        };
        if (kwErr)
            return nullptr;
        if (hasCallConflictKw)
        {
            auto fullArgs { PyRef::Adopt(PyTuple_New(3)) };
            if (!fullArgs)
                return nullptr;
            auto* t0 { PyTuple_GetItem(args, 0) };
            auto* t1 { PyTuple_GetItem(args, 1) };
            PyIncRef(clsObj);
            PyIncRef(t0);
            PyIncRef(t1);
            PyTuple_SetItem(fullArgs.Get(), 0, clsObj);
            PyTuple_SetItem(fullArgs.Get(), 1, t0);
            PyTuple_SetItem(fullArgs.Get(), 2, t1);
            return PyObject_Call(descr->origPotFn, fullArgs.Get(), kwSnap.Get());
        }
    }
    auto* kwPtr { nKwSnap > 0 ? kwSnap.Get() : nullptr };

    auto* target { PyTuple_GetItem(args, 0) };
    auto* context { PyTuple_GetItem(args, 1) };

    // 1. 纯 C 零回调判定 _can_rally(context) 必然为 False（含 _can_rally 覆写校验）；
    //    若覆写 _can_rally 或可能触发 Rally/含动态属性，0 预读直接透传 origPotFn 杜绝双重求值
    if (!IsCanRallyProvablyFalse(clsObj, context, descr, attrs))
    {
        auto fullArgs { PyRef::Adopt(PyTuple_New(3)) };
        if (!fullArgs)
            return nullptr;
        PyIncRef(clsObj);
        PyIncRef(target);
        PyIncRef(context);
        PyTuple_SetItem(fullArgs.Get(), 0, clsObj);
        PyTuple_SetItem(fullArgs.Get(), 1, target);
        PyTuple_SetItem(fullArgs.Get(), 2, context);
        return PyObject_Call(descr->origPotFn, fullArgs.Get(), kwPtr);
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
    if (kwPtr != nullptr)
    {
        auto* fromInv { PyDict_GetItemWithError(kwPtr, attrs.attrFromInvOwner) };
        if (fromInv == nullptr && PyErr_Occurred() != nullptr)
            return nullptr;
        if (fromInv != nullptr)
        {
            auto fromInvHold { PyRef::Borrow(fromInv) };
            const auto fiTrue { PyObject_IsTrue(fromInvHold.Get()) };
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

    // 4. 零帧直接构造 AffordanceObjectPair（若子类覆写 generate_aop 或外部 Mod 替换了 __init__ 则安全透传，且绝不二次 GetAttr 或吞异常）
    PyRef probedGenFn {};
    const auto stockGen { UsesStockGenerateAop(clsObj, descr->origGenAopFn, probedGenFn) };
    if (stockGen < 0)
        return nullptr;
    if (stockGen != 0)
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

        // 检查 kwPtr 是否包含 AffordanceObjectPair.__init__ 的显式位置/命名参数（含 sa/si/self；target 已在入口快照拦截）
        auto hasInitKw { !aopInitStock };
        if (!hasInitKw && kwPtr != nullptr)
        {
            auto kwErr { false };
            hasInitKw = dictHasKey(kwPtr, attrs.attrSkipSafeTests, kwErr)
                || dictHasKey(kwPtr, attrs.attrSkipTestExec, kwErr)
                || dictHasKey(kwPtr, attrs.attrLiabilitiesKw, kwErr)
                || dictHasKey(kwPtr, attrs.attrAffordance, kwErr)
                || dictHasKey(kwPtr, attrs.attrSuperAffordance, kwErr)
                || dictHasKey(kwPtr, attrs.attrSuperInteraction, kwErr)
                || dictHasKey(kwPtr, attrs.attrSaKw, kwErr)
                || dictHasKey(kwPtr, attrs.attrSiKw, kwErr)
                || dictHasKey(kwPtr, attrs.attrSelfKw, kwErr);
            if (kwErr)
                return nullptr;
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
                    kwPtr,
                    descr->fastBaseRef
                ))
            {
                return nullptr;
            }
            return AllocSingleItemIter(aopRef.Release());
        }
    }

    // 自定义 generate_aop 或特殊初始化关键字参数安全路径（若动态探测已获取 generate_aop 则直接复用，杜绝二次 GetAttr）
    auto genFn { std::move(probedGenFn) };
    if (!genFn)
    {
        genFn = PyRef::Adopt(PyObject_GetAttr(clsObj, attrs.attrGenerateAop));
        if (!genFn)
            return nullptr;
    }
    auto aopRef { PyRef::Adopt(PyObject_Call(genFn.Get(), args, kwPtr)) };
    if (!aopRef)
        return nullptr;
    return AllocSingleItemIter(aopRef.Release());
}

/** @brief FastPotentialInter 循环 GC 遍历槽。 */
[[nodiscard]] auto FastPotentialInterTraverse(
    PyObjectPtr selfObj,
    RawPtr<VisitProc> visit,
    RawPtr<void> arg
) noexcept -> int
{
    auto* self { reinterpret_cast<RawPtr<FastPotentialInterObject>>(selfObj) };
    if (const auto r { PyVisit(reinterpret_cast<PyObjectPtr>(self->aopType), visit, arg) }; r != 0) return r;
    if (const auto r { PyVisit(self->sourceAutonomy, visit, arg) }; r != 0) return r;
    if (const auto r { PyVisit(self->origPotFn, visit, arg) }; r != 0) return r;
    if (const auto r { PyVisit(self->origGenAopFn, visit, arg) }; r != 0) return r;
    if (const auto r { PyVisit(self->fastBaseRef, visit, arg) }; r != 0) return r;
    if (const auto r { PyVisit(self->origAopInit, visit, arg) }; r != 0) return r;
    if (const auto r { PyVisit(self->origCanRallyFn, visit, arg) }; r != 0) return r;
    if (const auto r { PyVisit(self->ctxSimProp, visit, arg) }; r != 0) return r;
    return 0;
}

/** @brief FastPotentialInter 循环 GC 清理槽。 */
[[nodiscard]] auto FastPotentialInterClear(PyObjectPtr selfObj) noexcept -> int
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
    PyClear(self->origCanRallyFn);
    PyClear(self->ctxSimProp);
    return 0;
}

/** @brief FastPotentialInter 析构（遵循循环 GC 销毁顺序）。 */
auto FastPotentialInterDealloc(PyObjectPtr selfObj) noexcept -> void
{
    PyObject_GC_UnTrack(selfObj);
    static_cast<void>(FastPotentialInterClear(selfObj));
    PyObject_GC_Del(selfObj);
}

/** @brief FastPotentialInter 描述符绑定（类方法语义）。 */
[[nodiscard]] auto FastPotentialInterDescrGet(PyObjectPtr selfObj, PyObjectPtr inst, PyObjectPtr owner) noexcept -> PyObjectPtr
{
    auto* clsObj {
        (owner != nullptr && owner != PyNone())
            ? owner
            : ((inst != nullptr && inst != PyNone()) ? reinterpret_cast<PyObjectPtr>(inst->obType) : nullptr)
    };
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
        if (self->origPotFn == nullptr)
        {
            PyErr_SetString(PyExc_RuntimeError, "FastPotentialInteractions has been cleared by GC.");
            return nullptr;
        }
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
    tpFlagsDefaultGc,
    "Zero-generator native SuperInteraction.potential_interactions + C++23 AOP factory.",
    FastPotentialInterTraverse, FastPotentialInterClear, nullptr,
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

/** @brief 静态互动过滤缓存复合键（绑定 rawTuple 与 expectedAvailFn 避免热切串味）。 */
struct StaticSaKey
{
    PyObjectPtr rawTuple {};
    PyObjectPtr expectedAvailFn {};
    auto operator==(const StaticSaKey&) const noexcept -> bool = default;
};

/** @brief StaticSaKey 哈希器。 */
struct StaticSaKeyHash
{
    [[nodiscard]] auto operator()(const StaticSaKey& k) const noexcept -> std::size_t
    {
        const auto h1 { reinterpret_cast<std::uintptr_t>(k.rawTuple) >> 4 };
        const auto h2 { reinterpret_cast<std::uintptr_t>(k.expectedAvailFn) >> 4 };
        return static_cast<std::size_t>((h1 * 0x9E3779B97F4A7C15ULL) ^ (h2 + 0xBF58476D1CE4E5B9ULL));
    }
};

/** @brief 互动类与元类双重版本号守卫（校验命中前先确认 clsType->obType == metaType，杜绝元类替换 UAF）。 */
struct ClassVerGuard
{
    PyTypePtr clsType {};
    unsigned int clsVer {};
    PyTypePtr metaType {};
    unsigned int metaVer {};
};

/** @brief ScriptObject.super_affordances 静态非调试/非作弊互动元组缓存条目（带各互动类及元类 tpVersionTag 实时校验）。 */
struct StaticSaCacheEntry
{
    /** @brief 原 _super_affordances 元组强引用（确保指针及内部各互动类不被回收复用）。 */
    PyObjectPtr rawTuple {};
    /** @brief 对应的 expectedAvailFn 强引用（可为 nullptr）。 */
    PyObjectPtr expectedAvailFn {};
    /** @brief 预过滤后的可用互动元组强引用。 */
    PyObjectPtr filteredTuple {};
    /** @brief rawTuple 中全部互动类及其元类的版本快照，自动感知类与元类热修改。 */
    std::vector<ClassVerGuard> classVersions {};
};

/** @brief 静态互动过滤缓存表（上限 4096 项，防无界增长）。 */
inline std::unordered_map<StaticSaKey, StaticSaCacheEntry, StaticSaKeyHash> staticSaCache {};

/** @brief 清空静态互动过滤缓存（逐项摘除零堆分配，100% noexcept 且免疫析构回调重入）。 */
inline auto ClearStaticSaCache() noexcept -> void
{
    while (!staticSaCache.empty())
    {
        auto it { staticSaCache.begin() };
        auto entry { std::move(it->second) };
        staticSaCache.erase(it);
        PyClear(entry.rawTuple);
        PyClear(entry.expectedAvailFn);
        PyClear(entry.filteredTuple);
    }
}

/**
 * @brief 检查互动类 sa 是否覆写了自定义 is_affordance_available。
 * @param sa 互动类或对象。
 * @param expectedAvailFn 已知安全的原生/原版 is_affordance_available（可为 nullptr）。
 * @param outCacheable 输出该检查是否纯 C 静态可缓存。
 * @param outAvailFn 可选输出：当允许动态探测并获取了属性对象时移交于此，供调用方直接复用杜绝二次 GetAttr。
 * @param allowDynamicProbe 是否允许动态探测（静态过滤试探传入 false，遇自定义元类/描述符零副作用回退原版）。
 * @returns 1=标准未覆写（可安全走 debug/cheat 静态过滤），0=自定义覆写，-1=出错。
 */
[[nodiscard]] inline auto UsesStockIsAffordanceAvailable(
    PyObjectPtr sa,
    PyObjectPtr expectedAvailFn,
    bool& outCacheable,
    RawPtr<PyRef> outAvailFn = nullptr,
    bool allowDynamicProbe = false
) noexcept -> int
{
    outCacheable = false;
    if (outAvailFn != nullptr)
        outAvailFn->Reset();
    if (expectedAvailFn == nullptr)
    {
        if (IsPyTypeObject(sa))
        {
            auto* saType { reinterpret_cast<PyTypePtr>(sa) };
            auto* metaType { saType->obBase.obBase.obType };
            if (metaType != nullptr && metaType->tpGetattro == PyType_Type.tpGetattro
                && _PyType_Lookup(metaType, GetAopAttrs().attrIsAffAvail) == nullptr)
            {
                outCacheable = true;
            }
        }
        return 1;
    }
    return InspectStockClassMethod(
        sa, GetAopAttrs().attrIsAffAvail, expectedAvailFn, outCacheable, outAvailFn, allowDynamicProbe
    );
}

/** @brief 重载：无需缓存标记时的便捷入口（供 Stage 1 动态组件互动使用，允许动态探测并复用已获取的方法对象）。 */
[[nodiscard]] inline auto UsesStockIsAffordanceAvailable(
    PyObjectPtr sa,
    PyObjectPtr expectedAvailFn,
    RawPtr<PyRef> outAvailFn = nullptr
) noexcept -> int
{
    auto ignoredCacheable { false };
    return UsesStockIsAffordanceAvailable(sa, expectedAvailFn, ignoredCacheable, outAvailFn, true);
}

/**
 * @brief 零回调读取类的静态不可变布尔/整数属性（拒绝元类同名属性、@classproperty 描述符及带自定义 __bool__ 的对象）。
 * @param saType 互动类型对象（调用方已确保 metaType->tpGetattro == PyType_Type.tpGetattro）。
 * @param metaType 互动类型的元类。
 * @param attrName 属性名驻留字符串（"debug" 或 "cheat"）。
 * @param outVal 成功读取时写入真值。
 * @returns 纯 C 静态确定值返回 true；遇到元类劫持、描述符、缺失属性或非常量类型返回 false。
 */
[[nodiscard]] inline auto TryReadStaticClassBool(
    PyTypePtr saType,
    PyTypePtr metaType,
    PyObjectPtr attrName,
    bool& outVal
) noexcept -> bool
{
    if (_PyType_Lookup(metaType, attrName) != nullptr)
        return false;
    auto* rawVal { _PyType_Lookup(saType, attrName) };
    if (rawVal == nullptr)
        return false;
    if (rawVal == PyTrue())
    {
        outVal = true;
        return true;
    }
    if (rawVal == PyFalse())
    {
        outVal = false;
        return true;
    }
    if (rawVal->obType == &PyLong_Type)
    {
        const auto truth { PyObject_IsTrue(rawVal) };
        if (truth < 0)
        {
            PyErr_Clear();
            return false;
        }
        outVal = (truth != 0);
        return true;
    }
    return false;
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
    const auto cacheKey { StaticSaKey { rawTuple, expectedAvailFn } };
    if (const auto it { staticSaCache.find(cacheKey) }; it != staticSaCache.end())
    {
        auto versionsValid { true };
        for (const auto& g : it->second.classVersions)
        {
            if (g.clsType->obBase.obBase.obType != g.metaType
                || GetValidTypeVersionTag(g.clsType) != g.clsVer
                || GetValidTypeVersionTag(g.metaType) != g.metaVer)
            {
                versionsValid = false;
                break;
            }
        }
        if (versionsValid)
            return PyRef::Borrow(it->second.filteredTuple);

        // 任一互动类或其元类（含基类 Interaction）的 tpVersionTag 变化：摘除旧条目并在下方重新过滤
        auto staleEntry { std::move(it->second) };
        staticSaCache.erase(it);
        PyClear(staleEntry.rawTuple);
        PyClear(staleEntry.expectedAvailFn);
        PyClear(staleEntry.filteredTuple);
    }

    const auto& attrs { GetAopAttrs() };
    const auto n { PyTuple_Size(rawTuple) };
    if (n < 0)
        return {};

    // 纯 C 零回调单遍预检与过滤：仅当全部元素的 is_affordance_available 均为标准实现且 debug/cheat 均可纯 C 静态读取时
    // 才走 C 侧过滤与版本守卫缓存；任一元素涉及动态 @classproperty/可变 __bool__/自定义元类时 0 回调直接回退 origFn，
    // 彻底杜绝循环内热补丁 TOCTOU、中途回退双重副作用及动态属性过早求值
    std::vector<PyObjectPtr> keptItems {};
    std::vector<ClassVerGuard> classVersions {};
    auto canCache { true };
    try
    {
        keptItems.reserve(static_cast<std::size_t>(n));
        classVersions.reserve(static_cast<std::size_t>(n));
    }
    catch (const std::bad_alloc&)
    {
        PyErr_NoMemory();
        return {};
    }

    for (PySsize i {}; i < n; ++i)
    {
        auto* sa { PyTuple_GetItem(rawTuple, i) };
        auto availCacheable { false };
        const auto stockAvail { UsesStockIsAffordanceAvailable(sa, expectedAvailFn, availCacheable) };
        if (stockAvail < 0)
            return {};
        if (stockAvail == 0)
        {
            outHasCustomAvail = true;
            return {};
        }
        if (!availCacheable)
            canCache = false;

        auto dStatic { false };
        auto chStatic { false };
        if (IsPyTypeObject(sa))
        {
            auto* saType { reinterpret_cast<PyTypePtr>(sa) };
            auto* metaType { saType->obBase.obBase.obType };
            if (metaType == nullptr || metaType->tpGetattro != PyType_Type.tpGetattro
                || !TryReadStaticClassBool(saType, metaType, attrs.attrDebug, dStatic)
                || (!dStatic && !TryReadStaticClassBool(saType, metaType, attrs.attrCheat, chStatic)))
            {
                outHasCustomAvail = true;
                return {};
            }
            if (canCache)
            {
                const auto clsVer { GetValidTypeVersionTag(saType) };
                const auto metaVer { GetValidTypeVersionTag(metaType) };
                if (clsVer != 0U && metaVer != 0U)
                {
                    classVersions.push_back(ClassVerGuard { saType, clsVer, metaType, metaVer });
                }
                else
                {
                    canCache = false;
                }
            }
        }
        else if (expectedAvailFn == nullptr)
        {
            // 向后兼容无 expectedAvailFn 的非类 mock 实例：仅放行零回调精确 bool 静态属性且不入缓存
            canCache = false;
            PyRef dbgVal {};
            if (!TryPeekAopStaticInstanceAttr(sa, attrs.attrDebug, dbgVal)
                || (dbgVal.Get() != PyTrue() && dbgVal.Get() != PyFalse()))
            {
                outHasCustomAvail = true;
                return {};
            }
            dStatic = (dbgVal.Get() == PyTrue());
            if (!dStatic)
            {
                PyRef chVal {};
                if (!TryPeekAopStaticInstanceAttr(sa, attrs.attrCheat, chVal)
                    || (chVal.Get() != PyTrue() && chVal.Get() != PyFalse()))
                {
                    outHasCustomAvail = true;
                    return {};
                }
                chStatic = (chVal.Get() == PyTrue());
            }
        }
        else
        {
            outHasCustomAvail = true;
            return {};
        }

        if (dStatic || chStatic)
            continue;
        keptItems.push_back(sa);
    }

    const auto kept { static_cast<PySsize>(keptItems.size()) };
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
            auto* sa { keptItems[static_cast<std::size_t>(i)] };
            PyIncRef(sa);
            PyTuple_SetItem(outTuple.Get(), i, sa);
        }
    }

    // 落盘前复核全部互动类与元类有效版本号未变
    if (canCache)
    {
        for (const auto& g : classVersions)
        {
            if (g.clsType->obBase.obBase.obType != g.metaType
                || GetValidTypeVersionTag(g.clsType) != g.clsVer
                || GetValidTypeVersionTag(g.metaType) != g.metaVer)
            {
                canCache = false;
                break;
            }
        }
    }

    if (canCache)
    {
        try
        {
            if (staticSaCache.size() >= 4096)
                ClearStaticSaCache();

            auto [it, inserted] { staticSaCache.emplace(cacheKey, StaticSaCacheEntry {}) };
            if (inserted)
            {
                PyIncRef(rawTuple);
                PyIncRef(expectedAvailFn);
                auto* filteredOwned { outTuple.Get() };
                PyIncRef(filteredOwned);
                it->second.rawTuple = rawTuple;
                it->second.expectedAvailFn = expectedAvailFn;
                it->second.filteredTuple = filteredOwned;
                it->second.classVersions = std::move(classVersions);
            }
        }
        catch (const std::bad_alloc&)
        {
        }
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
    /** @brief 重入守卫标志（等价 Python 生成器 gi_running）。 */
    bool inNext;
};

/** @brief FastSuperAffIter 循环 GC 遍历槽。 */
[[nodiscard]] auto FastSuperAffIterTraverse(
    PyObjectPtr selfObj,
    RawPtr<VisitProc> visit,
    RawPtr<void> arg
) noexcept -> int
{
    auto* self { reinterpret_cast<RawPtr<FastSuperAffIterObject>>(selfObj) };
    if (const auto r { PyVisit(self->staticTuple, visit, arg) }; r != 0) return r;
    if (const auto r { PyVisit(self->inst, visit, arg) }; r != 0) return r;
    if (const auto r { PyVisit(self->context, visit, arg) }; r != 0) return r;
    if (const auto r { PyVisit(self->subIter, visit, arg) }; r != 0) return r;
    if (const auto r { PyVisit(self->expectedAvailFn, visit, arg) }; r != 0) return r;
    return 0;
}

/** @brief FastSuperAffIter 循环 GC 清理槽。 */
[[nodiscard]] auto FastSuperAffIterClear(PyObjectPtr selfObj) noexcept -> int
{
    auto* self { reinterpret_cast<RawPtr<FastSuperAffIterObject>>(selfObj) };
    self->stage = 3;
    PyClear(self->staticTuple);
    PyClear(self->inst);
    PyClear(self->context);
    PyClear(self->subIter);
    PyClear(self->expectedAvailFn);
    return 0;
}

/** @brief FastSuperAffIter 析构（移出 GC 追踪后清理并 GC_Del）。 */
auto FastSuperAffIterDealloc(PyObjectPtr selfObj) noexcept -> void
{
    PyObject_GC_UnTrack(selfObj);
    static_cast<void>(FastSuperAffIterClear(selfObj));
    PyObject_GC_Del(selfObj);
}

/** @brief FastSuperAffIter tp_iternext（含重入防护与子迭代器局部保活）。 */
[[nodiscard]] auto FastSuperAffIterNext(PyObjectPtr selfObj) noexcept -> PyObjectPtr
{
    auto* self { reinterpret_cast<RawPtr<FastSuperAffIterObject>>(selfObj) };
    if (self->inNext)
    {
        PyErr_SetString(PyExc_ValueError, "generator already executing");
        return nullptr;
    }
    struct NextGuard final
    {
        bool& flag;
        explicit NextGuard(bool& f) noexcept : flag { f } { flag = true; }
        ~NextGuard() noexcept { flag = false; }
    };
    NextGuard nextGuard { self->inNext };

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
            while (self->subIter != nullptr)
            {
                auto subHold { PyRef::Borrow(self->subIter) };
                auto saRef { PyRef::Adopt(PyIter_Next(subHold.Get())) };
                if (!saRef)
                {
                    if (PyErr_Occurred() != nullptr)
                    {
                        self->stage = 3;
                        return nullptr;
                    }
                    break;
                }
                // 若组件互动覆写了自定义 is_affordance_available 则如实调用（复用动态探测获取的方法，绝不二次 GetAttr）
                PyRef availFn {};
                const auto stockAvail { UsesStockIsAffordanceAvailable(saRef.Get(), self->expectedAvailFn, &availFn) };
                if (stockAvail < 0)
                {
                    self->stage = 3;
                    return nullptr;
                }
                if (stockAvail == 0)
                {
                    if (!availFn)
                    {
                        availFn = PyRef::Adopt(PyObject_GetAttr(saRef.Get(), attrs.attrIsAffAvail));
                        if (!availFn)
                        {
                            self->stage = 3;
                            return nullptr;
                        }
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
        if (self->subIter == nullptr)
        {
            self->stage = 3;
            return nullptr;
        }
        auto subHold { PyRef::Borrow(self->subIter) };
        auto saRef { PyRef::Adopt(PyIter_Next(subHold.Get())) };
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
    tpFlagsDefaultGc,
    "Three-stage zero-frame native iterator for ScriptObject.super_affordances.",
    FastSuperAffIterTraverse, FastSuperAffIterClear, nullptr,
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
    if (descr->origFn == nullptr)
    {
        PyErr_SetString(PyExc_RuntimeError, "FastSuperAffordances has been cleared by GC.");
        return nullptr;
    }
    const auto& attrs { GetAopAttrs() };

    auto forwardOrig { [&](PyObjectPtr kwToPass) noexcept -> PyObjectPtr {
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
        return PyObject_Call(descr->origFn, full.Get(), kwToPass);
    } };

    PyObjectPtr ctxObj { PyNone() };
    PyRef ctxKwHold {};
    PyRef kwSnap {};
    PySsize nKwSnap {};
    if (kwargs != nullptr && PyDict_Size(kwargs) > 0)
    {
        kwSnap = PyRef::Adopt(PyDict_Copy(kwargs));
        if (!kwSnap)
            return nullptr;
        nKwSnap = PyDict_Size(kwSnap.Get());
    }
    auto hasExplicitCtx { false };
    const auto nArgs { PyTuple_Size(args) };
    if (nArgs == 1 && nKwSnap == 0)
    {
        ctxObj = PyTuple_GetItem(args, 0);
        hasExplicitCtx = true;
    }
    else if (nArgs == 0 && nKwSnap == 1)
    {
        auto* strType { attrs.attrContext->obType };
        PySsize kwPos {};
        PyObjectPtr kwK {};
        PyObjectPtr kwV {};
        if (PyDict_Next(kwSnap.Get(), &kwPos, &kwK, &kwV) == 0
            || kwK == nullptr
            || kwK->obType != strType)
        {
            return forwardOrig(kwSnap.Get());
        }
        auto* kwCtx { PyDict_GetItemWithError(kwSnap.Get(), attrs.attrContext) };
        if (kwCtx == nullptr)
        {
            if (PyErr_Occurred() != nullptr)
                return nullptr;
            return forwardOrig(kwSnap.Get());
        }
        ctxKwHold = PyRef::Borrow(kwCtx);
        ctxObj = ctxKwHold.Get();
        hasExplicitCtx = true;
    }
    else if (nArgs != 0 || nKwSnap != 0)
    {
        return forwardOrig(kwSnap ? kwSnap.Get() : kwargs);
    }

    // 已绑定合法 (clsObj, instVal[, ctxObj]) 后的安全位置参数回退：彻底隔离 CALL_FUNCTION_EX 关键字字典别名污染
    auto forwardOrigWithCtx { [&]() noexcept -> PyObjectPtr {
        auto* instVal { instObj != nullptr ? instObj : PyNone() };
        if (hasExplicitCtx)
            return PyObject_CallFunctionObjArgs(descr->origFn, clsObj, instVal, ctxObj, nullptr);
        return PyObject_CallFunctionObjArgs(descr->origFn, clsObj, instVal, nullptr);
    } };

    // 零回调验证 shift_held == False；其余（True / 动态 @property / 缺失属性 / 非 bool）0 预读直接透传原版
    if (ctxObj != nullptr && ctxObj != PyNone())
    {
        PyRef shiftVal {};
        if (!TryPeekAopStaticInstanceAttr(ctxObj, attrs.attrShiftHeld, shiftVal) || shiftVal.Get() != PyFalse())
            return forwardOrigWithCtx();
    }

    auto* instReal { (instObj != nullptr && instObj != PyNone()) ? instObj : nullptr };
    auto* targetOrCls { instReal != nullptr ? instReal : clsObj };

    // 零回调读取静态 _super_affordances 精确 tuple；遇动态 @property / 非 tuple / 缺失属性 0 预读直接透传原版
    PyRef rawSaRef {};
    if (!TryPeekStaticTupleAttr(targetOrCls, attrs.attrPrivSuperAffs, rawSaRef))
        return forwardOrigWithCtx();

    auto hasCustomAvail { false };
    auto filteredRef { GetOrBuildFilteredStaticSa(rawSaRef.Get(), descr->expectedAvailFn, hasCustomAvail) };
    if (!filteredRef)
    {
        if (hasCustomAvail)
            return forwardOrigWithCtx();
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
    itObj->inNext = false;
    return rawIter;
}

/** @brief FastSuperAffDescr 循环 GC 遍历槽。 */
[[nodiscard]] auto FastSuperAffDescrTraverse(
    PyObjectPtr selfObj,
    RawPtr<VisitProc> visit,
    RawPtr<void> arg
) noexcept -> int
{
    auto* self { reinterpret_cast<RawPtr<FastSuperAffDescrObject>>(selfObj) };
    if (const auto r { PyVisit(self->origFn, visit, arg) }; r != 0) return r;
    if (const auto r { PyVisit(self->expectedAvailFn, visit, arg) }; r != 0) return r;
    return 0;
}

/** @brief FastSuperAffDescr 循环 GC 清理槽。 */
[[nodiscard]] auto FastSuperAffDescrClear(PyObjectPtr selfObj) noexcept -> int
{
    auto* self { reinterpret_cast<RawPtr<FastSuperAffDescrObject>>(selfObj) };
    PyClear(self->origFn);
    PyClear(self->expectedAvailFn);
    return 0;
}

/** @brief FastSuperAffDescr 析构（遵循循环 GC 销毁顺序）。 */
auto FastSuperAffDescrDealloc(PyObjectPtr selfObj) noexcept -> void
{
    PyObject_GC_UnTrack(selfObj);
    static_cast<void>(FastSuperAffDescrClear(selfObj));
    PyObject_GC_Del(selfObj);
}

/** @brief FastSuperAffDescr 描述符绑定（精确复现 flexmethod 绑定 (owner, inst) 语义）。 */
[[nodiscard]] auto FastSuperAffDescrGet(PyObjectPtr selfObj, PyObjectPtr inst, PyObjectPtr owner) noexcept -> PyObjectPtr
{
    auto* clsObj {
        (owner != nullptr && owner != PyNone())
            ? owner
            : ((inst != nullptr && inst != PyNone()) ? reinterpret_cast<PyObjectPtr>(inst->obType) : nullptr)
    };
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
    tpFlagsDefaultGc,
    "Flexmethod-compatible C++23 cached accelerator for ScriptObject.super_affordances.",
    FastSuperAffDescrTraverse, FastSuperAffDescrClear, nullptr,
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
    if (descr->origFn == nullptr || descr->cacheDict == nullptr)
    {
        PyErr_SetString(PyExc_RuntimeError, "FastPairMemo has been cleared by GC.");
        return nullptr;
    }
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

/** @brief FastPairMemo 循环 GC 遍历槽。 */
[[nodiscard]] auto FastPairMemoTraverse(
    PyObjectPtr selfObj,
    RawPtr<VisitProc> visit,
    RawPtr<void> arg
) noexcept -> int
{
    auto* self { reinterpret_cast<RawPtr<FastPairMemoObject>>(selfObj) };
    if (const auto r { PyVisit(self->origFn, visit, arg) }; r != 0) return r;
    if (const auto r { PyVisit(self->cacheDict, visit, arg) }; r != 0) return r;
    return 0;
}

/** @brief FastPairMemo 循环 GC 清理槽。 */
[[nodiscard]] auto FastPairMemoClear(PyObjectPtr selfObj) noexcept -> int
{
    auto* self { reinterpret_cast<RawPtr<FastPairMemoObject>>(selfObj) };
    std::erase(activePairMemos, self);
    PyClear(self->origFn);
    PyClear(self->cacheDict);
    return 0;
}

/** @brief FastPairMemo 析构（移出 GC 追踪后注销活跃表并 GC_Del）。 */
auto FastPairMemoDealloc(PyObjectPtr selfObj) noexcept -> void
{
    PyObject_GC_UnTrack(selfObj);
    static_cast<void>(FastPairMemoClear(selfObj));
    PyObject_GC_Del(selfObj);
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
    auto* self { reinterpret_cast<RawPtr<FastPairMemoObject>>(selfObj) };
    if (self->origFn == nullptr || self->cacheDict == nullptr)
    {
        PyErr_SetString(PyExc_RuntimeError, "FastPairMemo has been cleared by GC.");
        return nullptr;
    }
    if (PyTuple_Size(args) != 2 || (kwargs != nullptr && PyDict_Size(kwargs) != 0))
        return PyObject_Call(self->origFn, args, kwargs);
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
    tpFlagsDefaultGc,
    "Bounded O(1) C++23 pair memoizer for immutable PostureManifestEntry.intersect.",
    FastPairMemoTraverse, FastPairMemoClear, nullptr,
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
    PyObjectPtr origAopInit = nullptr,
    PyObjectPtr origCanRallyFn = nullptr,
    PyObjectPtr ctxSimProp = nullptr
) noexcept -> PyObjectPtr
{
    if (ctxSimProp != nullptr && ctxSimProp != PyNone())
    {
        if (ctxSimProp->obType != &PyProperty_Type)
        {
            PyErr_SetString(PyExc_TypeError, "ctx_sim_prop must be an exact property descriptor.");
            return nullptr;
        }
    }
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
    self->origCanRallyFn = (origCanRallyFn != nullptr && origCanRallyFn != PyNone()) ? origCanRallyFn : nullptr;
    PyIncRef(self->origCanRallyFn);
    self->ctxSimProp = (ctxSimProp != nullptr && ctxSimProp != PyNone()) ? ctxSimProp : nullptr;
    PyIncRef(self->ctxSimProp);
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
    self->maxSize = maxSize > 0 ? maxSize : 8192;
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
 * @note 先对 activePairMemos 做拥有引用快照，彻底免疫 PyDict_Clear 期间元素析构回调摧毁其他 PairMemo 引发的 UAF。
 */
inline auto ClearAopPipelineCaches() noexcept -> void
{
    stockGenAopCache.clear();
    ClearStaticSaCache();
    std::vector<PyRef> snapMemos {};
    try
    {
        snapMemos.reserve(activePairMemos.size());
        for (auto* memo : activePairMemos)
        {
            if (memo != nullptr)
                snapMemos.push_back(PyRef::Borrow(reinterpret_cast<PyObjectPtr>(memo)));
        }
    }
    catch (const std::bad_alloc&)
    {
        return;
    }
    for (const auto& memoRef : snapMemos)
    {
        auto* memo { reinterpret_cast<RawPtr<FastPairMemoObject>>(memoRef.Get()) };
        if (memo->cacheDict != nullptr)
            PyDict_Clear(memo->cacheDict);
    }
}
}
