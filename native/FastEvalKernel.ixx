module;

#include <array>
#include <cstddef>
#include <cstdint>
#include <string_view>

export module BBXY.SimTurbo.FastEvalKernel;

import BBXY.SimTurbo.CPythonAbi;

export namespace BBXY::SimTurbo
{
/**
 * @brief L3.0 核心评估与曲线加速器的 CPython 驻留属性名表。
 */
struct EvalInternedAttrs
{
    /** @brief "test_profile" */
    PyObjectPtr attrTestProfile {};
    /** @brief "expected_kwargs" */
    PyObjectPtr attrExpectedKwargs {};
    /** @brief "get_expected_args" */
    PyObjectPtr attrGetExpectedArgs {};
    /** @brief "get_participants" */
    PyObjectPtr attrGetParticipants {};
    /** @brief "_get_participants_base" */
    PyObjectPtr attrGetPartBase {};
    /** @brief "event_key" */
    PyObjectPtr attrEventKey {};
    /** @brief "_source_obj" */
    PyObjectPtr attrSourceObj {};
    /** @brief "_target_obj" */
    PyObjectPtr attrTargetObj {};
    /** @brief "is_sim" */
    PyObjectPtr attrIsSim {};
    /** @brief "sim_info" */
    PyObjectPtr attrSimInfo {};
    /** @brief "test" */
    PyObjectPtr attrTest {};
    /** @brief "run_tests" */
    PyObjectPtr attrRunTests {};
    /** @brief "skip_safe_tests" */
    PyObjectPtr attrSkipSafeTests {};
    /** @brief "search_for_tooltip" */
    PyObjectPtr attrSearchForTooltip {};
    /** @brief "invert_test" */
    PyObjectPtr attrInvertTest {};
    /** @brief "tooltip" */
    PyObjectPtr attrTooltip {};
    /** @brief "icon" */
    PyObjectPtr attrIcon {};
    /** @brief "influence_by_active_mood" */
    PyObjectPtr attrInfluenceByActiveMood {};
    /** @brief "_commodity_flags" */
    PyObjectPtr attrPrivCommodityFlags {};
    /** @brief "commodity_flags" */
    PyObjectPtr attrCommodityFlags {};
    /** @brief "fget" */
    PyObjectPtr attrFget {};
    /** @brief "shift_held" */
    PyObjectPtr attrShiftHeld {};
    /** @brief "context" */
    PyObjectPtr attrContext {};
    /** @brief "debug" */
    PyObjectPtr attrDebug {};
    /** @brief "cheat" */
    PyObjectPtr attrCheat {};
    /** @brief "build_buy_tags" */
    PyObjectPtr attrBuildBuyTags {};
    /** @brief "__next__" */
    PyObjectPtr attrNext {};
    /** @brief "__contains__" */
    PyObjectPtr attrContains {};
    /** @brief "points" */
    PyObjectPtr attrPoints {};
    /** @brief "affordance" */
    PyObjectPtr attrAffordance {};
    /** @brief "_formerly_scored_motives" */
    PyObjectPtr attrFormerlyScoredMotives {};
    /** @brief "_actively_scored_motives" */
    PyObjectPtr attrActivelyScoredMotives {};
    /** @brief "_test_event_callback_map" */
    PyObjectPtr attrTestEventCallbackMap {};
    /** @brief "event_type" */
    PyObjectPtr attrEventType {};
    /** @brief "custom_keys" */
    PyObjectPtr attrCustomKeys {};
    /** @brief "inst" */
    PyObjectPtr attrInst {};
    /** @brief "owner" */
    PyObjectPtr attrOwner {};
    /** @brief "participant_type" */
    PyObjectPtr attrParticipantType {};
    /** @brief "self" */
    PyObjectPtr attrSelf {};
    /** @brief "aop" */
    PyObjectPtr attrAop {};
    /** @brief 复用的全局空元组 ()。 */
    PyObjectPtr emptyTuple {};
    /** @brief 复用的反转测试失败原因字符串。 */
    PyObjectPtr invertedReasonStr {};

    /**
     * @brief 校验全部驻留属性键均初始化成功。
     * @returns 全部非空返回 true。
     */
    [[nodiscard]] constexpr auto IsReady() const noexcept -> bool
    {
        return attrTestProfile != nullptr && attrExpectedKwargs != nullptr && attrGetExpectedArgs != nullptr
            && attrGetParticipants != nullptr && attrGetPartBase != nullptr && attrEventKey != nullptr && attrSourceObj != nullptr
            && attrTargetObj != nullptr && attrIsSim != nullptr && attrSimInfo != nullptr
            && attrTest != nullptr && attrRunTests != nullptr && attrSkipSafeTests != nullptr
            && attrSearchForTooltip != nullptr && attrInvertTest != nullptr && attrTooltip != nullptr
            && attrIcon != nullptr && attrInfluenceByActiveMood != nullptr && attrPrivCommodityFlags != nullptr
            && attrCommodityFlags != nullptr && attrFget != nullptr && attrShiftHeld != nullptr
            && attrContext != nullptr && attrDebug != nullptr && attrCheat != nullptr
            && attrBuildBuyTags != nullptr && attrNext != nullptr && attrContains != nullptr && attrPoints != nullptr && attrAffordance != nullptr
            && attrFormerlyScoredMotives != nullptr && attrActivelyScoredMotives != nullptr
            && attrTestEventCallbackMap != nullptr && attrEventType != nullptr && attrCustomKeys != nullptr
            && attrInst != nullptr && attrOwner != nullptr && attrParticipantType != nullptr && attrSelf != nullptr
            && attrAop != nullptr && emptyTuple != nullptr && invertedReasonStr != nullptr;
    }
};

/**
 * @brief 获取并惰性初始化 L3.0 评估核驻留属性表。
 * @returns EvalInternedAttrs 引用。
 */
[[nodiscard]] inline auto GetEvalAttrs() noexcept -> EvalInternedAttrs&
{
    static EvalInternedAttrs attrs {};
    if (attrs.attrTestProfile == nullptr)
    {
        attrs.attrTestProfile = PyUnicode_InternFromString("test_profile");
        attrs.attrExpectedKwargs = PyUnicode_InternFromString("expected_kwargs");
        attrs.attrGetExpectedArgs = PyUnicode_InternFromString("get_expected_args");
        attrs.attrGetParticipants = PyUnicode_InternFromString("get_participants");
        attrs.attrGetPartBase = PyUnicode_InternFromString("_get_participants_base");
        attrs.attrEventKey = PyUnicode_InternFromString("event_key");
        attrs.attrSourceObj = PyUnicode_InternFromString("_source_obj");
        attrs.attrTargetObj = PyUnicode_InternFromString("_target_obj");
        attrs.attrIsSim = PyUnicode_InternFromString("is_sim");
        attrs.attrSimInfo = PyUnicode_InternFromString("sim_info");
        attrs.attrTest = PyUnicode_InternFromString("test");
        attrs.attrRunTests = PyUnicode_InternFromString("run_tests");
        attrs.attrSkipSafeTests = PyUnicode_InternFromString("skip_safe_tests");
        attrs.attrSearchForTooltip = PyUnicode_InternFromString("search_for_tooltip");
        attrs.attrInvertTest = PyUnicode_InternFromString("invert_test");
        attrs.attrTooltip = PyUnicode_InternFromString("tooltip");
        attrs.attrIcon = PyUnicode_InternFromString("icon");
        attrs.attrInfluenceByActiveMood = PyUnicode_InternFromString("influence_by_active_mood");
        attrs.attrPrivCommodityFlags = PyUnicode_InternFromString("_commodity_flags");
        attrs.attrCommodityFlags = PyUnicode_InternFromString("commodity_flags");
        attrs.attrFget = PyUnicode_InternFromString("fget");
        attrs.attrShiftHeld = PyUnicode_InternFromString("shift_held");
        attrs.attrContext = PyUnicode_InternFromString("context");
        attrs.attrDebug = PyUnicode_InternFromString("debug");
        attrs.attrCheat = PyUnicode_InternFromString("cheat");
        attrs.attrBuildBuyTags = PyUnicode_InternFromString("build_buy_tags");
        attrs.attrNext = PyUnicode_InternFromString("__next__");
        attrs.attrContains = PyUnicode_InternFromString("__contains__");
        attrs.attrPoints = PyUnicode_InternFromString("points");
        attrs.attrAffordance = PyUnicode_InternFromString("affordance");
        attrs.attrFormerlyScoredMotives = PyUnicode_InternFromString("_formerly_scored_motives");
        attrs.attrActivelyScoredMotives = PyUnicode_InternFromString("_actively_scored_motives");
        attrs.attrTestEventCallbackMap = PyUnicode_InternFromString("_test_event_callback_map");
        attrs.attrEventType = PyUnicode_InternFromString("event_type");
        attrs.attrCustomKeys = PyUnicode_InternFromString("custom_keys");
        attrs.attrInst = PyUnicode_InternFromString("inst");
        attrs.attrOwner = PyUnicode_InternFromString("owner");
        attrs.attrParticipantType = PyUnicode_InternFromString("participant_type");
        attrs.attrSelf = PyUnicode_InternFromString("self");
        attrs.attrAop = PyUnicode_InternFromString("aop");
        attrs.emptyTuple = PyTuple_New(0);
        attrs.invertedReasonStr = PyUnicode_InternFromString("Tests passed, but result was inverted");
    }
    return attrs;
}

/**
 * @brief 将给定对象装箱为长度为 1 的元组 (item,)。
 * @param item 借用或待增引用的元素。
 * @returns 新元组（拥有引用），失败返回 nullptr。
 */
[[nodiscard]] inline auto MakeSingletonTuple(PyObjectPtr item) noexcept -> PyObjectPtr
{
    auto tup { PyRef::Adopt(PyTuple_New(1)) };
    if (!tup)
        return nullptr;
    PyIncRef(item);
    PyTuple_SetItem(tup.Get(), 0, item);
    return tup.Release();
}

/**
 * @brief 判断两个任意 Python 集合是否存在交集（优先遍历较小集合 + PySet_Contains，零临时集合分配）。
 * @param leftSet 集合 A。
 * @param rightSet 集合 B。
 * @returns 1=有交集，0=无交集，-1=异常。
 */
[[nodiscard]] inline auto SetsHaveIntersection(PyObjectPtr leftSet, PyObjectPtr rightSet) noexcept -> int
{
    if (leftSet == nullptr || rightSet == nullptr)
        return 0;

    if (IsAnySetObject(leftSet) && IsAnySetObject(rightSet))
    {
        const auto nLeft { PySet_Size(leftSet) };
        const auto nRight { PySet_Size(rightSet) };
        if (nLeft <= 0 || nRight <= 0)
            return 0;

        auto* smaller { nLeft <= nRight ? leftSet : rightSet };
        auto* larger { nLeft <= nRight ? rightSet : leftSet };

        // 精确 frozenset 在整个调用中被上层保活且不可变。避免每次交集检查创建迭代器。
        // 可变集合、含自定义迭代行为的子类继续使用普通迭代器。
        if (smaller->obType == &PyFrozenSet_Type)
        {
            PySsize pos {};
            PyHash hash {};
            PyObjectPtr item {};
            while (_PySet_NextEntry(smaller, &pos, &item, &hash) > 0)
            {
                const auto hit { PySet_Contains(larger, item) };
                if (hit != 0)
                    return hit;
            }
            return 0;
        }

        auto iterRef { PyRef::Adopt(PyObject_GetIter(smaller)) };
        if (!iterRef)
            return -1;

        while (true)
        {
            auto itemRef { PyRef::Adopt(PyIter_Next(iterRef.Get())) };
            if (!itemRef)
                return PyErr_Occurred() != nullptr ? -1 : 0;
            const auto hit { PySet_Contains(larger, itemRef.Get()) };
            if (hit != 0)
                return hit;
        }
    }

    // 兜底：任一侧非 set 时迭代一侧调用 PySequence_Contains
    auto iterRef { PyRef::Adopt(PyObject_GetIter(leftSet)) };
    if (!iterRef)
        return -1;
    while (true)
    {
        auto itemRef { PyRef::Adopt(PyIter_Next(iterRef.Get())) };
        if (!itemRef)
            return PyErr_Occurred() != nullptr ? -1 : 0;
        const auto hit { PySequence_Contains(rightSet, itemRef.Get()) };
        if (hit != 0)
            return hit;
    }
}

/**
 * @brief 判断 obj 是否与 target 指针相等或值相等（优先 1 指令指针比对）。
 * @param obj 待测对象。
 * @param target 目标常量对象。
 * @returns 1=相等，0=不等，-1=异常。
 */
[[nodiscard]] inline auto FastObjEquals(PyObjectPtr obj, PyObjectPtr target) noexcept -> int
{
    if (obj == target)
        return 1;
    if (obj == nullptr || target == nullptr)
        return 0;
    return PyObject_RichCompareBool(obj, target, pyEq);
}

/**
 * @brief 内联解析 DoubleObjectResolver 的高频参与者（Actor/Object/TargetSim/Listeners/RESOLVER/FROM_EVENT_DATA）。
 * @param resolverObj DoubleObjectResolver 实例。
 * @param participantType 参与者枚举值。
 * @param resolverParticipant RESOLVER_PARTICIPANT 常量。
 * @param fromEventData FROM_EVENT_DATA 常量。
 * @param sourceSet 源对象参与者集合。
 * @param targetSet 目标对象参与者集合。
 * @param outHandled 若命中快路径置 true。
 * @returns 命中时返回新引用结果（失败返回 nullptr 且设置异常）；未命中返回 nullptr 且 outHandled=false。
 */
[[nodiscard]] inline auto TryInlineDoubleObjectParticipants(
    PyObjectPtr resolverObj,
    PyObjectPtr participantType,
    PyObjectPtr resolverParticipant,
    PyObjectPtr fromEventData,
    PyObjectPtr sourceSet,
    PyObjectPtr targetSet,
    bool& outHandled
) noexcept -> PyObjectPtr
{
    outHandled = false;
    const auto& attrs { GetEvalAttrs() };

    const auto isRes { FastObjEquals(participantType, resolverParticipant) };
    if (isRes < 0)
    {
        outHandled = true;
        return nullptr;
    }
    if (isRes != 0)
    {
        outHandled = true;
        PyIncRef(resolverObj);
        return resolverObj;
    }

    const auto inSrc { PySet_Contains(sourceSet, participantType) };
    if (inSrc < 0)
    {
        if (PyErr_ExceptionMatches(PyExc_TypeError) != 0)
        {
            PyErr_Clear();
            outHandled = false;
            return nullptr;
        }
        outHandled = true;
        return nullptr;
    }
    if (inSrc != 0)
    {
        outHandled = true;
        auto srcRef { PyRef::Adopt(PyObject_GetAttr(resolverObj, attrs.attrSourceObj)) };
        if (!srcRef)
            return nullptr;
        auto isSimRef { PyRef::Adopt(PyObject_GetAttr(srcRef.Get(), attrs.attrIsSim)) };
        if (!isSimRef)
            return nullptr;
        const auto isSim { PyObject_IsTrue(isSimRef.Get()) };
        if (isSim < 0)
            return nullptr;
        if (isSim != 0)
        {
            auto siRef { PyRef::Adopt(PyObject_GetAttr(srcRef.Get(), attrs.attrSimInfo)) };
            if (!siRef)
                return nullptr;
            return MakeSingletonTuple(siRef.Get());
        }
        return MakeSingletonTuple(srcRef.Get());
    }

    const auto inTgt { PySet_Contains(targetSet, participantType) };
    if (inTgt < 0)
    {
        if (PyErr_ExceptionMatches(PyExc_TypeError) != 0)
        {
            PyErr_Clear();
            outHandled = false;
            return nullptr;
        }
        outHandled = true;
        return nullptr;
    }
    if (inTgt != 0)
    {
        outHandled = true;
        auto tgtRef { PyRef::Adopt(PyObject_GetAttr(resolverObj, attrs.attrTargetObj)) };
        if (!tgtRef)
            return nullptr;
        auto isSimRef { PyRef::Adopt(PyObject_GetAttr(tgtRef.Get(), attrs.attrIsSim)) };
        if (!isSimRef)
            return nullptr;
        const auto isSim { PyObject_IsTrue(isSimRef.Get()) };
        if (isSim < 0)
            return nullptr;
        if (isSim != 0)
        {
            auto siRef { PyRef::Adopt(PyObject_GetAttr(tgtRef.Get(), attrs.attrSimInfo)) };
            if (!siRef)
                return nullptr;
            return MakeSingletonTuple(siRef.Get());
        }
        return MakeSingletonTuple(tgtRef.Get());
    }

    const auto isFromEv { FastObjEquals(participantType, fromEventData) };
    if (isFromEv < 0)
    {
        outHandled = true;
        return nullptr;
    }
    if (isFromEv != 0)
    {
        outHandled = true;
        PyIncRef(attrs.emptyTuple);
        return attrs.emptyTuple;
    }

    return nullptr;
}

/**
 * @brief 通用轻量池化绑定方法模板，用于无 PyMethod_New 堆抖动地将 C 描述符绑定到 self 或 cls。
 */
struct EvalBoundMethodObject
{
    /** @brief CPython 标准对象头。 */
    PyObject obBase;
    /** @brief 所属描述符对象（持有引用）。 */
    PyObjectPtr descr;
    /** @brief 绑定的 self 或 cls 对象（持有引用）。 */
    PyObjectPtr boundTarget;
    /** @brief 真实执行回调：Execute(descr, boundTarget, args, kwargs) -> PyObjectPtr。 */
    RawPtr<auto(PyObjectPtr, PyObjectPtr, PyObjectPtr, PyObjectPtr) noexcept -> PyObjectPtr> execFn;
};

/** @brief 绑定方法空闲对象池容量。 */
inline constexpr std::size_t evalBoundPoolCap { 32 };

/** @brief 绑定方法静态空闲对象池（纯单线程 GIL 下访问）。 */
inline std::array<RawPtr<EvalBoundMethodObject>, evalBoundPoolCap> evalBoundPool {};

/** @brief 空闲池当前可用数量。 */
inline std::size_t evalBoundPoolCount {};

/** @brief EvalBoundMethod 循环 GC 遍历槽。 */
[[nodiscard]] auto EvalBoundMethodTraverse(
    PyObjectPtr selfObj,
    RawPtr<VisitProc> visit,
    RawPtr<void> arg
) noexcept -> int
{
    auto* self { reinterpret_cast<RawPtr<EvalBoundMethodObject>>(selfObj) };
    if (const auto r { PyVisit(self->descr, visit, arg) }; r != 0) return r;
    if (const auto r { PyVisit(self->boundTarget, visit, arg) }; r != 0) return r;
    return 0;
}

/** @brief EvalBoundMethod 循环 GC 清理槽。 */
[[nodiscard]] auto EvalBoundMethodClear(PyObjectPtr selfObj) noexcept -> int
{
    auto* self { reinterpret_cast<RawPtr<EvalBoundMethodObject>>(selfObj) };
    PyClear(self->descr);
    PyClear(self->boundTarget);
    self->execFn = nullptr;
    return 0;
}

/**
 * @brief EvalBoundMethod 析构回调：移出 GC 追踪后释放引用并归还对象池。
 * @param selfObj 绑定对象。
 */
auto EvalBoundMethodDealloc(PyObjectPtr selfObj) noexcept -> void
{
    auto* self { reinterpret_cast<RawPtr<EvalBoundMethodObject>>(selfObj) };
    PyObject_GC_UnTrack(selfObj);
    static_cast<void>(EvalBoundMethodClear(selfObj));

    if (evalBoundPoolCount < evalBoundPoolCap)
    {
        evalBoundPool[evalBoundPoolCount++] = self;
        return;
    }
    PyObject_GC_Del(selfObj);
}

/** @brief 暴露 __func__ 只读属性，返回底层描述符对象（兼容 Python 内省与覆写检测）。 */
[[nodiscard]] auto EvalBoundMethodGetFunc(PyObjectPtr selfObj, RawPtr<void>) noexcept -> PyObjectPtr
{
    auto* self { reinterpret_cast<RawPtr<EvalBoundMethodObject>>(selfObj) };
    if (self->descr == nullptr)
        return ReturnPyNone();
    PyIncRef(self->descr);
    return self->descr;
}

/** @brief 暴露 __self__ 只读属性，返回绑定的实例或类对象。 */
[[nodiscard]] auto EvalBoundMethodGetSelf(PyObjectPtr selfObj, RawPtr<void>) noexcept -> PyObjectPtr
{
    auto* self { reinterpret_cast<RawPtr<EvalBoundMethodObject>>(selfObj) };
    if (self->boundTarget == nullptr)
        return ReturnPyNone();
    PyIncRef(self->boundTarget);
    return self->boundTarget;
}

/** @brief EvalBoundMethod 属性定义表。 */
inline PyGetSetDef evalBoundMethodGetSet[] {
    { "__func__", &EvalBoundMethodGetFunc, nullptr, "Underlying native descriptor.", nullptr },
    { "__self__", &EvalBoundMethodGetSelf, nullptr, "Bound instance or class.", nullptr },
    { nullptr, nullptr, nullptr, nullptr, nullptr }
};

/**
 * @brief EvalBoundMethod tp_call 入口：直接分派至所属 C++ 函数指针。
 * @param selfObj 绑定对象。
 * @param args 位置参数元组。
 * @param kwargs 关键字参数字典。
 * @returns 执行结果。
 */
[[nodiscard]] auto EvalBoundMethodCall(PyObjectPtr selfObj, PyObjectPtr args, PyObjectPtr kwargs) noexcept -> PyObjectPtr
{
    auto* self { reinterpret_cast<RawPtr<EvalBoundMethodObject>>(selfObj) };
    if (self->execFn == nullptr || self->descr == nullptr || self->boundTarget == nullptr)
    {
        PyErr_SetString(PyExc_RuntimeError, "EvalBoundMethod has been cleared by GC.");
        return nullptr;
    }
    return self->execFn(self->descr, self->boundTarget, args, kwargs);
}

/** @brief 通用池化绑定方法 CPython 类型对象。 */
inline PyTypeObject EvalBoundMethodType {
    { { 1, nullptr }, 0 },
    "simturbo_native_x64.EvalBoundMethod",
    static_cast<PySsize>(sizeof(EvalBoundMethodObject)),
    0,
    EvalBoundMethodDealloc,
    nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, nullptr, nullptr, nullptr,
    EvalBoundMethodCall,
    nullptr, nullptr, nullptr, nullptr,
    tpFlagsDefaultGc,
    "Pooled zero-frame bound method for BBXY SimTurbo L3 evaluators.",
    EvalBoundMethodTraverse, EvalBoundMethodClear, nullptr,
    0, nullptr, nullptr, nullptr, nullptr, evalBoundMethodGetSet,
    nullptr, nullptr, nullptr, nullptr,
    0, nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, 0, nullptr
};

/**
 * @brief 从静态空闲池分配并初始化绑定方法对象。
 * @param descr 描述符指针。
 * @param boundTarget 绑定的 self 或 cls。
 * @param execFn 执行函数指针。
 * @returns 新绑定对象（拥有引用）。
 */
[[nodiscard]] inline auto AllocEvalBoundMethod(
    PyObjectPtr descr,
    PyObjectPtr boundTarget,
    RawPtr<auto(PyObjectPtr, PyObjectPtr, PyObjectPtr, PyObjectPtr) noexcept -> PyObjectPtr> execFn
) noexcept -> PyObjectPtr
{
    RawPtr<EvalBoundMethodObject> obj {};
    auto fromPool { false };
    if (evalBoundPoolCount > 0)
    {
        obj = evalBoundPool[--evalBoundPoolCount];
        obj->obBase.obRefcnt = 1;
        obj->obBase.obType = &EvalBoundMethodType;
        fromPool = true;
    }
    else
    {
        auto* raw { PyType_GenericAlloc(&EvalBoundMethodType, 0) };
        if (raw == nullptr)
            return nullptr;
        obj = reinterpret_cast<RawPtr<EvalBoundMethodObject>>(raw);
    }
    obj->descr = descr;
    PyIncRef(descr);
    obj->boundTarget = boundTarget;
    PyIncRef(boundTarget);
    obj->execFn = execFn;
    if (fromPool)
        PyObject_GC_Track(obj);
    return reinterpret_cast<PyObjectPtr>(obj);
}

/**
 * @brief 工具函数：在参数位置前前置 self 并直接转发给原版 Python 函数。
 * @param origFn 原版函数。
 * @param selfObj 绑定目标。
 * @param args 其余位置参数元组。
 * @param kwargs 关键字参数字典。
 * @returns 原版调用返回值。
 */
[[nodiscard]] inline auto ForwardWithSelf(
    PyObjectPtr origFn,
    PyObjectPtr selfObj,
    PyObjectPtr args,
    PyObjectPtr kwargs
) noexcept -> PyObjectPtr
{
    const auto nArgs { args != nullptr ? PyTuple_Size(args) : 0 };
    auto fullArgs { PyRef::Adopt(PyTuple_New(nArgs + 1)) };
    if (!fullArgs)
        return nullptr;
    PyIncRef(selfObj);
    PyTuple_SetItem(fullArgs.Get(), 0, selfObj);
    for (PySsize i {}; i < nArgs; ++i)
    {
        auto* it { PyTuple_GetItem(args, i) };
        PyIncRef(it);
        PyTuple_SetItem(fullArgs.Get(), i + 1, it);
    }
    return PyObject_Call(origFn, fullArgs.Get(), kwargs);
}

// ============================================================================
// 1. FastSharedParticipantsBase (Resolver._get_participants_base / get_particpants_shared)
// ============================================================================

/**
 * @brief Resolver._get_participants_base 零帧 C++ O(1) 守卫对象。
 */
struct FastSharedParticipantsObject
{
    /** @brief CPython 标准对象头。 */
    PyObject obBase;
    /** @brief RESOLVER_PARTICIPANT 常量。 */
    PyObjectPtr resolverParticipant;
    /** @brief 从字节码动态提取的共享 ParticipantType frozenset。 */
    PyObjectPtr sharedTypesSet;
    /** @brief 原版 get_particpants_shared 函数。 */
    PyObjectPtr origSharedFn;
    /** @brief 是否作为 staticmethod（直接绑定 get_particpants_shared）而非实例方法。 */
    bool isStaticMode;
};

/**
 * @brief 校验关键字字典全部键均为精确 Python str（无自定义 str 子类 __hash__/__eq__ 覆写）。
 */
[[nodiscard]] inline auto AreAllKwKeysExactStrings(PyObjectPtr kwargs, PyTypePtr strType) noexcept -> bool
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
 * @brief FastSharedParticipants 执行体（支持 selfObj == nullptr 时按 CPython 3.7 单遍语义从 kwargs 提取 'self'，杜绝两阶段拆包偏差）。
 */
[[nodiscard]] auto ExecSharedParticipants(
    PyObjectPtr descrObj,
    PyObjectPtr selfObj,
    PyObjectPtr args,
    PyObjectPtr kwargs
) noexcept -> PyObjectPtr
{
    auto* descr { reinterpret_cast<RawPtr<FastSharedParticipantsObject>>(descrObj) };
    if (descr->sharedTypesSet == nullptr || descr->origSharedFn == nullptr
        || (!descr->isStaticMode && descr->resolverParticipant == nullptr))
    {
        PyErr_SetString(PyExc_RuntimeError, "FastSharedParticipants has been cleared by GC.");
        return nullptr;
    }
    const auto& attrs { GetEvalAttrs() };
    const auto nArgs { PyTuple_Size(args) };
    const auto nKw { kwargs != nullptr ? PyDict_Size(kwargs) : PySsize { 0 } };
    auto* strType { attrs.attrSelf->obType };

    PyRef selfHold {};
    PyObjectPtr pt {};
    PyRef ptKwHold {};
    PyRef kwSnap {};
    PySsize nKwSnap {};
    if (nKw > 0)
    {
        kwSnap = PyRef::Adopt(PyDict_Copy(kwargs));
        if (!kwSnap)
            return nullptr;
        nKwSnap = PyDict_Size(kwSnap.Get());
    }
    if (!descr->isStaticMode)
    {
        // 严格对齐 EA Resolver._get_participants_base(self, participant_type, **kwargs) 单遍解析语义
        const auto hasPosPt { selfObj != nullptr && nArgs >= 1 };
        auto needSinglePass { nKwSnap > 0 && !AreAllKwKeysExactStrings(kwSnap.Get(), strType) };
        if (nKwSnap > 0 && !needSinglePass)
        {
            auto* rawSelf { PyDict_GetItemWithError(kwSnap.Get(), attrs.attrSelf) };
            if (rawSelf == nullptr && PyErr_Occurred() != nullptr)
                return nullptr;
            auto* kwPt { PyDict_GetItemWithError(kwSnap.Get(), attrs.attrParticipantType) };
            if (kwPt == nullptr && PyErr_Occurred() != nullptr)
                return nullptr;
            if ((rawSelf != nullptr && selfObj != nullptr) || (kwPt != nullptr && hasPosPt))
            {
                needSinglePass = true;
            }
            else
            {
                if (rawSelf != nullptr)
                {
                    selfHold = PyRef::Borrow(rawSelf);
                    selfObj = selfHold.Get();
                }
                if (kwPt != nullptr)
                {
                    ptKwHold = PyRef::Borrow(kwPt);
                    pt = ptKwHold.Get();
                }
            }
        }
        if (needSinglePass)
        {
            PyRef extraKw {};
            PySsize pos {};
            PyObjectPtr k {};
            PyObjectPtr v {};
            while (PyDict_Next(kwSnap.Get(), &pos, &k, &v) != 0)
            {
                if (k == nullptr || (k->obType != strType && PyType_IsSubtype(k->obType, strType) == 0))
                {
                    PyErr_SetString(PyExc_TypeError, "_get_participants_base() keywords must be strings");
                    return nullptr;
                }
                auto kRef { PyRef::Borrow(k) };
                auto vRef { PyRef::Borrow(v) };
                const auto eqSelf {
                    (kRef.Get() == attrs.attrSelf) ? 1 : PyObject_RichCompareBool(kRef.Get(), attrs.attrSelf, pyEq)
                };
                if (eqSelf < 0)
                    return nullptr;
                if (eqSelf != 0)
                {
                    if (selfObj != nullptr)
                    {
                        PyErr_SetString(PyExc_TypeError, "_get_participants_base() got multiple values for argument 'self'.");
                        return nullptr;
                    }
                    selfHold = std::move(vRef);
                    selfObj = selfHold.Get();
                    continue;
                }
                const auto eqPt {
                    (kRef.Get() == attrs.attrParticipantType) ? 1 : PyObject_RichCompareBool(kRef.Get(), attrs.attrParticipantType, pyEq)
                };
                if (eqPt < 0)
                    return nullptr;
                if (eqPt != 0)
                {
                    if (hasPosPt || ptKwHold)
                    {
                        PyErr_SetString(PyExc_TypeError, "_get_participants_base() got multiple values for argument 'participant_type'.");
                        return nullptr;
                    }
                    ptKwHold = std::move(vRef);
                    pt = ptKwHold.Get();
                    continue;
                }
                // 对齐 CPython 3.7 CO_VARKEYWORDS：额外键立即写入临时 kwdict，触发完整 __hash__ 与碰撞校验
                if (!extraKw)
                {
                    extraKw = PyRef::Adopt(PyDict_New());
                    if (!extraKw)
                        return nullptr;
                }
                if (PyDict_SetItem(extraKw.Get(), kRef.Get(), vRef.Get()) != 0)
                    return nullptr;
            }
        }
        if (selfObj == nullptr)
        {
            PyErr_SetString(PyExc_TypeError, "_get_participants_base() missing required argument 'self'.");
            return nullptr;
        }
        if (nArgs > 1)
        {
            PyErr_SetString(PyExc_TypeError, "_get_participants_base() takes 1 positional argument 'participant_type'.");
            return nullptr;
        }
        if (hasPosPt)
            pt = PyTuple_GetItem(args, 0);
        if (!hasPosPt && !ptKwHold)
        {
            PyErr_SetString(PyExc_TypeError, "_get_participants_base() missing required argument 'participant_type'.");
            return nullptr;
        }
    }
    else
    {
        // staticmethod get_particpants_shared(participant_type) 不接受额外 **kwargs 或非精确字符串键
        if (nArgs == 1 && nKwSnap == 0)
        {
            pt = PyTuple_GetItem(args, 0);
        }
        else if (nArgs == 0 && nKwSnap == 1 && AreAllKwKeysExactStrings(kwSnap.Get(), strType))
        {
            auto* kwPt { PyDict_GetItemWithError(kwSnap.Get(), attrs.attrParticipantType) };
            if (kwPt == nullptr)
            {
                if (PyErr_Occurred() != nullptr)
                    return nullptr;
                return PyObject_Call(descr->origSharedFn, args, kwSnap.Get());
            }
            ptKwHold = PyRef::Borrow(kwPt);
            pt = ptKwHold.Get();
        }
        else
        {
            return PyObject_Call(descr->origSharedFn, args, kwSnap ? kwSnap.Get() : kwargs);
        }
    }

    if (!descr->isStaticMode)
    {
        const auto isRes { FastObjEquals(pt, descr->resolverParticipant) };
        if (isRes < 0)
            return nullptr;
        if (isRes != 0)
        {
            PyIncRef(selfObj);
            return selfObj;
        }
    }

    const auto inShared { PySet_Contains(descr->sharedTypesSet, pt) };
    if (inShared < 0)
    {
        if (PyErr_ExceptionMatches(PyExc_TypeError) != 0)
        {
            // EA 原版使用 == 链式比对不求哈希，对不可哈希 participant_type 清错回退 origSharedFn
            PyErr_Clear();
            return PyObject_CallFunctionObjArgs(descr->origSharedFn, pt, nullptr);
        }
        return nullptr;
    }
    if (inShared == 0)
        return ReturnPyNone();

    return PyObject_CallFunctionObjArgs(descr->origSharedFn, pt, nullptr);
}

/** @brief FastSharedParticipants 循环 GC 遍历槽。 */
[[nodiscard]] auto FastSharedParticipantsTraverse(
    PyObjectPtr selfObj,
    RawPtr<VisitProc> visit,
    RawPtr<void> arg
) noexcept -> int
{
    auto* self { reinterpret_cast<RawPtr<FastSharedParticipantsObject>>(selfObj) };
    if (const auto r { PyVisit(self->resolverParticipant, visit, arg) }; r != 0) return r;
    if (const auto r { PyVisit(self->sharedTypesSet, visit, arg) }; r != 0) return r;
    if (const auto r { PyVisit(self->origSharedFn, visit, arg) }; r != 0) return r;
    return 0;
}

/** @brief FastSharedParticipants 循环 GC 清理槽。 */
[[nodiscard]] auto FastSharedParticipantsClear(PyObjectPtr selfObj) noexcept -> int
{
    auto* self { reinterpret_cast<RawPtr<FastSharedParticipantsObject>>(selfObj) };
    PyClear(self->resolverParticipant);
    PyClear(self->sharedTypesSet);
    PyClear(self->origSharedFn);
    return 0;
}

/** @brief FastSharedParticipants 析构（遵循循环 GC 销毁顺序）。 */
auto FastSharedParticipantsDealloc(PyObjectPtr selfObj) noexcept -> void
{
    PyObject_GC_UnTrack(selfObj);
    static_cast<void>(FastSharedParticipantsClear(selfObj));
    PyObject_GC_Del(selfObj);
}

/** @brief FastSharedParticipants 描述符绑定。 */
[[nodiscard]] auto FastSharedParticipantsDescrGet(PyObjectPtr selfObj, PyObjectPtr inst, PyObjectPtr) noexcept -> PyObjectPtr
{
    auto* self { reinterpret_cast<RawPtr<FastSharedParticipantsObject>>(selfObj) };
    if (self->isStaticMode || inst == nullptr || inst == PyNone())
    {
        PyIncRef(selfObj);
        return selfObj;
    }
    return AllocEvalBoundMethod(selfObj, inst, ExecSharedParticipants);
}

/** @brief FastSharedParticipants 直接调用（未绑定含 self= 关键字或 staticmethod 模式）。 */
[[nodiscard]] auto FastSharedParticipantsCall(PyObjectPtr selfObj, PyObjectPtr args, PyObjectPtr kwargs) noexcept -> PyObjectPtr
{
    auto* self { reinterpret_cast<RawPtr<FastSharedParticipantsObject>>(selfObj) };
    if (self->isStaticMode)
        return ExecSharedParticipants(selfObj, PyNone(), args, kwargs);
    const auto nArgs { PyTuple_Size(args) };
    if (nArgs < 1)
        return ExecSharedParticipants(selfObj, nullptr, args, kwargs);
    auto* boundSelf { PyTuple_GetItem(args, 0) };
    auto subArgs { PyRef::Adopt(PyTuple_New(nArgs - 1)) };
    if (!subArgs)
        return nullptr;
    for (PySsize i { 1 }; i < nArgs; ++i)
    {
        auto* it { PyTuple_GetItem(args, i) };
        PyIncRef(it);
        PyTuple_SetItem(subArgs.Get(), i - 1, it);
    }
    return ExecSharedParticipants(selfObj, boundSelf, subArgs.Get(), kwargs);
}

/** @brief FastSharedParticipants CPython 类型对象。 */
inline PyTypeObject FastSharedParticipantsType {
    { { 1, nullptr }, 0 },
    "simturbo_native_x64.FastSharedParticipants",
    static_cast<PySsize>(sizeof(FastSharedParticipantsObject)),
    0,
    FastSharedParticipantsDealloc,
    nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, nullptr, nullptr, nullptr,
    FastSharedParticipantsCall,
    nullptr, nullptr, nullptr, nullptr,
    tpFlagsDefaultGc,
    "O(1) native guard for Resolver._get_participants_base / get_particpants_shared.",
    FastSharedParticipantsTraverse, FastSharedParticipantsClear, nullptr,
    0, nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, nullptr,
    FastSharedParticipantsDescrGet, nullptr,
    0, nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, 0, nullptr
};

// ============================================================================
// 2. FastDoubleObjectGetParticipants (DoubleObjectResolver.get_participants)
// ============================================================================

/**
 * @brief DoubleObjectResolver.get_participants 原生零帧加速描述符。
 */
struct FastDoubleObjGetPartObject
{
    /** @brief CPython 标准对象头。 */
    PyObject obBase;
    /** @brief RESOLVER_PARTICIPANT 常量。 */
    PyObjectPtr resolverParticipant;
    /** @brief FROM_EVENT_DATA 常量。 */
    PyObjectPtr fromEventData;
    /** @brief 源对象参与者集合 {Actor, PickedObject, CarriedObject, LiveDragActor}。 */
    PyObjectPtr sourceSet;
    /** @brief 目标对象参与者集合 {Listeners, Object, TargetSim, LiveDragTarget}。 */
    PyObjectPtr targetSet;
    /** @brief 原版 DoubleObjectResolver.get_participants 函数。 */
    PyObjectPtr origFn;
};

/**
 * @brief 零分配校验 selfObj 的 _get_participants_base 仍为本模组原生 FastSharedParticipants（未被子类/外部 Mod 热补丁、实例遮蔽或自定义 __getattribute__ 劫持）。
 * @returns 1=标准安全可跳过 _get_participants_base，0=存在自定义覆盖需走原版，-1=异常。
 */
[[nodiscard]] inline auto HasStockSharedParticipantsBase(
    PyObjectPtr selfObj,
    const EvalInternedAttrs& attrs
) noexcept -> int
{
    if (selfObj == nullptr || !HasStandardObjectGetattro(selfObj->obType))
        return 0;
    auto* baseDescr { _PyType_Lookup(selfObj->obType, attrs.attrGetPartBase) };
    if (baseDescr == nullptr || baseDescr->obType != &FastSharedParticipantsType)
        return 0;
    auto* dictPtr { _PyObject_GetDictPtr(selfObj) };
    if (dictPtr != nullptr && *dictPtr != nullptr)
    {
        auto* baseInst { PyDict_GetItemWithError(*dictPtr, attrs.attrGetPartBase) };
        if (baseInst == nullptr && PyErr_Occurred() != nullptr)
            return -1;
        if (baseInst != nullptr)
            return 0;
    }
    return 1;
}

/** @brief FastDoubleObjGetPart 执行体。 */
[[nodiscard]] auto ExecDoubleObjGetPart(
    PyObjectPtr descrObj,
    PyObjectPtr selfObj,
    PyObjectPtr args,
    PyObjectPtr kwargs
) noexcept -> PyObjectPtr
{
    auto* descr { reinterpret_cast<RawPtr<FastDoubleObjGetPartObject>>(descrObj) };
    if (descr->origFn == nullptr || descr->sourceSet == nullptr || descr->targetSet == nullptr)
    {
        PyErr_SetString(PyExc_RuntimeError, "FastDoubleObjectGetParticipants has been cleared by GC.");
        return nullptr;
    }
    const auto& attrs { GetEvalAttrs() };
    const auto nArgs { PyTuple_Size(args) };
    const auto nKw { kwargs != nullptr ? PyDict_Size(kwargs) : PySsize { 0 } };
    PyRef kwSnap {};
    if (nArgs == 1)
    {
        // 先独立快照再检精确 str 键与冲突（非精确 str 透传原函数触发标准 CALL_FUNCTION_EX 逻辑），免疫 GC 竞态与回调篡改
        if (nKw > 0)
        {
            kwSnap = PyRef::Adopt(PyDict_Copy(kwargs));
            if (!kwSnap)
                return nullptr;
            if (PyDict_Size(kwSnap.Get()) > 0)
            {
                if (!AreAllKwKeysExactStrings(kwSnap.Get(), attrs.attrSelf->obType))
                    return ForwardWithSelf(descr->origFn, selfObj, args, kwSnap.Get());
                auto* dupSelf { PyDict_GetItemWithError(kwSnap.Get(), attrs.attrSelf) };
                if (dupSelf == nullptr && PyErr_Occurred() != nullptr)
                    return nullptr;
                if (dupSelf != nullptr)
                    return ForwardWithSelf(descr->origFn, selfObj, args, kwSnap.Get());
                auto* dupPt { PyDict_GetItemWithError(kwSnap.Get(), attrs.attrParticipantType) };
                if (dupPt == nullptr && PyErr_Occurred() != nullptr)
                    return nullptr;
                if (dupPt != nullptr)
                    return ForwardWithSelf(descr->origFn, selfObj, args, kwSnap.Get());
            }
        }
        const auto stockBase { HasStockSharedParticipantsBase(selfObj, attrs) };
        if (stockBase < 0)
            return nullptr;
        if (stockBase != 0)
        {
            auto* pt { PyTuple_GetItem(args, 0) };
            auto handled { false };
            auto* fastRes { TryInlineDoubleObjectParticipants(
                selfObj, pt, descr->resolverParticipant, descr->fromEventData, descr->sourceSet, descr->targetSet, handled
            ) };
            if (handled)
                return fastRes;
        }
    }
    return ForwardWithSelf(descr->origFn, selfObj, args, kwSnap ? kwSnap.Get() : kwargs);
}

/** @brief FastDoubleObjGetPart 循环 GC 遍历槽。 */
[[nodiscard]] auto FastDoubleObjGetPartTraverse(
    PyObjectPtr selfObj,
    RawPtr<VisitProc> visit,
    RawPtr<void> arg
) noexcept -> int
{
    auto* self { reinterpret_cast<RawPtr<FastDoubleObjGetPartObject>>(selfObj) };
    if (const auto r { PyVisit(self->resolverParticipant, visit, arg) }; r != 0) return r;
    if (const auto r { PyVisit(self->fromEventData, visit, arg) }; r != 0) return r;
    if (const auto r { PyVisit(self->sourceSet, visit, arg) }; r != 0) return r;
    if (const auto r { PyVisit(self->targetSet, visit, arg) }; r != 0) return r;
    if (const auto r { PyVisit(self->origFn, visit, arg) }; r != 0) return r;
    return 0;
}

/** @brief FastDoubleObjGetPart 循环 GC 清理槽。 */
[[nodiscard]] auto FastDoubleObjGetPartClear(PyObjectPtr selfObj) noexcept -> int
{
    auto* self { reinterpret_cast<RawPtr<FastDoubleObjGetPartObject>>(selfObj) };
    PyClear(self->resolverParticipant);
    PyClear(self->fromEventData);
    PyClear(self->sourceSet);
    PyClear(self->targetSet);
    PyClear(self->origFn);
    return 0;
}

/** @brief FastDoubleObjGetPart 析构（遵循循环 GC 销毁顺序）。 */
auto FastDoubleObjGetPartDealloc(PyObjectPtr selfObj) noexcept -> void
{
    PyObject_GC_UnTrack(selfObj);
    static_cast<void>(FastDoubleObjGetPartClear(selfObj));
    PyObject_GC_Del(selfObj);
}

/** @brief FastDoubleObjGetPart 描述符绑定。 */
[[nodiscard]] auto FastDoubleObjGetPartDescrGet(PyObjectPtr selfObj, PyObjectPtr inst, PyObjectPtr) noexcept -> PyObjectPtr
{
    if (inst == nullptr || inst == PyNone())
    {
        PyIncRef(selfObj);
        return selfObj;
    }
    return AllocEvalBoundMethod(selfObj, inst, ExecDoubleObjGetPart);
}

/** @brief FastDoubleObjGetPart 非绑定调用。 */
[[nodiscard]] auto FastDoubleObjGetPartCall(PyObjectPtr selfObj, PyObjectPtr args, PyObjectPtr kwargs) noexcept -> PyObjectPtr
{
    const auto nArgs { PyTuple_Size(args) };
    if (nArgs < 2)
    {
        auto* self { reinterpret_cast<RawPtr<FastDoubleObjGetPartObject>>(selfObj) };
        if (self->origFn == nullptr)
        {
            PyErr_SetString(PyExc_RuntimeError, "FastDoubleObjectGetParticipants has been cleared by GC.");
            return nullptr;
        }
        return PyObject_Call(self->origFn, args, kwargs);
    }
    auto* inst { PyTuple_GetItem(args, 0) };
    auto subArgs { PyRef::Adopt(PyTuple_New(nArgs - 1)) };
    if (!subArgs)
        return nullptr;
    for (PySsize i { 1 }; i < nArgs; ++i)
    {
        auto* it { PyTuple_GetItem(args, i) };
        PyIncRef(it);
        PyTuple_SetItem(subArgs.Get(), i - 1, it);
    }
    return ExecDoubleObjGetPart(selfObj, inst, subArgs.Get(), kwargs);
}

/** @brief FastDoubleObjGetPart CPython 类型对象。 */
inline PyTypeObject FastDoubleObjGetPartType {
    { { 1, nullptr }, 0 },
    "simturbo_native_x64.FastDoubleObjectGetParticipants",
    static_cast<PySsize>(sizeof(FastDoubleObjGetPartObject)),
    0,
    FastDoubleObjGetPartDealloc,
    nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, nullptr, nullptr, nullptr,
    FastDoubleObjGetPartCall,
    nullptr, nullptr, nullptr, nullptr,
    tpFlagsDefaultGc,
    "Zero-frame native DoubleObjectResolver.get_participants evaluator.",
    FastDoubleObjGetPartTraverse, FastDoubleObjGetPartClear, nullptr,
    0, nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, nullptr,
    FastDoubleObjGetPartDescrGet, nullptr,
    0, nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, 0, nullptr
};

// ============================================================================
// 3. FastResolverCall (Resolver.__call__)
// ============================================================================

/**
 * @brief Resolver.__call__ 原生零帧测试分发器（内置 DoubleObjectResolver 四帧合一内联直通）。
 */
struct FastResolverCallObject
{
    /** @brief CPython 标准对象头。 */
    PyObject obBase;
    /** @brief event_testing.resolver 模块字典（O(1) 检测 test_profile）。 */
    PyObjectPtr resolverModDict;
    /** @brief SINGLE_TYPES 集合。 */
    PyObjectPtr singleTypesSet;
    /** @brief 原版 Resolver.__call__（供开启 test_profile 时无缝回退）。 */
    PyObjectPtr origCallFn;
    /** @brief DoubleObjectResolver 精确类型对象（可为 nullptr）。 */
    PyObjectPtr doubleObjResolverCls;
    /** @brief RESOLVER_PARTICIPANT 常量。 */
    PyObjectPtr resolverParticipant;
    /** @brief FROM_EVENT_DATA 常量。 */
    PyObjectPtr fromEventData;
    /** @brief 源对象参与者集合。 */
    PyObjectPtr sourceSet;
    /** @brief 目标对象参与者集合。 */
    PyObjectPtr targetSet;
};

/**
 * @brief 零分配校验当前 DoubleObjectResolver 实例是否安全可内联（无自定义 __getattribute__、无实例遮蔽且类槽仍为本模组原生描述符）。
 * @returns 1=可安全内联，0=存在热补丁或实例遮蔽需走常规查找，-1=异常。
 */
[[nodiscard]] inline auto CanInlineDoubleObjectResolver(
    PyObjectPtr selfObj,
    RawPtr<const FastResolverCallObject> descr,
    const EvalInternedAttrs& attrs
) noexcept -> int
{
    if (descr->doubleObjResolverCls == nullptr
        || reinterpret_cast<PyObjectPtr>(selfObj->obType) != descr->doubleObjResolverCls
        || descr->sourceSet == nullptr
        || descr->targetSet == nullptr)
    {
        return 0;
    }
    const auto stockBase { HasStockSharedParticipantsBase(selfObj, attrs) };
    if (stockBase <= 0)
        return stockBase;
    auto* gpDescr { _PyType_Lookup(selfObj->obType, attrs.attrGetParticipants) };
    if (gpDescr == nullptr || gpDescr->obType != &FastDoubleObjGetPartType)
        return 0;
    auto* dictPtr { _PyObject_GetDictPtr(selfObj) };
    if (dictPtr != nullptr && *dictPtr != nullptr)
    {
        auto* gpInst { PyDict_GetItemWithError(*dictPtr, attrs.attrGetParticipants) };
        if (gpInst == nullptr && PyErr_Occurred() != nullptr)
            return -1;
        if (gpInst != nullptr)
            return 0;
    }
    return 1;
}

/** @brief FastResolverCall 核心执行体。 */
[[nodiscard]] auto ExecResolverCall(
    PyObjectPtr descrObj,
    PyObjectPtr selfObj,
    PyObjectPtr args,
    PyObjectPtr kwargs
) noexcept -> PyObjectPtr
{
    auto* descr { reinterpret_cast<RawPtr<FastResolverCallObject>>(descrObj) };
    if (descr->resolverModDict == nullptr || descr->singleTypesSet == nullptr || descr->origCallFn == nullptr)
    {
        PyErr_SetString(PyExc_RuntimeError, "FastResolverCall has been cleared by GC.");
        return nullptr;
    }
    const auto& attrs { GetEvalAttrs() };

    if (PyTuple_Size(args) != 1 || (kwargs != nullptr && PyDict_Size(kwargs) != 0))
        return ForwardWithSelf(descr->origCallFn, selfObj, args, kwargs);

    // 若开启 EA test_profile 性能剖析，直接无损回退原版记录逻辑
    auto* profVal { PyDict_GetItemWithError(descr->resolverModDict, attrs.attrTestProfile) };
    if (profVal == nullptr && PyErr_Occurred() != nullptr)
        return nullptr;
    if (profVal != nullptr && profVal != PyNone())
        return ForwardWithSelf(descr->origCallFn, selfObj, args, kwargs);

    auto* testObj { PyTuple_GetItem(args, 0) };

    // 1. 纯 C 零回调读取静态 test.expected_kwargs（覆盖 EA BaseTest 类属性 None 及实例 __slots__/__dict__ 缓存元组），
    //    遇 @property / 自定义描述符 / 覆写 __getattribute__ 时 0 预读直接回退 origCallFn，杜绝双重求值
    PyRef expectedRef {};
    if (!TryPeekStaticInstanceAttr(testObj, attrs.attrExpectedKwargs, expectedRef, false))
    {
        if (PyErr_Occurred() != nullptr)
            return nullptr;
        return ForwardWithSelf(descr->origCallFn, selfObj, args, kwargs);
    }

    if (expectedRef.Get() == PyNone())
    {
        auto getExpFn { PyRef::Adopt(PyObject_GetAttr(testObj, attrs.attrGetExpectedArgs)) };
        if (!getExpFn)
            return nullptr;
        auto expArgs { PyRef::Adopt(PyObject_Call(getExpFn.Get(), attrs.emptyTuple, nullptr)) };
        if (!expArgs)
            return nullptr;

        const auto truth { PyObject_IsTrue(expArgs.Get()) };
        if (truth < 0)
            return nullptr;

        PyRef newExpected {};
        if (truth != 0)
        {
            if (expArgs.Get()->obType == &PyDict_Type)
            {
                // 拷贝私有字典快照并先用 PyList_New(0)+PyList_Append 聚合全部 2-tuple，再一次性构造并填满 newExpected，
                // 彻底消除 <NULL> 元组槽位跨越 PyTuple_New(2) GC 分配窗口的风险
                auto expSnap { PyRef::Adopt(PyDict_Copy(expArgs.Get())) };
                if (!expSnap)
                    return nullptr;
                auto pairList { PyRef::Adopt(PyList_New(0)) };
                if (!pairList)
                    return nullptr;
                PySsize pos {};
                PyObjectPtr k {};
                PyObjectPtr v {};
                while (PyDict_Next(expSnap.Get(), &pos, &k, &v) != 0)
                {
                    auto kHold { PyRef::Borrow(k) };
                    auto vHold { PyRef::Borrow(v) };
                    auto pairRef { PyRef::Adopt(PyTuple_New(2)) };
                    if (!pairRef)
                        return nullptr;
                    PyTuple_SetItem(pairRef.Get(), 0, kHold.Release());
                    PyTuple_SetItem(pairRef.Get(), 1, vHold.Release());
                    if (PyList_Append(pairList.Get(), pairRef.Get()) != 0)
                        return nullptr;
                }
                const auto pairCount { PyList_Size(pairList.Get()) };
                newExpected = PyRef::Adopt(PyTuple_New(pairCount));
                if (!newExpected)
                    return nullptr;
                for (PySsize idx {}; idx < pairCount; ++idx)
                {
                    auto* pItem { PyList_GetItem(pairList.Get(), idx) };
                    PyIncRef(pItem);
                    PyTuple_SetItem(newExpected.Get(), idx, pItem);
                }
            }
            else
            {
                auto itemsObj { PyRef::Adopt(PyObject_CallMethod(expArgs.Get(), "items", nullptr)) };
                if (!itemsObj)
                    return nullptr;
                newExpected = PyRef::Adopt(PyObject_CallFunctionObjArgs(reinterpret_cast<PyObjectPtr>(&PyTuple_Type), itemsObj.Get(), nullptr));
                if (!newExpected)
                    return nullptr;
            }
        }
        else
        {
            newExpected = PyRef::Borrow(attrs.emptyTuple);
        }

        if (PyObject_SetAttr(testObj, attrs.attrExpectedKwargs, newExpected.Get()) != 0)
            return nullptr;
        expectedRef = std::move(newExpected);
    }

    // 2. 零参数快路径（无需创建 resolved_args 字典）
    if (expectedRef.Get()->obType == &PyTuple_Type)
    {
        const auto nKw { PyTuple_Size(expectedRef.Get()) };
        if (nKw == 0)
            return PyObject_Call(testObj, attrs.emptyTuple, nullptr);

        // 进入主循环前 O(nKw) 纯 C 类型预检：若有任意非精确 2-tuple 项立即整体回退 origCallFn，杜绝前序 get_participants 重复执行
        for (PySsize pre {}; pre < nKw; ++pre)
        {
            auto* pairObj { PyTuple_GetItem(expectedRef.Get(), pre) };
            if (pairObj == nullptr || pairObj->obType != &PyTuple_Type || PyTuple_Size(pairObj) != 2)
                return ForwardWithSelf(descr->origCallFn, selfObj, args, kwargs);
        }

        auto resolvedArgs { PyRef::Adopt(PyDict_New()) };
        if (!resolvedArgs)
            return nullptr;

        for (PySsize i {}; i < nKw; ++i)
        {
            auto* pairObj { PyTuple_GetItem(expectedRef.Get(), i) };
            if (pairObj == nullptr || pairObj->obType != &PyTuple_Type || PyTuple_Size(pairObj) != 2)
                return ForwardWithSelf(descr->origCallFn, selfObj, args, kwargs);

            auto* eventKey { PyTuple_GetItem(pairObj, 0) };
            auto* participantType { PyTuple_GetItem(pairObj, 1) };

            // 严格对齐 EA Resolver.__call__ 字节码顺序：先检 participant_type in SINGLE_TYPES，再调 get_participants
            const auto isSingle { PySet_Contains(descr->singleTypesSet, participantType) };
            if (isSingle < 0)
                return nullptr;

            // 每次内联前零分配重检（免疫 SINGLE_TYPES.__hash__/__eq__ 及上一项 is_sim/sim_info/回调期间热补丁或实例遮蔽）
            auto isExactDoubleObj { false };
            if (descr->doubleObjResolverCls != nullptr
                && reinterpret_cast<PyObjectPtr>(selfObj->obType) == descr->doubleObjResolverCls)
            {
                const auto inlineCheck { CanInlineDoubleObjectResolver(selfObj, descr, attrs) };
                if (inlineCheck < 0)
                    return nullptr;
                isExactDoubleObj = (inlineCheck != 0);
            }

            PyRef valRef {};
            auto handledInline { false };
            if (isExactDoubleObj)
            {
                valRef = PyRef::Adopt(TryInlineDoubleObjectParticipants(
                    selfObj,
                    participantType,
                    descr->resolverParticipant,
                    descr->fromEventData,
                    descr->sourceSet,
                    descr->targetSet,
                    handledInline
                ));
                if (handledInline && !valRef)
                    return nullptr;
            }

            if (!handledInline)
            {
                auto getPartMethod { PyRef::Adopt(PyObject_GetAttr(selfObj, attrs.attrGetParticipants)) };
                if (!getPartMethod)
                    return nullptr;
                auto callArgs { PyRef::Adopt(MakeSingletonTuple(participantType)) };
                auto callKw { PyRef::Adopt(PyDict_New()) };
                if (!callArgs || !callKw)
                    return nullptr;
                if (PyDict_SetItem(callKw.Get(), attrs.attrEventKey, eventKey) != 0)
                    return nullptr;
                valRef = PyRef::Adopt(PyObject_Call(getPartMethod.Get(), callArgs.Get(), callKw.Get()));
                if (!valRef)
                    return nullptr;
            }

            if (isSingle != 0)
            {
                // 保活解包后的借用指针，防止后续 PyDict_SetItem 键哈希/比较回调修改原 list 引发 UAF
                auto unwrappedHold { PyRef::Borrow(PyNone()) };
                auto* vPtr { valRef.Get() };
                if (vPtr->obType == &PyTuple_Type)
                {
                    if (PyTuple_Size(vPtr) > 0)
                    {
                        auto* item { PyTuple_GetItem(vPtr, 0) };
                        if (item == nullptr)
                            return nullptr;
                        unwrappedHold = PyRef::Borrow(item);
                    }
                }
                else if (vPtr->obType == &PyList_Type)
                {
                    if (PyList_Size(vPtr) > 0)
                    {
                        auto* item { PyList_GetItem(vPtr, 0) };
                        if (item == nullptr)
                            return nullptr;
                        unwrappedHold = PyRef::Borrow(item);
                    }
                }
                else
                {
                    const auto vTruth { PyObject_IsTrue(vPtr) };
                    if (vTruth < 0)
                        return nullptr;
                    if (vTruth != 0)
                    {
                        auto zeroIdx { PyRef::Adopt(PyLong_FromLongLong(0)) };
                        if (!zeroIdx)
                            return nullptr;
                        // 严格对齐 EA 字节码 BINARY_SUBSCR（PyObject_GetItem）：不可下标对象抛 TypeError 且仅查找类型级 __getitem__
                        auto subRef { PyRef::Adopt(PyObject_GetItem(vPtr, zeroIdx.Get())) };
                        if (!subRef)
                            return nullptr;
                        if (PyDict_SetItem(resolvedArgs.Get(), eventKey, subRef.Get()) != 0)
                            return nullptr;
                        continue;
                    }
                }
                if (PyDict_SetItem(resolvedArgs.Get(), eventKey, unwrappedHold.Get()) != 0)
                    return nullptr;
            }
            else
            {
                if (PyDict_SetItem(resolvedArgs.Get(), eventKey, valRef.Get()) != 0)
                    return nullptr;
            }
        }

        return PyObject_Call(testObj, attrs.emptyTuple, resolvedArgs.Get());
    }

    return ForwardWithSelf(descr->origCallFn, selfObj, args, kwargs);
}

/** @brief FastResolverCall 循环 GC 遍历槽。 */
[[nodiscard]] auto FastResolverCallTraverse(
    PyObjectPtr selfObj,
    RawPtr<VisitProc> visit,
    RawPtr<void> arg
) noexcept -> int
{
    auto* self { reinterpret_cast<RawPtr<FastResolverCallObject>>(selfObj) };
    if (const auto r { PyVisit(self->resolverModDict, visit, arg) }; r != 0) return r;
    if (const auto r { PyVisit(self->singleTypesSet, visit, arg) }; r != 0) return r;
    if (const auto r { PyVisit(self->origCallFn, visit, arg) }; r != 0) return r;
    if (const auto r { PyVisit(self->doubleObjResolverCls, visit, arg) }; r != 0) return r;
    if (const auto r { PyVisit(self->resolverParticipant, visit, arg) }; r != 0) return r;
    if (const auto r { PyVisit(self->fromEventData, visit, arg) }; r != 0) return r;
    if (const auto r { PyVisit(self->sourceSet, visit, arg) }; r != 0) return r;
    if (const auto r { PyVisit(self->targetSet, visit, arg) }; r != 0) return r;
    return 0;
}

/** @brief FastResolverCall 循环 GC 清理槽。 */
[[nodiscard]] auto FastResolverCallClear(PyObjectPtr selfObj) noexcept -> int
{
    auto* self { reinterpret_cast<RawPtr<FastResolverCallObject>>(selfObj) };
    PyClear(self->resolverModDict);
    PyClear(self->singleTypesSet);
    PyClear(self->origCallFn);
    PyClear(self->doubleObjResolverCls);
    PyClear(self->resolverParticipant);
    PyClear(self->fromEventData);
    PyClear(self->sourceSet);
    PyClear(self->targetSet);
    return 0;
}

/** @brief FastResolverCall 析构（遵循循环 GC 销毁顺序）。 */
auto FastResolverCallDealloc(PyObjectPtr selfObj) noexcept -> void
{
    PyObject_GC_UnTrack(selfObj);
    static_cast<void>(FastResolverCallClear(selfObj));
    PyObject_GC_Del(selfObj);
}

/** @brief FastResolverCall 描述符绑定。 */
[[nodiscard]] auto FastResolverCallDescrGet(PyObjectPtr selfObj, PyObjectPtr inst, PyObjectPtr) noexcept -> PyObjectPtr
{
    if (inst == nullptr || inst == PyNone())
    {
        PyIncRef(selfObj);
        return selfObj;
    }
    return AllocEvalBoundMethod(selfObj, inst, ExecResolverCall);
}

/** @brief FastResolverCall 非绑定调用（如 Resolver.__call__(resolver, test)）。 */
[[nodiscard]] auto FastResolverCallDirect(PyObjectPtr selfObj, PyObjectPtr args, PyObjectPtr kwargs) noexcept -> PyObjectPtr
{
    const auto nArgs { PyTuple_Size(args) };
    if (nArgs != 2 || (kwargs != nullptr && PyDict_Size(kwargs) != 0))
    {
        auto* self { reinterpret_cast<RawPtr<FastResolverCallObject>>(selfObj) };
        if (self->origCallFn == nullptr)
        {
            PyErr_SetString(PyExc_RuntimeError, "FastResolverCall has been cleared by GC.");
            return nullptr;
        }
        return PyObject_Call(self->origCallFn, args, kwargs);
    }
    auto* inst { PyTuple_GetItem(args, 0) };
    auto subArgs { PyRef::Adopt(MakeSingletonTuple(PyTuple_GetItem(args, 1))) };
    if (!subArgs)
        return nullptr;
    return ExecResolverCall(selfObj, inst, subArgs.Get(), nullptr);
}

/** @brief FastResolverCall CPython 类型对象。 */
inline PyTypeObject FastResolverCallType {
    { { 1, nullptr }, 0 },
    "simturbo_native_x64.FastResolverCall",
    static_cast<PySsize>(sizeof(FastResolverCallObject)),
    0,
    FastResolverCallDealloc,
    nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, nullptr, nullptr, nullptr,
    FastResolverCallDirect,
    nullptr, nullptr, nullptr, nullptr,
    tpFlagsDefaultGc,
    "Zero-frame native Resolver.__call__ with inline DoubleObjectResolver dispatch.",
    FastResolverCallTraverse, FastResolverCallClear, nullptr,
    0, nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, nullptr,
    FastResolverCallDescrGet, nullptr,
    0, nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, 0, nullptr
};

// ============================================================================
// 4. FastTestSetNew (TestSetInstance.__new__)
// ============================================================================

/**
 * @brief TestSetInstance.__new__ 零帧 C++ 短路评估器。
 */
struct FastTestSetNewObject
{
    /** @brief CPython 标准对象头。 */
    PyObject obBase;
    /** @brief TestResult 类对象。 */
    PyObjectPtr testResultCls;
    /** @brief TestResult.TRUE 单例。 */
    PyObjectPtr testResultTrue;
    /** @brief 原版 __new__（供异常签名兜底）。 */
    PyObjectPtr origNewFn;
};

/** @brief FastTestSetNew 循环 GC 遍历槽。 */
[[nodiscard]] auto FastTestSetNewTraverse(
    PyObjectPtr selfObj,
    RawPtr<VisitProc> visit,
    RawPtr<void> arg
) noexcept -> int
{
    auto* self { reinterpret_cast<RawPtr<FastTestSetNewObject>>(selfObj) };
    if (const auto r { PyVisit(self->testResultCls, visit, arg) }; r != 0) return r;
    if (const auto r { PyVisit(self->testResultTrue, visit, arg) }; r != 0) return r;
    if (const auto r { PyVisit(self->origNewFn, visit, arg) }; r != 0) return r;
    return 0;
}

/** @brief FastTestSetNew 循环 GC 清理槽。 */
[[nodiscard]] auto FastTestSetNewClear(PyObjectPtr selfObj) noexcept -> int
{
    auto* self { reinterpret_cast<RawPtr<FastTestSetNewObject>>(selfObj) };
    PyClear(self->testResultCls);
    PyClear(self->testResultTrue);
    PyClear(self->origNewFn);
    return 0;
}

/** @brief FastTestSetNew 析构（遵循循环 GC 销毁顺序）。 */
auto FastTestSetNewDealloc(PyObjectPtr selfObj) noexcept -> void
{
    PyObject_GC_UnTrack(selfObj);
    static_cast<void>(FastTestSetNewClear(selfObj));
    PyObject_GC_Del(selfObj);
}

/** @brief FastTestSetNew tp_call（作为 staticmethod 被调用：(cls, resolver)）。 */
[[nodiscard]] auto FastTestSetNewCall(PyObjectPtr selfObj, PyObjectPtr args, PyObjectPtr kwargs) noexcept -> PyObjectPtr
{
    auto* self { reinterpret_cast<RawPtr<FastTestSetNewObject>>(selfObj) };
    if (self->testResultCls == nullptr || self->testResultTrue == nullptr || self->origNewFn == nullptr)
    {
        PyErr_SetString(PyExc_RuntimeError, "FastTestSetNew has been cleared by GC.");
        return nullptr;
    }
    const auto nArgs { PyTuple_Size(args) };
    if (nArgs != 2 || (kwargs != nullptr && PyDict_Size(kwargs) != 0))
        return PyObject_Call(self->origNewFn, args, kwargs);

    const auto& attrs { GetEvalAttrs() };
    auto* cls { PyTuple_GetItem(args, 0) };
    auto* resolver { PyTuple_GetItem(args, 1) };

    auto testListRef { PyRef::Adopt(PyObject_GetAttr(cls, attrs.attrTest)) };
    if (!testListRef)
        return nullptr;
    auto skipSafeRef { PyRef::Adopt(PyObject_GetAttr(resolver, attrs.attrSkipSafeTests)) };
    if (!skipSafeRef)
        return nullptr;
    auto searchTipRef { PyRef::Adopt(PyObject_GetAttr(resolver, attrs.attrSearchForTooltip)) };
    if (!searchTipRef)
        return nullptr;

    auto runTestsFn { PyRef::Adopt(PyObject_GetAttr(testListRef.Get(), attrs.attrRunTests)) };
    if (!runTestsFn)
        return nullptr;

    auto resultRef { PyRef::Adopt(PyObject_CallFunctionObjArgs(
        runTestsFn.Get(), resolver, skipSafeRef.Get(), searchTipRef.Get(), nullptr
    )) };
    if (!resultRef)
        return nullptr;

    auto invertRef { PyRef::Adopt(PyObject_GetAttr(cls, attrs.attrInvertTest)) };
    if (!invertRef)
        return nullptr;

    // 99% 快路径：非反转测试集，1 条指针比较直接返回
    if (invertRef.Get() == PyNone())
        return resultRef.Release();

    const auto passed {
        resultRef.Get() == self->testResultTrue
            ? 1
            : PyObject_IsTrue(resultRef.Get())
    };
    if (passed < 0)
        return nullptr;

    if (passed == 0)
    {
        PyIncRef(self->testResultTrue);
        return self->testResultTrue;
    }

    // 反转通过结果：构造 TestResult(False, 'Tests passed, but result was inverted', tooltip=..., icon=..., influence_by_active_mood=...)
    auto tipRef { PyRef::Adopt(PyObject_GetAttr(invertRef.Get(), attrs.attrTooltip)) };
    if (!tipRef)
        return nullptr;
    auto iconRef { PyRef::Adopt(PyObject_GetAttr(resultRef.Get(), attrs.attrIcon)) };
    if (!iconRef)
        return nullptr;
    auto moodRef { PyRef::Adopt(PyObject_GetAttr(resultRef.Get(), attrs.attrInfluenceByActiveMood)) };
    if (!moodRef)
        return nullptr;

    // 先分配并立刻填满 posArgs 再分配 kwDict，彻底消除未填充 <NULL> 元组跨越 PyDict_New() GC 窗口
    auto posArgs { PyRef::Adopt(PyTuple_New(2)) };
    if (!posArgs)
        return nullptr;
    auto* pyFalse { PyFalse() };
    PyIncRef(pyFalse);
    PyIncRef(attrs.invertedReasonStr);
    PyTuple_SetItem(posArgs.Get(), 0, pyFalse);
    PyTuple_SetItem(posArgs.Get(), 1, attrs.invertedReasonStr);

    auto kwDict { PyRef::Adopt(PyDict_New()) };
    if (!kwDict)
        return nullptr;

    if (PyDict_SetItem(kwDict.Get(), attrs.attrTooltip, tipRef.Get()) != 0
        || PyDict_SetItem(kwDict.Get(), attrs.attrIcon, iconRef.Get()) != 0
        || PyDict_SetItem(kwDict.Get(), attrs.attrInfluenceByActiveMood, moodRef.Get()) != 0)
    {
        return nullptr;
    }
    return PyObject_Call(self->testResultCls, posArgs.Get(), kwDict.Get());
}

/** @brief FastTestSetNew CPython 类型对象。 */
inline PyTypeObject FastTestSetNewType {
    { { 1, nullptr }, 0 },
    "simturbo_native_x64.FastTestSetNew",
    static_cast<PySsize>(sizeof(FastTestSetNewObject)),
    0,
    FastTestSetNewDealloc,
    nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, nullptr, nullptr, nullptr,
    FastTestSetNewCall,
    nullptr, nullptr, nullptr, nullptr,
    tpFlagsDefaultGc,
    "Zero-frame native TestSetInstance.__new__ evaluator.",
    FastTestSetNewTraverse, FastTestSetNewClear, nullptr,
    0, nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, nullptr, nullptr, nullptr,
    0, nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, 0, nullptr
};

// ============================================================================
// 5. FastFrozensetClassProp (Interaction.commodity_flags) & FastClassPropertyGet
// ============================================================================

/**
 * @brief 零帧类属性描述符：直接读取 owner._commodity_flags，若已为 frozenset 则 0 拷贝直返。
 */
struct FastFrozensetClassPropObject
{
    /** @brief CPython 标准对象头。 */
    PyObject obBase;
    /** @brief 内部属性名（如 "_commodity_flags"）。 */
    PyObjectPtr attrName;
};

/** @brief FastFrozensetClassProp 循环 GC 遍历槽。 */
[[nodiscard]] auto FastFrozensetClassPropTraverse(
    PyObjectPtr selfObj,
    RawPtr<VisitProc> visit,
    RawPtr<void> arg
) noexcept -> int
{
    auto* self { reinterpret_cast<RawPtr<FastFrozensetClassPropObject>>(selfObj) };
    return PyVisit(self->attrName, visit, arg);
}

/** @brief FastFrozensetClassProp 循环 GC 清理槽。 */
[[nodiscard]] auto FastFrozensetClassPropClear(PyObjectPtr selfObj) noexcept -> int
{
    auto* self { reinterpret_cast<RawPtr<FastFrozensetClassPropObject>>(selfObj) };
    PyClear(self->attrName);
    return 0;
}

/** @brief FastFrozensetClassProp 析构（遵循循环 GC 销毁顺序）。 */
auto FastFrozensetClassPropDealloc(PyObjectPtr selfObj) noexcept -> void
{
    PyObject_GC_UnTrack(selfObj);
    static_cast<void>(FastFrozensetClassPropClear(selfObj));
    PyObject_GC_Del(selfObj);
}

/** @brief FastFrozensetClassProp tp_descr_get：零帧读取 frozenset 类属性。 */
[[nodiscard]] auto FastFrozensetClassPropDescrGet(PyObjectPtr selfObj, PyObjectPtr inst, PyObjectPtr owner) noexcept -> PyObjectPtr
{
    auto* self { reinterpret_cast<RawPtr<FastFrozensetClassPropObject>>(selfObj) };
    if (self->attrName == nullptr)
    {
        PyErr_SetString(PyExc_RuntimeError, "FastFrozensetClassProp has been cleared by GC.");
        return nullptr;
    }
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
    auto valRef { PyRef::Adopt(PyObject_GetAttr(clsObj, self->attrName)) };
    if (!valRef)
        return nullptr;
    if (valRef.Get()->obType == &PyFrozenSet_Type)
        return valRef.Release();
    return PyObject_CallFunctionObjArgs(reinterpret_cast<PyObjectPtr>(&PyFrozenSet_Type), valRef.Get(), nullptr);
}

/** @brief FastFrozensetClassProp CPython 类型对象。 */
inline PyTypeObject FastFrozensetClassPropType {
    { { 1, nullptr }, 0 },
    "simturbo_native_x64.FastFrozensetClassProp",
    static_cast<PySsize>(sizeof(FastFrozensetClassPropObject)),
    0,
    FastFrozensetClassPropDealloc,
    nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, nullptr, nullptr, nullptr,
    nullptr,
    nullptr, nullptr, nullptr, nullptr,
    tpFlagsDefaultGc,
    "Zero-frame C++ classproperty returning frozenset attribute directly.",
    FastFrozensetClassPropTraverse, FastFrozensetClassPropClear, nullptr,
    0, nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, nullptr,
    FastFrozensetClassPropDescrGet, nullptr,
    0, nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, 0, nullptr
};

/**
 * @brief 零帧替换 sims4.utils.classproperty.__get__ 的原生方法对象。
 */
struct FastClassPropertyGetObject
{
    /** @brief CPython 标准对象头。 */
    PyObject obBase;
};

/** @brief FastClassPropertyGet 析构。 */
auto FastClassPropertyGetDealloc(PyObjectPtr selfObj) noexcept -> void
{
    PyObject_Free(selfObj);
}

/** @brief FastClassPropertyGet 执行体：严格按 CPython 3.7 单遍 (self, inst, owner=None) 语义调用 self.fget(owner)。 */
[[nodiscard]] auto ExecClassPropertyGet(
    PyObjectPtr,
    PyObjectPtr selfObj,
    PyObjectPtr args,
    PyObjectPtr kwargs
) noexcept -> PyObjectPtr
{
    const auto& attrs { GetEvalAttrs() };
    const auto nArgs { PyTuple_Size(args) };
    const auto nKw { kwargs != nullptr ? PyDict_Size(kwargs) : PySsize { 0 } };

    PyRef selfHold {};
    auto hasInst { selfObj != nullptr && nArgs >= 1 };
    PyRef ownerHold { (selfObj != nullptr && nArgs >= 2) ? PyRef::Borrow(PyTuple_GetItem(args, 1)) : PyRef {} };
    if (nKw > 0)
    {
        auto kwSnap { PyRef::Adopt(PyDict_Copy(kwargs)) };
        if (!kwSnap)
            return nullptr;
        const auto nKwSnap { PyDict_Size(kwSnap.Get()) };
        if (nKwSnap > 0)
        {
            auto* strType { attrs.attrSelf->obType };
            auto needSinglePass { !AreAllKwKeysExactStrings(kwSnap.Get(), strType) };
            if (!needSinglePass)
            {
                PySsize matched {};
                auto* rawSelf { PyDict_GetItemWithError(kwSnap.Get(), attrs.attrSelf) };
                if (rawSelf == nullptr && PyErr_Occurred() != nullptr)
                    return nullptr;
                if (rawSelf != nullptr)
                    ++matched;
                auto* kwInst { PyDict_GetItemWithError(kwSnap.Get(), attrs.attrInst) };
                if (kwInst == nullptr && PyErr_Occurred() != nullptr)
                    return nullptr;
                if (kwInst != nullptr)
                    ++matched;
                auto* kwOwner { PyDict_GetItemWithError(kwSnap.Get(), attrs.attrOwner) };
                if (kwOwner == nullptr && PyErr_Occurred() != nullptr)
                    return nullptr;
                if (kwOwner != nullptr)
                    ++matched;

                if (matched == nKwSnap
                    && !(rawSelf != nullptr && selfObj != nullptr)
                    && !(kwInst != nullptr && hasInst)
                    && !(kwOwner != nullptr && ownerHold))
                {
                    if (rawSelf != nullptr)
                    {
                        selfHold = PyRef::Borrow(rawSelf);
                        selfObj = selfHold.Get();
                    }
                    if (kwInst != nullptr)
                        hasInst = true;
                    if (kwOwner != nullptr)
                        ownerHold = PyRef::Borrow(kwOwner);
                }
                else
                {
                    needSinglePass = true;
                }
            }
            if (needSinglePass)
            {
                PySsize pos {};
                PyObjectPtr k {};
                PyObjectPtr v {};
                while (PyDict_Next(kwSnap.Get(), &pos, &k, &v) != 0)
                {
                    if (k == nullptr || (k->obType != strType && PyType_IsSubtype(k->obType, strType) == 0))
                    {
                        PyErr_SetString(PyExc_TypeError, "classproperty.__get__() keywords must be strings");
                        return nullptr;
                    }
                    auto kRef { PyRef::Borrow(k) };
                    auto vRef { PyRef::Borrow(v) };
                    const auto eqSelf {
                        (kRef.Get() == attrs.attrSelf) ? 1 : PyObject_RichCompareBool(kRef.Get(), attrs.attrSelf, pyEq)
                    };
                    if (eqSelf < 0)
                        return nullptr;
                    if (eqSelf != 0)
                    {
                        if (selfObj != nullptr)
                        {
                            PyErr_SetString(PyExc_TypeError, "classproperty.__get__() got multiple values for argument 'self'.");
                            return nullptr;
                        }
                        selfHold = std::move(vRef);
                        selfObj = selfHold.Get();
                        continue;
                    }
                    const auto eqInst {
                        (kRef.Get() == attrs.attrInst) ? 1 : PyObject_RichCompareBool(kRef.Get(), attrs.attrInst, pyEq)
                    };
                    if (eqInst < 0)
                        return nullptr;
                    if (eqInst != 0)
                    {
                        if (hasInst)
                        {
                            PyErr_SetString(PyExc_TypeError, "classproperty.__get__() got multiple values for argument 'inst'.");
                            return nullptr;
                        }
                        hasInst = true;
                        continue;
                    }
                    const auto eqOwner {
                        (kRef.Get() == attrs.attrOwner) ? 1 : PyObject_RichCompareBool(kRef.Get(), attrs.attrOwner, pyEq)
                    };
                    if (eqOwner < 0)
                        return nullptr;
                    if (eqOwner != 0)
                    {
                        if (ownerHold)
                        {
                            PyErr_SetString(PyExc_TypeError, "classproperty.__get__() got multiple values for argument 'owner'.");
                            return nullptr;
                        }
                        ownerHold = std::move(vRef);
                        continue;
                    }
                    PyErr_SetString(PyExc_TypeError, "classproperty.__get__() got an unexpected keyword argument.");
                    return nullptr;
                }
            }
        }
    }
    if (selfObj == nullptr)
    {
        PyErr_SetString(PyExc_TypeError, "classproperty.__get__() missing required argument 'self'.");
        return nullptr;
    }
    if (nArgs > 2)
    {
        PyErr_SetString(PyExc_TypeError, "classproperty.__get__() takes from 2 to 3 positional arguments.");
        return nullptr;
    }
    if (!hasInst)
    {
        PyErr_SetString(PyExc_TypeError, "classproperty.__get__() missing required argument 'inst'.");
        return nullptr;
    }

    auto* owner { ownerHold ? ownerHold.Get() : PyNone() };
    auto fgetRef { PyRef::Adopt(PyObject_GetAttr(selfObj, attrs.attrFget)) };
    if (!fgetRef)
        return nullptr;
    return PyObject_CallFunctionObjArgs(fgetRef.Get(), owner, nullptr);
}

/** @brief FastClassPropertyGet tp_descr_get。 */
[[nodiscard]] auto FastClassPropertyGetDescrGet(PyObjectPtr selfObj, PyObjectPtr inst, PyObjectPtr) noexcept -> PyObjectPtr
{
    if (inst == nullptr || inst == PyNone())
    {
        PyIncRef(selfObj);
        return selfObj;
    }
    return AllocEvalBoundMethod(selfObj, inst, ExecClassPropertyGet);
}

/** @brief FastClassPropertyGet 直接调用 (self, inst, owner=None)（兼容 self= 关键字）。 */
[[nodiscard]] auto FastClassPropertyGetCall(PyObjectPtr selfObj, PyObjectPtr args, PyObjectPtr kwargs) noexcept -> PyObjectPtr
{
    const auto nArgs { PyTuple_Size(args) };
    if (nArgs < 1)
        return ExecClassPropertyGet(selfObj, nullptr, args, kwargs);
    auto* self { PyTuple_GetItem(args, 0) };
    auto subArgs { PyRef::Adopt(PyTuple_New(nArgs - 1)) };
    if (!subArgs)
        return nullptr;
    for (PySsize i { 1 }; i < nArgs; ++i)
    {
        auto* it { PyTuple_GetItem(args, i) };
        PyIncRef(it);
        PyTuple_SetItem(subArgs.Get(), i - 1, it);
    }
    return ExecClassPropertyGet(selfObj, self, subArgs.Get(), kwargs);
}

/** @brief FastClassPropertyGet CPython 类型对象。 */
inline PyTypeObject FastClassPropertyGetType {
    { { 1, nullptr }, 0 },
    "simturbo_native_x64.FastClassPropertyGet",
    static_cast<PySsize>(sizeof(FastClassPropertyGetObject)),
    0,
    FastClassPropertyGetDealloc,
    nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, nullptr, nullptr, nullptr,
    FastClassPropertyGetCall,
    nullptr, nullptr, nullptr, nullptr,
    tpFlagsDefault,
    "Zero-frame native replacement for sims4.utils.classproperty.__get__.",
    nullptr, nullptr, nullptr,
    0, nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, nullptr,
    FastClassPropertyGetDescrGet, nullptr,
    0, nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, 0, nullptr
};

// ============================================================================
// 6. FastIsAffordanceAvailable (Interaction.is_affordance_available)
// ============================================================================

/**
 * @brief Interaction.is_affordance_available 零帧 C++ 类方法描述符。
 */
struct FastIsAffordanceAvailObject
{
    /** @brief CPython 标准对象头。 */
    PyObject obBase;
    /** @brief 原版 is_affordance_available 函数（shift_held 为真时无损回退）。 */
    PyObjectPtr origFn;
};

/** @brief FastIsAffordanceAvail 核心执行体。 */
[[nodiscard]] auto ExecIsAffordanceAvail(
    PyObjectPtr descrObj,
    PyObjectPtr clsObj,
    PyObjectPtr args,
    PyObjectPtr kwargs
) noexcept -> PyObjectPtr
{
    auto* descr { reinterpret_cast<RawPtr<FastIsAffordanceAvailObject>>(descrObj) };
    if (descr->origFn == nullptr)
    {
        PyErr_SetString(PyExc_RuntimeError, "FastIsAffordanceAvailable has been cleared by GC.");
        return nullptr;
    }
    const auto& attrs { GetEvalAttrs() };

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
    const auto nArgs { PyTuple_Size(args) };
    if (nArgs == 1 && nKwSnap == 0)
    {
        ctxObj = PyTuple_GetItem(args, 0);
    }
    else if (nArgs == 0 && nKwSnap == 1 && AreAllKwKeysExactStrings(kwSnap.Get(), attrs.attrSelf->obType))
    {
        auto* kwCtx { PyDict_GetItemWithError(kwSnap.Get(), attrs.attrContext) };
        if (kwCtx == nullptr)
        {
            if (PyErr_Occurred() != nullptr)
                return nullptr;
            return ForwardWithSelf(descr->origFn, clsObj, args, kwSnap.Get());
        }
        ctxKwHold = PyRef::Borrow(kwCtx);
        ctxObj = ctxKwHold.Get();
    }
    else if (nArgs != 0 || nKwSnap != 0)
    {
        return ForwardWithSelf(descr->origFn, clsObj, args, kwSnap ? kwSnap.Get() : kwargs);
    }

    // 零回调放行精确 shift_held == False；其余（True / 动态 @property / 缺失属性 / 自定义 __bool__）0 预读并以干净位置参数透传原版，
    // 彻底杜绝 shift_held 双重求值与 CALL_FUNCTION_EX 字典别名污染
    if (ctxObj != nullptr && ctxObj != PyNone())
    {
        PyRef shiftVal {};
        if (!TryPeekStaticInstanceAttr(ctxObj, attrs.attrShiftHeld, shiftVal) || shiftVal.Get() != PyFalse())
            return PyObject_CallFunctionObjArgs(descr->origFn, clsObj, ctxObj, nullptr);
    }

    auto dbgRef { PyRef::Adopt(PyObject_GetAttr(clsObj, attrs.attrDebug)) };
    if (!dbgRef)
        return nullptr;
    const auto dbgTrue { PyObject_IsTrue(dbgRef.Get()) };
    if (dbgTrue < 0)
        return nullptr;
    if (dbgTrue != 0)
        return PyBool_FromLong(0);

    auto cheatRef { PyRef::Adopt(PyObject_GetAttr(clsObj, attrs.attrCheat)) };
    if (!cheatRef)
        return nullptr;
    const auto cheatTrue { PyObject_IsTrue(cheatRef.Get()) };
    if (cheatTrue < 0)
        return nullptr;
    return PyBool_FromLong(cheatTrue != 0 ? 0 : 1);
}

/** @brief FastIsAffordanceAvail 循环 GC 遍历槽。 */
[[nodiscard]] auto FastIsAffordanceAvailTraverse(
    PyObjectPtr selfObj,
    RawPtr<VisitProc> visit,
    RawPtr<void> arg
) noexcept -> int
{
    auto* self { reinterpret_cast<RawPtr<FastIsAffordanceAvailObject>>(selfObj) };
    return PyVisit(self->origFn, visit, arg);
}

/** @brief FastIsAffordanceAvail 循环 GC 清理槽。 */
[[nodiscard]] auto FastIsAffordanceAvailClear(PyObjectPtr selfObj) noexcept -> int
{
    auto* self { reinterpret_cast<RawPtr<FastIsAffordanceAvailObject>>(selfObj) };
    PyClear(self->origFn);
    return 0;
}

/** @brief FastIsAffordanceAvail 析构（遵循循环 GC 销毁顺序）。 */
auto FastIsAffordanceAvailDealloc(PyObjectPtr selfObj) noexcept -> void
{
    PyObject_GC_UnTrack(selfObj);
    static_cast<void>(FastIsAffordanceAvailClear(selfObj));
    PyObject_GC_Del(selfObj);
}

/** @brief FastIsAffordanceAvail 描述符绑定（类方法语义：优先绑定 owner）。 */
[[nodiscard]] auto FastIsAffordanceAvailDescrGet(PyObjectPtr selfObj, PyObjectPtr inst, PyObjectPtr owner) noexcept -> PyObjectPtr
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
    return AllocEvalBoundMethod(selfObj, clsObj, ExecIsAffordanceAvail);
}

/** @brief FastIsAffordanceAvail 非绑定调用。 */
[[nodiscard]] auto FastIsAffordanceAvailCall(PyObjectPtr selfObj, PyObjectPtr args, PyObjectPtr kwargs) noexcept -> PyObjectPtr
{
    const auto nArgs { PyTuple_Size(args) };
    if (nArgs < 1)
    {
        auto* self { reinterpret_cast<RawPtr<FastIsAffordanceAvailObject>>(selfObj) };
        if (self->origFn == nullptr)
        {
            PyErr_SetString(PyExc_RuntimeError, "FastIsAffordanceAvailable has been cleared by GC.");
            return nullptr;
        }
        return PyObject_Call(self->origFn, args, kwargs);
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
    return ExecIsAffordanceAvail(selfObj, clsObj, subArgs.Get(), kwargs);
}

/** @brief FastIsAffordanceAvail CPython 类型对象。 */
inline PyTypeObject FastIsAffordanceAvailType {
    { { 1, nullptr }, 0 },
    "simturbo_native_x64.FastIsAffordanceAvailable",
    static_cast<PySsize>(sizeof(FastIsAffordanceAvailObject)),
    0,
    FastIsAffordanceAvailDealloc,
    nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, nullptr, nullptr, nullptr,
    FastIsAffordanceAvailCall,
    nullptr, nullptr, nullptr, nullptr,
    tpFlagsDefaultGc,
    "Zero-frame native classmethod for Interaction.is_affordance_available.",
    FastIsAffordanceAvailTraverse, FastIsAffordanceAvailClear, nullptr,
    0, nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, nullptr,
    FastIsAffordanceAvailDescrGet, nullptr,
    0, nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, 0, nullptr
};

// ============================================================================
// 7. FastHasBuildBuyTag (Definition.has_build_buy_tag — 零 set 分配！)
// ============================================================================

/**
 * @brief Definition.has_build_buy_tag 原生零集合分配描述符。
 */
struct FastHasBuildBuyTagObject
{
    /** @brief CPython 标准对象头。 */
    PyObject obBase;
};

/** @brief FastHasBuildBuyTag 核心执行体（单遍 CPython 3.7 语义，支持 selfObj == nullptr 时从 kwargs 提取 'self'）。 */
[[nodiscard]] auto ExecHasBuildBuyTag(
    PyObjectPtr,
    PyObjectPtr selfObj,
    PyObjectPtr args,
    PyObjectPtr kwargs
) noexcept -> PyObjectPtr
{
    const auto& attrs { GetEvalAttrs() };
    PyRef selfHold {};
    if (kwargs != nullptr && PyDict_Size(kwargs) != 0)
    {
        auto kwSnap { PyRef::Adopt(PyDict_Copy(kwargs)) };
        if (!kwSnap)
            return nullptr;
        const auto nKwSnap { PyDict_Size(kwSnap.Get()) };
        if (nKwSnap > 0)
        {
            auto* strType { attrs.attrSelf->obType };
            auto needSinglePass { true };
            if (selfObj == nullptr && nKwSnap == 1 && AreAllKwKeysExactStrings(kwSnap.Get(), strType))
            {
                auto* rawSelf { PyDict_GetItemWithError(kwSnap.Get(), attrs.attrSelf) };
                if (rawSelf == nullptr && PyErr_Occurred() != nullptr)
                    return nullptr;
                if (rawSelf != nullptr)
                {
                    selfHold = PyRef::Borrow(rawSelf);
                    selfObj = selfHold.Get();
                    needSinglePass = false;
                }
            }
            if (needSinglePass)
            {
                PySsize pos {};
                PyObjectPtr k {};
                PyObjectPtr v {};
                while (PyDict_Next(kwSnap.Get(), &pos, &k, &v) != 0)
                {
                    if (k == nullptr || (k->obType != strType && PyType_IsSubtype(k->obType, strType) == 0))
                    {
                        PyErr_SetString(PyExc_TypeError, "has_build_buy_tag() keywords must be strings");
                        return nullptr;
                    }
                    auto kRef { PyRef::Borrow(k) };
                    auto vRef { PyRef::Borrow(v) };
                    const auto eqSelf {
                        (kRef.Get() == attrs.attrSelf) ? 1 : PyObject_RichCompareBool(kRef.Get(), attrs.attrSelf, pyEq)
                    };
                    if (eqSelf < 0)
                        return nullptr;
                    if (eqSelf != 0)
                    {
                        if (selfObj != nullptr)
                        {
                            PyErr_SetString(PyExc_TypeError, "has_build_buy_tag() got multiple values for argument 'self'.");
                            return nullptr;
                        }
                        selfHold = std::move(vRef);
                        selfObj = selfHold.Get();
                        continue;
                    }
                    PyErr_SetString(PyExc_TypeError, "has_build_buy_tag() got an unexpected keyword argument.");
                    return nullptr;
                }
            }
        }
    }
    if (selfObj == nullptr)
    {
        PyErr_SetString(PyExc_TypeError, "has_build_buy_tag() missing required argument 'self'.");
        return nullptr;
    }
    const auto nTags { PyTuple_Size(args) };
    if (nTags <= 0)
        return PyBool_FromLong(0);

    auto bbTagsRef { PyRef::Adopt(PyObject_GetAttr(selfObj, attrs.attrBuildBuyTags)) };
    if (!bbTagsRef)
        return nullptr;

    auto* bbTags { bbTagsRef.Get() };
    if (IsAnySetObject(bbTags))
    {
        for (PySsize i {}; i < nTags; ++i)
        {
            const auto hit { PySet_Contains(bbTags, PyTuple_GetItem(args, i)) };
            if (hit < 0)
                return nullptr;
            if (hit != 0)
                return PyBool_FromLong(1);
        }
        return PyBool_FromLong(0);
    }

    // 若 build_buy_tags 未定义有效 __contains__ 且确为可迭代的一次性迭代器（拒绝 __next__ = None），在多标签查询前单次物化为 tuple
    PyRef materializedTags {};
    if (nTags > 1 && bbTags->obType != &PyTuple_Type && bbTags->obType != &PyList_Type)
    {
        auto* containsSlot { _PyType_Lookup(bbTags->obType, attrs.attrContains) };
        const auto hasContains { containsSlot != nullptr && containsSlot != PyNone() };
        auto* nextSlot { _PyType_Lookup(bbTags->obType, attrs.attrNext) };
        const auto isIterator {
            nextSlot != nullptr && nextSlot != PyNone()
            && bbTags->obType->tpIternext != nullptr
            && bbTags->obType->tpIter != nullptr
        };
        if (!hasContains && isIterator)
        {
            materializedTags = PyRef::Adopt(PyObject_CallFunctionObjArgs(
                reinterpret_cast<PyObjectPtr>(&PyTuple_Type), bbTags, nullptr
            ));
            if (!materializedTags)
                return nullptr;
            bbTags = materializedTags.Get();
        }
    }

    for (PySsize i {}; i < nTags; ++i)
    {
        const auto hit { PySequence_Contains(bbTags, PyTuple_GetItem(args, i)) };
        if (hit < 0)
            return nullptr;
        if (hit != 0)
            return PyBool_FromLong(1);
    }
    return PyBool_FromLong(0);
}

/** @brief FastHasBuildBuyTag 析构。 */
auto FastHasBuildBuyTagDealloc(PyObjectPtr selfObj) noexcept -> void
{
    PyObject_Free(selfObj);
}

/** @brief FastHasBuildBuyTag 描述符绑定。 */
[[nodiscard]] auto FastHasBuildBuyTagDescrGet(PyObjectPtr selfObj, PyObjectPtr inst, PyObjectPtr) noexcept -> PyObjectPtr
{
    if (inst == nullptr || inst == PyNone())
    {
        PyIncRef(selfObj);
        return selfObj;
    }
    return AllocEvalBoundMethod(selfObj, inst, ExecHasBuildBuyTag);
}

/** @brief FastHasBuildBuyTag 非绑定调用（兼容 self= 关键字）。 */
[[nodiscard]] auto FastHasBuildBuyTagCall(PyObjectPtr selfObj, PyObjectPtr args, PyObjectPtr kwargs) noexcept -> PyObjectPtr
{
    const auto nArgs { PyTuple_Size(args) };
    if (nArgs < 1)
        return ExecHasBuildBuyTag(selfObj, nullptr, args, kwargs);
    auto* inst { PyTuple_GetItem(args, 0) };
    auto subArgs { PyRef::Adopt(PyTuple_New(nArgs - 1)) };
    if (!subArgs)
        return nullptr;
    for (PySsize i { 1 }; i < nArgs; ++i)
    {
        auto* it { PyTuple_GetItem(args, i) };
        PyIncRef(it);
        PyTuple_SetItem(subArgs.Get(), i - 1, it);
    }
    return ExecHasBuildBuyTag(selfObj, inst, subArgs.Get(), kwargs);
}

/** @brief FastHasBuildBuyTag CPython 类型对象。 */
inline PyTypeObject FastHasBuildBuyTagType {
    { { 1, nullptr }, 0 },
    "simturbo_native_x64.FastHasBuildBuyTag",
    static_cast<PySsize>(sizeof(FastHasBuildBuyTagObject)),
    0,
    FastHasBuildBuyTagDealloc,
    nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, nullptr, nullptr, nullptr,
    FastHasBuildBuyTagCall,
    nullptr, nullptr, nullptr, nullptr,
    tpFlagsDefault,
    "Zero-allocation native replacement for Definition.has_build_buy_tag.",
    nullptr, nullptr, nullptr,
    0, nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, nullptr,
    FastHasBuildBuyTagDescrGet, nullptr,
    0, nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, 0, nullptr
};

// ============================================================================
// 8. FastLinearCurveGet (sims4.math.LinearCurve.get — 纯双精度寄存器插值！)
// ============================================================================

/**
 * @brief 仅提取差值在 IEEE-754 double 中仍精确无损表示的浮点或整数（|v| <= 2^52，确保 |a - b| <= 2^53 无舍入），超界大整数回退 Python 精确算术。
 * @param obj 输入对象指针。
 * @param outVal 成功时写入精确 double 值。
 * @returns 为精确 float 或 |v| <= 2^52 的 int 返回 true；否则返回 false 且不遗留异常。
 */
[[nodiscard]] inline auto TryExtractExactCurveDouble(PyObjectPtr obj, double& outVal) noexcept -> bool
{
    if (obj == nullptr)
        return false;
    if (obj->obType == &PyFloat_Type)
    {
        outVal = reinterpret_cast<RawPtr<const PyFloatObject>>(obj)->obFval;
        return true;
    }
    if (obj->obType == &PyLong_Type)
    {
        const auto v { PyLong_AsLongLong(obj) };
        if (v == -1 && PyErr_Occurred() != nullptr)
        {
            PyErr_Clear();
            return false;
        }
        constexpr long long maxExactInt { 1LL << 52 };
        if (v < -maxExactInt || v > maxExactInt)
            return false;
        outVal = static_cast<double>(v);
        return true;
    }
    return false;
}

/**
 * @brief 从二维点对象 (x, y) 零分配提取双精度坐标及原始 y 对象指针。
 * @param ptObj 点元组或列表。
 * @param outX 输出 x。
 * @param outY 输出 y。
 * @param outYObj 输出 y 的借用对象指针（用于边界钳位零分配直接返回）。
 * @returns 提取成功返回 true。
 */
[[nodiscard]] inline auto ExtractCurvePoint(
    PyObjectPtr ptObj,
    double& outX,
    double& outY,
    PyObjectPtr& outYObj
) noexcept -> bool
{
    if (ptObj == nullptr)
        return false;
    PyObjectPtr xObj {};
    PyObjectPtr yObj {};
    if (ptObj->obType == &PyTuple_Type)
    {
        if (PyTuple_Size(ptObj) < 2)
            return false;
        xObj = PyTuple_GetItem(ptObj, 0);
        yObj = PyTuple_GetItem(ptObj, 1);
    }
    else if (ptObj->obType == &PyList_Type)
    {
        if (PyList_Size(ptObj) < 2)
            return false;
        xObj = PyList_GetItem(ptObj, 0);
        yObj = PyList_GetItem(ptObj, 1);
    }
    else
    {
        return false;
    }

    if (!TryExtractExactCurveDouble(xObj, outX) || !TryExtractExactCurveDouble(yObj, outY) || !(outX == outX))
        return false;
    outYObj = yObj;
    return true;
}

/**
 * @brief sims4.math.LinearCurve.get 纯双精度原生插值描述符。
 */
struct FastLinearCurveGetObject
{
    /** @brief CPython 标准对象头。 */
    PyObject obBase;
    /** @brief 原版 LinearCurve.get（异常/非标准输入兜底）。 */
    PyObjectPtr origGetFn;
};

/** @brief FastLinearCurveGet 核心执行体。 */
[[nodiscard]] auto ExecLinearCurveGet(
    PyObjectPtr descrObj,
    PyObjectPtr selfObj,
    PyObjectPtr args,
    PyObjectPtr kwargs
) noexcept -> PyObjectPtr
{
    auto* descr { reinterpret_cast<RawPtr<FastLinearCurveGetObject>>(descrObj) };
    if (descr->origGetFn == nullptr)
    {
        PyErr_SetString(PyExc_RuntimeError, "FastLinearCurveGet has been cleared by GC.");
        return nullptr;
    }
    if (PyTuple_Size(args) != 1 || (kwargs != nullptr && PyDict_Size(kwargs) != 0))
        return ForwardWithSelf(descr->origGetFn, selfObj, args, kwargs);

    double val {};
    if (!TryExtractExactCurveDouble(PyTuple_GetItem(args, 0), val) || !(val == val))
        return ForwardWithSelf(descr->origGetFn, selfObj, args, kwargs);

    // 纯 C 零回调读取静态 points（覆盖 EA __slots__/普通 __dict__），遇 @property 0 预读直接回退原版杜绝双重求值
    PyRef ptsRef {};
    if (!TryPeekStaticInstanceAttr(selfObj, GetEvalAttrs().attrPoints, ptsRef))
        return ForwardWithSelf(descr->origGetFn, selfObj, args, kwargs);

    auto* pts { ptsRef.Get() };
    const auto isList { pts->obType == &PyList_Type };
    const auto isTuple { !isList && pts->obType == &PyTuple_Type };
    if (!isList && !isTuple)
        return ForwardWithSelf(descr->origGetFn, selfObj, args, kwargs);

    const auto n { isList ? PyList_Size(pts) : PyTuple_Size(pts) };
    if (n <= 0)
        return ForwardWithSelf(descr->origGetFn, selfObj, args, kwargs);

    auto getAt { [pts, isList](PySsize idx) noexcept -> PyObjectPtr {
        return isList ? PyList_GetItem(pts, idx) : PyTuple_GetItem(pts, idx);
    } };

    double x0 {};
    double y0 {};
    PyObjectPtr y0Obj {};
    if (!ExtractCurvePoint(getAt(0), x0, y0, y0Obj))
        return ForwardWithSelf(descr->origGetFn, selfObj, args, kwargs);

    if (val <= x0)
    {
        PyIncRef(y0Obj);
        return y0Obj;
    }

    const auto pMax { n - 1 };
    double xMax {};
    double yMax {};
    PyObjectPtr yMaxObj {};
    if (!ExtractCurvePoint(getAt(pMax), xMax, yMax, yMaxObj))
        return ForwardWithSelf(descr->origGetFn, selfObj, args, kwargs);

    if (val >= xMax)
    {
        PyIncRef(yMaxObj);
        return yMaxObj;
    }

    if (pMax <= 0 || !(val == val))
        return ForwardWithSelf(descr->origGetFn, selfObj, args, kwargs);

    // 区间定位：与 EA 完全等价（<=16 点逆序扫描，>16 点二分查找）
    auto segIdx { pMax - 1 };
    double x1 {};
    double y1 {};
    PyObjectPtr y1Obj {};

    if (n <= 16)
    {
        while (segIdx > 0)
        {
            if (!ExtractCurvePoint(getAt(segIdx), x1, y1, y1Obj))
                return ForwardWithSelf(descr->origGetFn, selfObj, args, kwargs);
            if (!(val < x1))
                break;
            --segIdx;
        }
        if (segIdx == 0)
        {
            x1 = x0;
            y1 = y0;
        }
    }
    else
    {
        PySsize lo { 0 };
        PySsize hi { pMax - 1 };
        while (lo < hi)
        {
            const auto mid { lo + ((hi - lo + 1) >> 1) };
            double xm {};
            double ym {};
            PyObjectPtr ymObj {};
            if (!ExtractCurvePoint(getAt(mid), xm, ym, ymObj))
                return ForwardWithSelf(descr->origGetFn, selfObj, args, kwargs);
            if (val < xm)
                hi = mid - 1;
            else
                lo = mid;
        }
        segIdx = lo;
        if (!ExtractCurvePoint(getAt(segIdx), x1, y1, y1Obj))
            return ForwardWithSelf(descr->origGetFn, selfObj, args, kwargs);
    }

    double x2 {};
    double y2 {};
    PyObjectPtr y2Obj {};
    if (!ExtractCurvePoint(getAt(segIdx + 1), x2, y2, y2Obj))
        return ForwardWithSelf(descr->origGetFn, selfObj, args, kwargs);

    const auto denom { x2 - x1 };
    if (denom == 0.0)
        return ForwardWithSelf(descr->origGetFn, selfObj, args, kwargs);

    const auto percent { (val - x1) / denom };
    return PyFloat_FromDouble((y2 - y1) * percent + y1);
}

/** @brief FastLinearCurveGet 循环 GC 遍历槽。 */
[[nodiscard]] auto FastLinearCurveGetTraverse(
    PyObjectPtr selfObj,
    RawPtr<VisitProc> visit,
    RawPtr<void> arg
) noexcept -> int
{
    auto* self { reinterpret_cast<RawPtr<FastLinearCurveGetObject>>(selfObj) };
    return PyVisit(self->origGetFn, visit, arg);
}

/** @brief FastLinearCurveGet 循环 GC 清理槽。 */
[[nodiscard]] auto FastLinearCurveGetClear(PyObjectPtr selfObj) noexcept -> int
{
    auto* self { reinterpret_cast<RawPtr<FastLinearCurveGetObject>>(selfObj) };
    PyClear(self->origGetFn);
    return 0;
}

/** @brief FastLinearCurveGet 析构（遵循循环 GC 销毁顺序）。 */
auto FastLinearCurveGetDealloc(PyObjectPtr selfObj) noexcept -> void
{
    PyObject_GC_UnTrack(selfObj);
    static_cast<void>(FastLinearCurveGetClear(selfObj));
    PyObject_GC_Del(selfObj);
}

/** @brief FastLinearCurveGet 描述符绑定。 */
[[nodiscard]] auto FastLinearCurveGetDescrGet(PyObjectPtr selfObj, PyObjectPtr inst, PyObjectPtr) noexcept -> PyObjectPtr
{
    if (inst == nullptr || inst == PyNone())
    {
        PyIncRef(selfObj);
        return selfObj;
    }
    return AllocEvalBoundMethod(selfObj, inst, ExecLinearCurveGet);
}

/** @brief FastLinearCurveGet 非绑定调用。 */
[[nodiscard]] auto FastLinearCurveGetCall(PyObjectPtr selfObj, PyObjectPtr args, PyObjectPtr kwargs) noexcept -> PyObjectPtr
{
    if (PyTuple_Size(args) != 2 || (kwargs != nullptr && PyDict_Size(kwargs) != 0))
    {
        auto* self { reinterpret_cast<RawPtr<FastLinearCurveGetObject>>(selfObj) };
        if (self->origGetFn == nullptr)
        {
            PyErr_SetString(PyExc_RuntimeError, "FastLinearCurveGet has been cleared by GC.");
            return nullptr;
        }
        return PyObject_Call(self->origGetFn, args, kwargs);
    }
    auto* inst { PyTuple_GetItem(args, 0) };
    auto subArgs { PyRef::Adopt(MakeSingletonTuple(PyTuple_GetItem(args, 1))) };
    if (!subArgs)
        return nullptr;
    return ExecLinearCurveGet(selfObj, inst, subArgs.Get(), nullptr);
}

/** @brief FastLinearCurveGet CPython 类型对象。 */
inline PyTypeObject FastLinearCurveGetType {
    { { 1, nullptr }, 0 },
    "simturbo_native_x64.FastLinearCurveGet",
    static_cast<PySsize>(sizeof(FastLinearCurveGetObject)),
    0,
    FastLinearCurveGetDealloc,
    nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, nullptr, nullptr, nullptr,
    FastLinearCurveGetCall,
    nullptr, nullptr, nullptr, nullptr,
    tpFlagsDefaultGc,
    "Pure-double register native evaluator for sims4.math.LinearCurve.get.",
    FastLinearCurveGetTraverse, FastLinearCurveGetClear, nullptr,
    0, nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, nullptr,
    FastLinearCurveGetDescrGet, nullptr,
    0, nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, 0, nullptr
};

// ============================================================================
// 9. FastSatisfiesActiveDesire (_SuperInteractionAutonomy._satisfies_active_desire)
// ============================================================================

/**
 * @brief _SuperInteractionAutonomy._satisfies_active_desire 零分配集合交集判定器。
 */
struct FastSatisfiesDesireObject
{
    /** @brief CPython 标准对象头。 */
    PyObject obBase;
};

/** @brief FastSatisfiesDesire 核心执行体：严格按 CPython 3.7 单遍 (self, aop) 语义校验关键字并传播自定义 __eq__ 异常。 */
[[nodiscard]] auto ExecSatisfiesDesire(
    PyObjectPtr,
    PyObjectPtr selfObj,
    PyObjectPtr args,
    PyObjectPtr kwargs
) noexcept -> PyObjectPtr
{
    const auto& attrs { GetEvalAttrs() };
    const auto nArgs { PyTuple_Size(args) };
    PyRef selfHold {};
    PyRef kwSnap {};
    PySsize nKwSnap {};
    if (kwargs != nullptr && PyDict_Size(kwargs) > 0)
    {
        kwSnap = PyRef::Adopt(PyDict_Copy(kwargs));
        if (!kwSnap)
            return nullptr;
        nKwSnap = PyDict_Size(kwSnap.Get());
    }
    PyObjectPtr aop {};
    PyRef aopKwHold {};
    if (selfObj != nullptr && nArgs == 1 && nKwSnap == 0)
    {
        aop = PyTuple_GetItem(args, 0);
    }
    else if (nKwSnap > 0)
    {
        auto* strType { attrs.attrSelf->obType };
        const auto hasPosAop { selfObj != nullptr && nArgs >= 1 };
        auto needSinglePass { !AreAllKwKeysExactStrings(kwSnap.Get(), strType) };
        if (!needSinglePass)
        {
            PySsize matched {};
            auto* rawSelf { PyDict_GetItemWithError(kwSnap.Get(), attrs.attrSelf) };
            if (rawSelf == nullptr && PyErr_Occurred() != nullptr)
                return nullptr;
            if (rawSelf != nullptr)
                ++matched;
            auto* kwAop { PyDict_GetItemWithError(kwSnap.Get(), attrs.attrAop) };
            if (kwAop == nullptr && PyErr_Occurred() != nullptr)
                return nullptr;
            if (kwAop != nullptr)
                ++matched;

            if (matched == nKwSnap
                && !(rawSelf != nullptr && selfObj != nullptr)
                && !(kwAop != nullptr && hasPosAop))
            {
                if (rawSelf != nullptr)
                {
                    selfHold = PyRef::Borrow(rawSelf);
                    selfObj = selfHold.Get();
                }
                if (kwAop != nullptr)
                {
                    aopKwHold = PyRef::Borrow(kwAop);
                    aop = aopKwHold.Get();
                }
            }
            else
            {
                needSinglePass = true;
            }
        }
        if (needSinglePass)
        {
            PySsize pos {};
            PyObjectPtr k {};
            PyObjectPtr v {};
            while (PyDict_Next(kwSnap.Get(), &pos, &k, &v) != 0)
            {
                if (k == nullptr || (k->obType != strType && PyType_IsSubtype(k->obType, strType) == 0))
                {
                    PyErr_SetString(PyExc_TypeError, "_satisfies_active_desire() keywords must be strings");
                    return nullptr;
                }
                auto kRef { PyRef::Borrow(k) };
                auto vRef { PyRef::Borrow(v) };
                const auto eqSelf {
                    (kRef.Get() == attrs.attrSelf) ? 1 : PyObject_RichCompareBool(kRef.Get(), attrs.attrSelf, pyEq)
                };
                if (eqSelf < 0)
                    return nullptr;
                if (eqSelf != 0)
                {
                    if (selfObj != nullptr)
                    {
                        PyErr_SetString(PyExc_TypeError, "_satisfies_active_desire() got multiple values for argument 'self'.");
                        return nullptr;
                    }
                    selfHold = std::move(vRef);
                    selfObj = selfHold.Get();
                    continue;
                }
                const auto eqAop {
                    (kRef.Get() == attrs.attrAop) ? 1 : PyObject_RichCompareBool(kRef.Get(), attrs.attrAop, pyEq)
                };
                if (eqAop < 0)
                    return nullptr;
                if (eqAop != 0)
                {
                    if (hasPosAop || aopKwHold)
                    {
                        PyErr_SetString(PyExc_TypeError, "_satisfies_active_desire() got multiple values for argument 'aop'.");
                        return nullptr;
                    }
                    aopKwHold = std::move(vRef);
                    aop = aopKwHold.Get();
                    continue;
                }
                PyErr_SetString(PyExc_TypeError, "_satisfies_active_desire() got an unexpected keyword argument.");
                return nullptr;
            }
        }
        if (selfObj == nullptr)
        {
            PyErr_SetString(PyExc_TypeError, "_satisfies_active_desire() missing required argument 'self'.");
            return nullptr;
        }
        if (nArgs > 1)
        {
            PyErr_SetString(PyExc_TypeError, "_satisfies_active_desire() requires exactly 1 argument (aop).");
            return nullptr;
        }
        if (hasPosAop)
            aop = PyTuple_GetItem(args, 0);
        else if (!aopKwHold)
        {
            PyErr_SetString(PyExc_TypeError, "_satisfies_active_desire() missing required argument 'aop'.");
            return nullptr;
        }
    }
    else
    {
        if (selfObj == nullptr)
        {
            PyErr_SetString(PyExc_TypeError, "_satisfies_active_desire() missing required argument 'self'.");
            return nullptr;
        }
        PyErr_SetString(PyExc_TypeError, "_satisfies_active_desire() requires exactly 1 argument (aop).");
        return nullptr;
    }

    auto affRef { PyRef::Adopt(PyObject_GetAttr(aop, attrs.attrAffordance)) };
    if (!affRef)
        return nullptr;

    // 直接通过 commodity_flags 读取，确保 GrabServingSuperInteraction 等覆写类属性 100% 生效；
    // 常规 Interaction.commodity_flags 已被原生 FastFrozensetClassProp 接管，仍保持零 Python 栈帧开销
    auto cflagsRef { PyRef::Adopt(PyObject_GetAttr(affRef.Get(), attrs.attrCommodityFlags)) };
    if (!cflagsRef)
        return nullptr;

    auto formerlyRef { PyRef::Adopt(PyObject_GetAttr(selfObj, attrs.attrFormerlyScoredMotives)) };
    if (!formerlyRef)
        return nullptr;

    const auto hitFormer { SetsHaveIntersection(cflagsRef.Get(), formerlyRef.Get()) };
    if (hitFormer < 0)
        return nullptr;
    if (hitFormer != 0)
        return PyBool_FromLong(0);

    auto activelyRef { PyRef::Adopt(PyObject_GetAttr(selfObj, attrs.attrActivelyScoredMotives)) };
    if (!activelyRef)
        return nullptr;

    if (IsAnySetObject(activelyRef.Get()))
    {
        if (PySet_Size(activelyRef.Get()) == 0)
            return PyBool_FromLong(1);
    }
    else
    {
        const auto actTruth { PyObject_IsTrue(activelyRef.Get()) };
        if (actTruth < 0)
            return nullptr;
        if (actTruth == 0)
            return PyBool_FromLong(1);
    }

    const auto hitActive { SetsHaveIntersection(cflagsRef.Get(), activelyRef.Get()) };
    if (hitActive < 0)
        return nullptr;
    return PyBool_FromLong(hitActive != 0 ? 1 : 0);
}

/** @brief FastSatisfiesDesire 析构。 */
auto FastSatisfiesDesireDealloc(PyObjectPtr selfObj) noexcept -> void
{
    PyObject_Free(selfObj);
}

/** @brief FastSatisfiesDesire 描述符绑定。 */
[[nodiscard]] auto FastSatisfiesDesireDescrGet(PyObjectPtr selfObj, PyObjectPtr inst, PyObjectPtr) noexcept -> PyObjectPtr
{
    if (inst == nullptr || inst == PyNone())
    {
        PyIncRef(selfObj);
        return selfObj;
    }
    return AllocEvalBoundMethod(selfObj, inst, ExecSatisfiesDesire);
}

/** @brief FastSatisfiesDesire 非绑定调用（兼容 self= 关键字）。 */
[[nodiscard]] auto FastSatisfiesDesireCall(PyObjectPtr selfObj, PyObjectPtr args, PyObjectPtr kwargs) noexcept -> PyObjectPtr
{
    const auto nArgs { PyTuple_Size(args) };
    if (nArgs < 1)
        return ExecSatisfiesDesire(selfObj, nullptr, args, kwargs);
    auto* inst { PyTuple_GetItem(args, 0) };
    auto subArgs { PyRef::Adopt(PyTuple_New(nArgs - 1)) };
    if (!subArgs)
        return nullptr;
    for (PySsize i { 1 }; i < nArgs; ++i)
    {
        auto* it { PyTuple_GetItem(args, i) };
        PyIncRef(it);
        PyTuple_SetItem(subArgs.Get(), i - 1, it);
    }
    return ExecSatisfiesDesire(selfObj, inst, subArgs.Get(), kwargs);
}

/** @brief FastSatisfiesDesire CPython 类型对象。 */
inline PyTypeObject FastSatisfiesDesireType {
    { { 1, nullptr }, 0 },
    "simturbo_native_x64.FastSatisfiesActiveDesire",
    static_cast<PySsize>(sizeof(FastSatisfiesDesireObject)),
    0,
    FastSatisfiesDesireDealloc,
    nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, nullptr, nullptr, nullptr,
    FastSatisfiesDesireCall,
    nullptr, nullptr, nullptr, nullptr,
    tpFlagsDefault,
    "Zero-allocation native _SuperInteractionAutonomy._satisfies_active_desire.",
    nullptr, nullptr, nullptr,
    0, nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, nullptr,
    FastSatisfiesDesireDescrGet, nullptr,
    0, nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, 0, nullptr
};

// ============================================================================
// 10. FastEventProcessTestEvent (EventManagerService._process_test_event 零监听快路径)
// ============================================================================

/**
 * @brief EventManagerService._process_test_event 零监听快路径描述符。
 */
struct FastEventProcessTestObject
{
    /** @brief CPython 标准对象头。 */
    PyObject obBase;
    /** @brief 原版 _process_test_event 函数。 */
    PyObjectPtr origFn;
};

/**
 * @brief 判断 custom_keys 参数是否为已知的内置空容器（不触发 __bool__，对不可迭代假值与自定义容器一律交由 origFn 处理）。
 */
[[nodiscard]] inline auto IsKnownEmptyCustomKeys(PyObjectPtr ckObj, PyObjectPtr emptyTuple) noexcept -> bool
{
    if (ckObj == nullptr)
        return false;
    if (ckObj == emptyTuple)
        return true;
    auto* tp { ckObj->obType };
    if (tp == &PyTuple_Type)
        return PyTuple_Size(ckObj) == 0;
    if (tp == &PyList_Type)
        return PyList_Size(ckObj) == 0;
    if (tp == &PySet_Type || tp == &PyFrozenSet_Type)
        return PySet_Size(ckObj) == 0;
    return false;
}

/** @brief FastEventProcessTest 核心执行体。 */
[[nodiscard]] auto ExecEventProcessTest(
    PyObjectPtr descrObj,
    PyObjectPtr selfObj,
    PyObjectPtr args,
    PyObjectPtr kwargs
) noexcept -> PyObjectPtr
{
    auto* descr { reinterpret_cast<RawPtr<FastEventProcessTestObject>>(descrObj) };
    if (descr->origFn == nullptr)
    {
        PyErr_SetString(PyExc_RuntimeError, "FastEventProcessTestEvent has been cleared by GC.");
        return nullptr;
    }
    const auto& attrs { GetEvalAttrs() };
    const auto nArgs { PyTuple_Size(args) };
    const auto canFastPath { nArgs == 2 || nArgs == 3 };

    PyRef kwSnap {};
    PySsize nKwSnap {};
    if (canFastPath)
    {
        // 先独立快照再检精确 str 键与位置/具名冲突（允许 EA 实机 69+ 处携带任意业务 **kwargs 如 interaction/old_mood/sim_id 的无 custom_keys 高频事件直接零监听短路）
        if (kwargs != nullptr && PyDict_Size(kwargs) > 0)
        {
            kwSnap = PyRef::Adopt(PyDict_Copy(kwargs));
            if (!kwSnap)
                return nullptr;
            nKwSnap = PyDict_Size(kwSnap.Get());
        }

        auto hasCustomKeys { false };
        auto allowFast { true };
        if (nKwSnap > 0)
        {
            if (!AreAllKwKeysExactStrings(kwSnap.Get(), attrs.attrSelf->obType))
            {
                allowFast = false;
            }
            else
            {
                const auto dictHasKey {
                    [](PyObjectPtr d, PyObjectPtr k, bool& outErr) noexcept -> bool
                    {
                        if (outErr)
                            return false;
                        auto* v { PyDict_GetItemWithError(d, k) };
                        if (v != nullptr)
                            return true;
                        if (PyErr_Occurred() != nullptr)
                            outErr = true;
                        return false;
                    }
                };
                auto kwErr { false };
                const auto hasConflict {
                    dictHasKey(kwSnap.Get(), attrs.attrSelf, kwErr)
                    || dictHasKey(kwSnap.Get(), attrs.attrSimInfo, kwErr)
                    || dictHasKey(kwSnap.Get(), attrs.attrEventType, kwErr)
                    || (nArgs == 3 && dictHasKey(kwSnap.Get(), attrs.attrCustomKeys, kwErr))
                };
                if (kwErr)
                    return nullptr;
                if (hasConflict)
                    allowFast = false;
            }
        }

        if (allowFast)
        {
            if (nArgs == 3)
            {
                hasCustomKeys = !IsKnownEmptyCustomKeys(PyTuple_GetItem(args, 2), attrs.emptyTuple);
            }
            else if (nKwSnap > 0)
            {
                auto* ckObj { PyDict_GetItemWithError(kwSnap.Get(), attrs.attrCustomKeys) };
                if (ckObj == nullptr && PyErr_Occurred() != nullptr)
                    return nullptr;
                if (ckObj != nullptr)
                    hasCustomKeys = !IsKnownEmptyCustomKeys(ckObj, attrs.emptyTuple);
            }
        }

        if (allowFast && !hasCustomKeys)
        {
            // 纯 C 零回调读取静态 _test_event_callback_map，遇 @property 0 预读直接回退 origFn 杜绝双重求值
            PyRef cbMapRef {};
            if (TryPeekStaticInstanceAttr(selfObj, attrs.attrTestEventCallbackMap, cbMapRef)
                && PyType_IsSubtype(cbMapRef.Get()->obType, &PyDict_Type) != 0)
            {
                auto* evType { PyTuple_GetItem(args, 1) };
                // 空字典且事件为普通整数时，无需分配临时键。其余保留哈希与异常语义。
                if (cbMapRef.Get()->obType == &PyDict_Type && evType->obType == &PyLong_Type
                    && PyDict_Size(cbMapRef.Get()) == 0)
                    return ReturnPyNone();
                auto keyTup { PyRef::Adopt(PyTuple_New(2)) };
                if (!keyTup)
                    return nullptr;
                auto* pyNone { PyNone() };
                PyIncRef(evType);
                PyIncRef(pyNone);
                PyTuple_SetItem(keyTup.Get(), 0, evType);
                PyTuple_SetItem(keyTup.Get(), 1, pyNone);

                // PyDict_GetItemWithError 不会触发 defaultdict.__missing__，既零污染又精准区分未命中与异常
                auto* handlers { PyDict_GetItemWithError(cbMapRef.Get(), keyTup.Get()) };
                if (handlers == nullptr)
                {
                    if (PyErr_Occurred() != nullptr)
                    {
                        if (PyErr_ExceptionMatches(PyExc_TypeError) != 0)
                            PyErr_Clear();
                        else
                            return nullptr;
                    }
                    else
                    {
                        return ReturnPyNone();
                    }
                }
                else if (IsAnySetObject(handlers) && PySet_Size(handlers) == 0)
                {
                    return ReturnPyNone();
                }
            }
        }
    }

    return ForwardWithSelf(descr->origFn, selfObj, args, kwSnap ? kwSnap.Get() : kwargs);
}

/** @brief FastEventProcessTest 循环 GC 遍历槽。 */
[[nodiscard]] auto FastEventProcessTestTraverse(
    PyObjectPtr selfObj,
    RawPtr<VisitProc> visit,
    RawPtr<void> arg
) noexcept -> int
{
    auto* self { reinterpret_cast<RawPtr<FastEventProcessTestObject>>(selfObj) };
    return PyVisit(self->origFn, visit, arg);
}

/** @brief FastEventProcessTest 循环 GC 清理槽。 */
[[nodiscard]] auto FastEventProcessTestClear(PyObjectPtr selfObj) noexcept -> int
{
    auto* self { reinterpret_cast<RawPtr<FastEventProcessTestObject>>(selfObj) };
    PyClear(self->origFn);
    return 0;
}

/** @brief FastEventProcessTest 析构（遵循循环 GC 销毁顺序）。 */
auto FastEventProcessTestDealloc(PyObjectPtr selfObj) noexcept -> void
{
    PyObject_GC_UnTrack(selfObj);
    static_cast<void>(FastEventProcessTestClear(selfObj));
    PyObject_GC_Del(selfObj);
}

/** @brief FastEventProcessTest 描述符绑定。 */
[[nodiscard]] auto FastEventProcessTestDescrGet(PyObjectPtr selfObj, PyObjectPtr inst, PyObjectPtr) noexcept -> PyObjectPtr
{
    if (inst == nullptr || inst == PyNone())
    {
        PyIncRef(selfObj);
        return selfObj;
    }
    return AllocEvalBoundMethod(selfObj, inst, ExecEventProcessTest);
}

/** @brief FastEventProcessTest 非绑定调用。 */
[[nodiscard]] auto FastEventProcessTestCall(PyObjectPtr selfObj, PyObjectPtr args, PyObjectPtr kwargs) noexcept -> PyObjectPtr
{
    const auto nArgs { PyTuple_Size(args) };
    if (nArgs < 1)
    {
        auto* self { reinterpret_cast<RawPtr<FastEventProcessTestObject>>(selfObj) };
        if (self->origFn == nullptr)
        {
            PyErr_SetString(PyExc_RuntimeError, "FastEventProcessTestEvent has been cleared by GC.");
            return nullptr;
        }
        return PyObject_Call(self->origFn, args, kwargs);
    }
    auto* inst { PyTuple_GetItem(args, 0) };
    auto subArgs { PyRef::Adopt(PyTuple_New(nArgs - 1)) };
    if (!subArgs)
        return nullptr;
    for (PySsize i { 1 }; i < nArgs; ++i)
    {
        auto* it { PyTuple_GetItem(args, i) };
        PyIncRef(it);
        PyTuple_SetItem(subArgs.Get(), i - 1, it);
    }
    return ExecEventProcessTest(selfObj, inst, subArgs.Get(), kwargs);
}

/** @brief FastEventProcessTest CPython 类型对象。 */
inline PyTypeObject FastEventProcessTestType {
    { { 1, nullptr }, 0 },
    "simturbo_native_x64.FastEventProcessTestEvent",
    static_cast<PySsize>(sizeof(FastEventProcessTestObject)),
    0,
    FastEventProcessTestDealloc,
    nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, nullptr, nullptr, nullptr,
    FastEventProcessTestCall,
    nullptr, nullptr, nullptr, nullptr,
    tpFlagsDefaultGc,
    "Zero-subscriber fast-path for EventManagerService._process_test_event.",
    FastEventProcessTestTraverse, FastEventProcessTestClear, nullptr,
    0, nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, nullptr,
    FastEventProcessTestDescrGet, nullptr,
    0, nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, nullptr, nullptr, nullptr, nullptr,
    nullptr, 0, nullptr
};

// ============================================================================
// 类型注册与工厂函数
// ============================================================================

/**
 * @brief 注册 L3.0 FastEvalKernel 全部原生 CPython 类型。
 * @returns 全部就绪返回 true。
 */
[[nodiscard]] inline auto ReadyFastEvalKernelTypes() noexcept -> bool
{
    return PyType_Ready(&EvalBoundMethodType) == 0
        && PyType_Ready(&FastSharedParticipantsType) == 0
        && PyType_Ready(&FastDoubleObjGetPartType) == 0
        && PyType_Ready(&FastResolverCallType) == 0
        && PyType_Ready(&FastTestSetNewType) == 0
        && PyType_Ready(&FastFrozensetClassPropType) == 0
        && PyType_Ready(&FastClassPropertyGetType) == 0
        && PyType_Ready(&FastIsAffordanceAvailType) == 0
        && PyType_Ready(&FastHasBuildBuyTagType) == 0
        && PyType_Ready(&FastLinearCurveGetType) == 0
        && PyType_Ready(&FastSatisfiesDesireType) == 0
        && PyType_Ready(&FastEventProcessTestType) == 0;
}

/** @brief 构造 FastSharedParticipants 实例。 */
[[nodiscard]] inline auto CreateFastSharedParticipants(
    PyObjectPtr resolverParticipant,
    PyObjectPtr sharedTypesSet,
    PyObjectPtr origSharedFn,
    bool isStaticMode
) noexcept -> PyObjectPtr
{
    if (!IsAnySetObject(sharedTypesSet))
    {
        PyErr_SetString(PyExc_TypeError, "sharedTypesSet must be a set or frozenset.");
        return nullptr;
    }
    auto* raw { PyType_GenericAlloc(&FastSharedParticipantsType, 0) };
    if (raw == nullptr)
        return nullptr;
    auto* self { reinterpret_cast<RawPtr<FastSharedParticipantsObject>>(raw) };
    self->resolverParticipant = resolverParticipant;
    PyIncRef(resolverParticipant);
    self->sharedTypesSet = sharedTypesSet;
    PyIncRef(sharedTypesSet);
    self->origSharedFn = origSharedFn;
    PyIncRef(origSharedFn);
    self->isStaticMode = isStaticMode;
    return raw;
}

/** @brief 构造 FastDoubleObjectGetParticipants 实例。 */
[[nodiscard]] inline auto CreateFastDoubleObjGetPart(
    PyObjectPtr resolverParticipant,
    PyObjectPtr fromEventData,
    PyObjectPtr sourceSet,
    PyObjectPtr targetSet,
    PyObjectPtr origFn
) noexcept -> PyObjectPtr
{
    if (!IsAnySetObject(sourceSet) || !IsAnySetObject(targetSet))
    {
        PyErr_SetString(PyExc_TypeError, "sourceSet and targetSet must be sets or frozensets.");
        return nullptr;
    }
    auto* raw { PyType_GenericAlloc(&FastDoubleObjGetPartType, 0) };
    if (raw == nullptr)
        return nullptr;
    auto* self { reinterpret_cast<RawPtr<FastDoubleObjGetPartObject>>(raw) };
    self->resolverParticipant = resolverParticipant;
    PyIncRef(resolverParticipant);
    self->fromEventData = fromEventData;
    PyIncRef(fromEventData);
    self->sourceSet = sourceSet;
    PyIncRef(sourceSet);
    self->targetSet = targetSet;
    PyIncRef(targetSet);
    self->origFn = origFn;
    PyIncRef(origFn);
    return raw;
}

/** @brief 构造 FastResolverCall 实例。 */
[[nodiscard]] inline auto CreateFastResolverCall(
    PyObjectPtr resolverModDict,
    PyObjectPtr singleTypesSet,
    PyObjectPtr origCallFn,
    PyObjectPtr doubleObjResolverCls,
    PyObjectPtr resolverParticipant,
    PyObjectPtr fromEventData,
    PyObjectPtr sourceSet,
    PyObjectPtr targetSet
) noexcept -> PyObjectPtr
{
    if (resolverModDict == nullptr || PyType_IsSubtype(resolverModDict->obType, &PyDict_Type) == 0)
    {
        PyErr_SetString(PyExc_TypeError, "resolverModDict must be a dict.");
        return nullptr;
    }
    if (!IsAnySetObject(singleTypesSet))
    {
        PyErr_SetString(PyExc_TypeError, "singleTypesSet must be a set or frozenset.");
        return nullptr;
    }
    if ((sourceSet != nullptr && sourceSet != PyNone() && !IsAnySetObject(sourceSet))
        || (targetSet != nullptr && targetSet != PyNone() && !IsAnySetObject(targetSet)))
    {
        PyErr_SetString(PyExc_TypeError, "sourceSet and targetSet must be sets, frozensets, or None.");
        return nullptr;
    }
    auto* raw { PyType_GenericAlloc(&FastResolverCallType, 0) };
    if (raw == nullptr)
        return nullptr;
    auto* self { reinterpret_cast<RawPtr<FastResolverCallObject>>(raw) };
    self->resolverModDict = resolverModDict;
    PyIncRef(resolverModDict);
    self->singleTypesSet = singleTypesSet;
    PyIncRef(singleTypesSet);
    self->origCallFn = origCallFn;
    PyIncRef(origCallFn);
    self->doubleObjResolverCls = (doubleObjResolverCls != nullptr && doubleObjResolverCls != PyNone()) ? doubleObjResolverCls : nullptr;
    PyIncRef(self->doubleObjResolverCls);
    self->resolverParticipant = (resolverParticipant != nullptr && resolverParticipant != PyNone()) ? resolverParticipant : nullptr;
    PyIncRef(self->resolverParticipant);
    self->fromEventData = (fromEventData != nullptr && fromEventData != PyNone()) ? fromEventData : nullptr;
    PyIncRef(self->fromEventData);
    self->sourceSet = (sourceSet != nullptr && sourceSet != PyNone()) ? sourceSet : nullptr;
    PyIncRef(self->sourceSet);
    self->targetSet = (targetSet != nullptr && targetSet != PyNone()) ? targetSet : nullptr;
    PyIncRef(self->targetSet);
    return raw;
}

/** @brief 构造 FastTestSetNew 实例。 */
[[nodiscard]] inline auto CreateFastTestSetNew(
    PyObjectPtr testResultCls,
    PyObjectPtr testResultTrue,
    PyObjectPtr origNewFn
) noexcept -> PyObjectPtr
{
    auto* raw { PyType_GenericAlloc(&FastTestSetNewType, 0) };
    if (raw == nullptr)
        return nullptr;
    auto* self { reinterpret_cast<RawPtr<FastTestSetNewObject>>(raw) };
    self->testResultCls = testResultCls;
    PyIncRef(testResultCls);
    self->testResultTrue = testResultTrue;
    PyIncRef(testResultTrue);
    self->origNewFn = origNewFn;
    PyIncRef(origNewFn);
    return raw;
}

/** @brief 构造 FastFrozensetClassProp 实例。 */
[[nodiscard]] inline auto CreateFastFrozensetClassProp(PyObjectPtr attrName) noexcept -> PyObjectPtr
{
    auto* raw { PyType_GenericAlloc(&FastFrozensetClassPropType, 0) };
    if (raw == nullptr)
        return nullptr;
    auto* self { reinterpret_cast<RawPtr<FastFrozensetClassPropObject>>(raw) };
    self->attrName = attrName;
    PyIncRef(attrName);
    return raw;
}

/** @brief 构造 FastClassPropertyGet 实例。 */
[[nodiscard]] inline auto CreateFastClassPropertyGet() noexcept -> PyObjectPtr
{
    return PyType_GenericAlloc(&FastClassPropertyGetType, 0);
}

/** @brief 构造 FastIsAffordanceAvailable 实例。 */
[[nodiscard]] inline auto CreateFastIsAffordanceAvail(PyObjectPtr origFn) noexcept -> PyObjectPtr
{
    auto* raw { PyType_GenericAlloc(&FastIsAffordanceAvailType, 0) };
    if (raw == nullptr)
        return nullptr;
    auto* self { reinterpret_cast<RawPtr<FastIsAffordanceAvailObject>>(raw) };
    self->origFn = origFn;
    PyIncRef(origFn);
    return raw;
}

/** @brief 构造 FastHasBuildBuyTag 实例。 */
[[nodiscard]] inline auto CreateFastHasBuildBuyTag() noexcept -> PyObjectPtr
{
    return PyType_GenericAlloc(&FastHasBuildBuyTagType, 0);
}

/** @brief 构造 FastLinearCurveGet 实例。 */
[[nodiscard]] inline auto CreateFastLinearCurveGet(PyObjectPtr origGetFn) noexcept -> PyObjectPtr
{
    auto* raw { PyType_GenericAlloc(&FastLinearCurveGetType, 0) };
    if (raw == nullptr)
        return nullptr;
    auto* self { reinterpret_cast<RawPtr<FastLinearCurveGetObject>>(raw) };
    self->origGetFn = origGetFn;
    PyIncRef(origGetFn);
    return raw;
}

/** @brief 构造 FastSatisfiesActiveDesire 实例。 */
[[nodiscard]] inline auto CreateFastSatisfiesDesire() noexcept -> PyObjectPtr
{
    return PyType_GenericAlloc(&FastSatisfiesDesireType, 0);
}

/** @brief 构造 FastEventProcessTestEvent 实例。 */
[[nodiscard]] inline auto CreateFastEventProcessTest(PyObjectPtr origFn) noexcept -> PyObjectPtr
{
    auto* raw { PyType_GenericAlloc(&FastEventProcessTestType, 0) };
    if (raw == nullptr)
        return nullptr;
    auto* self { reinterpret_cast<RawPtr<FastEventProcessTestObject>>(raw) };
    self->origFn = origFn;
    PyIncRef(origFn);
    return raw;
}
}
