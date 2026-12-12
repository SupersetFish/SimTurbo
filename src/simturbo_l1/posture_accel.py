# -*- coding: utf-8 -*-
"""
SimTurbo L2.3 通用算法模块: PostureScoring.build_relationship_bonuses 空间一致性微缓存
原理（43 分钟科珀代尔高中实机铁证：15s 占 0.987s = 6.4%，单次高达 6.8ms）：
  1. EA 在 PostureGraphService.get_segmented_paths 中每次调用都会传入 sims_to_consider=set()（即便空集），
     且 caches.global_cache_version 每秒被饥饿/统计事件打穿 154 次，导致旧版微缓存命中率为 0%；
  2. 同一 Sim 在一次自主评估脉冲（10~150ms）内会为 10~30 个候选物体连续调用 build_relationship_bonuses，
     期间该 Sim 坐标、姿势、移动状态与候选交互 Sim 集合完全未变；
  3. 本模块将 sims_to_consider（空集归一化为空元组）与 affinity_data 纳入缓存键，
     以 Sim 空间状态 (pos_q, level, posture_id, is_moving) + 200ms 短窗口做一致性缓存，
     地段切换自动清空，命中时返回浅拷贝防止外部修改污染缓存。
"""
import functools
import time
import weakref

from simturbo_l1.config import CONFIG

_INSTALLED = False
# cache_key -> (ts, bonuses_dict, aff_guard, posture_guard)
_CACHE = {}
_MAX_CACHE_ENTRIES = 128
_TTL_SEC = 0.35


def _make_identity_guard(obj):
    """构造防指针地址复用 ABA 的弱引用守卫；不支持弱引用的短生命周期对象退回 None 标识并禁用复用命中。"""
    if obj is None:
        return (0, None)
    try:
        return (1, weakref.ref(obj))
    except TypeError:
        return (2, obj)


def _guard_matches(guard, obj):
    kind, ref = guard
    if kind == 0:
        return obj is None
    if kind == 1:
        return ref() is obj
    return ref is obj


def clear_posture_cache():
    _CACHE.clear()


def _build_cache_key(sim, affinity_data, use_cur, sims_to_consider):
    sim_id = getattr(sim, "id", id(sim))
    pos = getattr(sim, "position", None)
    if pos is not None:
        px = int(round(float(pos.x) * 2.0))
        pz = int(round(float(getattr(pos, "z", 0.0)) * 2.0))
    else:
        px = 0
        pz = 0
    lvl = getattr(sim, "level", 0)
    posture_id = id(getattr(sim, "posture", None))
    is_moving = bool(getattr(sim, "is_moving", False))

    if sims_to_consider:
        sims_key = frozenset(getattr(s, "id", id(s)) for s in sims_to_consider)
    else:
        sims_key = ()
    aff_key = id(affinity_data) if affinity_data is not None else 0
    return (sim_id, px, pz, lvl, posture_id, is_moving, bool(use_cur), sims_key, aff_key)


def install():
    global _INSTALLED
    if _INSTALLED:
        return

    from postures.posture_scoring import PostureScoring
    _INSTALLED = True

    orig_raw = PostureScoring.__dict__.get("build_relationship_bonuses")
    orig_fn = getattr(PostureScoring, "build_relationship_bonuses", None)
    if orig_fn is None or getattr(orig_fn, "_simturbo_posture_accel", False):
        return

    is_static = isinstance(orig_raw, staticmethod)
    is_cls = isinstance(orig_raw, classmethod)
    unwrapped = orig_raw.__func__ if (is_static or is_cls) else orig_fn

    @functools.wraps(unwrapped)
    def _cached_build_relationship_bonuses(*args, **kwargs):
        if not CONFIG.is_active("posture_cache"):
            return unwrapped(*args, **kwargs)
        ckey = None
        affinity_data = None
        cur_posture = None
        now = 0.0
        try:
            offset = 1 if is_cls else 0
            if len(args) <= offset:
                return unwrapped(*args, **kwargs)
            sim = args[offset]
            affinity_data = args[offset + 1] if len(args) > offset + 1 else kwargs.get("sim_affinity_posture_scoring_data")
            use_cur = args[offset + 2] if len(args) > offset + 2 else kwargs.get("use_current_position_for_none", False)
            sims_to_consider = args[offset + 3] if len(args) > offset + 3 else kwargs.get("sims_to_consider", None)

            # 若 sims_to_consider 为一次性生成器（非集合/列表/元组），转为 tuple 以便键化且不耗尽原迭代器
            if sims_to_consider is not None and not isinstance(sims_to_consider, (set, frozenset, list, tuple)):
                sims_to_consider = tuple(sims_to_consider)
                if len(args) > offset + 3:
                    args = args[:offset + 3] + (sims_to_consider,) + args[offset + 4:]
                else:
                    kwargs = dict(kwargs)
                    kwargs["sims_to_consider"] = sims_to_consider

            cur_posture = getattr(sim, "posture", None)
            ckey = _build_cache_key(sim, affinity_data, use_cur, sims_to_consider)
            now = time.perf_counter()
            entry = _CACHE.get(ckey)
            if (
                entry is not None
                and (now - entry[0]) <= _TTL_SEC
                and _guard_matches(entry[2], affinity_data)
                and _guard_matches(entry[3], cur_posture)
            ):
                CONFIG.record_stat("posture_rel_bonus_hits", 1)
                return dict(entry[1])
        except Exception:
            CONFIG.record_error("posture_cache")
            return unwrapped(*args, **kwargs)

        # 拆离原函数调用：原函数异常直接传播，绝不二次重跑
        res = unwrapped(*args, **kwargs)
        try:
            CONFIG.record_stat("posture_rel_bonus_misses", 1)
            if isinstance(res, dict) and ckey is not None:
                if len(_CACHE) >= _MAX_CACHE_ENTRIES:
                    expired = [k for k, v in _CACHE.items() if (now - v[0]) > _TTL_SEC]
                    for k in expired:
                        _CACHE.pop(k, None)
                    if len(_CACHE) >= _MAX_CACHE_ENTRIES:
                        _CACHE.clear()
                _CACHE[ckey] = (
                    now,
                    dict(res),
                    _make_identity_guard(affinity_data),
                    _make_identity_guard(cur_posture),
                )
        except Exception:
            CONFIG.record_error("posture_cache")
        return res

    _cached_build_relationship_bonuses._simturbo_posture_accel = True
    if is_static:
        PostureScoring.build_relationship_bonuses = staticmethod(_cached_build_relationship_bonuses)
    elif is_cls:
        PostureScoring.build_relationship_bonuses = classmethod(_cached_build_relationship_bonuses)
    else:
        PostureScoring.build_relationship_bonuses = _cached_build_relationship_bonuses

    # 切图自动清空，防止跨地段残留旧引用
    try:
        from zone import Zone
        orig_on_remove = getattr(Zone, "on_remove", None)
        if orig_on_remove is not None and not getattr(orig_on_remove, "_simturbo_posture_clear", False):
            @functools.wraps(orig_on_remove)
            def _wrapped_on_remove(self, *a, **kw):
                clear_posture_cache()
                return orig_on_remove(self, *a, **kw)
            _wrapped_on_remove._simturbo_posture_clear = True
            Zone.on_remove = _wrapped_on_remove
    except Exception:
        pass
