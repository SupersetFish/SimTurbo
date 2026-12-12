# -*- coding: utf-8 -*-
"""
SimTurbo L1.5 通用算法模块: EnvironmentScoreComponent O(1) 状态缓存与微缓存
原理:
  实机火焰图证实，大建筑中 is_mood_scoring_enabled() 每 15 秒被调用近 50 万次，
  每次都在循环扫描 _state_environment_scores 列表，而修改该列表的入口仅 add/remove 两处。
  本模块维护 O(1) 脏标记缓存，并在同一 global_cache_version 内缓存静态物体环境分结果。
"""
import functools
import weakref

from simturbo_l1.config import CONFIG, patch_component_method

_INSTALLED = False


def _make_sim_guard(sim):
    """为缓存的 sim 生成弱引用身份守卫，彻底杜绝已销毁 Sim 指针复用导致的 ABA 误命中。"""
    if sim is None:
        return (0, None)
    try:
        return (1, weakref.ref(sim))
    except TypeError:
        return (2, None)


def _sim_guard_matches(guard, sim):
    kind, ref = guard
    if kind == 0:
        return sim is None
    if kind == 1:
        return ref() is sim
    return False


def _clone_env_score_result(res):
    """浅拷贝返回元组中的可变 dict/list（mood_scores 与 contributions），防止调用方就地修改污染缓存。"""
    if isinstance(res, tuple):
        return tuple(
            dict(x) if isinstance(x, dict) else (list(x) if isinstance(x, list) else x)
            for x in res
        )
    if isinstance(res, dict):
        return dict(res)
    if isinstance(res, list):
        return list(res)
    return res


def install():
    global _INSTALLED
    if _INSTALLED:
        return

    import caches
    from broadcasters.environment_score.environment_score_component import EnvironmentScoreComponent
    _INSTALLED = True

    gsi_archiver = None
    try:
        import broadcasters.environment_score.environment_score_component as esc_mod
        gh = getattr(esc_mod, "gsi_handlers", None)
        sim_log = getattr(gh, "sim_handlers_log", None) if gh is not None else None
        if sim_log is not None:
            gsi_archiver = getattr(sim_log, "environment_score_archiver", None)
    except Exception:
        gsi_archiver = None
    if gsi_archiver is None:
        try:
            import gsi_handlers.sim_handlers_log as sim_log_mod
            gsi_archiver = getattr(sim_log_mod, "environment_score_archiver", None)
        except Exception:
            gsi_archiver = None

    orig_enabled = EnvironmentScoreComponent.is_mood_scoring_enabled
    orig_add = EnvironmentScoreComponent.add_state_environment_score
    orig_remove = EnvironmentScoreComponent.remove_state_environment_score
    orig_get = EnvironmentScoreComponent.get_environment_score

    if getattr(orig_enabled, "_simturbo_env_accel", False):
        return

    @functools.wraps(orig_enabled)
    def _fast_is_mood_scoring_enabled(self):
        if not CONFIG.is_active("env_score_accel"):
            return orig_enabled(self)
        cached = getattr(self, "_st_mood_enabled", None)
        if cached is not None:
            return cached
        res = orig_enabled(self)
        try:
            self._st_mood_enabled = res
        except Exception:
            CONFIG.record_error("env_score_accel")
        return res

    @functools.wraps(orig_add)
    def _wrapped_add_state(self, environment_score_state):
        try:
            self._st_mood_enabled = None
            self._st_env_score_cache = None
        except AttributeError:
            pass
        return orig_add(self, environment_score_state)

    @functools.wraps(orig_remove)
    def _wrapped_remove_state(self, environment_score_state):
        try:
            self._st_mood_enabled = None
            self._st_env_score_cache = None
        except AttributeError:
            pass
        return orig_remove(self, environment_score_state)

    @functools.wraps(orig_get)
    def _fast_get_environment_score(self, sim=None, ignore_disabled_state=False):
        if not CONFIG.is_active("env_score_accel"):
            return orig_get(self, sim=sim, ignore_disabled_state=ignore_disabled_state)
        if gsi_archiver is not None and getattr(gsi_archiver, "enabled", False):
            return orig_get(self, sim=sim, ignore_disabled_state=ignore_disabled_state)
        if getattr(caches, "skip_cache", False):
            try:
                self._st_env_score_cache = None
            except AttributeError:
                pass
            return orig_get(self, sim=sim, ignore_disabled_state=ignore_disabled_state)

        key = None
        can_cache = True
        try:
            gv = caches.global_cache_version
            if sim is None:
                sim_id = 0
            else:
                sim_id = getattr(sim, "id", None)
                if sim_id is None:
                    sim_id = id(sim)
            key = (gv, sim_id, bool(ignore_disabled_state))
            cached = getattr(self, "_st_env_score_cache", None)
            if cached is not None and cached[0] == key and _sim_guard_matches(cached[2], sim):
                CONFIG.record_stat("env_score_cache_hits", 1)
                return _clone_env_score_result(cached[1])
        except Exception:
            CONFIG.record_error("env_score_accel")
            return orig_get(self, sim=sim, ignore_disabled_state=ignore_disabled_state)

        res = orig_get(self, sim=sim, ignore_disabled_state=ignore_disabled_state)
        try:
            if can_cache and key is not None:
                guard = _make_sim_guard(sim)
                if guard[0] != 2:
                    self._st_env_score_cache = (key, _clone_env_score_result(res), guard)
        except Exception:
            CONFIG.record_error("env_score_accel")
        return res

    _fast_is_mood_scoring_enabled._simturbo_env_accel = True
    EnvironmentScoreComponent.is_mood_scoring_enabled = _fast_is_mood_scoring_enabled
    EnvironmentScoreComponent.add_state_environment_score = _wrapped_add_state
    EnvironmentScoreComponent.remove_state_environment_score = _wrapped_remove_state
    # 同步刷新 @componentmethod_with_fallback 宿主类导出转发，确保 obj.get_environment_score(...) 100% 命中缓存
    patch_component_method(EnvironmentScoreComponent, "get_environment_score", _fast_get_environment_score)
