# -*- coding: utf-8 -*-
"""
SimTurbo L1.5 + L2 (BBXY C++23 Native) 综合测试与三方基准压测套件：
  Stage 1: Python 3.7 AST & 编译静态检查
  Stage 2: 19 项 EA v1.130 字节码契约检验 + SFU v3 零冲突校验
  Stage 3: 10 项全模块功能/语义等价性/热切换/ABI 引用计数泄漏测试
  Stage 4: 游戏内嵌 Python 3.7 实测 EA 原版 vs L1.5 Python vs L2 C++23 AVX2 微基准压测
"""
import ast
import configparser
import functools
import marshal
import os
import sys
import tempfile
import time
import types
import weakref
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

def _resolve_sims4_dir():
    env_dir = os.environ.get("SIMS4_DIR")
    candidates = ([env_dir] if env_dir else []) + [
        r"D:\The Sims 4",
        r"C:\Program Files\EA Games\The Sims 4",
        r"C:\Program Files (x86)\Origin Games\The Sims 4",
        r"C:\Program Files (x86)\Steam\steamapps\common\The Sims 4",
    ]
    for path in candidates:
        if path and os.path.isfile(os.path.join(path, "Data", "Simulation", "Gameplay", "simulation.zip")):
            return path
    return candidates[0]


SIMS4_DIR = _resolve_sims4_dir()
SIM_ZIP = os.path.join(SIMS4_DIR, "Data", "Simulation", "Gameplay", "simulation.zip")
CORE_ZIP = os.path.join(SIMS4_DIR, "Data", "Simulation", "Gameplay", "core.zip")


def _install_offline_sims4_stubs():
    sims4_mod = types.ModuleType("sims4")
    log_mod = types.ModuleType("sims4.log")

    class _DummyLogger(object):
        def __init__(self, *args, **kwargs): pass
        def info(self, *args, **kwargs): pass
        def warn(self, *args, **kwargs): pass
        def error(self, *args, **kwargs): pass
        def exception(self, *args, **kwargs): pass

    log_mod.Logger = _DummyLogger
    cmd_mod = types.ModuleType("sims4.commands")
    cmd_mod.CommandType = types.SimpleNamespace(Live=1)
    cmd_mod.Command = lambda *a, **kw: (lambda fn: fn)
    cmd_mod.CheatOutput = lambda conn: (lambda msg: None)

    sims4_mod.log = log_mod
    sims4_mod.commands = cmd_mod
    sys.modules["sims4"] = sims4_mod
    sys.modules["sims4.log"] = log_mod
    sys.modules["sims4.commands"] = cmd_mod


_install_offline_sims4_stubs()


def assert_eq(a, b, msg=""):
    if a != b:
        raise AssertionError("Assertion failed {}: {!r} != {!r}".format(msg, a, b))


def assert_true(cond, msg=""):
    if not cond:
        raise AssertionError("Assertion failed: {}".format(msg))


# =====================================================================
# Stage 1: Python 3.7 AST & 静态检查
# =====================================================================
def stage1_static_check():
    print("[Stage 1] Running Python 3.7 AST & static checks...")
    py_files = []
    for dp, _, fns in os.walk(SRC):
        for fn in sorted(fns):
            if fn.endswith(".py"):
                py_files.append(os.path.join(dp, fn))
    assert_true(len(py_files) == 21, "Expected 21 source files, got {}".format(len(py_files)))

    for fp in py_files:
        with open(fp, "r", encoding="utf-8") as f:
            src = f.read()
        tree = ast.parse(src, filename=fp)
        compile(tree, fp, "exec")
        for node in ast.walk(tree):
            if isinstance(node, ast.ExceptHandler) and node.type is None:
                raise AssertionError("Bare except found in {}:{}".format(fp, node.lineno))
    print("  PASS: {} Python files parsed & compiled cleanly on Python {}.".format(len(py_files), sys.version.split()[0]))


# =====================================================================
# Stage 2: 19 项 EA 实机字节码契约检验 + SFU v3 零冲突校验
# =====================================================================
def _load_pyc(zpath, member):
    with zipfile.ZipFile(zpath, "r") as zf:
        return marshal.loads(zf.read(member)[16:])


def _find_code(co, parts):
    if not parts:
        return co
    for c in co.co_consts:
        if isinstance(c, types.CodeType) and c.co_name == parts[0]:
            r = _find_code(c, parts[1:])
            if r is not None:
                return r
    return None


def _load_algos_or_reference():
    """加载 EA core.zip 中的真实 algos；无游戏本体的 CI 环境回退纯 Python 等价参考实现。"""
    if os.path.isfile(CORE_ZIP):
        if CORE_ZIP not in sys.path:
            sys.path.insert(0, CORE_ZIP)
        sys.modules.pop("algos", None)
        import algos
        return algos

    import heapq

    class _RefPath(list):
        def __init__(self, path, cost=0):
            super(_RefPath, self).__init__(path)
            self.cost = cost

    def _ref_shortest_path_gen(sources, is_destination_fn, get_neighbors_fn, cost_fn=None, heuristic_fn=None, maximum_iterations=100000):
        visited = {}
        queue = []
        seq = 0
        if isinstance(sources, dict):
            src_items = sources.items()
        else:
            src_items = ((s, 0.0) for s in sources)
        for node, g in src_items:
            h = 0.0 if heuristic_fn is None else heuristic_fn(node)
            heapq.heappush(queue, (g + h, seq, g, node, [node]))
            seq += 1
        iterations = 0
        while queue:
            iterations += 1
            if iterations > maximum_iterations:
                raise RuntimeError("Exceeded maximum {} iterations".format(maximum_iterations))
            _, _, g, node, path = heapq.heappop(queue)
            if node in visited:
                continue
            visited[node] = g
            if is_destination_fn(node):
                end_cost = 0.0 if cost_fn is None else cost_fn(node, None)
                yield _RefPath(path, g + end_cost)
            for nbr in get_neighbors_fn(node):
                if nbr in visited:
                    continue
                step = 1.0 if cost_fn is None else cost_fn(node, nbr)
                ng = g + step
                nh = 0.0 if heuristic_fn is None else heuristic_fn(nbr)
                heapq.heappush(queue, (ng + nh, seq, ng, nbr, path + [nbr]))
                seq += 1

    return types.SimpleNamespace(Path=_RefPath, shortest_path_gen=_ref_shortest_path_gen)


def stage2_ea_contract_check():
    if not (os.path.isfile(SIM_ZIP) and os.path.isfile(CORE_ZIP)):
        print("[Stage 2] SKIPPED: EA simulation.zip/core.zip not found in this environment (CI offline mode).")
        return
    print("[Stage 2] Verifying 75 EA v1.130 bytecode contracts & SFU/Unclogger coexistence rules...")
    contracts = [
        (SIM_ZIP, "zone.pyc", ["Zone", "update"], ("self", "absolute_ticks")),
        (SIM_ZIP, "zone.pyc", ["Zone", "on_remove"], ("self",)),
        (SIM_ZIP, "zone.pyc", ["Zone", "on_build_buy_exit"], ("self",)),
        (SIM_ZIP, "zone.pyc", ["Zone", "do_zone_spin_up"], None),
        (SIM_ZIP, "autonomy/autonomy_modes.pyc", ["FullAutonomy", "_run_gen"], None),
        (SIM_ZIP, "autonomy/autonomy_request.pyc", ["AutonomyRequest", "objects_to_score_gen"], ("self", "motives")),
        (SIM_ZIP, "autonomy/autonomy_component.pyc", ["AutonomyComponent", "_create_full_autonomy_alarm"], ("self", "time_until_trigger")),
        (SIM_ZIP, "broadcasters/broadcaster_service.pyc", ["BroadcasterService", "_update"], ("self",)),
        (SIM_ZIP, "broadcasters/environment_score/environment_score_component.pyc", ["EnvironmentScoreComponent", "is_mood_scoring_enabled"], ("self",)),
        (SIM_ZIP, "broadcasters/environment_score/environment_score_component.pyc", ["EnvironmentScoreComponent", "add_state_environment_score"], ("self", "environment_score_state")),
        (SIM_ZIP, "broadcasters/environment_score/environment_score_component.pyc", ["EnvironmentScoreComponent", "remove_state_environment_score"], ("self", "environment_score_state")),
        (SIM_ZIP, "broadcasters/environment_score/environment_score_component.pyc", ["EnvironmentScoreComponent", "get_environment_score"], ("self", "sim", "ignore_disabled_state")),
        (SIM_ZIP, "postures/posture_graph.pyc", ["PostureGraphService", "get_segmented_paths"], None),
        (SIM_ZIP, "postures/posture_scoring.pyc", ["PostureScoring", "build_relationship_bonuses"], ("sim", "sim_affinity_posture_scoring_data", "use_current_position_for_none", "sims_to_consider")),
        (SIM_ZIP, "situations/situation_manager.pyc", ["SituationManager", "update"], None),
        (SIM_ZIP, "filters/sim_filter_service.pyc", ["SimFilterService", "update"], None),
        (SIM_ZIP, "sims/sim_spawner_service.pyc", ["SimSpawnerService", "update"], None),
        (SIM_ZIP, "objects/components/tooltip_component.pyc", ["TooltipComponent", "update_object_tooltip"], ("self",)),
        (SIM_ZIP, "event_testing/test_base.pyc", ["BaseTest"], None),
        (CORE_ZIP, "caches.pyc", ["clear_all_caches"], ("force",)),
        # L2 常驻 SoA 增量同步/回收钩子契约 (8 项)
        (SIM_ZIP, "objects/object_manager.pyc", ["ObjectManager", "remove"], ("self", "obj")),
        (SIM_ZIP, "objects/game_object.pyc", ["GameObject", "on_location_changed"], ("self", "old_location")),
        (SIM_ZIP, "objects/components/state.pyc", ["StateComponent", "set_state"], ("self", "state", "new_value", "from_stat", "from_init", "from_load", "immediate", "force_update", "from_sync")),
        (SIM_ZIP, "reservation/reservation_mixin.pyc", ["ReservationMixin", "add_reservation_handler"], ("self", "reservation_handler")),
        (SIM_ZIP, "reservation/reservation_mixin.pyc", ["ReservationMixin", "remove_reservation_handler"], ("self", "reservation_handler")),
        (SIM_ZIP, "objects/client_object_mixin.pyc", ["ClientObjectMixin", "on_parent_change"], ("self", "parent")),
        (SIM_ZIP, "objects/components/inventory.pyc", ["InventoryComponent", "system_add_object"], ("self", "obj", "compact")),
        (SIM_ZIP, "objects/components/inventory.pyc", ["InventoryComponent", "on_object_removed"], ("self", "obj", "send_ui", "on_manager_remove")),
        # L2.2 PostureGraph A* 启发引擎契约 (7 项)
        (SIM_ZIP, "postures/posture_graph.pyc", ["_shortest_path_gen"], ("sim", "sources", "destinations", "force_carry_path")),
        (SIM_ZIP, "postures/posture_graph.pyc", ["PostureGraphService", "_right_path_gen"], ("self", "sim", "interaction", "distance_estimator", "left_destinations", "destinations", "var_map", "constraint", "valid_edge_test", "path_left")),
        (SIM_ZIP, "postures/posture_graph.pyc", ["PostureGraphService", "_left_path_gen"], ("self", "sim", "source", "destinations", "interaction", "constraint", "var_map", "valid_edge_test", "is_complete", "force_carry_path")),
        (SIM_ZIP, "postures/posture_graph.pyc", ["PostureGraphService", "_get_destination_locations_for_estimate"], ("route_target", "mobile_node")),
        (SIM_ZIP, "postures/posture_graph.pyc", ["DistanceEstimator", "__init__"], None),
        (CORE_ZIP, "algos.pyc", ["shortest_path_gen"], ("sources", "is_destination_fn", "get_neighbors_fn", "cost_fn", "heuristic_fn", "maximum_iterations")),
        (CORE_ZIP, "caches.pyc", ["BarebonesCache", "__missing__"], ("self", "key")),
        # L2.3 通用热路径 / 预约 / 选角过滤器契约 (12 项)
        (CORE_ZIP, "sims4/callback_utils.pyc", ["CallableTestList", "__call__"], ("self",)),
        (CORE_ZIP, "sims4/callback_utils.pyc", ["protected_callback", "__new__"], ("cls", "callback")),
        (CORE_ZIP, "sims4/collections.pyc", ["enumdict", "items"], ("self",)),
        (CORE_ZIP, "sims4/collections.pyc", ["enumdict", "__contains__"], ("self", "key")),
        (SIM_ZIP, "postures/posture.pyc", ["Posture", "is_valid_target"], ("cls", "sim", "target")),
        (SIM_ZIP, "postures/posture.pyc", ["Posture", "is_valid_transition"], ("cls", "destination_posture_type", "resolver")),
        (SIM_ZIP, "postures/posture_specs.pyc", ["PostureOperationBodyTransition", "validate"], ("self", "node", "sim", "var_map", "original_body_target")),
        (SIM_ZIP, "objects/base_object.pyc", ["BaseObject", "ref"], ("self", "callback")),
        (SIM_ZIP, "interactions/aop.pyc", ["AffordanceObjectPair", "__init__"], ("self", "affordance", "target", "sa", "si", "liabilities", "skip_safe_tests", "skip_test_on_execute")),
        (SIM_ZIP, "reservation/reservation_mixin.pyc", ["ReservationMixin", "may_reserve"], ("self", "reserver")),
        (SIM_ZIP, "objects/game_object.pyc", ["GameObject", "may_reserve"], ("self", "sim")),
        (SIM_ZIP, "filters/sim_filter_service.pyc", ["_SimFilterRequest", "_find_sims_matching_filter"], ("self", "constrained_sim_ids")),
        # L2.4 原生描述符 & CompoundTestList 契约 (5 项)
        (SIM_ZIP, "sims/sim.pyc", ["Sim", "sim_info"], ("self",)),
        (SIM_ZIP, "sims/sim_info_mixin.pyc", ["HasSimInfoBasicMixin", "species"], ("self",)),
        (SIM_ZIP, "sims/sim_info_mixin.pyc", ["HasSimInfoBasicMixin", "age"], ("self",)),
        (SIM_ZIP, "sims/sim_info_base_wrapper.pyc", ["SimInfoBaseWrapper", "age"], ("self",)),
        (SIM_ZIP, "event_testing/tests.pyc", ["CompoundTestList", "run_tests"], ("self", "resolver", "skip_safe_tests", "search_for_tooltip")),
        # L3.0 全图搜索 / 评估核 / 曲线数学 / 事件快路径 / 帧预算调度契约 (13 项)
        (CORE_ZIP, "algos.pyc", ["Path", "__init__"], ("self", "path", "cost")),
        (SIM_ZIP, "event_testing/resolver.pyc", ["Resolver", "__call__"], ("self", "test")),
        (SIM_ZIP, "event_testing/resolver.pyc", ["Resolver", "_get_participants_base"], ("self", "participant_type")),
        (SIM_ZIP, "event_testing/resolver.pyc", ["Resolver", "get_particpants_shared"], ("participant_type",)),
        (SIM_ZIP, "event_testing/resolver.pyc", ["DoubleObjectResolver", "get_participants"], ("self", "participant_type")),
        (SIM_ZIP, "event_testing/tests.pyc", ["TestSetInstance", "__new__"], ("cls", "resolver")),
        (CORE_ZIP, "sims4/utils.pyc", ["classproperty", "__get__"], ("self", "inst", "owner")),
        (SIM_ZIP, "interactions/base/interaction.pyc", ["Interaction", "commodity_flags"], ("cls",)),
        (SIM_ZIP, "interactions/base/interaction.pyc", ["Interaction", "is_affordance_available"], ("cls", "context")),
        (SIM_ZIP, "objects/definition.pyc", ["Definition", "has_build_buy_tag"], ("self",)),
        (CORE_ZIP, "sims4/math.pyc", ["LinearCurve", "get"], ("self", "val")),
        (SIM_ZIP, "autonomy/autonomy_modes.pyc", ["_SuperInteractionAutonomy", "_satisfies_active_desire"], ("self", "aop")),
        (SIM_ZIP, "event_testing/event_manager_service.pyc", ["EventManagerService", "_process_test_event"], ("self", "sim_info", "event_type", "custom_keys")),
        (SIM_ZIP, "autonomy/autonomy_modes.pyc", ["FullAutonomy", "_run_gen"], ("self", "timeline", "timeslice")),
        # 4.0 All-in-One: AOP 管线 / 互动枚举 / 姿势交集记忆化 / 原创节拍器与死锁卫士契约 (9 项)
        (SIM_ZIP, "interactions/base/super_interaction.pyc", ["SuperInteraction", "potential_interactions"], ("cls", "target", "context")),
        (SIM_ZIP, "interactions/base/super_interaction.pyc", ["SuperInteraction", "generate_aop"], ("cls", "target", "context")),
        (SIM_ZIP, "interactions/base/super_interaction.pyc", ["SuperInteraction", "_can_rally"], ("cls", "context")),
        (SIM_ZIP, "objects/script_object.pyc", ["ScriptObject", "super_affordances"], ("cls", "inst", "context")),
        (SIM_ZIP, "animation/posture_manifest.pyc", ["PostureManifestEntry", "intersect"], ("self", "other_manifest_entry")),
        (SIM_ZIP, "scheduling.pyc", ["Timeline", "simulate"], ("self", "until", "max_elements", "max_time_ms")),
        (SIM_ZIP, "scheduling.pyc", ["Timeline", "hard_stop"], ("self", "handle")),
        (SIM_ZIP, "time_service.pyc", ["TimeService", "update"], ("self", "time_slice")),
        (SIM_ZIP, "sims/sim.pyc", ["Sim", "push_super_affordance"], ("self", "super_affordance", "target", "context")),
    ]

    our_hooked_symbols = set()
    for zp, member, parts, expected_args in contracts:
        co = _load_pyc(zp, member)
        sub = _find_code(co, parts)
        assert_true(sub is not None, "Missing EA target {}:{}".format(member, ".".join(parts)))
        if expected_args is not None:
            actual_args = sub.co_varnames[:sub.co_argcount]
            assert_eq(actual_args, expected_args, "Signature mismatch for {}".format(".".join(parts)))
        our_hooked_symbols.add(".".join(parts))

    # 4.0: TimeService.update 与 Timeline.simulate 由智能软检测保护（遇 SFU/Unclogger 自动让权 COEXIST），
    # 其余 13 项 SFU 核心钩子保持严格 0 重叠！
    sfu_strict_zero_overlap = {
        "TimeService.start", "TimeService.on_zone_startup", "TimeService.stop",
        "AutonomyService._register", "AutonomyService._execute_request_gen", "AutonomyService.find_best_action_gen",
        "AutonomyComponent._run_full_autonomy_callback_gen", "AutonomyComponent._attempt_full_autonomy_gen",
        "AutonomyComponent._test_full_autonomy", "AutonomyComponent._push_interaction",
        "AutonomyComponent.get_time_until_next_update", "AutonomyComponent._schedule_next_full_autonomy_update",
        "FullAutonomy.test",
    }
    assert_eq(our_hooked_symbols & sfu_strict_zero_overlap, set(), "Strict SFU hook overlap detected!")
    print("  PASS: All {} EA bytecode contracts verified, 0 hard overlap (soft-coexist guarded on TimeService.update / Timeline.simulate).".format(len(contracts)))


# =====================================================================
# Stage 3: 10 项全覆盖单元与 ABI 引用计数泄漏测试
# =====================================================================
class MockVec3(object):
    __slots__ = ("x", "y", "z")
    def __init__(self, x, y, z):
        self.x = float(x); self.y = float(y); self.z = float(z)


class MockVec2(object):
    __slots__ = ("x", "y")
    def __init__(self, x, y):
        self.x = float(x); self.y = float(y)


class MockDef(object):
    __slots__ = ("id",)
    def __init__(self, did): self.id = did


class MockStateComp(object):
    def __init__(self, states): self._states = states


class MockTransform(object):
    def __init__(self, x, y, z): self.translation = MockVec3(x, y, z)


class MockObj(object):
    def __init__(self, oid, def_id, x, z, level=0, is_sim=False, in_inv=False,
                 children=None, inv_items=None, crafting=False, in_use=False,
                 in_use_sim=None, states=None, is_outside=False, valid_dist=True,
                 commodity_flags=None):
        self.id = oid
        self.definition = MockDef(def_id) if def_id is not None else None
        self.position = MockVec3(x, level * 3.0, z)
        self.transform = MockTransform(x, level * 3.0, z)
        self.parent = None
        self.routing_surface = level
        self.level = level
        self.is_sim = is_sim
        self._in_inv = in_inv
        self.children = children or []
        self.inventory_component = inv_items
        self.crafting_component = object() if crafting else None
        self.in_use = in_use
        self._in_use_sim = in_use_sim
        self.state_component = MockStateComp(states) if states is not None else None
        self.is_outside = is_outside
        self.valid_for_distribution = valid_dist
        self.commodity_flags = set(commodity_flags) if commodity_flags is not None else set()

    def is_in_inventory(self): return self._in_inv
    def in_use_by(self, sim): return self._in_use_sim is sim


class MockSimInfo(object):
    def __init__(self, pref_ids=None):
        self.autonomy_preferences = types.SimpleNamespace(_object_preferences={"bed": set(pref_ids or [])})


class MockSim(MockObj):
    def __init__(self, oid, x, z, level=0, selectable=False, pref_ids=None, user_directed_running=False):
        super().__init__(oid, 999999, x, z, level=level, is_sim=True)
        self.is_selectable = selectable
        self.sim_info = MockSimInfo(pref_ids)
        running = types.SimpleNamespace(is_user_directed=user_directed_running) if user_directed_running else None
        self.queue = types.SimpleNamespace(running=running)


def test_1_native_load_and_profiler():
    from simturbo_l1.native_bridge import get_native, get_native_status, load_native
    from simturbo_profiler.metrics import ProfilerStore

    mod = load_native(force_retry=True)
    assert_true(mod is not None, "L2 native simturbo_native_x64.pyd failed to load: " + get_native_status())
    ver, feat, threads = mod.get_build_info()
    assert_true(
        ver == "1.0.1" and "C++23" in feat and "AVX2" in feat and "AOP" in feat and "Pacing" in feat and "Watchdog" in feat and threads >= 1,
        "Unexpected build info: " + str((ver, feat, threads)),
    )

    store = ProfilerStore()
    store.zone_name = "Copperdale Highschool"
    for i in range(20):
        store.current.record_frame(12.0, False, "NORMAL", 3600, 23, {"FullAutonomy._run_gen": 5.0})
    store.switch_phase("BASELINE")
    for i in range(20):
        store.current.record_frame(35.0, False, "NORMAL", 3600, 23, {"FullAutonomy._run_gen": 20.0})
    rep = store.format_report()
    assert_true("A/B Phase Comparison Summary" in rep)
    print("  PASS Test 1: L2 Native loaded ({}) & Profiler A/B reporting.".format(get_native_status()))


def test_2_autonomy_pruner_l15_and_l2():
    from simturbo_l1.autonomy_pruner import (
        clear_spatial_registry,
        get_spatial_registry_stats,
        prune_candidates,
    )
    from simturbo_l1.config import CONFIG
    from simturbo_l1.native_bridge import get_native

    STATE_CLEAN = object()
    STATE_BROKEN = object()
    sim = MockSim(1, x=0.0, z=0.0, level=0, selectable=True, pref_ids={3009})

    # 模拟 3,671 物体大高中的核心痛点：课桌上摆纯装饰笔筒（无 commodity_flags）vs 摆有盘子/作业本（有 commodity_flags）
    deco_pencil_cup = MockObj(90001, def_id=9001, x=0, z=0, commodity_flags=set())
    homework_plate = MockObj(90002, def_id=9002, x=0, z=0, commodity_flags={"fun_or_homework"})

    candidates = []
    # 40 张摆着纯装饰笔筒的同款课桌 -> 必须能被精准剪成最近 4 张！
    for i in range(1, 41):
        candidates.append(MockObj(1000 + i, def_id=100, x=float(i), z=0.0, states={"clean": STATE_CLEAN}, children=[deco_pencil_cup]))
    # 5 张摆着作业本/盘子的同款课桌 -> 必须 100% 豁免保留！
    for i in range(1, 6):
        candidates.append(MockObj(1500 + i, def_id=100, x=50.0 + i, z=0.0, states={"clean": STATE_CLEAN}, children=[homework_plate]))
    # 12 个马桶：11 完好 + 1 损坏在最远
    for i in range(1, 12):
        candidates.append(MockObj(2500 + i, def_id=250, x=float(i), z=5.0, states={"clean": STATE_CLEAN}))
    candidates.append(MockObj(2599, def_id=250, x=60.0, z=60.0, states={"broken": STATE_BROKEN}))
    # 10 台电脑：3009 为认领电脑
    for i in range(1, 11):
        candidates.append(MockObj(3000 + i, def_id=300, x=float(i * 6), z=0.0))
    # 25 名 NPC
    for i in range(1, 26):
        candidates.append(MockSim(6000 + i, x=float(i), z=1.0))

    clear_spatial_registry()
    kept_py, pruned_py = prune_candidates(sim, candidates, top_k=CONFIG.pruner_player_top_k, use_native=False)
    kept_arr, pruned_arr = prune_candidates(sim, candidates, top_k=CONFIG.pruner_player_top_k, use_native=True, use_direct_soa=False)
    kept_soa, pruned_soa = prune_candidates(sim, candidates, top_k=CONFIG.pruner_player_top_k, use_native=True, use_direct_soa=True)

    assert_eq(pruned_arr, pruned_py, "L2 array-marshalling & Python pruner count mismatch!")
    assert_eq(pruned_soa, pruned_py, "L2 persistent SoA & Python pruner count mismatch!")
    assert_eq({o.id for o in kept_arr}, {o.id for o in kept_py}, "L2 array & Python kept-ID sets mismatch!")
    assert_eq({o.id for o in kept_soa}, {o.id for o in kept_py}, "L2 persistent SoA & Python kept-ID sets mismatch!")
    kept_ids = {o.id for o in kept_soa}
    deco_desks_kept = sorted(oid for oid in kept_ids if 1001 <= oid <= 1040)
    assert_eq(deco_desks_kept, [1001, 1002, 1003, 1004], "Deco-child desks must be pruned to nearest 4")
    for oid in list(range(1501, 1506)) + [2599, 3009] + list(range(6001, 6026)):
        assert_true(oid in kept_ids, "Exempt object {} was wrongly pruned!".format(oid))

    # 验证第二次调用 100% 命中常驻 SoA（0 次 PyObject_GetAttr 刷新）
    st1 = get_spatial_registry_stats()
    assert_eq(st1[0], len(candidates), "Active SoA slots must match candidate count")
    kept_soa2, pruned_soa2 = prune_candidates(sim, candidates, top_k=CONFIG.pruner_player_top_k, use_native=True, use_direct_soa=True)
    st2 = get_spatial_registry_stats()
    assert_eq(pruned_soa2, pruned_py)
    assert_eq({o.id for o in kept_soa2}, kept_ids)
    assert_eq(st2[1] - st1[1], len(candidates), "Second call must hit SoA cache for 100% of candidates")
    assert_eq(st2[2], st1[2], "Second call must incur 0 refreshes on clean objects")

    # 验证增量标脏实时生效：移动家具 / 改损坏状态 / 桌面新放作业本 / 销毁回收槽位
    native_mod = get_native()
    desk40 = candidates[39]  # id=1040, x=40.0
    desk39 = candidates[38]  # id=1039, x=39.0
    toilet11 = [o for o in candidates if o.id == 2511][0]

    desk40.position = MockVec3(0.5, 0.0, 0.0)
    native_mod.mark_object_dirty(desk40)
    desk39.children.append(homework_plate)
    native_mod.mark_object_dirty(desk39)
    toilet11.state_component._states["broken"] = STATE_BROKEN
    native_mod.mark_object_dirty(toilet11)

    kept_mut_py, pruned_mut_py = prune_candidates(sim, candidates, top_k=CONFIG.pruner_player_top_k, use_native=False)
    kept_mut_soa, pruned_mut_soa = prune_candidates(sim, candidates, top_k=CONFIG.pruner_player_top_k, use_native=True, use_direct_soa=True)
    assert_eq(pruned_mut_soa, pruned_mut_py, "Post-dirty pruned count mismatch!")
    assert_eq({o.id for o in kept_mut_soa}, {o.id for o in kept_mut_py}, "Post-dirty kept IDs must match Python 100%!")
    mut_ids = {o.id for o in kept_mut_soa}
    assert_true(1040 in mut_ids and 1039 in mut_ids and 2511 in mut_ids, "Dirty move/child/state mutations must reflect immediately")

    # 验证 remove_object 回收槽位
    st_before_rm = get_spatial_registry_stats()
    native_mod.remove_object(desk40)
    st_after_rm = get_spatial_registry_stats()
    assert_eq(st_after_rm[0], st_before_rm[0] - 1, "remove_object must decrement activeSlots")

    # 验证 5,000 次 prune_candidates_direct 高频引用计数零泄漏
    rc_sim_before = sys.getrefcount(sim)
    rc_obj0_before = sys.getrefcount(candidates[0])
    rc_last_before = sys.getrefcount(candidates[-1])
    for _ in range(5000):
        res_list, _ = native_mod.prune_candidates_direct(candidates, sim, None, 4)
        del res_list
    assert_eq(sys.getrefcount(sim), rc_sim_before, "prune_candidates_direct leaked sim refcount!")
    assert_eq(sys.getrefcount(candidates[0]), rc_obj0_before, "prune_candidates_direct leaked candidate[0] refcount!")
    assert_eq(sys.getrefcount(candidates[-1]), rc_last_before, "prune_candidates_direct leaked candidate[-1] refcount!")
    clear_spatial_registry()

    print("  PASS Test 2: AutonomyPruner L1.5 & L2 Persistent SoA bit-exact, incremental dirty sync & 5,000x 0 refcount leaks ({} -> {}, pruned={}).".format(
        len(candidates), len(kept_soa), pruned_soa
    ))


def test_3_and_4_native_fast_cache_and_refcounts():
    from simturbo_l1 import cache_accel
    from simturbo_l1.config import CONFIG

    mock_caches = types.SimpleNamespace(
        skip_cache=False,
        skip_cache_once=False,
        global_cache_version=1,
        all_cached_functions=weakref.WeakSet(),
    )

    calls = [0]

    class FakeTest(object):
        def qualifies_for_cache_clear(self): return True
        def _raw(self, actor=None, target=None):
            calls[0] += 1
            return (actor, target, calls[0])

    FakeTest.__call__ = cache_accel._make_fast_cached_test_wrapper(FakeTest._raw, mock_caches, prefer_native=True)
    assert_true(getattr(FakeTest.__call__, "_simturbo_l1_fast_test", False))
    assert_eq(len(mock_caches.all_cached_functions), 1, "Native FastCachedTest must register in WeakSet")

    ft = FakeTest()
    a1 = ft(actor="S1", target="O1")
    a2 = ft(actor="S1", target="O1")
    assert_eq(a1, a2)
    assert_eq(calls[0], 1)

    # 不可哈希参数安全回退不抛异常
    unhash_res = ft(actor=["list_unhashable"], target="O1")
    assert_eq(calls[0], 2)
    assert_eq(unhash_res[0], ["list_unhashable"])

    # global_cache_version 失效测试
    mock_caches.global_cache_version += 1
    a3 = ft(actor="S1", target="O1")
    assert_true(a3 != a1 and calls[0] == 3)

    # 10,000 次高频引用计数泄漏压测
    rc_before = sys.getrefcount(ft)
    for _ in range(10000):
        ft(actor="S1", target="O1")
    rc_after = sys.getrefcount(ft)
    assert_eq(rc_before, rc_after, "FastCachedTest refcount leak!")

    # 普通 @cached (FastCached) + maxsize 淘汰测试
    c_calls = [0]
    def raw_calc(x, y=1):
        c_calls[0] += 1
        if isinstance(x, list):
            return len(x) + y + c_calls[0]
        return x * 10 + y + c_calls[0]

    fast_c = cache_accel._make_fast_cached_wrapper(raw_calc, mock_caches, maxsize=2, prefer_native=True)
    v1 = fast_c(1, y=2)
    assert_eq(fast_c(1, y=2), v1)
    assert_eq(c_calls[0], 1)
    fast_c(2, y=2)
    fast_c(3, y=2)  # 超过 maxsize=2，淘汰 (1, y=2)
    assert_eq(len(fast_c.cache), 2)
    assert_true(fast_c(1, y=2) != v1, "Oldest entry should have been evicted by maxsize")
    # 不可哈希列表安全回退
    assert_true(fast_c([1], y=0) is not None)

    # Tooltip blocker 检查
    CONFIG.enabled = True
    CONFIG.cache_accel = True
    cache_accel._IN_TOOLTIP_DEPTH = 1
    assert_true(cache_accel._should_block_clear_all_caches())
    cache_accel._IN_TOOLTIP_DEPTH = 0
    assert_true(not cache_accel._should_block_clear_all_caches())
    print("  PASS Test 3 & 4: Native C++23 FastCachedTest & FastCached (WeakSet, maxsize, unhashable fallback, 0 refcount leaks).")


def test_5_broadcaster_l2_equivalence():
    from simturbo_l1.broadcaster_accel import fast_broadcaster_update

    class MockPoly(object):
        def __init__(self, c, r): self._c = c; self._r = r
        def centroid(self): return self._c
        def radius(self): return self._r

    class MockConstraint(object):
        def __init__(self, valid, c=None, r=None):
            self.valid = valid
            self.geometry = types.SimpleNamespace(polygon=MockPoly(c, r)) if (c is not None and r is not None) else None
            self._c = c; self._r = r

    class MockAllowObjects(object):
        def __init__(self, flag): self._flag = flag
        def is_affecting_objects(self): return (self._flag, None)

    class MockBroadcaster(object):
        def __init__(self, bid, allow_sims, allow_objs, constraint, kill_oid=None):
            self.bid = bid
            self.allow_sims = allow_sims
            self.allow_objects = MockAllowObjects(allow_objs)
            self._constraint = constraint
            self.kill_oid = kill_oid
            self.processed = 0
            self.applied = []
        def get_constraint(self): return self._constraint
        def can_affect(self, obj): return self.allow_sims if obj.is_sim else self.allow_objects.is_affecting_objects()[0]
        def apply_broadcaster_effect(self, obj):
            self.applied.append((self.bid, obj.id))
            if self.kill_oid == obj.id:
                obj.valid_for_distribution = False
        def on_processed(self): self.processed += 1

    class MockBroadcasterService(object):
        def __init__(self, bcs, objs):
            self._bcs = bcs; self._objs = objs; self._object_cache = set(objs); self.callbacks_called = 0
        def _activate_pending_broadcasters(self): pass
        def get_broadcasters_gen(self): return iter(self._bcs)
        def _get_all_objects_gen(self): return list(self._objs)
        def _is_location_affected(self, constraint, transform, rs):
            if constraint._c is None: return True
            cx = constraint._c.x
            cz = getattr(constraint._c, "z", None)
            if cz is None: cz = constraint._c.y
            dx = transform.translation.x - cx
            dz = transform.translation.z - cz
            return (dx * dx + dz * dz) <= (constraint._r * constraint._r)
        def _on_update_callbacks(self): self.callbacks_called += 1
        def orig_update(self):
            try:
                self._activate_pending_broadcasters()
                cur = set(self.get_broadcasters_gen())
                for obj in self._get_all_objects_gen():
                    ot = None; aff = False
                    for bc in cur:
                        if bc.can_affect(obj):
                            c = bc.get_constraint()
                            if not c.valid: continue
                            if ot is None: ot = obj.transform if obj.parent is None else obj.parent.transform
                            if self._is_location_affected(c, ot, obj.routing_surface):
                                bc.apply_broadcaster_effect(obj)
                                if not obj.valid_for_distribution: aff = False; break
                                aff = True
                    if not aff and self._object_cache is not None:
                        self._object_cache.discard(obj)
                for bc in cur: bc.on_processed()
            finally:
                self._on_update_callbacks()

    def build_world():
        objs = [MockObj(i, 10, x=(i % 20) * 3.0, z=(i // 20) * 3.0) for i in range(1, 201)]
        sims = [MockSim(1000 + i, x=i * 2.5, z=i * 1.5) for i in range(1, 21)]
        bcs = [
            MockBroadcaster("B_SIM_V3", True, False, MockConstraint(True, MockVec3(10, 0, 10), 8.0)),
            MockBroadcaster("B_OBJ_V2", False, True, MockConstraint(True, MockVec2(20, 12), 6.0)),
            MockBroadcaster("B_GLOBAL", True, True, MockConstraint(True, None, None)),
            MockBroadcaster("B_INVALID", True, True, MockConstraint(False, MockVec3(0, 0, 0), 5.0)),
            MockBroadcaster("B_KILLER", False, True, MockConstraint(True, MockVec3(3, 0, 0), 4.0), kill_oid=1),
        ]
        return MockBroadcasterService(bcs, objs + sims)

    s_orig = build_world()
    s_l2 = build_world()
    s_orig.orig_update()
    fast_broadcaster_update(s_l2, use_native=True)

    orig_nk = sorted(pair for b in s_orig._bcs for pair in b.applied if pair[1] != 1)
    l2_nk = sorted(pair for b in s_l2._bcs for pair in b.applied if pair[1] != 1)
    assert_eq(l2_nk, orig_nk, "L2 Broadcaster effects mismatch!")
    assert_eq({o.id for o in s_l2._object_cache}, {o.id for o in s_orig._object_cache})
    assert_eq([b.processed for b in s_l2._bcs], [b.processed for b in s_orig._bcs])
    assert_eq(s_l2.callbacks_called, s_orig.callbacks_called)
    print("  PASS Test 5: L2 C++23 AVX2 BroadcasterService._update 100% equivalence ({} effects).".format(len(l2_nk)))


def test_6_and_7_lod_and_breaker():
    from simturbo_l1.npc_lod import compute_lod_timespan
    from simturbo_l1.config import L1Config

    class FakeTS(object):
        def __init__(self, ticks): self._t = int(ticks)
        def in_ticks(self): return self._t
    make_ts = lambda minutes=0: FakeTS(int(minutes * 60))

    active = MockSim(1, 0, 0, selectable=True)
    npc_far = MockSim(5, 50, 0, selectable=False)
    fam_far = MockSim(2, 50, 0, selectable=True)
    base = make_ts(10)
    ts, th = compute_lod_timespan(fam_far, active, base, make_ts, FakeTS)
    assert_true(not th)
    ts, th = compute_lod_timespan(npc_far, active, base, make_ts, FakeTS)
    assert_true(th and ts.in_ticks() == int(base.in_ticks() * 2.4))

    cfg = L1Config()
    cfg.enabled = True
    assert_true(not cfg.record_error("npc_lod"))
    assert_true(not cfg.record_error("npc_lod"))
    assert_true(cfg.record_error("npc_lod"))
    assert_true(not cfg.is_active("npc_lod"))
    print("  PASS Test 6 & 7: NPC LOD & Circuit Breaker.")


def test_8_ini_cache():
    from simturbo_l1 import ini_cache
    from simturbo_l1.config import CONFIG

    CONFIG.enabled = True
    CONFIG.ini_cache = True
    ini_cache.install()
    ini_cache.clear_ini_cache()

    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "sample.ini")
        with open(p, "w", encoding="utf-8") as f:
            f.write("[Settings]\nalpha = 10\nflag = true\n")

        # 1. 首次读取 + 同实例反复读取（走 same-inst 极速短路）
        cp = configparser.ConfigParser()
        assert_eq(cp.read(p), [p])
        assert_eq(cp.getint("Settings", "alpha"), 10)
        before_same = CONFIG.stats["ini_reads_cached_same_inst"]
        assert_eq(cp.read(p), [p])
        assert_eq(CONFIG.stats["ini_reads_cached_same_inst"], before_same + 1)

        # 2. 新实例读取同一文件（走内存只读快照，零磁盘 I/O）
        cp2 = configparser.ConfigParser()
        before_snap = CONFIG.stats["ini_reads_cached_snapshot"]
        assert_eq(cp2.read(p), [p])
        assert_eq(CONFIG.stats["ini_reads_cached_snapshot"], before_snap + 1)
        assert_eq(cp2.getboolean("Settings", "flag"), True)

        # 3. 内存写入后，同一实例再次 read 必须正确恢复磁盘值
        cp2.set("Settings", "alpha", "999")
        assert_eq(cp2.getint("Settings", "alpha"), 999)
        cp2.read(p)
        assert_eq(cp2.getint("Settings", "alpha"), 10)

        # 4. 通过 ConfigParser.write() 同毫秒写盘后，必须立刻 0 延迟感知新值！
        cp_writer = configparser.ConfigParser()
        cp_writer["Settings"] = {"alpha": "2048", "flag": "false"}
        with open(p, "w", encoding="utf-8") as f:
            cp_writer.write(f)
        cp.read(p)
        assert_eq(cp.getint("Settings", "alpha"), 2048)
        assert_eq(cp.getboolean("Settings", "flag"), False)
    print("  PASS Test 8: Universal configparser.read (mtime+size) transparent cache & invalidation.")


def test_9_and_10_env_score_and_posture_cache():
    # 测试环境分状态缓存和姿势关系加成微缓存逻辑契约
    from simturbo_l1 import env_score_accel, posture_accel
    from simturbo_l1.config import CONFIG

    # 离线模拟 EnvironmentScoreComponent 与 PostureScoring 验证安装与缓存逻辑
    mock_caches = types.ModuleType("caches")
    mock_caches.global_cache_version = 10
    sys.modules["caches"] = mock_caches

    disabled_val = object()
    enabled_val = object()
    eval_calls = [0]
    score_calls = [0]

    class FakeEnvComp(object):
        def __init__(self):
            self._state_environment_scores = []
        def add_state_environment_score(self, s): self._state_environment_scores.append(s)
        def remove_state_environment_score(self, s): self._state_environment_scores.remove(s)
        def is_mood_scoring_enabled(self):
            eval_calls[0] += 1
            for s in self._state_environment_scores:
                if s.state_value is disabled_val:
                    return False
            return True
        def get_environment_score(self, sim=None, ignore_disabled_state=False):
            score_calls[0] += 1
            return (1.0, score_calls[0])

    # 挂临时模块以测真实 install()
    mod_esc = types.ModuleType("broadcasters.environment_score.environment_score_component")
    mod_esc.EnvironmentScoreComponent = FakeEnvComp
    sys.modules["broadcasters"] = types.ModuleType("broadcasters")
    sys.modules["broadcasters.environment_score"] = types.ModuleType("broadcasters.environment_score")
    sys.modules["broadcasters.environment_score.environment_score_component"] = mod_esc

    rel_calls = [0]
    class FakePostureScoring(object):
        @staticmethod
        def build_relationship_bonuses(sim, sim_affinity_posture_scoring_data, use_current_position_for_none=False, sims_to_consider=None):
            rel_calls[0] += 1
            return {"simA": 5.0}

    mod_ps = types.ModuleType("postures.posture_scoring")
    mod_ps.PostureScoring = FakePostureScoring
    sys.modules["postures"] = types.ModuleType("postures")
    sys.modules["postures.posture_scoring"] = mod_ps

    CONFIG.enabled = True
    CONFIG.env_score_accel = True
    CONFIG.posture_cache = True
    env_score_accel.install()
    posture_accel.install()

    comp = FakeEnvComp()
    assert_true(comp.is_mood_scoring_enabled())
    assert_true(comp.is_mood_scoring_enabled())
    assert_eq(eval_calls[0], 1, "is_mood_scoring_enabled should cache O(1) result")
    st_dis = types.SimpleNamespace(state_value=disabled_val)
    comp.add_state_environment_score(st_dis)
    assert_true(not comp.is_mood_scoring_enabled(), "add_state must invalidate cached flag")
    comp.remove_state_environment_score(st_dis)
    assert_true(comp.is_mood_scoring_enabled(), "remove_state must invalidate cached flag")

    sim_mock = MockSim(7, 0, 0)
    sc1 = comp.get_environment_score(sim_mock)
    sc2 = comp.get_environment_score(sim_mock)
    assert_eq(sc1, sc2)
    assert_eq(score_calls[0], 1)
    mock_caches.global_cache_version += 1
    assert_true(comp.get_environment_score(sim_mock) != sc1)

    # L2.3 PostureScoring 空间一致性微缓存测试（含空 set() / 非空 sims_to_consider / 坐标移动失效）
    b1 = FakePostureScoring.build_relationship_bonuses(sim_mock, None, False, set())
    b1["mutated"] = 999.0  # 外部修改不应污染缓存
    b2 = FakePostureScoring.build_relationship_bonuses(sim_mock, None, False, set())
    b3 = FakePostureScoring.build_relationship_bonuses(sim_mock, None, False, None)
    assert_eq(rel_calls[0], 1, "Empty set() and None sims_to_consider must share cache hit")
    assert_true("mutated" not in b2 and "mutated" not in b3, "Returned posture bonus dict must be an isolated shallow copy")
    # 传入不同 sims_to_consider -> 必须独立缓存键
    sim_other = MockSim(8, 2, 2)
    FakePostureScoring.build_relationship_bonuses(sim_mock, None, False, {sim_other})
    assert_eq(rel_calls[0], 2)
    FakePostureScoring.build_relationship_bonuses(sim_mock, None, False, {sim_other})
    assert_eq(rel_calls[0], 2, "Repeated same sims_to_consider must hit")
    # 即使 global_cache_version 抖动（如饥饿衰减），同坐标 200ms 内仍命中
    mock_caches.global_cache_version += 10
    FakePostureScoring.build_relationship_bonuses(sim_mock, None, False, set())
    assert_eq(rel_calls[0], 2, "Noisy global_cache_version bump must not thrash spatial bonus cache")
    # Sim 移动位置 -> 必须立刻失效重算
    sim_mock.position = MockVec3(12.0, 0.0, 5.0)
    FakePostureScoring.build_relationship_bonuses(sim_mock, None, False, set())
    assert_eq(rel_calls[0], 3, "Sim position change must invalidate spatial bonus cache")
    posture_accel.clear_posture_cache()
    FakePostureScoring.build_relationship_bonuses(sim_mock, None, False, set())
    assert_eq(rel_calls[0], 4, "clear_posture_cache must clear entries")
    print("  PASS Test 9 & 10: EnvironmentScoreComponent O(1) cache & PostureScoring L2.3 spatial micro-cache.")


def test_11_posture_graph_astar_l22():
    import collections
    import heapq
    import math
    from simturbo_l1 import posture_graph_accel
    from simturbo_l1.config import CONFIG
    from simturbo_l1.native_bridge import get_native

    native_mod = get_native()
    assert_true(native_mod is not None, "Native L2.2 module must be loaded for Test 11")

    _MobileNode = collections.namedtuple("_MobileNode", ("graph_node", "prev"))
    SURFACETYPE_OBJECT = 42

    class MockRS(object):
        __slots__ = ("secondary_id", "type")
        def __init__(self, lvl, stype=0):
            self.secondary_id = lvl
            self.type = stype

    class MockLoc(object):
        __slots__ = ("transform", "routing_surface", "_world_loc")
        def __init__(self, x, z, lvl=0, stype=0, world_loc=None):
            self.transform = MockTransform(x, lvl * 3.0, z)
            self.routing_surface = MockRS(lvl, stype)
            self._world_loc = world_loc
        def get_world_surface_location(self):
            return self._world_loc

    class MockPGTarget(object):
        def __init__(self, tid, x, z, lvl=0, is_sim=False, extra_locs=None, parent=None, inv=None, stype=0, world_loc=None):
            self.id = tid
            self.is_sim = is_sim
            self.parent = parent
            self.definition = object()
            self._inv = inv
            self.position = MockVec3(x, lvl * 3.0, z)
            self.routing_surface = MockRS(lvl, stype)
            self.routing_location = MockLoc(x, z, lvl, stype, world_loc)
            self._locs = [self.routing_location] + list(extra_locs or [])
            self.est_calls = 0
        def get_locations_for_posture(self, graph_node):
            return self._locs
        def get_position_and_routing_surface_for_posture(self, graph_node):
            self.est_calls += 1
            return [(loc.transform.translation, loc.routing_surface) for loc in self._locs]
        def get_inventory(self):
            return self._inv
        def is_in_inventory(self):
            return self._inv is not None

    class MockSpec(object):
        def __init__(self, name, body_target, surface_target=None, mobile=False, is_vehicle=False):
            self.name = name
            self.body_target = body_target
            self.body = types.SimpleNamespace(target=body_target)
            self.surface_target = surface_target
            self.body_posture = types.SimpleNamespace(mobile=mobile, is_vehicle=is_vehicle)
        def __repr__(self):
            return "Spec({})".format(self.name)

    class MockBarebonesCache(dict):
        def __init__(self, fn):
            self.uncached_function = fn
        def __missing__(self, k):
            v = self.uncached_function(k)
            self[k] = v
            return v
        __call__ = dict.__getitem__

    class MockPGService(object):
        def _get_destination_locations_for_estimate(self, target, graph_node):
            return target.get_position_and_routing_surface_for_posture(graph_node)

    # 忠实复现 EA core/algos.py shortest_path_gen (A* 搜索主循环)
    def run_astar(sources_dict, is_dest_fn, get_neighbors_fn, cost_fn, h_fn):
        min_costs = dict(sources_dict)
        queue = [(c + (0.0 if h_fn is None else h_fn(s)), idx, s) for idx, (s, c) in enumerate(min_costs.items())]
        heapq.heapify(queue)
        seq = len(queue)
        prev = {}
        visited = set()
        while queue:
            _, _, curr = heapq.heappop(queue)
            if isinstance(curr, tuple) and len(curr) == 2 and curr[0] == "PATH":
                return curr[1]
            if curr in visited:
                continue
            visited.add(curr)
            c_curr = min_costs[curr]
            if is_dest_fn(curr):
                path = [curr]
                p = prev.get(curr)
                while p is not None:
                    path.append(p)
                    p = prev.get(p)
                path.reverse()
                seq += 1
                heapq.heappush(queue, (c_curr + (0.0 if h_fn is None else h_fn(curr)), seq, ("PATH", (path, c_curr))))
                continue
            for nxt in get_neighbors_fn(curr):
                if nxt in visited:
                    continue
                nc = c_curr + cost_fn(curr, nxt)
                if nc < min_costs.get(nxt, float("inf")):
                    min_costs[nxt] = nc
                    prev[nxt] = curr
                    seq += 1
                    heapq.heappush(queue, (nc + (0.0 if h_fn is None else h_fn(nxt)), seq, nxt))
        return None

    # --- 11a: 多楼层 + 隔墙绕路 + 不可达锁门 A* 严格最优等价性测试 ---
    sim = MockPGTarget(1, 0.0, 0.0, lvl=0, is_sim=True)
    sim_location = sim.routing_location
    stand_root = MockSpec("stand_root", None, mobile=True)
    path_left = [stand_root]
    pg_service = MockPGService()
    constraint = []
    sim_routing_context = None
    interaction = types.SimpleNamespace(sim=sim, target=None, carry_target=None, is_put_in_inventory=False)

    # 120 把椅子分布于 0/1/2 楼：chair_best 在 0 楼 (6, 0) 实际总代价最小；chair_locked 在 (2, 0) 但不可达；chair_upstairs 在 1 楼 (1, 0)
    chairs = []
    chair_specs = []
    weighted_sources = {}
    navmesh_extra_detour = {}  # 模拟墙体绕路：真实导航网格距离 = 欧氏 + detour (>= 0)

    for i in range(120):
        lvl = i % 3
        cx = float(3 + (i // 3))
        cz = float((i % 7) - 3)
        if i == 0:
            # 最近但锁门不可达（无通往 stand_root 的边）
            cx, cz, lvl = 2.0, 0.0, 0
        elif i == 1:
            # 1 楼正上方 (1, 0, lvl=1)，跨楼层实际爬楼梯绕路 +8m
            cx, cz, lvl = 1.0, 0.0, 1
        elif i == 15:
            # 0 楼最优可达目标 (6, 0, lvl=0)，隔一道小屏风绕路 +1.5m
            cx, cz, lvl = 6.0, 0.0, 0
        tgt = MockPGTarget(100 + i, cx, cz, lvl=lvl)
        spec = MockSpec("chair_{}".format(i), tgt, mobile=False)
        chairs.append(tgt)
        chair_specs.append(spec)
        detour = 1.5 if i == 15 else (8.0 if i == 1 else (5.0 + (i % 4)))
        navmesh_extra_detour[spec] = detour
        weighted_sources[spec] = 2.0 + (i % 5) * 0.1

    # 右向图边：每把可达椅子 -> stand_root（代价包含真实绕路开销，模拟下游真实代价；chair_0 锁门无出边）
    def get_neighbors(node):
        if node is chair_specs[0]:
            return []  # 锁门不可达
        if node is stand_root:
            return []
        return [stand_root]

    def edge_cost(u, v):
        pt = (u.body_target.position.x, u.body_target.position.z, float(u.body_target.routing_surface.secondary_id))
        euclid = math.hypot(pt[0], pt[1]) + abs(pt[2]) * 3.0
        return euclid + navmesh_extra_detour[u] + 1.0

    destinations = list(chair_specs)
    ea_nav_calls = [0]

    class MockDistEst(object):
        def estimate_location_distance(self, tup):
            sloc, tloc, _ = tup
            ea_nav_calls[0] += 1
            dx = tloc.transform.translation.x - sloc.transform.translation.x
            dz = tloc.transform.translation.z - sloc.transform.translation.z
            dl = abs(tloc.routing_surface.secondary_id - sloc.routing_surface.secondary_id)
            return math.hypot(dx, dz) + dl * 3.0 + 1.0  # 模拟真实 navmesh 距离略大于欧氏下界

    distance_estimator = MockDistEst()

    def make_ea_right_fn(self_svc, sim_obj, sim_loc, inter, dests, de, p_left, cons, rctx):
        self = self_svc
        sim = sim_obj
        sim_location = sim_loc
        interaction = inter
        destinations = dests
        distance_estimator = de
        path_left = p_left
        constraint = cons
        sim_routing_context = rctx

        def heuristic_fn_right(node):
            if isinstance(node, _MobileNode):
                graph_node = node.graph_node
                node = node.prev
            else:
                graph_node = node
            if node.body.target is interaction.sim:
                return 1.0
            dists = set()
            if node.body_target is not None:
                locs = node.body_target.get_locations_for_posture(graph_node)
                if locs:
                    bd = min(distance_estimator.estimate_location_distance((sim_location, l, node.body_posture.mobile)) for l in locs)
                    # EA 灾难 O(M) 循环
                    dlocs = []
                    for d in destinations:
                        if d.body_target is not None:
                            dlocs += self._get_destination_locations_for_estimate(d.body_target, graph_node)
                    ea_nav_calls[0] += 1
                    dists.add(bd)
            if node.surface_target is not None:
                locs = node.surface_target.get_locations_for_posture(graph_node)
                if locs:
                    dists.add(min(distance_estimator.estimate_location_distance((sim_location, l, node.body_posture.mobile)) for l in locs))
            h = min(dists) if dists else 1.0
            if graph_node != path_left[-1]:
                h += 1.0
            return h

        return MockBarebonesCache(heuristic_fn_right)

    ea_h = make_ea_right_fn(pg_service, sim, sim_location, interaction, destinations, distance_estimator, path_left, constraint, sim_routing_context)
    l15_h = posture_graph_accel.make_accelerated_heuristic(
        weighted_sources, ea_h, mobile_node_type=_MobileNode, cost_standard=1.0,
        non_optimal_cost=1000.0, surface_type_object=SURFACETYPE_OBJECT, use_native=False
    )
    l22_h = posture_graph_accel.make_accelerated_heuristic(
        weighted_sources, ea_h, mobile_node_type=_MobileNode, cost_standard=1.0,
        non_optimal_cost=1000.0, surface_type_object=SURFACETYPE_OBJECT, use_native=True
    )

    assert_eq(len(l22_h), len(weighted_sources), "L2.2 C++23 batch must precompute 100% of weighted_sources")

    res_ea = run_astar(weighted_sources, lambda n: n is stand_root, get_neighbors, edge_cost, ea_h)
    ea_calls_used = ea_nav_calls[0]
    ea_est_used = sum(c.est_calls for c in chairs)

    ea_nav_calls[0] = 0
    for c in chairs:
        c.est_calls = 0
    res_l15 = run_astar(weighted_sources, lambda n: n is stand_root, get_neighbors, edge_cost, l15_h)
    res_l22 = run_astar(weighted_sources, lambda n: n is stand_root, get_neighbors, edge_cost, l22_h)

    assert_true(res_ea is not None and res_l15 is not None and res_l22 is not None, "A* must find optimal path")
    assert_eq(res_l22[0], res_ea[0], "L2.2 A* path must match EA optimal path 100%!")
    assert_eq(res_l15[0], res_ea[0], "L1.5 A* path must match EA optimal path 100%!")
    assert_true(abs(res_l22[1] - res_ea[1]) < 1e-9, "L2.2 A* optimal cost must match EA 100%!")
    assert_eq(res_l22[0][0], chair_specs[15], "Optimal chair must be floor-0 reachable chair_15 (skipping locked chair_0 and upstairs chair_1)")
    assert_eq(ea_nav_calls[0], 0, "L2.2 must incur 0 EA navmesh estimate calls!")
    assert_eq(sum(c.est_calls for c in chairs), 0, "L2.2 must incur 0 redundant O(N*M) dest location calls!")
    assert_true(ea_calls_used >= 240 and ea_est_used >= 14000, "EA baseline should have triggered O(N*M) explosion")

    # 校验每个节点的 L2.2 C++23 启发值与 L1.5 Python 比特级一致且严格满足可采纳性 h_l2 <= h_ea
    for spec in chair_specs:
        v_py = l15_h(spec)
        v_cpp = l22_h(spec)
        v_ea = ea_h(spec)
        assert_true(abs(v_cpp - v_py) < 1e-12, "L2.2 C++ vs L1.5 Py mismatch on {}: {} vs {}".format(spec, v_cpp, v_py))
        assert_true(v_cpp <= v_ea + 1e-9, "Admissibility violated on {}: {} > {}".format(spec, v_cpp, v_ea))

    # --- 11b: 全分支覆盖（三角经停 / 双表面经停 / put_in_inventory / _MobileNode / sim body / surface_target / 容器库存 / left heuristic） ---
    world_alt = MockLoc(4.0, 0.0, lvl=0)
    plate = MockPGTarget(777, 10.0, 0.0, lvl=0, stype=SURFACETYPE_OBJECT, world_loc=world_alt)
    inter_carry = types.SimpleNamespace(sim=sim, target=plate, carry_target=plate, is_put_in_inventory=True)

    surf_table = MockPGTarget(888, 5.0, 0.0, lvl=0)
    node_sim_body = MockSpec("sim_body", sim, mobile=True)
    node_surf_both = MockSpec("with_surface", chairs[20], surface_target=surf_table, mobile=False)
    node_at_sim = MockSpec("at_sim", MockPGTarget(889, 0.0, 0.0, lvl=0), mobile=True)
    mob_node = _MobileNode(graph_node=stand_root, prev=node_surf_both)
    extra_nodes = [node_sim_body, node_surf_both, node_at_sim, mob_node, chair_specs[2], chair_specs[3]]
    extra_dests = list(destinations) + [node_surf_both, node_at_sim]

    ea_h_carry = make_ea_right_fn(pg_service, sim, sim_location, inter_carry, extra_dests, distance_estimator, path_left, constraint, sim_routing_context)
    py_carry = posture_graph_accel.make_accelerated_heuristic(
        extra_nodes, ea_h_carry, mobile_node_type=_MobileNode, cost_standard=1.0,
        non_optimal_cost=1000.0, surface_type_object=SURFACETYPE_OBJECT, use_native=False
    )
    cpp_carry = posture_graph_accel.make_accelerated_heuristic(
        extra_nodes, ea_h_carry, mobile_node_type=_MobileNode, cost_standard=1.0,
        non_optimal_cost=1000.0, surface_type_object=SURFACETYPE_OBJECT, use_native=True
    )
    for n in extra_nodes:
        assert_true(abs(cpp_carry(n) - py_carry(n)) < 1e-12, "Carry/Mobile/Surface branch mismatch on {}: {} vs {}".format(n, cpp_carry(n), py_carry(n)))
    assert_eq(cpp_carry(node_sim_body), 1.0, "body.target is interaction.sim must return COST_STANDARD=1.0")
    # mob_node has graph_node == path_left[-1] (stand_root), so NO +1.0 step bonus; node_surf_both has +1.0
    assert_true(abs((cpp_carry(node_surf_both) - cpp_carry(mob_node)) - 1.0) < 1e-12, "graph_node == path_left[-1] must omit +COST_STANDARD")
    # node_at_sim is mobile & is_put_in_inventory -> shortcut to min(d(sim, via1=10), d(sim, via2=4)) = 4.0 + 1.0(step) = 5.0
    assert_true(abs(cpp_carry(node_at_sim) - 5.0) < 1e-12, "is_put_in_inventory dual-via shortcut expected 5.0, got {}".format(cpp_carry(node_at_sim)))

    # 测试 heuristic_fn_left (左向搜索)
    CARRY_KEY = "CARRY_TARGET"
    def make_ea_left_fn(self_svc, sim_obj, dests, cons, vmap, rctx):
        self = self_svc
        sim = sim_obj
        destinations = dests
        constraint = cons
        var_map = vmap
        sim_routing_context = rctx
        def heuristic_fn_left(node):
            return 0.0 if (self and sim and destinations and constraint is not None and var_map is not None and sim_routing_context is None) else 0.0
        return heuristic_fn_left

    ea_left = make_ea_left_fn(pg_service, sim, [chair_specs[15]], [], {CARRY_KEY: None}, None)
    fast_left_py = posture_graph_accel.make_accelerated_heuristic(
        [chair_specs[5]], ea_left, mobile_node_type=_MobileNode, cost_standard=1.0, carry_target_key=CARRY_KEY, use_native=False
    )
    fast_left_cpp = posture_graph_accel.make_accelerated_heuristic(
        [chair_specs[5]], ea_left, mobile_node_type=_MobileNode, cost_standard=1.0, carry_target_key=CARRY_KEY, use_native=True
    )
    assert_true(abs(fast_left_cpp(chair_specs[5]) - fast_left_py(chair_specs[5])) < 1e-12, "Left heuristic C++ vs Py mismatch")
    assert_eq(fast_left_cpp(chair_specs[15]), 1.0, "Left heuristic node already in destinations must return COST_STANDARD + 0.0")
    assert_eq(fast_left_cpp(_MobileNode(stand_root, chair_specs[15])), 0.0, "Left mobile node already in destinations must return 0.0")

    # 测试 min_euclidean_distance_points 多点 AVX2 精确性
    from array import array
    d_avx = native_mod.min_euclidean_distance_points(
        array("d", [0.0, 10.0]), array("d", [0.0, 10.0]), array("d", [0.0, 1.0]),
        array("d", [3.0, 13.0, 50.0, 60.0, 70.0]), array("d", [4.0, 14.0, 50.0, 60.0, 70.0]), array("d", [0.0, 1.0, 0.0, 2.0, 0.0]),
        3.0,
    )
    assert_true(abs(d_avx - 5.0) < 1e-12, "AVX2 min_euclidean_distance_points expected 5.0, got {}".format(d_avx))

    # --- 11c: 5,000 次 C++23 ABI 引用计数零泄漏压测 ---
    dest_set = {d.body_target for d in chair_specs}
    batch_nodes = list(chair_specs[:32])
    rc_nodes = sys.getrefcount(batch_nodes)
    rc_node0 = sys.getrefcount(batch_nodes[0])
    rc_sim = sys.getrefcount(sim)
    rc_root = sys.getrefcount(stand_root)
    rc_dset = sys.getrefcount(dest_set)
    sx_arr = array("d", [0.0, 1.0])
    sz_arr = array("d", [0.0, 1.0])
    sl_arr = array("d", [0.0, 0.0])
    dx_arr = array("d", [3.0, 4.0, 5.0, 6.0, 7.0])
    dz_arr = array("d", [4.0, 4.0, 5.0, 6.0, 7.0])
    dl_arr = array("d", [0.0, 1.0, 0.0, 0.0, 2.0])
    for _ in range(5000):
        out_d = {}
        w = native_mod.compute_posture_heuristics_batch(
            batch_nodes, out_d, dest_set, 0.0, 0.0, 0.0, 0,
            0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0, sim, stand_root, _MobileNode, 1.0, 3.0
        )
        assert_eq(w, 32)
        del out_d
        _ = native_mod.min_euclidean_distance_points(sx_arr, sz_arr, sl_arr, dx_arr, dz_arr, dl_arr, 3.0)
    assert_eq(sys.getrefcount(batch_nodes), rc_nodes, "compute_posture_heuristics_batch leaked nodes_list refcount!")
    assert_eq(sys.getrefcount(batch_nodes[0]), rc_node0, "compute_posture_heuristics_batch leaked node[0] refcount!")
    assert_eq(sys.getrefcount(sim), rc_sim, "compute_posture_heuristics_batch leaked sim refcount!")
    assert_eq(sys.getrefcount(stand_root), rc_root, "compute_posture_heuristics_batch leaked pathLeftLast refcount!")
    assert_eq(sys.getrefcount(dest_set), rc_dset, "compute_posture_heuristics_batch leaked dest_set refcount!")

    # --- 11d: 真实 install() Cython 免疫架构端到端校验（模拟无 __closure__ 的 cyfunction / 生成器交错 / 热开关 / GSI） ---
    seen_h_fns = []
    def fake_algos_shortest_path_gen(srcs, is_dest_fn, get_nb_fn, cost_fn=None, heuristic_fn=None, max_iter=100000):
        seen_h_fns.append(heuristic_fn)
        yield [stand_root]

    # 模拟 Cython cyfunction：有 __name__ == "heuristic_fn_right"，但完全没有 __closure__！
    class FakeCythonHeuristic(object):
        __name__ = "heuristic_fn_right"
        __closure__ = None
        def __call__(self, n):
            return 999.0

    fake_cy_h = MockBarebonesCache(FakeCythonHeuristic())

    class FakePGServiceCls(object):
        def _get_destination_locations_for_estimate(self, target, graph_node):
            return target.get_position_and_routing_surface_for_posture(graph_node)
        def _right_path_gen(self, s, inter, de, ldests, dests, vmap, cons, vet, pleft, allow_carried=True, ensemble=None):
            for p in algos_mod.shortest_path_gen(weighted_sources, lambda n: n is stand_root, get_neighbors, edge_cost, fake_cy_h):
                yield p
        def _left_path_gen(self, s, src, dests, inter, cons, vmap, vet, is_comp, fcp):
            yield [stand_root]

    algos_mod = types.ModuleType("algos")
    algos_mod.shortest_path_gen = fake_algos_shortest_path_gen
    sys.modules["algos"] = algos_mod

    pg_mod = types.ModuleType("postures.posture_graph")
    pg_mod.PostureGraphService = FakePGServiceCls
    pg_mod._MobileNode = _MobileNode
    pg_mod.NON_OPTIMAL_PATH_DESTINATION = 1000
    sys.modules["postures.posture_graph"] = pg_mod
    if "postures" not in sys.modules:
        sys.modules["postures"] = types.ModuleType("postures")
    sys.modules["postures"].posture_graph = pg_mod

    gsi_arch = types.SimpleNamespace(enabled=False)
    gsi_pkg = types.ModuleType("gsi_handlers")
    gsi_pgh = types.ModuleType("gsi_handlers.posture_graph_handlers")
    gsi_pgh.archiver = gsi_arch
    gsi_pkg.posture_graph_handlers = gsi_pgh
    sys.modules["gsi_handlers"] = gsi_pkg
    sys.modules["gsi_handlers.posture_graph_handlers"] = gsi_pgh

    posture_graph_accel._INSTALLED = False
    posture_graph_accel.install()

    pg_inst = FakePGServiceCls()
    CONFIG.enabled = True
    CONFIG.posture_graph_accel = True
    out_paths = list(pg_inst._right_path_gen(sim, interaction, distance_estimator, {stand_root}, destinations, {}, constraint, None, path_left))
    assert_eq(out_paths, [[stand_root]])
    assert_true(isinstance(seen_h_fns[-1], posture_graph_accel._FastHeuristicCache), "Cython closure-less heuristic_fn_right must be replaced with _FastHeuristicCache")
    assert_eq(len(seen_h_fns[-1]), len(weighted_sources), "C++23 AVX2 batch must precompute all sources for Cython path!")
    assert_eq(len(posture_graph_accel._ACTIVE_PG_CTX), 0, "Context stack must be completely empty after generator finishes")

    # 校验热开关 OFF 透传原函数
    CONFIG.posture_graph_accel = False
    list(pg_inst._right_path_gen(sim, interaction, distance_estimator, {stand_root}, destinations, {}, constraint, None, path_left))
    assert_true(seen_h_fns[-1] is fake_cy_h, "Hot-toggle OFF must pass original heuristic_fn untouched")
    CONFIG.posture_graph_accel = True

    # 校验 GSI 开启时透传原函数
    gsi_arch.enabled = True
    list(pg_inst._right_path_gen(sim, interaction, distance_estimator, {stand_root}, destinations, {}, constraint, None, path_left))
    assert_true(seen_h_fns[-1] is fake_cy_h, "GSI archiver enabled must pass original heuristic_fn untouched")
    gsi_arch.enabled = False

    print("  PASS Test 11: PostureGraph A* L2.2 C++23 AVX2 (Cython closure-less hook, 100% optimal path equivalence, 0 EA navmesh calls, 5,000x 0 refcount leaks).")


def test_12_l23_hotpath_reservation_simfilter():
    import enum
    from simturbo_l1 import cache_accel, hotpath_accel, reservation_accel, sim_filter_accel
    from simturbo_l1.config import CONFIG
    from simturbo_l1.native_bridge import get_native

    native_mod = get_native()
    assert_true(native_mod is not None, "Native L2.3 module required for Test 12")

    # --- 12a: C++23 FastCallableTestListCall (空/单元素/多元素短路/迭代期修改安全/非绑定调用/异常/零泄漏) ---
    class FakeCTL(list):
        __slots__ = ()
        def __call__(self, *args, **kwargs):
            return all(fn(*args, **kwargs) for fn in self[:])

    orig_ctl_call = FakeCTL.__call__
    FakeCTL.__call__ = native_mod.make_fast_callable_test_list_call()

    ctl_empty = FakeCTL()
    assert_true(ctl_empty(1, 2, k=3) is True)

    seen_calls = []
    def f_true(x, y=0):
        seen_calls.append(("T", x, y))
        return True
    def f_false(x, y=0):
        seen_calls.append(("F", x, y))
        return False

    ctl1 = FakeCTL([f_true])
    assert_true(ctl1(10, y=5) is True)
    assert_eq(seen_calls, [("T", 10, 5)])

    seen_calls.clear()
    ctl_short = FakeCTL([f_true, f_false, f_true])
    assert_true(ctl_short(7, y=9) is False)
    assert_eq(seen_calls, [("T", 7, 9), ("F", 7, 9)], "Must short-circuit on first False")

    # 迭代期自删测试（验证栈快照与 EA self[:] 100% 等价）
    mut_hits = []
    ctl_mut = FakeCTL()
    def f_mut():
        mut_hits.append(1)
        ctl_mut.clear()
        return True
    def f_after():
        mut_hits.append(2)
        return True
    ctl_mut.extend([f_mut, f_after])
    assert_true(ctl_mut() is True)
    assert_eq(mut_hits, [1, 2], "Stack snapshot must finish original snapshot even when mutated mid-call")

    # 非绑定直接调用 CallableTestList.__call__(inst, ...)
    assert_true(FakeCTL.__call__(ctl1, 42, y=1) is True)

    # >16 个元素走堆快照路径
    ctl_big = FakeCTL([lambda v: v > 0 for _ in range(25)])
    assert_true(ctl_big(1) is True and ctl_big(-1) is False)

    # 异常透传校验
    def f_boom():
        raise RuntimeError("boom_test")
    ctl_err = FakeCTL([f_boom])
    got_err = False
    try:
        ctl_err()
    except RuntimeError as exc:
        got_err = ("boom_test" in str(exc))
    assert_true(got_err, "Exception from validator must propagate cleanly")

    # 10,000 次高频引用计数 0 泄漏压测
    rc_ctl = sys.getrefcount(ctl_short)
    rc_fn = sys.getrefcount(f_true)
    for _ in range(10000):
        ctl_short(1, y=2)
        ctl1(1, y=2)
        ctl_empty()
    assert_eq(sys.getrefcount(ctl_short), rc_ctl, "FastCallableTestListCall leaked list refcount!")
    assert_eq(sys.getrefcount(f_true), rc_fn, "FastCallableTestListCall leaked fn refcount!")
    FakeCTL.__call__ = orig_ctl_call

    # --- 12b: C++23 FastEnumDictItems (完整迭代器协议 + 稀疏/稠密等价 + 5,000x 零泄漏) ---
    class FakeEnum(enum.IntEnum):
        A = 1; B = 2; C = 3; D = 4; E = 5

    _UNSET = object()
    class FakeEnumDict(object):
        __slots__ = ("_key_type", "_values")
        _enumdict__unset = _UNSET
        _key_maps = {FakeEnum: {k: i for i, k in enumerate(FakeEnum)}}
        def __init__(self):
            self._key_type = FakeEnum
            self._values = [_UNSET] * len(FakeEnum)
        def __setitem__(self, k, v):
            self._values[self._key_maps[self._key_type][k]] = v
        def items(self):
            for k, i in self._key_maps[self._key_type].items():
                v = self._values[i]
                if v is not _UNSET:
                    yield k, v

    ed = FakeEnumDict()
    ed[FakeEnum.B] = "beta"
    ed[FakeEnum.E] = "eps"
    expected_items = list(ed.items())

    FakeEnumDict.items = native_mod.make_fast_enumdict_items()
    it = ed.items()
    first_pair = next(it)  # 必须同时支持 next() 迭代器协议！
    rest_pairs = list(it)
    assert_eq([first_pair] + rest_pairs, expected_items, "C++23 FastEnumDictItems mismatch!")

    rc_ed = sys.getrefcount(ed)
    for _ in range(5000):
        _ = list(ed.items())
    assert_eq(sys.getrefcount(ed), rc_ed, "FastEnumDictItems leaked enumdict refcount!")

    # --- 12c: FastCached 支持自定义 key_fn + maxsize + 零泄漏 ---
    mock_caches = types.SimpleNamespace(
        skip_cache=False, skip_cache_once=False, global_cache_version=1, all_cached_functions=weakref.WeakSet()
    )
    kf_calls = [0]
    def raw_kf(a, b, tag="x"):
        kf_calls[0] += 1
        return (a + b, tag, kf_calls[0])
    key_fn = lambda a, b, tag="x": (a, b)  # 故意忽略 tag
    fc_kf = cache_accel._make_fast_cached_wrapper(raw_kf, mock_caches, maxsize=2, key_fn=key_fn, prefer_native=True)
    r1 = fc_kf(3, 4, tag="first")
    r2 = fc_kf(3, 4, tag="second")  # 命中自定义 key_fn!
    assert_eq(r1, r2, "Native FastCached with key_fn must hit on same custom key")
    assert_eq(kf_calls[0], 1)
    fc_kf(5, 6); fc_kf(7, 8)  # 触发 maxsize=2 淘汰 (3,4)
    assert_true(fc_kf(3, 4) != r1, "maxsize eviction must work with key_fn")
    rc_kf = sys.getrefcount(key_fn)
    for _ in range(5000):
        fc_kf(3, 4, tag="loop")
    assert_eq(sys.getrefcount(key_fn), rc_kf, "FastCached(key_fn) leaked key_fn refcount!")

    # --- 12d: Posture.is_valid_target / is_valid_transition / BodyTransition.validate / BaseObject.ref / AOP.target ---
    resolver_allocs = [0]
    class FakeDoubleResolver(object):
        def __init__(self, s, t):
            resolver_allocs[0] += 1
            self.sim = s; self.target = t
    class FakeSingleResolver(object):
        def __init__(self, si, t, src):
            resolver_allocs[0] += 1
            self.sim_info = si; self.target = t

    class FakePosture(object):
        global_validator = None
        _posture_transitions = {}
    FakePosture.is_valid_target = hotpath_accel._make_fast_is_valid_target(mock_caches, FakeDoubleResolver)
    FakePosture.is_valid_transition = hotpath_accel._make_fast_is_valid_transition()

    class FakePostureWithGV(FakePosture):
        global_validator = staticmethod(lambda res: res.target.id != 999)

    s_a = MockSim(1, 0, 0)
    s_hidden = MockSim(2, 0, 0)
    s_hidden.is_hidden = lambda: True
    s_vis = MockSim(3, 0, 0)
    s_vis.is_hidden = lambda: False
    obj_ok = MockObj(50, 10, 0, 0)
    obj_bad = MockObj(999, 10, 0, 0)

    assert_true(FakePosture.is_valid_target(s_a, s_a) is False)
    assert_true(FakePosture.is_valid_target(s_a, s_hidden) is False)
    assert_true(FakePosture.is_valid_target(s_a, s_vis) is True)
    assert_true(FakePosture.is_valid_target(s_a, obj_ok) is True)
    assert_eq(resolver_allocs[0], 0, "global_validator is None must allocate 0 DoubleObjectResolvers!")

    assert_true(FakePostureWithGV.is_valid_target(s_a, obj_ok) is True)
    assert_true(FakePostureWithGV.is_valid_target(s_a, obj_ok) is True)  # 缓存命中!
    assert_eq(resolver_allocs[0], 1, "Second call with global_validator must hit 4096 cache")
    assert_true(FakePostureWithGV.is_valid_target(s_a, obj_bad) is False)

    # BodyTransition.validate 单次 species 读取 + 无 validators 零 Resolver 分配
    species_reads = [0]
    class TrackedSim(object):
        def __init__(self):
            self.sim_info = types.SimpleNamespace(age=16)
            self.is_sim = True
        @property
        def species(self):
            species_reads[0] += 1
            return "HUMAN"
        def is_hidden(self): return False

    FakePosture._posture_transitions[(FakePosture, FakePosture)] = types.SimpleNamespace(validators=())
    fake_math = types.SimpleNamespace(Vector3=MockVec3, Transform=lambda t, o: (t, o))
    fake_routing = types.SimpleNamespace(RAYCAST_HIT_TYPE_IMPASSABLE=1, RAYCAST_HIT_TYPE_LOS_IMPASSABLE=2)
    fast_bt_val = hotpath_accel._make_fast_body_transition_validate(FakeSingleResolver, fake_math, fake_routing)

    bt_op = types.SimpleNamespace(
        _disallowed_ages={"HUMAN": {1}},
        _species_to_aops={"HUMAN": True},
        target=None,
        posture_type=FakePosture,
    )
    bt_node = types.SimpleNamespace(
        body=types.SimpleNamespace(posture_type=FakePosture),
        get_body_target=lambda: None,
        get_body_posture=lambda: FakePosture,
    )
    tsim = TrackedSim()
    resolver_allocs[0] = 0
    assert_true(fast_bt_val(bt_op, bt_node, tsim, {}) is True)
    assert_eq(species_reads[0], 1, "BodyTransition.validate must read sim.species only ONCE (not 3x)")
    assert_eq(resolver_allocs[0], 0, "Empty validators must allocate 0 SingleActorAndObjectResolvers")

    # BaseObject.ref & AOP.target (含 ProxyObject 覆写安全)
    pc_calls = [0]
    def fake_pc(cb):
        pc_calls[0] += 1
        return cb
    class FakeBaseObj(object):
        pass
    fast_ref = hotpath_accel._make_fast_base_ref(fake_pc)
    FakeBaseObj.ref = fast_ref

    class FakeProxy(FakeBaseObj):
        def ref(self, callback=None):
            return lambda: "CUSTOM_PROXY_REF"

    class FakeAOP(object):
        def __init__(self): self._target = None
        @property
        def target(self): return self._target() if self._target else None
        @target.setter
        def target(self, v): self._target = v.ref() if v is not None else None
    FakeAOP.target = hotpath_accel._make_fast_aop_target_property(FakeAOP.__dict__["target"], fast_ref)

    bo = FakeBaseObj()
    prx = FakeProxy()
    aop = FakeAOP()
    aop.target = bo
    assert_true(aop.target is bo)
    assert_eq(pc_calls[0], 0, "callback=None ref must skip protected_callback completely")
    aop.target = prx
    assert_eq(aop.target, "CUSTOM_PROXY_REF", "Custom ProxyObject.ref override must be respected!")
    bo.ref(lambda r: None)
    assert_eq(pc_calls[0], 1, "Non-None callback must still wrap with protected_callback")

    # --- 12e: ReservationMixin.may_reserve 空预约快路径 + WeakSet 回收 ---
    RES_TRUE = object()
    RES_FALSE = object()
    handler_allocs = [0]
    class FakeResMixin(object):
        def __init__(self):
            self._reservation_handlers = ()
        def get_reservation_handler(self, sim, **kw):
            handler_allocs[0] += 1
            return types.SimpleNamespace(_reservation_interaction=kw.get("reservation_interaction"))
        def may_reserve(self, reserver, *args, reservation_handler=None, _from_reservation_call=False, **kwargs):
            if reservation_handler is None:
                reservation_handler = self.get_reservation_handler(reserver, **kwargs)
            if self._reservation_handlers:
                return RES_FALSE
            if reservation_handler._reservation_interaction is not None:
                return reservation_handler._reservation_interaction.can_reserve_target(target=self)
            return RES_TRUE
        def add_reservation_handler(self, h):
            if isinstance(self._reservation_handlers, tuple):
                self._reservation_handlers = weakref.WeakSet()
            self._reservation_handlers.add(h)
        def remove_reservation_handler(self, h):
            if self._reservation_handlers:
                self._reservation_handlers.discard(h)

    class FakeGO(FakeResMixin):
        def __init__(self):
            super().__init__()
            self.children = []
        def may_reserve(self, sim, *args, **kwargs):
            for ch in self.children:
                r = ch.may_reserve(sim, *args, **kwargs)
                if r is not RES_TRUE:
                    return r
            return super().may_reserve(sim, *args, **kwargs)

    sys.modules["reservation"] = types.ModuleType("reservation")
    m_rm = types.ModuleType("reservation.reservation_mixin"); m_rm.ReservationMixin = FakeResMixin
    m_rr = types.ModuleType("reservation.reservation_result"); m_rr.ReservationResult = types.SimpleNamespace(TRUE=RES_TRUE)
    m_go = types.ModuleType("objects.game_object"); m_go.GameObject = FakeGO
    sys.modules["reservation.reservation_mixin"] = m_rm
    sys.modules["reservation.reservation_result"] = m_rr
    sys.modules["objects"] = types.ModuleType("objects")
    sys.modules["objects.game_object"] = m_go

    CONFIG.enabled = True
    CONFIG.reservation_accel = True
    reservation_accel._INSTALLED = False
    reservation_accel.install()

    chair = FakeGO()
    assert_true(chair.may_reserve(s_a) is RES_TRUE)
    assert_eq(handler_allocs[0], 0, "Empty chair may_reserve must allocate 0 ReservationHandlers!")
    # 带 reservation_interaction 时必须走原逻辑校验！
    custom_inter = types.SimpleNamespace(can_reserve_target=lambda target=None: RES_FALSE)
    assert_true(chair.may_reserve(s_a, reservation_interaction=custom_inter) is RES_FALSE)
    assert_eq(handler_allocs[0], 1)
    # 占用后再释放：WeakSet 必须被自动回收回空元组 ()
    class DummyH(object): pass
    dh = DummyH()
    chair.add_reservation_handler(dh)
    assert_true(isinstance(chair._reservation_handlers, weakref.WeakSet))
    assert_true(chair.may_reserve(s_a) is RES_FALSE)
    chair.remove_reservation_handler(dh)
    assert_true(isinstance(chair._reservation_handlers, tuple) and chair._reservation_handlers == (), "Empty WeakSet must be reclaimed to ()")

    # --- 12f: SimFilterService 廉价硬条件前置重排 ---
    exp_calls = [0]
    class RelationshipFilterTerm(object):
        minimum_filter_score = 0
        def calculate_score(self, s):
            exp_calls[0] += 1
            return 0.8
    class AgeFilterTerm(object):
        minimum_filter_score = 0
        def calculate_score(self, s):
            return 1.0 if s == "TEEN" else 0.0
    class AgeWithFloorTerm(object):
        minimum_filter_score = 0.5  # 有非零下限，绝不前置！
        def calculate_score(self, s):
            return 0.5

    t_rel = RelationshipFilterTerm()
    t_age = AgeFilterTerm()
    t_floor = AgeWithFloorTerm()
    # 含非零下限的 AgeWithFloorTerm 不能被前置
    re1 = sim_filter_accel.reorder_filter_terms([t_rel, t_floor, t_age])
    assert_eq([type(x).__name__ for x in re1], ["AgeFilterTerm", "RelationshipFilterTerm", "AgeWithFloorTerm"])

    # 100 名 Sim（仅 15 名 TEEN）：重排前调 Relationship 100 次，重排后仅调 15 次且得分 100% 一致
    sims_pool = ["TEEN"] * 15 + ["ADULT"] * 85
    def run_filter(terms):
        out = []
        for s in sims_pool:
            sc = 1.0
            for t in terms:
                sc *= t.calculate_score(s)
                if sc <= 0:
                    break
            if sc > 0:
                out.append((s, sc))
        return out

    exp_calls[0] = 0
    orig_res = run_filter([t_rel, t_age])
    calls_orig = exp_calls[0]
    exp_calls[0] = 0
    fast_res = run_filter(sim_filter_accel.reorder_filter_terms([t_rel, t_age]))
    calls_fast = exp_calls[0]
    assert_eq(fast_res, orig_res, "Reordered SimFilter scores must match 100%!")
    assert_true(calls_orig == 100 and calls_fast == 15, "Cheap gate reordering must cut expensive calls 100 -> 15")

    assert_true(hotpath_accel._safe_setattr(int, "cannot_patch_builtin", 123) is False, "_safe_setattr must safely ignore immutable Cython/builtin extension types")
    print("  PASS Test 12: L2.3 Hotpath (C++23 CallableTestList & enumdict, FastCached key_fn, Posture lazy resolver, immutable cdef immunity, Reservation O(1)+WeakSet reclaim, SimFilter gate reorder).")


def test_13_l24_native_descriptors_and_compound_tests():
    import enum as _enum
    from simturbo_l1.native_bridge import get_native

    nat = get_native()
    assert_true(nat is not None, "Native L2.4 module required for Test 13")

    class FakeAge(_enum.IntEnum):
        BABY = 1
        TODDLER = 2
        CHILD = 4
        TEEN = 8
        YOUNGADULT = 16
        ADULT = 32
        ELDER = 64
        INFANT = 128

    class FakeSpecies(_enum.IntEnum):
        HUMAN = 1
        DOG = 2
        CAT = 3

    class FakeField(object):
        def __init__(self, getter, setter=None):
            self._get = getter
            self._set = setter
        def __get__(self, inst, owner=None, for_create=False):
            if inst is None:
                return self
            return self._get(inst)

    # 13a: FastAttrProperty (Sim.sim_info 零帧读 + 100% 透传 setter 含 update_rig)
    rig_updates = []
    class FakeBaseData(object):
        def __init__(self, age_int):
            self.age = age_int

    class FakeSimInfoWrapper(object):
        age = FakeField(lambda self: FakeAge(self._base.age))
        species = FakeField(lambda self: self._species)
        def __init__(self, age_int, sp):
            self._base = FakeBaseData(age_int)
            self._species = sp

    class FakeSimMixin(object):
        @property
        def species(self):
            return self.sim_info.species
        @property
        def age(self):
            return self.sim_info.age

    class FakeSimCls(FakeSimMixin):
        def __init__(self, si):
            self._sim_info = si
        @property
        def sim_info(self):
            return self._sim_info
        @sim_info.setter
        def sim_info(self, val):
            self._sim_info = val
            rig_updates.append(val)

    # 非标准子类（无 _sim_info 槽位，靠重写 sim_info 返回）用于校验无缝回退！
    class CustomSimProxy(FakeSimMixin):
        def __init__(self, si):
            self._alt_si = si
        @property
        def sim_info(self):
            return self._alt_si

    orig_si_prop = FakeSimCls.__dict__["sim_info"]
    orig_sp_prop = FakeSimMixin.__dict__["species"]
    orig_age_prop = FakeSimMixin.__dict__["age"]
    orig_field_get = FakeSimInfoWrapper.__dict__["age"]._get

    FakeSimCls.sim_info = nat.make_fast_attr_property("_sim_info", orig_si_prop.fget, orig_si_prop.fset)
    FakeSimMixin.species = nat.make_fast_chained_attr_descr("_sim_info", "_species", orig_sp_prop.fget)
    FakeSimMixin.age = nat.make_fast_sim_enum_descr("_sim_info", "_base", "age", FakeAge, orig_age_prop.fget)
    FakeSimInfoWrapper.age._get = nat.make_fast_base_enum_getter(FakeAge, "_base", "age", orig_field_get)

    # 校验 Field 本体完全未被替换（保护 Distributor isinstance(..., Field) 反射！）
    assert_true(isinstance(FakeSimInfoWrapper.__dict__["age"], FakeField), "Field descriptor instance MUST remain intact!")

    si1 = FakeSimInfoWrapper(8, FakeSpecies.HUMAN)
    si2 = FakeSimInfoWrapper(64, FakeSpecies.CAT)
    sim = FakeSimCls(si1)
    assert_true(sim.sim_info is si1)
    assert_true(sim.species is FakeSpecies.HUMAN)
    assert_true(sim.age is FakeAge.TEEN)
    assert_true(si1.age is FakeAge.TEEN)

    # 校验 setter 透传触发 update_rig
    sim.sim_info = si2
    assert_true(sim.sim_info is si2 and rig_updates == [si2], "Setter must propagate to update_rig!")
    assert_true(sim.species is FakeSpecies.CAT and sim.age is FakeAge.ELDER)
    assert_true(si2.age is FakeAge.ELDER)

    # 校验非标准子类无 _sim_info 时无缝回退 origGetter
    proxy = CustomSimProxy(si1)
    assert_true(proxy.species is FakeSpecies.HUMAN and proxy.age is FakeAge.TEEN, "Custom proxy without _sim_info must fallback cleanly")

    # 校验超范围 age 值安全回退到原 getter（EA enum 抛出 KeyError / 标准库抛出 ValueError）
    si_bad = FakeSimInfoWrapper(999, FakeSpecies.HUMAN)
    bad_raised = False
    try:
        _ = si_bad.age
    except (ValueError, KeyError):
        bad_raised = True
    assert_true(bad_raised, "Out-of-range enum value must fallback and raise KeyError/ValueError identically")

    # 13b: FastCompoundTestListRun（空/OR/AND短路/skip_safe_tests/search_for_tooltip透传/kwargs/非绑定/异常）
    class FakeTestResult(object):
        def __init__(self, result, tooltip=None):
            self.result = result
            self.tooltip = tooltip
        def __bool__(self):
            return bool(self.result)

    FakeTestResult.TRUE = FakeTestResult(True)
    FakeTestResult.FALSE = FakeTestResult(False)
    res_fail_tip = FakeTestResult(False, tooltip="NEED_SKILL")
    res_fail_notip = FakeTestResult(False, tooltip=None)

    orig_tooltip_calls = [0]
    class FakeCompoundTestList(list):
        def run_tests(self, resolver, skip_safe_tests=False, search_for_tooltip=False):
            if search_for_tooltip:
                orig_tooltip_calls[0] += 1
                return res_fail_tip
            result = FakeTestResult.TRUE
            for test_group in self:
                for test in test_group:
                    if skip_safe_tests and test.safe_to_skip:
                        result = FakeTestResult.TRUE
                        continue
                    result = resolver(test)
                    if not result:
                        break
                if result:
                    break
            return result

    orig_ctl_rt = FakeCompoundTestList.__dict__["run_tests"]
    FakeCompoundTestList.run_tests = nat.make_fast_compound_test_list_run(
        FakeTestResult.TRUE, FakeTestResult, orig_ctl_rt
    )

    class _T(object):
        def __init__(self, outcome, safe=False):
            self.outcome = outcome
            self.safe_to_skip = safe

    eval_log = []
    def mock_resolver(t):
        eval_log.append(t)
        return t.outcome

    # 空列表 -> TestResult.TRUE
    assert_true(FakeCompoundTestList().run_tests(mock_resolver) is FakeTestResult.TRUE)

    # 第一组失败、第二组全通过 -> OR 短路返回 TRUE，第三组不执行
    t_ok = _T(FakeTestResult.TRUE)
    t_bad = _T(res_fail_notip)
    t_never = _T(FakeTestResult.TRUE)
    ctl = FakeCompoundTestList([[t_ok, t_bad, t_never], [t_ok, t_ok], [t_never]])
    eval_log.clear()
    r = ctl.run_tests(mock_resolver)
    assert_true(r is FakeTestResult.TRUE)
    assert_eq(eval_log, [t_ok, t_bad, t_ok, t_ok], "AND inside group and OR across groups must short-circuit identically")

    # 全部失败 -> 返回最后一组失败结果
    t_fail_tip = _T(res_fail_tip)
    ctl_fail = FakeCompoundTestList([[t_bad], [t_ok, t_fail_tip]])
    r_fail = ctl_fail.run_tests(mock_resolver)
    assert_true(r_fail is res_fail_tip)

    # skip_safe_tests=True（位置与关键字）跳过 safe_to_skip 的失败测试
    t_safe_fail = _T(res_fail_notip, safe=True)
    ctl_safe = FakeCompoundTestList([[t_safe_fail]])
    assert_true(ctl_safe.run_tests(mock_resolver, False) is res_fail_notip)
    assert_true(ctl_safe.run_tests(mock_resolver, True) is FakeTestResult.TRUE)
    assert_true(ctl_safe.run_tests(mock_resolver, skip_safe_tests=True) is FakeTestResult.TRUE)

    # search_for_tooltip=True 透传原版
    orig_tooltip_calls[0] = 0
    assert_true(ctl_fail.run_tests(mock_resolver, search_for_tooltip=True) is res_fail_tip)
    assert_eq(orig_tooltip_calls[0], 1, "search_for_tooltip=True must delegate to original run_tests")

    # 非绑定调用 CompoundTestList.run_tests(inst, resolver)
    assert_true(FakeCompoundTestList.run_tests(ctl, mock_resolver) is FakeTestResult.TRUE)

    # 13c: 10,000 次全 L2.4 ABI 零引用计数泄漏压测
    noop_resolver = lambda t: t.outcome
    rc_sim = sys.getrefcount(sim)
    rc_si2 = sys.getrefcount(si2)
    rc_sp = sys.getrefcount(FakeSpecies.CAT)
    rc_age = sys.getrefcount(FakeAge.ELDER)
    rc_ctl = sys.getrefcount(ctl)
    rc_tr = sys.getrefcount(FakeTestResult.TRUE)
    for _i in range(10000):
        sim.sim_info
        sim.species
        sim.age
        si2.age
        ctl.run_tests(noop_resolver)
    assert_eq(sys.getrefcount(sim), rc_sim, "L2.4 leaked sim refcount!")
    assert_eq(sys.getrefcount(si2), rc_si2, "L2.4 leaked sim_info refcount!")
    assert_eq(sys.getrefcount(FakeSpecies.CAT), rc_sp, "L2.4 leaked species refcount!")
    assert_eq(sys.getrefcount(FakeAge.ELDER), rc_age, "L2.4 leaked Age enum refcount!")
    assert_eq(sys.getrefcount(ctl), rc_ctl, "L2.4 leaked CompoundTestList refcount!")
    assert_eq(sys.getrefcount(FakeTestResult.TRUE), rc_tr, "L2.4 leaked TestResult.TRUE refcount!")
    print("  PASS Test 13: L2.4 Native Descriptors (Sim.sim_info / species / age O(1) LUT / Field-safe) & CompoundTestList.run_tests (10,000x 0 refcount leaks).")


def test_14_l30_native_graph_shortest_path():
    print("[Test 14] Testing L3.0 C++23 FastShortestPathIter (algos.shortest_path_gen parity + 0 refcount leaks)...")
    from simturbo_l1.native_bridge import load_native
    nat = load_native(force_retry=True)
    assert_true(nat is not None and hasattr(nat, "fast_shortest_path_gen"), "Native fast_shortest_path_gen must exist!")
    ver, _, _ = nat.get_build_info()
    assert_eq(ver, "1.0.1", "Native module version must be 1.0.1")

    # 载入 EA 真实 core.zip -> algos.Path & algos.shortest_path_gen 进行 100% 黄金对照（CI 环境使用参考实现）
    algos = _load_algos_or_reference()

    # 14a: 带环多起点有向加权图 + 多终点 + 可采纳启发式（含 dict 与 list 起点、cost_fn=None 与自定义）
    edges = {
        "S0": [("A", 2.0), ("B", 5.0)],
        "S1": [("B", 1.5), ("C", 4.0)],
        "A": [("C", 2.5), ("D", 7.0), ("S0", 1.0)],
        "B": [("C", 1.0), ("D", 4.5)],
        "C": [("D", 1.5), ("E", 3.0), ("A", 0.5)],
        "D": [("E", 1.0)],
        "E": [],
    }
    adj = {u: [v for v, _ in nbrs] for u, nbrs in edges.items()}
    weights = {(u, v): w for u, nbrs in edges.items() for v, w in nbrs}
    dests = {"D", "E"}
    h_vals = {"S0": 2.0, "S1": 1.0, "A": 1.5, "B": 1.0, "C": 0.5, "D": 0.0, "E": 0.0}

    def is_dest(n): return n in dests
    def get_nbrs(n): return adj.get(n, ())
    def cost_fn(u, v): return 0.25 if v is None else weights[(u, v)]
    def h_fn(n): return h_vals.get(n, 0.0)

    # Dict sources + cost_fn + heuristic_fn
    ea_paths_1 = list(algos.shortest_path_gen({"S0": 0.0, "S1": 1.0}, is_dest, get_nbrs, cost_fn, h_fn, 1000))
    l3_paths_1 = list(nat.fast_shortest_path_gen({"S0": 0.0, "S1": 1.0}, is_dest, get_nbrs, cost_fn, h_fn, 1000, algos.Path))
    assert_eq([(list(p), round(p.cost, 6)) for p in l3_paths_1], [(list(p), round(p.cost, 6)) for p in ea_paths_1], "Weighted A* paths mismatch EA!")
    assert_true(all(isinstance(p, algos.Path) for p in l3_paths_1), "Every yielded path must be real algos.Path")

    # Iterable sources + cost_fn=None + heuristic_fn=None
    ea_paths_2 = list(algos.shortest_path_gen(["S0", "S1"], is_dest, get_nbrs, None, None, 1000))
    l3_paths_2 = list(nat.fast_shortest_path_gen(["S0", "S1"], is_dest, get_nbrs, None, None, 1000, algos.Path))
    assert_eq([(list(p), round(p.cost, 6)) for p in l3_paths_2], [(list(p), round(p.cost, 6)) for p in ea_paths_2], "Unweighted BFS/Dijkstra paths mismatch EA!")

    # maximum_iterations 触发 RuntimeError
    got_max_err = False
    try:
        list(nat.fast_shortest_path_gen(["S0"], is_dest, get_nbrs, cost_fn, h_fn, 2, algos.Path))
    except RuntimeError as exc:
        got_max_err = ("maximum 2 iterations" in str(exc))
    assert_true(got_max_err, "Exceeding maximum_iterations must raise RuntimeError identically to EA")

    # 回调异常透传
    def boom_nbrs(_n):
        raise ValueError("graph_boom")
    got_cb_err = False
    try:
        next(nat.fast_shortest_path_gen(["S0"], is_dest, boom_nbrs, None, None, 100, algos.Path))
    except ValueError as exc:
        got_cb_err = ("graph_boom" in str(exc))
    assert_true(got_cb_err, "Callback exception inside FastShortestPathIter must propagate cleanly")

    # 14b: 2,000 次全迭代 + 提前丢弃迭代器（模拟 next() 取首条路径后直接销毁）0 引用计数泄漏压测
    src_dict = {"S0": 0.0, "S1": 1.0}
    rc_src = sys.getrefcount(src_dict)
    rc_dest = sys.getrefcount(is_dest)
    rc_nbr = sys.getrefcount(get_nbrs)
    rc_cost = sys.getrefcount(cost_fn)
    rc_h = sys.getrefcount(h_fn)
    for _i in range(2000):
        it_early = nat.fast_shortest_path_gen(src_dict, is_dest, get_nbrs, cost_fn, h_fn, 1000, algos.Path)
        next(it_early)
        del it_early
        list(nat.fast_shortest_path_gen(src_dict, is_dest, get_nbrs, cost_fn, h_fn, 1000, algos.Path))
    assert_eq(sys.getrefcount(src_dict), rc_src, "FastShortestPathIter leaked sources refcount!")
    assert_eq(sys.getrefcount(is_dest), rc_dest, "FastShortestPathIter leaked is_dest refcount!")
    assert_eq(sys.getrefcount(get_nbrs), rc_nbr, "FastShortestPathIter leaked get_nbrs refcount!")
    assert_eq(sys.getrefcount(cost_fn), rc_cost, "FastShortestPathIter leaked cost_fn refcount!")
    assert_eq(sys.getrefcount(h_fn), rc_h, "FastShortestPathIter leaked heuristic_fn refcount!")
    print("  PASS Test 14: L3.0 C++23 FastShortestPathIter (100% EA algos parity + early-drop & full-exhaust 0 refcount leaks).")


def test_15_l30_native_eval_kernel():
    print("[Test 15] Testing L3.0 C++23 FastEvalKernel (all 10 native evaluators + 10,000x 0 refcount leaks)...")
    import enum
    from simturbo_l1 import hotpath_accel
    from simturbo_l1.native_bridge import load_native
    nat = load_native(force_retry=True)
    assert_true(nat is not None)

    # --- 15a: FastSharedParticipants + 动态字节码提取 + FastDoubleObjectGetParticipants + FastResolverCall ---
    class FakePT(enum.IntEnum):
        Actor = 1
        Object = 2
        TargetSim = 3
        Listeners = 4
        PickedObject = 5
        CarriedObject = 6
        LiveDragActor = 7
        LiveDragTarget = 8
        Lot = 100
        ActiveHousehold = 101

    RES_PART = object()
    FROM_EV = object()
    SINGLE_TYPES = frozenset({FakePT.Actor, FakePT.Object, FakePT.TargetSim, FakePT.Lot})
    SRC_SET = frozenset({FakePT.Actor, FakePT.PickedObject, FakePT.CarriedObject, FakePT.LiveDragActor})
    TGT_SET = frozenset({FakePT.Listeners, FakePT.Object, FakePT.TargetSim, FakePT.LiveDragTarget})
    SHARED_SET = frozenset({FakePT.Lot, FakePT.ActiveHousehold})

    shared_calls = [0]
    def orig_shared(pt):
        shared_calls[0] += 1
        if pt == FakePT.Lot:
            return ("ACTIVE_LOT",)
        if pt == FakePT.ActiveHousehold:
            return ("HH",)
        return None

    # 验证真实 EA simulation.zip -> Resolver.get_particpants_shared 动态字节码提取（CI 环境用合成函数等价验证）
    if os.path.isfile(SIM_ZIP):
        co_res = _load_pyc(SIM_ZIP, "event_testing/resolver.pyc")
        co_shared = _find_code(co_res, ["Resolver", "get_particpants_shared"])
        fake_pt_ns = types.SimpleNamespace(**{n: i + 1 for i, n in enumerate(co_shared.co_names)})
        fake_shared_fn = types.SimpleNamespace(__code__=co_shared)
        extracted_shared = hotpath_accel._extract_shared_participant_types(fake_shared_fn, fake_pt_ns)
        assert_true(extracted_shared is not None and len(extracted_shared) >= 15, "Dynamic bytecode extraction must discover >=15 shared ParticipantTypes!")
    else:
        def _synth_shared(pt):
            if pt == ParticipantType.Lot or pt == ParticipantType.ActiveHousehold:  # noqa: F821
                return ()
            return None
        extracted_shared = hotpath_accel._extract_shared_participant_types(_synth_shared, FakePT)
        assert_eq(extracted_shared, frozenset({FakePT.Lot, FakePT.ActiveHousehold}), "Dynamic bytecode extraction fallback mismatch!")

    fake_mod_dict = {"test_profile": None}
    orig_rc_calls = [0]
    orig_dbl_calls = [0]

    class FakeResolverBase(object):
        def _get_participants_base(self, pt, **kw):
            if pt == RES_PART:
                return self
            return self.get_particpants_shared(pt)
        get_particpants_shared = staticmethod(orig_shared)
        def __call__(self, test):
            orig_rc_calls[0] += 1
            return ("ORIG_CALL", test)

    class FakeDoubleObjResolver(FakeResolverBase):
        def __init__(self, src, tgt):
            self._source_obj = src
            self._target_obj = tgt
            self.skip_safe_tests = False
            self.search_for_tooltip = False
        def get_participants(self, pt, **kw):
            orig_dbl_calls[0] += 1
            r = self._get_participants_base(pt, **kw)
            if r is not None:
                return r
            return ("FALLBACK", pt)

    FakeResolverBase._get_participants_base = nat.make_fast_shared_participants(RES_PART, SHARED_SET, orig_shared, 0)
    FakeResolverBase.get_particpants_shared = staticmethod(nat.make_fast_shared_participants(RES_PART, SHARED_SET, orig_shared, 1))
    FakeDoubleObjResolver.get_participants = nat.make_fast_double_obj_get_participants(RES_PART, FROM_EV, SRC_SET, TGT_SET, FakeDoubleObjResolver.__dict__["get_participants"])
    FakeResolverBase.__call__ = nat.make_fast_resolver_call(
        fake_mod_dict, SINGLE_TYPES, FakeResolverBase.__dict__["__call__"],
        FakeDoubleObjResolver, RES_PART, FROM_EV, SRC_SET, TGT_SET
    )

    sim_s = types.SimpleNamespace(is_sim=True, sim_info="SIM_INFO_A")
    obj_t = types.SimpleNamespace(is_sim=False)
    dres = FakeDoubleObjResolver(sim_s, obj_t)

    # 非共享类型必须 0 次调用 orig_shared
    shared_calls[0] = 0
    assert_true(dres._get_participants_base(RES_PART) is dres)
    assert_true(dres._get_participants_base(FakePT.Actor) is None)
    assert_true(FakeResolverBase.get_particpants_shared(FakePT.Object) is None)
    assert_eq(shared_calls[0], 0, "Non-shared ParticipantTypes must NEVER enter orig_shared!")
    assert_eq(dres._get_participants_base(FakePT.Lot), ("ACTIVE_LOT",))
    assert_eq(shared_calls[0], 1)

    # DoubleObjectResolver.get_participants 零帧直出
    orig_dbl_calls[0] = 0
    assert_eq(dres.get_participants(FakePT.Actor), ("SIM_INFO_A",))
    assert_eq(dres.get_participants(FakePT.Object), (obj_t,))
    assert_eq(dres.get_participants(FROM_EV), ())
    assert_true(dres.get_participants(RES_PART) is dres)
    assert_eq(orig_dbl_calls[0], 0, "Actor/Object/FROM_EVENT_DATA/RESOLVER must skip Python DoubleObjectResolver.get_participants!")
    assert_eq(dres.get_participants(FakePT.Lot), ("ACTIVE_LOT",))
    assert_eq(orig_dbl_calls[0], 1)

    # Resolver.__call__ 四帧合一内联直通 + 惰性 expected_kwargs + test_profile 回退
    class FakeTestActorObj(object):
        expected_kwargs = None
        def get_expected_args(self):
            return {"actor": FakePT.Actor, "obj": FakePT.Object, "all_objs": FakePT.Listeners}
        def __call__(self, actor=None, obj=None, all_objs=None):
            return (actor, obj, all_objs)

    class FakeZeroArgTest(object):
        expected_kwargs = ()
        def __call__(self):
            return "ZERO_ARG_OK"

    t_ao = FakeTestActorObj()
    t_zero = FakeZeroArgTest()
    orig_dbl_calls[0] = 0
    assert_eq(dres(t_ao), ("SIM_INFO_A", obj_t, (obj_t,)))
    assert_true(isinstance(t_ao.expected_kwargs, tuple) and len(t_ao.expected_kwargs) == 3)
    assert_eq(orig_dbl_calls[0], 0, "Resolver.__call__ on DoubleObjectResolver must inline-resolve without calling Python get_participants!")
    assert_eq(dres(t_zero), "ZERO_ARG_OK")
    fake_mod_dict["test_profile"] = {"enabled": True}
    assert_eq(dres(t_zero), ("ORIG_CALL", t_zero), "Non-None test_profile must delegate cleanly to orig_call")
    fake_mod_dict["test_profile"] = None

    # --- 15b: FastTestSetNew (含 invert_test 反转与 tooltip/icon/mood 透传) ---
    class FakeTR(object):
        def __init__(self, r, reason="", tooltip=None, icon=None, influence_by_active_mood=False):
            self.result = r; self.reason = reason; self.tooltip = tooltip; self.icon = icon; self.influence_by_active_mood = influence_by_active_mood
        def __bool__(self): return bool(self.result)
    FakeTR.TRUE = FakeTR(True)
    tr_fail = FakeTR(False, "fail")
    tr_pass_icon = FakeTR(True, icon="IC", influence_by_active_mood=True)

    class FakeTestSetBase(object):
        invert_test = None
        test = None
        def __new__(cls, resolver):
            return cls.test.run_tests(resolver, resolver.skip_safe_tests, resolver.search_for_tooltip)

    FakeTestSetBase.__new__ = staticmethod(nat.make_fast_test_set_new(FakeTR, FakeTR.TRUE, FakeTestSetBase.__dict__["__new__"]))

    class TSNormal(FakeTestSetBase):
        test = types.SimpleNamespace(run_tests=lambda r, s, t: FakeTR.TRUE)
    class TSInvPass(FakeTestSetBase):
        invert_test = types.SimpleNamespace(tooltip="INV_TIP")
        test = types.SimpleNamespace(run_tests=lambda r, s, t: tr_pass_icon)
    class TSInvFail(FakeTestSetBase):
        invert_test = types.SimpleNamespace(tooltip="INV_TIP")
        test = types.SimpleNamespace(run_tests=lambda r, s, t: tr_fail)

    assert_true(TSNormal(dres) is FakeTR.TRUE)
    inv_res = TSInvPass(dres)
    assert_true((not inv_res) and inv_res.tooltip == "INV_TIP" and inv_res.icon == "IC" and inv_res.influence_by_active_mood is True)
    assert_true(TSInvFail(dres) is FakeTR.TRUE)

    # --- 15c: FastClassPropertyGet & FastFrozensetClassProp ---
    class FakeClassProp(object):
        def __init__(self, fget): self.fget = fget
        def __get__(self, inst, owner): return self.fget(owner)
    FakeClassProp.__get__ = nat.make_fast_classproperty_get()

    fs_flags = frozenset({"motive_fun", "motive_social"})
    class FakeInter(object):
        _val = 77
        _commodity_flags = fs_flags
        debug = False
        cheat = False
        @FakeClassProp
        def computed(cls):
            return cls._val + 1
        @classmethod
        def is_affordance_available(cls, context=None):
            return "ORIG_SHIFT"

    FakeInter.commodity_flags = nat.make_fast_frozenset_classprop("_commodity_flags")
    FakeInter.is_affordance_available = nat.make_fast_is_affordance_available(FakeInter.__dict__["is_affordance_available"].__func__)
    assert_eq(FakeInter.computed, 78)
    assert_eq(FakeInter().computed, 78)
    assert_true(FakeInter.commodity_flags is fs_flags, "frozenset _commodity_flags must return identical object with 0 allocation!")
    FakeInter._commodity_flags = {"motive_fun"}
    assert_true(isinstance(FakeInter.commodity_flags, frozenset) and "motive_fun" in FakeInter.commodity_flags)
    FakeInter._commodity_flags = fs_flags

    # --- 15d: FastIsAffordanceAvailable ---
    ctx_normal = types.SimpleNamespace(shift_held=False)
    ctx_shift = types.SimpleNamespace(shift_held=True)
    assert_true(FakeInter.is_affordance_available() is True)
    assert_true(FakeInter.is_affordance_available(None) is True)
    assert_true(FakeInter.is_affordance_available(ctx_normal) is True)
    assert_true(FakeInter.is_affordance_available(context=ctx_normal) is True)
    assert_eq(FakeInter.is_affordance_available(ctx_shift), "ORIG_SHIFT")
    FakeInter.debug = True
    assert_true(FakeInter.is_affordance_available(ctx_normal) is False)
    FakeInter.debug = False; FakeInter.cheat = True
    assert_true(FakeInter.is_affordance_available(ctx_normal) is False)
    FakeInter.cheat = False

    # --- 15e: FastHasBuildBuyTag ---
    class FakeDef(object):
        def __init__(self, tags): self.build_buy_tags = tags
    FakeDef.has_build_buy_tag = nat.make_fast_has_build_buy_tag()
    fd_set = FakeDef(frozenset({10, 20, 30}))
    fd_tup = FakeDef((10, 20))
    assert_true(fd_set.has_build_buy_tag() is False)
    assert_true(fd_set.has_build_buy_tag(99, 20) is True)
    assert_true(fd_set.has_build_buy_tag(99, 88) is False)
    assert_true(fd_tup.has_build_buy_tag(20) is True and fd_tup.has_build_buy_tag(99) is False)

    # --- 15f: FastLinearCurveGet (小点数逆扫 + >16 点二分 + 子类 super().get + NaN/单点兜底) ---
    def orig_lc_get(self, val):
        p_max = len(self.points) - 1
        if val <= self.points[0][0]: return self.points[0][1]
        if val >= self.points[p_max][0]: return self.points[p_max][1]
        i = p_max - 1
        while i > 0 and val < self.points[i][0]:
            i -= 1
        p1, p2 = self.points[i], self.points[i + 1]
        return (p2[1] - p1[1]) * ((val - p1[0]) / (p2[0] - p1[0])) + p1[1]

    class FakeLC(object):
        def __init__(self, pts): self.points = pts
        get = orig_lc_get
    class FakeSubLC(FakeLC):
        def get(self, val): return super().get(val)

    pts_small = [(-100.0, 10.0), (-50.0, 4.0), (0.0, 1.0), (100.0, 0.0)]
    pts_large = [(float(i * 10), float(i * i)) for i in range(25)]
    lc_s = FakeLC(pts_small)
    lc_l = FakeSubLC(pts_large)
    sample_xs = [-150.0, -100.0, -75.0, -50.0, -12.5, 0.0, 33.3, 100.0, 250.0]
    ea_small = [lc_s.get(x) for x in sample_xs]
    ea_large = [lc_l.get(x) for x in [-5.0, 0.0, 15.0, 123.4, 240.0, 300.0]]

    FakeLC.get = nat.make_fast_linear_curve_get(orig_lc_get)
    l3_small = [lc_s.get(x) for x in sample_xs]
    l3_large = [lc_l.get(x) for x in [-5.0, 0.0, 15.0, 123.4, 240.0, 300.0]]
    for a, b in zip(ea_small, l3_small):
        assert_true(abs(a - b) < 1e-12, "LinearCurve small mismatch: {} vs {}".format(a, b))
    for a, b in zip(ea_large, l3_large):
        assert_true(abs(a - b) < 1e-12, "LinearCurve >16 binary-search subclass mismatch: {} vs {}".format(a, b))
    lc_one = FakeLC([(0.0, 42.0)])
    assert_eq(lc_one.get(5.0), 42.0)

    # --- 15g: FastSatisfiesActiveDesire ---
    class FakeSIA(object):
        def __init__(self, former, active):
            self._formerly_scored_motives = former
            self._actively_scored_motives = active
    FakeSIA._satisfies_active_desire = nat.make_fast_satisfies_active_desire()
    aop_ok = types.SimpleNamespace(affordance=FakeInter)
    assert_true(FakeSIA({"motive_fun"}, {"motive_social"})._satisfies_active_desire(aop_ok) is False)
    assert_true(FakeSIA(set(), set())._satisfies_active_desire(aop_ok) is True)
    assert_true(FakeSIA(set(), {"motive_social"})._satisfies_active_desire(aop_ok) is True)
    assert_true(FakeSIA(set(), {"motive_hunger"})._satisfies_active_desire(aop_ok) is False)

    # --- 15h: FastEventProcessTestEvent ---
    ev_orig_calls = [0]
    def orig_ev_proc(self, sim_info, ev_type, custom_keys=(), **kw):
        ev_orig_calls[0] += 1
        return ("DISPATCHED", ev_type, custom_keys)

    class FakeEMS(object):
        def __init__(self):
            self._test_event_callback_map = {("EV_HIT", None): {object()}, ("EV_EMPTY", None): set()}
        _process_test_event = orig_ev_proc
    FakeEMS._process_test_event = nat.make_fast_event_process_test_event(orig_ev_proc)
    ems = FakeEMS()
    assert_true(ems._process_test_event(None, "EV_NONE") is None)
    assert_true(ems._process_test_event(None, "EV_EMPTY") is None)
    assert_eq(ev_orig_calls[0], 0, "Zero-subscriber events must skip Python _process_test_event!")
    assert_eq(ems._process_test_event(None, "EV_HIT"), ("DISPATCHED", "EV_HIT", ()))
    assert_eq(ems._process_test_event(None, "EV_NONE", custom_keys=("CK1",)), ("DISPATCHED", "EV_NONE", ("CK1",)))
    assert_eq(ev_orig_calls[0], 2)

    # --- 15i: 10,000x 全 FastEvalKernel 零引用计数泄漏压测 ---
    rc_dres = sys.getrefcount(dres)
    rc_tao = sys.getrefcount(t_ao)
    rc_fs = sys.getrefcount(fs_flags)
    rc_fd = sys.getrefcount(fd_set)
    rc_lcs = sys.getrefcount(lc_s)
    rc_aop = sys.getrefcount(aop_ok)
    rc_ems = sys.getrefcount(ems)
    sia_inst = FakeSIA(set(), {"motive_social"})
    for _i in range(10000):
        dres._get_participants_base(FakePT.Actor)
        dres.get_participants(FakePT.Object)
        dres(t_ao)
        TSNormal(dres)
        FakeInter.computed
        FakeInter.commodity_flags
        FakeInter.is_affordance_available(ctx_normal)
        fd_set.has_build_buy_tag(99, 20)
        lc_s.get(-12.5)
        sia_inst._satisfies_active_desire(aop_ok)
        ems._process_test_event(None, "EV_NONE")
    assert_eq(sys.getrefcount(dres), rc_dres, "L3.0 leaked resolver refcount!")
    assert_eq(sys.getrefcount(t_ao), rc_tao, "L3.0 leaked test refcount!")
    assert_eq(sys.getrefcount(fs_flags), rc_fs, "L3.0 leaked frozenset refcount!")
    assert_eq(sys.getrefcount(fd_set), rc_fd, "L3.0 leaked Definition refcount!")
    assert_eq(sys.getrefcount(lc_s), rc_lcs, "L3.0 leaked LinearCurve refcount!")
    assert_eq(sys.getrefcount(aop_ok), rc_aop, "L3.0 leaked AOP refcount!")
    assert_eq(sys.getrefcount(ems), rc_ems, "L3.0 leaked EventManagerService refcount!")
    print("  PASS Test 15: L3.0 FastEvalKernel (all 10 native evaluators + dynamic shared-PT bytecode extractor + 10,000x 0 refcount leaks).")


def test_16_l30_frame_governor():
    print("[Test 16] Testing L3.0 Frame Budget Governor (Player-First Queue Promotion & NPC Adaptive Timeslice)...")
    from simturbo_l1 import frame_governor
    from simturbo_l1.config import CONFIG

    p_sim = MockSim(1, 0, 0, selectable=True)
    n1 = MockSim(2, 5, 0, selectable=False)
    n2 = MockSim(3, 8, 0, selectable=False)
    n3 = MockSim(4, 12, 0, selectable=False)

    # 16a: 玩家优先队列提拔（保持其他 NPC 相对顺序）
    r_n1 = types.SimpleNamespace(sim=n1)
    r_n2 = types.SimpleNamespace(sim=n2)
    r_p = types.SimpleNamespace(sim=p_sim)
    r_n3 = types.SimpleNamespace(sim=n3)
    q = [r_n1, r_n2, r_p, r_n3]
    assert_true(frame_governor.promote_player_in_autonomy_queue(q) is True)
    assert_eq(q, [r_p, r_n1, r_n2, r_n3], "Player request must move to front preserving NPC order!")
    assert_true(frame_governor.promote_player_in_autonomy_queue(q) is False, "Already-first player must not trigger redundant swap")

    # 16b: 自适应时间片（玩家全速直通，NPC 钳制至 10ms，同步 None 原样透传）
    CONFIG.npc_autonomy_timeslice_ms = 10.0
    assert_eq(frame_governor.compute_effective_timeslice(p_sim, 0.033), 0.033)
    assert_true(abs(frame_governor.compute_effective_timeslice(n1, 0.033) - 0.010) < 1e-9)
    assert_eq(frame_governor.compute_effective_timeslice(n1, 0.005), 0.005)
    assert_true(frame_governor.compute_effective_timeslice(n1, None) is None, "Synchronous timeslice=None must NEVER be altered")
    print("  PASS Test 16: L3.0 Frame Budget Governor (Player VIP priority + NPC 10ms adaptive timeslice + sync safety).")


def test_17_v40_fast_aop_pipeline():
    print("[Test 17] Testing 4.0 FastAopPipeline (potential_interactions + super_affordances + pair_memo + 0 ref leaks)...")
    import gc
    import weakref
    from simturbo_l1.native_bridge import get_native

    nat = get_native()
    assert_true(nat is not None, "Native 4.0 module must be loaded")

    SOURCE_AUTONOMY = 1
    SOURCE_PIE_MENU = 2

    def fast_base_ref(self, callback=None):
        return weakref.ref(self) if callback is None else weakref.ref(self, callback)

    class FakeTarget(object):
        ref = fast_base_ref

    class CustomRefTarget(object):
        def __init__(self):
            self.custom_ref_calls = 0

        def ref(self):
            self.custom_ref_calls += 1
            return weakref.ref(self)

    class FakeAOP(object):
        _id_seq = 0

        def __init__(self, affordance, target, sa, si, liabilities=None, skip_safe_tests=False, skip_test_on_execute=False, **kwargs):
            FakeAOP._id_seq = (FakeAOP._id_seq % 65535) + 1
            self.affordance = affordance
            self.super_affordance = sa
            self.aop_id = FakeAOP._id_seq
            self._constraint_cache = None
            self.super_interaction = si
            self._target = target.ref() if target is not None else None
            self.content_score = None
            self.autonomy_selection_time = 0
            self.lifetime_in_steps = 1
            self._liabilities = liabilities
            self.skip_safe_tests = skip_safe_tests
            self.skip_test_on_execute = skip_test_on_execute
            self.show_posture_incompatible_icon = False
            self._kwargs = kwargs

        @property
        def target(self):
            return self._target() if self._target is not None else None

    orig_pot_calls = [0]
    custom_gen_calls = [0]

    class FakeSI(object):
        rallyable = False
        only_available_as_rally = False
        allow_forward_from_inventory = False

        @classmethod
        def generate_aop(cls, target, context, **kwargs):
            return FakeAOP(cls, target, cls, None, **kwargs)

        @classmethod
        def potential_interactions(cls, target, context, **kwargs):
            orig_pot_calls[0] += 1
            yield cls.generate_aop(target, context, **kwargs)

    class FakeRallySI(FakeSI):
        rallyable = True

    class FakeOnlyRallySI(FakeSI):
        only_available_as_rally = True

    class FakeInvSI(FakeSI):
        allow_forward_from_inventory = True

    class FakeCustomGenSI(FakeSI):
        @classmethod
        def generate_aop(cls, target, context, **kwargs):
            custom_gen_calls[0] += 1
            aop = FakeAOP(cls, target, cls, None, **kwargs)
            aop._custom_flag = True
            return aop

    orig_pot_fn = FakeSI.__dict__["potential_interactions"].__func__
    orig_gen_fn = FakeSI.__dict__["generate_aop"].__func__
    FakeSI.potential_interactions = nat.make_fast_potential_interactions(
        FakeAOP, SOURCE_AUTONOMY, orig_pot_fn, orig_gen_fn, fast_base_ref
    )

    tgt = FakeTarget()
    ctx_auto = types.SimpleNamespace(sim=object(), source=SOURCE_AUTONOMY)
    ctx_pie = types.SimpleNamespace(sim=object(), source=SOURCE_PIE_MENU)

    # 17a: 常规自主路径零生成器构造 + 全 14 字段契约 + PyWeakref_NewRef 零帧弱引用
    it1 = FakeSI.potential_interactions(tgt, ctx_auto, foo="bar")
    aops1 = list(it1)
    assert_eq(len(aops1), 1)
    a1 = aops1[0]
    assert_true(isinstance(a1, FakeAOP))
    assert_true(a1.affordance is FakeSI and a1.super_affordance is FakeSI)
    assert_true(a1.target is tgt and a1.super_interaction is None)
    assert_true(1 <= a1.aop_id <= 65535)
    assert_eq(a1.autonomy_selection_time, 0)
    assert_eq(a1.lifetime_in_steps, 1)
    assert_true(a1._liabilities is None and a1.skip_safe_tests is False and a1.skip_test_on_execute is False and a1.show_posture_incompatible_icon is False)
    assert_eq(a1._kwargs, {"foo": "bar"})
    assert_eq(orig_pot_calls[0], 0, "Stock autonomy path must NOT call Python origPotFn")

    # 17b: Rallyable 在自主模式走零帧快路径，在玩家菜单模式透传原版
    aops_r_auto = list(FakeRallySI.potential_interactions(tgt, ctx_auto))
    assert_eq(len(aops_r_auto), 1)
    assert_eq(orig_pot_calls[0], 0)
    aops_r_pie = list(FakeRallySI.potential_interactions(tgt, ctx_pie))
    assert_eq(len(aops_r_pie), 1)
    assert_eq(orig_pot_calls[0], 1, "Rallyable PieMenu must delegate to origPotFn")

    # 17c: only_available_as_rally & from_inventory_to_owner 过滤契约
    assert_eq(list(FakeOnlyRallySI.potential_interactions(tgt, ctx_auto)), [])
    assert_eq(list(FakeSI.potential_interactions(tgt, ctx_auto, from_inventory_to_owner=True)), [])
    inv_aops = list(FakeInvSI.potential_interactions(tgt, ctx_auto, from_inventory_to_owner=True))
    assert_eq(len(inv_aops), 1)
    assert_eq(inv_aops[0]._kwargs, {"from_inventory_to_owner": True})

    # 17d: 自定义 generate_aop 覆写 + 自定义 target.ref() + 特殊 init kwarg 安全透传
    custom_aops = list(FakeCustomGenSI.potential_interactions(tgt, ctx_auto))
    assert_eq(len(custom_aops), 1)
    assert_true(getattr(custom_aops[0], "_custom_flag", False) is True)
    assert_eq(custom_gen_calls[0], 1)

    ctgt = CustomRefTarget()
    c_aops = list(FakeSI.potential_interactions(ctgt, ctx_auto))
    assert_eq(ctgt.custom_ref_calls, 1)
    assert_true(c_aops[0].target is ctgt)

    sp_aops = list(FakeSI.potential_interactions(tgt, ctx_auto, skip_safe_tests=True))
    assert_true(sp_aops[0].skip_safe_tests is True)

    # 17e: FastSuperAffordances (flexmethod 语义: 类访问 + 实例三阶段 + shift_held 透传)
    sa_norm1 = types.SimpleNamespace(name="n1", debug=False, cheat=False)
    sa_dbg = types.SimpleNamespace(name="dbg", debug=True, cheat=False)
    sa_cheat = types.SimpleNamespace(name="cht", debug=False, cheat=True)
    sa_norm2 = types.SimpleNamespace(name="n2", debug=False, cheat=False)
    sa_comp_ok = types.SimpleNamespace(name="c_ok", debug=False, cheat=False)
    sa_comp_dbg = types.SimpleNamespace(name="c_dbg", debug=True, cheat=False)
    sa_beh = types.SimpleNamespace(name="beh", debug=False, cheat=False)
    orig_sa_calls = [0]

    def orig_sa_fn(cls, inst, context=None):
        orig_sa_calls[0] += 1
        yield sa_dbg
        yield sa_cheat

    class FakeScriptObj(object):
        _super_affordances = (sa_norm1, sa_dbg, sa_cheat, sa_norm2)

        def component_super_affordances_gen(self, context=None):
            yield sa_comp_ok
            yield sa_comp_dbg

        def _potential_behavior_affordances_gen(self, context):
            yield sa_beh

    FakeScriptObj.super_affordances = nat.make_fast_super_affordances(orig_sa_fn)
    # 类调用：仅返回过滤后的静态元组
    assert_eq(list(FakeScriptObj.super_affordances()), [sa_norm1, sa_norm2])
    # 实例常规调用：静态 + 组件(已过滤) + 行为
    so = FakeScriptObj()
    ctx_norm = types.SimpleNamespace(shift_held=False)
    assert_eq(list(so.super_affordances(ctx_norm)), [sa_norm1, sa_norm2, sa_comp_ok, sa_beh])
    assert_eq(list(so.super_affordances(context=ctx_norm)), [sa_norm1, sa_norm2, sa_comp_ok, sa_beh])
    assert_eq(orig_sa_calls[0], 0)
    # shift_held=True 无损透传原版
    ctx_shift = types.SimpleNamespace(shift_held=True)
    assert_eq(list(so.super_affordances(ctx_shift)), [sa_dbg, sa_cheat])
    assert_eq(orig_sa_calls[0], 1)

    # 17f: FastPairMemo (PostureManifestEntry.intersect 记忆化 + 不可哈希兜底)
    memo_calls = [0]

    class FakePME(tuple):
        def intersect(self, other):
            memo_calls[0] += 1
            return (self, other, "OK")

    FakePME.intersect = nat.make_fast_pair_memo(FakePME.__dict__["intersect"], 128)
    p1 = FakePME((1, 2, 3))
    p2 = FakePME((4, 5, 6))
    assert_eq(p1.intersect(p2), (p1, p2, "OK"))
    assert_eq(p1.intersect(p2), (p1, p2, "OK"))
    assert_eq(memo_calls[0], 1, "Second identical intersect call must hit C++ memo")
    # 不可哈希参数不能抛异常
    unhash_res = p1.intersect([1, 2])
    assert_eq(unhash_res, (p1, [1, 2], "OK"))
    assert_eq(memo_calls[0], 2)

    # 17g: 10,000x 零引用计数泄漏压测
    gc.collect()
    rc_tgt0 = sys.getrefcount(tgt)
    rc_ctx0 = sys.getrefcount(ctx_auto)
    rc_so0 = sys.getrefcount(so)
    rc_p10 = sys.getrefcount(p1)
    for _ in range(10000):
        for _a in FakeSI.potential_interactions(tgt, ctx_auto):
            pass
        for _s in so.super_affordances(ctx_norm):
            pass
        _r = p1.intersect(p2)
    del _a, _s, _r
    gc.collect()
    assert_eq(sys.getrefcount(tgt), rc_tgt0, "Refcount leak on target in FastPotentialInteractions")
    assert_eq(sys.getrefcount(ctx_auto), rc_ctx0, "Refcount leak on context in FastPotentialInteractions")
    assert_eq(sys.getrefcount(so), rc_so0, "Refcount leak on obj in FastSuperAffordances")
    assert_eq(sys.getrefcount(p1), rc_p10, "Refcount leak on self in FastPairMemo")

    nat.clear_aop_pipeline_caches()
    print("  PASS Test 17: 4.0 FastAopPipeline (potential_interactions + super_affordances + pair_memo + 10,000x 0 refcount leaks).")


def test_18_v40_timeline_engine_and_coexist():
    print("[Test 18] Testing 4.0 TimelineEngine (C++23 Adaptive Pacing + Deterministic Watchdog + SFU/Unclogger Coexist)...")
    from simturbo_l1 import timeline_engine
    from simturbo_l1.config import CONFIG
    from simturbo_l1.native_bridge import get_native

    nat = get_native()
    assert_true(nat is not None, "Native 4.0 module must be loaded")
    timeline_engine.reset_state()

    # 18a: QPC 高精度时钟单调递增
    t1 = nat.pacing_now_ms()
    t2 = nat.pacing_now_ms()
    assert_true(t2 >= t1 >= 0.0, "Monotonic QPC clock must be non-decreasing")

    # 18b: 闭环自适应节拍器（倍速分级 + 尖刺阻尼 + 玩家 VIP 爆发窗 + 防饿死脉冲）
    b_paused = nat.pacing_compute_budget(0, 50, 33.0)
    b_1x = nat.pacing_compute_budget(1, 50, 33.0)
    b_3x = nat.pacing_compute_budget(3, 50, 33.0)
    assert_true(16.0 <= b_paused <= 33.0)
    assert_true(14.0 <= b_1x <= 32.0)
    assert_true(b_3x > b_1x, "3x speed budget must exceed 1x speed budget")

    # 模拟连续卡顿尖刺 -> EWMA 上升触发闭环阻尼收窄预算以保帧率
    for _ in range(25):
        nat.pacing_record_tick(65.0, 1)
    b_damped = nat.pacing_compute_budget(1, 50, 33.0)
    assert_true(b_damped < b_1x, "Closed-loop EWMA damping must narrow budget under sustained jank")

    # 玩家点击菜单触发 VIP 爆发窗 -> 预算瞬间拉高至 >= 36ms
    nat.pacing_notify_player_burst(1500.0)
    b_vip = nat.pacing_compute_budget(1, 100, 33.0)
    assert_true(b_vip >= 36.0, "Player VIP burst must raise budget >= 36ms, got {}".format(b_vip))

    # 防饿死周期脉冲：重置后喂 6 帧未完成 -> 第 6 帧触发高于稳态 maxMs(32ms) 的 38ms 排空脉冲
    nat.pacing_reset()
    for _ in range(6):
        nat.pacing_record_tick(22.0, 0)
    b_pulse = nat.pacing_compute_budget(1, 80, 33.0)
    assert_eq(b_pulse, 38.0, "6th consecutive unfinished tick at 1x must fire 38ms anti-starve pulse (> maxMs 32ms)")
    p_st = nat.pacing_get_stats()
    assert_true(p_st[3] >= 1, "antiStarvePulses counter must increment")

    # 18c: 确定性零推进死锁卫士（正常推进 0 误杀 + 40 ticks 活锁熔断 + 2500ms 卡死熔断）
    nat.watchdog_reset()
    tl_id = 999001
    # 模拟时间不断前进：100 帧未完成也绝不误杀！
    for step in range(100):
        v, st_t, st_ms = nat.watchdog_eval_tick(tl_id, 0, 12345, 1000 + step, 30.0)
        assert_eq(v, 0, "Progressing sim_now must NEVER trigger watchdog")
    # 同一句柄、同一时刻 39 ticks 仍观察，第 40 tick 精准熔断 (LIVELOCK=1)
    for step in range(1, 40):
        v, st_t, _ = nat.watchdog_eval_tick(tl_id, 0, 77777, 5000, 10.0)
        assert_eq(v, 0)
        assert_eq(st_t, step)
    v40, st40, _ = nat.watchdog_eval_tick(tl_id, 0, 77777, 5000, 10.0)
    assert_eq(v40, 1, "40th identical zero-progress tick must return INTERVENE_LIVELOCK(1)")
    assert_eq(st40, 40)

    # 同一句柄、同一时刻 3 ticks 累计 >= 2500ms 精准熔断 (STALL_MS=2)
    assert_eq(nat.watchdog_eval_tick(tl_id, 0, 88888, 6000, 900.0)[0], 0)
    assert_eq(nat.watchdog_eval_tick(tl_id, 0, 88888, 6000, 900.0)[0], 0)
    v_stall, st_ticks_s, st_ms_s = nat.watchdog_eval_tick(tl_id, 0, 88888, 6000, 900.0)
    assert_eq(v_stall, 2, "3 ticks totaling 2700ms must return INTERVENE_STALL_MS(2)")
    assert_true(st_ticks_s == 3 and st_ms_s >= 2500.0)

    # 18d: 端到端 Mock Timeline + 坏 Mod 协程溯源 + hard_stop 联动
    nat.watchdog_reset()
    def broken_mod_coro():
        yield "stuck"
    gen_obj = broken_mod_coro()
    next(gen_obj)
    bad_elem = types.SimpleNamespace(_generator=gen_obj)
    bad_handle = types.SimpleNamespace(element=bad_elem)
    stopped = []

    class FakeNow(object):
        def absolute_ticks(self):
            return 424242

    class FakeTimeline(object):
        def __init__(self):
            self.now = FakeNow()
            self.heap = [bad_handle]

        def simulate(self, until, *args, **kwargs):
            return False

        def hard_stop(self, handle):
            stopped.append(handle)
            self.heap.clear()

    CONFIG.enabled = True
    CONFIG.timeline_guard = True
    timeline_engine._COEXIST_WATCHDOG = None
    wrapped_sim = timeline_engine._make_watchdog_simulate(FakeTimeline.simulate)
    ft = FakeTimeline()
    for _ in range(40):
        wrapped_sim(ft, 999999)
    assert_eq(stopped, [bad_handle], "Watchdog must call EA Timeline.hard_stop on livelocked handle")
    evals, total, live_cnt, stall_cnt, recent = timeline_engine.get_watchdog_diagnostics()
    assert_true(total == 1 and live_cnt == 1 and len(recent) == 1)
    assert_true("broken_mod_coro" in recent[0][3], "Diagnostic detail must capture culprit generator name: " + str(recent[0]))

    # 18e: 智能软检测共存（单装全托管；遇 SFU / Unclogger 自动让权）
    class StockTS(object):
        def update(self, time_slice=True):
            pass
    StockTS.update.__module__ = "time_service"

    class StockTL(object):
        def simulate(self, until):
            return True
    StockTL.simulate.__module__ = "scheduling"

    assert_true(timeline_engine.detect_external_scheduler(StockTS, {"time_service": object()}) is None)
    assert_eq(timeline_engine.detect_external_scheduler(StockTS, {"SimulationFlowUnleashed": object()}), "SFU")
    assert_true(timeline_engine.detect_external_unclogger(StockTL, {"scheduling": object()}) is None)
    assert_eq(timeline_engine.detect_external_unclogger(StockTL, {"simulation_timeline_unclogger": object()}), "Unclogger")

    class PatchedTS(object):
        def update(self, time_slice=True):
            pass
    PatchedTS.update.__module__ = "some_other_lag_mod"
    assert_eq(timeline_engine.detect_external_scheduler(PatchedTS, {}), "EXTERNAL")

    timeline_engine.reset_state()
    print("  PASS Test 18: 4.0 TimelineEngine (C++23 Adaptive Pacing + Deterministic Watchdog + Culprit Diag + SFU/Unclogger Coexist).")


def test_19_v101_audit_regressions():
    print("[Test 19] Running v1.0.1 Static Audit Full P0/P1/P2 Regression Suite...")
    import array
    import collections
    import gc
    from simturbo_l1 import (
        autonomy_pruner,
        broadcaster_accel,
        cache_accel,
        env_score_accel,
        hotpath_accel,
        ini_cache,
        npc_lod,
        posture_accel,
        posture_graph_accel,
        reservation_accel,
        sim_filter_accel,
        timeline_engine,
    )
    from simturbo_l1.config import CONFIG
    from simturbo_l1.native_bridge import get_loaded_native, get_native

    nat = get_native()
    assert_true(nat is not None, "Native module must be loaded for Test 19")
    CONFIG.enabled = True

    # 19a: reservation_accel 多部件家具 (self.parts) + 自定义 kwargs + 迭代中 WeakSet 绝不误短路/误替换
    orig_res_mod = sys.modules.get("reservation.reservation_mixin")
    orig_rr_mod = sys.modules.get("reservation.reservation_result")
    orig_rhb_mod = sys.modules.get("reservation.reservation_handler_basic")
    orig_go_mod = sys.modules.get("objects.game_object")
    try:
        res_true_tok = object()
        fallback_calls = [0]

        class FakeBasicHandler(object):
            def __init__(self, inter=None):
                self._reservation_interaction = inter

        class FakeAllPartsHandler(FakeBasicHandler):
            pass

        class FakeResMixin(object):
            def __init__(self, parts=()):
                self._reservation_handlers = ()
                self.parts = parts

            def may_reserve(self, reserver, *args, reservation_handler=None, _from_reservation_call=False, **kwargs):
                fallback_calls[0] += 1
                return "ORIG_MAY_RESERVE"

            def remove_reservation_handler(self, reservation_handler):
                if isinstance(self._reservation_handlers, weakref.WeakSet):
                    self._reservation_handlers.discard(reservation_handler)

        class FakeGameObj(FakeResMixin):
            def __init__(self, parts=()):
                super().__init__(parts=parts)
                self.children = ()

            def may_reserve(self, sim, *args, **kwargs):
                return FakeResMixin.may_reserve(self, sim, *args, **kwargs)

        m_res_pkg = types.ModuleType("reservation")
        m_rm = types.ModuleType("reservation.reservation_mixin")
        m_rm.ReservationMixin = FakeResMixin
        m_rr = types.ModuleType("reservation.reservation_result")
        m_rr.ReservationResult = types.SimpleNamespace(TRUE=res_true_tok)
        m_rhb = types.ModuleType("reservation.reservation_handler_basic")
        m_rhb.ReservationHandlerBasic = FakeBasicHandler
        m_go = types.ModuleType("objects.game_object")
        m_go.GameObject = FakeGameObj

        sys.modules["reservation"] = m_res_pkg
        sys.modules["reservation.reservation_mixin"] = m_rm
        sys.modules["reservation.reservation_result"] = m_rr
        sys.modules["reservation.reservation_handler_basic"] = m_rhb
        sys.modules["objects.game_object"] = m_go

        prev_res_inst = reservation_accel._INSTALLED
        reservation_accel._INSTALLED = False
        reservation_accel.install()

        # 单件空对象无参数 -> O(1) 短路返回 TRUE
        single_obj = FakeResMixin(parts=())
        assert_true(single_obj.may_reserve(object()) is res_true_tok)
        assert_eq(fallback_calls[0], 0)
        # 多部件家具（如双人床/餐桌）绝不能走空预约短路！
        multipart_obj = FakeResMixin(parts=(object(), object()))
        assert_eq(multipart_obj.may_reserve(object()), "ORIG_MAY_RESERVE")
        assert_eq(fallback_calls[0], 1)
        # 自定义 kwargs 或非 Basic 子类 handler 绝不能走短路！
        assert_eq(single_obj.may_reserve(object(), ignore_sim_is_actor=True), "ORIG_MAY_RESERVE")
        assert_eq(single_obj.may_reserve(object(), reservation_handler=FakeAllPartsHandler()), "ORIG_MAY_RESERVE")
        assert_eq(fallback_calls[0], 3)
        # 迭代中的 WeakSet 绝不可被替换为 ()
        ws = weakref.WeakSet()
        dummy_h = FakeBasicHandler()
        ws._iterating.add(object())
        single_obj._reservation_handlers = ws
        single_obj.remove_reservation_handler(dummy_h)
        assert_true(single_obj._reservation_handlers is ws, "Iterating WeakSet must not be replaced")
        ws._iterating.clear()
        single_obj.remove_reservation_handler(dummy_h)
        assert_eq(single_obj._reservation_handlers, (), "Idle empty WeakSet must be reclaimed to ()")
        reservation_accel._INSTALLED = prev_res_inst
    finally:
        for k, v in (
            ("reservation.reservation_mixin", orig_res_mod),
            ("reservation.reservation_result", orig_rr_mod),
            ("reservation.reservation_handler_basic", orig_rhb_mod),
            ("objects.game_object", orig_go_mod),
        ):
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v

    # 19b: 统一 AOP ID 源零碰撞 + AffordanceObjectPair.__init__ 外部覆写感知 + init kwarg 保护
    nat.sync_aop_id_counter(120)
    assert_eq(nat.get_aop_id_counter(), 120)
    assert_eq(nat.next_aop_id(), 120)
    assert_eq(nat.get_aop_id_counter(), 121)

    class FakeAop19(object):
        def __init__(self, aff, target, sa, si, **kwargs):
            self.affordance = aff
            self._target = weakref.ref(target) if target is not None else None
            self.super_affordance = sa
            self.super_interaction = si
            self.aop_id = nat.next_aop_id()
            self._kwargs = dict(kwargs)
            self._from_py_init = True

    orig_init_19 = FakeAop19.__dict__["__init__"]
    gen_calls_19 = [0]

    class FakeSi19(object):
        rallyable = False
        only_available_as_rally = False
        allow_forward_from_inventory = True

        @classmethod
        def generate_aop(cls, target, context, **kwargs):
            gen_calls_19[0] += 1
            return FakeAop19(cls, target, cls, None, **kwargs)

        @classmethod
        def potential_interactions(cls, target, context, **kwargs):
            yield cls.generate_aop(target, context, **kwargs)

    FakeSi19.potential_interactions = nat.make_fast_potential_interactions(
        FakeAop19,
        1,
        FakeSi19.__dict__["potential_interactions"].__func__,
        FakeSi19.__dict__["generate_aop"].__func__,
        None,
        orig_init_19,
    )
    class _WeakTarget19(object):
        def ref(self):
            return weakref.ref(self)
    t19 = _WeakTarget19()
    ctx19 = types.SimpleNamespace(sim=object(), source=1)
    # 交替由 C++ 直构与 Python next_aop_id 产生，ID 严格单调递增无任何碰撞
    aop_c1 = list(FakeSi19.potential_interactions(t19, ctx19))[0]
    id_py = nat.next_aop_id()
    aop_c2 = list(FakeSi19.potential_interactions(t19, ctx19))[0]
    assert_eq((aop_c1.aop_id, id_py, aop_c2.aop_id), (121, 122, 123))
    assert_eq(gen_calls_19[0], 0)
    # 若外部 Mod 替换 FakeAop19.__init__，自动安全退回 generate_aop 路径执行自定义 __init__
    def patched_init(self, aff, target, sa, si, **kwargs):
        orig_init_19(self, aff, target, sa, si, **kwargs)
        self._mod_init_ran = True
    FakeAop19.__init__ = patched_init
    aop_mod = list(FakeSi19.potential_interactions(t19, ctx19))[0]
    assert_true(getattr(aop_mod, "_mod_init_ran", False) is True)
    assert_eq(gen_calls_19[0], 1)

    # 19c: config.record_stat 未装 Profiler 时绝不触发失败 import 扫描全盘
    saved_prof = sys.modules.pop("simturbo_profiler.metrics", None)
    import_attempts = [0]

    class _ImportProbe(object):
        def find_spec(self, fullname, path, target=None):
            if fullname.startswith("simturbo_profiler"):
                import_attempts[0] += 1
            return None

    probe = _ImportProbe()
    sys.meta_path.insert(0, probe)
    try:
        for _ in range(200):
            CONFIG.record_stat("_test19_zero_import", 1)
        assert_eq(import_attempts[0], 0, "record_stat must NEVER trigger sys.meta_path import when Profiler is absent")
    finally:
        sys.meta_path.remove(probe)
        if saved_prof is not None:
            sys.modules["simturbo_profiler.metrics"] = saved_prof

    # 19d: CONFIG.enabled = False 后，各清理函数仍通过 get_loaded_native() 真实清空全部 C++ 缓存
    nat.clear_spatial_registry()
    class _DummyObj19(object):
        def __init__(self, oid):
            self.id = oid
            self.is_sim = False
            self.crafting_component = None
            self.children = ()
            self.inventory_component = None
            self.definition = types.SimpleNamespace(id=501)
            self.position = types.SimpleNamespace(x=1.0, z=2.0)
            self.level = 0
            self.is_outside = False
            self.in_use = False
            self.state_component = None
    objs19 = [_DummyObj19(i) for i in range(10)]
    sim19 = types.SimpleNamespace(position=types.SimpleNamespace(x=0.0, z=0.0))
    nat.prune_candidates_direct(objs19, sim19, None, 2)
    assert_true(nat.get_spatial_registry_stats()[0] > 0)
    nat.pacing_record_tick(15.0, 1, 1)
    assert_true(nat.pacing_get_stats()[0] > 0)
    CONFIG.enabled = False
    try:
        assert_true(get_native() is None)
        assert_true(get_loaded_native() is nat)
        autonomy_pruner.clear_spatial_registry()
        hotpath_accel.clear_hotpath_caches()
        timeline_engine.reset_state()
        assert_eq(nat.get_spatial_registry_stats()[0], 0, "Spatial registry must be cleared even when CONFIG.enabled=False")
        assert_eq(nat.pacing_get_stats()[0], 0, "Pacing controller must be reset even when CONFIG.enabled=False")
    finally:
        CONFIG.enabled = True

    # 19e: timeline_engine 双 Timeline 不乒乓全扫 + simulate 异常绝不双跑 orig_update
    refresh_hits = [0]
    orig_refresh = timeline_engine.refresh_coexist_state
    def _counted_refresh():
        refresh_hits[0] += 1
        return None, None
    timeline_engine.refresh_coexist_state = _counted_refresh
    timeline_engine._SEEN_WD_TL_IDS.clear()
    timeline_engine._COEXIST_WATCHDOG = None
    try:
        tl_a = types.SimpleNamespace(now=1, heap=[])
        tl_b = types.SimpleNamespace(now=1, heap=[])
        w_sim = timeline_engine._make_watchdog_simulate(lambda self, until, *a, **kw: True)
        for _ in range(50):
            w_sim(tl_a, 10)
            w_sim(tl_b, 10)
        assert_eq(refresh_hits[0], 2, "Alternating sim/wall timelines must only scan coexist once per timeline, got {}".format(refresh_hits[0]))
    finally:
        timeline_engine.refresh_coexist_state = orig_refresh

    orig_upd_calls = [0]
    def _orig_upd(self, time_slice=True):
        orig_upd_calls[0] += 1
    def _exploding_simulate(until, max_time_ms=None):
        raise RuntimeError("boom_in_sim")
    fake_svc = types.SimpleNamespace(
        game_clock_service=lambda: types.SimpleNamespace(now=lambda: 100, clock_speed=1),
        server_clock_service=lambda: types.SimpleNamespace(now=lambda: 100),
    )
    fake_ts = types.SimpleNamespace(
        sim_timeline=types.SimpleNamespace(heap=[], simulate=_exploding_simulate),
        wall_clock_timeline=types.SimpleNamespace(heap=[], simulate=lambda now: True),
        MAX_TIME_SLICE_MILLISECONDS=33.0,
    )
    timeline_engine._COEXIST_PACING = None
    w_upd = timeline_engine._make_pacing_update(_orig_upd, fake_svc, None)
    boom_raised = False
    try:
        w_upd(fake_ts, time_slice=True)
    except RuntimeError as ex:
        boom_raised = (str(ex) == "boom_in_sim")
    assert_true(boom_raised, "Exception inside sim_timeline.simulate must propagate")
    assert_eq(orig_upd_calls[0], 0, "Exception inside simulate must NEVER re-run orig_update")

    # 19f: FastCache kwMarker 哨兵防投毒 + kwargs 无序规范 + skip_cache_once 无条件清缓存 + del cache_version
    mc19 = types.SimpleNamespace(
        skip_cache=False,
        skip_cache_once=False,
        global_cache_version=1,
        all_cached_functions=weakref.WeakSet(),
    )
    fc_calls = [0]
    def _raw_fc(test, *args, **kwargs):
        fc_calls[0] += 1
        return ("RES", args, tuple(sorted(kwargs.items())), fc_calls[0])
    fc_wrap = nat.make_fast_cached_test(_raw_fc, mc19)
    class _HashableTest19(object):
        def qualifies_for_cache_clear(self):
            return False
    t_obj = _HashableTest19()
    r_pos = fc_wrap(t_obj, "a", 1)
    r_kw1 = fc_wrap(t_obj, a=1, b=2)
    r_kw2 = fc_wrap(t_obj, b=2, a=1)
    assert_true(r_pos != r_kw1, "Positional ('a', 1) must NOT collide with keyword a=1")
    assert_eq(r_kw1, r_kw2, "Reordered kwargs (a=1,b=2) vs (b=2,a=1) must hit same cache entry")
    assert_eq(fc_calls[0], 2)
    # skip_cache_once 即使 qualifies_for_cache_clear()==False 也必须无条件清缓存并置 False
    mc19.skip_cache_once = True
    r_kw3 = fc_wrap(t_obj, a=1, b=2)
    assert_eq(mc19.skip_cache_once, False)
    assert_eq(fc_calls[0], 3, "skip_cache_once must clear cache unconditionally")
    assert_true(r_kw3 != r_kw1)
    # del cache_version 必须抛 AttributeError，绝不抛 SystemError
    del_err = None
    try:
        del fc_wrap.cache_version
    except Exception as ex:
        del_err = type(ex)
    assert_true(del_err is AttributeError, "del cache_version must raise AttributeError, got {}".format(del_err))
    # maxsize 不可哈希键不误驱逐有效项
    f_lim = nat.make_fast_cached(lambda x: x, mc19, 1)
    assert_eq(f_lim("keep"), "keep")
    assert_eq(f_lim(["unhashable"]), ["unhashable"])
    assert_eq(len(f_lim.cache), 1, "Unhashable lookup must not evict valid maxsize=1 entry")

    # 19g: FastDispatch CompoundTestList 收缩安全 + 非 list 无 SystemError + 空组不误短路 + 只读数据描述符 + KeyError
    class FakeTR19(object):
        def __init__(self, r, msg=""):
            self.result = r
            self.msg = msg
        def __bool__(self):
            return bool(self.result)
    FakeTR19.TRUE = FakeTR19(True, "TRUE")
    ctl_run = nat.make_fast_compound_test_list_run(FakeTR19.TRUE, FakeTR19, lambda s, r, *a, **kw: FakeTR19.TRUE)
    # 收缩安全
    shrinking = [["t1", "t2"]]
    def _shrink_res(t):
        shrinking[0].clear()
        return FakeTR19.TRUE
    assert_true(bool(ctl_run(shrinking, _shrink_res)))
    # 非 list 可迭代容器
    class CustomIter19(object):
        def __iter__(self):
            yield ["ok"]
    assert_true(bool(ctl_run(CustomIter19(), lambda t: FakeTR19.TRUE)))
    # 空组语义：[[fail], [], [pass]] 绝不能把 [] 误当成功而提前返回 fail！
    res_empty_mid = ctl_run([["fail"], [], ["pass"]], lambda t: FakeTR19(True, "PASS") if t == "pass" else FakeTR19(False, "FAIL"))
    assert_eq((res_empty_mid.result, res_empty_mid.msg), (True, "PASS"), "[[fail], [], [pass]] must reach third group and return PASS")
    res_empty_end = ctl_run([["fail"], []], lambda t: FakeTR19(False, "FAIL"))
    assert_eq((res_empty_end.result, res_empty_end.msg), (False, "FAIL"), "[[fail], []] must preserve FAIL")
    # 只读数据描述符（FastChainedAttrDescr / FastSimEnumDescr）拒绝赋值
    class FakeRoObj(object):
        val = nat.make_fast_chained_attr_descr("_a", "_b", lambda s: None)
    ro_inst = FakeRoObj()
    ro_err = None
    try:
        ro_inst.val = 123
    except Exception as ex:
        ro_err = type(ex)
    assert_true(ro_err is AttributeError, "FastChainedAttrDescr must reject assignment with AttributeError")
    # FastEnumDictItems 缺 _key_type 抛 KeyError
    ed_items = nat.make_fast_enumdict_items()
    bad_ed = types.SimpleNamespace(_key_maps={}, _key_type=int, _values=[], _enumdict__unset=object())
    ed_err = None
    try:
        ed_items(bad_ed)
    except Exception as ex:
        ed_err = type(ex)
    assert_true(ed_err is KeyError, "FastEnumDictItems missing _key_type must raise KeyError")

    # 19h: FastEvalKernel GrabServing commodity_flags 多态 + defaultdict EventManagerService 快路径
    sat_descr = nat.make_fast_satisfies_active_desire()
    class GrabServingFake(object):
        _commodity_flags = frozenset(("OLD_EMPTY",))
        @property
        def commodity_flags(self):
            return frozenset(("HUNGER_DYNAMIC",))
    fake_aop_gs = types.SimpleNamespace(affordance=GrabServingFake())
    fake_sia = types.SimpleNamespace(
        _formerly_scored_motives=frozenset(),
        _actively_scored_motives=frozenset(("HUNGER_DYNAMIC",)),
    )
    assert_true(sat_descr(fake_sia, fake_aop_gs) is True, "_satisfies_active_desire must honor overridden commodity_flags")

    orig_ev_calls = [0]
    def _orig_ev(self, sim_info, ev_type, custom_keys=(), **kw):
        orig_ev_calls[0] += 1
    ev_descr = nat.make_fast_event_process_test_event(_orig_ev)
    dd_map = collections.defaultdict(set)
    fake_ems = types.SimpleNamespace(_test_event_callback_map=dd_map)
    ev_descr(fake_ems, None, "EV_UNSUBSCRIBED")
    assert_eq(orig_ev_calls[0], 0, "defaultdict(set) with no subscriber must hit O(1) fast path")
    assert_eq(len(dd_map), 0, "Fast path must NOT trigger defaultdict.__missing__ and pollute map")
    dd_map[("EV_SUBSCRIBED", None)].add(object())
    ev_descr(fake_ems, None, "EV_SUBSCRIBED")
    assert_eq(orig_ev_calls[0], 1, "Subscribed event in defaultdict(set) must call orig")

    # 19i: PostureHeuristic NaN 不毒化 AVX2 + 无效 viaMode 校验
    nan = float("nan")
    d_nan = nat.min_euclidean_distance_points(
        array.array("d", [0.0]), array.array("d", [0.0]), array.array("d", [0.0]),
        array.array("d", [nan, 3.0, nan, 10.0, 20.0]),
        array.array("d", [nan, 4.0, nan, 0.0, 0.0]),
        array.array("d", [0.0, 0.0, 0.0, 0.0, 0.0]),
        3.0,
    )
    assert_true(abs(d_nan - 5.0) < 1e-12, "NaN points must NOT poison AVX2 min distance, got {}".format(d_nan))
    vm_err = None
    try:
        nat.compute_posture_heuristics_batch([], {}, set(), 0, 0, 0, 99, 0, 0, 0, 0, 0, 0, 0, None, None, None, 1.0, 3.0)
    except Exception as ex:
        vm_err = type(ex)
    assert_true(vm_err is ValueError, "Invalid viaMode=99 must raise ValueError")

    # 19j: LotSpatialRegistry 高位 64 位无符号 ID + 弱引用自动 GC 驱逐防 ABA + 私有归属豁免
    nat.clear_spatial_registry()
    high_id = (1 << 63) + 123456789
    owned_obj = _DummyObj19(high_id + 999)
    owned_obj.position = types.SimpleNamespace(x=999.0, z=999.0)
    owned_obj.ownership_component = types.SimpleNamespace(get_sim_owner_id=lambda: 42)
    pref_obj = _DummyObj19(high_id)
    pref_obj.position = types.SimpleNamespace(x=888.0, z=888.0)
    bulk_objs = [_DummyObj19(1000 + i) for i in range(10)]
    for idx, o in enumerate(bulk_objs):
        o.position = types.SimpleNamespace(x=float(idx), z=0.0)
    kept_19j, pruned_19j = nat.prune_candidates_direct(bulk_objs + [pref_obj, owned_obj], sim19, {high_id}, 2)
    assert_true(pref_obj in kept_19j, "High uint64 (>=2^63) preferred ID must be exempt")
    assert_true(owned_obj in kept_19j, "Owned furniture (get_sim_owner_id() != 0) must be exempt in C++ SoA")
    assert_eq(pruned_19j, 8)
    # 弱引用自动回收：释放对象引用并 GC 后，活跃槽位自动下降（彻底消灭 ABA）
    del o, kept_19j, bulk_objs, pref_obj, owned_obj
    gc.collect()
    assert_eq(nat.get_spatial_registry_stats()[0], 0, "Weakref GC callback must automatically reclaim all dead SoA slots")

    # 19k: TimelineEngine UTF-8 中文安全截断 + 暂停不洗零 EWMA + 暂停期 VIP 延迟生效 + 3x 脉冲 + Alt-Tab 防误杀
    nat.watchdog_reset()
    long_zh = "中文互动诊断测试" * 40  # 远超 200 字节边界
    nat.watchdog_record_culprit(1, long_zh, long_zh, long_zh, 40, 1234.5)
    _, _, _, _, diag_recs = nat.watchdog_get_diagnostics()
    assert_eq(len(diag_recs), 1)
    assert_true(diag_recs[0][1].startswith("中文互动"), "UTF-8 safe truncation must preserve valid Chinese text without UnicodeDecodeError")

    nat.pacing_reset()
    for _ in range(10):
        nat.pacing_record_tick(40.0, 1, 1)
    ewma_before_pause = nat.pacing_get_stats()[4]
    nat.pacing_compute_budget(0, 50, 33.0)  # 进入暂停
    nat.pacing_notify_player_burst(1500.0)  # 暂停期下发玩家指令
    for _ in range(20):
        nat.pacing_record_tick(0.1, 1, 0)   # 暂停帧绝不能洗零 EWMA
    assert_eq(nat.pacing_get_stats()[4], ewma_before_pause, "Paused frames must NOT decay EWMA toward 0")
    b_resume = nat.pacing_compute_budget(1, 50, 33.0)
    assert_true(b_resume >= 36.0, "Player burst queued during pause must activate on resume, got {}".format(b_resume))
    nat.pacing_reset()
    for _ in range(6):
        nat.pacing_record_tick(30.0, 0, 3)
    assert_eq(nat.pacing_compute_budget(3, 80, 33.0), 52.0, "3x anti-starve pulse must be maxMs(46)+6=52ms")
    # Alt-Tab 单帧 4000ms 尖刺 + 两帧 30ms 不误杀 STALL_MS
    nat.watchdog_reset()
    assert_eq(nat.watchdog_eval_tick(555, 0, 999, 100, 4000.0)[0], 0)
    assert_eq(nat.watchdog_eval_tick(555, 0, 999, 100, 30.0)[0], 0)
    v_alt, _, ms_alt = nat.watchdog_eval_tick(555, 0, 999, 100, 30.0)
    assert_eq(v_alt, 0, "Single 4000ms Alt-Tab spike must be capped to 1000ms and not false-trigger STALL_MS")
    assert_true(ms_alt <= 1061.0)

    # 19l: FastSuperAffordances 识别自定义 is_affordance_available + FastPairMemo 类型区分
    std_avail_impl = nat.make_fast_is_affordance_available(lambda cls, context=None: True)
    class _BaseAff19(object):
        debug = False
        cheat = False
        is_affordance_available = std_avail_impl
    class _CustomAff19(_BaseAff19):
        @classmethod
        def is_affordance_available(cls, context=None):
            return False
    orig_sa19_calls = [0]
    def _orig_sa19(cls, inst, context=None):
        orig_sa19_calls[0] += 1
        yield "FROM_ORIG"
    class _ObjStdSa(object):
        _super_affordances = (_BaseAff19,)
    class _ObjCustSa(object):
        _super_affordances = (_BaseAff19, _CustomAff19)
    fast_sa_descr = nat.make_fast_super_affordances(_orig_sa19, std_avail_impl)
    _ObjStdSa.super_affordances = fast_sa_descr
    _ObjCustSa.super_affordances = fast_sa_descr
    assert_eq(list(_ObjStdSa.super_affordances()), [_BaseAff19])
    assert_eq(orig_sa19_calls[0], 0, "Standard FastIsAffordanceAvail class must hit static cache")
    assert_eq(list(_ObjCustSa.super_affordances()), ["FROM_ORIG"])
    assert_eq(orig_sa19_calls[0], 1, "Custom overridden is_affordance_available must fall back to orig")

    pair_calls = [0]
    class _PairBox(object):
        def __init__(self, v):
            self.v = v
        def __eq__(self, o):
            return getattr(o, "v", None) == self.v
        def __hash__(self):
            return hash(self.v)
        def intersect(self, other):
            pair_calls[0] += 1
            return (type(self).__name__, type(other).__name__)
    class _PairSub(_PairBox):
        pass
    _PairBox.intersect = nat.make_fast_pair_memo(_PairBox.__dict__["intersect"], 64)
    assert_eq(_PairBox(1).intersect(_PairBox(2)), ("_PairBox", "_PairBox"))
    assert_eq(_PairSub(1).intersect(_PairBox(2)), ("_PairSub", "_PairBox"), "FastPairMemo must distinguish subclasses with equal values")
    assert_eq(pair_calls[0], 2)

    # 19m: ini_cache 多文件合并语义 + write() 后即时一致
    ini_cache.clear_ini_cache()
    with tempfile.TemporaryDirectory() as td:
        fa = os.path.join(td, "a.ini")
        fb = os.path.join(td, "b.ini")
        with open(fa, "w", encoding="utf-8") as f:
            f.write("[SecA]\nk1 = v1\n")
        with open(fb, "w", encoding="utf-8") as f:
            f.write("[SecB]\nk2 = v2\n")
        # 预热两个快照
        cp_warm = configparser.ConfigParser()
        cp_warm.read(fb, encoding="utf-8")
        # 顺序合并读取 a.ini 与 b.ini，必须同时保留 SecA 和 SecB！
        cp_merge = configparser.ConfigParser()
        cp_merge.read(fa, encoding="utf-8")
        cp_merge.read(fb, encoding="utf-8")
        assert_true(cp_merge.has_section("SecA") and cp_merge.has_section("SecB"), "Sequential cp.read(a); cp.read(b) must merge both sections")
        # 同毫秒覆写等长内容并调用 write()，立刻重读必须看到新值
        cp_w = configparser.ConfigParser()
        cp_w.read(fa, encoding="utf-8")
        cp_w.set("SecA", "k1", "v9")
        with open(fa, "w", encoding="utf-8") as f:
            cp_w.write(f)
        cp_after = configparser.ConfigParser()
        cp_after.read(fa, encoding="utf-8")
        assert_eq(cp_after.get("SecA", "k1"), "v9", "Read immediately after write() must reflect updated value")

    # 19n: env_score 浅拷贝隔离 + broadcaster 无坐标物体保留 + posture_graph 连续 throw 栈平衡 + npc_lod 同家庭宠物豁免
    orig_res = ({"happy": 1.0}, 0.0, 1.0, ["item1"])
    cloned = env_score_accel._clone_env_score_result(orig_res)
    cloned[0]["happy"] = 999.0
    cloned[3].append("mutated")
    assert_eq(orig_res[0]["happy"], 1.0)
    assert_eq(orig_res[3], ["item1"])

    # broadcaster 无坐标物体 (has_pos=False) 经由 NaN 保守放行不被误裁
    hit_o, hit_b, sk_nan = nat.filter_broadcaster_batch(
        array.array("d", [float("nan"), 100.0]),
        array.array("d", [float("nan"), 100.0]),
        bytearray([1, 1]),
        array.array("d", [0.0]),
        array.array("d", [0.0]),
        array.array("d", [25.0]),
        bytearray([0x01 | 0x04]),
    )
    assert_eq(hit_o, [0], "Object with NaN/missing coordinates must be conservatively retained by AVX2 broadcaster")
    assert_eq(sk_nan, 1)

    # posture_graph _run_gen_with_ctx 连续两次 throw 保持栈严格平衡
    def _double_throw_gen():
        val = "start"
        for i in range(4):
            try:
                yield val
                val = "next_{}".format(i)
            except ValueError as e:
                val = "caught_{}".format(e)
    posture_graph_accel._ACTIVE_PG_CTX.clear()
    wrapped_g = posture_graph_accel._run_gen_with_ctx(_double_throw_gen(), ("right", {}))
    assert_eq(next(wrapped_g), "start")
    assert_eq(wrapped_g.throw(ValueError("e1")), "caught_e1")
    assert_eq(wrapped_g.throw(ValueError("e2")), "caught_e2")
    wrapped_g.close()
    assert_eq(len(posture_graph_accel._ACTIVE_PG_CTX), 0, "_ACTIVE_PG_CTX stack must remain balanced after consecutive throws")

    # npc_lod 同家庭不可选宠物豁免
    fake_ts = types.SimpleNamespace(in_ticks=lambda: 1000)
    active_human = types.SimpleNamespace(is_selectable=True, household_id=777, position=types.SimpleNamespace(x=0.0, z=0.0), level=0)
    family_pet = types.SimpleNamespace(is_selectable=False, household_id=777, position=types.SimpleNamespace(x=80.0, z=0.0), level=0, queue=None)
    new_ts, throttled = npc_lod.compute_lod_timespan(family_pet, active_human, fake_ts, lambda minutes=0: types.SimpleNamespace(in_ticks=lambda: 999999), lambda t: t)
    assert_true(not throttled and new_ts is fake_ts, "Same-household non-selectable pets must NOT be throttled by npc_lod")

    # sim_filter_accel minimum_filter_score=None 容错
    none_score_term = types.SimpleNamespace(minimum_filter_score=None)
    assert_true(sim_filter_accel._is_cheap_hard_gate(none_score_term) is False)

    nat.clear_aop_pipeline_caches()
    nat.clear_spatial_registry()
    timeline_engine.reset_state()
    print("  PASS Test 19: v1.0.1 Static Audit Full Regression Suite (14 groups / all P0+P1+P2 fixes verified).")


# =====================================================================
# Stage 4: 三方 A/B/C 性能微基准压测 (EA vs L1.5 Python vs L2 C++23 AVX2)
# =====================================================================
def stage4_benchmarks():
    print("[Stage 4] Running Python 3.7 A/B/C Benchmarks (EA vs L1.5 Py vs L2 C++23 AVX2)...")
    from simturbo_l1 import cache_accel, ini_cache
    from simturbo_l1.autonomy_pruner import prune_candidates
    from simturbo_l1.broadcaster_accel import fast_broadcaster_update
    from simturbo_l1.config import CONFIG

    # --- Bench A: configparser.read x 1,500 (典型 15 秒高频读盘负载) ---
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "bench.ini")
        with open(p, "w", encoding="utf-8") as f:
            for s in range(12):
                f.write("[Section_{}]\n".format(s))
                for k in range(15):
                    f.write("option_{} = value_{}\n".format(k, k))

        cp_raw = configparser.ConfigParser()
        CONFIG.ini_cache = False
        t0 = time.perf_counter()
        for _ in range(1500):
            cp_raw.read(p)
        t_ini_ea = (time.perf_counter() - t0) * 1000.0

        CONFIG.enabled = True
        CONFIG.ini_cache = True
        ini_cache.clear_ini_cache()
        cp_fast = configparser.ConfigParser()
        t0 = time.perf_counter()
        for _ in range(1500):
            cp_fast.read(p)
        t_ini_l15 = (time.perf_counter() - t0) * 1000.0

    # --- Bench B: @cached_test 60,000 次 (EA vs L1.5 Py vs L2 C++23 tp_call) ---
    mock_caches = types.SimpleNamespace(
        skip_cache=False, skip_cache_once=False, global_cache_version=1, all_cached_functions=weakref.WeakSet()
    )

    def ea_cached_test(fn):
        @functools.wraps(fn)
        def wrapper(test, **kwargs):
            cache = wrapper.cache
            if mock_caches.global_cache_version != wrapper.cache_version:
                if test.qualifies_for_cache_clear():
                    cache.clear()
                    wrapper.cache_version = mock_caches.global_cache_version
            key = (test, frozenset(kwargs.items()))
            try:
                res = cache[key]
            except KeyError:
                res = cache[key] = fn(test, **kwargs)
            return res
        wrapper.cache = {}
        wrapper.cache_version = mock_caches.global_cache_version
        return wrapper

    class BenchTest(object):
        def qualifies_for_cache_clear(self): return True

    def raw_test(test, actor=None, target=None): return True

    ea_w = ea_cached_test(raw_test)
    py_w = cache_accel._make_fast_cached_test_wrapper(raw_test, mock_caches, prefer_native=False)
    l2_w = cache_accel._make_fast_cached_test_wrapper(raw_test, mock_caches, prefer_native=True)
    bt = BenchTest()

    N = 60000
    t0 = time.perf_counter()
    for i in range(N):
        if (i & 7) == 0: mock_caches.global_cache_version += 1
        ea_w(bt, actor=i & 3, target=i & 1)
    t_cache_ea = (time.perf_counter() - t0) * 1000.0

    t0 = time.perf_counter()
    for i in range(N):
        if (i & 7) == 0: mock_caches.global_cache_version += 1
        py_w(bt, actor=i & 3, target=i & 1)
    t_cache_py = (time.perf_counter() - t0) * 1000.0

    t0 = time.perf_counter()
    for i in range(N):
        if (i & 7) == 0: mock_caches.global_cache_version += 1
        l2_w(bt, actor=i & 3, target=i & 1)
    t_cache_l2 = (time.perf_counter() - t0) * 1000.0

    # --- Bench C: BroadcasterService._update (1,500 物体 + 25 Sim x 30 广播源 x 20 帧) ---
    class BPoly(object):
        def __init__(self, x, z, r): self._c = MockVec3(x, 0, z); self._r = r
        def centroid(self): return self._c
        def radius(self): return self._r

    class BCons(object):
        def __init__(self, x, z, r):
            self.valid = True; self.geometry = types.SimpleNamespace(polygon=BPoly(x, z, r))
            self._x = x; self._z = z; self._r2 = r * r

    class BBC(object):
        def __init__(self, x, z, r, sim_only=True):
            self.allow_sims = sim_only
            self.allow_objects = types.SimpleNamespace(is_affecting_objects=lambda: (not sim_only, None))
            self._c = BCons(x, z, r)
        def get_constraint(self): return self._c
        def can_affect(self, obj): return self.allow_sims if obj.is_sim else (not self.allow_sims)
        def apply_broadcaster_effect(self, obj): pass
        def on_processed(self): pass

    class BSvc(object):
        def __init__(self):
            self._objs = [MockObj(i, 1, (i % 50) * 2.0, (i // 50) * 2.0) for i in range(1500)]
            self._objs += [MockSim(10000 + i, i * 3.0, (i % 5) * 10.0) for i in range(25)]
            self._bcs = [BBC((i % 6) * 14.0, (i // 6) * 14.0, 5.0, sim_only=(i % 2 == 0)) for i in range(30)]
            self._object_cache = set(self._objs)
        def _activate_pending_broadcasters(self): pass
        def get_broadcasters_gen(self): return iter(self._bcs)
        def _get_all_objects_gen(self): return list(self._objs)
        def _is_location_affected(self, c, t, rs):
            dx = t.translation.x - c._x; dz = t.translation.z - c._z
            return (dx * dx + dz * dz) <= c._r2
        def _on_update_callbacks(self): pass
        def orig_update(self):
            try:
                self._activate_pending_broadcasters()
                cur = set(self.get_broadcasters_gen())
                for obj in self._get_all_objects_gen():
                    ot = None; aff = False
                    for bc in cur:
                        if bc.can_affect(obj):
                            c = bc.get_constraint()
                            if not c.valid: continue
                            if ot is None: ot = obj.transform if obj.parent is None else obj.parent.transform
                            if self._is_location_affected(c, ot, obj.routing_surface):
                                bc.apply_broadcaster_effect(obj)
                                if not obj.valid_for_distribution: aff = False; break
                                aff = True
                    if not aff and self._object_cache is not None: self._object_cache.discard(obj)
                for bc in cur: bc.on_processed()
            finally:
                self._on_update_callbacks()

    svc_ea, svc_py, svc_l2 = BSvc(), BSvc(), BSvc()
    t0 = time.perf_counter()
    for _ in range(20): svc_ea.orig_update()
    t_bc_ea = (time.perf_counter() - t0) * 1000.0

    t0 = time.perf_counter()
    for _ in range(20): fast_broadcaster_update(svc_py, use_native=False)
    t_bc_py = (time.perf_counter() - t0) * 1000.0

    t0 = time.perf_counter()
    for _ in range(20): fast_broadcaster_update(svc_l2, use_native=True)
    t_bc_l2 = (time.perf_counter() - t0) * 1000.0

    # --- Bench D: AutonomyPruner 500 物体 x 50 次 (L1.5 Py vs L2 旧封送 vs L2 常驻 SoA 零封送) ---
    from simturbo_l1.autonomy_pruner import clear_spatial_registry
    sim_b = MockSim(1, 0, 0, selectable=False)
    big_cands = [MockObj(i, 100 + (i % 20), float(i % 40), float(i // 40)) for i in range(500)]
    t0 = time.perf_counter()
    for _ in range(50): prune_candidates(sim_b, big_cands, 3, use_native=False)
    t_pr_py = (time.perf_counter() - t0) * 1000.0

    t0 = time.perf_counter()
    for _ in range(50): prune_candidates(sim_b, big_cands, 3, use_native=True, use_direct_soa=False)
    t_pr_arr = (time.perf_counter() - t0) * 1000.0

    # 包含第 1 次冷建表 + 49 次热命中（真实地段自主脉冲负载）
    clear_spatial_registry()
    t0 = time.perf_counter()
    prune_candidates(sim_b, big_cands, 3, use_native=True, use_direct_soa=True)
    t_pr_soa_cold1 = (time.perf_counter() - t0) * 1000.0
    for _ in range(49): prune_candidates(sim_b, big_cands, 3, use_native=True, use_direct_soa=True)
    t_pr_soa = (time.perf_counter() - t0) * 1000.0

    # 纯热命中 50 次（地段稳态）
    t0 = time.perf_counter()
    for _ in range(50): prune_candidates(sim_b, big_cands, 3, use_native=True, use_direct_soa=True)
    t_pr_soa_hot = (time.perf_counter() - t0) * 1000.0
    clear_spatial_registry()

    # 3,500 物体大高中压力对比（触发多次 FlatPtrSlotMap Rehash 与大表扩容）
    huge_cands = [MockObj(i, 100 + (i % 60), float(i % 80), float(i // 80)) for i in range(3500)]
    t0 = time.perf_counter()
    for _ in range(20): prune_candidates(sim_b, huge_cands, 3, use_native=False)
    t_huge_py = (time.perf_counter() - t0) * 1000.0

    clear_spatial_registry()
    t0 = time.perf_counter()
    prune_candidates(sim_b, huge_cands, 3, use_native=True, use_direct_soa=True)
    t_huge_cold1 = (time.perf_counter() - t0) * 1000.0
    for _ in range(19): prune_candidates(sim_b, huge_cands, 3, use_native=True, use_direct_soa=True)
    t_huge_soa = (time.perf_counter() - t0) * 1000.0
    clear_spatial_registry()

    # --- Bench F: PostureGraph A* 启发初始化 1,000 sources x 1,000 destinations (还原科珀代尔高中 23 秒真凶) ---
    from simturbo_l1 import posture_graph_accel
    import collections

    _BenchMob = collections.namedtuple("_BenchMob", ("graph_node", "prev"))

    class _BPGLoc(object):
        __slots__ = ("transform", "routing_surface")
        def __init__(self, x, z, lvl):
            self.transform = MockTransform(x, lvl * 3.0, z)
            self.routing_surface = types.SimpleNamespace(secondary_id=lvl, type=0)

    class _BPGTgt(object):
        __slots__ = ("routing_location", "routing_surface", "_locs", "_pairs", "is_sim", "parent")
        def __init__(self, x, z, lvl):
            self.routing_location = _BPGLoc(x, z, lvl)
            self.routing_surface = self.routing_location.routing_surface
            self._locs = (self.routing_location,)
            self._pairs = [(self.routing_location.transform.translation, self.routing_surface)]
            self.is_sim = False
            self.parent = None
        def get_locations_for_posture(self, gn):
            return self._locs
        def get_position_and_routing_surface_for_posture(self, gn):
            return self._pairs

    class _BPGSpec(object):
        __slots__ = ("body_target", "body", "surface_target", "body_posture")
        def __init__(self, tgt):
            self.body_target = tgt
            self.body = types.SimpleNamespace(target=tgt)
            self.surface_target = None
            self.body_posture = types.SimpleNamespace(mobile=False)

    class _BPGService(object):
        def _get_destination_locations_for_estimate(self, tgt, gn):
            return tgt.get_position_and_routing_surface_for_posture(gn)

    class _BBarebones(dict):
        def __init__(self, fn):
            self.uncached_function = fn
        def __missing__(self, k):
            v = self.uncached_function(k)
            self[k] = v
            return v
        __call__ = dict.__getitem__

    pg_sim = _BPGTgt(0.0, 0.0, 0)
    pg_sim.is_sim = True
    pg_root = _BPGSpec(None)
    pg_specs = [_BPGSpec(_BPGTgt(float(i % 50), float(i // 50), i % 3)) for i in range(1000)]
    pg_sources = {s: 1.0 for s in pg_specs}
    pg_svc = _BPGService()
    pg_inter = types.SimpleNamespace(sim=pg_sim, target=None, carry_target=None, is_put_in_inventory=False)

    def _make_bench_ea_h():
        self = pg_svc
        sim = pg_sim
        sim_location = pg_sim.routing_location
        interaction = pg_inter
        destinations = pg_specs
        distance_estimator = None
        path_left = [pg_root]
        constraint = []
        sim_routing_context = None

        def heuristic_fn_right(node):
            if node.body.target is interaction.sim:
                return 1.0
            locs = node.body_target.get_locations_for_posture(node)
            sl = sim_location.transform.translation
            tl = locs[0].transform.translation
            bd = ((tl.x - sl.x) ** 2 + (tl.z - sl.z) ** 2) ** 0.5
            # 仅模拟 EA 的纯 Python O(M) 重建 destination_locations 循环（尚未计入 EA 16,271 次 C++ navmesh 寻路耗时！）
            dest_locs = []
            for d in destinations:
                if d.body_target is not None:
                    dest_locs += self._get_destination_locations_for_estimate(d.body_target, node)
            if node != path_left[-1]:
                bd += 1.0
            return bd

        return _BBarebones(heuristic_fn_right)

    # 1 次 1000x1000 EA 纯 Python O(N*M) 初始化
    ea_bench_h = _make_bench_ea_h()
    t0 = time.perf_counter()
    _ = [ea_bench_h(s) for s in pg_sources]
    t_pg_ea = (time.perf_counter() - t0) * 1000.0

    # 20 次取平均：L1.5 纯 Python vs L2.2 C++23 AVX2
    t0 = time.perf_counter()
    for _ in range(20):
        fh_py = posture_graph_accel.make_accelerated_heuristic(
            pg_sources, ea_bench_h, mobile_node_type=_BenchMob, cost_standard=1.0, use_native=False
        )
        _ = [fh_py(s) for s in pg_sources]
    t_pg_py = (time.perf_counter() - t0) * 1000.0 / 20.0

    t0 = time.perf_counter()
    for _ in range(20):
        fh_cpp = posture_graph_accel.make_accelerated_heuristic(
            pg_sources, ea_bench_h, mobile_node_type=_BenchMob, cost_standard=1.0, use_native=True
        )
        _ = [fh_cpp(s) for s in pg_sources]
    t_pg_cpp = (time.perf_counter() - t0) * 1000.0 / 20.0

    # --- Bench G: CallableTestList.__call__ x 100,000 (EA all(self[:]) vs L2.3 C++23 FastDispatch) ---
    from simturbo_l1 import hotpath_accel
    from simturbo_l1.native_bridge import get_native
    nat = get_native()

    class _BenchCTL(list):
        __slots__ = ()
        def __call__(self, *args, **kwargs):
            return all(fn(*args, **kwargs) for fn in self[:])

    _v1 = lambda a, b, original_body_target=None: True
    _v2 = lambda a, b, original_body_target=None: True
    b_ctl = _BenchCTL([_v1, _v2])
    t0 = time.perf_counter()
    for _ in range(100000):
        b_ctl(1, 2, original_body_target=None)
    t_ctl_ea = (time.perf_counter() - t0) * 1000.0

    _BenchCTL.__call__ = nat.make_fast_callable_test_list_call()
    t0 = time.perf_counter()
    for _ in range(100000):
        b_ctl(1, 2, original_body_target=None)
    t_ctl_l2 = (time.perf_counter() - t0) * 1000.0

    # --- Bench H: Posture.is_valid_target x 100,000 (EA DoubleObjectResolver + 512 thrash vs L2.3 fast path) ---
    class _BDoubleRes(object):
        __slots__ = ("sim", "target")
        def __init__(self, s, t): self.sim = s; self.target = t
    class _BPostureEA(object):
        global_validator = None
        @classmethod
        def is_valid_target(cls, sim, target):
            if sim is target: return False
            resolver = _BDoubleRes(sim, target)
            if cls.global_validator is not None:
                if not cls.global_validator(resolver): return False
            if target is not None and target.is_sim and target.is_hidden(): return False
            return True
    class _BPostureL2(object):
        global_validator = None
    _BPostureL2.is_valid_target = hotpath_accel._make_fast_is_valid_target(mock_caches, _BDoubleRes)

    b_sim = MockSim(1, 0, 0)
    b_obj = MockObj(2, 10, 0, 0)
    t0 = time.perf_counter()
    for _ in range(100000):
        _BPostureEA.is_valid_target(b_sim, b_obj)
    t_ivt_ea = (time.perf_counter() - t0) * 1000.0

    t0 = time.perf_counter()
    for _ in range(100000):
        _BPostureL2.is_valid_target(b_sim, b_obj)
    t_ivt_l2 = (time.perf_counter() - t0) * 1000.0

    # --- Bench I: enumdict.items() x 100,000 (EA Python gen vs L2.3 C++23 FastEnumDictItems) ---
    import enum as _enum
    class _BEnum(_enum.IntEnum):
        E0 = 0; E1 = 1; E2 = 2; E3 = 3; E4 = 4; E5 = 5; E6 = 6; E7 = 7; E8 = 8; E9 = 9
    _BUNSET = object()
    class _BEnumDict(object):
        __slots__ = ("_key_type", "_values")
        _enumdict__unset = _BUNSET
        _key_maps = {_BEnum: {k: i for i, k in enumerate(_BEnum)}}
        def __init__(self):
            self._key_type = _BEnum
            self._values = [_BUNSET] * len(_BEnum)
            self._values[2] = "val2"
            self._values[7] = "val7"
        def items(self):
            for k, i in self._key_maps[self._key_type].items():
                v = self._values[i]
                if v is not _BUNSET:
                    yield k, v

    b_ed = _BEnumDict()
    t0 = time.perf_counter()
    for _ in range(100000):
        for _k, _v in b_ed.items():
            pass
    t_ed_ea = (time.perf_counter() - t0) * 1000.0

    _BEnumDict.items = nat.make_fast_enumdict_items()
    t0 = time.perf_counter()
    for _ in range(100000):
        for _k, _v in b_ed.items():
            pass
    t_ed_l2 = (time.perf_counter() - t0) * 1000.0

    # --- Bench J: ReservationMixin.may_reserve x 50,000 (EA Handler+WeakSet vs L2.3 O(1) empty fastpath) ---
    _BRES_T = object()
    class _BHandler(object):
        __slots__ = ("_sim", "_target", "_reservation_interaction")
        def __init__(self, s, t): self._sim = s; self._target = t; self._reservation_interaction = None
        def may_reserve_internal(self):
            for _ in tuple(self._target._reservation_handlers):
                pass
            return _BRES_T
    class _BChairEA(object):
        def __init__(self): self._reservation_handlers = weakref.WeakSet()
        def may_reserve(self, sim):
            return _BHandler(sim, self).may_reserve_internal()
    class _BChairL2(object):
        def __init__(self): self._reservation_handlers = ()
        def may_reserve(self, sim):
            if not self._reservation_handlers:
                return _BRES_T
            return _BHandler(sim, self).may_reserve_internal()

    bc_ea = _BChairEA()
    bc_l2 = _BChairL2()
    t0 = time.perf_counter()
    for _ in range(50000):
        bc_ea.may_reserve(b_sim)
    t_res_ea = (time.perf_counter() - t0) * 1000.0

    t0 = time.perf_counter()
    for _ in range(50000):
        bc_l2.may_reserve(b_sim)
    t_res_l2 = (time.perf_counter() - t0) * 1000.0

    # --- Bench K: Sim.species + Sim.age + SimInfo.age + Sim.sim_info x 200,000 (EA 4-5层描述符+enum.__call__ vs L2.4 C++23 直通+O(1) LUT) ---
    class _BAge(_enum.IntEnum):
        BABY = 1; TODDLER = 2; CHILD = 4; TEEN = 8; YOUNGADULT = 16; ADULT = 32; ELDER = 64; INFANT = 128
    class _BField(object):
        def __init__(self, g): self._get = g
        def __get__(self, inst, owner=None, for_create=False):
            return self if inst is None else self._get(inst)
    class _BSI(object):
        age = _BField(lambda self: _BAge(self._base.age))
        species = _BField(lambda self: self._species)
        def __init__(self):
            self._base = types.SimpleNamespace(age=8)
            self._species = 1
    class _BSimMix(object):
        @property
        def species(self): return self.sim_info.species
        @property
        def age(self): return self.sim_info.age
    class _BSim(_BSimMix):
        def __init__(self, si): self._sim_info = si
        @property
        def sim_info(self): return self._sim_info

    bsi = _BSI()
    bsim = _BSim(bsi)
    t0 = time.perf_counter()
    for _ in range(200000):
        _ = bsim.sim_info
        _ = bsim.species
        _ = bsim.age
        _ = bsi.age
    t_descr_ea = (time.perf_counter() - t0) * 1000.0

    _BSim.sim_info = nat.make_fast_attr_property("_sim_info", _BSim.__dict__["sim_info"].fget, None)
    _BSimMix.species = nat.make_fast_chained_attr_descr("_sim_info", "_species", _BSimMix.__dict__["species"].fget)
    _BSimMix.age = nat.make_fast_sim_enum_descr("_sim_info", "_base", "age", _BAge, _BSimMix.__dict__["age"].fget)
    _BSI.age._get = nat.make_fast_base_enum_getter(_BAge, "_base", "age", _BSI.__dict__["age"]._get)
    t0 = time.perf_counter()
    for _ in range(200000):
        _ = bsim.sim_info
        _ = bsim.species
        _ = bsim.age
        _ = bsi.age
    t_descr_l2 = (time.perf_counter() - t0) * 1000.0

    # --- Bench L: CompoundTestList.run_tests x 200,000 (EA Python + TestResult.__bool__ vs L2.4 C++23 短路引擎) ---
    class _BTR(object):
        def __init__(self, r): self.result = r; self.tooltip = None
        def __bool__(self): return bool(self.result)
    _BTR.TRUE = _BTR(True)
    _BTR.FALSE = _BTR(False)
    class _BCTLRun(list):
        def run_tests(self, resolver, skip_safe_tests=False, search_for_tooltip=False):
            result = _BTR.TRUE
            for tg in self:
                for t in tg:
                    if skip_safe_tests and t.safe_to_skip:
                        result = _BTR.TRUE
                        continue
                    result = resolver(t)
                    if not result:
                        break
                if result:
                    break
            return result

    _bt_t = types.SimpleNamespace(r=_BTR.TRUE, safe_to_skip=False)
    _bt_f = types.SimpleNamespace(r=_BTR.FALSE, safe_to_skip=False)
    _bres = lambda t: t.r
    bctl_run = _BCTLRun([[_bt_t, _bt_f], [_bt_t, _bt_t]])
    t0 = time.perf_counter()
    for _ in range(200000):
        bctl_run.run_tests(_bres)
    t_ctr_ea = (time.perf_counter() - t0) * 1000.0

    _BCTLRun.run_tests = nat.make_fast_compound_test_list_run(_BTR.TRUE, _BTR, _BCTLRun.__dict__["run_tests"])
    t0 = time.perf_counter()
    for _ in range(200000):
        bctl_run.run_tests(_bres)
    t_ctr_l2 = (time.perf_counter() - t0) * 1000.0

    # --- Bench M: algos.shortest_path_gen (120-node grid mesh x 400 searches: EA Python heapq vs L3.0 C++23 FastShortestPathIter) ---
    _algos = _load_algos_or_reference()
    grid_w, grid_h = 12, 10
    grid_adj = {}
    for gx in range(grid_w):
        for gy in range(grid_h):
            nid = gx * grid_h + gy
            nbrs = []
            if gx + 1 < grid_w: nbrs.append((gx + 1) * grid_h + gy)
            if gy + 1 < grid_h: nbrs.append(gx * grid_h + (gy + 1))
            if gx > 0: nbrs.append((gx - 1) * grid_h + gy)
            if gy > 0: nbrs.append(gx * grid_h + (gy - 1))
            grid_adj[nid] = tuple(nbrs)
    goal_id = (grid_w - 1) * grid_h + (grid_h - 1)
    h_grid = {gx * grid_h + gy: float((grid_w - 1 - gx) + (grid_h - 1 - gy)) for gx in range(grid_w) for gy in range(grid_h)}
    _is_goal = lambda n: n == goal_id
    _get_nbr = grid_adj.__getitem__
    _h_get = h_grid.__getitem__
    _src_g = {0: 0.0}

    t0 = time.perf_counter()
    for _ in range(400):
        next(_algos.shortest_path_gen(_src_g, _is_goal, _get_nbr, None, _h_get, 5000))
    t_graph_ea = (time.perf_counter() - t0) * 1000.0

    t0 = time.perf_counter()
    for _ in range(400):
        next(nat.fast_shortest_path_gen(_src_g, _is_goal, _get_nbr, None, _h_get, 5000, _algos.Path))
    t_graph_l3 = (time.perf_counter() - t0) * 1000.0

    # --- Bench N: Resolver.__call__ + DoubleObjectResolver + TestSetInstance.__new__ x 150,000 ---
    class _BPT(_enum.IntEnum):
        Actor = 1; Object = 2; TargetSim = 3; Listeners = 4; Lot = 100
    _BRP = object(); _BFE = object()
    _BSINGLE = frozenset({_BPT.Actor, _BPT.Object, _BPT.TargetSim})
    _BSRC = frozenset({_BPT.Actor}); _BTGT = frozenset({_BPT.Object, _BPT.TargetSim, _BPT.Listeners})
    _BSH = frozenset({_BPT.Lot})
    _bmod = {"test_profile": None}

    def _b_shared_ea(pt):
        if pt == _BPT.Lot: return ("LOT",)
        for _k in (101, 102, 103, 104, 105, 106, 107, 108, 109, 110, 111, 112, 113, 114, 115, 116):
            if pt == _k: return None
        return None

    class _BResEA(object):
        def __init__(self, s, t):
            self._source_obj = s; self._target_obj = t
            self.skip_safe_tests = False; self.search_for_tooltip = False
        def _get_participants_base(self, pt, **kw):
            if pt == _BRP: return self
            return _b_shared_ea(pt)
        def get_participants(self, pt, **kw):
            r = self._get_participants_base(pt, **kw)
            if r is not None: return r
            if pt == _BPT.Actor:
                return (self._source_obj.sim_info,) if self._source_obj.is_sim else (self._source_obj,)
            if pt == _BPT.Object or pt == _BPT.TargetSim or pt == _BPT.Listeners:
                return (self._target_obj.sim_info,) if self._target_obj.is_sim else (self._target_obj,)
            return ()
        def __call__(self, test):
            ra = {}
            for ek, pt in test.expected_kwargs:
                v = self.get_participants(pt, event_key=ek)
                ra[ek] = (v[0] if v else None) if pt in _BSINGLE else v
            return test(**ra)

    class _BTestObj(object):
        expected_kwargs = (("actor", _BPT.Actor), ("obj", _BPT.Object))
        def __call__(self, actor=None, obj=None): return _BTR.TRUE

    _b_s = types.SimpleNamespace(is_sim=True, sim_info="SI")
    _b_t = types.SimpleNamespace(is_sim=False)
    _br_ea = _BResEA(_b_s, _b_t)
    _btest = _BTestObj()
    t0 = time.perf_counter()
    for _ in range(150000):
        _br_ea(_btest)
    t_res_call_ea = (time.perf_counter() - t0) * 1000.0

    _BResEA._get_participants_base = nat.make_fast_shared_participants(_BRP, _BSH, _b_shared_ea, 0)
    _BResEA.get_participants = nat.make_fast_double_obj_get_participants(_BRP, _BFE, _BSRC, _BTGT, _BResEA.__dict__["get_participants"])
    _BResEA.__call__ = nat.make_fast_resolver_call(_bmod, _BSINGLE, _BResEA.__dict__["__call__"], _BResEA, _BRP, _BFE, _BSRC, _BTGT)
    t0 = time.perf_counter()
    for _ in range(150000):
        _br_ea(_btest)
    t_res_call_l3 = (time.perf_counter() - t0) * 1000.0

    # --- Bench O: LinearCurve.get x 300,000 (EA Python loop vs L3.0 C++23 pure-double) ---
    class _BLC(object):
        def __init__(self, pts): self.points = pts
        def get(self, val):
            p_max = len(self.points) - 1
            if val <= self.points[0][0]: return self.points[0][1]
            if val >= self.points[p_max][0]: return self.points[p_max][1]
            i = p_max - 1
            while i > 0 and val < self.points[i][0]:
                i -= 1
            p1, p2 = self.points[i], self.points[i + 1]
            return (p2[1] - p1[1]) * ((val - p1[0]) / (p2[0] - p1[0])) + p1[1]

    _blc = _BLC([(-100.0, 10.0), (-60.0, 5.0), (-20.0, 2.0), (20.0, 0.5), (100.0, 0.0)])
    t0 = time.perf_counter()
    for _ in range(300000):
        _blc.get(-35.0)
    t_lc_ea = (time.perf_counter() - t0) * 1000.0

    _BLC.get = nat.make_fast_linear_curve_get(_BLC.__dict__["get"])
    t0 = time.perf_counter()
    for _ in range(300000):
        _blc.get(-35.0)
    t_lc_l3 = (time.perf_counter() - t0) * 1000.0

    # --- Bench P: has_build_buy_tag + is_affordance_available + commodity_flags + _satisfies_active_desire + _process_test_event x 200,000 ---
    _bfs = frozenset({1, 2, 3, 4})
    class _BHotPack(object):
        _commodity_flags = _bfs
        debug = False; cheat = False
        build_buy_tags = frozenset({10, 20, 30, 40, 50})
        _formerly_scored_motives = frozenset({99})
        _actively_scored_motives = frozenset({3, 7})
        _test_event_callback_map = {}
        @property
        def commodity_flags(self): return frozenset(self._commodity_flags)
        @classmethod
        def is_affordance_available(cls, context=None):
            sh = context.shift_held if context is not None else False
            if sh: return False
            return (not cls.debug) and (not cls.cheat)
        def has_build_buy_tag(self, *tags): return bool(set(tags) & set(self.build_buy_tags))
        def _satisfies_active_desire(self, aop):
            cf = aop.affordance.commodity_flags
            if cf & self._formerly_scored_motives: return False
            if not self._actively_scored_motives: return True
            return bool(cf & self._actively_scored_motives)
        def _process_test_event(self, sim_info, ev_type, custom_keys=()):
            oh = set()
            hs = self._test_event_callback_map.get((ev_type, None))
            if hs: oh.update(hs)
            if not oh: return None

    _bhp = _BHotPack()
    _baop = types.SimpleNamespace(affordance=_bhp)
    _bctx = types.SimpleNamespace(shift_held=False)
    t0 = time.perf_counter()
    for _ in range(200000):
        _bhp.has_build_buy_tag(88, 30)
        _BHotPack.is_affordance_available(_bctx)
        _bhp._satisfies_active_desire(_baop)
        _bhp._process_test_event(None, 42)
    t_pack_ea = (time.perf_counter() - t0) * 1000.0

    _BHotPack.commodity_flags = nat.make_fast_frozenset_classprop("_commodity_flags")
    _BHotPack.is_affordance_available = nat.make_fast_is_affordance_available(_BHotPack.__dict__["is_affordance_available"].__func__)
    _BHotPack.has_build_buy_tag = nat.make_fast_has_build_buy_tag()
    _BHotPack._satisfies_active_desire = nat.make_fast_satisfies_active_desire()
    _BHotPack._process_test_event = nat.make_fast_event_process_test_event(_BHotPack.__dict__["_process_test_event"])
    t0 = time.perf_counter()
    for _ in range(200000):
        _bhp.has_build_buy_tag(88, 30)
        _BHotPack.is_affordance_available(_bctx)
        _bhp._satisfies_active_desire(_baop)
        _bhp._process_test_event(None, 42)
    t_pack_l3 = (time.perf_counter() - t0) * 1000.0

    # --- Bench Q: [4.0] SuperInteraction.potential_interactions + AOP 构造 x150k ---
    import weakref as _wr
    def _b_fast_ref(self, callback=None):
        return _wr.ref(self) if callback is None else _wr.ref(self, callback)

    class _BTarget(object):
        ref = _b_fast_ref

    class _BAop(object):
        _seq = 0
        def __init__(self, affordance, target, sa, si, liabilities=None, skip_safe_tests=False, skip_test_on_execute=False, **kwargs):
            _BAop._seq = (_BAop._seq % 65535) + 1
            self.affordance = affordance
            self.super_affordance = sa
            self.aop_id = _BAop._seq
            self._constraint_cache = None
            self.super_interaction = si
            self._target = target.ref() if target is not None else None
            self.content_score = None
            self.autonomy_selection_time = 0
            self.lifetime_in_steps = 1
            self._liabilities = liabilities
            self.skip_safe_tests = skip_safe_tests
            self.skip_test_on_execute = skip_test_on_execute
            self.show_posture_incompatible_icon = False
            self._kwargs = kwargs

    class _BSI(object):
        rallyable = False
        only_available_as_rally = False
        allow_forward_from_inventory = False
        @classmethod
        def generate_aop(cls, target, context, **kwargs):
            return _BAop(cls, target, cls, None, **kwargs)
        @classmethod
        def potential_interactions(cls, target, context, **kwargs):
            if cls.only_available_as_rally:
                return
            yield cls.generate_aop(target, context, **kwargs)

    _btgt = _BTarget()
    _bctx_auto = types.SimpleNamespace(sim=object(), source=1)
    t0 = time.perf_counter()
    for _ in range(150000):
        for _a in _BSI.potential_interactions(_btgt, _bctx_auto):
            pass
    t_pot_ea = (time.perf_counter() - t0) * 1000.0

    _BSI.potential_interactions = nat.make_fast_potential_interactions(
        _BAop, 1, _BSI.__dict__["potential_interactions"].__func__, _BSI.__dict__["generate_aop"].__func__, _b_fast_ref
    )
    t0 = time.perf_counter()
    for _ in range(150000):
        for _a in _BSI.potential_interactions(_btgt, _bctx_auto):
            pass
    t_pot_v4 = (time.perf_counter() - t0) * 1000.0

    # --- Bench R: [4.0] ScriptObject.super_affordances (20 static affordances) x60k ---
    import itertools as _it
    _b_sas = tuple(types.SimpleNamespace(debug=(i % 7 == 0), cheat=(i % 11 == 0)) for i in range(20))
    for _s in _b_sas:
        _s.is_affordance_available = (lambda s: (lambda context=None: (not s.debug) and (not s.cheat)))(_s)

    class _BSO(object):
        _super_affordances = _b_sas
        def component_super_affordances_gen(self, context=None):
            return ()
        def _potential_behavior_affordances_gen(self, context):
            return ()
        @classmethod
        def _ea_sa(cls, inst, context=None):
            ioc = inst if inst is not None else cls
            comp = inst.component_super_affordances_gen(context=context) if inst is not None else ()
            for sa in _it.chain(ioc._super_affordances, comp):
                if sa.is_affordance_available(context=context):
                    yield sa
            if inst is not None:
                for af in inst._potential_behavior_affordances_gen(context):
                    yield af

    _bso = _BSO()
    _bctx_sa = types.SimpleNamespace(shift_held=False)
    t0 = time.perf_counter()
    for _ in range(60000):
        for _sa in _BSO._ea_sa(_bso, _bctx_sa):
            pass
    t_sa_ea = (time.perf_counter() - t0) * 1000.0

    _BSO.super_affordances = nat.make_fast_super_affordances(_BSO.__dict__["_ea_sa"].__func__)
    t0 = time.perf_counter()
    for _ in range(60000):
        for _sa in _bso.super_affordances(_bctx_sa):
            pass
    t_sa_v4 = (time.perf_counter() - t0) * 1000.0

    # --- Bench S: [4.0] PostureManifestEntry.intersect 记忆化 x150k ---
    class _BPME(tuple):
        def intersect(self, other):
            out = []
            for a, b in zip(self, other):
                if a == "*" or a == b:
                    out.append(b)
                elif b == "*":
                    out.append(a)
                else:
                    return None
            return _BPME(out)

    _bp_list = [_BPME(("stand", "*", "none", "none", i % 6, "*", "*")) for i in range(12)]
    _bp_other = _BPME(("*", "chair", "none", "*", "*", "*", "*"))
    t0 = time.perf_counter()
    for i in range(150000):
        _bp_list[i % 12].intersect(_bp_other)
    t_pme_ea = (time.perf_counter() - t0) * 1000.0

    _BPME.intersect = nat.make_fast_pair_memo(_BPME.__dict__["intersect"], 8192)
    t0 = time.perf_counter()
    for i in range(150000):
        _bp_list[i % 12].intersect(_bp_other)
    t_pme_v4 = (time.perf_counter() - t0) * 1000.0
    nat.clear_aop_pipeline_caches()

    print("  [Bench A] configparser.read x1500: EA={:.1f}ms -> L1.5={:.1f}ms ({:.1f}x faster)".format(
        t_ini_ea, t_ini_l15, t_ini_ea / max(0.01, t_ini_l15)
    ))
    print("  [Bench B] cached_test x60k:        EA={:.1f}ms -> L1.5 Py={:.1f}ms -> L2 C++23={:.1f}ms ({:.2f}x faster vs EA)".format(
        t_cache_ea, t_cache_py, t_cache_l2, t_cache_ea / max(0.01, t_cache_l2)
    ))
    print("  [Bench C] Broadcaster 1525x30x20:  EA={:.1f}ms -> L1.5 Py={:.1f}ms -> L2 C++23 AVX2={:.1f}ms ({:.2f}x faster vs EA)".format(
        t_bc_ea, t_bc_py, t_bc_l2, t_bc_ea / max(0.01, t_bc_l2)
    ))
    print("  [Bench D] Pruner 500 objs x50:     L1.5 Py={:.1f}ms -> L2 Array={:.1f}ms -> L2 Persistent SoA={:.2f}ms (cold1={:.2f}ms, hot50={:.2f}ms; {:.1f}x faster vs Py / {:.1f}x hot)".format(
        t_pr_py, t_pr_arr, t_pr_soa, t_pr_soa_cold1, t_pr_soa_hot,
        t_pr_py / max(0.01, t_pr_soa), t_pr_py / max(0.01, t_pr_soa_hot)
    ))
    print("  [Bench E] Pruner 3500 objs x20:    L1.5 Py={:.1f}ms -> L2 Persistent SoA={:.2f}ms (cold1={:.2f}ms; {:.1f}x faster vs Py)".format(
        t_huge_py, t_huge_soa, t_huge_cold1, t_huge_py / max(0.01, t_huge_soa)
    ))
    print("  [Bench F] PostureA* 1000x1000 (1x): EA PyLoopOnly={:.1f}ms -> L1.5 Py={:.2f}ms -> L2.2 C++23 AVX2={:.2f}ms ({:.0f}x faster vs EA PyLoop / {:.2f}x vs L1.5 Py)".format(
        t_pg_ea, t_pg_py, t_pg_cpp,
        t_pg_ea / max(0.001, t_pg_cpp), t_pg_py / max(0.001, t_pg_cpp)
    ))
    print("  [Bench G] CallableTestList x100k:  EA={:.1f}ms -> L2.3 C++23={:.1f}ms ({:.2f}x faster)".format(
        t_ctl_ea, t_ctl_l2, t_ctl_ea / max(0.01, t_ctl_l2)
    ))
    print("  [Bench H] is_valid_target x100k:   EA={:.1f}ms -> L2.3 FastPath={:.1f}ms ({:.2f}x faster)".format(
        t_ivt_ea, t_ivt_l2, t_ivt_ea / max(0.01, t_ivt_l2)
    ))
    print("  [Bench I] enumdict.items x100k:    EA={:.1f}ms -> L2.3 C++23={:.1f}ms ({:.2f}x faster)".format(
        t_ed_ea, t_ed_l2, t_ed_ea / max(0.01, t_ed_l2)
    ))
    print("  [Bench J] may_reserve empty x50k:  EA={:.1f}ms -> L2.3 FastPath={:.1f}ms ({:.1f}x faster)".format(
        t_res_ea, t_res_l2, t_res_ea / max(0.01, t_res_l2)
    ))
    print("  [Bench K] Sim descr+Age LUT x200k: EA={:.1f}ms -> L2.4 C++23={:.1f}ms ({:.2f}x faster)".format(
        t_descr_ea, t_descr_l2, t_descr_ea / max(0.01, t_descr_l2)
    ))
    print("  [Bench L] CompoundTestList x200k:  EA={:.1f}ms -> L2.4 C++23={:.1f}ms ({:.2f}x faster)".format(
        t_ctr_ea, t_ctr_l2, t_ctr_ea / max(0.01, t_ctr_l2)
    ))
    print("  [Bench M] A* Graph 120n x400:      EA={:.1f}ms -> L3.0 C++23={:.1f}ms ({:.2f}x faster)".format(
        t_graph_ea, t_graph_l3, t_graph_ea / max(0.01, t_graph_l3)
    ))
    print("  [Bench N] Resolver 4-in-1 x150k:   EA={:.1f}ms -> L3.0 C++23={:.1f}ms ({:.2f}x faster)".format(
        t_res_call_ea, t_res_call_l3, t_res_call_ea / max(0.01, t_res_call_l3)
    ))
    print("  [Bench O] LinearCurve.get x300k:   EA={:.1f}ms -> L3.0 C++23={:.1f}ms ({:.2f}x faster)".format(
        t_lc_ea, t_lc_l3, t_lc_ea / max(0.01, t_lc_l3)
    ))
    print("  [Bench P] L3 HotPack(4ops) x200k:  EA={:.1f}ms -> L3.0 C++23={:.1f}ms ({:.2f}x faster)".format(
        t_pack_ea, t_pack_l3, t_pack_ea / max(0.01, t_pack_l3)
    ))
    print("  [Bench Q] SI.potential_int x150k:  EA={:.1f}ms -> 4.0 C++23={:.1f}ms ({:.2f}x faster)".format(
        t_pot_ea, t_pot_v4, t_pot_ea / max(0.01, t_pot_v4)
    ))
    print("  [Bench R] SO.super_aff(20) x60k:   EA={:.1f}ms -> 4.0 C++23={:.1f}ms ({:.2f}x faster)".format(
        t_sa_ea, t_sa_v4, t_sa_ea / max(0.01, t_sa_v4)
    ))
    print("  [Bench S] PME.intersect x150k:     EA={:.1f}ms -> 4.0 C++23={:.1f}ms ({:.2f}x faster)".format(
        t_pme_ea, t_pme_v4, t_pme_ea / max(0.01, t_pme_v4)
    ))

    if os.environ.get("GITHUB_ACTIONS") == "true":
        # 共享云端虚拟机可能受宿主机邻居抖动影响，仍严格校验每一项均快于基线
        assert_true(t_ini_l15 < t_ini_ea * 0.5, "INI cache must significantly beat EA")
        assert_true(t_cache_l2 < t_cache_ea, "FastCachedTest must beat EA")
        assert_true(t_bc_l2 < t_bc_ea, "AVX2 Broadcaster must beat EA")
        assert_true(t_pr_soa < t_pr_py * 0.4, "Persistent SoA Pruner must beat Python")
        assert_true(t_pg_cpp < t_pg_ea * 0.1, "AVX2 PostureA* must beat EA")
        assert_true(t_ctl_l2 < t_ctl_ea, "CallableTestList must beat EA")
        assert_true(t_ed_l2 < t_ed_ea, "enumdict.items must beat EA")
        assert_true(t_res_l2 < t_res_ea * 0.5, "empty may_reserve must beat EA")
        assert_true(t_descr_l2 < t_descr_ea, "Sim descriptors must beat EA")
        assert_true(t_ctr_l2 < t_ctr_ea, "CompoundTestList must beat EA")
        assert_true(t_graph_l3 < t_graph_ea, "FastShortestPathIter must beat EA")
        assert_true(t_res_call_l3 < t_res_call_ea, "Resolver 4-in-1 must beat EA")
        assert_true(t_lc_l3 < t_lc_ea, "LinearCurve.get must beat EA")
        assert_true(t_pack_l3 < t_pack_ea, "HotPack must beat EA")
        assert_true(t_pot_v4 < t_pot_ea, "FastPotentialInteractions must beat EA")
        assert_true(t_sa_v4 < t_sa_ea, "FastSuperAffordances must beat EA")
        assert_true(t_pme_v4 < t_pme_ea, "FastPairMemo must beat EA")
    else:
        assert_true(t_ini_l15 < t_ini_ea * 0.2, "INI cache must give >5x speedup")
        assert_true(t_cache_l2 < t_cache_ea, "L2 C++23 FastCachedTest must beat EA baseline")
        assert_true(t_bc_l2 < t_bc_ea, "L2 C++23 AVX2 Broadcaster must beat EA baseline")
        assert_true(t_pr_soa < t_pr_py * 0.2, "L2 C++23 Persistent SoA Pruner must beat Python by >5x")
        assert_true(t_pg_cpp < t_pg_ea * 0.02, "L2.2 C++23 AVX2 PostureA* must beat EA O(N*M) by >50x")
        assert_true(t_pg_cpp < t_pg_py, "L2.2 C++23 AVX2 PostureA* must beat L1.5 Python")
        assert_true(t_ctl_l2 < t_ctl_ea * 0.6, "L2.3 C++23 CallableTestList must beat EA significantly")
        assert_true(t_ivt_l2 < t_ivt_ea * 0.72, "L2.3 is_valid_target must beat EA significantly")
        assert_true(t_ed_l2 < t_ed_ea * 0.6, "L2.3 C++23 enumdict.items must beat EA significantly")
        assert_true(t_res_l2 < t_res_ea * 0.2, "L2.3 empty may_reserve must beat EA by >5x")
        assert_true(t_descr_l2 < t_descr_ea * 0.4, "L2.4 C++23 Sim descriptors + Age LUT must beat EA by >2.5x")
        assert_true(t_ctr_l2 < t_ctr_ea * 0.6, "L2.4 C++23 CompoundTestList.run_tests must beat EA significantly")
        assert_true(t_graph_l3 < t_graph_ea * 0.45, "L3.0 C++23 FastShortestPathIter must beat EA algos.shortest_path_gen by >2.2x")
        assert_true(t_res_call_l3 < t_res_call_ea * 0.4, "L3.0 C++23 Resolver 4-in-1 must beat EA by >2.5x")
        assert_true(t_lc_l3 < t_lc_ea * 0.35, "L3.0 C++23 LinearCurve.get must beat EA by >2.8x")
        assert_true(t_pack_l3 < t_pack_ea * 0.45, "L3.0 C++23 HotPack must beat EA by >2.2x")
        assert_true(t_pot_v4 < t_pot_ea * 0.55, "4.0 C++23 FastPotentialInteractions must beat EA significantly")
        assert_true(t_sa_v4 < t_sa_ea * 0.35, "4.0 C++23 FastSuperAffordances must beat EA by >2.8x")
        assert_true(t_pme_v4 < t_pme_ea * 0.25, "4.0 C++23 FastPairMemo must beat EA by >4x")


if __name__ == "__main__":
    stage1_static_check()
    stage2_ea_contract_check()
    test_1_native_load_and_profiler()
    test_2_autonomy_pruner_l15_and_l2()
    test_3_and_4_native_fast_cache_and_refcounts()
    test_5_broadcaster_l2_equivalence()
    test_6_and_7_lod_and_breaker()
    test_8_ini_cache()
    test_9_and_10_env_score_and_posture_cache()
    test_11_posture_graph_astar_l22()
    test_12_l23_hotpath_reservation_simfilter()
    test_13_l24_native_descriptors_and_compound_tests()
    test_14_l30_native_graph_shortest_path()
    test_15_l30_native_eval_kernel()
    test_16_l30_frame_governor()
    test_17_v40_fast_aop_pipeline()
    test_18_v40_timeline_engine_and_coexist()
    test_19_v101_audit_regressions()
    stage4_benchmarks()
    print("\nALL 4 STAGES (SimTurbo v1.0.1 C++23 AVX2) PASSED 100%!")
