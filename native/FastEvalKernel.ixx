module;

#include <array>
#include <cstddef>
#include <cstdint>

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
    /** @brief "custom_keys" */
    PyObjectPtr attrCustomKeys {};
    /** @brief 复用的全局空元组 ()。 */
    PyObjectPtr emptyTuple {};
    /** @brief 复用的反转测试失败原因字符串。 */
    PyObjectPtr invertedReasonStr {};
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
        attrs.attrPoints = PyUnicode_InternFromString("points");
        attrs.attrAffordance = PyUnicode_InternFromString("affordance");
        attrs.attrFormerlyScoredMotives = PyUnicode_InternFromString("_formerly_scored_motives");
        attrs.attrActivelyScoredMotives = PyUnicode_InternFromString("_actively_scored_motives");
        attrs.attrTestEventCallbackMap = PyUnicode_InternFromString("_test_event_callback_map");
        attrs.attrCustomKeys = PyUnicode_InternFromString("custom_keys");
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

/**
 * @brief EvalBoundMethod 析构回调：释放引用并归还对象池。
 * @param selfObj 绑定对象。
 */
auto EvalBoundMethodDealloc(PyObjectPtr selfObj) noexcept -> void
{
    auto* self { reinterpret_cast<RawPtr<EvalBoundMethodObject>>(selfObj) };
    PyClear(self->descr);
    PyClear(self->boundTarget);
    self->execFn = nullptr;

    if (evalBoundPoolCount < evalBoundPoolCap)
    {
        evalBoundPool[evalBoundPoolCount++] = self;
        return;
    }
    PyObject_Free(selfObj);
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

/** @brief EvalBoundMethod 属性定义表。 */
inline PyGetSetDef evalBoundMethodGetSet[] {
    { "__func__", &EvalBoundMethodGetFunc, nullptr, "Underlying native descriptor.", nullptr },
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
    tpFlagsDefault,
    "Pooled zero-frame bound method for BBXY SimTurbo L3 evaluators.",
    nullptr, nullptr, nullptr,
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
    if (evalBoundPoolCount > 0)
    {
        obj = evalBoundPool[--evalBoundPoolCount];
        obj->obBase.obRefcnt = 1;
        obj->obBase.obType = &EvalBoundMethodType;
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
 * @brief FastSharedParticipants 执行体。
 */
[[nodiscard]] auto ExecSharedParticipants(
    PyObjectPtr descrObj,
    PyObjectPtr selfObj,
    PyObjectPtr args,
    PyObjectPtr
) noexcept -> PyObjectPtr
{
    auto* descr { reinterpret_cast<RawPtr<FastSharedParticipantsObject>>(descrObj) };
    const auto nArgs { PyTuple_Size(args) };
    if (nArgs < 1)
    {
        PyErr_SetString(PyExc_TypeError, "_get_participants_base() missing participant_type argument.");
        return nullptr;
    }
    auto* pt { PyTuple_GetItem(args, 0) };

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
        return nullptr;
    if (inShared == 0)
        return ReturnPyNone();

    return PyObject_CallFunctionObjArgs(descr->origSharedFn, pt, nullptr);
}

/** @brief FastSharedParticipants 析构。 */
auto FastSharedParticipantsDealloc(PyObjectPtr selfObj) noexcept -> void
{
    auto* self { reinterpret_cast<RawPtr<FastSharedParticipantsObject>>(selfObj) };
    PyDecRef(self->resolverParticipant);
    PyDecRef(self->sharedTypesSet);
    PyDecRef(self->origSharedFn);
    PyObject_Free(selfObj);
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

/** @brief FastSharedParticipants 直接调用（未绑定或 staticmethod 模式）。 */
[[nodiscard]] auto FastSharedParticipantsCall(PyObjectPtr selfObj, PyObjectPtr args, PyObjectPtr kwargs) noexcept -> PyObjectPtr
{
    auto* self { reinterpret_cast<RawPtr<FastSharedParticipantsObject>>(selfObj) };
    if (self->isStaticMode)
        return ExecSharedParticipants(selfObj, PyNone(), args, kwargs);
    const auto nArgs { PyTuple_Size(args) };
    if (nArgs < 2)
    {
        PyErr_SetString(PyExc_TypeError, "_get_participants_base() requires (self, participant_type).");
        return nullptr;
    }
    auto* boundSelf { PyTuple_GetItem(args, 0) };
    auto* pt { PyTuple_GetItem(args, 1) };
    auto subArgs { PyRef::Adopt(MakeSingletonTuple(pt)) };
    if (!subArgs)
        return nullptr;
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
    tpFlagsDefault,
    "O(1) native guard for Resolver._get_participants_base / get_particpants_shared.",
    nullptr, nullptr, nullptr,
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

/** @brief FastDoubleObjGetPart 执行体。 */
[[nodiscard]] auto ExecDoubleObjGetPart(
    PyObjectPtr descrObj,
    PyObjectPtr selfObj,
    PyObjectPtr args,
    PyObjectPtr kwargs
) noexcept -> PyObjectPtr
{
    auto* descr { reinterpret_cast<RawPtr<FastDoubleObjGetPartObject>>(descrObj) };
    if (PyTuple_Size(args) >= 1)
    {
        auto* pt { PyTuple_GetItem(args, 0) };
        auto handled { false };
        auto* fastRes { TryInlineDoubleObjectParticipants(
            selfObj, pt, descr->resolverParticipant, descr->fromEventData, descr->sourceSet, descr->targetSet, handled
        ) };
        if (handled)
            return fastRes;
    }
    return ForwardWithSelf(descr->origFn, selfObj, args, kwargs);
}

/** @brief FastDoubleObjGetPart 析构。 */
auto FastDoubleObjGetPartDealloc(PyObjectPtr selfObj) noexcept -> void
{
    auto* self { reinterpret_cast<RawPtr<FastDoubleObjGetPartObject>>(selfObj) };
    PyDecRef(self->resolverParticipant);
    PyDecRef(self->fromEventData);
    PyDecRef(self->sourceSet);
    PyDecRef(self->targetSet);
    PyDecRef(self->origFn);
    PyObject_Free(selfObj);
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
    tpFlagsDefault,
    "Zero-frame native DoubleObjectResolver.get_participants evaluator.",
    nullptr, nullptr, nullptr,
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

/** @brief FastResolverCall 核心执行体。 */
[[nodiscard]] auto ExecResolverCall(
    PyObjectPtr descrObj,
    PyObjectPtr selfObj,
    PyObjectPtr args,
    PyObjectPtr kwargs
) noexcept -> PyObjectPtr
{
    auto* descr { reinterpret_cast<RawPtr<FastResolverCallObject>>(descrObj) };
    const auto& attrs { GetEvalAttrs() };

    if (PyTuple_Size(args) != 1 || (kwargs != nullptr && PyDict_Size(kwargs) != 0))
        return ForwardWithSelf(descr->origCallFn, selfObj, args, kwargs);

    // 若开启 EA test_profile 性能剖析，直接无损回退原版记录逻辑
    auto* profVal { PyDict_GetItem(descr->resolverModDict, attrs.attrTestProfile) };
    if (profVal != nullptr && profVal != PyNone())
        return ForwardWithSelf(descr->origCallFn, selfObj, args, kwargs);

    auto* testObj { PyTuple_GetItem(args, 0) };

    // 1. 读取或惰性初始化 test.expected_kwargs
    auto expectedRef { PyRef::Adopt(PyObject_GetAttr(testObj, attrs.attrExpectedKwargs)) };
    if (!expectedRef)
        return nullptr;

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
                const auto dsz { PyDict_Size(expArgs.Get()) };
                newExpected = PyRef::Adopt(PyTuple_New(dsz));
                if (!newExpected)
                    return nullptr;
                PySsize pos {};
                PySsize idx {};
                PyObjectPtr k {};
                PyObjectPtr v {};
                while (PyDict_Next(expArgs.Get(), &pos, &k, &v) != 0)
                {
                    auto pairRef { PyRef::Adopt(PyTuple_New(2)) };
                    if (!pairRef)
                        return nullptr;
                    PyIncRef(k);
                    PyIncRef(v);
                    PyTuple_SetItem(pairRef.Get(), 0, k);
                    PyTuple_SetItem(pairRef.Get(), 1, v);
                    PyTuple_SetItem(newExpected.Get(), idx++, pairRef.Release());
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

        auto resolvedArgs { PyRef::Adopt(PyDict_New()) };
        if (!resolvedArgs)
            return nullptr;

        const auto isExactDoubleObj {
            descr->doubleObjResolverCls != nullptr
            && reinterpret_cast<PyObjectPtr>(selfObj->obType) == descr->doubleObjResolverCls
            && descr->sourceSet != nullptr
            && descr->targetSet != nullptr
        };

        PyRef getPartMethod {};

        for (PySsize i {}; i < nKw; ++i)
        {
            auto* pairObj { PyTuple_GetItem(expectedRef.Get(), i) };
            if (pairObj == nullptr || pairObj->obType != &PyTuple_Type || PyTuple_Size(pairObj) != 2)
                return ForwardWithSelf(descr->origCallFn, selfObj, args, kwargs);

            auto* eventKey { PyTuple_GetItem(pairObj, 0) };
            auto* participantType { PyTuple_GetItem(pairObj, 1) };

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
                if (!getPartMethod)
                {
                    getPartMethod = PyRef::Adopt(PyObject_GetAttr(selfObj, attrs.attrGetParticipants));
                    if (!getPartMethod)
                        return nullptr;
                }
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

            const auto isSingle { PySet_Contains(descr->singleTypesSet, participantType) };
            if (isSingle < 0)
                return nullptr;

            if (isSingle != 0)
            {
                PyObjectPtr unwrapped { PyNone() };
                auto* vPtr { valRef.Get() };
                if (vPtr->obType == &PyTuple_Type)
                {
                    if (PyTuple_Size(vPtr) > 0)
                        unwrapped = PyTuple_GetItem(vPtr, 0);
                }
                else if (vPtr->obType == &PyList_Type)
                {
                    if (PyList_Size(vPtr) > 0)
                        unwrapped = PyList_GetItem(vPtr, 0);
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
                        auto subRef { PyRef::Adopt(PyObject_CallMethod(vPtr, "__getitem__", "O", zeroIdx.Get())) };
                        if (!subRef)
                            return nullptr;
                        if (PyDict_SetItem(resolvedArgs.Get(), eventKey, subRef.Get()) != 0)
                            return nullptr;
                        continue;
                    }
                }
                if (PyDict_SetItem(resolvedArgs.Get(), eventKey, unwrapped) != 0)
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

/** @brief FastResolverCall 析构。 */
auto FastResolverCallDealloc(PyObjectPtr selfObj) noexcept -> void
{
    auto* self { reinterpret_cast<RawPtr<FastResolverCallObject>>(selfObj) };
    PyDecRef(self->resolverModDict);
    PyDecRef(self->singleTypesSet);
    PyDecRef(self->origCallFn);
    PyDecRef(self->doubleObjResolverCls);
    PyDecRef(self->resolverParticipant);
    PyDecRef(self->fromEventData);
    PyDecRef(self->sourceSet);
    PyDecRef(self->targetSet);
    PyObject_Free(selfObj);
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
    tpFlagsDefault,
    "Zero-frame native Resolver.__call__ with inline DoubleObjectResolver dispatch.",
    nullptr, nullptr, nullptr,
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

/** @brief FastTestSetNew 析构。 */
auto FastTestSetNewDealloc(PyObjectPtr selfObj) noexcept -> void
{
    auto* self { reinterpret_cast<RawPtr<FastTestSetNewObject>>(selfObj) };
    PyDecRef(self->testResultCls);
    PyDecRef(self->testResultTrue);
    PyDecRef(self->origNewFn);
    PyObject_Free(selfObj);
}

/** @brief FastTestSetNew tp_call（作为 staticmethod 被调用：(cls, resolver)）。 */
[[nodiscard]] auto FastTestSetNewCall(PyObjectPtr selfObj, PyObjectPtr args, PyObjectPtr kwargs) noexcept -> PyObjectPtr
{
    auto* self { reinterpret_cast<RawPtr<FastTestSetNewObject>>(selfObj) };
    const auto nArgs { PyTuple_Size(args) };
    if (nArgs != 2 || (kwargs != nullptr && PyDict_Size(kwargs) != 0))
        return PyObject_Call(self->origNewFn, args, kwargs);

    const auto& attrs { GetEvalAttrs() };
    auto* cls { PyTuple_GetItem(args, 0) };
    auto* resolver { PyTuple_GetItem(args, 1) };

    auto testListRef { PyRef::Adopt(PyObject_GetAttr(cls, attrs.attrTest)) };
    auto skipSafeRef { PyRef::Adopt(PyObject_GetAttr(resolver, attrs.attrSkipSafeTests)) };
    auto searchTipRef { PyRef::Adopt(PyObject_GetAttr(resolver, attrs.attrSearchForTooltip)) };
    if (!testListRef || !skipSafeRef || !searchTipRef)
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
    auto iconRef { PyRef::Adopt(PyObject_GetAttr(resultRef.Get(), attrs.attrIcon)) };
    auto moodRef { PyRef::Adopt(PyObject_GetAttr(resultRef.Get(), attrs.attrInfluenceByActiveMood)) };
    if (!tipRef || !iconRef || !moodRef)
        return nullptr;

    auto posArgs { PyRef::Adopt(PyTuple_New(2)) };
    auto kwDict { PyRef::Adopt(PyDict_New()) };
    if (!posArgs || !kwDict)
        return nullptr;

    auto* pyFalse { PyFalse() };
    PyIncRef(pyFalse);
    PyIncRef(attrs.invertedReasonStr);
    PyTuple_SetItem(posArgs.Get(), 0, pyFalse);
    PyTuple_SetItem(posArgs.Get(), 1, attrs.invertedReasonStr);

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
    tpFlagsDefault,
    "Zero-frame native TestSetInstance.__new__ evaluator.",
    nullptr, nullptr, nullptr,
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

/** @brief FastFrozensetClassProp 析构。 */
auto FastFrozensetClassPropDealloc(PyObjectPtr selfObj) noexcept -> void
{
    auto* self { reinterpret_cast<RawPtr<FastFrozensetClassPropObject>>(selfObj) };
    PyDecRef(self->attrName);
    PyObject_Free(selfObj);
}

/** @brief FastFrozensetClassProp tp_descr_get：零帧读取 frozenset 类属性。 */
[[nodiscard]] auto FastFrozensetClassPropDescrGet(PyObjectPtr selfObj, PyObjectPtr inst, PyObjectPtr owner) noexcept -> PyObjectPtr
{
    auto* self { reinterpret_cast<RawPtr<FastFrozensetClassPropObject>>(selfObj) };
    auto* clsObj { (owner != nullptr && owner != PyNone()) ? owner : (inst != nullptr ? reinterpret_cast<PyObjectPtr>(inst->obType) : nullptr) };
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
    tpFlagsDefault,
    "Zero-frame C++ classproperty returning frozenset attribute directly.",
    nullptr, nullptr, nullptr,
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

/** @brief FastClassPropertyGet 执行体：return self.fget(owner)。 */
[[nodiscard]] auto ExecClassPropertyGet(
    PyObjectPtr,
    PyObjectPtr selfObj,
    PyObjectPtr args,
    PyObjectPtr
) noexcept -> PyObjectPtr
{
    const auto nArgs { PyTuple_Size(args) };
    auto* owner { nArgs >= 2 ? PyTuple_GetItem(args, 1) : PyNone() };
    auto fgetRef { PyRef::Adopt(PyObject_GetAttr(selfObj, GetEvalAttrs().attrFget)) };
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

/** @brief FastClassPropertyGet 直接调用 (self, inst, owner)。 */
[[nodiscard]] auto FastClassPropertyGetCall(PyObjectPtr, PyObjectPtr args, PyObjectPtr) noexcept -> PyObjectPtr
{
    const auto nArgs { PyTuple_Size(args) };
    if (nArgs < 2)
    {
        PyErr_SetString(PyExc_TypeError, "classproperty.__get__() requires (self, inst, owner).");
        return nullptr;
    }
    auto* self { PyTuple_GetItem(args, 0) };
    auto* owner { nArgs >= 3 ? PyTuple_GetItem(args, 2) : PyNone() };
    auto fgetRef { PyRef::Adopt(PyObject_GetAttr(self, GetEvalAttrs().attrFget)) };
    if (!fgetRef)
        return nullptr;
    return PyObject_CallFunctionObjArgs(fgetRef.Get(), owner, nullptr);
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
    const auto& attrs { GetEvalAttrs() };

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
            return ForwardWithSelf(descr->origFn, clsObj, args, kwargs);
        ctxObj = kwCtx;
    }
    else if (nArgs != 0 || (kwargs != nullptr && PyDict_Size(kwargs) != 0))
    {
        return ForwardWithSelf(descr->origFn, clsObj, args, kwargs);
    }

    auto shiftHeld { false };
    if (ctxObj != nullptr && ctxObj != PyNone())
    {
        auto shiftRef { PyRef::Adopt(PyObject_GetAttr(ctxObj, attrs.attrShiftHeld)) };
        if (!shiftRef)
            return nullptr;
        const auto sVal { PyObject_IsTrue(shiftRef.Get()) };
        if (sVal < 0)
            return nullptr;
        shiftHeld = (sVal != 0);
    }

    if (shiftHeld)
        return ForwardWithSelf(descr->origFn, clsObj, args, kwargs);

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

/** @brief FastIsAffordanceAvail 析构。 */
auto FastIsAffordanceAvailDealloc(PyObjectPtr selfObj) noexcept -> void
{
    auto* self { reinterpret_cast<RawPtr<FastIsAffordanceAvailObject>>(selfObj) };
    PyDecRef(self->origFn);
    PyObject_Free(selfObj);
}

/** @brief FastIsAffordanceAvail 描述符绑定（类方法语义：优先绑定 owner）。 */
[[nodiscard]] auto FastIsAffordanceAvailDescrGet(PyObjectPtr selfObj, PyObjectPtr inst, PyObjectPtr owner) noexcept -> PyObjectPtr
{
    auto* clsObj { (owner != nullptr && owner != PyNone()) ? owner : (inst != nullptr ? reinterpret_cast<PyObjectPtr>(inst->obType) : nullptr) };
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
    tpFlagsDefault,
    "Zero-frame native classmethod for Interaction.is_affordance_available.",
    nullptr, nullptr, nullptr,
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

/** @brief FastHasBuildBuyTag 核心执行体。 */
[[nodiscard]] auto ExecHasBuildBuyTag(
    PyObjectPtr,
    PyObjectPtr selfObj,
    PyObjectPtr args,
    PyObjectPtr
) noexcept -> PyObjectPtr
{
    const auto nTags { PyTuple_Size(args) };
    if (nTags <= 0)
        return PyBool_FromLong(0);

    auto bbTagsRef { PyRef::Adopt(PyObject_GetAttr(selfObj, GetEvalAttrs().attrBuildBuyTags)) };
    if (!bbTagsRef)
        return nullptr;

    auto* bbTags { bbTagsRef.Get() };
    if (IsAnySetObject(bbTags))
    {
        if (PySet_Size(bbTags) == 0)
            return PyBool_FromLong(0);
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

/** @brief FastHasBuildBuyTag 非绑定调用。 */
[[nodiscard]] auto FastHasBuildBuyTagCall(PyObjectPtr selfObj, PyObjectPtr args, PyObjectPtr kwargs) noexcept -> PyObjectPtr
{
    const auto nArgs { PyTuple_Size(args) };
    if (nArgs < 1)
    {
        PyErr_SetString(PyExc_TypeError, "has_build_buy_tag() missing self argument.");
        return nullptr;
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

    if (!TryFastExtractDouble(xObj, outX) || !TryFastExtractDouble(yObj, outY))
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
    if (PyTuple_Size(args) != 1 || (kwargs != nullptr && PyDict_Size(kwargs) != 0))
        return ForwardWithSelf(descr->origGetFn, selfObj, args, kwargs);

    double val {};
    if (!TryFastExtractDouble(PyTuple_GetItem(args, 0), val))
        return ForwardWithSelf(descr->origGetFn, selfObj, args, kwargs);

    auto ptsRef { PyRef::Adopt(PyObject_GetAttr(selfObj, GetEvalAttrs().attrPoints)) };
    if (!ptsRef)
        return nullptr;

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

/** @brief FastLinearCurveGet 析构。 */
auto FastLinearCurveGetDealloc(PyObjectPtr selfObj) noexcept -> void
{
    auto* self { reinterpret_cast<RawPtr<FastLinearCurveGetObject>>(selfObj) };
    PyDecRef(self->origGetFn);
    PyObject_Free(selfObj);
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
    tpFlagsDefault,
    "Pure-double register native evaluator for sims4.math.LinearCurve.get.",
    nullptr, nullptr, nullptr,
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

/** @brief FastSatisfiesDesire 核心执行体。 */
[[nodiscard]] auto ExecSatisfiesDesire(
    PyObjectPtr,
    PyObjectPtr selfObj,
    PyObjectPtr args,
    PyObjectPtr
) noexcept -> PyObjectPtr
{
    if (PyTuple_Size(args) != 1)
    {
        PyErr_SetString(PyExc_TypeError, "_satisfies_active_desire() requires exactly 1 argument (aop).");
        return nullptr;
    }
    const auto& attrs { GetEvalAttrs() };
    auto* aop { PyTuple_GetItem(args, 0) };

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

/** @brief FastSatisfiesDesire 非绑定调用。 */
[[nodiscard]] auto FastSatisfiesDesireCall(PyObjectPtr selfObj, PyObjectPtr args, PyObjectPtr kwargs) noexcept -> PyObjectPtr
{
    if (PyTuple_Size(args) != 2)
    {
        PyErr_SetString(PyExc_TypeError, "_satisfies_active_desire() requires (self, aop).");
        return nullptr;
    }
    auto* inst { PyTuple_GetItem(args, 0) };
    auto subArgs { PyRef::Adopt(MakeSingletonTuple(PyTuple_GetItem(args, 1))) };
    if (!subArgs)
        return nullptr;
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

/** @brief FastEventProcessTest 核心执行体。 */
[[nodiscard]] auto ExecEventProcessTest(
    PyObjectPtr descrObj,
    PyObjectPtr selfObj,
    PyObjectPtr args,
    PyObjectPtr kwargs
) noexcept -> PyObjectPtr
{
    auto* descr { reinterpret_cast<RawPtr<FastEventProcessTestObject>>(descrObj) };
    const auto& attrs { GetEvalAttrs() };
    const auto nArgs { PyTuple_Size(args) };

    if (nArgs >= 2)
    {
        // 判断 custom_keys 是否为空（位置第 3 参或 kwargs['custom_keys']）
        auto hasCustomKeys { false };
        if (nArgs >= 3)
        {
            const auto ckTruth { PyObject_IsTrue(PyTuple_GetItem(args, 2)) };
            if (ckTruth < 0)
                return nullptr;
            hasCustomKeys = (ckTruth != 0);
        }
        else if (kwargs != nullptr)
        {
            auto* ckObj { PyDict_GetItem(kwargs, attrs.attrCustomKeys) };
            if (ckObj != nullptr)
            {
                const auto ckTruth { PyObject_IsTrue(ckObj) };
                if (ckTruth < 0)
                    return nullptr;
                hasCustomKeys = (ckTruth != 0);
            }
        }

        if (!hasCustomKeys)
        {
            auto cbMapRef { PyRef::Adopt(PyObject_GetAttr(selfObj, attrs.attrTestEventCallbackMap)) };
            if (!cbMapRef)
                return nullptr;
            if (PyType_IsSubtype(cbMapRef.Get()->obType, &PyDict_Type) != 0)
            {
                auto keyTup { PyRef::Adopt(PyTuple_New(2)) };
                if (!keyTup)
                    return nullptr;
                auto* evType { PyTuple_GetItem(args, 1) };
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

    return ForwardWithSelf(descr->origFn, selfObj, args, kwargs);
}

/** @brief FastEventProcessTest 析构。 */
auto FastEventProcessTestDealloc(PyObjectPtr selfObj) noexcept -> void
{
    auto* self { reinterpret_cast<RawPtr<FastEventProcessTestObject>>(selfObj) };
    PyClear(self->origFn);
    PyObject_Free(selfObj);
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
    tpFlagsDefault,
    "Zero-subscriber fast-path for EventManagerService._process_test_event.",
    nullptr, nullptr, nullptr,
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
