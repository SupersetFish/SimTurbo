# -*- coding: utf-8 -*-
"""
SimTurbo L2.4 通用热路径加速模块:
  1. sims4.callback_utils.CallableTestList.__call__ -> C++23 零切片/零生成器/栈快照原生描述符
     （解决实机 20s 528,947 次调用 / 7.220s = 34.0% 总 CPU 热点）；
  2. postures.posture.Posture.is_valid_target -> 延迟构造 DoubleObjectResolver + global_validator is None 零分配快路径 + 4096 扩容缓存
     （解决实机 20s 402,805 次调用 / 3.174s 热点）；
  3. postures.posture.Posture.is_valid_transition -> 消除 <genexpr> 生成器；
  4. objects.base_object.BaseObject.ref & interactions.aop.AffordanceObjectPair.target
     -> callback is None 时直接 weakref.ref(self)，跳过 167 万次 protected_callback(None) 包装；
  5. sims4.collections.enumdict.items -> C++23 原生扫描返回 C list_iterator（解决 211 万次 Python 生成器热点）；
  6. [L2.4] sims.sim.Sim.sim_info -> C++23 单跳零帧原生描述符（306 万次/20s，完整透传 setter/update_rig）；
  7. [L2.4] sims.sim_info_mixin.HasSimInfoBasicMixin.species/.age + SimInfoBaseWrapper.age._get
     -> C++23 两跳/三跳零帧直通 + 256 槽 O(1) Age 枚举直映表（消灭 160 万次 species + 55 万次 age + 57 万次 enum.__call__，保留 Field 本体不动）；
  8. [L2.4] event_testing.tests.CompoundTestList.run_tests -> C++23 双层短路循环 + TestResult.TRUE 指针直比（42.7 万次 / 2.687s + 268 万次 __bool__）。
  注：postures.posture_specs.PostureOperationBodyTransition 为游戏 Cython cdef 扩展类型，已由官方编译为原生 C，不做 monkey-patch。
"""
import functools
import weakref

from simturbo_l1.config import CONFIG
from simturbo_l1.native_bridge import get_loaded_native, get_native

_INSTALLED = False
_ACTIVE_MODE = "OFF"  # "OFF" | "PY" | "NATIVE"
_AOP_ID_HOOKED = False
_ORIG = {}
_OWNED_SLOTS = {}  # (id(owner), attr_name) -> installed descriptor/callable（防热切/关闭抹除后加载第三方 Mod）

_WEAKREF_REF = weakref.ref
_MISSING = object()
_IS_VALID_TARGET_MAXSIZE = 4096


def _make_fast_callable_test_list_py():
    def _fast_call(self, *args, **kwargs):
        n = len(self)
        if n == 0:
            return True
        if n == 1:
            return bool(self[0](*args, **kwargs))
        for fn in tuple(self):
            if not fn(*args, **kwargs):
                return False
        return True

    _fast_call._simturbo_hotpath_owned = True
    return _fast_call


def _make_fast_is_valid_target(caches_mod, double_resolver_cls):
    cache = {}
    cache_get = cache.get
    cache_clear = cache.clear
    ver_box = [caches_mod.global_cache_version]
    _missing = _MISSING
    _maxsize = _IS_VALID_TARGET_MAXSIZE

    def is_valid_target(cls, sim, target):
        if sim is target:
            return False
        gv_fn = cls.global_validator
        if gv_fn is None:
            # 绝大多数 Posture 无 global_validator：零对象分配、零缓存抖动直判！
            if target is not None and target.is_sim and target.is_hidden():
                return False
            return True

        if not caches_mod.skip_cache:
            gv = caches_mod.global_cache_version
            if gv != ver_box[0]:
                cache_clear()
                ver_box[0] = gv
            key = (cls, sim, target)
            hit = cache_get(key, _missing)
            if hit is not _missing:
                return hit

            resolver = double_resolver_cls(sim, target)
            if not gv_fn(resolver):
                res = False
            elif target is not None and target.is_sim and target.is_hidden():
                res = False
            else:
                res = True

            if len(cache) >= _maxsize:
                try:
                    del cache[next(iter(cache))]
                except Exception:
                    pass
            cache[key] = res
            return res

        resolver = double_resolver_cls(sim, target)
        if not gv_fn(resolver):
            return False
        if target is not None and target.is_sim and target.is_hidden():
            return False
        return True

    is_valid_target._simturbo_hotpath_owned = True
    is_valid_target.cache = cache
    try:
        caches_mod.all_cached_functions.add(is_valid_target)
    except Exception:
        pass
    return classmethod(is_valid_target)


def _make_fast_is_valid_transition():
    def is_valid_transition(cls, destination_posture_type, resolver):
        transition_data = cls._posture_transitions.get((cls, destination_posture_type))
        if transition_data is None:
            return False
        validators = transition_data.validators
        if validators:
            for validator in validators:
                if not validator(resolver):
                    return False
        return True

    is_valid_transition._simturbo_hotpath_owned = True
    return classmethod(is_valid_transition)


def _make_fast_body_transition_validate(single_resolver_cls, sims4_math, routing_mod):
    _vec3 = sims4_math.Vector3
    _transform = sims4_math.Transform
    _hit_imp = routing_mod.RAYCAST_HIT_TYPE_IMPASSABLE
    _hit_los_imp = routing_mod.RAYCAST_HIT_TYPE_LOS_IMPASSABLE

    def validate(self, node, sim, var_map, original_body_target=None):
        sim_species = sim.species
        disallowed = self._disallowed_ages
        if sim_species in disallowed and sim.sim_info.age in disallowed[sim_species]:
            return False
        if sim_species not in self._species_to_aops:
            return False

        node_body_target = original_body_target if original_body_target is not None else node.get_body_target()
        if not node.get_body_posture().is_valid_target(sim, node_body_target):
            return False

        body_target = self.target
        dst_pt = self.posture_type
        if not dst_pt.is_valid_target(sim, body_target):
            return False

        src_pt = node.body.posture_type
        transition_data = src_pt._posture_transitions.get((src_pt, dst_pt))
        if transition_data is None:
            return False
        validators = transition_data.validators
        if validators:
            resolver = single_resolver_cls(sim.sim_info, body_target, "BodyTransitionSpec")
            for validator in validators:
                if not validator(resolver):
                    return False

        if body_target is None:
            return True

        for supported_posture_info in body_target.supported_posture_types:
            if supported_posture_info.posture_type is not dst_pt:
                continue
            required_clearance = supported_posture_info.required_clearance
            if required_clearance is None:
                continue
            bt_trans = body_target.transform
            t_vec = bt_trans.transform_vector(_vec3(0, 0, required_clearance))
            new_trans = _transform(bt_trans.translation + t_vec, bt_trans.orientation)
            result, _ = body_target.check_line_of_sight(new_trans, verbose=True)
            if result == _hit_imp or result == _hit_los_imp:
                return False

        next_body_target = node_body_target
        if next_body_target is not None:
            if body_target.is_sim:
                if not next_body_target.is_connected(body_target, ignore_all_objects=True):
                    return False
            elif next_body_target.is_sim:
                if not body_target.is_connected(next_body_target, ignore_all_objects=True):
                    return False
        return True

    validate._simturbo_hotpath_owned = True
    return validate


def _make_fast_base_ref(protected_callback_cls):
    _wref = _WEAKREF_REF

    def fast_ref(self, callback=None):
        if callback is None:
            return _wref(self)
        return _wref(self, protected_callback_cls(callback))

    fast_ref._simturbo_hotpath_owned = True
    return fast_ref


def _make_fast_aop_target_property(orig_prop, fast_base_ref):
    _wref = _WEAKREF_REF
    _obj_getattro = object.__getattribute__
    orig_fget = orig_prop.fget

    def fast_fget(self):
        t = self._target
        return t() if t else None

    def fast_fset(self, target):
        if target is None:
            self._target = None
            return
        t_cls = type(target)
        if t_cls.__getattribute__ is _obj_getattro:
            t_dict = getattr(target, "__dict__", None)
            if not (isinstance(t_dict, dict) and "ref" in t_dict):
                for base_cls in t_cls.__mro__:
                    if "ref" in base_cls.__dict__:
                        if base_cls.__dict__["ref"] is fast_base_ref:
                            self._target = _wref(target)
                            return
                        break
        self._target = target.ref()

    return property(fast_fget if orig_fget is not None else None, fast_fset, orig_prop.fdel)


def _safe_setattr(owner, attr_name, value):
    """安全设置类属性；若遇 Cython cdef/内建不可变扩展类型则静默跳过，绝不抛出 TypeError。"""
    if owner is None:
        return False
    try:
        setattr(owner, attr_name, value)
        return True
    except TypeError:
        return False


def _get_raw_attr(owner, attr_name):
    """零描述符触发读取 owner 自有属性（优先 __dict__，兼顾类与 Field 实例）。"""
    d = getattr(owner, "__dict__", None)
    if d is not None:
        try:
            if attr_name in d:
                return d[attr_name]
        except Exception:
            pass
    return getattr(owner, attr_name, _MISSING)


def _is_owned_slot_current(owner, attr_name):
    if owner is None:
        return False
    slot_key = (id(owner), attr_name)
    installed_val = _OWNED_SLOTS.get(slot_key, _MISSING)
    if installed_val is _MISSING:
        return False
    return _get_raw_attr(owner, attr_name) is installed_val


def _safe_swap_attr(owner, attr_name, orig_val, new_val):
    """带所有权身份守卫的属性替换：若槽位已被后加载第三方 Mod 覆写/包装则绝不覆盖抹除。"""
    if owner is None:
        return False
    slot_key = (id(owner), attr_name)
    expected = _OWNED_SLOTS.get(slot_key, orig_val)
    cur = _get_raw_attr(owner, attr_name)
    if cur is not expected:
        return False
    if cur is new_val:
        if new_val is orig_val:
            _OWNED_SLOTS.pop(slot_key, None)
        else:
            _OWNED_SLOTS[slot_key] = new_val
        return True
    if _safe_setattr(owner, attr_name, new_val):
        if new_val is orig_val:
            _OWNED_SLOTS.pop(slot_key, None)
        else:
            _OWNED_SLOTS[slot_key] = new_val
        return True
    return False


def _safe_restore_attr(owner, attr_name, orig_val):
    """带所有权身份守卫的属性还原：仅当当前属性严格为本模组所装对象时才还原，保护后加载第三方 Mod 钩子链。"""
    if owner is None:
        return False
    slot_key = (id(owner), attr_name)
    installed_val = _OWNED_SLOTS.get(slot_key, _MISSING)
    if installed_val is _MISSING:
        return False
    if _get_raw_attr(owner, attr_name) is not installed_val:
        return False
    if _safe_setattr(owner, attr_name, orig_val):
        _OWNED_SLOTS.pop(slot_key, None)
        return True
    return False


def _is_vanilla_ea_func(fn, owner_cls, expected_mod):
    """校验函数为未遭先加载第三方 Mod（含 @functools.wraps）改写的 EA 原版实现。"""
    if fn is None or not callable(fn):
        return False
    if getattr(fn, "__wrapped__", None) is not None:
        return False
    fn_mod = str(getattr(fn, "__module__", "") or "")
    owner_mod = str(getattr(owner_cls, "__module__", "") or "")
    allowed = {expected_mod}
    if owner_mod:
        allowed.add(owner_mod)
    return bool(fn_mod) and (fn_mod in allowed)


def _is_vanilla_ea_attr(raw_desc, owner_cls, expected_mod, kind="func"):
    """按 EA 原始描述符形态做同源校验，先加载第三方 Mod 改写/包装的单项自动优雅让权。"""
    if raw_desc is None:
        return False
    if kind == "func":
        return _is_vanilla_ea_func(raw_desc, owner_cls, expected_mod)
    if kind == "classmethod":
        if not isinstance(raw_desc, classmethod):
            return False
        return _is_vanilla_ea_func(raw_desc.__func__, owner_cls, expected_mod)
    if kind == "staticmethod":
        fn = raw_desc.__func__ if isinstance(raw_desc, staticmethod) else raw_desc
        return _is_vanilla_ea_func(fn, owner_cls, expected_mod)
    if kind == "property":
        if type(raw_desc) is not property or raw_desc.fget is None:
            return False
        if not _is_vanilla_ea_func(raw_desc.fget, owner_cls, expected_mod):
            return False
        if raw_desc.fset is not None and not _is_vanilla_ea_func(raw_desc.fset, owner_cls, expected_mod):
            return False
        return True
    if kind == "classproperty":
        fget = getattr(raw_desc, "fget", None)
        return fget is not None and _is_vanilla_ea_func(fget, owner_cls, expected_mod)
    if kind == "flexmethod":
        if getattr(raw_desc, "__wrapped__", None) is not None:
            return False
        inner = getattr(raw_desc, "__wrapped_method__", None)
        return _is_vanilla_ea_func(inner, owner_cls, expected_mod)
    if kind == "cached_classmethod":
        if not isinstance(raw_desc, classmethod):
            return False
        wrapper = raw_desc.__func__
        code = getattr(wrapper, "__code__", None)
        closure = getattr(wrapper, "__closure__", None)
        if code is None or not closure or code.co_freevars != ("debug_cache", "fn", "key_fn", "maxsize", "wrapper"):
            return False
        try:
            if closure[0].cell_contents:
                return False
            return _is_vanilla_ea_func(closure[1].cell_contents, owner_cls, expected_mod)
        except Exception:
            return False
    return False


def _extract_shared_participant_types(shared_fn, participant_type_cls):
    """
    [L3.0] 动态反汇编 EA Resolver.get_particpants_shared 字节码，精确提取当前游戏版本
    处理的全部共享 ParticipantType 枚举集合（未来游戏更新新增共享类型自动适配，零硬编码）。
    """
    import dis

    code = getattr(shared_fn, "__code__", None)
    if code is None or participant_type_cls is None:
        return None
    try:
        ins = list(dis.get_instructions(code))
        found = set()
        for i in range(len(ins) - 1):
            if ins[i].opname == "LOAD_GLOBAL" and ins[i].argval == "ParticipantType" and ins[i + 1].opname == "LOAD_ATTR":
                attr = ins[i + 1].argval
                val = getattr(participant_type_cls, attr, None)
                if val is not None:
                    found.add(val)
        return frozenset(found) if found else None
    except Exception:
        return None


def apply_state():
    """根据当前 CONFIG 状态动态启用 L2.3 原生/Python 热路径或 100% 无损还原。"""
    global _ACTIVE_MODE, _AOP_ID_HOOKED
    if not _INSTALLED:
        return

    if not CONFIG.is_active("hotpath_accel"):
        if _ACTIVE_MODE != "OFF":
            restore_orig()
        return

    native_mod = get_native()
    want_native = (native_mod is not None)
    target_mode = "NATIVE" if want_native else "PY"
    if _ACTIVE_MODE == target_mode:
        return

    try:
        applied = 0
        # 1. CallableTestList.__call__
        ctl_cls = _ORIG.get("CallableTestList")
        if ctl_cls is not None and "CallableTestList_call" in _ORIG:
            impl = (
                native_mod.make_fast_callable_test_list_call()
                if (want_native and hasattr(native_mod, "make_fast_callable_test_list_call"))
                else _make_fast_callable_test_list_py()
            )
            if _safe_swap_attr(ctl_cls, "__call__", _ORIG["CallableTestList_call"], impl):
                applied += 1

        # 2. enumdict.items
        ed_cls = _ORIG.get("enumdict")
        if ed_cls is not None and "enumdict_items" in _ORIG:
            if want_native and hasattr(native_mod, "make_fast_enumdict_items"):
                if _safe_swap_attr(ed_cls, "items", _ORIG["enumdict_items"], native_mod.make_fast_enumdict_items()):
                    applied += 1
            else:
                _safe_restore_attr(ed_cls, "items", _ORIG["enumdict_items"])

        # 3. Posture.is_valid_target & is_valid_transition
        posture_cls = _ORIG.get("Posture")
        if posture_cls is not None:
            if "Posture_is_valid_target" in _ORIG and "fast_is_valid_target" in _ORIG:
                if _safe_swap_attr(posture_cls, "is_valid_target", _ORIG["Posture_is_valid_target"], _ORIG["fast_is_valid_target"]):
                    applied += 1
            if "Posture_is_valid_transition" in _ORIG and "fast_is_valid_transition" in _ORIG:
                if _safe_swap_attr(posture_cls, "is_valid_transition", _ORIG["Posture_is_valid_transition"], _ORIG["fast_is_valid_transition"]):
                    applied += 1

        # 4. BaseObject.ref & AffordanceObjectPair.target
        bo_cls = _ORIG.get("BaseObject")
        if bo_cls is not None and "BaseObject_ref" in _ORIG and "fast_base_ref" in _ORIG:
            if _safe_swap_attr(bo_cls, "ref", _ORIG["BaseObject_ref"], _ORIG["fast_base_ref"]):
                applied += 1
        aop_cls = _ORIG.get("AffordanceObjectPair")
        if aop_cls is not None and "AffordanceObjectPair_target" in _ORIG and "fast_aop_target" in _ORIG:
            if _safe_swap_attr(aop_cls, "target", _ORIG["AffordanceObjectPair_target"], _ORIG["fast_aop_target"]):
                applied += 1

        # 5. [L2.4] Sim.sim_info（单跳零帧原生属性描述符，100% 透传原 setter）
        sim_cls = _ORIG.get("Sim")
        if sim_cls is not None and "Sim_sim_info" in _ORIG:
            orig_si_prop = _ORIG["Sim_sim_info"]
            if want_native and hasattr(native_mod, "make_fast_attr_property"):
                impl = native_mod.make_fast_attr_property(
                    "_sim_info", orig_si_prop.fget, orig_si_prop.fset
                )
                if _safe_swap_attr(sim_cls, "sim_info", orig_si_prop, impl):
                    applied += 1
            else:
                _safe_restore_attr(sim_cls, "sim_info", orig_si_prop)

        # 6. [L2.4] HasSimInfoBasicMixin.species / .age + SimInfoBaseWrapper.age._get
        mixin_cls = _ORIG.get("HasSimInfoBasicMixin")
        if mixin_cls is not None and "Mixin_species" in _ORIG:
            orig_sp_prop = _ORIG["Mixin_species"]
            if want_native and hasattr(native_mod, "make_fast_chained_attr_descr"):
                impl = native_mod.make_fast_chained_attr_descr(
                    "_sim_info", "_species", orig_sp_prop.fget
                )
                if _safe_swap_attr(mixin_cls, "species", orig_sp_prop, impl):
                    applied += 1
            else:
                _safe_restore_attr(mixin_cls, "species", orig_sp_prop)

        age_enum = _ORIG.get("Age")
        if mixin_cls is not None and "Mixin_age" in _ORIG and age_enum is not None:
            orig_age_prop = _ORIG["Mixin_age"]
            if want_native and hasattr(native_mod, "make_fast_sim_enum_descr"):
                impl = native_mod.make_fast_sim_enum_descr(
                    "_sim_info", "_base", "age", age_enum, orig_age_prop.fget
                )
                if _safe_swap_attr(mixin_cls, "age", orig_age_prop, impl):
                    applied += 1
            else:
                _safe_restore_attr(mixin_cls, "age", orig_age_prop)

        age_field = _ORIG.get("SimInfoBaseWrapper_age_field")
        if age_field is not None and "SimInfoBaseWrapper_age_get" in _ORIG and age_enum is not None:
            orig_field_get = _ORIG["SimInfoBaseWrapper_age_get"]
            if want_native and hasattr(native_mod, "make_fast_base_enum_getter"):
                impl = native_mod.make_fast_base_enum_getter(
                    age_enum, "_base", "age", orig_field_get
                )
                if _safe_swap_attr(age_field, "_get", orig_field_get, impl):
                    applied += 1
            else:
                _safe_restore_attr(age_field, "_get", orig_field_get)

        # 7. [L2.4] CompoundTestList.run_tests（双层 OR/AND 短路 C 引擎 + TestResult.TRUE 指针直比）
        ctl_test_cls = _ORIG.get("CompoundTestList")
        tr_cls = _ORIG.get("TestResult")
        if ctl_test_cls is not None and tr_cls is not None and "CompoundTestList_run_tests" in _ORIG:
            orig_rt = _ORIG["CompoundTestList_run_tests"]
            if want_native and hasattr(native_mod, "make_fast_compound_test_list_run"):
                impl = native_mod.make_fast_compound_test_list_run(tr_cls.TRUE, tr_cls, orig_rt)
                if _safe_swap_attr(ctl_test_cls, "run_tests", orig_rt, impl):
                    applied += 1
            else:
                _safe_restore_attr(ctl_test_cls, "run_tests", orig_rt)

        # 8. [L3.0] Resolver._get_participants_base + get_particpants_shared (O(1) 共享枚举守卫)
        res_cls = _ORIG.get("Resolver")
        shared_set = _ORIG.get("SharedParticipantTypes")
        if res_cls is not None and shared_set and "Resolver_shared_fn" in _ORIG:
            res_part = _ORIG.get("RESOLVER_PARTICIPANT")
            orig_shared_fn = _ORIG["Resolver_shared_fn"]
            if want_native and hasattr(native_mod, "make_fast_shared_participants"):
                if "Resolver_get_part_base" in _ORIG:
                    impl_base = native_mod.make_fast_shared_participants(res_part, shared_set, orig_shared_fn, 0)
                    if _safe_swap_attr(res_cls, "_get_participants_base", _ORIG["Resolver_get_part_base"], impl_base):
                        applied += 1
                if "Resolver_get_part_shared" in _ORIG:
                    impl_static = native_mod.make_fast_shared_participants(res_part, shared_set, orig_shared_fn, 1)
                    if _safe_swap_attr(res_cls, "get_particpants_shared", _ORIG["Resolver_get_part_shared"], staticmethod(impl_static)):
                        applied += 1
            else:
                if "Resolver_get_part_base" in _ORIG:
                    _safe_restore_attr(res_cls, "_get_participants_base", _ORIG["Resolver_get_part_base"])
                if "Resolver_get_part_shared" in _ORIG:
                    _safe_restore_attr(res_cls, "get_particpants_shared", _ORIG["Resolver_get_part_shared"])

        # 9. [L3.0] DoubleObjectResolver.get_participants（零帧 Actor/Object/TargetSim 直出）
        dbl_res_cls = _ORIG.get("DoubleObjectResolver")
        if dbl_res_cls is not None and "DoubleObj_get_part" in _ORIG:
            orig_dbl_gp = _ORIG["DoubleObj_get_part"]
            if want_native and hasattr(native_mod, "make_fast_double_obj_get_participants"):
                impl = native_mod.make_fast_double_obj_get_participants(
                    _ORIG["RESOLVER_PARTICIPANT"],
                    _ORIG["FROM_EVENT_DATA"],
                    _ORIG["DoubleObj_source_set"],
                    _ORIG["DoubleObj_target_set"],
                    orig_dbl_gp,
                )
                if _safe_swap_attr(dbl_res_cls, "get_participants", orig_dbl_gp, impl):
                    applied += 1
            else:
                _safe_restore_attr(dbl_res_cls, "get_participants", orig_dbl_gp)

        # 10. [L3.0] Resolver.__call__（零帧调度 + DoubleObjectResolver 四帧合一内联直通）
        if res_cls is not None and "Resolver_call" in _ORIG:
            orig_rc = _ORIG["Resolver_call"]
            if want_native and hasattr(native_mod, "make_fast_resolver_call"):
                impl = native_mod.make_fast_resolver_call(
                    _ORIG["resolver_mod_dict"],
                    _ORIG["SINGLE_TYPES"],
                    orig_rc,
                    dbl_res_cls,
                    _ORIG.get("RESOLVER_PARTICIPANT"),
                    _ORIG.get("FROM_EVENT_DATA"),
                    _ORIG.get("DoubleObj_source_set"),
                    _ORIG.get("DoubleObj_target_set"),
                )
                if _safe_swap_attr(res_cls, "__call__", orig_rc, impl):
                    applied += 1
            else:
                _safe_restore_attr(res_cls, "__call__", orig_rc)

        # 11. [L3.0] TestSetInstance.__new__（零帧直连 CompoundTestList.run_tests）
        tsi_cls = _ORIG.get("TestSetInstance")
        if tsi_cls is not None and tr_cls is not None and "TestSetInstance_new_fn" in _ORIG:
            if want_native and hasattr(native_mod, "make_fast_test_set_new"):
                impl = native_mod.make_fast_test_set_new(tr_cls, tr_cls.TRUE, _ORIG["TestSetInstance_new_fn"])
                if _safe_swap_attr(tsi_cls, "__new__", _ORIG["TestSetInstance_new_raw"], staticmethod(impl)):
                    applied += 1
            else:
                _safe_restore_attr(tsi_cls, "__new__", _ORIG["TestSetInstance_new_raw"])

        # 12. [L3.0] sims4.utils.classproperty.__get__ + Interaction.commodity_flags（零帧 frozenset 直出）
        cp_cls = _ORIG.get("classproperty")
        if cp_cls is not None and "classproperty_get" in _ORIG:
            if want_native and hasattr(native_mod, "make_fast_classproperty_get"):
                if _safe_swap_attr(cp_cls, "__get__", _ORIG["classproperty_get"], native_mod.make_fast_classproperty_get()):
                    applied += 1
            else:
                _safe_restore_attr(cp_cls, "__get__", _ORIG["classproperty_get"])

        inter_cls = _ORIG.get("Interaction")
        if inter_cls is not None and "Interaction_commodity_flags" in _ORIG:
            if want_native and hasattr(native_mod, "make_fast_frozenset_classprop"):
                if _safe_swap_attr(inter_cls, "commodity_flags", _ORIG["Interaction_commodity_flags"], native_mod.make_fast_frozenset_classprop("_commodity_flags")):
                    applied += 1
            else:
                _safe_restore_attr(inter_cls, "commodity_flags", _ORIG["Interaction_commodity_flags"])

        # 13. [L3.0] Interaction.is_affordance_available（零帧类方法描述符）
        expected_is_avail = _ORIG.get("Interaction_is_avail_fn")
        if inter_cls is not None and "Interaction_is_avail_fn" in _ORIG:
            if want_native and hasattr(native_mod, "make_fast_is_affordance_available"):
                impl = native_mod.make_fast_is_affordance_available(_ORIG["Interaction_is_avail_fn"])
                if _safe_swap_attr(inter_cls, "is_affordance_available", _ORIG["Interaction_is_avail_raw"], impl):
                    expected_is_avail = impl
                    applied += 1
            else:
                _safe_restore_attr(inter_cls, "is_affordance_available", _ORIG["Interaction_is_avail_raw"])

        # 14. [L3.0] Definition.has_build_buy_tag（零 set 分配标签查表）
        def_cls = _ORIG.get("Definition")
        if def_cls is not None and "Definition_has_bb_tag" in _ORIG:
            if want_native and hasattr(native_mod, "make_fast_has_build_buy_tag"):
                if _safe_swap_attr(def_cls, "has_build_buy_tag", _ORIG["Definition_has_bb_tag"], native_mod.make_fast_has_build_buy_tag()):
                    applied += 1
            else:
                _safe_restore_attr(def_cls, "has_build_buy_tag", _ORIG["Definition_has_bb_tag"])

        # 15. [L3.0] sims4.math.LinearCurve.get（纯双精度寄存器线性插值）
        lc_cls = _ORIG.get("LinearCurve")
        if lc_cls is not None and "LinearCurve_get" in _ORIG:
            if want_native and hasattr(native_mod, "make_fast_linear_curve_get"):
                impl = native_mod.make_fast_linear_curve_get(_ORIG["LinearCurve_get"])
                if _safe_swap_attr(lc_cls, "get", _ORIG["LinearCurve_get"], impl):
                    applied += 1
            else:
                _safe_restore_attr(lc_cls, "get", _ORIG["LinearCurve_get"])

        # 16. [L3.0] _SuperInteractionAutonomy._satisfies_active_desire（零分配交集判定）
        sia_cls = _ORIG.get("_SuperInteractionAutonomy")
        if sia_cls is not None and "SIA_satisfies_desire" in _ORIG:
            if want_native and hasattr(native_mod, "make_fast_satisfies_active_desire"):
                if _safe_swap_attr(sia_cls, "_satisfies_active_desire", _ORIG["SIA_satisfies_desire"], native_mod.make_fast_satisfies_active_desire()):
                    applied += 1
            else:
                _safe_restore_attr(sia_cls, "_satisfies_active_desire", _ORIG["SIA_satisfies_desire"])

        # 17. [L3.0] EventManagerService._process_test_event（零监听快路径）
        ems_cls = _ORIG.get("EventManagerService")
        if ems_cls is not None and "EMS_process_test_event" in _ORIG:
            if want_native and hasattr(native_mod, "make_fast_event_process_test_event"):
                impl = native_mod.make_fast_event_process_test_event(_ORIG["EMS_process_test_event"])
                if _safe_swap_attr(ems_cls, "_process_test_event", _ORIG["EMS_process_test_event"], impl):
                    applied += 1
            else:
                _safe_restore_attr(ems_cls, "_process_test_event", _ORIG["EMS_process_test_event"])

        # 18. [4.0] SuperInteraction.potential_interactions（统一 AOP ID 源 + 零生成器 C++23 AOP 构造管线）
        si_cls = _ORIG.get("SuperInteraction")
        aop_cls_4 = _ORIG.get("AffordanceObjectPair")
        if si_cls is not None and aop_cls_4 is not None and "SI_potential_interactions_fn" in _ORIG:
            if want_native and hasattr(native_mod, "make_fast_potential_interactions"):
                orig_id_gen = _ORIG.get("AffordanceObjectPair_get_next_aop_id")
                if orig_id_gen is not None and hasattr(native_mod, "next_aop_id") and hasattr(native_mod, "sync_aop_id_counter"):
                    if not _AOP_ID_HOOKED:
                        cur_uid = getattr(orig_id_gen, "next_uid", None)
                        if isinstance(cur_uid, int) and cur_uid >= 0:
                            native_mod.sync_aop_id_counter(cur_uid)
                    if _safe_swap_attr(aop_cls_4, "get_next_aop_id", orig_id_gen, staticmethod(native_mod.next_aop_id)):
                        _AOP_ID_HOOKED = True
                impl = native_mod.make_fast_potential_interactions(
                    aop_cls_4,
                    _ORIG["SOURCE_AUTONOMY"],
                    _ORIG["SI_potential_interactions_fn"],
                    _ORIG.get("SI_generate_aop_fn"),
                    _ORIG.get("fast_base_ref"),
                    _ORIG.get("AffordanceObjectPair_init"),
                    _ORIG.get("SI_can_rally_fn"),
                    _ORIG.get("InteractionContext_sim_prop"),
                )
                if _safe_swap_attr(si_cls, "potential_interactions", _ORIG["SI_potential_interactions_raw"], impl):
                    applied += 1
            else:
                if _AOP_ID_HOOKED and "AffordanceObjectPair_get_next_aop_id" in _ORIG:
                    orig_id_gen = _ORIG["AffordanceObjectPair_get_next_aop_id"]
                    if _is_owned_slot_current(aop_cls_4, "get_next_aop_id"):
                        loaded_native = get_loaded_native()
                        if loaded_native is not None and hasattr(loaded_native, "get_aop_id_counter") and hasattr(orig_id_gen, "next_uid"):
                            try:
                                orig_id_gen.next_uid = int(loaded_native.get_aop_id_counter())
                            except Exception:
                                pass
                        _safe_restore_attr(aop_cls_4, "get_next_aop_id", orig_id_gen)
                    _AOP_ID_HOOKED = False
                _safe_restore_attr(si_cls, "potential_interactions", _ORIG["SI_potential_interactions_raw"])

        # 19. [4.0] ScriptObject.super_affordances（静态过滤缓存 + 三阶段零帧 C 迭代器）
        so_cls = _ORIG.get("ScriptObject")
        if so_cls is not None and "ScriptObject_super_affordances_fn" in _ORIG:
            if want_native and hasattr(native_mod, "make_fast_super_affordances") and expected_is_avail is not None:
                impl = native_mod.make_fast_super_affordances(
                    _ORIG["ScriptObject_super_affordances_fn"],
                    expected_is_avail,
                )
                if _safe_swap_attr(so_cls, "super_affordances", _ORIG["ScriptObject_super_affordances_raw"], impl):
                    applied += 1
            else:
                _safe_restore_attr(so_cls, "super_affordances", _ORIG["ScriptObject_super_affordances_raw"])

        # 20. [4.0] PostureManifestEntry.intersect（不可变双参纯函数 8192 项 C 记忆化）
        pme_cls = _ORIG.get("PostureManifestEntry")
        if pme_cls is not None and "PME_intersect" in _ORIG:
            if want_native and hasattr(native_mod, "make_fast_pair_memo"):
                impl = native_mod.make_fast_pair_memo(_ORIG["PME_intersect"], 8192)
                if _safe_swap_attr(pme_cls, "intersect", _ORIG["PME_intersect"], impl):
                    applied += 1
            else:
                _safe_restore_attr(pme_cls, "intersect", _ORIG["PME_intersect"])

        _ACTIVE_MODE = target_mode
        CONFIG.record_stat("hotpath_accel_applied", applied)
    except Exception:
        CONFIG.record_error("hotpath_accel")
        restore_orig()


def restore_orig():
    global _ACTIVE_MODE, _AOP_ID_HOOKED
    ctl_cls = _ORIG.get("CallableTestList")
    if ctl_cls is not None and "CallableTestList_call" in _ORIG:
        _safe_restore_attr(ctl_cls, "__call__", _ORIG["CallableTestList_call"])

    ed_cls = _ORIG.get("enumdict")
    if ed_cls is not None and "enumdict_items" in _ORIG:
        _safe_restore_attr(ed_cls, "items", _ORIG["enumdict_items"])

    posture_cls = _ORIG.get("Posture")
    if posture_cls is not None:
        if "Posture_is_valid_target" in _ORIG:
            _safe_restore_attr(posture_cls, "is_valid_target", _ORIG["Posture_is_valid_target"])
        if "Posture_is_valid_transition" in _ORIG:
            _safe_restore_attr(posture_cls, "is_valid_transition", _ORIG["Posture_is_valid_transition"])

    bo_cls = _ORIG.get("BaseObject")
    if bo_cls is not None and "BaseObject_ref" in _ORIG:
        _safe_restore_attr(bo_cls, "ref", _ORIG["BaseObject_ref"])

    aop_cls = _ORIG.get("AffordanceObjectPair")
    if aop_cls is not None:
        if "AffordanceObjectPair_target" in _ORIG:
            _safe_restore_attr(aop_cls, "target", _ORIG["AffordanceObjectPair_target"])
        if _AOP_ID_HOOKED and "AffordanceObjectPair_get_next_aop_id" in _ORIG:
            orig_id_gen = _ORIG["AffordanceObjectPair_get_next_aop_id"]
            if _is_owned_slot_current(aop_cls, "get_next_aop_id"):
                loaded_native = get_loaded_native()
                if loaded_native is not None and hasattr(loaded_native, "get_aop_id_counter") and hasattr(orig_id_gen, "next_uid"):
                    try:
                        orig_id_gen.next_uid = int(loaded_native.get_aop_id_counter())
                    except Exception:
                        pass
                _safe_restore_attr(aop_cls, "get_next_aop_id", orig_id_gen)
            _AOP_ID_HOOKED = False

    sim_cls = _ORIG.get("Sim")
    if sim_cls is not None and "Sim_sim_info" in _ORIG:
        _safe_restore_attr(sim_cls, "sim_info", _ORIG["Sim_sim_info"])

    mixin_cls = _ORIG.get("HasSimInfoBasicMixin")
    if mixin_cls is not None:
        if "Mixin_species" in _ORIG:
            _safe_restore_attr(mixin_cls, "species", _ORIG["Mixin_species"])
        if "Mixin_age" in _ORIG:
            _safe_restore_attr(mixin_cls, "age", _ORIG["Mixin_age"])

    age_field = _ORIG.get("SimInfoBaseWrapper_age_field")
    if age_field is not None and "SimInfoBaseWrapper_age_get" in _ORIG:
        _safe_restore_attr(age_field, "_get", _ORIG["SimInfoBaseWrapper_age_get"])

    ctl_test_cls = _ORIG.get("CompoundTestList")
    if ctl_test_cls is not None and "CompoundTestList_run_tests" in _ORIG:
        _safe_restore_attr(ctl_test_cls, "run_tests", _ORIG["CompoundTestList_run_tests"])

    res_cls = _ORIG.get("Resolver")
    if res_cls is not None:
        if "Resolver_get_part_base" in _ORIG:
            _safe_restore_attr(res_cls, "_get_participants_base", _ORIG["Resolver_get_part_base"])
        if "Resolver_get_part_shared" in _ORIG:
            _safe_restore_attr(res_cls, "get_particpants_shared", _ORIG["Resolver_get_part_shared"])
        if "Resolver_call" in _ORIG:
            _safe_restore_attr(res_cls, "__call__", _ORIG["Resolver_call"])

    dbl_res_cls = _ORIG.get("DoubleObjectResolver")
    if dbl_res_cls is not None and "DoubleObj_get_part" in _ORIG:
        _safe_restore_attr(dbl_res_cls, "get_participants", _ORIG["DoubleObj_get_part"])

    tsi_cls = _ORIG.get("TestSetInstance")
    if tsi_cls is not None and "TestSetInstance_new_raw" in _ORIG:
        _safe_restore_attr(tsi_cls, "__new__", _ORIG["TestSetInstance_new_raw"])

    cp_cls = _ORIG.get("classproperty")
    if cp_cls is not None and "classproperty_get" in _ORIG:
        _safe_restore_attr(cp_cls, "__get__", _ORIG["classproperty_get"])

    inter_cls = _ORIG.get("Interaction")
    if inter_cls is not None:
        if "Interaction_commodity_flags" in _ORIG:
            _safe_restore_attr(inter_cls, "commodity_flags", _ORIG["Interaction_commodity_flags"])
        if "Interaction_is_avail_raw" in _ORIG:
            _safe_restore_attr(inter_cls, "is_affordance_available", _ORIG["Interaction_is_avail_raw"])

    def_cls = _ORIG.get("Definition")
    if def_cls is not None and "Definition_has_bb_tag" in _ORIG:
        _safe_restore_attr(def_cls, "has_build_buy_tag", _ORIG["Definition_has_bb_tag"])

    lc_cls = _ORIG.get("LinearCurve")
    if lc_cls is not None and "LinearCurve_get" in _ORIG:
        _safe_restore_attr(lc_cls, "get", _ORIG["LinearCurve_get"])

    sia_cls = _ORIG.get("_SuperInteractionAutonomy")
    if sia_cls is not None and "SIA_satisfies_desire" in _ORIG:
        _safe_restore_attr(sia_cls, "_satisfies_active_desire", _ORIG["SIA_satisfies_desire"])

    ems_cls = _ORIG.get("EventManagerService")
    if ems_cls is not None and "EMS_process_test_event" in _ORIG:
        _safe_restore_attr(ems_cls, "_process_test_event", _ORIG["EMS_process_test_event"])

    si_cls = _ORIG.get("SuperInteraction")
    if si_cls is not None and "SI_potential_interactions_raw" in _ORIG:
        _safe_restore_attr(si_cls, "potential_interactions", _ORIG["SI_potential_interactions_raw"])

    so_cls = _ORIG.get("ScriptObject")
    if so_cls is not None and "ScriptObject_super_affordances_raw" in _ORIG:
        _safe_restore_attr(so_cls, "super_affordances", _ORIG["ScriptObject_super_affordances_raw"])

    pme_cls = _ORIG.get("PostureManifestEntry")
    if pme_cls is not None and "PME_intersect" in _ORIG:
        _safe_restore_attr(pme_cls, "intersect", _ORIG["PME_intersect"])

    clear_hotpath_caches()

    _ACTIVE_MODE = "OFF"


def clear_hotpath_caches():
    """清空热路径缓存（包括 Posture.is_valid_target.cache 与已加载 C++ AOP 管线/PairMemo 缓存）。"""
    fast_ivt = _ORIG.get("fast_is_valid_target")
    if fast_ivt is not None:
        ivt_fn = getattr(fast_ivt, "__func__", fast_ivt)
        ivt_cache = getattr(ivt_fn, "cache", None)
        if ivt_cache is not None and hasattr(ivt_cache, "clear"):
            try:
                ivt_cache.clear()
            except Exception:
                pass

    native_mod = get_loaded_native()
    if native_mod is not None and hasattr(native_mod, "clear_aop_pipeline_caches"):
        try:
            native_mod.clear_aop_pipeline_caches()
        except Exception:
            pass


def install():
    global _INSTALLED
    if _INSTALLED:
        return
    _INSTALLED = True

    try:
        from sims4.callback_utils import CallableTestList, protected_callback
        _ORIG["protected_callback"] = protected_callback
        ctl_call = CallableTestList.__dict__.get("__call__")
        if _is_vanilla_ea_attr(ctl_call, CallableTestList, "sims4.callback_utils", "func"):
            _ORIG["CallableTestList"] = CallableTestList
            _ORIG["CallableTestList_call"] = ctl_call
    except Exception:
        pass

    try:
        from sims4.collections import enumdict
        ed_items = enumdict.__dict__.get("items")
        if _is_vanilla_ea_attr(ed_items, enumdict, "sims4.collections", "func"):
            _ORIG["enumdict"] = enumdict
            _ORIG["enumdict_items"] = ed_items
    except Exception:
        pass

    try:
        import caches
        from event_testing.resolver import DoubleObjectResolver
        from postures.posture import Posture
        _ORIG["Posture"] = Posture
        raw_ivt = Posture.__dict__.get("is_valid_target")
        if _is_vanilla_ea_attr(raw_ivt, Posture, "postures.posture", "cached_classmethod"):
            _ORIG["Posture_is_valid_target"] = raw_ivt
            _ORIG["fast_is_valid_target"] = _make_fast_is_valid_target(caches, DoubleObjectResolver)
        raw_ivtr = Posture.__dict__.get("is_valid_transition")
        if _is_vanilla_ea_attr(raw_ivtr, Posture, "postures.posture", "classmethod"):
            _ORIG["Posture_is_valid_transition"] = raw_ivtr
            _ORIG["fast_is_valid_transition"] = _make_fast_is_valid_transition()
    except Exception:
        pass

    try:
        from objects.base_object import BaseObject
        pc = _ORIG.get("protected_callback")
        raw_ref = BaseObject.__dict__.get("ref")
        if pc is not None and _is_vanilla_ea_attr(raw_ref, BaseObject, "objects.base_object", "func"):
            _ORIG["BaseObject"] = BaseObject
            _ORIG["BaseObject_ref"] = raw_ref
            fast_ref = _make_fast_base_ref(pc)
            _ORIG["fast_base_ref"] = fast_ref

            from interactions.aop import AffordanceObjectPair
            _ORIG["AffordanceObjectPair"] = AffordanceObjectPair
            orig_prop = AffordanceObjectPair.__dict__.get("target")
            if _is_vanilla_ea_attr(orig_prop, AffordanceObjectPair, "interactions.aop", "property"):
                _ORIG["AffordanceObjectPair_target"] = orig_prop
                _ORIG["fast_aop_target"] = _make_fast_aop_target_property(orig_prop, fast_ref)
    except Exception:
        pass

    # [L2.4] Sim.sim_info 原生单跳属性（仅拦截纯 EA 原版 property 且保留完整 setter）
    try:
        from sims.sim import Sim
        si_prop = Sim.__dict__.get("sim_info")
        if _is_vanilla_ea_attr(si_prop, Sim, "sims.sim", "property"):
            _ORIG["Sim"] = Sim
            _ORIG["Sim_sim_info"] = si_prop
    except Exception:
        pass

    # [L2.4] HasSimInfoBasicMixin.species / .age + SimInfoBaseWrapper.age._get（保留 Field 对象本体）
    try:
        from sims.sim_info_mixin import HasSimInfoBasicMixin
        from sims.sim_info_types import Age
        _ORIG["Age"] = Age
        _ORIG["HasSimInfoBasicMixin"] = HasSimInfoBasicMixin
        sp_prop = HasSimInfoBasicMixin.__dict__.get("species")
        if _is_vanilla_ea_attr(sp_prop, HasSimInfoBasicMixin, "sims.sim_info_mixin", "property") and sp_prop.fset is None:
            _ORIG["Mixin_species"] = sp_prop
        age_prop = HasSimInfoBasicMixin.__dict__.get("age")
        if _is_vanilla_ea_attr(age_prop, HasSimInfoBasicMixin, "sims.sim_info_mixin", "property") and age_prop.fset is None:
            _ORIG["Mixin_age"] = age_prop
    except Exception:
        pass

    try:
        from sims.sim_info_base_wrapper import SimInfoBaseWrapper
        from sims.sim_info_types import Age
        _ORIG.setdefault("Age", Age)
        age_field = SimInfoBaseWrapper.__dict__.get("age")
        age_get = getattr(age_field, "_get", None) if age_field is not None else None
        if age_field is not None and _is_vanilla_ea_func(age_get, SimInfoBaseWrapper, "sims.sim_info_base_wrapper"):
            _ORIG["SimInfoBaseWrapper_age_field"] = age_field
            _ORIG["SimInfoBaseWrapper_age_get"] = age_get
    except Exception:
        pass

    # [L2.4] CompoundTestList.run_tests（双层 OR/AND 原生短路）
    try:
        from event_testing.results import TestResult
        from event_testing.tests import CompoundTestList
        rt_fn = CompoundTestList.__dict__.get("run_tests")
        if _is_vanilla_ea_attr(rt_fn, CompoundTestList, "event_testing.tests", "func") and hasattr(TestResult, "TRUE"):
            _ORIG["CompoundTestList"] = CompoundTestList
            _ORIG["TestResult"] = TestResult
            _ORIG["CompoundTestList_run_tests"] = rt_fn
    except Exception:
        pass

    # [L3.0] Resolver.__call__ + _get_participants_base + get_particpants_shared + DoubleObjectResolver.get_participants
    try:
        import event_testing.resolver as resolver_mod
        from event_testing import test_constants
        from interactions import ParticipantType
        res_cls = getattr(resolver_mod, "Resolver", None)
        dbl_cls = getattr(resolver_mod, "DoubleObjectResolver", None)
        res_part = getattr(resolver_mod, "RESOLVER_PARTICIPANT", None)
        single_types = getattr(resolver_mod, "SINGLE_TYPES", None)
        from_ev = getattr(test_constants, "FROM_EVENT_DATA", None)
        if res_cls is not None and res_part is not None:
            _ORIG["Resolver"] = res_cls
            _ORIG["RESOLVER_PARTICIPANT"] = res_part
            _ORIG["FROM_EVENT_DATA"] = from_ev
            _ORIG["resolver_mod_dict"] = resolver_mod.__dict__
            if single_types is not None:
                _ORIG["SINGLE_TYPES"] = frozenset(single_types)
                rc = res_cls.__dict__.get("__call__")
                if _is_vanilla_ea_attr(rc, res_cls, "event_testing.resolver", "func"):
                    _ORIG["Resolver_call"] = rc
            raw_shared = res_cls.__dict__.get("get_particpants_shared")
            shared_fn = raw_shared.__func__ if isinstance(raw_shared, staticmethod) else raw_shared
            if _is_vanilla_ea_attr(raw_shared, res_cls, "event_testing.resolver", "staticmethod"):
                shared_set = _extract_shared_participant_types(shared_fn, ParticipantType)
                if shared_set:
                    _ORIG["SharedParticipantTypes"] = shared_set
                    _ORIG["Resolver_shared_fn"] = shared_fn
                    _ORIG["Resolver_get_part_shared"] = raw_shared
                    gpb = res_cls.__dict__.get("_get_participants_base")
                    if _is_vanilla_ea_attr(gpb, res_cls, "event_testing.resolver", "func"):
                        _ORIG["Resolver_get_part_base"] = gpb
            if dbl_cls is not None and from_ev is not None:
                src_set = frozenset(
                    v for v in (
                        getattr(ParticipantType, "Actor", None),
                        getattr(ParticipantType, "PickedObject", None),
                        getattr(ParticipantType, "CarriedObject", None),
                        getattr(ParticipantType, "LiveDragActor", None),
                    )
                    if v is not None
                )
                tgt_set = frozenset(
                    v for v in (
                        getattr(ParticipantType, "Listeners", None),
                        getattr(ParticipantType, "Object", None),
                        getattr(ParticipantType, "TargetSim", None),
                        getattr(ParticipantType, "LiveDragTarget", None),
                    )
                    if v is not None
                )
                dbl_gp = dbl_cls.__dict__.get("get_participants")
                if _is_vanilla_ea_attr(dbl_gp, dbl_cls, "event_testing.resolver", "func") and src_set and tgt_set:
                    _ORIG["DoubleObjectResolver"] = dbl_cls
                    _ORIG["DoubleObj_get_part"] = dbl_gp
                    _ORIG["DoubleObj_source_set"] = src_set
                    _ORIG["DoubleObj_target_set"] = tgt_set
    except Exception:
        pass

    # [L3.0] TestSetInstance.__new__
    try:
        from event_testing.results import TestResult
        from event_testing.tests import TestSetInstance
        _ORIG.setdefault("TestResult", TestResult)
        raw_new = TestSetInstance.__dict__.get("__new__")
        fn_new = raw_new.__func__ if isinstance(raw_new, staticmethod) else raw_new
        if _is_vanilla_ea_attr(raw_new, TestSetInstance, "event_testing.tests", "staticmethod"):
            _ORIG["TestSetInstance"] = TestSetInstance
            _ORIG["TestSetInstance_new_raw"] = raw_new
            _ORIG["TestSetInstance_new_fn"] = fn_new
    except Exception:
        pass

    # [L3.0] sims4.utils.classproperty.__get__
    try:
        from sims4.utils import classproperty
        cp_get = classproperty.__dict__.get("__get__")
        if _is_vanilla_ea_attr(cp_get, classproperty, "sims4.utils", "func"):
            _ORIG["classproperty"] = classproperty
            _ORIG["classproperty_get"] = cp_get
    except Exception:
        pass

    # [L3.0] Interaction.commodity_flags & Interaction.is_affordance_available
    try:
        from interactions.base.interaction import Interaction
        _ORIG["Interaction"] = Interaction
        cf_raw = Interaction.__dict__.get("commodity_flags")
        if _is_vanilla_ea_attr(cf_raw, Interaction, "interactions.base.interaction", "classproperty"):
            _ORIG["Interaction_commodity_flags"] = cf_raw
        ia_raw = Interaction.__dict__.get("is_affordance_available")
        if _is_vanilla_ea_attr(ia_raw, Interaction, "interactions.base.interaction", "classmethod"):
            _ORIG["Interaction_is_avail_raw"] = ia_raw
            _ORIG["Interaction_is_avail_fn"] = ia_raw.__func__
    except Exception:
        pass

    # [L3.0] Definition.has_build_buy_tag
    try:
        from objects.definition import Definition
        hbt = Definition.__dict__.get("has_build_buy_tag")
        if _is_vanilla_ea_attr(hbt, Definition, "objects.definition", "func"):
            _ORIG["Definition"] = Definition
            _ORIG["Definition_has_bb_tag"] = hbt
    except Exception:
        pass

    # [L3.0] sims4.math.LinearCurve.get
    try:
        from sims4.math import LinearCurve
        lc_get = LinearCurve.__dict__.get("get")
        if _is_vanilla_ea_attr(lc_get, LinearCurve, "sims4.math", "func"):
            _ORIG["LinearCurve"] = LinearCurve
            _ORIG["LinearCurve_get"] = lc_get
    except Exception:
        pass

    # [L3.0] _SuperInteractionAutonomy._satisfies_active_desire
    try:
        from autonomy.autonomy_modes import _SuperInteractionAutonomy
        sad = _SuperInteractionAutonomy.__dict__.get("_satisfies_active_desire")
        if _is_vanilla_ea_attr(sad, _SuperInteractionAutonomy, "autonomy.autonomy_modes", "func"):
            _ORIG["_SuperInteractionAutonomy"] = _SuperInteractionAutonomy
            _ORIG["SIA_satisfies_desire"] = sad
    except Exception:
        pass

    # [L3.0] EventManagerService._process_test_event
    try:
        from event_testing.event_manager_service import EventManagerService
        pte = EventManagerService.__dict__.get("_process_test_event")
        if _is_vanilla_ea_attr(pte, EventManagerService, "event_testing.event_manager_service", "func"):
            _ORIG["EventManagerService"] = EventManagerService
            _ORIG["EMS_process_test_event"] = pte
    except Exception:
        pass

    # [4.0] SuperInteraction.potential_interactions（零生成器 AOP 管线）
    try:
        from interactions.aop import AffordanceObjectPair
        from interactions.base.super_interaction import SuperInteraction
        from interactions.context import InteractionContext
        _ORIG.setdefault("AffordanceObjectPair", AffordanceObjectPair)
        raw_id_gen = AffordanceObjectPair.__dict__.get("get_next_aop_id")
        if raw_id_gen is not None and type(raw_id_gen).__name__ == "UniqueIdGenerator" and getattr(raw_id_gen, "__wrapped__", None) is None:
            _ORIG["AffordanceObjectPair_get_next_aop_id"] = raw_id_gen
        raw_aop_init = AffordanceObjectPair.__dict__.get("__init__")
        if _is_vanilla_ea_attr(raw_aop_init, AffordanceObjectPair, "interactions.aop", "func"):
            _ORIG["AffordanceObjectPair_init"] = raw_aop_init
        pi_raw = SuperInteraction.__dict__.get("potential_interactions")
        ga_raw = SuperInteraction.__dict__.get("generate_aop")
        cr_raw = SuperInteraction.__dict__.get("_can_rally")
        src_auto = getattr(InteractionContext, "SOURCE_AUTONOMY", None)
        if _is_vanilla_ea_attr(pi_raw, SuperInteraction, "interactions.base.super_interaction", "classmethod") and src_auto is not None:
            _ORIG["SuperInteraction"] = SuperInteraction
            _ORIG["SOURCE_AUTONOMY"] = src_auto
            _ORIG["SI_potential_interactions_raw"] = pi_raw
            _ORIG["SI_potential_interactions_fn"] = pi_raw.__func__
            if _is_vanilla_ea_attr(ga_raw, SuperInteraction, "interactions.base.super_interaction", "classmethod"):
                _ORIG["SI_generate_aop_fn"] = ga_raw.__func__
            if _is_vanilla_ea_attr(cr_raw, SuperInteraction, "interactions.base.super_interaction", "classmethod"):
                _ORIG["SI_can_rally_fn"] = cr_raw.__func__
            ctx_sim_prop = InteractionContext.__dict__.get("sim")
            if _is_vanilla_ea_attr(ctx_sim_prop, InteractionContext, "interactions.context", "property"):
                _ORIG["InteractionContext_sim_prop"] = ctx_sim_prop
    except Exception:
        pass

    # [4.0] ScriptObject.super_affordances（flexmethod 静态过滤缓存 + 三阶段 C 迭代器；要求 Interaction.is_affordance_available 同样为 EA 原版）
    try:
        from objects.script_object import ScriptObject
        sa_raw = ScriptObject.__dict__.get("super_affordances")
        if "Interaction_is_avail_fn" in _ORIG and _is_vanilla_ea_attr(sa_raw, ScriptObject, "objects.script_object", "flexmethod"):
            _ORIG["ScriptObject"] = ScriptObject
            _ORIG["ScriptObject_super_affordances_raw"] = sa_raw
            _ORIG["ScriptObject_super_affordances_fn"] = sa_raw.__wrapped_method__
    except Exception:
        pass

    # [4.0] PostureManifestEntry.intersect（不可变双参纯函数记忆化）
    try:
        from animation.posture_manifest import PostureManifestEntry
        pme_int = PostureManifestEntry.__dict__.get("intersect")
        if _is_vanilla_ea_attr(pme_int, PostureManifestEntry, "animation.posture_manifest", "func"):
            _ORIG["PostureManifestEntry"] = PostureManifestEntry
            _ORIG["PME_intersect"] = pme_int
    except Exception:
        pass

    # 切图卸载时自动清理 Posture.is_valid_target 与 C++ AOP/PairMemo 缓存，避免跨地段强引用残留
    try:
        from zone import Zone
        orig_zone_rm = getattr(Zone, "on_remove", None)
        if orig_zone_rm is not None and not getattr(orig_zone_rm, "_simturbo_hotpath_zone_clean", False):
            @functools.wraps(orig_zone_rm)
            def _wrapped_hotpath_zone_rm(self, *args, **kwargs):
                try:
                    clear_hotpath_caches()
                except Exception:
                    pass
                return orig_zone_rm(self, *args, **kwargs)
            _wrapped_hotpath_zone_rm._simturbo_hotpath_zone_clean = True
            Zone.on_remove = _wrapped_hotpath_zone_rm
    except Exception:
        pass

    apply_state()
