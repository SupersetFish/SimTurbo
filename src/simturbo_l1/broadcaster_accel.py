# -*- coding: utf-8 -*-
"""
SimTurbo L1.5 + L2 Module 3: BroadcasterService._update 预分类 + 2D 包围圆 AVX2 批量短路
Hook 点: BroadcasterService._update (与 SFU v3 零冲突)

升级点:
  - 当 L2 原生扩展启用且 (物体数 x 广播源数) >= 256 时，将连续 SoA 数组 (objX, objZ, objIsSim,
    bcX, bcZ, bcRadSq, bcFlags) 零拷贝送入 C++23 AVX2 + 释 GIL 多核内核，一次算出所有空间命中配对；
  - 当数量较少或 L2 关闭时，自动走纯 Python 2D 包围圆短路；
  - 严格保持原版 valid_for_distribution、_object_cache.discard(obj)、on_processed() 与 _on_update_callbacks() 语义。
"""
import array
import functools
import math
import sys

from simturbo_l1.config import CONFIG
from simturbo_l1.native_bridge import get_native

_INSTALLED = False
_BOUNDS_SAFETY_PAD = 2.0
_FLAG_ALLOW_SIMS = 0x01
_FLAG_ALLOW_OBJS = 0x02
_FLAG_HAS_BOUNDS = 0x04


def _extract_xz(vec):
    z = getattr(vec, "z", None)
    if z is not None:
        return vec.x, z
    return vec.x, getattr(vec, "y", 0.0)


def _extract_broadcaster_bounds(constraint):
    geom = getattr(constraint, "geometry", None)
    if geom is None:
        return False, 0.0, 0.0, 0.0
    poly = getattr(geom, "polygon", None)
    if poly is None:
        return False, 0.0, 0.0, 0.0
    centroid_fn = getattr(poly, "centroid", None)
    radius_fn = getattr(poly, "radius", None)
    if not (callable(centroid_fn) and callable(radius_fn)):
        return False, 0.0, 0.0, 0.0
    try:
        c = centroid_fn()
        r = radius_fn()
        if c is None or r is None or not math.isfinite(r) or r < 0.0:
            return False, 0.0, 0.0, 0.0
        cx, cz = _extract_xz(c)
        if not (math.isfinite(cx) and math.isfinite(cz)):
            return False, 0.0, 0.0, 0.0
        rp = r + _BOUNDS_SAFETY_PAD
        return True, cx, cz, rp * rp
    except Exception:
        return False, 0.0, 0.0, 0.0


def _broadcaster_allows_objects(bc):
    allow_obj = getattr(bc, "allow_objects", None)
    if allow_obj is None:
        return False
    fn = getattr(allow_obj, "is_affecting_objects", None)
    if callable(fn):
        try:
            res = fn()
            if isinstance(res, tuple):
                return bool(res[0])
            return bool(res)
        except Exception:
            return True
    return bool(allow_obj)


def _extract_obj_transform_and_xz(obj):
    parent = obj.parent
    tr = obj.transform if parent is None else parent.transform
    trans = getattr(tr, "translation", None)
    if trans is not None:
        ox, oz = _extract_xz(trans)
        return tr, ox, oz, True
    pos = getattr(obj, "position", None)
    if pos is not None:
        ox, oz = _extract_xz(pos)
        return tr, ox, oz, True
    return tr, 0.0, 0.0, False


def _run_native_broadcaster_pass(service, current_broadcasters, valid_bcs, native_mod):
    """使用 C++23 AVX2 + 释 GIL 批量筛选配对，并严格按原版语义派发广播效果。"""
    objs = list(service._get_all_objects_gen())
    obj_n = len(objs)
    bc_n = len(valid_bcs)

    if obj_n == 0:
        for bc in current_broadcasters:
            bc.on_processed()
        return 0, 0

    obj_x = array.array("d")
    obj_z = array.array("d")
    obj_is_sim = bytearray(obj_n)
    obj_transforms = [None] * obj_n
    nan_val = float("nan")

    for i, obj in enumerate(objs):
        tr, ox, oz, has_pos = _extract_obj_transform_and_xz(obj)
        obj_transforms[i] = tr
        # 无位置物体写入 NaN：C++23 AVX2 内核对 NaN 保守放行，绝不误裁无坐标对象
        if has_pos:
            obj_x.append(ox)
            obj_z.append(oz)
        else:
            obj_x.append(nan_val)
            obj_z.append(nan_val)
        if getattr(obj, "is_sim", False):
            obj_is_sim[i] = 1

    bc_x = array.array("d")
    bc_z = array.array("d")
    bc_r2 = array.array("d")
    bc_flags = bytearray(bc_n)
    for j, (bc, constraint, has_bounds, cx, cz, r_sq, allow_sims, allow_objs) in enumerate(valid_bcs):
        bc_x.append(cx)
        bc_z.append(cz)
        bc_r2.append(r_sq)
        fl = 0
        if allow_sims:
            fl |= _FLAG_ALLOW_SIMS
        if allow_objs:
            fl |= _FLAG_ALLOW_OBJS
        if has_bounds:
            fl |= _FLAG_HAS_BOUNDS
        bc_flags[j] = fl

    # 阶段 1（纯计算无副作用）：若原生内核调用失败，安全返回 None 由调用方退回纯 Python 路径
    try:
        hit_objs, hit_bcs, skipped = native_mod.filter_broadcaster_batch(
            obj_x, obj_z, obj_is_sim, bc_x, bc_z, bc_r2, bc_flags
        )
    except Exception:
        CONFIG.record_error("native_l2")
        return None

    # 阶段 2（真实副作用派发）：一旦进入此阶段异常直接上报，绝不再二次回退重派广播效果
    is_loc_affected = service._is_location_affected
    affected_flags = bytearray(obj_n)
    killed_flags = bytearray(obj_n)
    checked = len(hit_objs)

    for k in range(checked):
        oi = hit_objs[k]
        if killed_flags[oi]:
            continue
        obj = objs[oi]
        bc, constraint = valid_bcs[hit_bcs[k]][0], valid_bcs[hit_bcs[k]][1]
        if not bc.can_affect(obj):
            continue
        if is_loc_affected(constraint, obj_transforms[oi], obj.routing_surface):
            bc.apply_broadcaster_effect(obj)
            if not obj.valid_for_distribution:
                affected_flags[oi] = 0
                killed_flags[oi] = 1
            else:
                affected_flags[oi] = 1

    # 实时读取 _object_cache（EA 在 _get_all_objects_gen() 内惰性创建 _object_cache）
    cur_cache = getattr(service, "_object_cache", None)
    if cur_cache is not None:
        for i in range(obj_n):
            if not affected_flags[i]:
                cur_cache.discard(objs[i])

    for bc in current_broadcasters:
        bc.on_processed()

    CONFIG.record_stat("l2_broadcaster_native_calls", 1)
    return int(skipped), checked


def fast_broadcaster_update(service, use_native=True):
    """优化后的 BroadcasterService._update 核心实现（自动切换 L2 C++23 AVX2 与 L1.5 Python）。"""
    skipped = 0
    checked = 0
    try:
        service._activate_pending_broadcasters()
        current_broadcasters = set(service.get_broadcasters_gen())

        valid_bcs = []
        sim_entries = []
        obj_entries = []
        for bc in current_broadcasters:
            constraint = bc.get_constraint()
            if constraint is None or not constraint.valid:
                continue
            has_bounds, cx, cz, r_sq = _extract_broadcaster_bounds(constraint)
            allow_sims = bool(getattr(bc, "allow_sims", False))
            allow_objs = _broadcaster_allows_objects(bc)
            if not allow_sims and not allow_objs:
                continue
            valid_bcs.append((bc, constraint, has_bounds, cx, cz, r_sq, allow_sims, allow_objs))
            entry = (bc, constraint, has_bounds, cx, cz, r_sq)
            if allow_sims:
                sim_entries.append(entry)
            if allow_objs:
                obj_entries.append(entry)

        native_mod = get_native() if use_native else None
        native_done = False

        if valid_bcs and native_mod is not None and len(valid_bcs) >= 2:
            native_res = _run_native_broadcaster_pass(service, current_broadcasters, valid_bcs, native_mod)
            if native_res is not None:
                skipped, checked = native_res
                native_done = True

        if not native_done:
            is_loc_affected = service._is_location_affected
            if sim_entries or obj_entries:
                for obj in service._get_all_objects_gen():
                    entries = sim_entries if getattr(obj, "is_sim", False) else obj_entries
                    if not entries:
                        cur_cache = getattr(service, "_object_cache", None)
                        if cur_cache is not None:
                            cur_cache.discard(obj)
                        continue

                    object_transform = None
                    ox = 0.0
                    oz = 0.0
                    has_pos = False
                    is_affected = False

                    for bc, constraint, has_bounds, cx, cz, r_sq in entries:
                        if has_bounds:
                            if not has_pos:
                                object_transform, ox, oz, has_pos = _extract_obj_transform_and_xz(obj)
                            if has_pos:
                                dx = ox - cx
                                dz = oz - cz
                                if (dx * dx + dz * dz) > r_sq:
                                    skipped += 1
                                    continue

                        checked += 1
                        if not bc.can_affect(obj):
                            continue

                        if object_transform is None:
                            parent = obj.parent
                            object_transform = obj.transform if parent is None else parent.transform

                        if is_loc_affected(constraint, object_transform, obj.routing_surface):
                            bc.apply_broadcaster_effect(obj)
                            if not obj.valid_for_distribution:
                                is_affected = False
                                break
                            is_affected = True

                    if not is_affected:
                        cur_cache = getattr(service, "_object_cache", None)
                        if cur_cache is not None:
                            cur_cache.discard(obj)
            else:
                # 先遍历 _get_all_objects_gen()（兼容冷启动惰性创建 _object_cache），再实时清理未被影响的物体
                all_objs = list(service._get_all_objects_gen())
                cur_cache = getattr(service, "_object_cache", None)
                if cur_cache is not None:
                    for obj in all_objs:
                        cur_cache.discard(obj)

            for bc in current_broadcasters:
                bc.on_processed()
    finally:
        service._on_update_callbacks()

    if skipped > 0:
        CONFIG.record_stat("broadcaster_pairs_skipped", skipped)
    if checked > 0:
        CONFIG.record_stat("broadcaster_pairs_checked", checked)


def install():
    global _INSTALLED
    if _INSTALLED:
        return
    _INSTALLED = True

    from broadcasters.broadcaster_service import BroadcasterService

    cur_fn = BroadcasterService._update
    if getattr(cur_fn, "_simturbo_l1_bc", False):
        return

    # 兼容 L0 Profiler 与 L1 任意加载顺序：仅当最外层严格是本模组 Profiler 计时包装器时才解包重排，
    # 绝不解包中间夹有第三方 @functools.wraps Mod 的钩子链
    prof_hooks = sys.modules.get("simturbo_profiler.hooks")
    our_prof_wrapper = getattr(prof_hooks, "_OUR_BROADCASTER_UPDATE_WRAPPER", None) if prof_hooks is not None else None
    prof_was_outer = (our_prof_wrapper is not None and cur_fn is our_prof_wrapper)
    orig = getattr(cur_fn, "_simturbo_prof_orig", cur_fn) if prof_was_outer else cur_fn
    if getattr(orig, "_simturbo_l1_bc", False):
        return

    # 若先加载的第三方 Mod（含使用 @functools.wraps 拷贝 __module__ 的包装器）已修改 BroadcasterService._update
    #（EA 原版无 __wrapped__），优雅让权不覆盖，避免 fast_broadcaster_update 静默绕过第三方钩子
    orig_mod = str(getattr(orig, "__module__", "") or "")
    owner_mod = str(getattr(BroadcasterService, "__module__", "") or "")
    allowed_mods = {"broadcasters.broadcaster_service"}
    if owner_mod:
        allowed_mods.add(owner_mod)
    if (
        getattr(orig, "__wrapped__", None) is not None
        or (orig_mod and orig_mod not in allowed_mods and not orig_mod.startswith("simturbo_"))
    ):
        return

    @functools.wraps(orig)
    def _wrapped_broadcaster_update(self):
        if not CONFIG.is_active("broadcaster_accel"):
            return orig(self)
        # fast_broadcaster_update 内部已经将纯计算与副作用分离；此处绝不捕获副作用异常再重跑 orig(self)
        return fast_broadcaster_update(self)

    _wrapped_broadcaster_update._simturbo_l1_bc = True
    _wrapped_broadcaster_update._simturbo_l1_orig = orig

    if prof_was_outer:
        wrap_factory = getattr(prof_hooks, "_wrap_broadcaster_update", None) if prof_hooks is not None else None
        if callable(wrap_factory):
            rewrapped = wrap_factory(_wrapped_broadcaster_update)
            rewrapped._simturbo_prof_wrapped = True
            rewrapped._simturbo_prof_orig = _wrapped_broadcaster_update
            prof_hooks._OUR_BROADCASTER_UPDATE_WRAPPER = rewrapped
            BroadcasterService._update = rewrapped
            return

    BroadcasterService._update = _wrapped_broadcaster_update
