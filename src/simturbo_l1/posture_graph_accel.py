# -*- coding: utf-8 -*-
"""
SimTurbo L2.2 通用算法模块: PostureGraph A* 严格可采纳启发引擎 (C++23 AVX2 + 释 GIL)
根治痛点（20 秒实机 cProfile 实锤 81.4% = 23.01s 终极瓶颈）：
  1. EA 在 heuristic_fn_right / heuristic_fn_left 内部每次调用都 O(M) 重建全部 destinations 位置列表，
     导致 A* 初始化 N 个源节点时产生 O(N * M) 爆炸（科珀代尔高中 20 秒触发 2,168 万次 Part 坐标查询）；
  2. EA 对全部候选源节点（包括已经在 destinations 集合内、距离恒为 0.0 的自身节点！）反复调用
     C++ _pathing.estimate_distance_between_multiple_points 做昂贵导航网格寻路估算（16,271 次 = 17.06s）。

纯通用数学方案（零胶水、严格保持 A* 最优性与寻路正确性）：
  - 在 postures.posture_graph._shortest_path_gen 入口识别 heuristic_fn_right / heuristic_fn_left：
  - 右向搜索中，凡 body_target 属于 destinations 目标集者，dist_to_destinations 数学上恒为 0.0；
    跨楼层欧氏距离下界 d(a,b) = sqrt(dx^2 + dz^2) + |lvl_a - lvl_b| * 3.0m 严格满足 A* 可采纳性
    h(n) <= d_navmesh(n)（Sims 4 最低墙高 3.0m），真实绕墙/锁门/不可达仍由下游寻路器完整校验；
  - 批量源节点由 C++23 AVX2 + 释 GIL 一次算完并直写 dict 子类 _FastHeuristicCache，
    使 algos.py:120 的 1,000 次启发调用直接命中 C 级 dict.__getitem__，彻底消灭 11 秒发呆卡顿！
"""
from array import array
import functools
import math

from simturbo_l1.config import CONFIG
from simturbo_l1.native_bridge import get_native

_INSTALLED = False
_ACTIVE_PG_CTX = []  # 栈元素: (kind: "right"|"left", ctx_dict)，严格围绕每次 next(gen) 压栈/弹栈，100% 免疫 Cython 无 __closure__ 与协程交错
FLOOR_PENALTY = 3.0
_DEFAULT_COST_STANDARD = 1.0
_DEFAULT_NON_OPTIMAL_COST = 1000.0
_INF = float("inf")


class _FastHeuristicCache(dict):
    """与 EA BarebonesCache 接口完全兼容的 C 级 dict 直查启发缓存。"""
    __slots__ = ("_fallback",)

    def __init__(self, fallback):
        self._fallback = fallback

    def __missing__(self, node):
        val = self._fallback(node)
        self[node] = val
        return val

    __call__ = dict.__getitem__

    def __hash__(self):
        return id(self)


def _extract_level(routing_surface, fallback_target=None):
    rs = routing_surface
    if rs is None and fallback_target is not None:
        rs = getattr(fallback_target, "routing_surface", None)
    if rs is None:
        return 0.0
    sec = getattr(rs, "secondary_id", None)
    if sec is not None:
        return float(sec)
    if isinstance(rs, (int, float)):
        return float(rs)
    return 0.0


def _extract_loc_xyzl(loc, fallback_target=None):
    if loc is None:
        return None
    trans = getattr(loc, "transform", None)
    if trans is None:
        return None
    vec = getattr(trans, "translation", None)
    if vec is None:
        return None
    x = float(vec.x)
    z = getattr(vec, "z", None)
    z = float(vec.y) if z is None else float(z)
    lvl = _extract_level(getattr(loc, "routing_surface", None), fallback_target)
    return (x, z, lvl)


def _extract_pos_rs_xyzl(pos, rs):
    x = float(pos.x)
    z = getattr(pos, "z", None)
    z = float(pos.y) if z is None else float(z)
    return (x, z, _extract_level(rs))


def _scalar_dist(p1, p2):
    dx = p1[0] - p2[0]
    dz = p1[1] - p2[1]
    dl = p1[2] - p2[2]
    if dl < 0.0:
        dl = -dl
    return math.hypot(dx, dz) + dl * FLOOR_PENALTY


def _same_pt(p1, p2):
    dx = p1[0] - p2[0]
    dz = p1[1] - p2[1]
    return (dx * dx + dz * dz) <= 1e-10 and p1[2] == p2[2]


def _pack_points_soa(pts):
    if not pts:
        return None
    seen = set()
    xs = array("d")
    zs = array("d")
    ls = array("d")
    for p in pts:
        key = (round(p[0], 4), round(p[1], 4), p[2])
        if key in seen:
            continue
        seen.add(key)
        xs.append(p[0])
        zs.append(p[1])
        ls.append(p[2])
    if not xs:
        return None
    return (xs, zs, ls)


def _min_point_set_dist(src_pts, dst_soa, native_mod):
    if not src_pts or dst_soa is None:
        return 0.0
    dx, dz, dl = dst_soa
    if not dx:
        return 0.0
    if native_mod is not None and (len(src_pts) * len(dx) >= 8):
        sx = array("d", (p[0] for p in src_pts))
        sz = array("d", (p[1] for p in src_pts))
        sl = array("d", (p[2] for p in src_pts))
        return native_mod.min_euclidean_distance_points(sx, sz, sl, dx, dz, dl, FLOOR_PENALTY)
    best = _INF
    for p in src_pts:
        px, pz, pl = p
        for j in range(len(dx)):
            ddx = px - dx[j]
            ddz = pz - dz[j]
            ddl = pl - dl[j]
            if ddl < 0.0:
                ddl = -ddl
            d = math.hypot(ddx, ddz) + ddl * FLOOR_PENALTY
            if d < best:
                best = d
                if best <= 0.0:
                    return 0.0
    return 0.0 if best == _INF else best


def _extract_closure_map(fn):
    code = getattr(fn, "__code__", None)
    closure = getattr(fn, "__closure__", None)
    if code is None or not closure:
        return None, None
    freevars = code.co_freevars
    if len(freevars) != len(closure):
        return None, None
    ctx = {}
    try:
        for name, cell in zip(freevars, closure):
            ctx[name] = cell.cell_contents
    except ValueError:
        return None, None
    return code.co_name, ctx


def _extract_target_estimate_points(pg_service, target, graph_node, out_pts):
    get_est = getattr(pg_service, "_get_destination_locations_for_estimate", None)
    if get_est is not None:
        try:
            pairs = get_est(target, graph_node)
            if pairs:
                for pos, rs in pairs:
                    out_pts.append(_extract_pos_rs_xyzl(pos, rs))
                return
        except Exception:
            pass
    get_locs = getattr(target, "get_locations_for_posture", None)
    if get_locs is not None:
        locs = get_locs(graph_node)
        if locs:
            for loc in locs:
                pt = _extract_loc_xyzl(loc, target)
                if pt is not None:
                    out_pts.append(pt)


def _get_pref_cost_fn(distance_estimator):
    """优先直接读取 EA DistanceEstimator.get_preferred_object_cost（BarebonesCache.__call__=dict.__getitem__），缺失时再解包闭包。"""
    direct_fn = getattr(distance_estimator, "get_preferred_object_cost", None)
    if callable(direct_fn):
        return direct_fn
    est_fn = getattr(distance_estimator, "estimate_location_distance", None)
    if est_fn is None:
        return None
    est_target = getattr(est_fn, "uncached_function", est_fn)
    _, c1 = _extract_closure_map(est_target)
    if not c1:
        return None
    inv_fn = c1.get("get_inventory_distance")
    if inv_fn is None:
        return None
    inv_target = getattr(inv_fn, "uncached_function", inv_fn)
    _, c2 = _extract_closure_map(inv_target)
    if not c2:
        return None
    return c2.get("get_preferred_object_cost")


def _build_right_heuristic_cache(
    sources,
    ctx,
    mobile_node_type,
    cost_standard,
    non_optimal_cost,
    surface_type_object,
    constraint_cls,
    native_mod,
    swim_at_none=None,
):
    sim = ctx.get("sim")
    sim_location = ctx.get("sim_location")
    interaction = ctx.get("interaction")
    orig_destinations = ctx.get("destinations")
    path_left = ctx.get("path_left")
    constraint = ctx.get("constraint")
    pg_service = ctx.get("self")
    distance_estimator = ctx.get("distance_estimator")

    if sim_location is None or interaction is None or not path_left or orig_destinations is None:
        return None

    sim_xyzl = _extract_loc_xyzl(sim_location, sim)
    if sim_xyzl is None:
        return None

    path_left_last = path_left[-1]
    interaction_sim = getattr(interaction, "sim", sim)

    # O(M) 一次性提取全部目标对象的 body_target 集合：凡命中者 dist_to_destinations 数学恒为 0.0
    dest_body_targets = set()
    for d in orig_destinations:
        bt = getattr(d, "body_target", None)
        if bt is not None:
            dest_body_targets.add(bt)

    # 按 graph_node == SWIM_AT_NONE 分 2 槽懒构建去重目标坐标 SoA：
    # 严格兼容 EA PoolSeat（唯一区分 SWIM_AT_NONE 池内/陆地双侧 portal 坐标的对象）；常规陆地搜索仅建槽 0，零额外开销
    lazy_dest_soa = [None, None]
    lazy_dest_built = [False, False]

    def _get_dest_soa(graph_node):
        slot = 1 if (swim_at_none is not None and graph_node == swim_at_none) else 0
        if not lazy_dest_built[slot]:
            lazy_dest_built[slot] = True
            pts = []
            for bt in dest_body_targets:
                _extract_target_estimate_points(pg_service, bt, graph_node, pts)
            lazy_dest_soa[slot] = _pack_points_soa(pts)
        return lazy_dest_soa[slot]

    # 一次性解析 DistanceEstimator 的 5 种语义模式（免除每节点重复检查）
    # mode 0=直达, 1=单经停点, 2=物体/世界双经停点, 3=他人背包常量, 4=容器库存(书架/冰箱等)
    via_mode = 0
    via1 = (0.0, 0.0, 0.0)
    via2 = (0.0, 0.0, 0.0)
    d_sim_v1 = 0.0
    d_sim_v2 = 0.0
    is_put_in_inventory = False
    container_owners = None  # list[(owner_xyzl, d_sim_owner + pref_cost)]

    i_target = getattr(interaction, "target", None)
    if i_target is not None:
        carry_target = getattr(interaction, "carry_target", None)
        if carry_target is not None:
            c_parent = getattr(carry_target, "parent", None)
            if c_parent is None or c_parent != interaction_sim:
                get_inv = getattr(i_target, "get_inventory", None)
                inv = get_inv() if get_inv is not None else None
                if inv is None:
                    t_loc = getattr(i_target, "routing_location", None)
                    p1 = _extract_loc_xyzl(t_loc, i_target)
                    if p1 is not None:
                        via1 = p1
                        d_sim_v1 = _scalar_dist(sim_xyzl, via1)
                        via_mode = 1
                        is_put_in_inventory = bool(getattr(interaction, "is_put_in_inventory", False))
                        t_rs = getattr(t_loc, "routing_surface", None)
                        if surface_type_object is not None and getattr(t_rs, "type", None) == surface_type_object:
                            get_world = getattr(t_loc, "get_world_surface_location", None)
                            if get_world is not None:
                                p2 = _extract_loc_xyzl(get_world(), i_target)
                                if p2 is not None:
                                    via2 = p2
                                    d_sim_v2 = _scalar_dist(sim_xyzl, via2)
                                    via_mode = 2
                else:
                    inv_owner = getattr(inv, "owner", None)
                    if inv_owner is not None and getattr(inv_owner, "is_sim", False):
                        if inv_owner is not sim:
                            via_mode = 3
                    else:
                        via_mode = 4
                        pref_fn = _get_pref_cost_fn(distance_estimator)
                        container_owners = []
                        gen_fn = getattr(inv, "owning_objects_gen", None)
                        if gen_fn is not None:
                            for owner in gen_fn():
                                pos = None
                                if constraint_cls is not None and hasattr(constraint_cls, "get_validated_routing_position"):
                                    try:
                                        pos, _ = constraint_cls.get_validated_routing_position(owner)
                                    except Exception:
                                        pos = None
                                if pos is None:
                                    pos = getattr(owner, "position", None)
                                if pos is None:
                                    continue
                                owner_xyzl = _extract_pos_rs_xyzl(pos, getattr(owner, "routing_surface", None))
                                base_c = _scalar_dist(sim_xyzl, owner_xyzl)
                                if pref_fn is not None:
                                    try:
                                        base_c += float(pref_fn(owner))
                                    except Exception:
                                        pass
                                container_owners.append((owner_xyzl, base_c))

    def _loc_dist(loc_xyzl, is_mobile):
        if via_mode == 0:
            return _scalar_dist(sim_xyzl, loc_xyzl)
        if via_mode == 1:
            if is_put_in_inventory and is_mobile and _same_pt(sim_xyzl, loc_xyzl):
                return d_sim_v1
            return d_sim_v1 + _scalar_dist(via1, loc_xyzl)
        if via_mode == 2:
            if is_put_in_inventory and is_mobile and _same_pt(sim_xyzl, loc_xyzl):
                return d_sim_v1 if d_sim_v1 < d_sim_v2 else d_sim_v2
            t1 = d_sim_v1 + _scalar_dist(via1, loc_xyzl)
            t2 = d_sim_v2 + _scalar_dist(via2, loc_xyzl)
            return t1 if t1 < t2 else t2
        if via_mode == 3:
            return non_optimal_cost
        # via_mode == 4: 容器库存
        if not container_owners:
            return _scalar_dist(sim_xyzl, loc_xyzl)
        include_node = (not is_mobile) or (not _same_pt(sim_xyzl, loc_xyzl))
        best_c = _INF
        for owner_xyzl, base_c in container_owners:
            if base_c >= best_c:
                continue
            d = base_c + (_scalar_dist(owner_xyzl, loc_xyzl) if include_node else 0.0)
            if d < best_c:
                best_c = d
        return best_c if best_c != _INF else _scalar_dist(sim_xyzl, loc_xyzl)

    def _fallback_right(node):
        if mobile_node_type is not None and isinstance(node, mobile_node_type):
            graph_node = node.graph_node
            eff = node.prev
        else:
            graph_node = node
            eff = node

        body_obj = getattr(eff, "body", None)
        if body_obj is not None and getattr(body_obj, "target", None) is interaction_sim:
            return cost_standard

        bp = getattr(eff, "body_posture", None)
        is_mobile = bool(getattr(bp, "mobile", False)) if bp is not None else False

        best = _INF

        bt = getattr(eff, "body_target", None)
        if bt is not None:
            locs = bt.get_locations_for_posture(graph_node)
            if locs:
                pts = []
                for l in locs:
                    pt = _extract_loc_xyzl(l, bt)
                    if pt is not None:
                        pts.append(pt)
                if pts:
                    bd = min(_loc_dist(p, is_mobile) for p in pts)
                    if bt not in dest_body_targets:
                        d_soa = _get_dest_soa(graph_node)
                        if d_soa is not None:
                            bd += _min_point_set_dist(pts, d_soa, native_mod)
                    if bd < best:
                        best = bd

        st = getattr(eff, "surface_target", None)
        if st is not None:
            locs = st.get_locations_for_posture(graph_node)
            if locs:
                pts = []
                for l in locs:
                    pt = _extract_loc_xyzl(l, st)
                    if pt is not None:
                        pts.append(pt)
                if pts:
                    sd = min(_loc_dist(p, is_mobile) for p in pts)
                    if sd < best:
                        best = sd

        if best == _INF and constraint is not None and sim is not None:
            sim_pos = getattr(sim, "position", None)
            if sim_pos is not None:
                sim_pt = _extract_pos_rs_xyzl(sim_pos, getattr(sim, "routing_surface", None))
                for sub_c in constraint:
                    r_positions = getattr(sub_c, "routing_positions", None)
                    if not r_positions or getattr(sub_c, "routing_surface", None) is None:
                        continue
                    r_surfaces = sub_c.get_all_valid_routing_surfaces(empty_set_for_invalid=True)
                    if not r_surfaces:
                        continue
                    for rpos in r_positions:
                        for rs in r_surfaces:
                            d = _scalar_dist(sim_pt, _extract_pos_rs_xyzl(rpos, rs))
                            if d < best:
                                best = d

        if best == _INF:
            best = _loc_dist(sim_xyzl, is_mobile)
        if not math.isfinite(best):
            best = cost_standard
        if graph_node != path_left_last:
            best += cost_standard
        return best

    h_cache = _FastHeuristicCache(_fallback_right)

    # 批量快路径：当处于直达/单双经停模式且可用 C++23 AVX2 内核时，一次预填全部 sources 至 h_cache
    if native_mod is not None and via_mode in (0, 1, 2):
        nodes_list = sources if isinstance(sources, list) else list(sources)
        if len(nodes_list) >= 4:
            written = native_mod.compute_posture_heuristics_batch(
                nodes_list,
                h_cache,
                dest_body_targets,
                sim_xyzl[0],
                sim_xyzl[1],
                sim_xyzl[2],
                via_mode,
                via1[0],
                via1[1],
                via1[2],
                via2[0],
                via2[1],
                via2[2],
                1 if is_put_in_inventory else 0,
                interaction_sim,
                path_left_last,
                mobile_node_type,
                cost_standard,
                FLOOR_PENALTY,
            )
            CONFIG.record_stat("posture_astar_native_batches", 1)
            CONFIG.record_stat("posture_astar_batch_nodes", written)

    CONFIG.record_stat("posture_astar_right_calls", 1)
    return h_cache


def _build_left_heuristic_cache(
    ctx,
    mobile_node_type,
    cost_standard,
    carry_target_key,
    native_mod,
    swim_at_none=None,
):
    sim = ctx.get("sim")
    orig_destinations = ctx.get("destinations")
    constraint = ctx.get("constraint")
    pg_service = ctx.get("self")
    var_map = ctx.get("var_map")

    if orig_destinations is None or var_map is None:
        return None

    # 懒构建左向目标点集（按 graph_node == SWIM_AT_NONE 分 2 槽，严格兼容 PoolSeat 池内/陆地双侧坐标）
    # state = [meta_built, short_return_base_only, zero_targets_set, [soa_world, soa_swim], [built_world, built_swim]]
    lazy_state = [False, False, set(), [None, None], [False, False]]

    def _ensure_left_targets(graph_node):
        slot = 1 if (swim_at_none is not None and graph_node == swim_at_none) else 0
        if lazy_state[4][slot]:
            return lazy_state[3][slot]
        lazy_state[4][slot] = True
        first_meta = not lazy_state[0]
        lazy_state[0] = True
        carry_target = var_map.get(carry_target_key) if carry_target_key is not None else None
        pts = []
        zero_targets = lazy_state[2]

        c_def = getattr(carry_target, "definition", None) if carry_target is not None else None
        c_parent = getattr(carry_target, "parent", None) if carry_target is not None else None
        if carry_target is None or c_def is carry_target or (c_parent is not None and c_parent == sim):
            needs_constraint = False
            seen_targets = set()
            for dest in orig_destinations:
                bt = getattr(dest, "body_target", None)
                if bt is not None:
                    if first_meta:
                        zero_targets.add(bt)
                    if bt not in seen_targets:
                        seen_targets.add(bt)
                        _extract_target_estimate_points(pg_service, bt, graph_node, pts)
                else:
                    st = getattr(dest, "surface_target", None)
                    if st is not None:
                        if first_meta:
                            zero_targets.add(st)
                        if st not in seen_targets:
                            seen_targets.add(st)
                            _extract_target_estimate_points(pg_service, st, graph_node, pts)
                    else:
                        needs_constraint = True
            if needs_constraint and constraint is not None:
                if any(getattr(sc, "geometry", None) for sc in constraint):
                    for sc in constraint:
                        geom = getattr(sc, "geometry", None)
                        rs = getattr(sc, "routing_surface", None)
                        if geom is None or rs is None:
                            continue
                        lvl = _extract_level(rs)
                        poly_set = getattr(geom, "polygon", None)
                        if poly_set is None:
                            continue
                        for polygon in poly_set:
                            for corner in polygon:
                                cx = float(corner.x)
                                cz = getattr(corner, "z", None)
                                cz = float(corner.y) if cz is None else float(cz)
                                pts.append((cx, cz, lvl))
        else:
            is_in_inv_fn = getattr(carry_target, "is_in_inventory", None)
            if is_in_inv_fn is not None and is_in_inv_fn():
                inv = carry_target.get_inventory()
                if inv is not None and getattr(inv, "owner", None) is not None and getattr(inv.owner, "is_sim", False):
                    lazy_state[1] = True
                    return None
                if inv is not None:
                    for owner in inv.owning_objects_gen():
                        _extract_target_estimate_points(pg_service, owner, graph_node, pts)
            else:
                if first_meta:
                    zero_targets.add(carry_target)
                _extract_target_estimate_points(pg_service, carry_target, graph_node, pts)

        soa = _pack_points_soa(pts)
        lazy_state[3][slot] = soa
        return soa

    def _fallback_left(node):
        is_mobile_node = (mobile_node_type is not None and isinstance(node, mobile_node_type))
        if is_mobile_node:
            graph_node = node.graph_node
            eff = node.prev
            h_base = 0.0
        else:
            graph_node = node
            eff = node
            h_base = cost_standard

        bt = getattr(eff, "body_target", None)
        bp = getattr(eff, "body_posture", None)
        if bt is None or (bp is not None and getattr(bp, "is_vehicle", False)):
            return 0.0
        if is_mobile_node and getattr(bt, "is_sim", False):
            return 0.0

        dst_soa = _ensure_left_targets(graph_node)
        if lazy_state[1]:
            return h_base
        if bt in lazy_state[2]:
            return h_base

        if dst_soa is None:
            return h_base

        locs = bt.get_locations_for_posture(graph_node)
        if not locs:
            return h_base
        src_pts = []
        for loc in locs:
            pt = _extract_loc_xyzl(loc, bt)
            if pt is not None:
                src_pts.append(pt)
        if not src_pts:
            return h_base

        return h_base + _min_point_set_dist(src_pts, dst_soa, native_mod)

    CONFIG.record_stat("posture_astar_left_calls", 1)
    return _FastHeuristicCache(_fallback_left)


def _compute_right_sim_location(sim, path_left):
    """与 EA PostureGraphService._right_path_gen (L4878-4887) 100% 字节级一致地推导 sim_location。"""
    if path_left:
        last_node = path_left[-1]
        for node in reversed(path_left):
            bt = getattr(node, "body_target", None)
            if bt:
                locs = bt.get_locations_for_posture(last_node)
                if locs:
                    return locs[0]
    return getattr(sim, "routing_location", None)


def make_accelerated_heuristic(
    sources,
    heuristic_fn,
    mobile_node_type=None,
    cost_standard=_DEFAULT_COST_STANDARD,
    non_optimal_cost=_DEFAULT_NON_OPTIMAL_COST,
    surface_type_object=None,
    constraint_cls=None,
    carry_target_key=None,
    use_native=True,
    explicit_kind=None,
    explicit_ctx=None,
    swim_at_none=None,
):
    """独立可测入口：将 EA heuristic_fn_right / heuristic_fn_left（含 Cython cyfunction）替换为严格可采纳 L2.2 启发缓存。"""
    if heuristic_fn is None:
        return None
    raw_h = getattr(heuristic_fn, "uncached_function", heuristic_fn)

    co_name = None
    ctx = None
    if explicit_kind is not None and explicit_ctx is not None:
        raw_name = getattr(raw_h, "__name__", "") or getattr(getattr(raw_h, "__code__", None), "co_name", "")
        if explicit_kind == "right" and raw_name == "heuristic_fn_right":
            co_name = "heuristic_fn_right"
            ctx = explicit_ctx
        elif explicit_kind == "left" and raw_name == "heuristic_fn_left":
            co_name = "heuristic_fn_left"
            ctx = explicit_ctx
    if co_name is None:
        co_name, ctx = _extract_closure_map(raw_h)
    if co_name is None or ctx is None:
        return None

    native_mod = get_native() if use_native else None

    if co_name == "heuristic_fn_right":
        return _build_right_heuristic_cache(
            sources,
            ctx,
            mobile_node_type,
            cost_standard,
            non_optimal_cost,
            surface_type_object,
            constraint_cls,
            native_mod,
            swim_at_none=swim_at_none,
        )
    if co_name == "heuristic_fn_left":
        return _build_left_heuristic_cache(
            ctx,
            mobile_node_type,
            cost_standard,
            carry_target_key,
            native_mod,
            swim_at_none=swim_at_none,
        )
    return None


def _run_gen_with_ctx(gen, ctx_entry):
    """单 yield 状态机：围绕每次 send/throw 严格压栈/弹栈，完整支持连续 throw、GeneratorExit 与 close 清理。"""
    send_val = None
    pending_exc = None
    try:
        while True:
            _ACTIVE_PG_CTX.append(ctx_entry)
            try:
                if pending_exc is not None:
                    exc = pending_exc
                    pending_exc = None
                    item = gen.throw(exc)
                else:
                    item = gen.send(send_val)
            except StopIteration as stop:
                return stop.value
            finally:
                _ACTIVE_PG_CTX.pop()
            try:
                send_val = yield item
            except GeneratorExit:
                gen.close()
                raise
            except BaseException as exc:
                pending_exc = exc
                send_val = None
    finally:
        try:
            gen.close()
        except Exception:
            pass


def install():
    global _INSTALLED
    if _INSTALLED:
        return

    import algos
    from postures import posture_graph
    from postures.posture_graph import PostureGraphService
    _INSTALLED = True

    mobile_node_type = getattr(posture_graph, "_MobileNode", None)
    non_optimal_cost = float(getattr(posture_graph, "NON_OPTIMAL_PATH_DESTINATION", _DEFAULT_NON_OPTIMAL_COST))

    cost_standard = _DEFAULT_COST_STANDARD
    try:
        from postures.posture_specs import PostureOperation, PostureSpecVariable
        cost_standard = float(getattr(PostureOperation, "COST_STANDARD", _DEFAULT_COST_STANDARD))
        carry_target_key = getattr(PostureSpecVariable, "CARRY_TARGET", None)
    except Exception:
        carry_target_key = None

    surface_type_object = None
    try:
        from routing import SurfaceType
        surface_type_object = getattr(SurfaceType, "SURFACETYPE_OBJECT", None)
    except Exception:
        surface_type_object = None

    constraint_cls = None
    try:
        from interactions.constraints import Constraint
        constraint_cls = Constraint
    except Exception:
        constraint_cls = None

    gsi_archiver = None
    try:
        import gsi_handlers.posture_graph_handlers as pgh
        gsi_archiver = getattr(pgh, "archiver", None)
    except Exception:
        gsi_archiver = None

    # 1. 挂钩 PostureGraphService._right_path_gen / _left_path_gen 捕获实时 Python 参数上下文（100% 兼容 Cython posture_graph_x64.pyd！）
    orig_right = getattr(PostureGraphService, "_right_path_gen", None)
    if orig_right is not None and not getattr(orig_right, "_simturbo_pg_ctx", False):
        @functools.wraps(orig_right)
        def _ctx_right_path_gen(
            self,
            sim,
            interaction,
            distance_estimator,
            left_destinations,
            destinations,
            var_map,
            constraint,
            valid_edge_test,
            path_left,
            *args,
            **kwargs
        ):
            gen = orig_right(
                self,
                sim,
                interaction,
                distance_estimator,
                left_destinations,
                destinations,
                var_map,
                constraint,
                valid_edge_test,
                path_left,
                *args,
                **kwargs
            )
            if not CONFIG.is_active("posture_graph_accel"):
                return gen
            if gsi_archiver is not None and getattr(gsi_archiver, "enabled", False):
                return gen
            ctx = {
                "self": self,
                "sim": sim,
                "sim_location": _compute_right_sim_location(sim, path_left),
                "interaction": interaction,
                "destinations": destinations,
                "distance_estimator": distance_estimator,
                "path_left": path_left,
                "constraint": constraint,
                "var_map": var_map,
            }
            return _run_gen_with_ctx(gen, ("right", ctx))

        _ctx_right_path_gen._simturbo_pg_ctx = True
        try:
            PostureGraphService._right_path_gen = _ctx_right_path_gen
        except TypeError:
            pass

    orig_left = getattr(PostureGraphService, "_left_path_gen", None)
    if orig_left is not None and not getattr(orig_left, "_simturbo_pg_ctx", False):
        @functools.wraps(orig_left)
        def _ctx_left_path_gen(
            self,
            sim,
            source,
            destinations,
            interaction,
            constraint,
            var_map,
            valid_edge_test,
            is_complete,
            force_carry_path,
            *args,
            **kwargs
        ):
            gen = orig_left(
                self,
                sim,
                source,
                destinations,
                interaction,
                constraint,
                var_map,
                valid_edge_test,
                is_complete,
                force_carry_path,
                *args,
                **kwargs
            )
            if not CONFIG.is_active("posture_graph_accel"):
                return gen
            if gsi_archiver is not None and getattr(gsi_archiver, "enabled", False):
                return gen
            ctx = {
                "self": self,
                "sim": sim,
                "destinations": destinations,
                "interaction": interaction,
                "constraint": constraint,
                "var_map": var_map,
            }
            return _run_gen_with_ctx(gen, ("left", ctx))

        _ctx_left_path_gen._simturbo_pg_ctx = True
        try:
            PostureGraphService._left_path_gen = _ctx_left_path_gen
        except TypeError:
            pass

    # 2. 挂钩纯 Python 核心入口 algos.shortest_path_gen（必然被 Cython posture_graph_x64.pyd 跨模块调用！）
    #    [L3.0] 同时将整条 A* / Dijkstra 搜索主循环迁移至 C++23 原生二叉堆迭代器 FastShortestPathIter！
    orig_algos = getattr(algos, "shortest_path_gen", None)
    path_cls = getattr(algos, "Path", None)
    if orig_algos is not None and not getattr(orig_algos, "_simturbo_pg_accel", False):
        # 若先加载第三方 Mod（含 @functools.wraps）已覆写 algos.shortest_path_gen，则优雅让权不走原生替代路径，
        # 始终透传 orig_algos（仍可安全透传加速后的 heuristic_fn）
        orig_algos_mod = str(getattr(orig_algos, "__module__", "") or "")
        orig_algos_is_vanilla = (
            getattr(orig_algos, "__wrapped__", None) is None
            and orig_algos_mod == "algos"
        )

        @functools.wraps(orig_algos)
        def _fast_algos_shortest_path_gen(sources, is_destination_fn, get_neighbors_fn, cost_fn=None, heuristic_fn=None, maximum_iterations=100000, *args, **kwargs):
            active = CONFIG.is_active("posture_graph_accel")
            if active and sources is not None and not isinstance(sources, (dict, list, tuple, set, frozenset)):
                # 物化一次性迭代器，防止启发式预计算耗尽 sources 后导致下游搜索拿到空起点
                sources = tuple(sources)
            if active and _ACTIVE_PG_CTX and heuristic_fn is not None:
                if gsi_archiver is None or not getattr(gsi_archiver, "enabled", False):
                    try:
                        kind, ctx = _ACTIVE_PG_CTX[-1]
                        fast_h = make_accelerated_heuristic(
                            sources,
                            heuristic_fn,
                            mobile_node_type=mobile_node_type,
                            cost_standard=cost_standard,
                            non_optimal_cost=non_optimal_cost,
                            surface_type_object=surface_type_object,
                            constraint_cls=constraint_cls,
                            carry_target_key=carry_target_key,
                            use_native=True,
                            explicit_kind=kind,
                            explicit_ctx=ctx,
                            # posture_graph.SWIM_AT_NONE 在导入期恒为 None，直到进存档调用
                            # PostureGraphService.start() -> _cache_global_sim_default_values() 才赋值，必须动态读取
                            swim_at_none=getattr(posture_graph, "SWIM_AT_NONE", None),
                        )
                        if fast_h is not None:
                            heuristic_fn = fast_h
                    except Exception:
                        CONFIG.record_error("posture_graph_accel")

            if active and orig_algos_is_vanilla and not args and not kwargs and path_cls is not None:
                native_mod = get_native()
                if native_mod is not None and hasattr(native_mod, "fast_shortest_path_gen"):
                    max_iter_int = None
                    try:
                        if maximum_iterations is None or (isinstance(maximum_iterations, float) and not math.isfinite(maximum_iterations)):
                            max_iter_int = 1000000000
                        else:
                            max_iter_int = int(maximum_iterations)
                    except Exception:
                        CONFIG.record_error("posture_graph_accel")
                    if max_iter_int is not None:
                        # 拆离在 try 之外调用原生构造：用户 sources/heuristic_fn 业务异常如实传播，绝不误熔断或重跑 orig_algos
                        it = native_mod.fast_shortest_path_gen(
                            sources,
                            is_destination_fn,
                            get_neighbors_fn,
                            cost_fn,
                            heuristic_fn,
                            max_iter_int,
                            path_cls,
                        )
                        CONFIG.record_stat("graph_astar_native_calls", 1)
                        return it

            return orig_algos(sources, is_destination_fn, get_neighbors_fn, cost_fn, heuristic_fn, maximum_iterations, *args, **kwargs)

        _fast_algos_shortest_path_gen._simturbo_pg_accel = True
        algos.shortest_path_gen = _fast_algos_shortest_path_gen
