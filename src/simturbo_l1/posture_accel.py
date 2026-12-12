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
_SWEEP_COUNTER = 0


def _make_identity_guard(obj, allow_immutable_value=False):
    """
    构造防指针地址复用 ABA 的对象守卫：
      - kind=0: None
      - kind=1: weakref 弱引用守卫（零强引用）
      - kind=3: 不可变可哈希值对象（如 EA ImmutableSlots tuple 子类），由缓存键按 (type, value) 精确区分
      - kind=2: 不支持弱引用且不可按值缓存，禁止写入缓存
    """
    if obj is None:
        return (0, None)
    try:
        return (1, weakref.ref(obj))
    except TypeError:
        if allow_immutable_value and isinstance(obj, (tuple, frozenset)):
            try:
                hash(obj)
                return (3, None)
            except TypeError:
                return (2, None)
        return (2, None)


def _guard_matches(guard, obj):
    kind, ref = guard
    if kind == 0:
        return obj is None
    if kind == 1:
        return ref() is obj
    if kind == 3:
        return True
    return False


def _sweep_expired(now):
    """惰性淘汰超时或弱引用已消亡的缓存条目，防止死亡对象残留。"""
    dead = [
        k for k, v in _CACHE.items()
        if (now - v[0]) > _TTL_SEC
        or (v[2][0] == 1 and v[2][1]() is None)
        or (v[3][0] == 1 and v[3][1]() is None)
    ]
    for k in dead:
        _CACHE.pop(k, None)


def clear_posture_cache():
    _CACHE.clear()


def _build_cache_key(sim, affinity_data, use_cur, sims_to_consider, aff_guard=None):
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
    if affinity_data is None:
        aff_key = (0, None)
    elif aff_guard is not None and aff_guard[0] == 3:
        # EA TunableSimAffinityPostureScoringData 为不可弱引用的 ImmutableSlots(tuple 子类)，按 (type, value) 精确键化
        aff_key = (3, type(affinity_data), affinity_data)
    else:
        aff_key = (1, id(affinity_data))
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

        offset = 1 if is_cls else 0
        if len(args) <= offset:
            return unwrapped(*args, **kwargs)
        # 在回退 try/except 之外物化一次性生成器，确保迭代器业务异常原样传播，绝不吞异常并在耗尽生成器上重跑
        sims_to_consider = args[offset + 3] if len(args) > offset + 3 else kwargs.get("sims_to_consider", None)
        if sims_to_consider is not None and not isinstance(sims_to_consider, (set, frozenset, list, tuple)):
            sims_to_consider = tuple(sims_to_consider)
            if len(args) > offset + 3:
                args = args[:offset + 3] + (sims_to_consider,) + args[offset + 4:]
            else:
                kwargs = dict(kwargs)
                kwargs["sims_to_consider"] = sims_to_consider

        ckey = None
        affinity_data = None
        cur_posture = None
        aff_guard = None
        now = 0.0
        try:
            sim = args[offset]
            affinity_data = args[offset + 1] if len(args) > offset + 1 else kwargs.get("sim_affinity_posture_scoring_data")
            use_cur = args[offset + 2] if len(args) > offset + 2 else kwargs.get("use_current_position_for_none", False)

            cur_posture = getattr(sim, "posture", None)
            aff_guard = _make_identity_guard(affinity_data, allow_immutable_value=True)
            if aff_guard[0] != 2:
                ckey = _build_cache_key(sim, affinity_data, use_cur, sims_to_consider, aff_guard=aff_guard)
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
            global _SWEEP_COUNTER
            CONFIG.record_stat("posture_rel_bonus_misses", 1)
            if isinstance(res, dict) and ckey is not None and aff_guard is not None and aff_guard[0] != 2:
                _SWEEP_COUNTER += 1
                if len(_CACHE) >= _MAX_CACHE_ENTRIES or (_SWEEP_COUNTER & 31) == 0:
                    _sweep_expired(now)
                    if len(_CACHE) >= _MAX_CACHE_ENTRIES:
                        _CACHE.clear()
                posture_guard = _make_identity_guard(cur_posture)
                if posture_guard[0] != 2:
                    _CACHE[ckey] = (now, dict(res), aff_guard, posture_guard)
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

    # 切图与退出建筑模式自动清空，防止跨地段或家具改动后残留旧引用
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

        orig_bb_exit = getattr(Zone, "on_build_buy_exit", None)
        if orig_bb_exit is not None and not getattr(orig_bb_exit, "_simturbo_posture_clear", False):
            @functools.wraps(orig_bb_exit)
            def _wrapped_bb_exit(self, *a, **kw):
                clear_posture_cache()
                return orig_bb_exit(self, *a, **kw)
            _wrapped_bb_exit._simturbo_posture_clear = True
            Zone.on_build_buy_exit = _wrapped_bb_exit
    except Exception:
        pass
