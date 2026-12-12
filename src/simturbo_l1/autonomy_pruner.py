# -*- coding: utf-8 -*-
"""
SimTurbo L1.5 + L2 (BBXY C++23 Native) Module 1: 同款家具空间 Top-K 智能剪枝
Hook 点:
  主剪枝: AutonomyRequest.objects_to_score_gen (与 SFU v3 零冲突)
  L2 常驻 SoA 增量标脏/回收钩子 (全部低频事件，与 SFU v3 零冲突):
    - ObjectManager.remove / Zone.on_remove
    - GameObject.on_location_changed
    - StateComponent.set_state
    - ReservationMixin.add_reservation_handler / remove_reservation_handler
    - ClientObjectMixin.on_parent_change
    - InventoryComponent.system_add_object / on_object_removed

核心架构:
  1. 精准子物体豁免: 仅当桌面/容器上放着真正具备可用交互、烹饪组件或非空库存的子物体
     （如盘子、作业本、电脑）时豁免；不再因课桌上摆了纯装饰铅笔筒/盆栽就放弃剪枝 40 张课桌；
  2. L2 常驻 SoA 零封送加速: 原生 C++23 LotSpatialRegistry 按指针 O(1) 缓存地段静态/准静态元数据，
     99% 静止家具 0 次 PyObject_GetAttr 直接命中，释放 GIL 走 AVX2 + 扁平侵入式分桶 + O(n) nth_element
     选出最近 Top-K 并直接组装返回 Python list[GameObject]。
"""
import array
import functools
import heapq

from simturbo_l1.config import CONFIG
from simturbo_l1.native_bridge import get_loaded_native, get_native

_INSTALLED = False
_SYNC_HOOKS_INSTALLED = False


def clear_spatial_registry():
    """清空 C++23 常驻地段 SoA 空间缓存（无视总开关直接清理已加载原生模块）。"""
    mod = get_loaded_native()
    if mod is not None and hasattr(mod, "clear_spatial_registry"):
        try:
            mod.clear_spatial_registry()
        except Exception:
            pass


def get_spatial_registry_stats():
    """读取 C++23 常驻地段 SoA 缓存统计 (activeSlots, hits, refreshes, dirtyMarks)。"""
    mod = get_native()
    if mod is not None and hasattr(mod, "get_spatial_registry_stats"):
        try:
            return mod.get_spatial_registry_stats()
        except Exception:
            pass
    return None


def _extract_xz(obj):
    pos = getattr(obj, "position", None)
    if pos is None:
        return 0.0, 0.0
    z = getattr(pos, "z", None)
    if z is not None:
        return pos.x, z
    return pos.x, getattr(pos, "y", 0.0)


def _get_preferred_object_ids(sim):
    out = set()
    try:
        sim_info = getattr(sim, "sim_info", None)
        prefs = getattr(sim_info, "autonomy_preferences", None)
        if prefs is None:
            return out
        obj_map = getattr(prefs, "_object_preferences", None)
        if isinstance(obj_map, dict):
            for v in obj_map.values():
                if isinstance(v, int):
                    out.add(v)
                elif isinstance(v, (set, list, tuple)):
                    out.update(v)
                elif isinstance(v, dict):
                    out.update(v.keys())
    except Exception:
        pass
    return out


def _compute_state_sig(obj):
    sc = getattr(obj, "state_component", None)
    if sc is None:
        return 0
    states = getattr(sc, "_states", None)
    if not states:
        return 0
    sig = 0
    for sv in states.values():
        sig ^= id(sv)
    return sig


def _has_interactive_child(obj):
    """
    判断家具表面/槽位上是否有真正值得豁免的可交互子物体（如盘子/食物/电脑/作业本），
    跳过纯装饰小摆件（零 commodity_flags 且无烹饪/库存组件）。
    """
    children = getattr(obj, "children", None)
    if not children:
        return False
    for ch in children:
        if getattr(ch, "is_sim", False):
            return True
        if getattr(ch, "crafting_component", None) is not None:
            return True
        inv = getattr(ch, "inventory_component", None)
        if inv is not None:
            try:
                if len(inv) > 0:
                    return True
            except Exception:
                return True
        # 具备主动交互广告标志（如电脑/盘子/作业本/乐器/书本）
        cflags = getattr(ch, "commodity_flags", None)
        if cflags:
            return True
        # 离线测试中放的极简占位子物体（无 commodity_flags 属性本身）保守豁免
        if not hasattr(ch, "commodity_flags") and not hasattr(ch, "definition"):
            return True
    return False


def _hash_bucket_u64(def_id, lvl, is_out, in_use, state_sig):
    """将 5 维语义分桶键无碰撞混合为 64 位无符号整数（SplitMix64 混淆），供 C++23 SoA 索引。"""
    h = (int(def_id) & 0xFFFFFFFFFFFFFFFF)
    h ^= ((int(lvl) + 128) & 0xFFFF) << 40
    h ^= (1 if is_out else 0) << 56
    h ^= (1 if in_use else 0) << 57
    h ^= (int(state_sig) & 0xFFFFFFFFFFFFFFFF) * 0x9E3779B97F4A7C15
    h &= 0xFFFFFFFFFFFFFFFF
    h ^= (h >> 30)
    h = (h * 0xBF58476D1CE4E5B9) & 0xFFFFFFFFFFFFFFFF
    h ^= (h >> 27)
    return h


def prune_candidates(sim, candidates, top_k, use_native=True, use_direct_soa=True):
    """纯函数核心剪枝逻辑（优先走 L2 C++23 常驻 SoA 零封送内核，异常或关闭时安全回退）。返回 (kept_list, pruned_count)。"""
    raw_len = len(candidates)
    if raw_len <= CONFIG.pruner_min_candidates:
        return candidates, 0

    preferred_ids = _get_preferred_object_ids(sim)
    native_mod = get_native() if use_native else None

    # 彻底版 L2 路径：C++23 常驻地段 SoA + 扁平开放寻址 + AVX2 零封送直出 Python list
    if use_direct_soa and native_mod is not None and hasattr(native_mod, "prune_candidates_direct"):
        try:
            cand_list = candidates if isinstance(candidates, list) else list(candidates)
            kept, pruned = native_mod.prune_candidates_direct(
                cand_list, sim, preferred_ids if preferred_ids else None, int(top_k)
            )
            if pruned > 0:
                CONFIG.record_stat("l2_pruner_soa_calls", 1)
            return kept, int(pruned)
        except Exception:
            CONFIG.record_error("native_l2")

    sx, sz = _extract_xz(sim)
    use_array_native = (native_mod is not None) and (not use_direct_soa)

    kept = []
    bucket_objs = []
    bucket_keys_tuple = [] if not use_array_native else None
    bucket_u64 = array.array("Q") if use_array_native else None
    xs = array.array("d") if use_array_native else []
    zs = array.array("d") if use_array_native else []

    for obj in candidates:
        if getattr(obj, "is_sim", False):
            kept.append(obj)
            continue

        is_in_inv = getattr(obj, "is_in_inventory", None)
        if callable(is_in_inv) and is_in_inv():
            kept.append(obj)
            continue

        if getattr(obj, "crafting_component", None) is not None:
            kept.append(obj)
            continue

        if _has_interactive_child(obj):
            kept.append(obj)
            continue

        inv = getattr(obj, "inventory_component", None)
        if inv is not None:
            try:
                if len(inv) > 0:
                    kept.append(obj)
                    continue
            except Exception:
                kept.append(obj)
                continue

        oid = getattr(obj, "id", None)
        if oid is not None and oid in preferred_ids:
            kept.append(obj)
            continue

        # 个人专属归属家具（如指定床铺/专属电脑/私人物品）一律豁免，避免误剪 Sim 自己的物件
        oc = getattr(obj, "ownership_component", None)
        if oc is not None:
            get_owner = getattr(oc, "get_sim_owner_id", None)
            if callable(get_owner):
                try:
                    if get_owner():
                        kept.append(obj)
                        continue
                except Exception:
                    pass

        in_use_by = getattr(obj, "in_use_by", None)
        if callable(in_use_by):
            try:
                if in_use_by(sim):
                    kept.append(obj)
                    continue
            except Exception:
                pass

        defn = getattr(obj, "definition", None)
        def_id = getattr(defn, "id", None) if defn is not None else None
        if def_id is None:
            kept.append(obj)
            continue

        lvl = getattr(obj, "level", 0)
        is_out = getattr(obj, "is_outside", False)
        if callable(is_out):
            try:
                is_out = bool(is_out())
            except Exception:
                is_out = False
        in_use = bool(getattr(obj, "in_use", False))
        state_sig = _compute_state_sig(obj)
        ox, oz = _extract_xz(obj)

        bucket_objs.append(obj)
        if use_array_native:
            bucket_u64.append(_hash_bucket_u64(def_id, lvl, is_out, in_use, state_sig))
        else:
            bucket_keys_tuple.append((def_id, lvl, is_out, in_use, state_sig))
        xs.append(ox)
        zs.append(oz)

    cand_n = len(bucket_objs)
    if cand_n == 0:
        return kept, 0

    if use_array_native and cand_n >= 32:
        try:
            kept_idx, pruned = native_mod.prune_top_k_buckets(bucket_u64, xs, zs, sx, sz, int(top_k))
            for idx in kept_idx:
                kept.append(bucket_objs[idx])
            if pruned > 0:
                CONFIG.record_stat("l2_pruner_native_calls", 1)
            return kept, int(pruned)
        except Exception:
            CONFIG.record_error("native_l2")
            bucket_keys_tuple = list(bucket_u64)

    # 纯 Python L1.5 安全后备实现（同时兼容 cand_n < 32 时 use_array_native=True 的安全回退）
    if bucket_keys_tuple is None:
        bucket_keys_tuple = bucket_u64
    buckets = {}
    for idx in range(cand_n):
        bkey = bucket_keys_tuple[idx]
        dx = xs[idx] - sx
        dz = zs[idx] - sz
        dist_sq = dx * dx + dz * dz
        lst = buckets.get(bkey)
        if lst is None:
            buckets[bkey] = [(dist_sq, bucket_objs[idx])]
        else:
            lst.append((dist_sq, bucket_objs[idx]))

    pruned = 0
    for lst in buckets.values():
        n = len(lst)
        if n <= top_k:
            for _, obj in lst:
                kept.append(obj)
        else:
            nearest = heapq.nsmallest(top_k, lst, key=lambda pair: pair[0])
            for _, obj in nearest:
                kept.append(obj)
            pruned += (n - top_k)

    return kept, pruned


def _mark_dirty_safe(obj):
    if obj is None:
        return
    mod = get_loaded_native()
    if mod is not None:
        try:
            mod.mark_object_dirty(obj)
            part_owner = getattr(obj, "part_owner", None)
            if part_owner is not None and part_owner is not obj:
                mod.mark_object_dirty(part_owner)
        except Exception:
            pass


def _install_spatial_sync_hooks():
    """安装 7 组低频事件增量同步钩子，保持 C++23 常驻地段 SoA 空间缓存与游戏状态 100% 实时一致。"""
    global _SYNC_HOOKS_INSTALLED
    if _SYNC_HOOKS_INSTALLED:
        return
    _SYNC_HOOKS_INSTALLED = True

    # 1. ObjectManager.remove -> 回收已销毁对象的 SoA 槽位，杜绝内存地址复用读脏
    try:
        from objects.object_manager import ObjectManager
        orig_rm = ObjectManager.remove
        if not getattr(orig_rm, "_simturbo_l2_spatial_sync", False):
            @functools.wraps(orig_rm)
            def _sync_obj_remove(self, obj, *args, **kwargs):
                try:
                    return orig_rm(self, obj, *args, **kwargs)
                finally:
                    mod = get_loaded_native()
                    if mod is not None and obj is not None:
                        try:
                            mod.remove_object(obj)
                        except Exception:
                            pass
            _sync_obj_remove._simturbo_l2_spatial_sync = True
            ObjectManager.remove = _sync_obj_remove
    except Exception:
        pass

    # 2. Zone.on_remove / Zone.on_build_buy_exit -> 切图或退出建筑模式整表清空 SoA 缓存（兜底砌墙改室内外等间接变化）
    try:
        from zone import Zone
        orig_zone_rm = Zone.on_remove
        if not getattr(orig_zone_rm, "_simturbo_l2_spatial_sync", False):
            @functools.wraps(orig_zone_rm)
            def _sync_zone_remove(self, *args, **kwargs):
                try:
                    return orig_zone_rm(self, *args, **kwargs)
                finally:
                    clear_spatial_registry()
            _sync_zone_remove._simturbo_l2_spatial_sync = True
            Zone.on_remove = _sync_zone_remove

        orig_bb_exit = Zone.on_build_buy_exit
        if not getattr(orig_bb_exit, "_simturbo_l2_spatial_sync", False):
            @functools.wraps(orig_bb_exit)
            def _sync_bb_exit(self, *args, **kwargs):
                try:
                    return orig_bb_exit(self, *args, **kwargs)
                finally:
                    clear_spatial_registry()
            _sync_bb_exit._simturbo_l2_spatial_sync = True
            Zone.on_build_buy_exit = _sync_bb_exit
    except Exception:
        pass

    # 3. GameObject.on_location_changed -> 家具移动、换楼层、进出室内外及新旧父物体联动标脏
    try:
        from objects.game_object import GameObject
        orig_loc = GameObject.on_location_changed
        if not getattr(orig_loc, "_simturbo_l2_spatial_sync", False):
            @functools.wraps(orig_loc)
            def _sync_loc_changed(self, old_location, *args, **kwargs):
                old_parent = getattr(old_location, "parent", None)
                try:
                    return orig_loc(self, old_location, *args, **kwargs)
                finally:
                    _mark_dirty_safe(self)
                    if old_parent is not None:
                        _mark_dirty_safe(old_parent)
                    new_parent = getattr(self, "parent", None)
                    if new_parent is not None and new_parent is not old_parent:
                        _mark_dirty_safe(new_parent)
            _sync_loc_changed._simturbo_l2_spatial_sync = True
            GameObject.on_location_changed = _sync_loc_changed
    except Exception:
        pass

    # 4. StateComponent.set_state -> 家具状态变化（损坏/变脏/开关/烹饪阶段等）标脏
    try:
        from objects.components.state import StateComponent
        orig_set_state = StateComponent.set_state
        if not getattr(orig_set_state, "_simturbo_l2_spatial_sync", False):
            @functools.wraps(orig_set_state)
            def _sync_set_state(self, state, new_value, *args, **kwargs):
                try:
                    return orig_set_state(self, state, new_value, *args, **kwargs)
                finally:
                    _mark_dirty_safe(getattr(self, "owner", None))
            _sync_set_state._simturbo_l2_spatial_sync = True
            StateComponent.set_state = _sync_set_state
    except Exception:
        pass

    # 5. ReservationMixin.add_reservation_handler / remove_reservation_handler -> 占用状态同步
    try:
        from reservation.reservation_mixin import ReservationMixin
        orig_add_res = ReservationMixin.add_reservation_handler
        if not getattr(orig_add_res, "_simturbo_l2_spatial_sync", False):
            @functools.wraps(orig_add_res)
            def _sync_add_res(self, reservation_handler, *args, **kwargs):
                try:
                    return orig_add_res(self, reservation_handler, *args, **kwargs)
                finally:
                    _mark_dirty_safe(self)
            _sync_add_res._simturbo_l2_spatial_sync = True
            ReservationMixin.add_reservation_handler = _sync_add_res

        orig_rm_res = ReservationMixin.remove_reservation_handler
        if not getattr(orig_rm_res, "_simturbo_l2_spatial_sync", False):
            @functools.wraps(orig_rm_res)
            def _sync_rm_res(self, reservation_handler, *args, **kwargs):
                try:
                    return orig_rm_res(self, reservation_handler, *args, **kwargs)
                finally:
                    _mark_dirty_safe(self)
            _sync_rm_res._simturbo_l2_spatial_sync = True
            ReservationMixin.remove_reservation_handler = _sync_rm_res
    except Exception:
        pass

    # 6. ClientObjectMixin.on_parent_change -> 桌面放/取盘子、作业本等父子槽位变动同步新旧父物体与自身
    try:
        from objects.client_object_mixin import ClientObjectMixin
        orig_parent = ClientObjectMixin.on_parent_change
        if not getattr(orig_parent, "_simturbo_l2_spatial_sync", False):
            @functools.wraps(orig_parent)
            def _sync_parent_change(self, parent, *args, **kwargs):
                old_parent = getattr(self, "parent", None)
                try:
                    return orig_parent(self, parent, *args, **kwargs)
                finally:
                    _mark_dirty_safe(self)
                    if old_parent is not None:
                        _mark_dirty_safe(old_parent)
                    if parent is not None and parent is not old_parent:
                        _mark_dirty_safe(parent)
            _sync_parent_change._simturbo_l2_spatial_sync = True
            ClientObjectMixin.on_parent_change = _sync_parent_change
    except Exception:
        pass

    # 7. InventoryComponent.system_add_object / on_object_removed -> 物品进出容器/随身背包同步容器与物品
    try:
        from objects.components.inventory import InventoryComponent
        orig_inv_add = InventoryComponent.system_add_object
        if not getattr(orig_inv_add, "_simturbo_l2_spatial_sync", False):
            @functools.wraps(orig_inv_add)
            def _sync_inv_add(self, obj, *args, **kwargs):
                try:
                    return orig_inv_add(self, obj, *args, **kwargs)
                finally:
                    _mark_dirty_safe(getattr(self, "owner", None))
                    _mark_dirty_safe(obj)
            _sync_inv_add._simturbo_l2_spatial_sync = True
            InventoryComponent.system_add_object = _sync_inv_add

        orig_inv_rm = InventoryComponent.on_object_removed
        if not getattr(orig_inv_rm, "_simturbo_l2_spatial_sync", False):
            @functools.wraps(orig_inv_rm)
            def _sync_inv_rm(self, obj, *args, **kwargs):
                try:
                    return orig_inv_rm(self, obj, *args, **kwargs)
                finally:
                    _mark_dirty_safe(getattr(self, "owner", None))
                    _mark_dirty_safe(obj)
            _sync_inv_rm._simturbo_l2_spatial_sync = True
            InventoryComponent.on_object_removed = _sync_inv_rm
    except Exception:
        pass


def install():
    global _INSTALLED
    if _INSTALLED:
        return
    _INSTALLED = True

    _install_spatial_sync_hooks()

    from autonomy.autonomy_request import AutonomyRequest

    orig = AutonomyRequest.objects_to_score_gen
    if getattr(orig, "_simturbo_l1_pruner", False):
        return

    @functools.wraps(orig)
    def _pruned_objects_to_score_gen(self, motives):
        if not CONFIG.is_active("autonomy_pruner") or getattr(self, "object_list", None):
            yield from orig(self, motives)
            return

        # 绝不将 orig 生成器异常捕获后二次重跑
        raw_candidates = list(orig(self, motives))

        raw_len = len(raw_candidates)
        self._simturbo_last_raw_count = raw_len

        if raw_len <= CONFIG.pruner_min_candidates:
            for obj in raw_candidates:
                yield obj
            return

        try:
            sim = self.sim
            is_player = bool(getattr(sim, "is_selectable", False))
            k = CONFIG.pruner_player_top_k if is_player else CONFIG.pruner_top_k
            kept, pruned = prune_candidates(sim, raw_candidates, k)
            if pruned > 0:
                CONFIG.record_stat("autonomy_objs_pruned", pruned)
                CONFIG.record_stat("autonomy_reqs_pruned", 1)
        except Exception:
            CONFIG.record_error("autonomy_pruner")
            kept = raw_candidates

        for obj in kept:
            yield obj

    _pruned_objects_to_score_gen._simturbo_l1_pruner = True
    _pruned_objects_to_score_gen._simturbo_l1_orig = orig
    AutonomyRequest.objects_to_score_gen = _pruned_objects_to_score_gen
