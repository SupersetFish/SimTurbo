# -*- coding: utf-8 -*-
"""
SimTurbo L1.5 + L2 Module 2:
  (A) 全引擎 300+ BaseTest 子类 @cached_test 与热点普通 @cached（caches.py:133）原地零异常加速：
      - 当 L2 原生扩展启用时，替换为 C++23 tp_call 零字节码原生描述符对象（FastCachedTest / FastCached）；
      - 当 L2 未加载/关闭时，自动回退纯 Python 极速版；
      - 关闭总开关时 100% 无损恢复全部 EA 原版包装器。
  (B) TooltipComponent.update_object_tooltip 全局缓存核爆止血。
"""
import functools
import sys

from simturbo_l1.config import CONFIG
from simturbo_l1.native_bridge import get_native

_INSTALLED = False
# (owner_obj, attr_name, orig_descriptor, is_classmethod, is_staticmethod, orig_fn, kind, maxsize, key_fn)
_PATCH_TARGETS = []
_PATCH_KEYS = set()
_ACTIVE_MODE = "OFF"  # "OFF" | "PY" | "NATIVE"
_IN_TOOLTIP_DEPTH = 0
_MISSING = object()
_KW_MARKER = object()

# EA 热点模块前缀：覆盖游戏核心模块及自定义 key_fn @cached，安全快速
_HOT_CACHED_MODULE_PREFIXES = (
    "autonomy.",
    "broadcasters.",
    "crafting.",
    "event_testing.",
    "interactions.",
    "objects.",
    "postures.",
    "relationships.",
    "routing.",
    "sims.",
    "sims4.",
    "situations.",
    "statistics.",
    "traits.",
    "venues.",
)


def _make_fast_cached_test_wrapper_py(orig_fn, caches_mod):
    cache = {}
    cache_get = cache.get
    cache_clear = cache.clear
    _tuple = tuple
    _sorted = sorted
    _missing = _MISSING
    _kw_marker = _KW_MARKER
    state = [caches_mod.global_cache_version]

    @functools.wraps(orig_fn)
    def fast_wrapper(test, *args, **kwargs):
        if caches_mod.skip_cache:
            return orig_fn(test, *args, **kwargs)

        gv = caches_mod.global_cache_version
        if caches_mod.skip_cache_once:
            caches_mod.skip_cache_once = False
            cache_clear()
            state[0] = gv
            fast_wrapper.cache_version = gv
        elif gv != state[0]:
            if test.qualifies_for_cache_clear():
                cache_clear()
                state[0] = gv
                fast_wrapper.cache_version = gv

        prefix = (test,) + args if args else test
        if kwargs:
            kw_items = _tuple(kwargs.items()) if len(kwargs) == 1 else _tuple(_sorted(kwargs.items()))
            key = (prefix, _kw_marker, kw_items)
        else:
            key = prefix
        try:
            res = cache_get(key, _missing)
        except TypeError:
            return orig_fn(test, *args, **kwargs)

        if res is _missing:
            res = orig_fn(test, *args, **kwargs)
            try:
                cache[key] = res
            except TypeError:
                pass
        return res

    fast_wrapper.cache = cache
    fast_wrapper.cache_version = state[0]
    fast_wrapper._simturbo_l1_fast_test = True
    caches_mod.all_cached_functions.add(fast_wrapper)
    return fast_wrapper


def _make_fast_cached_wrapper_py(orig_fn, caches_mod, maxsize=0, key_fn=None):
    cache = {}
    cache_get = cache.get
    cache_clear = cache.clear
    _tuple = tuple
    _sorted = sorted
    _missing = _MISSING
    _kw_marker = _KW_MARKER
    state = [caches_mod.global_cache_version]

    @functools.wraps(orig_fn)
    def fast_wrapper(*args, **kwargs):
        if caches_mod.skip_cache:
            return orig_fn(*args, **kwargs)

        gv = caches_mod.global_cache_version
        if gv != state[0]:
            cache_clear()
            state[0] = gv
            fast_wrapper.cache_version = gv

        if key_fn is not None:
            key = key_fn(*args, **kwargs)
        elif kwargs:
            kw_items = _tuple(kwargs.items()) if len(kwargs) == 1 else _tuple(_sorted(kwargs.items()))
            key = (args, _kw_marker, kw_items)
        else:
            key = args
        try:
            res = cache_get(key, _missing)
        except TypeError:
            return orig_fn(*args, **kwargs)

        if res is _missing:
            res = orig_fn(*args, **kwargs)
            try:
                cache[key] = res
            except TypeError:
                return res
            if maxsize:
                while len(cache) > maxsize:
                    try:
                        del cache[next(iter(cache))]
                    except Exception:
                        break
        return res

    fast_wrapper.cache = cache
    fast_wrapper.cache_version = state[0]
    fast_wrapper.uncached_function = orig_fn
    fast_wrapper._simturbo_l1_fast_cached = True
    caches_mod.all_cached_functions.add(fast_wrapper)
    return fast_wrapper


def _make_fast_cached_test_wrapper(orig_fn, caches_mod, prefer_native=True):
    if prefer_native:
        native_mod = get_native()
        if native_mod is not None:
            return native_mod.make_fast_cached_test(orig_fn, caches_mod)
    return _make_fast_cached_test_wrapper_py(orig_fn, caches_mod)


def _make_fast_cached_wrapper(orig_fn, caches_mod, maxsize=0, key_fn=None, prefer_native=True):
    if prefer_native:
        native_mod = get_native()
        if native_mod is not None:
            return native_mod.make_fast_cached(orig_fn, caches_mod, int(maxsize or 0), key_fn)
    return _make_fast_cached_wrapper_py(orig_fn, caches_mod, maxsize=maxsize, key_fn=key_fn)


def _iter_subclasses(base_cls):
    seen = set()
    stack = list(base_cls.__subclasses__())
    while stack:
        cls = stack.pop()
        if cls in seen:
            continue
        seen.add(cls)
        yield cls
        stack.extend(cls.__subclasses__())


def _inspect_standard_ea_cached(fn):
    """
    安全检验 fn 是否为 EA core.zip -> caches.cached 构造的包装器（L2.3 起同时支持 key_fn）。
    返回 (is_match, orig_fn, maxsize, key_fn)。若已被 hotpath_accel 接管或开启 debug_cache 则安全跳过。
    """
    if getattr(fn, "_simturbo_l1_fast_cached", False) or getattr(fn, "_simturbo_l1_fast_test", False) or getattr(fn, "_simturbo_hotpath_owned", False):
        return False, None, 0, None
    if not (hasattr(fn, "cache") and hasattr(fn, "cache_version") and hasattr(fn, "uncached_function")):
        return False, None, 0, None
    code = getattr(fn, "__code__", None)
    closure = getattr(fn, "__closure__", None)
    if code is None or not closure or code.co_freevars != ("debug_cache", "fn", "key_fn", "maxsize", "wrapper"):
        return False, None, 0, None
    try:
        debug_cache = closure[0].cell_contents
        orig_fn = closure[1].cell_contents
        key_fn = closure[2].cell_contents
        maxsize = closure[3].cell_contents
        if debug_cache:
            return False, None, 0, None
        ms = int(maxsize) if isinstance(maxsize, int) and maxsize > 0 else 0
        return True, orig_fn, ms, key_fn
    except Exception:
        return False, None, 0, None


def _inspect_standard_ea_cached_test(fn, caches_mod):
    """
    安全检验 fn 是否为标准 @cached_test 包装器，避免意外覆写第三方 Mod 用 @functools.wraps 外挂的拦截钩子。
    返回 (is_match, orig_fn)。
    """
    if getattr(fn, "_simturbo_l1_fast_test", False) or getattr(fn, "_simturbo_hotpath_owned", False):
        return False, None
    if not (hasattr(fn, "cache") and hasattr(fn, "cache_version") and hasattr(fn, "__wrapped__")):
        return False, None
    code = getattr(fn, "__code__", None)
    closure = getattr(fn, "__closure__", None)
    if code is None or not closure:
        return False, None
    # 校验闭包自由变量是否与 caches.cached_test 自身一致（过滤掉外层第三方 Mod 包装）
    caches_file = getattr(caches_mod, "__file__", None)
    if caches_file and getattr(code, "co_filename", None):
        if code.co_filename.replace("\\", "/").lower() != str(caches_file).replace("\\", "/").lower():
            return False, None
    if code.co_freevars != ("fn", "wrapper") and not set(code.co_freevars).issubset({"fn", "wrapper", "cache", "caches", "debug_cache"}):
        return False, None
    return True, fn.__wrapped__


def _discover_patch_targets():
    """发现所有可安全升级的 BaseTest @cached_test 与核心热模块 @cached（含 key_fn）目标。"""
    import caches
    from event_testing.test_base import BaseTest

    # 1. BaseTest 子类的 @cached_test __call__
    for cls in _iter_subclasses(BaseTest):
        key = (id(cls), "__call__")
        if key in _PATCH_KEYS:
            continue
        raw_call = cls.__dict__.get("__call__")
        if raw_call is None:
            continue
        ok, orig_fn = _inspect_standard_ea_cached_test(raw_call, caches)
        if not ok:
            continue
        _PATCH_KEYS.add(key)
        _PATCH_TARGETS.append((cls, "__call__", raw_call, False, False, orig_fn, "test", 0, None))

    # 2. 核心热模块中已加载的普通与自定义 key_fn @cached（caches.py:133）
    all_cached_ids = {id(f) for f in list(caches.all_cached_functions)}
    for mod_name, mod in list(sys.modules.items()):
        if mod is None or not mod_name.startswith(_HOT_CACHED_MODULE_PREFIXES):
            continue
        mdict = getattr(mod, "__dict__", None)
        if not isinstance(mdict, dict):
            continue
        for attr_name, val in list(mdict.items()):
            # 模块级函数
            if id(val) in all_cached_ids:
                tkey = (id(mod), attr_name)
                if tkey not in _PATCH_KEYS:
                    ok, orig_fn, ms, kfn = _inspect_standard_ea_cached(val)
                    if ok:
                        _PATCH_KEYS.add(tkey)
                        _PATCH_TARGETS.append((mod, attr_name, val, False, False, orig_fn, "cached", ms, kfn))
            # 类方法 / 实例方法
            elif isinstance(val, type) and getattr(val, "__module__", "") == mod_name:
                for mname, mdesc in list(val.__dict__.items()):
                    is_cm = isinstance(mdesc, classmethod)
                    is_sm = isinstance(mdesc, staticmethod)
                    fn_obj = mdesc.__func__ if (is_cm or is_sm) else mdesc
                    if id(fn_obj) not in all_cached_ids:
                        continue
                    tkey = (id(val), mname)
                    if tkey in _PATCH_KEYS:
                        continue
                    ok, orig_fn, ms, kfn = _inspect_standard_ea_cached(fn_obj)
                    if ok:
                        _PATCH_KEYS.add(tkey)
                        _PATCH_TARGETS.append((val, mname, mdesc, is_cm, is_sm, orig_fn, "cached", ms, kfn))


def apply_state():
    """根据当前 CONFIG 状态动态启用（L2 C++23 或 L1.5 Python）或 100% 无损还原。"""
    global _ACTIVE_MODE
    import caches

    if not CONFIG.is_active("cache_accel"):
        if _ACTIVE_MODE != "OFF":
            restore_orig_tests()
        return

    want_native = (get_native() is not None)
    target_mode = "NATIVE" if want_native else "PY"

    try:
        prev_len = len(_PATCH_TARGETS)
        _discover_patch_targets()
        if _ACTIVE_MODE == target_mode:
            if len(_PATCH_TARGETS) == prev_len:
                return
            targets_to_patch = _PATCH_TARGETS[prev_len:]
        else:
            targets_to_patch = _PATCH_TARGETS

        test_cnt = 0
        cached_cnt = 0
        for owner, attr_name, orig_desc, is_cm, is_sm, orig_fn, kind, maxsize, key_fn in targets_to_patch:
            if kind == "test":
                wrapped = _make_fast_cached_test_wrapper(orig_fn, caches, prefer_native=want_native)
                test_cnt += 1
            else:
                wrapped = _make_fast_cached_wrapper(orig_fn, caches, maxsize=maxsize, key_fn=key_fn, prefer_native=want_native)
                cached_cnt += 1

            try:
                if is_cm:
                    setattr(owner, attr_name, classmethod(wrapped))
                elif is_sm:
                    setattr(owner, attr_name, staticmethod(wrapped))
                else:
                    setattr(owner, attr_name, wrapped)
            except TypeError:
                # Cython cdef 不可变扩展类型安全跳过
                continue

        _ACTIVE_MODE = target_mode
        CONFIG.record_stat("cached_test_classes_patched", test_cnt)
        CONFIG.record_stat("cached_funcs_patched", cached_cnt)
    except Exception:
        CONFIG.record_error("cache_accel")
        restore_orig_tests()


def restore_orig_tests():
    global _ACTIVE_MODE
    for owner, attr_name, orig_desc, is_cm, is_sm, _, _, _, _ in _PATCH_TARGETS:
        try:
            fn_obj = orig_desc.__func__ if (is_cm or is_sm) else orig_desc
            if hasattr(fn_obj, "cache") and hasattr(fn_obj.cache, "clear"):
                fn_obj.cache.clear()
            setattr(owner, attr_name, orig_desc)
        except Exception:
            pass
    _ACTIVE_MODE = "OFF"


def get_patched_counts():
    if _ACTIVE_MODE == "OFF":
        return 0, 0, "OFF"
    t_cnt = sum(1 for x in _PATCH_TARGETS if x[6] == "test")
    c_cnt = sum(1 for x in _PATCH_TARGETS if x[6] == "cached")
    return t_cnt, c_cnt, _ACTIVE_MODE


def get_patched_count():
    t_cnt, c_cnt, _ = get_patched_counts()
    return t_cnt + c_cnt


def _should_block_clear_all_caches():
    if _IN_TOOLTIP_DEPTH > 0 and CONFIG.is_active("cache_accel"):
        CONFIG.record_stat("tooltip_cache_clears_blocked", 1)
        return True
    return False


def install():
    global _INSTALLED
    if _INSTALLED:
        return
    _INSTALLED = True

    import caches
    from objects.components.tooltip_component import TooltipComponent
    from zone import Zone

    caches._simturbo_clear_blocker = _should_block_clear_all_caches

    if not getattr(caches.clear_all_caches, "_simturbo_prof_wrapped", False) and not getattr(caches.clear_all_caches, "_simturbo_l1_wrapped", False):
        orig_clear = caches.clear_all_caches

        @functools.wraps(orig_clear)
        def _l1_clear_all_caches(force=False):
            if not force and _should_block_clear_all_caches():
                return
            return orig_clear(force=force)

        _l1_clear_all_caches._simturbo_l1_wrapped = True
        caches.clear_all_caches = _l1_clear_all_caches

    orig_tt = TooltipComponent.update_object_tooltip
    if not getattr(orig_tt, "_simturbo_l1_tt", False):
        @functools.wraps(orig_tt)
        def _wrapped_update_object_tooltip(self):
            global _IN_TOOLTIP_DEPTH
            _IN_TOOLTIP_DEPTH += 1
            try:
                return orig_tt(self)
            finally:
                _IN_TOOLTIP_DEPTH -= 1

        _wrapped_update_object_tooltip._simturbo_l1_tt = True
        TooltipComponent.update_object_tooltip = _wrapped_update_object_tooltip

    orig_spinup = getattr(Zone, "do_zone_spin_up", None)
    if orig_spinup is not None and not getattr(orig_spinup, "_simturbo_l1_cache_sync", False):
        @functools.wraps(orig_spinup)
        def _wrapped_spinup(self, *args, **kwargs):
            res = orig_spinup(self, *args, **kwargs)
            apply_state()
            return res

        _wrapped_spinup._simturbo_l1_cache_sync = True
        Zone.do_zone_spin_up = _wrapped_spinup

    apply_state()
