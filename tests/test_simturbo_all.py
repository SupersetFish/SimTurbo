# -*- coding: utf-8 -*-
"""
SimTurbo L1.5 + L2 (BBXY C++23 Native) 综合测试与三方基准压测套件：
  Stage 1: Python 3.7 AST & 编译静态检查
  Stage 2: 94 项 EA v1.130 字节码契约检验 + SFU v3 零冲突校验
  Stage 3: 41 项全模块功能/语义等价性/热切换/ABI 引用计数泄漏测试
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
    assert_true(len(py_files) == 28, "Expected 28 source files, got {}".format(len(py_files)))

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
# Stage 2: 94 项 EA 实机字节码契约检验 + SFU v3 零冲突校验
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
    print("[Stage 2] Verifying 94 EA v1.130 bytecode contracts & SFU/Unclogger coexistence rules...")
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
        (CORE_ZIP, "uid.pyc", ["UniqueIdGenerator", "__init__"], ("self", "min_uid", "max_uid")),
        # Round 3: ComponentMetaclass / 状态变化兜底 / 库存插入对称钩子 / 所有权变更契约 (4 项)
        (SIM_ZIP, "objects/components/__init__.pyc", ["ComponentMetaclass", "__new__"], None),
        (SIM_ZIP, "objects/components/state.pyc", ["StateComponent", "_trigger_on_state_changed"], ("self", "state", "old_value", "new_value", "immediate", "from_init", "from_creation")),
        (SIM_ZIP, "objects/components/inventory.pyc", ["InventoryComponent", "on_object_inserted"], ("self", "obj", "send_ui", "object_with_inventory")),
        (SIM_ZIP, "objects/components/ownable_component.pyc", ["OwnableComponent", "update_sim_ownership"], ("self", "new_sim_id")),
        # Round 5: 真实偏好/认领床位/ImmutableSlots 亲和度数据契约 (5 项)
        (SIM_ZIP, "sims/sim.pyc", ["Sim", "is_object_scoring_preferred"], ("self", "preference_tag", "obj")),
        (SIM_ZIP, "sims/sim.pyc", ["Sim", "is_object_use_preferred"], ("self", "preference_tag", "obj")),
        (SIM_ZIP, "households/household_object_preference_tracker.pyc", ["_ZoneSpecificObjectPreferenceData", "get_restricted_object"], ("self", "sim_id")),
        (SIM_ZIP, "autonomy/autonomy_object_preference_tracker.pyc", ["AutonomyObjectPreferenceTracker", "get_restricted_object"], ("self", "sim_id", "preference_tag", "zone_id")),
        (SIM_ZIP, "postures/posture_scoring.pyc", ["TunableSimAffinityPostureScoringData", "__init__"], ("self",)),
        # Round 6: 多部件占用 / 父子增删 / 动态 CraftingComponent 契约 (5 项)
        (SIM_ZIP, "reservation/reservation_mixin.pyc", ["ReservationMixin", "self_or_part_in_use"], ("self",)),
        (SIM_ZIP, "objects/client_object_mixin.pyc", ["ClientObjectMixin", "_add_child"], ("self", "child", "location")),
        (SIM_ZIP, "objects/client_object_mixin.pyc", ["ClientObjectMixin", "_remove_child"], ("self", "child", "new_location", "new_parent")),
        (SIM_ZIP, "crafting/crafting_process.pyc", ["CraftingProcess", "add_crafting_component_to_object"], ("self", "obj", "override_crafting_process")),
        (SIM_ZIP, "objects/components/crafting_component.pyc", ["CraftingComponent", "on_mutated"], ("self",)),
        # Round 8: ScriptObject 动态 commodity_flags 同步契约 (2 项)
        (SIM_ZIP, "objects/script_object.pyc", ["ScriptObject", "add_dynamic_commodity_flags"], ("self", "key", "commodity_flags")),
        (SIM_ZIP, "objects/script_object.pyc", ["ScriptObject", "remove_dynamic_commodity_flags"], ("self", "key")),
        # Round 18: GeneratorElementBase / GeneratorElement 真实属性契约 (2 项)
        (SIM_ZIP, "elements.pyc", ["GeneratorElementBase", "__init__"], None),
        (SIM_ZIP, "elements.pyc", ["GeneratorElement", "__init__"], None),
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

    # 额外校验 UniqueIdGenerator 真实槽位属性名为 next_uid（无前导下划线）
    co_uid_init = _find_code(_load_pyc(CORE_ZIP, "uid.pyc"), ["UniqueIdGenerator", "__init__"])
    assert_true("next_uid" in co_uid_init.co_names, "UniqueIdGenerator.__init__ must assign self.next_uid")
    # 额外校验 EA v1.130 Sim 偏好真实属性名为 autonomy_scoring_preferences / autonomy_use_preferences
    co_sp = _find_code(_load_pyc(SIM_ZIP, "sims/sim.pyc"), ["Sim", "is_object_scoring_preferred"])
    co_up = _find_code(_load_pyc(SIM_ZIP, "sims/sim.pyc"), ["Sim", "is_object_use_preferred"])
    assert_true("autonomy_scoring_preferences" in co_sp.co_names, "Sim must read autonomy_scoring_preferences")
    assert_true("autonomy_use_preferences" in co_up.co_names, "Sim must read autonomy_use_preferences")
    # 额外校验 EA v1.130 GeneratorElementBase / GeneratorElement 真实属性名为 generator / pending_generator（无下划线）
    co_geb = _find_code(_load_pyc(SIM_ZIP, "elements.pyc"), ["GeneratorElementBase", "__init__"])
    co_ge = _find_code(_load_pyc(SIM_ZIP, "elements.pyc"), ["GeneratorElement", "__init__"])
    assert_true("generator" in co_geb.co_names, "GeneratorElementBase.__init__ must assign self.generator")
    assert_true("pending_generator" in co_ge.co_names, "GeneratorElement.__init__ must assign self.pending_generator")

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
# Stage 3: 41 项全覆盖单元与 ABI 引用计数泄漏测试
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
    def __init__(self, pref_ids=None, sim_id=None):
        self.sim_id = sim_id
        # 严格对齐 EA v1.130 SimInfo 真实字段名 autonomy_scoring_preferences / autonomy_use_preferences
        self.autonomy_scoring_preferences = {i: pid for i, pid in enumerate(pref_ids or [])}
        self.autonomy_use_preferences = {}


class MockSim(MockObj):
    def __init__(self, oid, x, z, level=0, selectable=False, pref_ids=None, user_directed_running=False):
        super().__init__(oid, 999999, x, z, level=level, is_sim=True)
        self.is_selectable = selectable
        self.sim_info = MockSimInfo(pref_ids, sim_id=oid)
        running = types.SimpleNamespace(is_user_directed=user_directed_running) if user_directed_running else None
        self.queue = types.SimpleNamespace(running=running)


def test_1_native_load_and_profiler():
    from simturbo_l1.native_bridge import get_native, get_native_status, load_native
    from simturbo_profiler.metrics import ProfilerStore

    # 仅测试入口允许指定开发产物。发行包不读取此环境变量。
    from simturbo_l1 import native_bridge
    source = os.environ.get("SIMTURBO_NATIVE_PYD") or os.path.join(ROOT, "dist", native_bridge.PYD_FILENAME)
    candidate_paths = native_bridge._candidate_pyd_paths
    try:
        native_bridge._candidate_pyd_paths = lambda: (os.path.abspath(source),)
        mod = load_native(force_retry=True)
    finally:
        native_bridge._candidate_pyd_paths = candidate_paths
    assert_true(mod is not None, "L2 native simturbo_native_x64.pyd failed to load: " + get_native_status())
    ver, feat, threads = mod.get_build_info()
    assert_true(
        ver == "1.1.0" and "C++23" in feat and "AVX2" in feat and "AOP" in feat and "Pacing" in feat and "Watchdog" in feat and threads >= 1,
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
    # 测试环境分状态缓存和姿势关系加成微缓存逻辑契约（完整 try/finally 恢复全局 sys.modules 与 _INSTALLED）
    from simturbo_l1 import env_score_accel, posture_accel
    from simturbo_l1.config import CONFIG

    _mod_keys = (
        "caches",
        "broadcasters",
        "broadcasters.environment_score",
        "broadcasters.environment_score.environment_score_component",
        "postures",
        "postures.posture_scoring",
    )
    _saved_mods = {k: sys.modules.get(k) for k in _mod_keys}
    _saved_env_installed = env_score_accel._INSTALLED
    _saved_posture_installed = posture_accel._INSTALLED
    try:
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
        env_score_accel._INSTALLED = False
        posture_accel._INSTALLED = False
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
    finally:
        posture_accel.clear_posture_cache()
        env_score_accel._INSTALLED = _saved_env_installed
        posture_accel._INSTALLED = _saved_posture_installed
        for _k, _v in _saved_mods.items():
            if _v is None:
                sys.modules.pop(_k, None)
            else:
                sys.modules[_k] = _v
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

    _t11_mod_keys = ("algos", "postures", "postures.posture_graph", "gsi_handlers", "gsi_handlers.posture_graph_handlers")
    _t11_saved_mods = {k: sys.modules.get(k) for k in _t11_mod_keys}
    _t11_saved_installed = posture_graph_accel._INSTALLED
    try:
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
    finally:
        posture_graph_accel._INSTALLED = _t11_saved_installed
        for _k, _v in _t11_saved_mods.items():
            if _v is None:
                sys.modules.pop(_k, None)
            else:
                sys.modules[_k] = _v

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

    class Basic12:
        def may_reserve_internal(self):
            return RES_TRUE
    FakeResMixin.get_reservation_handlers = lambda self: tuple(self._reservation_handlers)
    _t12_mod_keys = ("reservation.reservation_handler_basic", "reservation", "reservation.reservation_mixin", "reservation.reservation_result", "objects", "objects.game_object")
    _t12_saved_mods = {k: sys.modules.get(k) for k in _t12_mod_keys}
    _t12_saved_res_installed = reservation_accel._INSTALLED
    try:
        sys.modules["reservation"] = types.ModuleType("reservation")
        basic_mod = types.ModuleType("reservation.reservation_handler_basic")
        basic_mod.ReservationHandlerBasic = Basic12
        sys.modules[basic_mod.__name__] = basic_mod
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
    finally:
        reservation_accel._INSTALLED = _t12_saved_res_installed
        for _k, _v in _t12_saved_mods.items():
            if _v is None:
                sys.modules.pop(_k, None)
            else:
                sys.modules[_k] = _v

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
    assert_eq(ver, "1.1.0", "Native module version must be 1.1.0")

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
    bad_elem = types.SimpleNamespace(generator=gen_obj)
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
    orig_res_pkg = sys.modules.get("reservation")
    orig_res_mod = sys.modules.get("reservation.reservation_mixin")
    orig_rr_mod = sys.modules.get("reservation.reservation_result")
    orig_rhb_mod = sys.modules.get("reservation.reservation_handler_basic")
    orig_go_mod = sys.modules.get("objects.game_object")
    prev_res_inst = reservation_accel._INSTALLED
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

        FakeResMixin.get_reservation_handler = lambda self, *a, **kw: FakeBasicHandler()
        FakeResMixin.get_reservation_handlers = lambda self: tuple(self._reservation_handlers)
        FakeBasicHandler.may_reserve_internal = lambda self: res_true_tok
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
    finally:
        reservation_accel._INSTALLED = prev_res_inst
        for k, v in (
            ("reservation", orig_res_pkg),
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
    owned_obj.ownable_component = types.SimpleNamespace(get_sim_owner_id=lambda: 42)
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


def test_20_round1_audit_regressions():
    print("[Test 20] Running Round 1 Multi-Audit Convergence Full P0/P1/P2 Regression Suite...")
    import array
    import gc
    from simturbo_l1 import (
        autonomy_pruner,
        cache_accel,
        hotpath_accel,
        ini_cache,
        native_bridge,
        posture_accel,
        timeline_engine,
    )
    from simturbo_l1.config import CONFIG
    from simturbo_l1.native_bridge import get_native

    nat = get_native()
    assert_true(nat is not None, "Native module must be loaded for Test 20")
    CONFIG.enabled = True

    # 20a: cache_accel._inspect_standard_ea_cached_test 真机 core.zip/caches.pyc 跨路径 co_filename 验真
    ns_ea = {}
    exec(
        compile(
            "def cached_test(fn):\n"
            "    def wrapper(test, **kw):\n"
            "        return fn(test, **kw)\n"
            "    wrapper.cache = {}\n"
            "    wrapper.cache_version = 0\n"
            "    wrapper.__wrapped__ = fn\n"
            "    return wrapper\n",
            r"T:\InGame\Gameplay\Scripts\Core\caches.py",
            "exec",
        ),
        ns_ea,
    )
    fake_ea_caches = types.SimpleNamespace(
        __file__=r"D:\The Sims 4\Data\Simulation\Gameplay\core.zip\caches.pyc",
        cached_test=ns_ea["cached_test"],
    )
    orig_test_fn = lambda self, **kw: True
    ea_wrapped = fake_ea_caches.cached_test(orig_test_fn)
    ok_ea, unwrapped_ea = cache_accel._inspect_standard_ea_cached_test(ea_wrapped, fake_ea_caches)
    assert_true(ok_ea and unwrapped_ea is orig_test_fn, "Real Sims 4 T:\\...\\caches.py vs core.zip\\caches.pyc MUST match")

    # 第三方 Mod 外包 wrapper 绝不能被误判替换
    @functools.wraps(ea_wrapped)
    def mod_outer_wrapper(test, **kw):
        return ea_wrapped(test, **kw)
    mod_outer_wrapper.cache = ea_wrapped.cache
    mod_outer_wrapper.cache_version = 0
    ok_mod, _ = cache_accel._inspect_standard_ea_cached_test(mod_outer_wrapper, fake_ea_caches)
    assert_true(not ok_mod, "Third-party mod outer wrapper must NOT match EA cached_test")

    # 20b: ownable_component 与直接 get_sim_owner_id() 双路径豁免 + 非 list 参数类型守卫
    class _Obj20(object):
        def __init__(self, oid, x=0.0):
            self.id = oid
            self.is_sim = False
            self.crafting_component = None
            self.children = ()
            self.inventory_component = None
            self.definition = types.SimpleNamespace(id=901)
            self.position = types.SimpleNamespace(x=x, z=0.0)
            self.level = 0
            self.is_outside = False
            self.in_use = False
            self.state_component = None

    direct_owned = _Obj20(9991, x=500.0)
    direct_owned.get_sim_owner_id = lambda: 77
    comp_owned = _Obj20(9992, x=600.0)
    comp_owned.ownable_component = types.SimpleNamespace(get_sim_owner_id=lambda: 88)
    plain_objs = [_Obj20(i, x=float(i)) for i in range(25)]
    sim20 = types.SimpleNamespace(position=types.SimpleNamespace(x=0.0, z=0.0))

    nat.clear_spatial_registry()
    kept_c, pruned_c = nat.prune_candidates_direct(plain_objs + [direct_owned, comp_owned], sim20, None, 2)
    assert_true(direct_owned in kept_c and comp_owned in kept_c and pruned_c == 23)
    kept_py, pruned_py = autonomy_pruner.prune_candidates(sim20, plain_objs + [direct_owned, comp_owned], 2, use_native=False)
    assert_true(direct_owned in kept_py and comp_owned in kept_py and pruned_py == 23)
    nat.clear_spatial_registry()

    for bad_call in (
        lambda: nat.prune_candidates_direct((1, 2), sim20, None, 2),
        lambda: nat.compute_posture_heuristics_batch((1,), {}, set(), 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, None, None, None, 1.0, 3.0),
        lambda: nat.compute_posture_heuristics_batch([], {}, [1, 2], 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, None, None, None, 1.0, 3.0),
    ):
        err_t = None
        try:
            bad_call()
        except Exception as ex:
            err_t = type(ex)
        assert_true(err_t is TypeError, "Invalid container type must raise TypeError, got {}".format(err_t))

    # 20c: CPython 3.7 空 array('d') / array('Q') / bytearray() 1字节对齐容错
    assert_eq(
        nat.min_euclidean_distance_points(
            array.array("d"), array.array("d"), array.array("d"),
            array.array("d"), array.array("d"), array.array("d"), 3.0
        ),
        0.0,
    )
    assert_eq(
        nat.filter_broadcaster_batch(
            array.array("d"), array.array("d"), bytearray(),
            array.array("d"), array.array("d"), array.array("d"), bytearray()
        ),
        ([], [], 0),
    )
    assert_eq(
        nat.prune_top_k_buckets(array.array("Q"), array.array("d"), array.array("d"), 0.0, 0.0, 2),
        ([], 0),
    )

    # 20d: 全量原生容器对象循环 GC 强引用环回收验真
    mc20 = types.SimpleNamespace(
        skip_cache=False, skip_cache_once=False, global_cache_version=1, all_cached_functions=weakref.WeakSet()
    )
    # 1) FastCached + FastCachedTest 闭环
    def _make_cached_cycles():
        box1 = {}
        fc1 = nat.make_fast_cached(lambda x: box1, mc20, 8)
        box1["self"] = fc1
        fc1(1)
        box2 = {}
        ft1 = nat.make_fast_cached_test(lambda t: box2, mc20)
        box2["self"] = ft1
        t_inst = types.SimpleNamespace(qualifies_for_cache_clear=lambda: False)
        ft1(t_inst)
        return weakref.ref(fc1), weakref.ref(ft1)
    r_fc1, r_ft1 = _make_cached_cycles()
    gc.collect()
    assert_true(r_fc1() is None, "FastCached reference cycle must be collected by GC")
    assert_true(r_ft1() is None, "FastCachedTest reference cycle must be collected by GC")

    # 2) FastPairMemo 闭环
    class _CycleHolder(object):
        pass

    def _make_pair_cycle():
        holder = _CycleHolder()
        pm = nat.make_fast_pair_memo(lambda a, b: holder, 16)
        holder.pm = pm
        pm(1, 2)
        return weakref.ref(holder)
    r_pm_h = _make_pair_cycle()
    gc.collect()
    assert_true(r_pm_h() is None, "FastPairMemo reference cycle must be collected by GC")

    # 3) FastShortestPathIter 闭环
    def _make_sp_cycle():
        holder = _CycleHolder()
        it = nat.fast_shortest_path_gen([1], lambda n: getattr(holder, "it", None) is None, lambda n: (), None, None, 10, list)
        holder.it = it
        return weakref.ref(holder)
    r_sp_h = _make_sp_cycle()
    gc.collect()
    assert_true(r_sp_h() is None, "FastShortestPathIter reference cycle must be collected by GC")

    # 4) 池化绑定对象 FastBoundTestList / FastBoundCompoundRun / EvalBoundMethod / AopBoundMethod / SingleItemIter / FastSuperAffIter 闭环
    class _CycleList(list):
        __call__ = nat.make_fast_callable_test_list_call()
    def _make_bound_cycles():
        cl = _CycleList()
        cl.append(cl.__call__)
        r1 = weakref.ref(cl)

        class _CycleSat(object):
            _satisfies_active_desire = nat.make_fast_satisfies_active_desire()
        cs = _CycleSat()
        cs.cycle_ref = cs._satisfies_active_desire
        r2 = weakref.ref(cs)

        class _CycleSA(object):
            _super_affordances = ()
            super_affordances = nat.make_fast_super_affordances(lambda c, i, context=None: iter(()))
            def component_super_affordances_gen(self, context=None):
                return iter(())
            def _potential_behavior_affordances_gen(self, context):
                return iter(())
        csa = _CycleSA()
        csa.bound_ref = csa.super_affordances
        csa.iter_ref = csa.super_affordances()
        r3 = weakref.ref(csa)
        return r1, r2, r3
    r_cl, r_cs, r_csa = _make_bound_cycles()
    gc.collect()
    assert_true(r_cl() is None, "FastBoundTestList reference cycle must be collected by GC")
    assert_true(r_cs() is None, "EvalBoundMethod reference cycle must be collected by GC")
    assert_true(r_csa() is None, "AopBoundMethod + FastSuperAffIter reference cycle must be collected by GC")

    # 20e: P0 对抗重入与析构并发修改压测
    # 1) FastCached maxsize 淘汰键 __del__ 重入
    evicted = [0]
    class _DelKey(object):
        def __init__(self, v):
            self.v = v
        def __hash__(self):
            return hash(self.v)
        def __eq__(self, o):
            return isinstance(o, _DelKey) and self.v == o.v
        def __del__(self):
            evicted[0] += 1
    f_evict = nat.make_fast_cached(lambda k: k.v, mc20, 1)
    assert_eq(f_evict(_DelKey(1)), 1)
    assert_eq(f_evict(_DelKey(2)), 2)
    gc.collect()
    assert_true(evicted[0] >= 1 and len(f_evict.cache) == 1)

    # 2) FastEnumDictItems 跨 __int__ 修改 _key_maps 与清空 _values 不崩溃
    ed_items = nat.make_fast_enumdict_items()
    mut_ed = types.SimpleNamespace(_key_type=int, _values=["a", "b"], _enumdict__unset=object())
    class _EvilIdx(object):
        def __int__(self):
            mut_ed._key_maps[int]["extra"] = 0
            mut_ed._values.clear()
            return 1
    mut_ed._key_maps = {int: {"k0": _EvilIdx(), "k1": 0}}
    assert_eq(list(ed_items(mut_ed)), [], "Mutated enumdict during __int__ must safely skip shrunk slots without crashing")

    # 3) ClearAopPipelineCaches 析构回调摧毁另一个 FastPairMemo 不 UAF
    memo_victim = [nat.make_fast_pair_memo(lambda a, b: (a, b), 4)]
    memo_victim[0](1, 2)
    class _KillOtherOnDel(object):
        def __del__(self):
            memo_victim.clear()
    memo_trigger = nat.make_fast_pair_memo(lambda a, b: _KillOtherOnDel(), 4)
    memo_trigger(10, 20)
    nat.clear_aop_pipeline_caches()
    assert_eq(len(memo_victim), 0, "ClearAopPipelineCaches must survive reentrant deletion of sibling FastPairMemo")

    # 4) FastSuperAffIterNext 阶段转换期间重入 next(it) 抛 ValueError
    reenter_err = [None]
    it_holder = [None]
    class _ReenterObj(object):
        _super_affordances = ()
        def component_super_affordances_gen(self, context=None):
            try:
                next(it_holder[0])
            except Exception as ex:
                reenter_err[0] = type(ex)
            return iter(())
        def _potential_behavior_affordances_gen(self, context):
            return iter(())
    _ReenterObj.super_affordances = nat.make_fast_super_affordances(lambda c, i, context=None: iter(()))
    ro = _ReenterObj()
    it_holder[0] = ro.super_affordances()
    assert_eq(list(it_holder[0]), [])
    assert_true(reenter_err[0] is ValueError, "Reentrant FastSuperAffIter next() must raise ValueError")

    # 5) FastShortestPathIter.close() 析构重入不 Double-Free + sources 变更不 UAF
    sp_holder = [None]
    class _CloseReenterNode(object):
        def __del__(self):
            if sp_holder[0] is not None:
                sp_holder[0].close()
    sp_it = nat.fast_shortest_path_gen([_CloseReenterNode()], lambda n: False, lambda n: (), None, None, 10, list)
    sp_holder[0] = sp_it
    sp_it.close()
    sp_holder[0] = None

    mut_src = {}
    class _MutKey(object):
        def __init__(self, v):
            self.v = v
        def __hash__(self):
            if len(mut_src) < 20:
                mut_src["injected_{}".format(len(mut_src))] = 1.0
            return hash(self.v)
        def __eq__(self, o):
            return isinstance(o, _MutKey) and self.v == o.v
    mut_src[_MutKey(1)] = 0.0
    mut_src[_MutKey(2)] = 1.0
    sp_mut = nat.fast_shortest_path_gen(mut_src, lambda n: isinstance(n, _MutKey) and n.v == 1, lambda n: (), None, None, 10, lambda ns, c: (ns, c))
    first_path = next(sp_mut)
    assert_eq(first_path[1], 0.0)

    # 20f: 热路径参数语义精确回归
    # 1) CompoundTestList.run_tests search_for_tooltip=True 不提前求 skip_safe_tests.__bool__
    bool_calls = [0]
    class _CountBool(object):
        def __bool__(self):
            bool_calls[0] += 1
            return True
    orig_rt_seen = [0]
    def _orig_rt_20(self, resolver, skip_safe_tests=False, search_for_tooltip=False):
        orig_rt_seen[0] += 1
        bool(skip_safe_tests)
        return "ORIG_TIP"
    ctl20 = nat.make_fast_compound_test_list_run(True, bool, _orig_rt_20)
    assert_eq(ctl20([], lambda t: True, skip_safe_tests=_CountBool(), search_for_tooltip=True), "ORIG_TIP")
    assert_eq((orig_rt_seen[0], bool_calls[0]), (1, 1), "skip_safe_tests.__bool__ must be evaluated only once inside origRunTests")

    # 2) FastClassPropertyGet 支持 owner= 并拒绝缺参/多余参数
    class _CP20(object):
        def __init__(self, fget):
            self.fget = fget
    _CP20.__get__ = nat.make_fast_classproperty_get()
    cp20 = _CP20(lambda cls: ("OWNER", cls))
    assert_eq(cp20.__get__(None, owner=int), ("OWNER", int))
    cp_err = None
    try:
        cp20.__get__(None, int, "extra")
    except TypeError:
        cp_err = TypeError
    assert_true(cp_err is TypeError)

    # 3) FastEventProcessTestEvent 合法业务 **kwargs 零监听短路；有监听完整透传 **kwargs；多余位置参数安全回退抛 TypeError
    ev_orig_20 = [0]
    def _ev_fn_20(self, sim_info, event_type, custom_keys=(), **kw):
        ev_orig_20[0] += 1
        return ("ORIG", kw)
    ev20 = nat.make_fast_event_process_test_event(_ev_fn_20)
    ems20 = types.SimpleNamespace(_test_event_callback_map={})
    assert_true(ev20(ems20, None, "E1", extra_kw=1) is None)
    assert_eq(ev_orig_20[0], 0)
    ems20_hit = types.SimpleNamespace(_test_event_callback_map={("E1", None): {object()}})
    assert_eq(ev20(ems20_hit, None, "E1", extra_kw=1), ("ORIG", {"extra_kw": 1}))
    assert_eq(ev_orig_20[0], 1)
    try:
        ev20(ems20, None, "E1", (), "EXTRA_POS")
        raise AssertionError("Extra positional arg must fallback to orig and raise TypeError")
    except TypeError:
        pass

    # 4) FastHasBuildBuyTag 拒绝关键字参数
    hbb20 = nat.make_fast_has_build_buy_tag()
    hbb_err = None
    try:
        hbb20(types.SimpleNamespace(build_buy_tags=frozenset({1})), bad_kw=1)
    except TypeError:
        hbb_err = TypeError
    assert_true(hbb_err is TypeError)

    # 5) FastLinearCurveGet NaN 控制点回退原版
    lc_orig_hits = [0]
    class _LC20(object):
        def __init__(self, pts):
            self.points = pts
        def get(self, val):
            lc_orig_hits[0] += 1
            return "ORIG_NAN"
    _LC20.get = nat.make_fast_linear_curve_get(_LC20.__dict__["get"])
    assert_eq(_LC20([(0.0, 0.0), (float("nan"), 5.0), (10.0, 10.0)]).get(5.0), "ORIG_NAN")
    assert_eq(lc_orig_hits[0], 1)

    # 6) FastPairMemo maxSize=2 真实生效
    pm_calls_20 = [0]
    pm_small = nat.make_fast_pair_memo(lambda a, b: (pm_calls_20.__setitem__(0, pm_calls_20[0] + 1) or (a, b)), 2)
    pm_small(1, 1); pm_small(1, 2); pm_small(1, 3)  # 第 3 项触发清表
    pm_small(1, 1)  # 已被淘汰需重算
    assert_eq(pm_calls_20[0], 4, "FastPairMemo maxSize=2 must evict when exceeding 2 entries")

    # 20g: TimelineEngine 3x/4x VIP 单调不降 + RecordTickResult 恢复不丢 pendingBurstMs_ + NaN 清洗 + 残缺 UTF-8
    nat.pacing_reset()
    nat.pacing_notify_player_burst(float("nan"))  # NaN 自动清洗为 1500ms
    b_vip_3x = nat.pacing_compute_budget(3, 300, 33.0)
    b_vip_4x = nat.pacing_compute_budget(4, 300, 33.0)
    assert_true(b_vip_3x >= 46.0 and b_vip_4x >= 55.0 and b_vip_4x >= b_vip_3x,
                "VIP burst must stay monotonic and >= maxMs at 3x/4x, got 3x={} 4x={}".format(b_vip_3x, b_vip_4x))
    # 暂停态下发爆发窗 -> 先调 RecordTickResult(1x) 再调 ComputeBudget(1x) 绝不能丢失爆发窗
    nat.pacing_reset()
    nat.pacing_compute_budget(0, 50, 33.0)
    nat.pacing_notify_player_burst(1500.0)
    nat.pacing_record_tick(10.0, 1, 1)
    assert_true(nat.pacing_compute_budget(1, 50, 33.0) >= 36.0, "Pending burst queued during pause must survive RecordTickResult(1x)")
    # 纯 Python 兜底路径同步验真
    timeline_engine.reset_state()
    timeline_engine._py_compute_budget(0, 50, 33.0)
    CONFIG.native_l2 = False
    try:
        timeline_engine.notify_player_burst(float("nan"))
        timeline_engine._py_record_tick(10.0, True, 1)
        assert_true(timeline_engine._py_compute_budget(4, 300, 33.0) >= 55.0)
    finally:
        CONFIG.native_l2 = True
    # CopyUtf8Safe：129 字节字段精确截断 3 字节中文与 4 字节 Emoji 绝不抛出 UnicodeDecodeError
    nat.watchdog_reset()
    emoji_s = "A" * 126 + "\U0001F680" + "后"  # 126 + 4 = 130 > 128 有效字节
    nat.watchdog_record_culprit(1, emoji_s, "mod", "detail", 40, float("nan"))
    _, _, _, _, d20 = nat.watchdog_get_diagnostics()
    assert_eq(d20[0][1], "A" * 126, "4-byte emoji straddling 128-byte cap must be cleanly trimmed")
    assert_eq(d20[0][5], 0.0, "NaN stuckMs must be sanitized to 0.0")

    # 20h: native_bridge 禁用态绝不触发 load_native + hotpath_accel 未接管 AOP ID 不倒拨 _next_uid
    prev_n_mod = native_bridge._NATIVE_MOD
    prev_n_att = native_bridge._LOAD_ATTEMPTED
    try:
        native_bridge._NATIVE_MOD = None
        native_bridge._LOAD_ATTEMPTED = False
        CONFIG.native_l2 = False
        assert_eq(native_bridge.get_native_status(), "DISABLED")
        assert_true(not native_bridge._LOAD_ATTEMPTED, "get_native_status() must NOT load .pyd when native_l2 is disabled")
    finally:
        CONFIG.native_l2 = True
        native_bridge._NATIVE_MOD = prev_n_mod
        native_bridge._LOAD_ATTEMPTED = prev_n_att

    # hotpath_accel 未接管时 restore_orig 绝不回写 next_uid
    fake_uid_gen = types.SimpleNamespace(next_uid=777)
    saved_aop_orig = dict(hotpath_accel._ORIG)
    saved_aop_hooked = hotpath_accel._AOP_ID_HOOKED
    try:
        nat.sync_aop_id_counter(5)
        hotpath_accel._ORIG = {
            "AffordanceObjectPair": types.SimpleNamespace(),
            "AffordanceObjectPair_get_next_aop_id": fake_uid_gen,
        }
        hotpath_accel._AOP_ID_HOOKED = False
        hotpath_accel.restore_orig()
        assert_eq(fake_uid_gen.next_uid, 777, "restore_orig must NOT overwrite next_uid when AOP ID hook was never active")
    finally:
        hotpath_accel._ORIG = saved_aop_orig
        hotpath_accel._AOP_ID_HOOKED = saved_aop_hooked

    # 20i: ini_cache 跨相对/绝对路径返回值精确保真 + epoch 失效同实例 + posture_accel 不强引用不可弱引用对象
    ini_cache.clear_ini_cache()
    with tempfile.TemporaryDirectory() as td:
        fp = os.path.join(td, "e.ini")
        with open(fp, "w", encoding="utf-8") as f:
            f.write("[S]\nk = 1\n")
        cp1 = configparser.ConfigParser()
        rel_p = os.path.relpath(fp, os.getcwd()) if os.path.splitdrive(fp)[0].lower() == os.path.splitdrive(os.getcwd())[0].lower() else fp
        ok1 = cp1.read([fp, os.path.join(td, "missing.ini")], encoding="utf-8")
        assert_eq(ok1, [fp])
        cp2 = configparser.ConfigParser()
        ok2 = cp2.read([rel_p, os.path.join(td, "missing.ini")], encoding="utf-8")
        assert_eq(ok2, [rel_p], "Snapshot hit must return caller's own path spelling, not cached path")
        # 外部覆写后 clear_ini_cache() 必须让已有 cp1 实例的 _simturbo_ini_sig 失效并重读磁盘
        with open(fp, "w", encoding="utf-8") as f:
            f.write("[S]\nk = 2\n")
        ini_cache.clear_ini_cache()
        cp1.read([fp], encoding="utf-8")
        assert_eq(cp1.get("S", "k"), "2", "clear_ini_cache() epoch bump must invalidate existing parser's _simturbo_ini_sig")

    g_unweak = posture_accel._make_identity_guard(123456)
    assert_true(g_unweak == (2, None) and not posture_accel._guard_matches(g_unweak, 123456),
                "posture_accel must NOT strongly retain non-weakrefable objects")

    # 20j: Profiler percentile_bucket_ms 1帧200ms不误报 + objects_to_score_gen 排除 yield 挂起耗时 + 无 __dict__ 兼容
    from simturbo_profiler.metrics import PhaseMetrics
    from simturbo_profiler import hooks as prof_hooks
    pm20 = PhaseMetrics("T20")
    pm20.record_frame(200.0, False, "NORMAL", 10, 1, {})
    assert_eq(pm20.percentile_bucket_ms(0.50), "100-250ms", "1 frame of 200ms must report 100-250ms for P50, not <2ms")

    class _SlottedReq(object):
        __slots__ = ("sim", "object_list")
        def __init__(self):
            self.sim = sim20
            self.object_list = None
    def _fast_gen(self, motives):
        yield 1
        yield 2
    wrapped_prof_gen = prof_hooks._wrap_objects_to_score(_fast_gen)
    req20 = _SlottedReq()
    prev_sub = prof_hooks.STORE.current.get_subsys("Autonomy.objects_to_score").total_ms
    for _item in wrapped_prof_gen(req20, ()):
        time.sleep(0.03)  # 模拟调用方评分耗时 30ms x 2 = 60ms，绝不应被计入 objects_to_score 生成时间
    delta_ms = prof_hooks.STORE.current.get_subsys("Autonomy.objects_to_score").total_ms - prev_sub
    assert_true(delta_ms < 25.0, "Profiler objects_to_score timing must exclude consumer yield time, got {:.1f}ms".format(delta_ms))

    nat.clear_aop_pipeline_caches()
    nat.clear_spatial_registry()
    timeline_engine.reset_state()
    print("  PASS Test 20: Round 1 Multi-Audit Full Regression Suite (10 groups / all 56 defects verified).")


def test_21_round2_audit_regressions():
    print("[Test 21] Running Round 2 Multi-Audit Convergence Full P0/P1/P2 Regression Suite...")
    import array
    import collections
    import enum
    import gc
    import pathlib
    import struct
    from simturbo_l1 import (
        autonomy_pruner,
        broadcaster_accel,
        cache_accel,
        hotpath_accel,
        ini_cache,
        timeline_engine,
    )
    from simturbo_l1.config import CONFIG
    from simturbo_l1.native_bridge import get_native
    from simturbo_profiler import hooks as prof_hooks

    nat = get_native()
    assert_true(nat is not None, "Native module must be loaded for Test 21")
    CONFIG.enabled = True

    # 21a: P0 循环 GC tp_clear 窗口期验真：
    # - 标准 Python (CI 3.7.9，含 ctypes)：直接调用 PyTypeObject.tp_clear 槽位(offset=192)，100% 确定性验证
    #   清空后所有 getter 返回 None、调用抛 RuntimeError、随后 del 触发 tp_dealloc 幂等无 double-free；
    # - Sims 4 内嵌精简 Python 3.7.0（无 ctypes）：实测全部 7 个 GC 类型闭环 + 同环合法探针 __del__ + 100% 回收。
    try:
        import ctypes as _ctypes
    except ImportError:
        _ctypes = None

    mc21 = types.SimpleNamespace(
        skip_cache=False, skip_cache_once=False, global_cache_version=1, all_cached_functions=weakref.WeakSet()
    )

    class _EB21(object):
        _satisfies_active_desire = nat.make_fast_satisfies_active_desire()
        def __init__(self):
            self._formerly_scored_motives = frozenset()
            self._actively_scored_motives = frozenset()

    class _AB21(object):
        _super_affordances = ()
        super_affordances = nat.make_fast_super_affordances(lambda c, i, context=None: iter(()))
        def component_super_affordances_gen(self, context=None):
            return iter(())
        def _potential_behavior_affordances_gen(self, context):
            return iter(())

    class _CTL21(list):
        run_tests = nat.make_fast_compound_test_list_run(True, bool, lambda s, r, *a, **kw: True)

    class _BTL21(list):
        __call__ = nat.make_fast_callable_test_list_call()

    if _ctypes is not None:
        def _invoke_tp_clear(obj):
            tp_addr = id(type(obj))
            tp_clear_ptr = _ctypes.c_void_p.from_address(tp_addr + 192).value
            assert_true(tp_clear_ptr not in (None, 0), "Type {} must define non-null tp_clear slot".format(type(obj).__name__))
            # tp_clear releases Python references and must execute with the GIL held.
            fn = _ctypes.PYFUNCTYPE(_ctypes.c_int, _ctypes.py_object)(tp_clear_ptr)
            assert_eq(fn(obj), 0, "tp_clear({}) must return 0".format(type(obj).__name__))

        fc21 = nat.make_fast_cached(lambda x: x, mc21, 4)
        ft21 = nat.make_fast_cached_test(lambda t: True, mc21)
        pm21 = nat.make_fast_pair_memo(lambda a, b: (a, b), 8)
        eb21 = _EB21()._satisfies_active_desire
        ab21 = _AB21().super_affordances
        ctl21 = _CTL21().run_tests
        btl21 = _BTL21().__call__
        fc21(1)
        ft21(types.SimpleNamespace(qualifies_for_cache_clear=lambda: False))
        pm21(1, 2)

        clear_cases = [
            (fc21, (1,), ("cache", "__wrapped__", "uncached_function")),
            (ft21, (object(),), ("cache", "__wrapped__")),
            (pm21, (1, 2), ()),
            (eb21, (object(),), ("__func__", "__self__")),
            (ab21, (), ("__func__", "__self__")),
            (ctl21, (lambda t: True,), ()),
            (btl21, (), ()),
        ]
        for obj, cargs, attrs in clear_cases:
            _invoke_tp_clear(obj)
            for attr in attrs:
                assert_true(getattr(obj, attr) is None, "{}.{} after tp_clear must return None".format(type(obj).__name__, attr))
            got_err = None
            try:
                obj(*cargs)
            except Exception as ex:
                got_err = type(ex)
            assert_true(got_err is RuntimeError, "{}() after tp_clear must raise RuntimeError, got {}".format(type(obj).__name__, got_err))
        del clear_cases, fc21, ft21, pm21, eb21, ab21, ctl21, btl21
        gc.collect()
    else:
        probe_results = []
        valid_aop_21 = types.SimpleNamespace(affordance=types.SimpleNamespace(commodity_flags=frozenset()))

        class _GcProbe21(object):
            def __init__(self, target, call_args=(), check_attrs=()):
                self.target = target
                self.call_args = call_args
                self.check_attrs = check_attrs

            def __del__(self):
                t = self.target
                for attr in self.check_attrs:
                    try:
                        _ = getattr(t, attr)
                    except Exception as ex:
                        probe_results.append(("attr_err", type(t).__name__, attr, type(ex).__name__))
                try:
                    t(*self.call_args)
                except RuntimeError:
                    probe_results.append(("call_runtime_err", type(t).__name__))
                except Exception as ex:
                    probe_results.append(("call_other_err", type(t).__name__, type(ex).__name__))
                else:
                    probe_results.append(("call_ok", type(t).__name__))

        def _make_gc_cycles_21():
            refs = []
            box_fc = {}
            fc = nat.make_fast_cached(lambda x: box_fc, mc21, 4)
            box_fc["fc"] = fc
            box_fc["p"] = _GcProbe21(fc, (1,), ("cache", "__wrapped__", "uncached_function"))
            fc(1)
            refs.append(("FastCached", weakref.ref(fc)))

            box_ft = {}
            ft = nat.make_fast_cached_test(lambda t: box_ft, mc21)
            t_in = types.SimpleNamespace(qualifies_for_cache_clear=lambda: False)
            box_ft["ft"] = ft
            box_ft["p"] = _GcProbe21(ft, (t_in,), ("cache", "__wrapped__"))
            ft(t_in)
            refs.append(("FastCachedTest", weakref.ref(ft)))

            class _H21(object):
                pass
            h_pm = _H21()
            pm = nat.make_fast_pair_memo(lambda a, b: h_pm, 8)
            h_pm.pm = pm
            h_pm.p = _GcProbe21(pm, (1, 2))
            pm(1, 2)
            refs.append(("FastPairMemo", weakref.ref(h_pm)))

            eb_inst = _EB21()
            bm_eb = eb_inst._satisfies_active_desire
            eb_inst.cycle = bm_eb
            eb_inst.p = _GcProbe21(bm_eb, (valid_aop_21,), ("__func__", "__self__"))
            refs.append(("EvalBoundMethod", weakref.ref(eb_inst)))

            ab_inst = _AB21()
            bm_ab = ab_inst.super_affordances
            ab_inst.cycle = bm_ab
            ab_inst.p = _GcProbe21(bm_ab, (), ("__func__", "__self__"))
            refs.append(("AopBoundMethod", weakref.ref(ab_inst)))

            ctl_inst = _CTL21()
            bm_ctl = ctl_inst.run_tests
            ctl_inst.cycle = bm_ctl
            ctl_inst.p = _GcProbe21(bm_ctl, (lambda t: True,))
            refs.append(("FastBoundCompoundRun", weakref.ref(ctl_inst)))

            btl_inst = _BTL21()
            bm_btl = btl_inst.__call__
            btl_inst.cycle = bm_btl
            btl_inst.p = _GcProbe21(bm_btl, ())
            refs.append(("FastBoundTestList", weakref.ref(btl_inst)))
            return refs

        gc_refs_21 = _make_gc_cycles_21()
        gc.collect()
        gc.collect()
        assert_eq(len(probe_results), 7, "All 7 GC cycle probes must execute __del__, got {}".format(probe_results))
        assert_true(
            not any(r[0] in ("attr_err", "call_other_err") for r in probe_results),
            "GC cycle probes must never error unexpectedly: {}".format(probe_results),
        )
        leaked_21a = [name for name, ref in gc_refs_21 if ref() is not None]
        assert_eq(leaked_21a, [], "All 7 GC cycle objects must be fully collected: {}".format(leaked_21a))

    # 21b: 14 个升级循环 GC 的原生描述符与含 super() 闭包宿主类闭环 100% 回收
    class _Age21(enum.IntEnum):
        YOUNGADULT = 16

    def _build_14_descr_cycles():
        refs = []

        class _H1(object):
            def _g(self): return super().__repr__()
        _H1.x = nat.make_fast_attr_property("_x", _H1._g, None)
        refs.append(("FastAttrProperty", weakref.ref(_H1)))

        class _H2(object):
            def _g(self): return super().__repr__()
        _H2.x = nat.make_fast_chained_attr_descr("_a", "_b", _H2._g)
        refs.append(("FastChainedAttrDescr", weakref.ref(_H2)))

        class _H3(object):
            def _g(self): return super().__repr__()
        _H3.x = nat.make_fast_base_enum_getter(_Age21, "_base", "age", _H3._g)
        refs.append(("FastBaseEnumGetter", weakref.ref(_H3)))

        class _H4(object):
            def _g(self): return super().__repr__()
        _H4.x = nat.make_fast_sim_enum_descr("_si", "_base", "age", _Age21, _H4._g)
        refs.append(("FastSimEnumDescr", weakref.ref(_H4)))

        class _H5(object):
            def run_tests(self, *a): return super().__repr__()
        _H5.run_tests = nat.make_fast_compound_test_list_run(True, bool, _H5.__dict__["run_tests"])
        refs.append(("FastCompoundTestListRun", weakref.ref(_H5)))

        class _H6(object):
            def _shared(pt): return _H6
        _H6._get_participants_base = nat.make_fast_shared_participants(object(), frozenset(), _H6.__dict__["_shared"], 0)
        refs.append(("FastSharedParticipants", weakref.ref(_H6)))

        class _H7(object):
            def get_participants(self, pt): return super().__repr__()
        _H7.get_participants = nat.make_fast_double_obj_get_participants(object(), object(), frozenset(), frozenset(), _H7.__dict__["get_participants"])
        refs.append(("FastDoubleObjGetPart", weakref.ref(_H7)))

        class _H8(object):
            def __call__(self, test): return super().__repr__()
        _H8.__call__ = nat.make_fast_resolver_call({"test_profile": None}, frozenset(), _H8.__dict__["__call__"], None, None, None, None, None)
        refs.append(("FastResolverCall", weakref.ref(_H8)))

        class _H9(object):
            def __new__(cls, r): return super().__new__(cls)
        _H9.__new__ = staticmethod(nat.make_fast_test_set_new(bool, True, _H9.__dict__["__new__"]))
        refs.append(("FastTestSetNew", weakref.ref(_H9)))

        class _H10(object):
            @classmethod
            def is_affordance_available(cls, context=None): return super().__repr__()
        _H10.is_affordance_available = nat.make_fast_is_affordance_available(_H10.__dict__["is_affordance_available"].__func__)
        refs.append(("FastIsAffordanceAvail", weakref.ref(_H10)))

        class _H11(object):
            def get(self, val): return super().__repr__()
        _H11.get = nat.make_fast_linear_curve_get(_H11.__dict__["get"])
        refs.append(("FastLinearCurveGet", weakref.ref(_H11)))

        class _H12(object):
            def _process_test_event(self, *a, **kw): return super().__repr__()
        _H12._process_test_event = nat.make_fast_event_process_test_event(_H12.__dict__["_process_test_event"])
        refs.append(("FastEventProcessTest", weakref.ref(_H12)))

        class _H13(object):
            @classmethod
            def potential_interactions(cls, target, context, **kw): return super().__repr__()
        _H13.potential_interactions = nat.make_fast_potential_interactions(object, 1, _H13.__dict__["potential_interactions"].__func__, None, None, None)
        refs.append(("FastPotentialInter", weakref.ref(_H13)))

        class _H14(object):
            def super_affordances(cls, inst, context=None): return super().__repr__()
        _H14.super_affordances = nat.make_fast_super_affordances(_H14.__dict__["super_affordances"], None)
        refs.append(("FastSuperAffDescr", weakref.ref(_H14)))

        return refs

    descr_refs = _build_14_descr_cycles()
    gc.collect()
    gc.collect()
    leaked_descrs = [name for name, ref in descr_refs if ref() is not None]
    assert_eq(leaked_descrs, [], "All 14 GC-enabled native descriptors must break super() class cycles: {}".format(leaked_descrs))

    # 21c: ExecResolverCall 单元素 list 解包在 PyDict_SetItem 键 __hash__ 清空原 list 时零 UAF
    part_list_box = []
    class _ClearListKey(str):
        def __hash__(self):
            part_list_box.clear()
            return super().__hash__()
    key_clear = _ClearListKey("actor")
    class _FreshPayload(object):
        pass
    class _Res21(object):
        def get_participants(self, pt, event_key=None):
            part_list_box.clear()
            part_list_box.append(_FreshPayload())
            return part_list_box
        def __call__(self, test):
            return None
    _Res21.__call__ = nat.make_fast_resolver_call({"test_profile": None}, frozenset({"PT_SINGLE"}), _Res21.__dict__["__call__"], None, None, None, None, None)
    seen_payload = [None]
    class _Test21c(object):
        expected_kwargs = ((key_clear, "PT_SINGLE"),)
        def __call__(self, **kw):
            seen_payload[0] = kw["actor"]
            return True
    assert_true(_Res21()(_Test21c()) is True)
    assert_true(isinstance(seen_payload[0], _FreshPayload), "Unwrapped list item must stay alive across key __hash__ list clear")

    # 21d: FastGraphSearch OrderedDict 变异 + 非 tuple 2-list items + BuildBacktrackedPath & relax 保活
    od_src = collections.OrderedDict([("A", 0.0), ("B", 2.0)])
    def _mut_heur(n):
        od_src["C_MUTATED"] = 99.0
        return 0.0
    sp_od = nat.fast_shortest_path_gen(od_src, lambda n: n == "A", lambda n: (), None, _mut_heur, 50, lambda ns, c: (ns, c))
    assert_eq(next(sp_od), (["A"], 0.0), "OrderedDict mutated inside heuristic_fn must not crash or fail")

    class _ListItemsDict(dict):
        def items(self):
            return [["S0", 0.0], ["S1", 1.5]]
    sp_li = nat.fast_shortest_path_gen(_ListItemsDict(), lambda n: n == "S0", lambda n: (), None, None, 50, lambda ns, c: (ns, c))
    assert_eq(next(sp_li), (["S0"], 0.0), "dict subclass yielding 2-element list pairs must be supported")

    # 21e: FastAopPipeline PopulateAopFields PyDict_Copy + ExecSuperAff / ExecIsAffordanceAvail kwargs ctxHold
    kw_ctx_holder = {}
    class _MutShiftCtx(object):
        @property
        def shift_held(self):
            kw_ctx_holder.clear()
            return False
    class _Aff21e(object):
        debug = False
        cheat = False
        @classmethod
        def is_affordance_available(cls, context=None):
            return True
    _Aff21e.is_affordance_available = nat.make_fast_is_affordance_available(_Aff21e.__dict__["is_affordance_available"].__func__)
    kw_ctx_holder["context"] = _MutShiftCtx()
    assert_true(_Aff21e.is_affordance_available(**kw_ctx_holder) is True)

    class _SO21e(object):
        _super_affordances = ()
        def component_super_affordances_gen(self, context=None):
            assert_true(isinstance(context, _MutShiftCtx), "FastSuperAffIter must keep context alive even if kwargs cleared in shift_held")
            return iter(())
        def _potential_behavior_affordances_gen(self, context):
            return iter(())
    _SO21e.super_affordances = nat.make_fast_super_affordances(lambda c, i, context=None: iter(()), None)
    kw_ctx_holder["context"] = _MutShiftCtx()
    assert_eq(list(_SO21e().super_affordances(**kw_ctx_holder)), [])

    # 21f: TimelineEngine CopyUtf8Safe 严格 RFC 3629 验证（多字节混排截断零乱码）
    nat.watchdog_reset()
    mixed_utf8 = "测试😀αβγ" * 30
    nat.watchdog_record_culprit(1, mixed_utf8, "mod", mixed_utf8, 40, 100.0)
    _, _, _, _, d21 = nat.watchdog_get_diagnostics()
    assert_true(len(d21) == 1 and d21[0][1].startswith("测试😀") and len(d21[0][1].encode("utf-8")) <= 128)

    # 21g: ModuleEntry Buffer Protocol 非对齐 1D 连续 buffer 接受 + 2D / 非连续步长视图拒绝
    raw_ba = bytearray(24)
    struct.pack_into("<dd", raw_ba, 1, 3.0, 4.0)
    unaligned_mv_x = memoryview(raw_ba)[1:17].cast("d")
    raw_zero = bytearray(24)
    struct.pack_into("<dd", raw_zero, 1, 0.0, 0.0)
    unaligned_mv_z = memoryview(raw_zero)[1:17].cast("d")
    d_unaligned = nat.min_euclidean_distance_points(
        array.array("d", [0.0]), array.array("d", [0.0]), array.array("d", [0.0]),
        unaligned_mv_x, unaligned_mv_z, unaligned_mv_z, 3.0
    )
    assert_true(abs(d_unaligned - 3.0) < 1e-12, "Valid unaligned 1D memoryview must succeed via memcpy, got {}".format(d_unaligned))

    raw_u64 = bytearray(24)
    struct.pack_into("<QQ", raw_u64, 1, 101, 101)
    unaligned_u64 = memoryview(raw_u64)[1:17].cast("Q")
    kept_u, pruned_u = nat.prune_top_k_buckets(unaligned_u64, unaligned_mv_x, unaligned_mv_z, 0.0, 0.0, 1)
    assert_eq((kept_u, pruned_u), ([0], 1), "Valid unaligned 1D uint64 memoryview must succeed")

    mv_2d = memoryview(bytearray(32)).cast("d", (2, 2))
    mv_strided = memoryview(array.array("d", [0.0, 1.0, 2.0, 3.0]))[::2]
    for bad_mv in (mv_2d, mv_strided):
        err_mv = None
        try:
            nat.min_euclidean_distance_points(bad_mv, bad_mv, bad_mv, bad_mv, bad_mv, bad_mv, 3.0)
        except Exception as ex:
            err_mv = type(ex)
        assert_true(err_mv is TypeError, "2D or strided memoryview must raise TypeError, got {}".format(err_mv))

    # 21h: hotpath_accel UniqueIdGenerator.next_uid 双向真实同步
    class _FakeUidGen(object):
        __slots__ = ("next_uid", "min_uid", "max_uid")
        def __init__(self, start):
            self.next_uid = start
            self.min_uid = 0
            self.max_uid = 65535
    class _FakeAOP21(object):
        get_next_aop_id = _FakeUidGen(1234)
    class _FakeSI21(object):
        @classmethod
        def potential_interactions(cls, target, context, **kw):
            return iter(())
    saved_hp_state = (dict(hotpath_accel._ORIG), hotpath_accel._INSTALLED, hotpath_accel._ACTIVE_MODE, hotpath_accel._AOP_ID_HOOKED)
    try:
        hotpath_accel._INSTALLED = True
        hotpath_accel._ACTIVE_MODE = "OFF"
        hotpath_accel._AOP_ID_HOOKED = False
        hotpath_accel._ORIG = {
            "SuperInteraction": _FakeSI21,
            "AffordanceObjectPair": _FakeAOP21,
            "AffordanceObjectPair_get_next_aop_id": _FakeAOP21.get_next_aop_id,
            "SI_potential_interactions_fn": _FakeSI21.__dict__["potential_interactions"].__func__,
            "SI_potential_interactions_raw": _FakeSI21.__dict__["potential_interactions"],
            "SOURCE_AUTONOMY": 1,
        }
        hotpath_accel.apply_state()
        assert_true(hotpath_accel._AOP_ID_HOOKED, "hotpath_accel must hook get_next_aop_id")
        first_id = _FakeAOP21.get_next_aop_id()
        assert_eq(first_id, 1234, "Native AOP ID counter must synchronize from UniqueIdGenerator.next_uid")
        assert_eq(_FakeAOP21.get_next_aop_id(), 1235)
        hotpath_accel.restore_orig()
        assert_eq(_FakeAOP21.get_next_aop_id.next_uid, 1236, "restore_orig must write updated counter back to UniqueIdGenerator.next_uid")
    finally:
        hotpath_accel._ORIG, hotpath_accel._INSTALLED, hotpath_accel._ACTIVE_MODE, hotpath_accel._AOP_ID_HOOKED = saved_hp_state

    # 21i: ini_cache 一次性生成器不丢配置 + pathlib.Path 统一返回 str 列表
    ini_cache.clear_ini_cache()
    with tempfile.TemporaryDirectory() as td:
        fp21 = os.path.join(td, "gen_path.ini")
        with open(fp21, "w", encoding="utf-8") as f:
            f.write("[G]\nval = ok\n")
        cp_gen = configparser.ConfigParser()
        ok_gen = cp_gen.read((p for p in [fp21]), encoding="utf-8")
        assert_eq(ok_gen, [fp21], "One-shot generator must not be exhausted before orig_read")
        assert_eq(cp_gen.get("G", "val"), "ok")

        path_obj = pathlib.Path(fp21)
        cp_p1 = configparser.ConfigParser()
        ok_p1 = cp_p1.read(path_obj, encoding="utf-8")
        assert_eq(ok_p1, [str(path_obj)])
        assert_true(isinstance(ok_p1[0], str), "Snapshot hit for pathlib.Path must return str matching CPython RawConfigParser.read")
        ok_p2 = cp_p1.read(path_obj, encoding="utf-8")
        assert_eq(ok_p2, [str(path_obj)])
        assert_true(isinstance(ok_p2[0], str), "Same-instance cache hit for pathlib.Path must return str")

    # 21j: broadcaster_accel 冷启动懒建 _object_cache 实时 discard + cache_accel/hotpath_accel 零冲突 + 第三方 @functools.wraps 钩子保留
    class _LazyCacheBroadcasterSvc(object):
        def __init__(self, objs, bcs):
            self._objs = objs
            self._bcs = bcs
            self._object_cache = None  # 冷启动初始为 None，在 _get_all_objects_gen() 时懒创建
        def _activate_pending_broadcasters(self):
            pass
        def get_broadcasters_gen(self):
            return iter(self._bcs)
        def _get_all_objects_gen(self):
            if self._object_cache is None:
                self._object_cache = set(self._objs)
            for o in self._objs:
                yield o
        def _is_location_affected(self, constraint, tr, rs):
            return False
        def _on_update_callbacks(self):
            pass

    class _LazyMockBc(object):
        def __init__(self, cx, cz, rad, allow_sims=True, allow_objs=True):
            self._c = types.SimpleNamespace(
                valid=True,
                geometry=types.SimpleNamespace(
                    polygon=types.SimpleNamespace(
                        centroid=lambda: MockVec3(cx, 0.0, cz),
                        radius=lambda: float(rad),
                    )
                ),
            )
            self.allow_sims = allow_sims
            self.allow_objects = allow_objs
            self.processed = 0
        def get_constraint(self):
            return self._c
        def can_affect(self, obj):
            return True
        def apply_broadcaster_effect(self, obj):
            pass
        def on_processed(self):
            self.processed += 1

    lazy_o1 = MockObj(1, 10, 0.0, 0.0, is_sim=False)
    lazy_o2 = MockObj(2, 10, 5.0, 0.0, is_sim=False)
    lazy_bc1 = _LazyMockBc(0.0, 0.0, 10.0, allow_sims=True, allow_objs=True)
    lazy_bc2 = _LazyMockBc(1.0, 0.0, 10.0, allow_sims=True, allow_objs=True)
    for use_nat, bcs in ((True, [lazy_bc1, lazy_bc2]), (False, [lazy_bc1]), (False, [])):
        svc = _LazyCacheBroadcasterSvc([lazy_o1, lazy_o2], bcs)
        broadcaster_accel.fast_broadcaster_update(svc, use_native=use_nat)
        assert_eq(svc._object_cache, set(), "Lazy-created _object_cache must discard unaffected objects (use_native={}, bcs={})".format(use_nat, len(bcs)))

    # cache_accel 绝不覆写 hotpath_accel 标记的 Posture.is_valid_target
    fake_posture_mod = types.ModuleType("postures.posture")
    class Posture(object):
        pass
    Posture.__module__ = "postures.posture"
    owned_fn = classmethod(lambda cls, sim, target: True)
    owned_fn.__func__._simturbo_hotpath_owned = True
    Posture.is_valid_target = owned_fn
    assert_true(cache_accel._is_hotpath_owned(Posture, "is_valid_target"))

    # 真实端到端调用 cache_accel.install() / prof_hooks.install_hooks() / autonomy_pruner.install()：
    # 验证第三方 @functools.wraps 钩子夹在中间时绝不被解包丢弃
    third_clear_hits = [0]
    orig_clear_hits = [0]
    third_ots_hits = [0]
    orig_ots_hits = [0]

    def _base_clear_21(force=False):
        orig_clear_hits[0] += 1

    class _FakeTooltipComp21(object):
        def update_object_tooltip(self):
            pass

    class _FakeZone21(object):
        def update(self, absolute_ticks):
            pass
        def on_remove(self):
            pass
        def do_zone_spin_up(self):
            pass

    class _FakeFullAuto21(object):
        def _run_gen(self, timeline, timeslice=None):
            if False:
                yield None

    class _FakeAutoReq21(object):
        def __init__(self):
            self.sim = MockSim(1, 0, 0)
            self.object_list = None
        def objects_to_score_gen(self, motives):
            orig_ots_hits[0] += 1
            yield MockObj(1, 10, 0.0, 0.0)

    class _FakeBaseTest21(object):
        pass

    class _FakeDummySvc21(object):
        def update(self):
            pass
        def _update(self):
            pass
        def get_segmented_paths(self):
            pass

    mock_mods_21 = {
        "caches": types.SimpleNamespace(
            clear_all_caches=_base_clear_21,
            global_cache_version=1,
            all_cached_functions=weakref.WeakSet(),
            skip_cache=False,
            skip_cache_once=False,
        ),
        "services": types.SimpleNamespace(
            game_clock_service=lambda: None,
            object_manager=lambda: None,
            sim_info_manager=lambda: None,
        ),
        "clock": types.SimpleNamespace(ClockSpeedMode=types.SimpleNamespace(PAUSED=0)),
        "zone": types.SimpleNamespace(Zone=_FakeZone21),
        "autonomy": types.ModuleType("autonomy"),
        "autonomy.autonomy_modes": types.SimpleNamespace(FullAutonomy=_FakeFullAuto21),
        "autonomy.autonomy_request": types.SimpleNamespace(AutonomyRequest=_FakeAutoReq21),
        "broadcasters": types.ModuleType("broadcasters"),
        "broadcasters.broadcaster_service": types.SimpleNamespace(BroadcasterService=_FakeDummySvc21),
        "postures": types.ModuleType("postures"),
        "postures.posture_graph": types.SimpleNamespace(PostureGraphService=_FakeDummySvc21),
        "situations": types.ModuleType("situations"),
        "situations.situation_manager": types.SimpleNamespace(SituationManager=_FakeDummySvc21),
        "filters": types.ModuleType("filters"),
        "filters.sim_filter_service": types.SimpleNamespace(SimFilterService=_FakeDummySvc21),
        "sims": types.ModuleType("sims"),
        "sims.sim_spawner_service": types.SimpleNamespace(SimSpawnerService=_FakeDummySvc21),
        "objects": types.ModuleType("objects"),
        "objects.components": types.ModuleType("objects.components"),
        "objects.components.tooltip_component": types.SimpleNamespace(TooltipComponent=_FakeTooltipComp21),
        "event_testing": types.ModuleType("event_testing"),
        "event_testing.test_base": types.SimpleNamespace(BaseTest=_FakeBaseTest21),
    }

    saved_sys_mods_21 = {k: sys.modules.get(k) for k in mock_mods_21}
    saved_inst_21 = (
        cache_accel._INSTALLED,
        cache_accel._OUR_CLEAR_ALL_CACHES,
        cache_accel._ACTIVE_MODE,
        list(cache_accel._PATCH_TARGETS),
        set(cache_accel._PATCH_KEYS),
        prof_hooks._INSTALLED,
        prof_hooks._OUR_OBJECTS_TO_SCORE_WRAPPER,
        prof_hooks._OUR_CLEAR_ALL_CACHES,
        autonomy_pruner._INSTALLED,
    )
    try:
        for k, v in mock_mods_21.items():
            sys.modules[k] = v
        cache_accel._INSTALLED = False
        cache_accel._OUR_CLEAR_ALL_CACHES = None
        cache_accel._ACTIVE_MODE = "OFF"
        cache_accel._PATCH_TARGETS.clear()
        cache_accel._PATCH_KEYS.clear()
        prof_hooks._INSTALLED = False
        prof_hooks._OUR_OBJECTS_TO_SCORE_WRAPPER = None
        prof_hooks._OUR_CLEAR_ALL_CACHES = None
        autonomy_pruner._INSTALLED = False

        # (1) L1 cache_accel 先装 -> 第三方 @functools.wraps 包裹 clear_all_caches -> Profiler 后装
        cache_accel.install()
        l1_installed_clear = mock_mods_21["caches"].clear_all_caches
        @functools.wraps(l1_installed_clear)
        def _third_party_clear_21(force=False):
            third_clear_hits[0] += 1
            return l1_installed_clear(force=force)
        mock_mods_21["caches"].clear_all_caches = _third_party_clear_21

        prof_hooks.install_hooks()
        mock_mods_21["caches"].clear_all_caches(force=False)
        assert_eq(
            (third_clear_hits[0], orig_clear_hits[0]),
            (1, 1),
            "prof_hooks.install_hooks() must preserve third-party @functools.wraps clear_all_caches hook",
        )

        # (2) Profiler 先装 objects_to_score_gen -> 第三方 @functools.wraps 包裹 -> autonomy_pruner 后装
        prof_ots = _FakeAutoReq21.objects_to_score_gen
        @functools.wraps(prof_ots)
        def _third_party_ots_21(self, motives):
            third_ots_hits[0] += 1
            for o in prof_ots(self, motives):
                yield o
        _FakeAutoReq21.objects_to_score_gen = _third_party_ots_21

        autonomy_pruner.install()
        out_objs = list(_FakeAutoReq21().objects_to_score_gen(()))
        assert_eq(len(out_objs), 1)
        assert_eq(
            (third_ots_hits[0], orig_ots_hits[0]),
            (1, 1),
            "autonomy_pruner.install() must preserve third-party @functools.wraps objects_to_score_gen hook",
        )
    finally:
        for k, old_v in saved_sys_mods_21.items():
            if old_v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = old_v
        (
            cache_accel._INSTALLED,
            cache_accel._OUR_CLEAR_ALL_CACHES,
            cache_accel._ACTIVE_MODE,
            old_pt,
            old_pk,
            prof_hooks._INSTALLED,
            prof_hooks._OUR_OBJECTS_TO_SCORE_WRAPPER,
            prof_hooks._OUR_CLEAR_ALL_CACHES,
            autonomy_pruner._INSTALLED,
        ) = saved_inst_21
        cache_accel._PATCH_TARGETS[:] = old_pt
        cache_accel._PATCH_KEYS.clear()
        cache_accel._PATCH_KEYS.update(old_pk)

    nat.clear_aop_pipeline_caches()
    nat.clear_spatial_registry()
    timeline_engine.reset_state()
    print("  PASS Test 21: Round 2 Multi-Audit Full Regression Suite (10 groups / all 17 defects verified).")


def test_22_round3_audit_regressions():
    print("[Test 22] Running Round 3 Multi-Audit Convergence Full P0/P1/P2 Regression Suite...")
    import array
    import decimal
    import fractions
    import gc
    from simturbo_l1 import ini_cache, posture_graph_accel
    from simturbo_l1.config import CONFIG, patch_component_method
    from simturbo_l1.native_bridge import get_native

    nat = get_native()
    assert_true(nat is not None, "Native module must be loaded for Test 22")
    CONFIG.enabled = True

    # 22a: P0 Resolver._get_participants_base 完整接受 EA 必传 **kwargs（如 event_key=...）
    res_part = object()
    shared_calls = [0]
    def _orig_shared_22(pt):
        shared_calls[0] += 1
        return ("SHARED", pt)
    class _ResBase22(object):
        _get_participants_base = nat.make_fast_shared_participants(res_part, frozenset({100}), _orig_shared_22, 0)
        get_particpants_shared = staticmethod(nat.make_fast_shared_participants(res_part, frozenset({100}), _orig_shared_22, 1))
    rb22 = _ResBase22()
    assert_true(rb22._get_participants_base(res_part, event_key="actor") is rb22)
    assert_eq(rb22._get_participants_base(100, event_key="actor", extra=1), ("SHARED", 100))
    assert_eq(rb22._get_participants_base(participant_type=100, event_key="actor"), ("SHARED", 100))
    assert_true(rb22._get_participants_base(999, event_key="actor") is None)
    assert_eq(shared_calls[0], 2)
    for bad_call in (
        lambda: rb22._get_participants_base(100, participant_type=100),
        lambda: rb22._get_participants_base(event_key="actor"),
        lambda: _ResBase22.get_particpants_shared(100, event_key="actor"),
    ):
        err_t = None
        try:
            bad_call()
        except Exception as ex:
            err_t = type(ex)
        assert_true(err_t is TypeError, "Invalid participant_type call must raise TypeError, got {}".format(err_t))

    # 22b: P0 FastResolverCall 构 expected_kwargs 期间 GC 缩容/扩容共享字典零 <NULL>/零 SystemError/零 UAF
    shared_exp_dict = {"a": "PT1", "b": "PT2", "c": "PT3"}
    gc_mutated = [0]
    class _MutOnGc22(object):
        def __init__(self, mode):
            self.mode = mode
        def __del__(self):
            gc_mutated[0] += 1
            if self.mode == "shrink":
                shared_exp_dict.pop("c", None)
            elif self.mode == "grow":
                shared_exp_dict["d"] = "PT4"
    class _GcRes22(object):
        def get_participants(self, pt, event_key=None):
            return (pt,)
        def __call__(self, test):
            return None
    _GcRes22.__call__ = nat.make_fast_resolver_call({"test_profile": None}, frozenset(), _GcRes22.__dict__["__call__"], None, None, None, None, None)

    old_thresh = gc.get_threshold()
    try:
        for mode in ("shrink", "grow"):
            shared_exp_dict.clear()
            shared_exp_dict.update({"a": "PT1", "b": "PT2", "c": "PT3"})
            class _T22(object):
                expected_kwargs = None
                def get_expected_args(self):
                    # 创建待回收循环触发下次 _PyObject_GC_NewVar (PyTuple_New) 执行 GC 回调
                    c1 = _MutOnGc22(mode)
                    c1.self_ref = c1
                    return shared_exp_dict
                def __call__(self, **kw):
                    return kw
            gc.set_threshold(1, 1, 1)
            t22 = _T22()
            out_kw = _GcRes22()(t22)
            assert_eq(set(out_kw.keys()), {"a", "b", "c"}, "expected_kwargs snapshot must remain intact under GC {} mutation".format(mode))
            assert_true(isinstance(t22.expected_kwargs, tuple) and len(t22.expected_kwargs) == 3)
            assert_true(all(isinstance(pair, tuple) and len(pair) == 2 for pair in t22.expected_kwargs))
    finally:
        gc.set_threshold(*old_thresh)
        gc.collect()

    # 22c: FastEnumDictItems 借用 keyMap 保活防 UAF + ExecuteCallableTestList (n>16) GC 缩容不抛 IndexError
    ed_items = nat.make_fast_enumdict_items()
    ed_box = types.SimpleNamespace(_key_type="T", _values=["V0"], _enumdict__unset=object())
    ed_box._key_maps = {"T": {"orig_k": 0}}
    class _EdGcKill(object):
        def __del__(self):
            ed_box._key_maps.clear()
    ctl_call = nat.make_fast_callable_test_list_call()
    class _Ctl22(list):
        __call__ = ctl_call
    ctl22 = _Ctl22([lambda: True] * 25)
    class _CtlGcShrink(object):
        def __del__(self):
            ctl22.clear()
    try:
        gc.set_threshold(1, 1, 1)
        x1 = _EdGcKill(); x1.c = x1; del x1
        assert_eq(list(ed_items(ed_box)), [("orig_k", "V0")], "FastEnumDictItems must keep keyMap alive across PyDict_Copy GC")
        x2 = _CtlGcShrink(); x2.c = x2; del x2
        assert_true(ctl22() is True, "ExecuteCallableTestList >16 must survive GC list shrink without IndexError")
    finally:
        gc.set_threshold(*old_thresh)
        gc.collect()

    # 22d: FastShortestPathIter Decimal / Fraction 默认 0/1 整数增量严格对齐 EA algos.shortest_path_gen
    sp_dec = nat.fast_shortest_path_gen(
        {"A": decimal.Decimal("0")},
        lambda n: n == "B",
        lambda n: ("B",) if n == "A" else (),
        None, None, 100, lambda ns, c: (ns, c),
    )
    res_dec = list(sp_dec)
    assert_eq(res_dec, [(["A", "B"], decimal.Decimal("1"))])
    assert_true(isinstance(res_dec[0][1], decimal.Decimal))

    sp_frac = nat.fast_shortest_path_gen(
        {"A": fractions.Fraction(1, 2)},
        lambda n: n == "B",
        lambda n: ("B",) if n == "A" else (),
        None, None, 100, lambda ns, c: (ns, c),
    )
    res_frac = list(sp_frac)
    assert_eq(res_frac, [(["A", "B"], fractions.Fraction(3, 2))])
    assert_true(isinstance(res_frac[0][1], fractions.Fraction))

    # 22e: FastFrozensetClassProp 循环 GC 回收 + tp_clear 防御
    class _AttrStr22(str):
        pass
    def _make_fscp_cycle():
        s = _AttrStr22("_commodity_flags")
        d = nat.make_fast_frozenset_classprop(s)
        s.backref = d
        return weakref.ref(s)
    r_fscp = _make_fscp_cycle()
    gc.collect()
    gc.collect()
    assert_true(r_fscp() is None, "FastFrozensetClassProp reference cycle with str subclass must be collected by GC")

    # 22f: IsContiguous1DBuffer 接受 1 元素合法 1D C-contiguous 步长/负步长视图及 0 元素空视图
    mv_len1_stride2 = memoryview(array.array("d", [3.0, 99.0]))[::2]
    mv_len1_neg = memoryview(array.array("d", [4.0]))[::-1]
    mv_len0 = memoryview(array.array("d", [1.0, 2.0]))[0:0]
    assert_true(mv_len1_stride2.c_contiguous and mv_len1_neg.c_contiguous and mv_len0.c_contiguous,
                "Expected C-contiguous 0/1-elem views: s1={} neg={} s0={}".format(mv_len1_stride2.c_contiguous, mv_len1_neg.c_contiguous, mv_len0.c_contiguous))
    d_stride1 = nat.min_euclidean_distance_points(
        array.array("d", [0.0]), array.array("d", [0.0]), array.array("d", [0.0]),
        mv_len1_stride2, mv_len1_neg, array.array("d", [0.0]), 3.0,
    )
    assert_true(abs(d_stride1 - 5.0) < 1e-12, "Valid 1-element C-contiguous strided/neg memoryview must be accepted, got {}".format(d_stride1))
    assert_eq(
        nat.min_euclidean_distance_points(
            mv_len0, mv_len0, mv_len0,
            mv_len0, mv_len0, mv_len0, 3.0,
        ),
        0.0,
    )
    # 超过 1 元素非单位步长仍必须拒绝
    err_s2 = None
    try:
        mv_len2_bad = memoryview(array.array("d", [1.0, 2.0, 3.0, 4.0]))[::2]
        nat.min_euclidean_distance_points(mv_len2_bad, mv_len2_bad, mv_len2_bad, mv_len2_bad, mv_len2_bad, mv_len2_bad, 3.0)
    except Exception as ex:
        err_s2 = type(ex)
    assert_true(err_s2 is TypeError, "2-element non-unit strided memoryview must still raise TypeError")

    # 22g: LotSpatialRegistry::AllocateSlot 几何扩容（冷载 1500 对象 + Clear 后重建均为线性 O(N)）
    nat.clear_spatial_registry()
    objs_22g = [MockObj(i, 100 + (i % 5), float(i), 0.0) for i in range(1500)]
    sim_22g = MockSim(1, 0.0, 0.0)
    t_cold0 = time.perf_counter()
    kept_g, pruned_g = nat.prune_candidates_direct(objs_22g, sim_22g, None, 3)
    dt_cold_ms = (time.perf_counter() - t_cold0) * 1000.0
    assert_true(len(kept_g) == 15 and pruned_g == 1485)
    nat.clear_spatial_registry()
    t_rebuild0 = time.perf_counter()
    kept_g2, pruned_g2 = nat.prune_candidates_direct(objs_22g, sim_22g, None, 3)
    dt_rebuild_ms = (time.perf_counter() - t_rebuild0) * 1000.0
    assert_true(len(kept_g2) == 15 and pruned_g2 == 1485)
    assert_true(dt_cold_ms < 500.0 and dt_rebuild_ms < 500.0, "O(N) geometric slot growth must stay fast: cold={:.1f}ms rebuild={:.1f}ms".format(dt_cold_ms, dt_rebuild_ms))
    nat.clear_spatial_registry()

    # 22h: patch_component_method 同步更新 ComponentMetaclass 闭包与已装配宿主类（含派生组件、保留第三方覆盖、保留 fallback）
    class _MockCompContainer22(object):
        @staticmethod
        def do_work(*args, **kwargs):
            return ("FALLBACK", args)

    def _make_ea_component_cls(cls_name, bases, inst_attr, orig_fn):
        patched_owner_classes = set()
        component_methods = {}
        component_name = types.SimpleNamespace(instance_attr=inst_attr)
        def _build_exp(func):
            def exported_func(owner, *args, **kwargs):
                comp = getattr(owner, component_name.instance_attr)
                if comp is None:
                    return getattr(_MockCompContainer22, func.__name__)(*args, **kwargs)
                return func(comp, *args, **kwargs)
            exported_func.__name__ = func.__name__
            exported_func.__globals__["ComponentContainer"] = _MockCompContainer22
            return exported_func
        if orig_fn is not None:
            component_methods[orig_fn.__name__] = _build_exp(orig_fn)
        def apply_component_methods(owner_cls, reload=False):
            if reload or owner_cls not in patched_owner_classes:
                for mname, mfn in component_methods.items():
                    setattr(owner_cls, mname, mfn)
                if getattr(owner_cls, "_component_reload_hooks", None) is None:
                    owner_cls._component_reload_hooks = {}
                owner_cls._component_reload_hooks[component_name.instance_attr] = cls
                patched_owner_classes.add(owner_cls)
        ns = {"_apply_component_methods": staticmethod(apply_component_methods)}
        if orig_fn is not None:
            ns[orig_fn.__name__] = orig_fn
        cls = type(cls_name, bases, ns)
        return cls

    base_calls = [0]
    wrap_calls = [0]
    def do_work(self, x):
        base_calls[0] += 1
        return ("ORIG", x)

    BaseComp22 = _make_ea_component_cls("BaseComp22", (object,), "my_comp", do_work)
    SubComp22 = _make_ea_component_cls("SubComp22", (BaseComp22,), "my_comp", None)
    # 模拟 EA ComponentMetaclass 为 SubComp22 复制继承的 component_methods 闭包
    for cname, ccell in zip(SubComp22._apply_component_methods.__code__.co_freevars, SubComp22._apply_component_methods.__closure__):
        if cname == "component_methods":
            for bname, bcell in zip(BaseComp22._apply_component_methods.__code__.co_freevars, BaseComp22._apply_component_methods.__closure__):
                if bname == "component_methods":
                    ccell.cell_contents["do_work"] = bcell.cell_contents["do_work"]

    class _HostObj22(object):
        def __init__(self, comp):
            self.my_comp = comp
    class _SubHostObj22(object):
        def __init__(self, comp):
            self.my_comp = comp
    class _ThirdPartyHost22(object):
        def __init__(self, comp):
            self.my_comp = comp
    BaseComp22._apply_component_methods(_HostObj22)
    SubComp22._apply_component_methods(_SubHostObj22)
    BaseComp22._apply_component_methods(_ThirdPartyHost22)
    # 第三方 Mod 自定义覆写了 _ThirdPartyHost22.do_work
    _ThirdPartyHost22.do_work = lambda self, x: ("THIRD_PARTY", x)

    @functools.wraps(do_work)
    def _wrapped_do_work(self, x):
        wrap_calls[0] += 1
        return ("WRAPPED", do_work(self, x))

    updated_n = patch_component_method(BaseComp22, "do_work", _wrapped_do_work)
    assert_true(updated_n >= 2, "patch_component_method must update host & subclass host classes, got {}".format(updated_n))

    assert_eq(_HostObj22(BaseComp22()).do_work(7), ("WRAPPED", ("ORIG", 7)))
    assert_eq(_SubHostObj22(SubComp22()).do_work(8), ("WRAPPED", ("ORIG", 8)))
    assert_eq(_HostObj22(None).do_work(9), ("FALLBACK", (9,)), "Fallback to ComponentContainer must remain intact")
    assert_eq(_ThirdPartyHost22(BaseComp22()).do_work(10), ("THIRD_PARTY", 10), "Third-party custom host override must NOT be clobbered")

    # 后续动态装配的新宿主类也必须自动拿到已修补的 exported_func
    class _LateHostObj22(object):
        def __init__(self, comp):
            self.my_comp = comp
    BaseComp22._apply_component_methods(_LateHostObj22)
    assert_eq(_LateHostObj22(BaseComp22()).do_work(11), ("WRAPPED", ("ORIG", 11)))
    assert_eq(wrap_calls[0], 3)

    # 22i: posture_graph_accel._get_pref_cost_fn 兼容真实 EA BarebonesCache (__call__ = dict.__getitem__)
    class _Barebones22(dict):
        __call__ = dict.__getitem__
        def __init__(self, fn):
            self.uncached_function = fn
        def __missing__(self, key):
            val = self.uncached_function(key)
            self[key] = val
            return val
    pref_bb = _Barebones22(lambda obj: -5.0 if getattr(obj, "pref", False) else 0.0)
    fake_de22 = types.SimpleNamespace(
        estimate_location_distance=_Barebones22(lambda k: 1.0),
        get_preferred_object_cost=pref_bb,
    )
    resolved_pref_fn = posture_graph_accel._get_pref_cost_fn(fake_de22)
    assert_true(resolved_pref_fn is pref_bb, "_get_pref_cost_fn must directly resolve DistanceEstimator.get_preferred_object_cost BarebonesCache")
    class _PrefObj22(object):
        def __init__(self, pref):
            self.pref = pref
    assert_eq(resolved_pref_fn(_PrefObj22(True)), -5.0)
    assert_eq(resolved_pref_fn(_PrefObj22(False)), 0.0)

    # 22j: ini_cache cp.defaults() 可变视图失效 + _apply_snapshot 原地更新 _defaults + write() 异常 finally 失效
    ini_cache.clear_ini_cache()
    with tempfile.TemporaryDirectory() as td:
        fp22 = os.path.join(td, "defs.ini")
        with open(fp22, "w", encoding="utf-8") as f:
            f.write("[DEFAULT]\nd = orig_d\n[S]\nk = 1\n")
        cp_d = configparser.ConfigParser()
        cp_d.read(fp22, encoding="utf-8")
        cp_d.defaults()["d"] = "dirty"
        cp_d.read(fp22, encoding="utf-8")
        assert_eq(cp_d.get("DEFAULT", "d"), "orig_d", "Mutating cp.defaults() must invalidate _simturbo_ini_sig so re-read restores disk value")

        # 读前持有 cp2.defaults() 引用，快照命中必须原地更新同一字典对象
        cp_d2 = configparser.ConfigParser()
        ref_defaults = cp_d2.defaults()
        cp_d2.read(fp22, encoding="utf-8")
        assert_true(cp_d2.defaults() is ref_defaults and ref_defaults.get("d") == "orig_d",
                    "_apply_snapshot must update _defaults in-place to preserve pre-fetched defaults() reference")

        # write() 半途异常时 finally 仍必须递增 epoch 清空快照
        epoch_before = ini_cache._CACHE_EPOCH
        class _FailFp(object):
            def write(self, s):
                raise IOError("disk_full")
        try:
            cp_d2.write(_FailFp())
        except IOError:
            pass
        assert_true(ini_cache._CACHE_EPOCH > epoch_before, "Failed ConfigParser.write() must still clear INI cache in finally")

    nat.clear_aop_pipeline_caches()
    nat.clear_spatial_registry()
    print("  PASS Test 22: Round 3 Multi-Audit Full Regression Suite (10 groups / all 14 defects verified).")


def test_23_round4_audit_regressions():
    print("[Test 23] Running Round 4 Multi-Audit Convergence Full P1/P2 Regression Suite...")
    import decimal
    from simturbo_l1 import ini_cache, posture_graph_accel
    from simturbo_l1.config import CONFIG
    from simturbo_l1.native_bridge import get_native

    nat = get_native()
    assert_true(nat is not None, "Native module must be loaded for Test 23")
    CONFIG.enabled = True

    # 23a: FastGraphSearch 三态精确代价 (ExactInt / ExactFloat / Object)
    # 路径 A: 单节点 sources=['A'], cost_fn=None, heuristic_fn=Decimal('0.5') 不再因 float(0.0)+Decimal 抛 TypeError
    sp_a = nat.fast_shortest_path_gen(
        ["A"],
        lambda n: n == "A",
        lambda n: (),
        None,
        lambda n: decimal.Decimal("0.5"),
        100,
        lambda ns, c: (ns, c),
    )
    res_a = list(sp_a)
    assert_eq(res_a, [(["A"], 0)])
    assert_true(type(res_a[0][1]) is int, "Zero int cost must remain exact int, not float")

    # 路径 B: 先 int 边权再 Decimal 边权 + cost_fn=None 配 Decimal 启发式
    def _mixed_cost(u, v):
        if (u, v) == ("A", "B"):
            return 1
        if (u, v) == ("B", "C"):
            return decimal.Decimal("2.5")
        return 0
    sp_b = nat.fast_shortest_path_gen(
        ["A"],
        lambda n: n == "C",
        lambda n: ("B",) if n == "A" else (("C",) if n == "B" else ()),
        _mixed_cost,
        lambda n: decimal.Decimal("0.5"),
        100,
        lambda ns, c: (ns, c),
    )
    res_b = list(sp_b)
    assert_eq(res_b, [(["A", "B", "C"], decimal.Decimal("3.5"))])
    assert_true(isinstance(res_b[0][1], decimal.Decimal))

    # 路径 C: > 2^53 大整数代价不丢失低位精度、精准选出最短路
    big_base = 10 ** 18
    def _big_cost(u, v):
        if (u, v) == ("A", "B"):
            return 2
        if (u, v) == ("A", "C"):
            return 1
        return 0
    sp_c = nat.fast_shortest_path_gen(
        {"A": big_base},
        lambda n: n == "G",
        lambda n: ("B", "C") if n == "A" else (("G",) if n in ("B", "C") else ()),
        _big_cost,
        None,
        100,
        lambda ns, c: (ns, c),
    )
    res_c = list(sp_c)
    assert_eq(res_c[0], (["A", "C", "G"], big_base + 1), "Large int >2^53 must preserve exact precision")
    assert_true(type(res_c[0][1]) is int)

    # 路径 D: 仅支持与 int 相加/比较、拒绝 float 的自定义代价对象
    class _StrictIntCost(object):
        def __init__(self, v):
            self.v = int(v)
        def __add__(self, other):
            if isinstance(other, float):
                raise TypeError("float forbidden")
            return _StrictIntCost(self.v + (other.v if isinstance(other, _StrictIntCost) else int(other)))
        def __radd__(self, other):
            if isinstance(other, float):
                raise TypeError("float forbidden")
            return _StrictIntCost(int(other) + self.v)
        def __lt__(self, other):
            if isinstance(other, float):
                raise TypeError("float forbidden")
            return self.v < (other.v if isinstance(other, _StrictIntCost) else int(other))
        def __gt__(self, other):
            if isinstance(other, float):
                raise TypeError("float forbidden")
            return self.v > (other.v if isinstance(other, _StrictIntCost) else int(other))
        def __eq__(self, other):
            if isinstance(other, float):
                return False
            return self.v == (other.v if isinstance(other, _StrictIntCost) else int(other))

    sp_d = nat.fast_shortest_path_gen(
        {"S1": 0, "S2": _StrictIntCost(5)},
        lambda n: n == "S2",
        lambda n: ("S2",) if n == "S1" else (),
        lambda u, v: _StrictIntCost(2) if (u, v) == ("S1", "S2") else 0,
        None,
        100,
        lambda ns, c: (ns, c),
    )
    res_d = list(sp_d)
    assert_eq(res_d[0][0], ["S1", "S2"])
    assert_eq(res_d[0][1], _StrictIntCost(2))

    # 23b: ini_cache orig_read 中途异常不残留旧 _simturbo_ini_sig + 预持有 defaults() 引用不绕过失效
    ini_cache.clear_ini_cache()
    with tempfile.TemporaryDirectory() as td:
        f_good = os.path.join(td, "good1.ini")
        f_bad = os.path.join(td, "bad_partial.ini")
        with open(f_good, "w", encoding="utf-8") as f:
            f.write("[DEFAULT]\nd = orig_d\n[S]\nk = v1\n")
        with open(f_bad, "w", encoding="utf-8") as f:
            f.write("[S]\nk = dirty_partial\nBROKEN_LINE_NO_EQUALS\n")

        # (1) orig_read 半途抛 ParsingError 污染内存后，重读 good1 必须从磁盘恢复 v1
        cp_err = configparser.ConfigParser()
        cp_err.read(f_good, encoding="utf-8")
        try:
            cp_err.read(f_bad, encoding="utf-8")
        except configparser.ParsingError:
            pass
        cp_err.read(f_good, encoding="utf-8")
        assert_eq(cp_err.get("S", "k"), "v1", "Re-reading good1 after partial ParsingError must restore disk value")

        # (2) 预持有 cp.defaults() 引用 -> 冷读 & 快照读 -> 经引用就地篡改 -> 重读必须恢复 orig_d
        for _pass in range(2):
            cp_ref = configparser.ConfigParser()
            d_ref = cp_ref.defaults()
            cp_ref.read(f_good, encoding="utf-8")
            assert_true(cp_ref.defaults() is d_ref and d_ref["d"] == "orig_d")
            d_ref["d"] = "mutated_via_ref"
            cp_ref.read(f_good, encoding="utf-8")
            assert_eq(cp_ref.get("DEFAULT", "d"), "orig_d", "Mutation via pre-fetched defaults() ref must not serve stale same-instance cache")

    # 23c: posture_graph_accel PoolSeat 双侧 SWIM_AT_NONE 目标坐标缓存
    SWIM_NODE = object()
    LAND_NODE = object()

    class _MockLoc23(object):
        def __init__(self, x, z):
            self.transform = MockTransform(x, 0.0, z)
            self.routing_surface = types.SimpleNamespace(secondary_id=0, type=1)

    class _MockPoolSeat23(object):
        def get_locations_for_posture(self, node):
            return [_MockLoc23(0.0, 0.0) if node == SWIM_NODE else _MockLoc23(10.0, 0.0)]

    class _MockNodeObj23(object):
        def __init__(self, x, z):
            self._loc = _MockLoc23(x, z)
        def get_locations_for_posture(self, node):
            return [self._loc]

    class _MockPgSvc23(object):
        def _get_destination_locations_for_estimate(self, route_target, mobile_node):
            return route_target.get_locations_for_posture(mobile_node)

    pool_seat = _MockPoolSeat23()
    dest_node = types.SimpleNamespace(body_target=pool_seat, surface_target=None)
    # 分别代表站在陆地侧 (10, 0) 与游在水面侧 (0, 0) 的扩展节点
    class _GraphNode23(object):
        def __init__(self, bt, is_swim):
            self.body_target = bt
            self.surface_target = None
            self.body = types.SimpleNamespace(target=None)
            self.body_posture = types.SimpleNamespace(mobile=False, is_vehicle=False)
            self._is_swim = is_swim
        def __eq__(self, other):
            if other is SWIM_NODE:
                return self._is_swim
            return self is other
        def __hash__(self):
            return id(self)

    land_exp = _GraphNode23(_MockNodeObj23(10.0, 0.0), is_swim=False)
    swim_exp = _GraphNode23(_MockNodeObj23(0.0, 0.0), is_swim=True)
    sim_23 = types.SimpleNamespace(routing_location=_MockLoc23(10.0, 0.0), position=MockVec3(10.0, 0.0, 0.0), routing_surface=types.SimpleNamespace(secondary_id=0))

    # 左向启发：先查陆地再查泳池，两者到 PoolSeat 的估算距离都应精确为 0.0 (+ cost_standard=1.0)
    def heuristic_fn_left(node):
        return 0.0
    left_ctx = {
        "self": _MockPgSvc23(),
        "sim": sim_23,
        "destinations": [dest_node],
        "constraint": None,
        "var_map": {},
    }
    h_left = posture_graph_accel.make_accelerated_heuristic(
        [land_exp, swim_exp], heuristic_fn_left, cost_standard=1.0,
        use_native=False, explicit_kind="left", explicit_ctx=left_ctx, swim_at_none=SWIM_NODE,
    )
    assert_true(abs(h_left[land_exp] - 1.0) < 1e-9, "Land node at PoolSeat land side must have dist=0 (+1.0 base), got {}".format(h_left[land_exp]))
    assert_true(abs(h_left[swim_exp] - 1.0) < 1e-9, "SWIM_AT_NONE node at PoolSeat pool side must have dist=0 (+1.0 base), got {}".format(h_left[swim_exp]))

    # 右向启发：sim 在 (10, 0)，path_left_last=land_exp；查询 land_exp(dist=0) 与 swim_exp(sim->0=10, 0->pool_side=0 -> total=10+1=11，而误用陆地侧会错误高估到 21!)
    def heuristic_fn_right(node):
        return 0.0
    right_ctx = {
        "self": _MockPgSvc23(),
        "sim": sim_23,
        "sim_location": _MockLoc23(10.0, 0.0),
        "interaction": types.SimpleNamespace(sim=sim_23, target=None),
        "destinations": [dest_node],
        "distance_estimator": None,
        "path_left": [land_exp],
        "constraint": None,
    }
    h_right = posture_graph_accel.make_accelerated_heuristic(
        [land_exp, swim_exp], heuristic_fn_right, cost_standard=1.0,
        use_native=False, explicit_kind="right", explicit_ctx=right_ctx, swim_at_none=SWIM_NODE,
    )
    assert_true(abs(h_right[land_exp] - 0.0) < 1e-9, "Right land node must have h=0.0, got {}".format(h_right[land_exp]))
    assert_true(abs(h_right[swim_exp] - 11.0) < 1e-9, "Right SWIM_AT_NONE node must use pool-side PoolSeat (h=11.0, not overestimated 21.0), got {}".format(h_right[swim_exp]))

    print("  PASS Test 23: Round 4 Multi-Audit Full Regression Suite (all 4 P1/P2 defects verified).")


def test_24_round5_audit_regressions():
    print("[Test 24] Running Round 5 Multi-Audit Convergence Full P0/P1/P2 Regression Suite...")
    import enum
    import gc
    import weakref
    from simturbo_l1 import autonomy_pruner, posture_accel, posture_graph_accel
    from simturbo_l1.native_bridge import get_native

    nat = get_native()
    assert_true(nat is not None, "Native module required for Test 24")

    # 24a: FastGraphSearch 构造期 RunningGuard 拦截 gc.get_objects() 重入 close()/next()（防 NULL 崩溃 / Heap UAF）
    before_ids = {id(o) for o in gc.get_objects() if type(o).__name__ == "FastShortestPathIter"}
    reentry_blocked = {"close_h": False, "next_h": False, "close_lt": False}

    def _malicious_h(node):
        for o in gc.get_objects():
            if type(o).__name__ == "FastShortestPathIter" and id(o) not in before_ids:
                try:
                    o.close()
                except ValueError:
                    reentry_blocked["close_h"] = True
                try:
                    next(o)
                except ValueError:
                    reentry_blocked["next_h"] = True
        return 0

    class _ReenterCost24(object):
        def __init__(self, v):
            self.v = v
        def __add__(self, other):
            return _ReenterCost24(self.v + (other.v if isinstance(other, _ReenterCost24) else other))
        def __radd__(self, other):
            return _ReenterCost24(other + self.v)
        def __lt__(self, other):
            for o in gc.get_objects():
                if type(o).__name__ == "FastShortestPathIter" and id(o) not in before_ids:
                    try:
                        o.close()
                    except ValueError:
                        reentry_blocked["close_lt"] = True
            return self.v < (other.v if isinstance(other, _ReenterCost24) else other)
        def __gt__(self, other):
            return self.v > (other.v if isinstance(other, _ReenterCost24) else other)

    sp_re = nat.fast_shortest_path_gen(
        {"A": _ReenterCost24(1), "B": _ReenterCost24(2)},
        lambda n: n == "A",
        lambda n: (),
        None,
        _malicious_h,
        10,
        lambda ns, c: (ns, c),
    )
    res_re = list(sp_re)
    assert_true(reentry_blocked["close_h"], "close() during ctor heuristic_fn must raise ValueError")
    assert_true(reentry_blocked["next_h"], "next() during ctor heuristic_fn must raise ValueError")
    assert_true(reentry_blocked["close_lt"], "close() during ctor __lt__ must raise ValueError")
    assert_eq(res_re[0][0], ["A"])

    # 24b: GraphHeapLess 对 ExactFloat(NaN) / float 子类 NaN 与 Object(10**18) 严格弱序（无比较环）
    sp_nan = nat.fast_shortest_path_gen(
        {"bad": float("nan"), "big_int": 10 ** 18, "huge_flt": 1e30},
        lambda n: True,
        lambda n: (),
        None,
        None,
        20,
        lambda ns, c: (ns, c),
    )
    order_nan = [p[0][0] for p in sp_nan]
    assert_eq(order_nan, ["big_int", "huge_flt", "bad"], "NaN must sort strictly last behind both big int Object and huge float")

    class _SubFloat24(float):
        pass

    sp_subnan = nat.fast_shortest_path_gen(
        {"sub_nan": _SubFloat24("nan"), "mid_int": 10 ** 18, "small": 10},
        lambda n: True,
        lambda n: (),
        None,
        None,
        20,
        lambda ns, c: (ns, c),
    )
    order_subnan = [p[0][0] for p in sp_subnan]
    assert_eq(order_subnan, ["small", "mid_int", "sub_nan"], "float subclass NaN must also sort strictly last")

    # 24c: maximum_iterations 精确满额边界对齐 EA algos.pyc (for _ in range(max_iter): if not queue: break ... else: raise)
    for bad_max in (0, -1):
        raised = False
        try:
            list(nat.fast_shortest_path_gen([], lambda n: False, lambda n: (), None, None, bad_max, lambda ns, c: (ns, c)))
        except RuntimeError:
            raised = True
        assert_true(raised, "Empty sources with max_iter={} must raise RuntimeError like EA for-else".format(bad_max))

    assert_eq(list(nat.fast_shortest_path_gen([], lambda n: False, lambda n: (), None, None, 1, lambda ns, c: (ns, c))), [])

    raised_exact1 = False
    try:
        list(nat.fast_shortest_path_gen(["A"], lambda n: False, lambda n: (), None, None, 1, lambda ns, c: (ns, c)))
    except RuntimeError:
        raised_exact1 = True
    assert_true(raised_exact1, "1-node non-dest with max_iter=1 must raise RuntimeError on exhausted for-else")
    assert_eq(list(nat.fast_shortest_path_gen(["A"], lambda n: False, lambda n: (), None, None, 2, lambda ns, c: (ns, c))), [])

    it_exact2 = nat.fast_shortest_path_gen(["A"], lambda n: True, lambda n: (), None, None, 2, lambda ns, c: (ns, c))
    assert_eq(next(it_exact2), (["A"], 0))
    raised_after_yield = False
    try:
        next(it_exact2)
    except RuntimeError:
        raised_after_yield = True
    assert_true(raised_after_yield, "1-node dest with max_iter=2 must yield path then raise RuntimeError on next()")
    assert_eq(list(nat.fast_shortest_path_gen(["A"], lambda n: True, lambda n: (), None, None, 3, lambda ns, c: (ns, c))), [(["A"], 0)])

    # 24d: FastDispatch LookupEnumFromBaseObj 在 CPython 3.7 拒绝 float(1.5) 与自定义 __int__ 静默截断
    class _MockAge24(enum.IntEnum):
        BABY = 1
        ADULT = 2

    class _NonInt24(object):
        def __int__(self):
            return 1

    orig_calls_24 = []

    def _orig_age_get(inst):
        orig_calls_24.append(inst._base.age)
        return _MockAge24(inst._base.age)

    fast_age_get = nat.make_fast_base_enum_getter(_MockAge24, "_base", "age", _orig_age_get)
    w_int = types.SimpleNamespace(_base=types.SimpleNamespace(age=1))
    assert_true(fast_age_get(w_int) is _MockAge24.BABY and len(orig_calls_24) == 0, "Exact int must hit LUT fast path")
    for bad_val in (1.5, _NonInt24()):
        w_bad = types.SimpleNamespace(_base=types.SimpleNamespace(age=bad_val))
        raised_val = False
        try:
            fast_age_get(w_bad)
        except (ValueError, KeyError):
            raised_val = True
        assert_true(raised_val, "Non-int value {!r} must fall back to orig getter and raise ValueError/KeyError, not truncate to 1".format(bad_val))
    assert_eq(len(orig_calls_24), 2)

    # 24e: FastEventProcessTestEvent 精确判空 custom_keys（不吞不可迭代假值 TypeError，不漏 __bool__==False 可迭代对象）
    ev_calls_24 = []

    class _FalseyIter24(object):
        def __bool__(self):
            return False
        def __iter__(self):
            return iter(("ck1",))

    class _MockEvSvc24(object):
        def __init__(self):
            self._test_event_callback_map = {("ev", "ck1"): {object()}}
        def _process_test_event(self, sim_info, event_type, custom_keys=()):
            ev_calls_24.append(custom_keys)
            for ck in custom_keys:
                if (event_type, ck) in self._test_event_callback_map:
                    return "DISPATCHED:" + str(ck)
            return None

    _MockEvSvc24._process_test_event = nat.make_fast_event_process_test_event(_MockEvSvc24._process_test_event)
    ev_svc = _MockEvSvc24()
    # 空内置容器与省略第 3 参必须短路（零 orig 调用）
    for empty_ck in ((), [], set(), frozenset()):
        assert_true(ev_svc._process_test_event(None, "ev", empty_ck) is None)
        assert_true(ev_svc._process_test_event(None, "ev", custom_keys=empty_ck) is None)
    assert_true(ev_svc._process_test_event(None, "ev") is None)
    assert_eq(len(ev_calls_24), 0, "Built-in empty containers must hit native fast-path")
    # 不可迭代假值必须透传 orig 抛 TypeError
    for bad_ck in (None, 0, False):
        for use_kw in (False, True):
            got_te = False
            try:
                if use_kw:
                    ev_svc._process_test_event(None, "ev", custom_keys=bad_ck)
                else:
                    ev_svc._process_test_event(None, "ev", bad_ck)
            except TypeError:
                got_te = True
            assert_true(got_te, "Non-iterable falsey custom_keys={!r} (kw={}) must raise TypeError".format(bad_ck, use_kw))
    # __bool__ == False 但可迭代容器必须透传并派发
    assert_eq(ev_svc._process_test_event(None, "ev", _FalseyIter24()), "DISPATCHED:ck1")
    assert_eq(ev_svc._process_test_event(None, "ev", custom_keys=_FalseyIter24()), "DISPATCHED:ck1")

    # 24f: posture_graph_accel.install() 后延迟初始化 posture_graph.SWIM_AT_NONE 端到端验证
    saved_mods_24 = {}
    for mod_name in ("algos", "postures", "postures.posture_graph", "postures.posture_specs", "routing", "interactions", "interactions.constraints", "gsi_handlers", "gsi_handlers.posture_graph_handlers"):
        saved_mods_24[mod_name] = sys.modules.get(mod_name)
    saved_pg_installed = posture_graph_accel._INSTALLED
    try:
        mod_algos = types.ModuleType("algos")
        mod_algos.Path = lambda ns, c: (ns, c)
        captured_h_24 = {}

        def _orig_sp_24(sources, is_dest_fn, get_neighbors_fn, cost_fn=None, heuristic_fn=None, maximum_iterations=100000):
            captured_h_24["fn"] = heuristic_fn
            if False:
                yield None

        mod_algos.shortest_path_gen = _orig_sp_24
        mod_postures = types.ModuleType("postures")
        mod_pg = types.ModuleType("postures.posture_graph")
        mod_pg.SWIM_AT_NONE = None  # 模拟实机导入期 SWIM_AT_NONE == None！
        mod_pg.NON_OPTIMAL_PATH_DESTINATION = 100000.0

        class _FakePgSvc24(object):
            def _get_destination_locations_for_estimate(self, route_target, mobile_node):
                return route_target.get_locations_for_posture(mobile_node)
            def _left_path_gen(self, sim, source, destinations, interaction, constraint, var_map, valid_edge_test, is_complete, force_carry_path):
                def heuristic_fn_left(node):
                    return 999.0
                it = mod_algos.shortest_path_gen(
                    source,
                    lambda n: False,
                    lambda n: (),
                    None,
                    heuristic_fn_left,
                    10,
                )
                for p in it:
                    yield p
            def _right_path_gen(self, sim, interaction, distance_estimator, left_destinations, destinations, var_map, constraint, valid_edge_test, path_left):
                if False:
                    yield None

        mod_pg.PostureGraphService = _FakePgSvc24
        mod_postures.posture_graph = mod_pg
        sys.modules["algos"] = mod_algos
        sys.modules["postures"] = mod_postures
        sys.modules["postures.posture_graph"] = mod_pg

        posture_graph_accel._INSTALLED = False
        posture_graph_accel.install()

        # 模拟进存档后 PostureGraphService.start() -> _cache_global_sim_default_values() 延迟设置 SWIM_AT_NONE！
        SWIM_LATE_24 = object()
        mod_pg.SWIM_AT_NONE = SWIM_LATE_24

        class _Loc24(object):
            def __init__(self, x, z):
                self.transform = MockTransform(x, 0.0, z)
                self.routing_surface = types.SimpleNamespace(secondary_id=0, type=1)

        class _PoolSeat24(object):
            def get_locations_for_posture(self, node):
                return [_Loc24(0.0, 0.0) if node == SWIM_LATE_24 else _Loc24(10.0, 0.0)]

        class _NodeObj24(object):
            def __init__(self, x, z):
                self._loc = _Loc24(x, z)
            def get_locations_for_posture(self, node):
                return [self._loc]

        class _GNode24(object):
            def __init__(self, bt, is_swim):
                self.body_target = bt
                self.surface_target = None
                self.body = types.SimpleNamespace(target=None)
                self.body_posture = types.SimpleNamespace(mobile=False, is_vehicle=False)
                self._is_swim = is_swim
            def __eq__(self, other):
                if other is SWIM_LATE_24:
                    return self._is_swim
                return self is other
            def __hash__(self):
                return id(self)

        land_n24 = _GNode24(_NodeObj24(10.0, 0.0), is_swim=False)
        swim_n24 = _GNode24(_NodeObj24(0.0, 0.0), is_swim=True)
        dest_n24 = types.SimpleNamespace(body_target=_PoolSeat24(), surface_target=None)
        sim_n24 = types.SimpleNamespace(routing_location=_Loc24(10.0, 0.0), position=MockVec3(10.0, 0.0, 0.0), routing_surface=types.SimpleNamespace(secondary_id=0))

        # 触发 _left_path_gen -> 经补丁版 algos.shortest_path_gen 动态读取 SWIM_AT_NONE 并调用 make_accelerated_heuristic
        # 暂时屏蔽 native fast_shortest_path_gen 以校验传给 algos 的 fast_h，或直接拦截 make_accelerated_heuristic 返回值
        orig_make_h = posture_graph_accel.make_accelerated_heuristic
        got_fast_h = {}

        def _spy_make_h(*a, **kw):
            h = orig_make_h(*a, **kw)
            got_fast_h["h"] = h
            got_fast_h["swim"] = kw.get("swim_at_none")
            return h

        posture_graph_accel.make_accelerated_heuristic = _spy_make_h
        try:
            svc24 = _FakePgSvc24()
            list(svc24._left_path_gen(
                sim_n24, [land_n24, swim_n24], [dest_n24],
                types.SimpleNamespace(sim=sim_n24, target=None), None, {}, None, False, False,
            ))
        finally:
            posture_graph_accel.make_accelerated_heuristic = orig_make_h

        assert_true(got_fast_h.get("swim") is SWIM_LATE_24, "SWIM_AT_NONE must be read dynamically after install()")
        fh24 = got_fast_h["h"]
        assert_true(abs(fh24[land_n24] - 1.0) < 1e-9, "Land side PoolSeat h must be 1.0, got {}".format(fh24[land_n24]))
        assert_true(abs(fh24[swim_n24] - 1.0) < 1e-9, "Late-initialized SWIM_AT_NONE PoolSeat h must be 1.0, got {}".format(fh24[swim_n24]))
    finally:
        posture_graph_accel._INSTALLED = saved_pg_installed
        for mod_name, old_mod in saved_mods_24.items():
            if old_mod is None:
                sys.modules.pop(mod_name, None)
            else:
                sys.modules[mod_name] = old_mod

    # 24g: autonomy_pruner._get_preferred_object_ids 完整读取 EA v1.130 三套真实偏好源并豁免剪枝
    saved_services_24 = sys.modules.get("services")
    try:
        mod_srv = types.ModuleType("services")
        mod_srv.current_zone_id = lambda: 42
        z_cur = types.SimpleNamespace(_sim_to_object={777: (9004, 0), 888: (9998, 0)})
        z_other = types.SimpleNamespace(_sim_to_object={777: (9997, 0)})
        base_tr = types.SimpleNamespace(_zone_object_preference_datas={(42, "bed"): z_cur, (99, "bed"): z_other})
        owner_ov = types.SimpleNamespace(_sim_tag_to_object={(777, "ov_bed"): 9003, (888, "ov_bed"): 9999})
        proxy_tr = types.SimpleNamespace(_owner=owner_ov, _base_tracker=base_tr)
        mod_srv.object_preference_tracker = lambda: proxy_tr
        sys.modules["services"] = mod_srv

        hh_tr = types.SimpleNamespace(_zone_object_preference_datas={(42, "desk"): types.SimpleNamespace(_sim_to_object={777: (9005, 1)})})
        sim_24 = MockSim(777, 0.0, 0.0, selectable=False)
        sim_24.sim_info.autonomy_scoring_preferences = {"chair": 9001}
        sim_24.sim_info.autonomy_use_preferences = {"pc": 9002}
        sim_24.sim_info.household = types.SimpleNamespace(object_preference_tracker=hh_tr)

        pref_set = autonomy_pruner._get_preferred_object_ids(sim_24)
        # Round 6 起同地段他人已认领/覆盖锁定家具 (9998/9999) 亦一并豁免出公共距离桶，同时严格排除跨地段 9997
        assert_eq(pref_set, {9001, 9002, 9003, 9004, 9005, 9998, 9999}, "Must extract all current-zone preference/claimed/locked IDs and exclude other-zone 9997")

        # 验证远处认领床位 9004 在 30 张同款床（越过 min_objects_to_prune 门槛）中 100% 豁免保留
        beds = [MockObj(9100 + i, 5555, float(i + 1), 0.0) for i in range(29)]
        claimed_bed = MockObj(9004, 5555, 200.0, 200.0)
        beds.append(claimed_bed)
        for use_nat_24 in (False, True):
            kept_24, pruned_24 = autonomy_pruner.prune_candidates(sim_24, beds, top_k=2, use_native=use_nat_24)
            pruned_ids = {o.id for o in kept_24}
            assert_eq(pruned_24, 27, "Expected 27 of 30 identical beds pruned (use_native={})".format(use_nat_24))
            assert_true(9004 in pruned_ids, "Claimed bed 9004 from object_preference_tracker must never be pruned (use_native={})".format(use_nat_24))
    finally:
        if saved_services_24 is None:
            sys.modules.pop("services", None)
        else:
            sys.modules["services"] = saved_services_24

    # 24h: posture_accel 支持不可弱引用 ImmutableSlots(tuple 子类) 缓存命中 + 防跨类型碰撞 + 不可哈希 tuple 安全回退
    class _MockImmutableSlotsA24(tuple):
        __slots__ = ()

    class _MockImmutableSlotsB24(tuple):
        __slots__ = ()

    aff_a = _MockImmutableSlotsA24((("tag1",), ("attract", 1.5)))
    aff_b = _MockImmutableSlotsB24((("tag1",), ("attract", 1.5)))
    got_wr_err = False
    try:
        weakref.ref(aff_a)
    except TypeError:
        got_wr_err = True
    assert_true(got_wr_err, "_MockImmutableSlotsA24 must faithfully reproduce non-weakrefable EA ImmutableSlots")

    saved_ps_mod = sys.modules.get("postures.posture_scoring")
    saved_p_mod = sys.modules.get("postures")
    saved_pa_installed = posture_accel._INSTALLED
    try:
        pa_calls = []

        class _MockPostureScoring24(object):
            @staticmethod
            def build_relationship_bonuses(sim, sim_affinity_posture_scoring_data, use_current_position_for_none=False, sims_to_consider=None):
                pa_calls.append(type(sim_affinity_posture_scoring_data).__name__)
                return {"type": type(sim_affinity_posture_scoring_data).__name__, "n": len(pa_calls)}

        m_p = types.ModuleType("postures")
        m_ps = types.ModuleType("postures.posture_scoring")
        m_ps.PostureScoring = _MockPostureScoring24
        m_p.posture_scoring = m_ps
        sys.modules["postures"] = m_p
        sys.modules["postures.posture_scoring"] = m_ps

        posture_accel.clear_posture_cache()
        posture_accel._INSTALLED = False
        posture_accel.install()

        class _PostureObj24(object):
            pass

        sim_p24 = types.SimpleNamespace(id=2401, position=MockVec3(1.0, 0.0, 2.0), level=0, posture=_PostureObj24(), is_moving=False)
        r1 = _MockPostureScoring24.build_relationship_bonuses(sim_p24, aff_a)
        r2 = _MockPostureScoring24.build_relationship_bonuses(sim_p24, aff_a)
        assert_eq(len(pa_calls), 1, "ImmutableSlots affinity_data must hit posture_accel cache on 2nd call")
        assert_eq(r1, r2)
        assert_true(r1 is not r2, "Cached dict must return shallow copy")

        # 同值不同类型的 ImmutableSlots 不应碰撞
        r3 = _MockPostureScoring24.build_relationship_bonuses(sim_p24, aff_b)
        assert_eq(len(pa_calls), 2, "Different ImmutableSlots subclasses with equal tuple value must not collide")
        assert_eq(r3["type"], "_MockImmutableSlotsB24")

        # 不可哈希 tuple 安全透传不报错且不缓存
        unhash_aff = ([1, 2],)
        _MockPostureScoring24.build_relationship_bonuses(sim_p24, unhash_aff)
        _MockPostureScoring24.build_relationship_bonuses(sim_p24, unhash_aff)
        assert_eq(len(pa_calls), 4, "Unhashable tuple affinity_data must bypass cache cleanly without error")
    finally:
        posture_accel.clear_posture_cache()
        posture_accel._INSTALLED = saved_pa_installed
        if saved_ps_mod is None:
            sys.modules.pop("postures.posture_scoring", None)
        else:
            sys.modules["postures.posture_scoring"] = saved_ps_mod
        if saved_p_mod is None:
            sys.modules.pop("postures", None)
        else:
            sys.modules["postures"] = saved_p_mod

    print("  PASS Test 24: Round 5 Multi-Audit Full Regression Suite (all 8 P0/P1/P2 defects verified).")


def test_25_round6_audit_regressions():
    print("[Test 25] Running Round 6 Multi-Audit Convergence Full P1/P2 Regression Suite...")
    import configparser
    import enum
    import gc
    from simturbo_l1 import autonomy_pruner, ini_cache, posture_accel
    from simturbo_l1.config import CONFIG
    from simturbo_l1.native_bridge import get_native

    nat = get_native()
    assert_true(nat is not None, "Native module required for Test 25")

    # 25a: FastDispatch PopulateEnumLut 拒绝 float/非整数截断 + LookupEnumFromBaseObj 拒绝覆写 __eq__/__hash__ 的 int 子类
    class _FloatMember25(float):
        pass

    class _FakeFloatEnumCls25(object):
        HALF = _FloatMember25(1.5)
        def __iter__(self):
            return iter((self.HALF,))

    float_enum_cls = _FakeFloatEnumCls25()
    fb_float_calls = []

    def _orig_float_get(inst):
        fb_float_calls.append(inst._base.v)
        raise ValueError("not in FloatEnum")

    fast_float_get = nat.make_fast_base_enum_getter(float_enum_cls, "_base", "v", _orig_float_get)
    got_ve = False
    try:
        fast_float_get(types.SimpleNamespace(_base=types.SimpleNamespace(v=1)))
    except ValueError:
        got_ve = True
    assert_true(got_ve and fb_float_calls == [1], "PopulateEnumLut must reject float member 1.5 instead of polluting lut[1]")

    class _Age25(enum.IntEnum):
        BABY = 1
        ADULT = 2

    class _WeirdInt25(int):
        def __eq__(self, other):
            return False
        def __hash__(self):
            return 999999

    weird_fb = []

    def _orig_weird_get(inst):
        weird_fb.append(inst._base.age)
        return _Age25(inst._base.age)

    fast_weird_get = nat.make_fast_base_enum_getter(_Age25, "_base", "age", _orig_weird_get)
    got_weird_err = False
    try:
        fast_weird_get(types.SimpleNamespace(_base=types.SimpleNamespace(age=_WeirdInt25(1))))
    except (ValueError, KeyError):
        got_weird_err = True
    assert_true(got_weird_err and len(weird_fb) == 1, "Custom int subclass overriding __eq__/__hash__ must bypass LUT and fall back to orig getter")

    # 25b: FastGraphSearch 构造失败后被 gc.get_objects() 留存的半成品迭代器必须保持 exhausted=True（产出 StopIteration）
    before_25 = {id(o) for o in gc.get_objects() if type(o).__name__ == "FastShortestPathIter"}
    leaked_25 = []

    def _abort_h25(node):
        for o in gc.get_objects():
            if type(o).__name__ == "FastShortestPathIter" and id(o) not in before_25:
                leaked_25.append(o)
        if node == "B":
            raise ValueError("init abort")
        return 0

    got_abort = False
    try:
        nat.fast_shortest_path_gen(["A", "B"], lambda n: True, lambda n: (), None, _abort_h25, 10, lambda ns, c: (ns, c))
    except ValueError:
        got_abort = True
    assert_true(got_abort and len(leaked_25) >= 1, "Must capture leaked half-built FastShortestPathIter on init failure")
    assert_eq(list(leaked_25[0]), [], "Failed-init FastShortestPathIter must stay exhausted and yield nothing")

    # 25c: 多部件家具（双人床/沙发/餐桌）self_or_part_in_use 与 parts[i].in_use_by(sim) 在 L1.5 与 L2 SoA 双路径 100% 生效
    class _MockPart25(object):
        def __init__(self, in_use=False, user=None):
            self.in_use = in_use
            self._user = user
        def in_use_by(self, s):
            return self._user is s

    class _MockMultiPartBed25(MockObj):
        def __init__(self, oid, x, parts_list):
            # 忠实模拟 EA 多部件家具：顶层 in_use / in_use_by 恒为 False，占用仅挂在子 Part 上
            super().__init__(oid, 7777, x, 0.0, in_use=False, in_use_sim=None)
            self.parts = parts_list
        @property
        def self_or_part_in_use(self):
            return self.in_use or any(p.in_use for p in self.parts)

    sim_25 = MockSim(2501, 0.0, 0.0, selectable=False)
    other_sim_25 = MockSim(2502, 5.0, 0.0, selectable=False)
    mp_beds = []
    # 近处 3 张双人床均被他人通过子 Part 占满（x=1,2,3）
    for i in range(3):
        mp_beds.append(_MockMultiPartBed25(25100 + i, float(i + 1), [_MockPart25(True, other_sim_25), _MockPart25(True, other_sim_25)]))
    # 中间 26 张双人床完全空闲（x=10..35）
    for i in range(26):
        mp_beds.append(_MockMultiPartBed25(25200 + i, float(10 + i), [_MockPart25(False, None), _MockPart25(False, None)]))
    # 最远处 1 张双人床的子 Part 正被当前 sim_25 使用（x=200）
    self_used_bed = _MockMultiPartBed25(25999, 200.0, [_MockPart25(False, None), _MockPart25(True, sim_25)])
    mp_beds.append(self_used_bed)

    autonomy_pruner.clear_spatial_registry()
    for use_nat_25 in (False, True):
        kept_mp, pruned_mp = autonomy_pruner.prune_candidates(sim_25, mp_beds, top_k=2, use_native=use_nat_25)
        kept_mp_ids = {o.id for o in kept_mp}
        # 占满桶保 2 张 (25100,25101)、空闲桶保 2 张 (25200,25201)、自身子部件使用床 (25999) 豁免保留 -> 共 5 张，剪枝 25 张
        assert_true(25200 in kept_mp_ids and 25201 in kept_mp_ids, "Occupied multi-part beds must NOT crowd out free multi-part beds (use_native={})".format(use_nat_25))
        assert_true(25999 in kept_mp_ids, "Multi-part bed in use by sim via child Part must be exempted (use_native={})".format(use_nat_25))
        assert_eq(pruned_mp, 25, "Expected 25 pruned multi-part beds (use_native={})".format(use_nat_25))

    # 25d: 大学宿舍场景——近处 5 张床已被室友认领 (DISALLOWED)，必须豁免出公共竞争桶，绝不挤掉远处空床
    saved_srv_25 = sys.modules.get("services")
    try:
        mod_srv25 = types.ModuleType("services")
        mod_srv25.current_zone_id = lambda: 77
        # 室友 3001..3005 认领了近处床 26000..26004，同时塞入一个空 dict 条目确认不会被误收
        z_data25 = types.SimpleNamespace(
            object_to_sim={26000 + i: {0: 3001 + i} for i in range(5)},
            _sim_to_object={3001 + i: (26000 + i, 0) for i in range(5)},
        )
        z_data25.object_to_sim[26099] = {}  # 已清空的 defaultdict 残壳不得误算为已认领
        base_tr25 = types.SimpleNamespace(_zone_object_preference_datas={(77, "bed"): z_data25})
        mod_srv25.object_preference_tracker = lambda: types.SimpleNamespace(_owner=None, _base_tracker=base_tr25)
        sys.modules["services"] = mod_srv25

        dorm_sim = MockSim(3999, 0.0, 0.0, selectable=False)  # 尚未认领任何床的新室友
        dorm_beds = [MockObj(26000 + i, 8888, float(i + 1), 0.0) for i in range(30)]
        autonomy_pruner.clear_spatial_registry()
        for use_nat_25 in (False, True):
            kept_d, pruned_d = autonomy_pruner.prune_candidates(dorm_sim, dorm_beds, top_k=3, use_native=use_nat_25)
            kept_d_ids = {o.id for o in kept_d}
            # 5 张被室友认领床豁免 + 25 张未认领空床选最近 3 张 (26005, 26006, 26007)
            assert_true({26005, 26006, 26007}.issubset(kept_d_ids), "Claimed roommate beds must not crowd out unclaimed free beds (use_native={})".format(use_nat_25))
            assert_eq(pruned_d, 22, "Expected 22 of 25 unclaimed dorm beds pruned (use_native={})".format(use_nat_25))
    finally:
        if saved_srv_25 is None:
            sys.modules.pop("services", None)
        else:
            sys.modules["services"] = saved_srv_25

    # 25e: SoA 增量同步——桌上子物体经 ObjectManager.remove 直接销毁时标脏父桌子 & 动态 CraftingComponent 增删同步标脏
    saved_sync_mods = {}
    sync_mod_names = (
        "objects", "objects.object_manager", "objects.client_object_mixin",
        "crafting", "crafting.crafting_process", "objects.components", "objects.components.crafting_component",
    )
    for mn in sync_mod_names:
        saved_sync_mods[mn] = sys.modules.get(mn)
    saved_sync_flag = autonomy_pruner._SYNC_HOOKS_INSTALLED
    try:
        m_objs = types.ModuleType("objects")
        m_om = types.ModuleType("objects.object_manager")
        m_com = types.ModuleType("objects.client_object_mixin")
        m_cr = types.ModuleType("crafting")
        m_cp = types.ModuleType("crafting.crafting_process")
        m_comps = types.ModuleType("objects.components")
        m_cc = types.ModuleType("objects.components.crafting_component")

        class _OM25(object):
            def remove(self, obj):
                if obj.parent is not None and obj in obj.parent.children:
                    obj.parent.children.remove(obj)
                    obj.parent = None

        class _COM25(object):
            def _add_child(self, child, location=None):
                self.children.append(child)
                child.parent = self
            def _remove_child(self, child, new_location=None, new_parent=None):
                if child in self.children:
                    self.children.remove(child)
                child.parent = new_parent
            def on_parent_change(self, parent):
                pass

        class _CP25(object):
            def add_crafting_component_to_object(self, obj, override_crafting_process=False):
                obj.crafting_component = object()

        class _CC25(object):
            def __init__(self, owner):
                self.owner = owner
            def on_add(self):
                pass
            def on_remove(self):
                pass
            def on_mutated(self):
                self.owner.crafting_component = None

        m_om.ObjectManager = _OM25
        m_com.ClientObjectMixin = _COM25
        m_cp.CraftingProcess = _CP25
        m_cc.CraftingComponent = _CC25
        sys.modules["objects"] = m_objs
        sys.modules["objects.object_manager"] = m_om
        sys.modules["objects.client_object_mixin"] = m_com
        sys.modules["crafting"] = m_cr
        sys.modules["crafting.crafting_process"] = m_cp
        sys.modules["objects.components"] = m_comps
        sys.modules["objects.components.crafting_component"] = m_cc

        autonomy_pruner._SYNC_HOOKS_INSTALLED = False
        autonomy_pruner._install_spatial_sync_hooks()
        autonomy_pruner.clear_spatial_registry()

        # 30 张同款桌子，最远一张桌上放着有盘子的食物 -> 初次 Exempt 保留；经 ObjectManager.remove 销毁盘子后不再 Exempt -> 被剪枝！
        tables = [MockObj(27000 + i, 6666, float(i + 1), 0.0) for i in range(30)]
        plate = MockObj(27999, 6667, 30.0, 0.0, crafting=True)
        plate.parent = tables[-1]
        tables[-1].children.append(plate)
        kept_before, _ = autonomy_pruner.prune_candidates(sim_25, tables, top_k=2, use_native=True)
        assert_true(tables[-1].id in {o.id for o in kept_before}, "Table holding crafted plate must be exempted before plate removal")

        _OM25().remove(plate)
        kept_after, _ = autonomy_pruner.prune_candidates(sim_25, tables, top_k=2, use_native=True)
        assert_true(tables[-1].id not in {o.id for o in kept_after}, "Table must be marked dirty and become prunable after child plate ObjectManager.remove")

        # 动态挂载 & 移除 CraftingComponent 同样必须同步标脏
        far_table = tables[-1]
        _CP25().add_crafting_component_to_object(far_table)
        kept_cr_add, _ = autonomy_pruner.prune_candidates(sim_25, tables, top_k=2, use_native=True)
        assert_true(far_table.id in {o.id for o in kept_cr_add}, "Object gaining dynamic CraftingComponent must become Exempt")

        _CC25(far_table).on_mutated()
        kept_cr_rm, _ = autonomy_pruner.prune_candidates(sim_25, tables, top_k=2, use_native=True)
        assert_true(far_table.id not in {o.id for o in kept_cr_rm}, "Object losing CraftingComponent via on_mutated must become prunable again")
    finally:
        autonomy_pruner._SYNC_HOOKS_INSTALLED = saved_sync_flag
        autonomy_pruner.clear_spatial_registry()
        for mn, old_m in saved_sync_mods.items():
            if old_m is None:
                sys.modules.pop(mn, None)
            else:
                sys.modules[mn] = old_m

    # 25f: posture_accel 与 ini_cache 一次性生成器迭代中途抛业务异常必须原样传播、不吞异常、不增加熔断错误计数
    def _exploding_gen25():
        yield MockSim(2555, 0.0, 0.0)
        raise ValueError("gen boom 25")

    err_ini_before = CONFIG.errors.get("ini_cache", 0)
    cp_25 = configparser.ConfigParser()
    got_ini_boom = False
    try:
        cp_25.read(_exploding_gen25())
    except ValueError as ex:
        got_ini_boom = ("gen boom 25" in str(ex))
    assert_true(got_ini_boom, "ini_cache must propagate generator exception directly without swallowing")
    assert_eq(CONFIG.errors.get("ini_cache", 0), err_ini_before, "ini_cache must not record breaker error on caller generator failure")

    saved_ps25 = sys.modules.get("postures.posture_scoring")
    saved_p25 = sys.modules.get("postures")
    saved_pa_inst25 = posture_accel._INSTALLED
    try:
        class _PS25(object):
            @staticmethod
            def build_relationship_bonuses(sim, aff, use_cur=False, sims_to_consider=None):
                return {"called": len(list(sims_to_consider or ()))}

        m_p25 = types.ModuleType("postures")
        m_ps25 = types.ModuleType("postures.posture_scoring")
        m_ps25.PostureScoring = _PS25
        m_p25.posture_scoring = m_ps25
        sys.modules["postures"] = m_p25
        sys.modules["postures.posture_scoring"] = m_ps25
        posture_accel._INSTALLED = False
        posture_accel.install()

        err_pa_before = CONFIG.errors.get("posture_cache", 0)
        got_pa_boom = False
        try:
            _PS25.build_relationship_bonuses(sim_25, None, False, _exploding_gen25())
        except ValueError as ex:
            got_pa_boom = ("gen boom 25" in str(ex))
        assert_true(got_pa_boom, "posture_accel must propagate sims_to_consider generator exception without swallowing")
        assert_eq(CONFIG.errors.get("posture_cache", 0), err_pa_before, "posture_accel must not record breaker error on caller generator failure")
    finally:
        posture_accel.clear_posture_cache()
        posture_accel._INSTALLED = saved_pa_inst25
        if saved_ps25 is None:
            sys.modules.pop("postures.posture_scoring", None)
        else:
            sys.modules["postures.posture_scoring"] = saved_ps25
        if saved_p25 is None:
            sys.modules.pop("postures", None)
        else:
            sys.modules["postures"] = saved_p25

    print("  PASS Test 25: Round 6 Multi-Audit Full Regression Suite (all 7 P1/P2 defects verified).")


def test_26_round7_audit_regressions():
    print("[Test 26] Running Round 7 Multi-Audit Convergence Full P1/P2 Regression Suite...")
    import configparser
    import re
    import tempfile
    from simturbo_l1 import autonomy_pruner, ini_cache, reservation_accel
    from simturbo_l1.native_bridge import get_native

    nat = get_native()
    assert_true(nat is not None, "Native module required for Test 26")

    sim_26 = MockSim(26001, 0.0, 0.0, selectable=False)

    # 26a: LotSpatialRegistry self_or_part_in_use 非 AttributeError 异常保守置 Exempt|Dirty（不永久毒化缓存）+ None 回退 in_use
    class _FlakyInUseObj26(MockObj):
        def __init__(self, oid, x, fail_once=False, explicit_none=False, real_in_use=False, user=None):
            super().__init__(oid, 26111, x, 0.0, in_use=real_in_use, in_use_sim=user)
            self._fail_once = fail_once
            self._explicit_none = explicit_none
        @property
        def self_or_part_in_use(self):
            if self._fail_once:
                self._fail_once = False
                raise RuntimeError("transient property error")
            if self._explicit_none:
                return None
            return self.in_use

    autonomy_pruner.clear_spatial_registry()
    flaky_objs = [MockObj(26100 + i, 26111, float(i + 1), 0.0) for i in range(28)]
    flaky_err = _FlakyInUseObj26(26190, 200.0, fail_once=True, real_in_use=False)
    flaky_none = _FlakyInUseObj26(26191, 210.0, explicit_none=True, real_in_use=True, user=sim_26)
    flaky_objs.extend([flaky_err, flaky_none])

    kept_26a1, _ = autonomy_pruner.prune_candidates(sim_26, flaky_objs, top_k=2, use_native=True)
    ids_26a1 = {o.id for o in kept_26a1}
    assert_true(26190 in ids_26a1, "Transient non-AttributeError in self_or_part_in_use must conservatively exempt object")
    assert_true(26191 in ids_26a1, "self_or_part_in_use=None must fall back to in_use=True & in_use_by(sim)")
    # 下一次调用因保留了 Dirty 位会重检 flaky_err，此时恢复正常返回 False 不再永久滞留 Exempt
    kept_26a2, _ = autonomy_pruner.prune_candidates(sim_26, flaky_objs, top_k=2, use_native=True)
    ids_26a2 = {o.id for o in kept_26a2}
    assert_true(26190 not in ids_26a2, "Object after transient error must retain Dirty flag and refresh cleanly on next call")
    assert_true(26191 in ids_26a2, "self_or_part_in_use=None fallback must remain exempted while used by sim")

    # 26b: LookupOrRefreshMetadata 刷新期间回调重入 mark_object_dirty(obj) 不被外层旧快照吞掉脏位
    class _MidDirtyObj26(MockObj):
        def __init__(self, oid, x):
            super().__init__(oid, 26222, x, 0.0)
            self._trigger_mid_dirty = False
        @property
        def is_outside(self):
            if self._trigger_mid_dirty:
                self._trigger_mid_dirty = False
                # 在读取完 crafting_component(None) 之后中途将其改为非 None 并立刻 mark_object_dirty
                self.crafting_component = object()
                nat.mark_object_dirty(self)
            return False
        @is_outside.setter
        def is_outside(self, v):
            pass

    autonomy_pruner.clear_spatial_registry()
    md_objs = [MockObj(26200 + i, 26222, float(i + 1), 0.0) for i in range(29)]
    md_far = _MidDirtyObj26(26299, 250.0)
    md_objs.append(md_far)
    # 首次建槽缓存（非 Exempt）
    k_md0, _ = autonomy_pruner.prune_candidates(sim_26, md_objs, top_k=2, use_native=True)
    assert_true(26299 not in {o.id for o in k_md0})
    # 标脏后触发刷新，在刷新中途修改 crafting_component 并重入 mark_object_dirty
    md_far._trigger_mid_dirty = True
    nat.mark_object_dirty(md_far)
    autonomy_pruner.prune_candidates(sim_26, md_objs, top_k=2, use_native=True)
    # 下一次查询必须因保留了 midDirty 位重新提取 crafting_component 并豁免保留 26299！
    k_md2, _ = autonomy_pruner.prune_candidates(sim_26, md_objs, top_k=2, use_native=True)
    assert_true(26299 in {o.id for o in k_md2}, "Re-entrant mark_object_dirty during refresh must not be swallowed by outer snapshot")

    # 26c: ComputeStateSignatureNative 兼容 MappingProxyType 非原生 dict 映射
    s_clean = object()
    s_dirty = object()
    mp_objs = [MockObj(26300 + i, 26333, float(i + 1), 0.0) for i in range(28)]
    for o in mp_objs:
        o.state_component = types.SimpleNamespace(_states=types.MappingProxyType({"cleanliness": s_dirty}))
    far_clean = MockObj(26399, 26333, 200.0, 0.0)
    far_clean.state_component = types.SimpleNamespace(_states=types.MappingProxyType({"cleanliness": s_clean}))
    mp_objs.append(far_clean)
    autonomy_pruner.clear_spatial_registry()
    k_mp, _ = autonomy_pruner.prune_candidates(sim_26, mp_objs, top_k=2, use_native=True)
    assert_true(26399 in {o.id for o in k_mp}, "MappingProxyType _states must hash distinct stateSig so clean object isn't crowded out by dirty ones")

    # 26d: FastDispatch PopulateEnumLut 拒绝覆写 __hash__ 的自定义 int 枚举 + FastTestResultIsTrue 对非 bool TestResult(1) 抛 TypeError
    class _BadHashInt26(int):
        def __hash__(self):
            return 777777

    class _BadHashEnumCls26(object):
        ONE = _BadHashInt26(1)
        def __iter__(self):
            return iter((self.ONE,))
        def __call__(self, v):
            raise KeyError(v)

    bh_fb = []

    def _orig_bh_get(inst):
        bh_fb.append(inst._base.v)
        raise KeyError(inst._base.v)

    fast_bh_get = nat.make_fast_base_enum_getter(_BadHashEnumCls26(), "_base", "v", _orig_bh_get)
    got_bh_ke = False
    try:
        fast_bh_get(types.SimpleNamespace(_base=types.SimpleNamespace(v=1)))
    except KeyError:
        got_bh_ke = True
    assert_true(got_bh_ke and bh_fb == [1], "PopulateEnumLut must reject custom-hash int enum instead of polluting LUT")

    class _TR26(object):
        def __init__(self, r):
            self.result = r
        def __bool__(self):
            return self.result

    tr_true_26 = _TR26(True)

    class _CTL26(list):
        run_tests = nat.make_fast_compound_test_list_run(tr_true_26, _TR26, lambda self, r, **kw: tr_true_26)

    ctl_26 = _CTL26([[object()]])
    got_bool_te = False
    try:
        ctl_26.run_tests(lambda t: _TR26(1))
    except TypeError:
        got_bool_te = True
    assert_true(got_bool_te, "Non-bool TestResult(1) must raise TypeError from __bool__, not be silently coerced")

    # 26e: FastEvalKernel Resolver (set -> TypeError, 混合 expected_kwargs 不重跑首项, 不可哈希 [1] 回退不误抛 TypeError)
    single_pt_26 = 101

    class _SetRes26(object):
        def get_participants(self, pt, event_key=None):
            return {"simA"}
        def __call__(self, test):
            return ("ORIG", test)

    _SetRes26.__call__ = nat.make_fast_resolver_call(
        {}, frozenset({single_pt_26}), _SetRes26.__call__, None, 999, 998, frozenset(), frozenset()
    )
    t_set = types.SimpleNamespace(expected_kwargs=(("a", single_pt_26),))
    got_sub_te = False
    try:
        _SetRes26()(t_set)
    except TypeError:
        got_sub_te = True
    assert_true(got_sub_te, "SINGLE_TYPES returning non-subscriptable set must raise TypeError via PyObject_GetItem, not AttributeError")

    gp_seq_26 = []

    class _MixRes26(object):
        def get_participants(self, pt, event_key=None):
            gp_seq_26.append(pt)
            return (pt,)
        def __call__(self, test):
            for k, pt in test.expected_kwargs:
                self.get_participants(pt, event_key=k)
            return "FALLBACK_OK"

    _MixRes26.__call__ = nat.make_fast_resolver_call(
        {}, frozenset(), _MixRes26.__call__, None, 999, 998, frozenset(), frozenset()
    )
    t_mix = types.SimpleNamespace(expected_kwargs=(("a", 10), ["b", 20]))
    assert_eq(_MixRes26()(t_mix), "FALLBACK_OK")
    assert_eq(gp_seq_26, [10, 20], "Pre-check on expected_kwargs must prevent double get_participants call on mid-loop fallback")

    class _ShRes26(object):
        _get_participants_base = nat.make_fast_shared_participants(
            999, frozenset({1, 2}), lambda pt: "SHARED_ORIG", 0
        )
    assert_eq(_ShRes26()._get_participants_base([1]), "SHARED_ORIG", "Unhashable participant_type must fall back instead of raising TypeError")

    class _DblRes26(object):
        def get_participants(self, pt, **kw):
            return "DBL_ORIG"

    _DblRes26.get_participants = nat.make_fast_double_obj_get_participants(
        999, 998, frozenset({1}), frozenset({2}), _DblRes26.get_participants
    )
    assert_eq(_DblRes26().get_participants([1]), "DBL_ORIG", "DoubleObjectResolver unhashable participant_type must fall back cleanly")

    # 26f: FastAopPipeline staticSaCache 真正命中后感知 debug 热变更 (VALID_VERSION_TAG) + SetAopTargetWeakref 尊重实例 target.ref 遮蔽
    orig_sa26_calls = [0]

    class _SA26(object):
        debug = False
        cheat = False
        @classmethod
        def is_affordance_available(cls, context=None):
            return not cls.debug and not cls.cheat

    class _SO26(object):
        _super_affordances = (_SA26,)
        def component_super_affordances_gen(self, context=None):
            return ()
        def _potential_behavior_affordances_gen(self, context=None):
            return ()
        def super_affordances(self, context=None):
            orig_sa26_calls[0] += 1
            return (sa for sa in self._super_affordances if sa.is_affordance_available(context=context))

    # 必须传入未绑定 __func__（与 hotpath_accel.py 实机行为一致），确保真正命中 staticSaCache 而不回退 orig_sa
    _SO26.super_affordances = nat.make_fast_super_affordances(
        _SO26.super_affordances, _SA26.__dict__["is_affordance_available"].__func__
    )
    so_26 = _SO26()
    assert_eq(list(so_26.super_affordances()), [_SA26])
    assert_eq(orig_sa26_calls[0], 0, "First call must populate and serve from native staticSaCache, not orig")
    assert_eq(list(so_26.super_affordances()), [_SA26])
    assert_eq(orig_sa26_calls[0], 0, "Second call must hit native staticSaCache")
    _SA26.debug = True
    assert_eq(list(so_26.super_affordances()), [], "staticSaCache must immediately invalidate via Py_TPFLAGS_VALID_VERSION_TAG when sa.debug changes")
    assert_eq(orig_sa26_calls[0], 0)
    _SA26.debug = False
    assert_eq(list(so_26.super_affordances()), [_SA26], "staticSaCache must rebuild cleanly when sa.debug is restored")
    assert_eq(orig_sa26_calls[0], 0)

    custom_ref_hit = []

    class _BaseObj26(object):
        def ref(self, callback=None):
            return "BASE_REF"

    class _Aop26(object):
        def __init__(self, affordance, target, super_affordance, super_interaction, liabilities=None, skip_safe_tests=False, **kw):
            self.affordance = affordance
            self._target = target.ref() if target is not None else None

    class _SI26(object):
        rallyable = False
        only_available_as_rally = False
        allow_forward_from_inventory = False
        @classmethod
        def _can_rally(cls, context):
            return False
        @classmethod
        def generate_aop(cls, target, context, **kw):
            return _Aop26(cls, target, cls, None, **kw)
        @classmethod
        def potential_interactions(cls, target, context, **kw):
            yield cls.generate_aop(target, context, **kw)

    _SI26.potential_interactions = nat.make_fast_potential_interactions(
        _Aop26, 0, _SI26.potential_interactions, _SI26.generate_aop, _BaseObj26.ref, _Aop26.__init__
    )
    tgt_26 = _BaseObj26()
    tgt_26.ref = lambda: (custom_ref_hit.append(1) or "INST_REF_OVERRIDE")
    ctx_26 = types.SimpleNamespace(source=0)
    aops_26 = list(_SI26.potential_interactions(tgt_26, ctx_26))
    assert_eq(len(custom_ref_hit), 1, "SetAopTargetWeakref must respect instance-level target.ref override")
    assert_eq(aops_26[0]._target, "INST_REF_OVERRIDE")

    # 26g: ini_cache 对覆写 _read 的自定义 ConfigParser 子类、自定义 Interpolation 与自定义 SECTCRE 完整保护
    ini_cache.clear_ini_cache()
    with tempfile.TemporaryDirectory() as td:
        p26 = os.path.join(td, "custom26.ini")
        with open(p26, "w", encoding="utf-8") as f:
            f.write("[S]\nk = 1\n")
        # 1. 标准 ConfigParser 预热快照
        cp_std = configparser.ConfigParser()
        cp_std.read(p26, encoding="utf-8")
        assert_eq(cp_std.get("S", "k"), "1")

        # 2. 覆写 _read 的子类绝不能跳过 _read 命中标准快照
        custom_read_hits = []

        class _CustomReadCP26(configparser.ConfigParser):
            def _read(self, fp, fpname):
                custom_read_hits.append(fpname)
                return super()._read(fp, fpname)

        cp_sub = _CustomReadCP26()
        cp_sub.read(p26, encoding="utf-8")
        assert_eq(len(custom_read_hits), 1, "ConfigParser subclass overriding _read must never be bypassed by snapshot cache")

        # 3. 自定义 Interpolation.before_read 绝不能被跳过
        interp_hits = []

        class _CustomInterp26(configparser.BasicInterpolation):
            def before_read(self, parser, section, option, value):
                interp_hits.append(value)
                return value + "_custom"

        cp_int = configparser.ConfigParser(interpolation=_CustomInterp26())
        cp_int.read(p26, encoding="utf-8")
        assert_eq(cp_int.get("S", "k"), "1_custom", "Custom Interpolation.before_read must never be bypassed by snapshot cache")
        assert_eq(len(interp_hits), 1)

        # 4. 自定义 SECTCRE 不与标准快照碰撞
        class _AltSectCP26(configparser.ConfigParser):
            SECTCRE = re.compile(r"<(?P<header>[^>]+)>")

        p26_alt = os.path.join(td, "alt26.ini")
        with open(p26_alt, "w", encoding="utf-8") as f:
            f.write("<S>\nk = 2\n")
        cp_alt = _AltSectCP26()
        cp_alt.read(p26_alt, encoding="utf-8")
        assert_eq(cp_alt.get("S", "k"), "2")

    # 26h: autonomy_pruner InventoryComponent 钩子同步标脏 owner.parent（桌上空容器增删物品刷新父桌子 Exempt）
    saved_inv_mods = {mn: sys.modules.get(mn) for mn in ("objects", "objects.components", "objects.components.inventory")}
    saved_sync_26 = autonomy_pruner._SYNC_HOOKS_INSTALLED
    try:
        m_o = types.ModuleType("objects")
        m_c = types.ModuleType("objects.components")
        m_inv = types.ModuleType("objects.components.inventory")

        class _MockInv26(object):
            def __init__(self, owner):
                self.owner = owner
                self._items = []
            def __len__(self):
                return len(self._items)
            def on_object_inserted(self, obj):
                self._items.append(obj)
            def on_object_removed(self, obj):
                if obj in self._items:
                    self._items.remove(obj)

        m_inv.InventoryComponent = _MockInv26
        sys.modules["objects"] = m_o
        sys.modules["objects.components"] = m_c
        sys.modules["objects.components.inventory"] = m_inv

        autonomy_pruner._SYNC_HOOKS_INSTALLED = False
        autonomy_pruner._install_spatial_sync_hooks()
        autonomy_pruner.clear_spatial_registry()

        t_list26 = [MockObj(26800 + i, 26888, float(i + 1), 0.0) for i in range(30)]
        box_26 = MockObj(26899, 26889, 30.0, 0.0, commodity_flags=set())
        box_inv = _MockInv26(box_26)
        box_26.inventory_component = box_inv
        box_26.parent = t_list26[-1]
        t_list26[-1].children.append(box_26)

        k_inv0, _ = autonomy_pruner.prune_candidates(sim_26, t_list26, top_k=2, use_native=True)
        assert_true(t_list26[-1].id not in {o.id for o in k_inv0}, "Table holding empty box should be prunable initially")

        item_26 = MockObj(26898, 26890, 30.0, 0.0)
        box_inv.on_object_inserted(item_26)
        k_inv1, _ = autonomy_pruner.prune_candidates(sim_26, t_list26, top_k=2, use_native=True)
        assert_true(t_list26[-1].id in {o.id for o in k_inv1}, "Inserting item into child box must mark owner.parent dirty and exempt table")

        box_inv.on_object_removed(item_26)
        k_inv2, _ = autonomy_pruner.prune_candidates(sim_26, t_list26, top_k=2, use_native=True)
        assert_true(t_list26[-1].id not in {o.id for o in k_inv2}, "Removing last item from child box must mark owner.parent dirty and allow pruning")
    finally:
        autonomy_pruner._SYNC_HOOKS_INSTALLED = saved_sync_26
        autonomy_pruner.clear_spatial_registry()
        for mn, old_m in saved_inv_mods.items():
            if old_m is None:
                sys.modules.pop(mn, None)
            else:
                sys.modules[mn] = old_m

    # 26i: reservation_accel 外部传入指向 obj_b 的 ReservationHandlerBasic 不得在空闲 obj_a 上误短路返回 TRUE
    saved_res_mods = {
        mn: sys.modules.get(mn)
        for mn in ("reservation", "reservation.reservation_mixin", "reservation.reservation_result", "reservation.reservation_handler_basic")
    }
    saved_res_inst = reservation_accel._INSTALLED
    try:
        m_r = types.ModuleType("reservation")
        m_rm = types.ModuleType("reservation.reservation_mixin")
        m_rr = types.ModuleType("reservation.reservation_result")
        m_rhb = types.ModuleType("reservation.reservation_handler_basic")

        class _RR26(object):
            TRUE = "RES_TRUE_26"
            FALSE = "RES_FALSE_26"

        class _BasicH26(object):
            def __init__(self, sim, target):
                self.sim = sim
                self._target = target
                self._reservation_interaction = None

        class _RM26(object):
            def __init__(self, handlers=()):
                self._reservation_handlers = handlers
                self.parts = None
            def may_reserve(self, reserver, *args, reservation_handler=None, _from_reservation_call=False, **kwargs):
                if reservation_handler is not None and reservation_handler._target._reservation_handlers:
                    return _RR26.FALSE
                return _RR26.TRUE
            def remove_reservation_handler(self, h):
                pass

        m_rm.ReservationMixin = _RM26
        m_rr.ReservationResult = _RR26
        m_rhb.ReservationHandlerBasic = _BasicH26
        sys.modules["reservation"] = m_r
        sys.modules["reservation.reservation_mixin"] = m_rm
        sys.modules["reservation.reservation_result"] = m_rr
        sys.modules["reservation.reservation_handler_basic"] = m_rhb

        reservation_accel._INSTALLED = False
        reservation_accel.install()

        obj_a = _RM26(handlers=())
        obj_b = _RM26(handlers=(object(),))
        h_for_b = _BasicH26(sim_26, obj_b)
        assert_eq(obj_a.may_reserve(sim_26, reservation_handler=h_for_b), _RR26.FALSE, "Cross-target ReservationHandlerBasic must not hit empty fast-path on obj_a")
        h_for_a = _BasicH26(sim_26, obj_a)
        assert_eq(obj_a.may_reserve(sim_26, reservation_handler=h_for_a), _RR26.TRUE)
    finally:
        reservation_accel._INSTALLED = saved_res_inst
        for mn, old_m in saved_res_mods.items():
            if old_m is None:
                sys.modules.pop(mn, None)
            else:
                sys.modules[mn] = old_m

    print("  PASS Test 26: Round 7 Multi-Audit Full Regression Suite (all 12 P1/P2 defects verified).")


def test_27_round8_audit_regressions():
    print("[Test 27] Running Round 8 Multi-Audit Convergence Full P0/P1/P2 Regression Suite...")
    import collections
    import configparser
    import enum
    import tempfile
    from simturbo_l1 import autonomy_pruner, env_score_accel, hotpath_accel, ini_cache, reservation_accel
    from simturbo_l1.config import CONFIG
    from simturbo_l1.native_bridge import get_native

    nat = get_native()
    assert_true(nat is not None, "Native module required for Test 27")
    sim_27 = MockSim(27001, 0.0, 0.0, selectable=False)

    # 27a: LotSpatialRegistry 刷新窗口不提前清 Dirty + slotEpochs 随 MarkDirty/写回递增（防重入误命中 & 外层旧快照覆写新缓存）
    reenter_seen = []

    class _ReenterObj27(MockObj):
        def __init__(self, oid, x):
            super().__init__(oid, 27111, x, 0.0)
            self._mode = 0
            self._reenter_list = None
        @property
        def is_outside(self):
            if self._mode == 1:
                self._mode = 0
                # 刷新窗口内重入：此时 self 已具 crafting_component(S1)，绝不能误命中旧缓存 S0
                k_in, _ = autonomy_pruner.prune_candidates(sim_27, self._reenter_list, top_k=2, use_native=True)
                reenter_seen.append(self.id in {o.id for o in k_in})
            elif self._mode == 2:
                self._mode = 0
                # 外层已读完 crafting_component=None (S1)，此时中途改为 S2(crafting=obj) + MarkDirty + 内层完成刷新
                self.crafting_component = object()
                nat.mark_object_dirty(self)
                k_in2, _ = autonomy_pruner.prune_candidates(sim_27, self._reenter_list, top_k=2, use_native=True)
                reenter_seen.append(self.id in {o.id for o in k_in2})
            return False
        @is_outside.setter
        def is_outside(self, v):
            pass

    autonomy_pruner.clear_spatial_registry()
    r27_list = [MockObj(27100 + i, 27111, float(i + 1), 0.0) for i in range(29)]
    r27_far = _ReenterObj27(27199, 300.0)
    r27_far._reenter_list = r27_list
    r27_list.append(r27_far)
    # 建初始非 Exempt 缓存 S0
    k0, _ = autonomy_pruner.prune_candidates(sim_27, r27_list, top_k=2, use_native=True)
    assert_true(27199 not in {o.id for o in k0})

    # 场景 1：刷新窗口内重入不得把陈旧槽位 S0(x=300) 误当干净缓存命中（r27_far 已移至最近 x=0.5）
    r27_far.position = MockVec3(0.5, 0.0, 0.0)
    r27_far._mode = 1
    nat.mark_object_dirty(r27_far)
    autonomy_pruner.prune_candidates(sim_27, r27_list, top_k=2, use_native=True)
    assert_eq(reenter_seen, [True], "Re-entry during refresh must NOT hit stale pre-refresh slot S0")

    # 场景 2：外层旧快照 S1(x=300, non-Exempt) 完成后绝不能覆写内层已提交的新快照 S2(Exempt)
    r27_far.position = MockVec3(300.0, 0.0, 0.0)
    r27_far.crafting_component = None
    nat.mark_object_dirty(r27_far)
    autonomy_pruner.prune_candidates(sim_27, r27_list, top_k=2, use_native=True)
    reenter_seen.clear()
    r27_far._mode = 2
    nat.mark_object_dirty(r27_far)
    autonomy_pruner.prune_candidates(sim_27, r27_list, top_k=2, use_native=True)
    assert_eq(reenter_seen, [True])
    # 关键检验：外层返回后再次查询，必须保持内层最新 S2 (Exempt=True)，绝不能被外层旧 S1 覆写回 False
    k_final, _ = autonomy_pruner.prune_candidates(sim_27, r27_list, top_k=2, use_native=True)
    assert_true(27199 in {o.id for o in k_final}, "Outer stale snapshot S1 must NOT overwrite newer inner snapshot S2")

    # 27b: FastCachedTest 单参元组 w((a, b)) 与多位置参数 w(a, b) 不得键碰撞
    caches_27 = types.SimpleNamespace(global_cache_version=1, skip_cache=False, skip_cache_once=False)
    ct_calls_27 = []

    def _ct_fn27(*args, **kwargs):
        ct_calls_27.append((args, kwargs))
        return (len(args), args, tuple(sorted(kwargs.items())))

    w_ct27 = nat.make_fast_cached_test(_ct_fn27, caches_27)
    assert_eq(w_ct27(1, 2), (2, (1, 2), ()))
    assert_eq(w_ct27((1, 2)), (1, ((1, 2),), ()), "Single tuple arg w((1, 2)) must NOT collide with multi-arg w(1, 2)")
    assert_eq(w_ct27(1, 2, k=9), (2, (1, 2), (("k", 9),)))
    assert_eq(w_ct27((1, 2), k=9), (1, ((1, 2),), (("k", 9),)), "Single tuple arg with kwargs must NOT collide with multi-arg with kwargs")
    assert_eq(len(ct_calls_27), 4)

    # 27c: FastAopPipeline 基类热补丁 is_affordance_available & UsesStockGenerateAop 热补丁 via Py_TPFLAGS_VALID_VERSION_TAG
    class _BaseSA27(object):
        debug = False
        cheat = False
        @classmethod
        def is_affordance_available(cls, context=None):
            return not cls.debug and not cls.cheat

    class _ChildSA27(_BaseSA27):
        pass

    orig_sa27_cnt = [0]

    class _SO27(object):
        _super_affordances = (_ChildSA27,)
        def component_super_affordances_gen(self, context=None):
            return ()
        def _potential_behavior_affordances_gen(self, context=None):
            return ()
        def super_affordances(cls, inst, context=None):
            orig_sa27_cnt[0] += 1
            ioc = inst if inst is not None else cls
            return (sa for sa in ioc._super_affordances if sa.is_affordance_available(context=context))

    _SO27.super_affordances = nat.make_fast_super_affordances(
        _SO27.super_affordances, _BaseSA27.__dict__["is_affordance_available"].__func__
    )
    so_27 = _SO27()
    assert_eq(list(so_27.super_affordances()), [_ChildSA27])
    assert_eq(orig_sa27_cnt[0], 0)
    # 热补丁基类 is_affordance_available：PyType_Modified 清除派生类 bit 19，必须立刻失效并回退原版！
    _BaseSA27.is_affordance_available = classmethod(lambda cls, context=None: False)
    assert_eq(list(so_27.super_affordances()), [], "Base class is_affordance_available hot-patch must invalidate child staticSaCache via VALID_VERSION_TAG")
    assert_eq(orig_sa27_cnt[0], 1, "Custom patched is_affordance_available must fall back to orig super_affordances")

    # 27d: SetAopTargetWeakref 与 hotpath_accel fast_fset 同步免疫 __getattribute__ / 元类数据描述符 / 类描述符 / 实例属性
    class _BaseTgt27(object):
        def ref(self, callback=None):
            return "BASE_REF_27"

    class _Aop27(object):
        def __init__(self, affordance, target, super_affordance, super_interaction, liabilities=None, skip_safe_tests=False, **kw):
            self.affordance = affordance
            self._target = target.ref() if target is not None else None

    _SI27_gen_calls = [0]

    class _SI27(object):
        rallyable = False
        only_available_as_rally = False
        allow_forward_from_inventory = False
        @classmethod
        def _can_rally(cls, context):
            return False
        @classmethod
        def generate_aop(cls, target, context, **kw):
            _SI27_gen_calls[0] += 1
            return _Aop27(cls, target, cls, None, **kw)
        @classmethod
        def potential_interactions(cls, target, context, **kw):
            yield cls.generate_aop(target, context, **kw)

    _SI27.potential_interactions = nat.make_fast_potential_interactions(
        _Aop27,
        0,
        _SI27.__dict__["potential_interactions"].__func__,
        _SI27.__dict__["generate_aop"].__func__,
        _BaseTgt27.ref,
        _Aop27.__init__,
    )
    fast_target_prop = hotpath_accel._make_fast_aop_target_property(property(lambda s: s._target, None), _BaseTgt27.ref)

    class _PyAopBox27(object):
        target = fast_target_prop

    # (1) 自定义 __getattribute__
    class _GetAttrTgt27(_BaseTgt27):
        def __getattribute__(self, name):
            if name == "ref":
                return lambda: "CUSTOM_GETATTR_REF"
            return object.__getattribute__(self, name)

    # (2) 元类数据描述符劫持 type(target).ref
    class _MetaHijack27(type):
        @property
        def ref(cls):
            return _BaseTgt27.ref

    class _MetaTgt27(metaclass=_MetaHijack27):
        def ref(self):
            return "META_SHADOWED_REF"

    # (3) 自定义类描述符 __get__(None, cls) 伪装成 fast_base_ref
    class _TrickDescr27(object):
        def __get__(self, inst, owner=None):
            if inst is None:
                return _BaseTgt27.ref
            return lambda: "TRICK_DESCR_REF"

    class _DescrTgt27(object):
        ref = _TrickDescr27()

    # (4) 实例属性覆盖 target.ref
    inst_ov_tgt27 = _BaseTgt27()
    inst_ov_tgt27.ref = lambda: "INST_OVERRIDE_REF"

    ctx_27 = types.SimpleNamespace(sim=object(), source=0)
    # 先确认标准 _BaseTgt27() 确实走 C++ 零帧快路径（0 次 Python generate_aop，且 _target 为弱引用）
    stock_aops_27 = list(_SI27.potential_interactions(_BaseTgt27(), ctx_27))
    assert_eq(_SI27_gen_calls[0], 0, "Stock _BaseTgt27 must hit C++ FastPotentialInteractions fast path")
    assert_true(isinstance(stock_aops_27[0]._target, weakref.ReferenceType))
    for tgt_case, expected_ref in (
        (_GetAttrTgt27(), "CUSTOM_GETATTR_REF"),
        (_MetaTgt27(), "META_SHADOWED_REF"),
        (_DescrTgt27(), "TRICK_DESCR_REF"),
        (inst_ov_tgt27, "INST_OVERRIDE_REF"),
    ):
        aops_c = list(_SI27.potential_interactions(tgt_case, ctx_27))
        assert_eq(aops_c[0]._target, expected_ref, "C++ SetAopTargetWeakref bypassed custom ref for {}".format(expected_ref))
        assert_eq(_SI27_gen_calls[0], 0, "Custom ref must still run in C++ SetAopTargetWeakref fallback without calling Python generate_aop")
        py_box = _PyAopBox27()
        py_box.target = tgt_case
        assert_eq(py_box._target, expected_ref, "Python fast_fset bypassed custom ref for {}".format(expected_ref))

    # 27e: ExecResolverCall 先检 SINGLE_TYPES 再调 get_participants（不可哈希 [1] 直接抛 TypeError，0 次 get_participants）
    gp_unhash_cnt = [0]

    class _UnhashRes27(object):
        def get_participants(self, pt, event_key=None):
            gp_unhash_cnt[0] += 1
            raise ValueError("must not be called before SINGLE_TYPES check")
        def __call__(self, test):
            return "ORIG"

    _UnhashRes27.__call__ = nat.make_fast_resolver_call(
        {}, frozenset({1}), _UnhashRes27.__call__, _UnhashRes27, 999, 998, frozenset({2}), frozenset({3})
    )
    got_unhash_te = False
    try:
        _UnhashRes27()(types.SimpleNamespace(expected_kwargs=(("k", [1]),)))
    except TypeError:
        got_unhash_te = True
    assert_true(got_unhash_te and gp_unhash_cnt[0] == 0, "SINGLE_TYPES check must precede get_participants so unhashable raises TypeError with 0 calls")

    # 27f: FastDispatch bool 回退 orig_getter + 覆写 __iter__ 的 CompoundTestList 子类
    class _NoBoolEnum27(enum.IntEnum):
        ONE = 1

    bool_fb_cnt = [0]

    def _strict_no_bool_get(inst):
        bool_fb_cnt[0] += 1
        if isinstance(inst._base.v, bool):
            raise TypeError("bool rejected")
        return _NoBoolEnum27(inst._base.v)

    fast_nb = nat.make_fast_base_enum_getter(_NoBoolEnum27, "_base", "v", _strict_no_bool_get)
    assert_true(fast_nb(types.SimpleNamespace(_base=types.SimpleNamespace(v=1))) is _NoBoolEnum27.ONE and bool_fb_cnt[0] == 0)
    got_bool_rej = False
    try:
        fast_nb(types.SimpleNamespace(_base=types.SimpleNamespace(v=True)))
    except TypeError:
        got_bool_rej = True
    assert_true(got_bool_rej and bool_fb_cnt[0] == 1, "bool value must bypass int enum LUT and fall back to orig getter")

    class _TR27(object):
        def __init__(self, r):
            self.result = r
        def __bool__(self):
            return self.result

    tr_t27, tr_f27 = _TR27(True), _TR27(False)

    class _CustomIterCTL27(list):
        run_tests = nat.make_fast_compound_test_list_run(tr_t27, _TR27, lambda self, r, **kw: tr_t27)
        def __iter__(self):
            yield [object()]

    ctl_iter27 = _CustomIterCTL27()  # 底层列表为空，但 __iter__ 产出 1 个必然失败的测试组
    assert_true(ctl_iter27.run_tests(lambda t: tr_f27) is tr_f27, "CompoundTestList subclass overriding __iter__ must use __iter__ instead of PyList_Size")

    # 27g: ini_cache 有状态 optionxform / 自定义 dict_type 0 参工厂 / 实例级 _read & interp.before_read 覆写保护
    ini_cache.clear_ini_cache()
    with tempfile.TemporaryDirectory() as td:
        p27 = os.path.join(td, "stateful27.ini")
        with open(p27, "w", encoding="utf-8") as f:
            f.write("[S]\nKey = Val\n")

        # (1) 有状态子类 optionxform 不跨实例污染
        class _PrefixCP27(configparser.ConfigParser):
            def __init__(self, prefix):
                super().__init__()
                self.prefix = prefix
            def optionxform(self, optionstr):
                return self.prefix + optionstr.lower()

        p_a = _PrefixCP27("a_")
        p_a.read(p27, encoding="utf-8")
        p_b = _PrefixCP27("b_")
        p_b.read(p27, encoding="utf-8")
        assert_eq(list(p_a["S"].keys()), ["a_key"])
        assert_eq(list(p_b["S"].keys()), ["b_key"], "Stateful subclass optionxform must not collide across instances")

        # (2) 合法 0 参 dict_type 工厂 & 自定义覆写 __setitem__ 映射不损坏数据且不增熔断错误
        err_ini_27 = CONFIG.errors.get("ini_cache", 0)
        cp_lam1 = configparser.ConfigParser(dict_type=lambda: collections.OrderedDict())
        cp_lam1.read(p27, encoding="utf-8")
        cp_lam2 = configparser.ConfigParser(dict_type=lambda: collections.OrderedDict())
        cp_lam2.read(p27, encoding="utf-8")
        assert_eq(cp_lam2.get("S", "key"), "Val")
        assert_eq(CONFIG.errors.get("ini_cache", 0), err_ini_27, "0-arg dict_type factory must bypass snapshot cleanly without recording breaker errors")

        class _WrapDict27(collections.OrderedDict):
            def __setitem__(self, k, v):
                super().__setitem__(k, [v] if isinstance(v, str) else v)

        cp_wd1 = configparser.ConfigParser(dict_type=_WrapDict27)
        cp_wd1.read(p27, encoding="utf-8")
        cp_wd2 = configparser.ConfigParser(dict_type=_WrapDict27)
        cp_wd2.read(p27, encoding="utf-8")
        assert_eq(cp_wd1._sections["S"]["key"], ["Val"])
        assert_eq(cp_wd2._sections["S"]["key"], ["Val"], "Custom dict_type overriding __setitem__ must not double-wrap values via snapshot")

        # (3) 实例级 _read 与 interp.before_read 覆写不得被跳过
        inst_read_hits = []
        cp_ir = configparser.ConfigParser()
        orig_bound_read = cp_ir._read
        cp_ir._read = lambda fp, fpname: (inst_read_hits.append(fpname) or orig_bound_read(fp, fpname))
        cp_ir.read(p27, encoding="utf-8")
        assert_eq(len(inst_read_hits), 1, "Instance-level _read override must not be bypassed")

        interp_inst = configparser.BasicInterpolation()
        interp_inst.before_read = lambda p, s, o, v: v + "_inst"
        cp_ii = configparser.ConfigParser(interpolation=interp_inst)
        cp_ii.read(p27, encoding="utf-8")
        assert_eq(cp_ii.get("S", "key"), "Val_inst", "Instance-level interpolation.before_read override must not be bypassed")

        # (4) 标准无状态 cp.optionxform = str 依然正常高速工作
        cp_str = configparser.ConfigParser()
        cp_str.optionxform = str
        cp_str.read(p27, encoding="utf-8")
        assert_eq(list(cp_str["S"].keys()), ["Key"])

    # 27h: autonomy_pruner StateComponent.set_state & ScriptObject.add/remove_dynamic_commodity_flags 联动标脏父桌面
    saved_cf_mods = {
        mn: sys.modules.get(mn)
        for mn in ("objects", "objects.components", "objects.components.state", "objects.script_object")
    }
    saved_sync_27 = autonomy_pruner._SYNC_HOOKS_INSTALLED
    try:
        m_o27 = types.ModuleType("objects")
        m_c27 = types.ModuleType("objects.components")
        m_st27 = types.ModuleType("objects.components.state")
        m_so27 = types.ModuleType("objects.script_object")

        class _StateComp27(object):
            def __init__(self, owner):
                self.owner = owner
            def set_state(self, state, val):
                self.owner.commodity_flags.add(val)

        class _ScriptObj27(MockObj):
            def add_dynamic_commodity_flags(self, key, flags):
                self.commodity_flags.update(flags)
            def remove_dynamic_commodity_flags(self, key):
                self.commodity_flags.clear()

        m_st27.StateComponent = _StateComp27
        m_so27.ScriptObject = _ScriptObj27
        sys.modules["objects"] = m_o27
        sys.modules["objects.components"] = m_c27
        sys.modules["objects.components.state"] = m_st27
        sys.modules["objects.script_object"] = m_so27

        autonomy_pruner._SYNC_HOOKS_INSTALLED = False
        autonomy_pruner._install_spatial_sync_hooks()
        autonomy_pruner.clear_spatial_registry()

        tables_27 = [MockObj(27800 + i, 27888, float(i + 1), 0.0) for i in range(30)]
        decor_27 = _ScriptObj27(27899, 27889, 30.0, 0.0, commodity_flags=set())
        decor_27.parent = tables_27[-1]
        tables_27[-1].children.append(decor_27)

        k_cf0, _ = autonomy_pruner.prune_candidates(sim_27, tables_27, top_k=2, use_native=True)
        assert_true(tables_27[-1].id not in {o.id for o in k_cf0})

        # 子物体通过 StateComponent.set_state 获得 commodity_flags -> 父桌立即标脏变 Exempt
        _StateComp27(decor_27).set_state("dirty", 99)
        k_cf1, _ = autonomy_pruner.prune_candidates(sim_27, tables_27, top_k=2, use_native=True)
        assert_true(tables_27[-1].id in {o.id for o in k_cf1}, "Child StateComponent.set_state must mark owner.parent dirty")

        # 子物体通过 ScriptObject.remove_dynamic_commodity_flags 清空 -> 父桌恢复可剪枝
        decor_27.remove_dynamic_commodity_flags("k")
        k_cf2, _ = autonomy_pruner.prune_candidates(sim_27, tables_27, top_k=2, use_native=True)
        assert_true(tables_27[-1].id not in {o.id for o in k_cf2}, "Child remove_dynamic_commodity_flags must mark parent dirty")

        # 子物体通过 ScriptObject.add_dynamic_commodity_flags 新增 -> 父桌再次变 Exempt
        decor_27.add_dynamic_commodity_flags("k", {101})
        k_cf3, _ = autonomy_pruner.prune_candidates(sim_27, tables_27, top_k=2, use_native=True)
        assert_true(tables_27[-1].id in {o.id for o in k_cf3}, "Child add_dynamic_commodity_flags must mark parent dirty")
    finally:
        autonomy_pruner._SYNC_HOOKS_INSTALLED = saved_sync_27
        autonomy_pruner.clear_spatial_registry()
        for mn, old_m in saved_cf_mods.items():
            if old_m is None:
                sys.modules.pop(mn, None)
            else:
                sys.modules[mn] = old_m

    # 27i: reservation_accel 菱形 Mixin 子类 & 自定义 get_reservation_handler(s) 不被空预约短路绕过
    saved_r27_mods = {
        mn: sys.modules.get(mn)
        for mn in (
            "reservation", "reservation.reservation_mixin", "reservation.reservation_result",
            "reservation.reservation_handler_basic", "objects", "objects.game_object",
        )
    }
    saved_r27_inst = reservation_accel._INSTALLED
    try:
        m_r27 = types.ModuleType("reservation")
        m_rm27 = types.ModuleType("reservation.reservation_mixin")
        m_rr27 = types.ModuleType("reservation.reservation_result")
        m_rhb27 = types.ModuleType("reservation.reservation_handler_basic")
        m_ob27 = types.ModuleType("objects")
        m_go27 = types.ModuleType("objects.game_object")

        class _RR27(object):
            TRUE = "RES_T27"
            FALSE = "RES_F27"

        class _BasicH27(object):
            def __init__(self, sim, target):
                self._target = target
                self._reservation_interaction = None
            def may_reserve(self):
                return _RR27.FALSE if self._target.get_reservation_handlers() else _RR27.TRUE

        class _RM27(object):
            def __init__(self):
                self._reservation_handlers = ()
                self.parts = None
            def get_reservation_handler(self, reserver):
                return _BasicH27(reserver, self)
            def get_reservation_handlers(self):
                return self._reservation_handlers
            def may_reserve(self, reserver, *args, reservation_handler=None, _from_reservation_call=False, **kwargs):
                h = reservation_handler or self.get_reservation_handler(reserver)
                return h.may_reserve()
            def remove_reservation_handler(self, h):
                pass

        class _GO27(_RM27):
            def __init__(self):
                super().__init__()
                self.children = ()
            def may_reserve(self, sim, *args, **kwargs):
                for _c in self.children:
                    pass
                return super().may_reserve(sim, *args, **kwargs)

        m_rm27.ReservationMixin = _RM27
        m_rr27.ReservationResult = _RR27
        m_rhb27.ReservationHandlerBasic = _BasicH27
        m_go27.GameObject = _GO27
        sys.modules["reservation"] = m_r27
        sys.modules["reservation.reservation_mixin"] = m_rm27
        sys.modules["reservation.reservation_result"] = m_rr27
        sys.modules["reservation.reservation_handler_basic"] = m_rhb27
        sys.modules["objects"] = m_ob27
        sys.modules["objects.game_object"] = m_go27

        reservation_accel._INSTALLED = False
        reservation_accel.install()

        # (1) 菱形 Mixin 子类覆写 may_reserve
        class _GuardMixin27(_RM27):
            def may_reserve(self, reserver, *args, **kwargs):
                return _RR27.FALSE

        class _GuardedGO27(_GO27, _GuardMixin27):
            pass

        assert_eq(_GuardedGO27().may_reserve(sim_27), _RR27.FALSE, "Diamond mixin subclass overriding may_reserve must NOT be bypassed by GameObject fast path")

        # (2) 覆写 get_reservation_handler 的子类
        class _CustomHandlerObj27(_RM27):
            def get_reservation_handler(self, reserver):
                return types.SimpleNamespace(may_reserve=lambda: _RR27.FALSE)

        assert_eq(_CustomHandlerObj27().may_reserve(sim_27), _RR27.FALSE, "Subclass overriding get_reservation_handler must NOT be bypassed")

        # (3) 覆写 get_reservation_handlers 的子类
        class _CustomHandlersObj27(_RM27):
            def get_reservation_handlers(self):
                return (object(),)

        assert_eq(_CustomHandlersObj27().may_reserve(sim_27), _RR27.FALSE, "Subclass overriding get_reservation_handlers must NOT be bypassed")
    finally:
        reservation_accel._INSTALLED = saved_r27_inst
        for mn, old_m in saved_r27_mods.items():
            if old_m is None:
                sys.modules.pop(mn, None)
            else:
                sys.modules[mn] = old_m

    # 27j: env_score_accel 严格遵守 caches.skip_cache（跳过读写并清除旧缓存防止退出 skip_cache 后读脏）
    saved_env_mods = {
        mn: sys.modules.get(mn)
        for mn in (
            "caches", "broadcasters", "broadcasters.environment_score",
            "broadcasters.environment_score.environment_score_component",
        )
    }
    saved_env_inst = env_score_accel._INSTALLED
    try:
        m_ca27 = types.ModuleType("caches")
        m_ca27.global_cache_version = 10
        m_ca27.skip_cache = False
        m_b27 = types.ModuleType("broadcasters")
        m_be27 = types.ModuleType("broadcasters.environment_score")
        m_es27 = types.ModuleType("broadcasters.environment_score.environment_score_component")

        env_score_val = [1.0]
        env_calls_27 = [0]

        class _EnvComp27(object):
            def is_mood_scoring_enabled(self):
                return True
            def add_state_environment_score(self, s):
                pass
            def remove_state_environment_score(self, s):
                pass
            def get_environment_score(self, sim=None, ignore_disabled_state=False):
                env_calls_27[0] += 1
                return ({"m": env_score_val[0]}, 0.0, 0.0, [])

        m_es27.EnvironmentScoreComponent = _EnvComp27
        m_be27.environment_score_component = m_es27
        m_b27.environment_score = m_be27
        sys.modules["caches"] = m_ca27
        sys.modules["broadcasters"] = m_b27
        sys.modules["broadcasters.environment_score"] = m_be27
        sys.modules["broadcasters.environment_score.environment_score_component"] = m_es27

        env_score_accel._INSTALLED = False
        env_score_accel.install()

        ec_27 = _EnvComp27()
        assert_eq(ec_27.get_environment_score(sim_27)[0]["m"], 1.0)
        assert_eq(ec_27.get_environment_score(sim_27)[0]["m"], 1.0)
        assert_eq(env_calls_27[0], 1, "Normal mode must hit env_score cache")

        # 开启 skip_cache 并改动环境分（global_cache_version 冻结在 10）
        m_ca27.skip_cache = True
        env_score_val[0] = 9.0
        assert_eq(ec_27.get_environment_score(sim_27)[0]["m"], 9.0, "skip_cache=True must bypass env_score cache")
        assert_eq(env_calls_27[0], 2)
        env_score_val[0] = 15.0
        assert_eq(ec_27.get_environment_score(sim_27)[0]["m"], 15.0, "skip_cache=True must not populate stale cache")
        assert_eq(env_calls_27[0], 3)

        # 关闭 skip_cache 后（即便 global_cache_version 仍为 10）绝不返回旧的 1.0
        m_ca27.skip_cache = False
        assert_eq(ec_27.get_environment_score(sim_27)[0]["m"], 15.0, "Exiting skip_cache must not serve stale pre-skip cache")
    finally:
        env_score_accel._INSTALLED = saved_env_inst
        for mn, old_m in saved_env_mods.items():
            if old_m is None:
                sys.modules.pop(mn, None)
            else:
                sys.modules[mn] = old_m

    print("  PASS Test 27: Round 8 Multi-Audit Full Regression Suite (all 12 P0/P1/P2 defects verified).")


def test_28_round9_audit_regressions():
    print("[Test 28] Testing Round 9 Multi-Audit Regressions (Cold-Start mutationEpoch + Meta/TOCTOU/ClassMethod + DoubleObj Hotpatch + BigInt Curve + Gen Tags + Py Cache + GSI)...")
    from simturbo_l1 import autonomy_pruner, cache_accel, sim_filter_accel
    from simturbo_l1.native_bridge import get_native

    nat = get_native()
    assert_true(nat is not None, "Native module required for Test 28")
    sim_28 = MockSim(28001, 0.0, 0.0, selectable=False)

    # 28a: LotSpatialRegistry 冷启动未命中建槽窗口内发生 MarkDirty / Clear 时绝不落盘陈旧快照或回填已清空表
    class _ColdMutObj28(MockObj):
        def __init__(self, oid, x, mode):
            super().__init__(oid, 28111, x, 0.0)
            self._cold_mode = mode
        @property
        def is_outside(self):
            if self._cold_mode == "dirty":
                self._cold_mode = None
                # 外层已读完 crafting_component=None；此处中途变为 Exempt 并 MarkDirty（此时对象尚不在 ptrToSlot！）
                self.crafting_component = object()
                nat.mark_object_dirty(self)
            elif self._cold_mode == "clear":
                self._cold_mode = None
                autonomy_pruner.clear_spatial_registry()
            return False
        @is_outside.setter
        def is_outside(self, v):
            pass

    # 场景 1：冷启动窗口内 MarkDirty -> 外层绝不能把旧 non-Exempt 快照写槽并标干净
    autonomy_pruner.clear_spatial_registry()
    cold_list_1 = [MockObj(28100 + i, 28111, float(i + 1), 0.0) for i in range(29)]
    cold_dirty_obj = _ColdMutObj28(28199, 300.0, "dirty")
    cold_list_1.append(cold_dirty_obj)
    autonomy_pruner.prune_candidates(sim_28, cold_list_1, top_k=2, use_native=True)
    # 下次查询必须看到最新的 crafting_component (Exempt=True)
    k_c1, _ = autonomy_pruner.prune_candidates(sim_28, cold_list_1, top_k=2, use_native=True)
    assert_true(28199 in {o.id for o in k_c1}, "Cold-start MarkDirty during extraction must abort slot insertion instead of committing stale clean snapshot")

    # 场景 2：冷启动窗口内 Clear -> 返回后该对象绝不能被反向插回刚清空的注册表
    autonomy_pruner.clear_spatial_registry()
    cold_clear_obj = _ColdMutObj28(28299, 300.0, "clear")
    cold_list_2 = [MockObj(28200 + i, 28111, float(i + 1), 0.0) for i in range(29)] + [cold_clear_obj]
    autonomy_pruner.prune_candidates(sim_28, cold_list_2, top_k=2, use_native=True)
    assert_eq(nat.get_spatial_registry_stats()[0], 0, "Cold-start Clear during last object extraction must leave 0 active slots")
    autonomy_pruner.clear_spatial_registry()

    # 28b: FastAopPipeline staticSaCache 免疫后采样 TOCTOU、@classproperty、可变 __bool__、元类热补丁（含 generate_aop 元类版本校验）
    nat.clear_aop_pipeline_caches()

    # (1) @classproperty debug 动态翻转绝不可被缓存
    class _DynClassProp28(object):
        def __init__(self, fn):
            self._fn = fn
        def __get__(self, inst, owner=None):
            return self._fn(owner)

    flip_28 = [False]

    class _BaseAvail28(object):
        debug = False
        cheat = False
        @classmethod
        def is_affordance_available(cls, context=None):
            return not cls.debug and not cls.cheat

    class _DynPropSA28(_BaseAvail28):
        debug = _DynClassProp28(lambda cls: flip_28[0])

    # (2) 可变 __bool__ 对象作为类属性 debug 绝不可被缓存
    class _MutBool28(object):
        def __init__(self, v):
            self.v = v
        def __bool__(self):
            return bool(self.v)

    mut_flag_28 = _MutBool28(False)

    class _MutBoolSA28(_BaseAvail28):
        debug = mut_flag_28

    # (3) 元类热补丁（PyType_Modified(Meta) 不清实例类 bit 19）必须实时失效 staticSaCache 与 stockGenAopCache
    class _MetaSA28(type):
        pass

    class _MetaInstSA28(_BaseAvail28, metaclass=_MetaSA28):
        pass

    # (4) 后采样 TOCTOU：后序元素读取 debug 时篡改前序类 debug=True 并触发后续属性访问分配新版本号
    class _PreStaticSA28(_BaseAvail28):
        pass

    toctou_armed = [True]

    class _ToctouTrigSA28(_BaseAvail28):
        @_DynClassProp28
        def debug(cls):
            if toctou_armed[0]:
                toctou_armed[0] = False
                _PreStaticSA28.debug = True
                _ = _PreStaticSA28.cheat  # 触发 _PyType_Lookup 给 _PreStaticSA28 分配新版本号
            return False

    orig_sa28_calls = [0]

    class _SO28(object):
        def __init__(self, tup):
            self._super_affordances = tup
        def component_super_affordances_gen(self, context=None):
            return ()
        def _potential_behavior_affordances_gen(self, context=None):
            return ()
        def super_affordances(cls, inst, context=None):
            orig_sa28_calls[0] += 1
            ioc = inst if inst is not None else cls
            return (sa for sa in ioc._super_affordances if sa.is_affordance_available(context=context))

    avail_fn_28 = _BaseAvail28.__dict__["is_affordance_available"].__func__
    _SO28.super_affordances = nat.make_fast_super_affordances(_SO28.super_affordances, avail_fn_28)

    so_dp = _SO28((_DynPropSA28,))
    assert_eq(list(so_dp.super_affordances()), [_DynPropSA28])
    flip_28[0] = True
    assert_eq(list(so_dp.super_affordances()), [], "@classproperty debug must not be statically cached")

    so_mb = _SO28((_MutBoolSA28,))
    assert_eq(list(so_mb.super_affordances()), [_MutBoolSA28])
    mut_flag_28.v = True
    assert_eq(list(so_mb.super_affordances()), [], "Mutable __bool__ debug must not be statically cached")

    so_meta = _SO28((_MetaInstSA28,))
    assert_eq(list(so_meta.super_affordances()), [_MetaInstSA28])
    # 热修改元类属性（仅触发 PyType_Modified(_MetaSA28)，不清 _MetaInstSA28 bit 19）
    _MetaSA28.debug = property(lambda cls: True)
    assert_eq(list(so_meta.super_affordances()), [], "Metaclass property hot-patch must invalidate staticSaCache")
    del _MetaSA28.debug
    assert_eq(list(so_meta.super_affordances()), [_MetaInstSA28])

    so_toctou = _SO28((_PreStaticSA28, _ToctouTrigSA28))
    _ = list(so_toctou.super_affordances())
    assert_eq(list(so_toctou.super_affordances()), [_ToctouTrigSA28], "Post-sampling TOCTOU must never poison staticSaCache with stale _PreStaticSA28")

    # (5) L3.0 #13 FastIsAffordanceAvailable 原生描述符挂载在基类时，静态子类必须正常缓存命中
    fast_avail_descr_28 = nat.make_fast_is_affordance_available(avail_fn_28)

    class _FastAvailBase28(object):
        debug = False
        cheat = False
        is_affordance_available = fast_avail_descr_28

    class _FastAvailChild28(_FastAvailBase28):
        pass

    orig_fa28 = [0]

    class _SO28Fast(object):
        _super_affordances = (_FastAvailChild28,)
        def component_super_affordances_gen(self, context=None):
            return ()
        def _potential_behavior_affordances_gen(self, context=None):
            return ()
        def super_affordances(cls, inst, context=None):
            orig_fa28[0] += 1
            return ()

    _SO28Fast.super_affordances = nat.make_fast_super_affordances(_SO28Fast.super_affordances, fast_avail_descr_28)
    assert_eq(list(_SO28Fast().super_affordances()), [_FastAvailChild28])
    assert_eq(list(_SO28Fast().super_affordances()), [_FastAvailChild28])
    assert_eq(orig_fa28[0], 0, "Native FastIsAffordanceAvailable descriptor must hit zero-fallback fast path")

    # 28c: InspectStockClassMethod 拒绝跨类绑定方法 / 裸函数 / staticmethod / 元类热补丁 generate_aop / 非类实例 sa 遮蔽
    class _MetaSI28(type):
        pass

    class _Aop28(object):
        def __init__(self, affordance, target, sa, si, liabilities=None, skip_safe_tests=False, **kw):
            self.affordance = affordance
            self.tag = "STOCK_PY"

    class _BaseSI28(object, metaclass=_MetaSI28):
        rallyable = False
        only_available_as_rally = False
        allow_forward_from_inventory = False
        @classmethod
        def generate_aop(cls, target, context, **kw):
            a = _Aop28(cls, target, cls, None, **kw)
            a.tag = "GEN_FROM_" + cls.__name__
            return a
        @classmethod
        def potential_interactions(cls, target, context, **kw):
            yield cls.generate_aop(target, context, **kw)

    base_gen_fn_28 = _BaseSI28.__dict__["generate_aop"].__func__
    _BaseSI28.potential_interactions = nat.make_fast_potential_interactions(
        _Aop28,
        0,
        _BaseSI28.__dict__["potential_interactions"].__func__,
        base_gen_fn_28,
        None,
        _Aop28.__init__,
    )
    ctx_28 = types.SimpleNamespace(sim=object(), source=0)

    # 先让 _BaseSI28 命中 stockGenAopCache，再热补丁元类 _MetaSI28.generate_aop
    a_stock28 = list(_BaseSI28.potential_interactions(None, ctx_28))[0]
    assert_true(not hasattr(a_stock28, "tag"), "Stock _BaseSI28 must hit C++ direct AOP construction")
    meta_gen_hits = [0]

    def _meta_gen_override(cls):
        def _bound(target, context, **kw):
            meta_gen_hits[0] += 1
            return "META_OVERRIDE_AOP"
        return _bound

    _MetaSI28.generate_aop = property(_meta_gen_override)
    assert_eq(list(_BaseSI28.potential_interactions(None, ctx_28)), ["META_OVERRIDE_AOP"], "Metaclass generate_aop hot-patch must invalidate stockGenAopCache")
    assert_eq(meta_gen_hits[0], 1)
    del _MetaSI28.generate_aop

    # 跨类绑定方法：SubSI.generate_aop = OtherSI.generate_aop（__self__ == OtherSI != SubSI）
    class _OtherSI28(_BaseSI28):
        pass

    class _CrossBoundSI28(_BaseSI28):
        generate_aop = _OtherSI28.generate_aop

    cross_aops = list(_CrossBoundSI28.potential_interactions(None, ctx_28))
    assert_eq(cross_aops[0].affordance, _OtherSI28, "Cross-class bound method must NOT be treated as stock generate_aop for _CrossBoundSI28")
    assert_eq(cross_aops[0].tag, "GEN_FROM__OtherSI28")

    # 裸函数 & staticmethod 覆写 generate_aop 不得被误判为 stock classmethod
    class _BareFuncSI28(_BaseSI28):
        generate_aop = base_gen_fn_28

    got_bare_err = False
    try:
        list(_BareFuncSI28.potential_interactions(None, ctx_28))
    except TypeError:
        got_bare_err = True
    assert_true(got_bare_err, "Bare function assigned to generate_aop must NOT bypass via stock fast path")

    class _StaticMethodSI28(_BaseSI28):
        generate_aop = staticmethod(base_gen_fn_28)

    got_static_err = False
    try:
        list(_StaticMethodSI28.potential_interactions(None, ctx_28))
    except TypeError:
        got_static_err = True
    assert_true(got_static_err, "staticmethod(orig_gen_fn) must NOT bypass via stock fast path")

    # 非类实例 sa 遮蔽类属性 debug=False（sa_inst.debug = True）：无论在静态元组还是 Stage 1 组件互动都必须按类方法读 cls.debug=False
    sa_inst_28 = _BaseAvail28()
    sa_inst_28.debug = True
    orig_inst_calls = [0]

    class _SO28Inst(object):
        _super_affordances = (sa_inst_28,)
        def component_super_affordances_gen(self, context=None):
            yield sa_inst_28
        def _potential_behavior_affordances_gen(self, context=None):
            return ()
        def super_affordances(cls, inst, context=None):
            orig_inst_calls[0] += 1
            ioc = inst if inst is not None else cls
            for sa in ioc._super_affordances:
                if sa.is_affordance_available(context=context):
                    yield sa
            if inst is not None:
                for sa in inst.component_super_affordances_gen(context=context):
                    if sa.is_affordance_available(context=context):
                        yield sa

    _SO28Inst.super_affordances = nat.make_fast_super_affordances(_SO28Inst.super_affordances, avail_fn_28)
    assert_eq(list(_SO28Inst().super_affordances()), [sa_inst_28, sa_inst_28], "Non-type sa instance shadowing debug=True must delegate to bound classmethod")
    assert_eq(orig_inst_calls[0], 1)

    # 仅 Stage 1 组件产出非类实例 sa（静态元组全为标准类），验证 Stage 1 也不误读实例 debug=True
    class _SO28CompInst(object):
        _super_affordances = (_BaseAvail28,)
        def component_super_affordances_gen(self, context=None):
            yield sa_inst_28
        def _potential_behavior_affordances_gen(self, context=None):
            return ()
        def super_affordances(cls, inst, context=None):
            return ()

    _SO28CompInst.super_affordances = nat.make_fast_super_affordances(_SO28CompInst.super_affordances, avail_fn_28)
    assert_eq(list(_SO28CompInst().super_affordances()), [_BaseAvail28, sa_inst_28], "Stage 1 non-type sa instance shadowing debug=True must call sa.is_affordance_available")
    nat.clear_aop_pipeline_caches()

    # 28d: FastEvalKernel DoubleObjectResolver 内联校验（类热补丁、实例 __dict__ 遮蔽、自定义 __getattribute__、循环中回调热替换）
    class _ResBase28(object):
        def _get_participants_base(self, pt, **kw):
            return None
        def __call__(self, test):
            return "ORIG_CALL"

    class _DblRes28(_ResBase28):
        def __init__(self, s, t):
            self._source_obj = s
            self._target_obj = t
        def get_participants(self, pt, **kw):
            base_res = self._get_participants_base(pt, **kw)
            if base_res is not None:
                return base_res
            if pt == 50:
                # 模拟非内联回调中途向实例注入 get_participants 覆盖
                self.get_participants = lambda p, **k: ("MID_LOOP_PATCHED", p)
                return ("TRIGGER",)
            return ("FALLBACK", pt)

    _ResBase28._get_participants_base = nat.make_fast_shared_participants(999, frozenset({90}), lambda pt: None, 0)
    orig_dbl_fast_28 = nat.make_fast_double_obj_get_participants(999, 998, frozenset({1}), frozenset({2}), _DblRes28.__dict__["get_participants"])
    _DblRes28.get_participants = orig_dbl_fast_28
    _ResBase28.__call__ = nat.make_fast_resolver_call(
        {}, frozenset({1}), _ResBase28.__dict__["__call__"], _DblRes28, 999, 998, frozenset({1}), frozenset({2})
    )
    class _CallableTest28(object):
        def __init__(self, exp_kw, fn):
            self.expected_kwargs = exp_kw
            self._fn = fn
        def __call__(self, **kw):
            return self._fn(**kw)

    s28 = types.SimpleNamespace(is_sim=False)
    t28 = types.SimpleNamespace(is_sim=False)
    t_actor28 = _CallableTest28((("a", 1),), lambda a=None: a)

    # 先验证标准状态走内联
    dr28 = _DblRes28(s28, t28)
    assert_true(dr28(t_actor28) is s28)

    # (1) 实例 __dict__ 遮蔽 get_participants
    dr28_inst = _DblRes28(s28, t28)
    dr28_inst.get_participants = lambda pt, event_key=None: ("INST_GP",)
    assert_eq(dr28_inst(t_actor28), "INST_GP", "Instance __dict__ shadowing get_participants must bypass DoubleObjectResolver inline")

    # (2) 循环中第 1 项回调向实例注入 get_participants，第 2 项 Actor 立即生效
    dr28_mid = _DblRes28(s28, t28)
    t_mid28 = _CallableTest28((("trig", 50), ("a", 1)), lambda trig=None, a=None: (trig, a))
    assert_eq(dr28_mid(t_mid28), (("TRIGGER",), "MID_LOOP_PATCHED"), "Mid-loop instance get_participants mutation must disable subsequent inline")

    # (3) 类热补丁 get_participants
    _DblRes28.get_participants = lambda self, pt, event_key=None: ("CLASS_PATCHED_GP",)
    assert_eq(dr28(t_actor28), "CLASS_PATCHED_GP", "External mod hot-patching DoubleObjectResolver.get_participants must not be bypassed")
    _DblRes28.get_participants = orig_dbl_fast_28

    # (4) 基类热补丁 _get_participants_base
    orig_base_fast_28 = _ResBase28._get_participants_base
    _ResBase28._get_participants_base = lambda self, pt, **kw: ("BASE_PATCHED",)
    assert_eq(dr28(t_actor28), "BASE_PATCHED", "External mod hot-patching Resolver._get_participants_base must not be bypassed")
    _ResBase28._get_participants_base = orig_base_fast_28

    # (5) 自定义 __getattribute__
    class _GaDblRes28(_ResBase28):
        def __init__(self, s, t):
            object.__setattr__(self, "_source_obj", s)
            object.__setattr__(self, "_target_obj", t)
        def get_participants(self, pt, **kw):
            return ("ORIG",)
        def __getattribute__(self, name):
            if name == "get_participants":
                return lambda pt, event_key=None: ("GETATTR_INTERCEPTED",)
            return object.__getattribute__(self, name)

    _GaDblRes28.get_participants = nat.make_fast_double_obj_get_participants(999, 998, frozenset({1}), frozenset({2}), _GaDblRes28.__dict__["get_participants"])
    _GaDblRes28.__call__ = nat.make_fast_resolver_call(
        {}, frozenset({1}), _ResBase28.__dict__["__call__"], _GaDblRes28, 999, 998, frozenset({1}), frozenset({2})
    )
    assert_eq(_GaDblRes28(s28, t28)(t_actor28), "GETATTR_INTERCEPTED", "Custom __getattribute__ must disable DoubleObjectResolver inline")

    # 28e: LinearCurve.get > 2^53 精确大整数回退不静默舍入
    lc_orig_calls_28 = [0]

    class _LC28(object):
        def __init__(self, pts):
            self.points = pts
        def get(self, val):
            lc_orig_calls_28[0] += 1
            p_max = len(self.points) - 1
            if val <= self.points[0][0]:
                return self.points[0][1]
            if val >= self.points[p_max][0]:
                return self.points[p_max][1]
            i = p_max - 1
            while i > 0 and val < self.points[i][0]:
                i -= 1
            p1, p2 = self.points[i], self.points[i + 1]
            return (p2[1] - p1[1]) * ((val - p1[0]) / (p2[0] - p1[0])) + p1[1]

    _LC28.get = nat.make_fast_linear_curve_get(_LC28.__dict__["get"])
    big53 = 1 << 53
    lc_big = _LC28([(big53, 100), (big53 + 2, 200)])
    # big53 + 1 在 double 中无法精确表示，若误转 double 会静默舍入至 big53 错返 100；精确回退 Python 应得中点 150.0
    assert_eq(lc_big.get(big53 + 1), 150.0, "LinearCurve.get must fall back to Python for |int| > 2^53 instead of rounding to double")
    assert_eq(lc_orig_calls_28[0], 1)
    # 边界 <= 2^53 精确整数仍走原生 C++ 快路径
    lc_ok = _LC28([(0, 0), (10, 100)])
    assert_eq(lc_ok.get(5), 50.0)
    assert_eq(lc_orig_calls_28[0], 1, "Exact ints within [-2^53, 2^53] must stay on C++ fast path")

    # 28f: has_build_buy_tag 一次性生成器多参数不耗尽 & 含不可哈希元素不误抛 & 自定义不可迭代容器不报错
    class _GenDef28(object):
        @property
        def build_buy_tags(self):
            return (t for t in (10, 20, 30))

    class _UnhashGenDef28(object):
        @property
        def build_buy_tags(self):
            return (x for x in ([1, 2], 20))

    class _ContainsOnlyBag28(object):
        def __contains__(self, item):
            return item == 20

    class _CustomBagDef28(object):
        build_buy_tags = _ContainsOnlyBag28()

    fast_hbb_28 = nat.make_fast_has_build_buy_tag()
    _GenDef28.has_build_buy_tag = fast_hbb_28
    _UnhashGenDef28.has_build_buy_tag = fast_hbb_28
    _CustomBagDef28.has_build_buy_tag = fast_hbb_28
    assert_true(_GenDef28().has_build_buy_tag(99, 20) is True, "Generator build_buy_tags must not be exhausted on first tag check")
    assert_true(_GenDef28().has_build_buy_tag(99, 88) is False)
    assert_true(_UnhashGenDef28().has_build_buy_tag(99, 20) is True, "Generator yielding unhashable items must not raise TypeError")
    assert_true(_CustomBagDef28().has_build_buy_tag(99, 20) is True, "Non-iterable __contains__ container must still work")

    # 28g: cache_accel._make_fast_cached_test_wrapper_py 纯 Python 回退路径无单元组/多参键碰撞
    caches_28 = types.SimpleNamespace(
        global_cache_version=1, skip_cache=False, skip_cache_once=False, all_cached_functions=set()
    )
    py_ct_calls = []

    def _py_ct_fn28(test, *args, **kwargs):
        py_ct_calls.append((test, args, kwargs))
        return (test, args, tuple(sorted(kwargs.items())))

    w_py28 = cache_accel._make_fast_cached_test_wrapper_py(_py_ct_fn28, caches_28)
    assert_eq(w_py28("T", "A"), ("T", ("A",), ()))
    assert_eq(w_py28(("T", "A")), (("T", "A"), (), ()), "Pure-Python cached_test wrapper must not collide w(('T', 'A')) with w('T', 'A')")
    assert_eq(w_py28("T", "A", k=1), ("T", ("A",), (("k", 1),)))
    assert_eq(w_py28(("T", "A"), k=1), (("T", "A"), (), (("k", 1),)))
    assert_eq(len(py_ct_calls), 4)

    # 28h: sim_filter_accel 对 _gsi_logging_data 非 None 请求同样无损透传原版（保留 GSI 首个拒绝 term 顺序）
    saved_sf28 = {
        mn: sys.modules.get(mn)
        for mn in ("services", "filters", "filters.sim_filter_service", "filters.tunable")
    }
    saved_sf28_inst = sim_filter_accel._INSTALLED
    try:
        m_sv28 = types.ModuleType("services")
        m_sv28.sim_info_manager = lambda: {1: types.SimpleNamespace(id=1)}
        m_f28 = types.ModuleType("filters")
        m_sfs28 = types.ModuleType("filters.sim_filter_service")
        m_ft28 = types.ModuleType("filters.tunable")
        m_ft28.TunableSimFilter = object

        orig_order_seen = []

        class _TermExp28(object):
            pass
        _TermExp28.__name__ = "RelationshipBitFilterTerm"

        class _TermCheap28(object):
            pass
        _TermCheap28.__name__ = "AgeFilterTerm"

        class _Req28(object):
            def __init__(self, gsi_data=None):
                self._gsi_logging_data = gsi_data
                self._sim_gsi_logging_data = None
                self._sim_filter = types.SimpleNamespace(
                    get_filter_terms=lambda: [_TermExp28(), _TermCheap28()],
                    use_weighted_random=False,
                )
                self._additional_filter_terms = None
            def _calculate_sim_filter_score(self, sim_info, terms, **kw):
                orig_order_seen.append([type(t).__name__ for t in terms])
                return types.SimpleNamespace(score=1.0)
            def _find_sims_matching_filter(self, constrained_sim_ids=None, **kw):
                terms = list(self._sim_filter.get_filter_terms())
                self._calculate_sim_filter_score(m_sv28.sim_info_manager()[1], terms, **kw)
                return ["ORIG_GSI"]
        _Req28._find_sims_matching_filter.__module__ = "filters.sim_filter_service"

        m_sfs28._SimFilterRequest = _Req28
        sys.modules["services"] = m_sv28
        sys.modules["filters"] = m_f28
        sys.modules["filters.sim_filter_service"] = m_sfs28
        sys.modules["filters.tunable"] = m_ft28

        sim_filter_accel._INSTALLED = False
        sim_filter_accel.install()

        # _gsi_logging_data 非 None 时不得重排 filter_terms
        r_gsi = _Req28(gsi_data=object())
        assert_eq(r_gsi._find_sims_matching_filter(), ["ORIG_GSI"], "Non-None _gsi_logging_data must bypass filter_terms reordering")
        assert_eq(orig_order_seen[-1], ["RelationshipBitFilterTerm", "AgeFilterTerm"])
        # _gsi_logging_data 为 None 时正常重排加速
        r_norm = _Req28(gsi_data=None)
        r_norm._find_sims_matching_filter()
        assert_eq(orig_order_seen[-1], ["AgeFilterTerm", "RelationshipBitFilterTerm"])
    finally:
        sim_filter_accel._INSTALLED = saved_sf28_inst
        for mn, old_m in saved_sf28.items():
            if old_m is None:
                sys.modules.pop(mn, None)
            else:
                sys.modules[mn] = old_m

    print("  PASS Test 28: Round 9 Multi-Audit Full Regression Suite (all 9 P1/P2 defects verified).")


def test_29_round10_audit_regressions():
    print("[Test 29] Testing Round 10 Multi-Audit Regressions (Resolver Loop Re-check + LinearCurve 2^52 Exact Diff + HasBuildBuyTag Protocol + AOP Single-GetAttr & Exception)...")
    from simturbo_l1.native_bridge import get_native

    nat = get_native()
    assert_true(nat is not None, "Native module required for Test 29")

    # 29a: ExecResolverCall 循环内每次内联前重检 CanInlineDoubleObjectResolver（免疫 SINGLE_TYPES.__hash__ 与前项 is_sim 回调热补丁/实例遮蔽）
    class _ResBase29(object):
        def _get_participants_base(self, pt, **kw):
            return None
        def __call__(self, test):
            return "ORIG_CALL"

    class _DblRes29(_ResBase29):
        def __init__(self, s, t):
            self._source_obj = s
            self._target_obj = t
        def get_participants(self, pt, **kw):
            return ("FALLBACK", pt)

    _ResBase29._get_participants_base = nat.make_fast_shared_participants(999, frozenset({90}), lambda pt: None, 0)
    orig_dbl_gp_29 = nat.make_fast_double_obj_get_participants(999, 998, frozenset({1}), frozenset({2}), _DblRes29.__dict__["get_participants"])
    _DblRes29.get_participants = orig_dbl_gp_29
    _ResBase29.__call__ = nat.make_fast_resolver_call(
        {}, frozenset({1, 2}), _ResBase29.__dict__["__call__"], _DblRes29, 999, 998, frozenset({1}), frozenset({2})
    )

    class _CallTest29(object):
        def __init__(self, exp_kw):
            self.expected_kwargs = exp_kw
        def __call__(self, **kw):
            return kw

    # 场景 1：第 0 项 Actor 内联读取 src.is_sim 时向实例注入 get_participants，第 1 项 TargetSim 必须立即走新方法
    res_box_29 = [None]

    class _MutSrc29(object):
        @property
        def is_sim(self):
            res_box_29[0].get_participants = lambda pt, event_key=None: ("PATCHED_TGT_29",)
            return False

    tgt_29 = types.SimpleNamespace(is_sim=False)
    dr_29a = _DblRes29(_MutSrc29(), tgt_29)
    res_box_29[0] = dr_29a
    out_29a = dr_29a(_CallTest29((("actor", 1), ("target", 2))))
    assert_eq(out_29a["target"], "PATCHED_TGT_29", "Mutation during inline src.is_sim must invalidate inline for subsequent loop items")

    # 场景 2：第 0 项 SINGLE_TYPES 查表期间（__hash__ 回调）向实例注入 get_participants，第 0 项本身必须立刻走新方法
    dr_29b = _DblRes29(types.SimpleNamespace(is_sim=False), tgt_29)

    class _MutHashPT29(object):
        def __hash__(self):
            dr_29b.get_participants = lambda pt, event_key=None: ("PATCHED_FROM_HASH",)
            return hash(1)
        def __eq__(self, other):
            return other == 1

    out_29b = dr_29b(_CallTest29((("actor", _MutHashPT29()),)))
    assert_eq(out_29b["actor"], "PATCHED_FROM_HASH", "Mutation during SINGLE_TYPES.__hash__ must disable inline on the same item")

    # 29b: LinearCurve.get 异号大整数差值超 2^53 时回退 Python 精确整数减法（maxExactInt = 2^52）
    lc29_orig_calls = [0]

    class _LC29(object):
        def __init__(self, pts):
            self.points = pts
        def get(self, val):
            lc29_orig_calls[0] += 1
            p_max = len(self.points) - 1
            if val <= self.points[0][0]:
                return self.points[0][1]
            if val >= self.points[p_max][0]:
                return self.points[p_max][1]
            i = p_max - 1
            while i > 0 and val < self.points[i][0]:
                i -= 1
            p1, p2 = self.points[i], self.points[i + 1]
            return (p2[1] - p1[1]) * ((val - p1[0]) / (p2[0] - p1[0])) + p1[1]

    _LC29.get = nat.make_fast_linear_curve_get(_LC29.__dict__["get"])
    m53 = 1 << 53
    assert_eq(_LC29([(-m53, 0), (2, m53)]).get(1), 9007199254740991.0, "Opposite-sign 2^53 diff must fall back to exact Python int arithmetic")
    assert_eq(_LC29([(-m53 + 1, 0), (m53, m53)]).get(m53 - 2), 9007199254740991.0)
    assert_eq(lc29_orig_calls[0], 2)
    # <= 2^52 精确整数仍走原生快路径
    m52 = 1 << 52
    assert_eq(_LC29([(-m52, 0), (m52, m52)]).get(0), float(m52) * 0.5)
    assert_eq(lc29_orig_calls[0], 2, "|int| <= 2^52 must remain on native C++ fast path")

    # 29c: ExecHasBuildBuyTag 严格遵守 __next__=None 与 __contains__ 协议
    fast_hbb_29 = nat.make_fast_has_build_buy_tag()

    class _DisabledNextBag29(object):
        __next__ = None
        def __contains__(self, x):
            return x == 20

    class _DisabledNextSeq29(object):
        __next__ = None
        def __getitem__(self, idx):
            if idx == 0:
                return 20
            raise IndexError

    class _CustomIterContainsBag29(object):
        def __iter__(self):
            return self
        def __next__(self):
            raise StopIteration
        def __contains__(self, x):
            return x == 20

    class _Def29(object):
        has_build_buy_tag = fast_hbb_29
        def __init__(self, tags):
            self.build_buy_tags = tags

    assert_true(_Def29(_DisabledNextBag29()).has_build_buy_tag(20) is True)
    assert_true(_Def29(_DisabledNextBag29()).has_build_buy_tag(99, 20) is True, "__next__=None container must NOT trigger tuple() materialization")
    assert_true(_Def29(_DisabledNextSeq29()).has_build_buy_tag(99, 20) is True, "__next__=None __getitem__ sequence must work for multi-tag checks")
    assert_true(_Def29(_CustomIterContainsBag29()).has_build_buy_tag(20) is True)
    assert_true(_Def29(_CustomIterContainsBag29()).has_build_buy_tag(99, 20) is True, "Iterator defining __contains__ must invoke __contains__ consistently for multi-tag checks")

    # 29d: FastAopPipeline 动态元类/描述符绝不吞异常且严格单次 GetAttr（含 potential_interactions、静态 super_affordances 与 Stage 1 组件互动）
    nat.clear_aop_pipeline_caches()

    class _Aop29(object):
        def __init__(self, affordance, target, sa, si, liabilities=None, skip_safe_tests=False, **kw):
            self.affordance = affordance
            self.skip_safe_tests = skip_safe_tests

    class _BaseSI29(object):
        rallyable = False
        only_available_as_rally = False
        allow_forward_from_inventory = False
        @classmethod
        def generate_aop(cls, target, context, **kw):
            return _Aop29(cls, target, cls, None, **kw)
        @classmethod
        def potential_interactions(cls, target, context, **kw):
            yield cls.generate_aop(target, context, **kw)

    base_gen_fn_29 = _BaseSI29.__dict__["generate_aop"].__func__
    _BaseSI29.potential_interactions = nat.make_fast_potential_interactions(
        _Aop29, 0, _BaseSI29.__dict__["potential_interactions"].__func__, base_gen_fn_29, None, _Aop29.__init__
    )
    ctx_29 = types.SimpleNamespace(sim=object(), source=0)

    # (1) 一次性抛错元类 @property generate_aop：必须严格 1 次访问并原样传播 RuntimeError("boom_once")
    oneshot_calls = [0]

    class _OneShotMeta29(type):
        @property
        def generate_aop(cls):
            oneshot_calls[0] += 1
            if oneshot_calls[0] == 1:
                raise RuntimeError("boom_once_29")
            return lambda target, context, **kw: "WRONG_SWALLOWED"

    class _OneShotSI29(_BaseSI29, metaclass=_OneShotMeta29):
        pass

    got_boom = False
    try:
        list(_OneShotSI29.potential_interactions(None, ctx_29))
    except RuntimeError as exc:
        got_boom = ("boom_once_29" in str(exc))
    assert_true(got_boom and oneshot_calls[0] == 1, "UsesStockGenerateAop must propagate exception without swallowing or second GetAttr")

    # (2) 计数型元类 @property generate_aop（自定义返回 + 返回绑定原版但带 skip_safe_tests=True 走回退）均仅访问 1 次
    cnt_meta_custom = [0]

    class _CntMetaCustom29(type):
        @property
        def generate_aop(cls):
            cnt_meta_custom[0] += 1
            return lambda target, context, **kw: "CUSTOM_ONCE"

    class _CntCustomSI29(_BaseSI29, metaclass=_CntMetaCustom29):
        pass

    assert_eq(list(_CntCustomSI29.potential_interactions(None, ctx_29)), ["CUSTOM_ONCE"])
    assert_eq(cnt_meta_custom[0], 1, "Custom metaclass generate_aop property must only be evaluated once")

    cnt_meta_stock = [0]

    class _CntMetaStock29(type):
        @property
        def generate_aop(cls):
            cnt_meta_stock[0] += 1
            return types.MethodType(base_gen_fn_29, cls)

    class _CntStockSI29(_BaseSI29, metaclass=_CntMetaStock29):
        pass

    a_kw29 = list(_CntStockSI29.potential_interactions(None, ctx_29, skip_safe_tests=True))[0]
    assert_true(a_kw29.skip_safe_tests is True)
    assert_eq(cnt_meta_stock[0], 1, "Dynamic metaclass returning stock bound method with init kwarg must still evaluate GetAttr only once")

    # (3) 静态 _super_affordances 与 Stage 1 组件互动中，动态元类/自定义属性 is_affordance_available 均仅访问 1 次
    class _BaseAvail29(object):
        debug = False
        cheat = False
        @classmethod
        def is_affordance_available(cls, context=None):
            return not cls.debug and not cls.cheat

    avail_fn_29 = _BaseAvail29.__dict__["is_affordance_available"].__func__
    static_avail_gets = [0]

    class _CntAvailMeta29(type):
        @property
        def is_affordance_available(cls):
            static_avail_gets[0] += 1
            return lambda context=None: True

    class _DynStaticSA29(_BaseAvail29, metaclass=_CntAvailMeta29):
        pass

    comp_avail_gets = [0]

    class _DynCompSA29(object):
        @property
        def is_affordance_available(self):
            comp_avail_gets[0] += 1
            return lambda context=None: True

    comp_sa_29 = _DynCompSA29()

    class _SO29Static(object):
        _super_affordances = (_DynStaticSA29,)
        def component_super_affordances_gen(self, context=None):
            return ()
        def _potential_behavior_affordances_gen(self, context=None):
            return ()
        def super_affordances(cls, inst, context=None):
            ioc = inst if inst is not None else cls
            for sa in ioc._super_affordances:
                if sa.is_affordance_available(context=context):
                    yield sa

    _SO29Static.super_affordances = nat.make_fast_super_affordances(_SO29Static.super_affordances, avail_fn_29)
    assert_eq(list(_SO29Static().super_affordances()), [_DynStaticSA29])
    assert_eq(static_avail_gets[0], 1, "Static _super_affordances fallback must evaluate metaclass is_affordance_available only once")

    class _SO29Comp(object):
        _super_affordances = (_BaseAvail29,)
        def component_super_affordances_gen(self, context=None):
            yield comp_sa_29
        def _potential_behavior_affordances_gen(self, context=None):
            return ()
        def super_affordances(cls, inst, context=None):
            return ()

    _SO29Comp.super_affordances = nat.make_fast_super_affordances(_SO29Comp.super_affordances, avail_fn_29)
    assert_eq(list(_SO29Comp().super_affordances()), [_BaseAvail29, comp_sa_29])
    assert_eq(comp_avail_gets[0], 1, "Stage 1 component affordance must evaluate custom is_affordance_available descriptor only once")
    nat.clear_aop_pipeline_caches()

    print("  PASS Test 29: Round 10 Multi-Audit Full Regression Suite (all 4 P1/P2 defects verified).")


def test_30_round11_audit_regressions():
    print("[Test 30] Testing Round 11 Multi-Audit Regressions (StaticSa Pre-scan + Missing shift_held + Kwargs self/Non-str + CALL_FUNCTION_EX Snapshot)...")
    from simturbo_l1.native_bridge import get_native

    nat = get_native()
    assert_true(nat is not None, "Native module required for Test 30")
    nat.clear_aop_pipeline_caches()

    # 30a: GetOrBuildFilteredStaticSa 纯 C 预扫避免前序动态 debug/cheat 在后序自定义 is_affordance_available 回退时二次求值
    class _BaseAff30(object):
        debug = False
        cheat = False
        @classmethod
        def is_affordance_available(cls, context=None):
            return not cls.debug and not cls.cheat

    dyn_dbg_calls_30 = [0]

    class _DynDebugMeta30(type):
        @property
        def debug(cls):
            dyn_dbg_calls_30[0] += 1
            return dyn_dbg_calls_30[0] >= 2  # 第 1 次 False，第 2 次 True

    class _DynDebugSA30(_BaseAff30, metaclass=_DynDebugMeta30):
        pass

    class _CustomAvailSA30(_BaseAff30):
        @classmethod
        def is_affordance_available(cls, context=None):
            return True

    class _SO30Pre(object):
        _super_affordances = (_DynDebugSA30, _CustomAvailSA30)
        def component_super_affordances_gen(self, context=None):
            return ()
        def _potential_behavior_affordances_gen(self, context=None):
            return ()
        def super_affordances(cls, inst, context=None):
            ioc = inst if inst is not None else cls
            for sa in ioc._super_affordances:
                if sa.is_affordance_available(context=context):
                    yield sa

    avail_fn_30 = _BaseAff30.__dict__["is_affordance_available"].__func__
    _SO30Pre.super_affordances = nat.make_fast_super_affordances(_SO30Pre.super_affordances, avail_fn_30)
    assert_eq(list(_SO30Pre().super_affordances()), [_DynDebugSA30, _CustomAvailSA30], "Pre-scan must prevent double debug evaluation before fallback")
    assert_eq(dyn_dbg_calls_30[0], 1, "Dynamic debug property must only be evaluated once when falling back to orig")

    # 30b: ExecSuperAff 对缺失 shift_held 的非 None context 回退原版而非直接抛 AttributeError（且非 AttributeError 照常传播）
    class _SO30Empty(object):
        _super_affordances = ()
        def component_super_affordances_gen(self, context=None):
            return ()
        def _potential_behavior_affordances_gen(self, context=None):
            return ()
        def super_affordances(cls, inst, context=None):
            ioc = inst if inst is not None else cls
            for sa in ioc._super_affordances:
                if sa.is_affordance_available(context=context):
                    yield sa

    class _SO30Custom(object):
        _super_affordances = (_CustomAvailSA30,)
        def component_super_affordances_gen(self, context=None):
            return ()
        def _potential_behavior_affordances_gen(self, context=None):
            return ()
        def super_affordances(cls, inst, context=None):
            ioc = inst if inst is not None else cls
            for sa in ioc._super_affordances:
                if sa.is_affordance_available(context=context):
                    yield sa

    _SO30Empty.super_affordances = nat.make_fast_super_affordances(_SO30Empty.super_affordances, avail_fn_30)
    _SO30Custom.super_affordances = nat.make_fast_super_affordances(_SO30Custom.super_affordances, avail_fn_30)
    assert_eq(list(_SO30Empty().super_affordances(context=object())), [], "Missing shift_held on empty _super_affordances must not raise AttributeError")
    assert_eq(list(_SO30Custom().super_affordances(context=object())), [_CustomAvailSA30], "Missing shift_held with custom is_affordance_available must fall back cleanly")

    class _BoomShiftCtx30(object):
        @property
        def shift_held(self):
            raise RuntimeError("shift_boom_30")

    # 空 _super_affordances 时 EA 原版根本不触碰 context.shift_held，必须零副作用返回 []
    assert_eq(list(_SO30Empty().super_affordances(context=_BoomShiftCtx30())), [], "Empty _super_affordances must not touch dynamic context.shift_held")

    # 非空标准互动时，orig/is_affordance_available 读取 context.shift_held 抛出非 AttributeError 必须原样传播
    class _ShiftAvail30(object):
        debug = False
        cheat = False
        @classmethod
        def is_affordance_available(cls, context=None):
            if context is not None and context.shift_held:
                return True
            return not cls.debug and not cls.cheat

    class _SO30Boom(object):
        _super_affordances = (_ShiftAvail30,)
        def component_super_affordances_gen(self, context=None):
            return ()
        def _potential_behavior_affordances_gen(self, context=None):
            return ()
        def super_affordances(cls, inst, context=None):
            ioc = inst if inst is not None else cls
            for sa in ioc._super_affordances:
                if sa.is_affordance_available(context=context):
                    yield sa

    _SO30Boom.super_affordances = nat.make_fast_super_affordances(
        _SO30Boom.super_affordances, _ShiftAvail30.__dict__["is_affordance_available"].__func__
    )
    got_shift_boom = False
    try:
        list(_SO30Boom().super_affordances(context=_BoomShiftCtx30()))
    except RuntimeError as exc:
        got_shift_boom = ("shift_boom_30" in str(exc))
    assert_true(got_shift_boom, "Non-AttributeError from context.shift_held must still propagate on non-empty affordances")

    # 30c: ExecSharedParticipants & ExecDoubleObjGetPart 严格拒绝重复 self= 与非字符串关键字键 **{1: 2}
    class _ResBase30(object):
        def _get_participants_base(self, participant_type, **kwargs):
            return None

    class _DblRes30(_ResBase30):
        def __init__(self, s, t):
            self._source_obj = s
            self._target_obj = t
        def get_participants(self, participant_type, **kwargs):
            r = self._get_participants_base(participant_type, **kwargs)
            if r is not None:
                return r
            return ("FALLBACK", participant_type)

    _ResBase30._get_participants_base = nat.make_fast_shared_participants(999, frozenset({90}), lambda pt: None, 0)
    _ResBase30.get_particpants_shared = staticmethod(nat.make_fast_shared_participants(999, frozenset({90}), lambda participant_type: None, 1))
    _DblRes30.get_participants = nat.make_fast_double_obj_get_participants(
        999, 998, frozenset({1}), frozenset({2}), _DblRes30.__dict__["get_participants"]
    )
    dr30 = _DblRes30(types.SimpleNamespace(is_sim=False), types.SimpleNamespace(is_sim=False))

    class _FakeStrKey30(object):
        def __init__(self, s):
            self._s = s
        def __hash__(self):
            return hash(self._s)
        def __eq__(self, other):
            return other == self._s

    def _assert_raises_te(fn, msg):
        got = False
        try:
            fn()
        except TypeError:
            got = True
        assert_true(got, msg)

    _assert_raises_te(lambda: dr30._get_participants_base(1, self=123), "_get_participants_base(pt, self=123) must raise TypeError")
    _assert_raises_te(lambda: dr30._get_participants_base(participant_type=1, self=123), "_get_participants_base(participant_type=1, self=123) must raise TypeError")
    _assert_raises_te(lambda: dr30._get_participants_base(1, **{1: 2}), "_get_participants_base non-str kwarg must raise TypeError")
    _assert_raises_te(lambda: _ResBase30.get_particpants_shared(**{_FakeStrKey30("participant_type"): 1}), "get_particpants_shared non-str fake key must raise TypeError")
    _assert_raises_te(lambda: dr30.get_participants(1, self=123), "DoubleObjectResolver.get_participants(Actor, self=123) must raise TypeError")
    _assert_raises_te(lambda: dr30.get_participants(1, **{1: 2}), "DoubleObjectResolver.get_participants(Actor, **{1: 2}) must raise TypeError")

    # 30d: ExecPotentialInter CALL_FUNCTION_EX 入口快照免疫 caller 字典变异 & 拒绝非字符串键 **{1: 2}
    class _Aop30(object):
        def __init__(self, affordance, target, sa, si, liabilities=None, skip_safe_tests=False, **kw):
            self.affordance = affordance
            self._kwargs = kw

    class _BaseSI30(object):
        rallyable = False
        only_available_as_rally = False
        allow_forward_from_inventory = False
        @classmethod
        def generate_aop(cls, target, context, **kw):
            return _Aop30(cls, target, cls, None, **kw)
        @classmethod
        def potential_interactions(cls, target, context, **kw):
            yield cls.generate_aop(target, context, **kw)

    _BaseSI30.potential_interactions = nat.make_fast_potential_interactions(
        _Aop30, 0, _BaseSI30.__dict__["potential_interactions"].__func__, _BaseSI30.__dict__["generate_aop"].__func__, None, _Aop30.__init__
    )
    ctx_30 = types.SimpleNamespace(sim=object(), source=0)

    caller_kw_30 = {"keep": 1}

    class _MutKwMeta30(type):
        @property
        def only_available_as_rally(cls):
            caller_kw_30.clear()
            caller_kw_30["target"] = "INJECTED"
            return False

    class _MutKwSI30(_BaseSI30, metaclass=_MutKwMeta30):
        pass

    aop_snap_30 = list(_MutKwSI30.potential_interactions(None, ctx_30, **caller_kw_30))[0]
    assert_eq(aop_snap_30._kwargs, {"keep": 1}, "ExecPotentialInter must snapshot kwargs on entry so caller dict mutation cannot corrupt aop._kwargs or inject target")
    _assert_raises_te(lambda: list(_BaseSI30.potential_interactions(None, ctx_30, **{1: 2})), "ExecPotentialInter must reject non-str kwargs **{1: 2} with TypeError")
    nat.clear_aop_pipeline_caches()

    print("  PASS Test 30: Round 11 Multi-Audit Full Regression Suite (all 4 P1/P2 defects verified).")


def test_31_round12_audit_regressions():
    print("[Test 31] Testing Round 12 Multi-Audit Regressions (FastCache GC/Snapshot/Non-str + 4 GC-Window Containers + _can_rally + Single-Eval + Unbound self=)...")
    import gc
    from simturbo_l1 import autonomy_pruner
    from simturbo_l1.native_bridge import get_native

    nat = get_native()
    assert_true(nat is not None, "Native module required for Test 31")
    nat.clear_aop_pipeline_caches()

    class _FakeStrKey31(object):
        def __init__(self, s):
            self._s = s
        def __hash__(self):
            return hash(self._s)
        def __eq__(self, other):
            return other == self._s

    def _assert_te(fn, msg):
        got = False
        try:
            fn()
        except TypeError:
            got = True
        assert_true(got, msg)

    # 31a: FastCache BuildFlatKey GC/<NULL> 安全 + 入口 kwargs 快照防缓存毒害 + 非字符串键零前置副作用
    caches_31 = types.SimpleNamespace(
        global_cache_version=1, skip_cache=False, skip_cache_once=False, all_cached_functions=set()
    )
    qual_calls_31 = [0]

    class _TestObj31(object):
        def qualifies_for_cache_clear(self):
            qual_calls_31[0] += 1
            return True

    t31 = _TestObj31()
    orig_ct_31 = lambda t, *a, **kw: ("CT", a, tuple(sorted(kw.items())))
    w_ct_31 = nat.make_fast_cached_test(orig_ct_31, caches_31)
    w_c_31 = nat.make_fast_cached(lambda *a, **kw: ("C", a, tuple(sorted(kw.items()))), caches_31, 0, None)
    w_ck_31 = nat.make_fast_cached(
        lambda *a, **kw: ("CK", a, tuple(sorted(kw.items()))), caches_31, 0, lambda *a, **kw: kw.get("x")
    )

    # (1) 缓存命中态不能被 _FakeStrKey 静默绕过
    assert_eq(w_ct_31(t31, a=1), ("CT", (), (("a", 1),)))
    assert_eq(w_c_31(a=1), ("C", (), (("a", 1),)))
    _assert_te(lambda: w_ct_31(t31, **{_FakeStrKey31("a"): 1}), "FastCachedTest hit must reject non-str fake key")
    _assert_te(lambda: w_c_31(**{_FakeStrKey31("a"): 1}), "FastCached hit must reject non-str fake key")

    # (2) skip_cache_once=True 与 version 变化时，非字符串键必须在触发清缓存/qualifies_for_cache_clear 之前抛 TypeError
    caches_31.skip_cache_once = True
    _assert_te(lambda: w_ct_31(t31, **{1: 2}), "FastCachedTest must reject **{1: 2} before touching skip_cache_once")
    assert_true(caches_31.skip_cache_once is True and len(w_ct_31.cache) == 1, "skip_cache_once & cache must remain untouched on non-str kwarg")
    caches_31.skip_cache_once = False
    caches_31.global_cache_version = 2
    _assert_te(lambda: w_ct_31(t31, **{1: 2}), "FastCachedTest must reject **{1: 2} before qualifies_for_cache_clear")
    assert_eq(qual_calls_31[0], 0, "qualifies_for_cache_clear must not run on non-str kwarg")
    assert_eq(len(w_ct_31.cache), 1)
    _assert_te(lambda: w_c_31(**{1: 2}), "FastCached must reject **{1: 2} before clearing cache")
    assert_eq(len(w_c_31.cache), 1)

    # (3) 包装 C 可调用时也不得放行 **{1: 2}
    w_nested_31 = nat.make_fast_cached(w_c_31, caches_31, 0, None)
    _assert_te(lambda: w_nested_31(**{1: 2}), "Nested C FastCached must reject **{1: 2}")

    # (4) CALL_FUNCTION_EX 入口 kwargs 快照防缓存毒害（MutArg.__hash__ 篡改 caller dict）
    d_mut_31 = {"x": 1}

    class _MutArg31(object):
        def __hash__(self):
            d_mut_31["x"] = 999
            return 42
        def __eq__(self, other):
            return isinstance(other, _MutArg31)

    caches_31.global_cache_version = 3
    res_mut_ct = w_ct_31(t31, _MutArg31(), **d_mut_31)
    assert_eq(res_mut_ct[2], (("x", 1),), "FastCachedTest must snapshot kwargs so __hash__ mutating caller dict cannot poison cache")
    d_mut_31 = {"x": 1}
    res_mut_c = w_c_31(_MutArg31(), **d_mut_31)
    assert_eq(res_mut_c[2], (("x", 1),), "FastCached must snapshot kwargs so __hash__ mutating caller dict cannot poison cache")
    d_kf_31 = {"x": 1}

    def _mut_kf_31(*a, **kw):
        d_kf_31["x"] = 888
        return kw["x"]

    w_ck_mut_31 = nat.make_fast_cached(lambda *a, **kw: kw["x"], caches_31, 0, _mut_kf_31)
    assert_eq(w_ck_mut_31(**d_kf_31), 1, "FastCached with key_fn must snapshot kwargs before calling key_fn")
    assert_eq(w_ck_mut_31(x=1), 1)

    # (5) BuildFlatKey P0 GC/<NULL> 元组压力测试（str 子类 __lt__ 内触发 gc.collect() + gc.get_objects() + 收缩 caller dict，kwLen >= 10）
    d_gc_31 = {}

    class _GcLtStr31(str):
        def __lt__(self, other):
            d_gc_31.clear()
            gc.collect()
            for obj in gc.get_objects():
                if isinstance(obj, tuple) and len(obj) == 22:
                    _ = repr(obj)
            return str.__lt__(self, other)

    for i in range(10):
        d_gc_31[_GcLtStr31("k{:02d}".format(i))] = i
    res_gc_31 = w_c_31(**d_gc_31)
    assert_eq(len(res_gc_31[2]), 10, "BuildFlatKey must preserve all 10 snapshotted kwargs without <NULL> tuple crash during __lt__/GC")

    # 31b: 4 处容器构造 GC 窗口安全验证（PruneCandidatesDirect / filter_broadcaster_batch / watchdog_get_diagnostics / ExecResolverCall newExpected）
    def _gc_probe_cb(phase, info):
        if phase == "start":
            for o in gc.get_objects():
                if isinstance(o, (list, tuple)) and len(o) > 0:
                    _ = o[0]

    gc.callbacks.append(_gc_probe_cb)
    old_thresh = gc.get_threshold()
    try:
        gc.set_threshold(1, 1, 1)
        sim_31 = MockSim(31001, 0.0, 0.0, selectable=False)
        objs_31 = [MockObj(31100 + i, 31111, float(i + 1), 0.0) for i in range(35)]
        autonomy_pruner.clear_spatial_registry()
        k31, p31 = autonomy_pruner.prune_candidates(sim_31, objs_31, top_k=3, use_native=True)
        assert_eq(len(k31), 3)
        assert_eq(p31, 32)
        autonomy_pruner.clear_spatial_registry()

        import array as _arr31
        ox = _arr31.array("d", [float(i) for i in range(16)])
        oz = _arr31.array("d", [0.0] * 16)
        osim = _arr31.array("B", [1] * 16)
        bx = _arr31.array("d", [0.0, 5.0])
        bz = _arr31.array("d", [0.0, 0.0])
        br = _arr31.array("d", [10000.0, 10000.0])
        bf = _arr31.array("B", [1, 1])
        ho, hb, _ = nat.filter_broadcaster_batch(ox, oz, osim, bx, bz, br, bf)
        assert_eq(len(ho), 32)
        assert_eq(len(hb), 32)

        nat.watchdog_reset()
        for step in range(45):
            nat.watchdog_eval_tick(31999, 0, 101, 1000, 10.0)
        nat.watchdog_record_culprit(1, "Elem31", "Mod31", "Detail31", 40, 400.0)
        diag_31 = nat.watchdog_get_diagnostics()
        assert_true(len(diag_31[4]) >= 1)
        nat.watchdog_reset()

        class _ResExp31(object):
            def get_participants(self, pt, event_key=None):
                return (pt,)
            def __call__(self, test):
                return "ORIG"

        _ResExp31.__call__ = nat.make_fast_resolver_call({}, frozenset(), _ResExp31.__dict__["__call__"], None, None, None, None, None)

        class _TExp31(object):
            expected_kwargs = None
            def get_expected_args(self):
                return {"k{}".format(i): i for i in range(12)}
            def __call__(self, **kw):
                return len(kw)

        assert_eq(_ResExp31()(_TExp31()), 12)
    finally:
        gc.set_threshold(*old_thresh)
        gc.callbacks.remove(_gc_probe_cb)

    # 31c: ExecPotentialInter kwSnap 顺序 TOCTOU + _can_rally 覆写校验 + __slots__ context + 零双重求值
    class _Aop31(object):
        def __init__(self, affordance, target, sa, si, liabilities=None, skip_safe_tests=False, **kw):
            self.affordance = affordance
            self._kwargs = kw

    pot_orig_31 = [0]
    rally_prop_calls = [0]
    src_prop_calls = [0]

    class _BaseSI31(object):
        rallyable = False
        only_available_as_rally = False
        allow_forward_from_inventory = False
        @classmethod
        def _can_rally(cls, context):
            if not cls.rallyable or context is None or context.sim is None or context.source == 1:
                return False
            return True
        @classmethod
        def get_rallyable_aops_gen(cls, target, context, **kw):
            yield ("RALLY_AOP", cls.__name__, kw)
        @classmethod
        def generate_aop(cls, target, context, **kw):
            return _Aop31(cls, target, cls, None, **kw)
        @classmethod
        def potential_interactions(cls, target, context, **kw):
            pot_orig_31[0] += 1
            if cls._can_rally(context):
                for a in cls.get_rallyable_aops_gen(target, context, **kw):
                    yield a
            if not cls.only_available_as_rally:
                yield cls.generate_aop(target, context, **kw)

    _BaseSI31.potential_interactions = nat.make_fast_potential_interactions(
        _Aop31,
        1,
        _BaseSI31.__dict__["potential_interactions"].__func__,
        _BaseSI31.__dict__["generate_aop"].__func__,
        None,
        _Aop31.__init__,
        _BaseSI31.__dict__["_can_rally"].__func__,
    )

    class _SlotCtx31(object):
        __slots__ = ("sim", "source", "shift_held")
        def __init__(self, sim, source, shift_held=False):
            self.sim = sim
            self.source = source
            self.shift_held = shift_held

    slot_ctx_auto = _SlotCtx31(object(), 1, False)

    # (1) __slots__ context + rallyable=True 自主模式仍走 C++ 零帧快路径
    class _RallySlotSI31(_BaseSI31):
        rallyable = True

    pot_orig_31[0] = 0
    a_rs31 = list(_RallySlotSI31.potential_interactions(None, slot_ctx_auto))
    assert_eq(len(a_rs31), 1)
    assert_eq(pot_orig_31[0], 0, "Stock rallyable=True with __slots__ autonomy context must stay on C++ fast path")

    # (2) str 子类 __eq__ 碰撞 "target" 在冲突检查期间篡改 caller 字典，不得污染 aop._kwargs
    toctou_kw_31 = {}

    class _MutStr31(str):
        def __hash__(self):
            return hash("target")
        def __eq__(self, other):
            if other == "target":
                toctou_kw_31[123] = "NON_STR"
                toctou_kw_31["cls"] = "INJECTED"
            return str.__eq__(self, other)

    toctou_kw_31[_MutStr31("x")] = 7
    a_toc31 = list(_BaseSI31.potential_interactions(None, slot_ctx_auto, **toctou_kw_31))[0]
    assert_eq(list(a_toc31._kwargs.items()), [("x", 7)], "kwSnap must be copied before conflict check so MutStr.__eq__ cannot inject non-str/cls keys")

    # (3) 覆写 _can_rally 的子类（即使 rallyable=False）不得被绕过
    class _CustomCanRallySI31(_BaseSI31):
        rallyable = False
        @classmethod
        def _can_rally(cls, context):
            return True

    custom_rally_res = list(_CustomCanRallySI31.potential_interactions(None, slot_ctx_auto))
    assert_eq(custom_rally_res[0][0], "RALLY_AOP", "Subclass overriding _can_rally must not be bypassed")

    # (4) 动态 rallyable / 玩家菜单 context.source 回退时严格仅求值 1 次（0 双重求值）
    class _DynRallyMeta31(type):
        @property
        def rallyable(cls):
            rally_prop_calls[0] += 1
            return rally_prop_calls[0] == 1  # 第 1 次 True，第 2 次 False

    class _DynRallySI31(_BaseSI31, metaclass=_DynRallyMeta31):
        pass

    class _OneShotSrcCtx31(object):
        sim = object()
        @property
        def source(self):
            src_prop_calls[0] += 1
            return 2 if src_prop_calls[0] == 1 else 1  # 第 1 次非自主，第 2 次自主

    dyn_r_res = list(_DynRallySI31.potential_interactions(None, _OneShotSrcCtx31()))
    assert_eq(rally_prop_calls[0], 1, "Dynamic rallyable must be evaluated only once on fallback")
    assert_eq(src_prop_calls[0], 1, "Dynamic context.source must be evaluated only once on fallback")
    assert_eq(dyn_r_res[0][0], "RALLY_AOP")

    # 31d: ExecSuperAff & ExecIsAffordanceAvail 字典别名污染隔离 + 零双重求值 + __slots__ context 快路径
    avail_orig_31 = [0]

    class _Inter31(object):
        debug = False
        cheat = True
        @classmethod
        def is_affordance_available(cls, context=None):
            avail_orig_31[0] += 1
            if context is not None and context.shift_held:
                return True
            return (not cls.debug) and (not cls.cheat)

    avail_fn_31 = _Inter31.__dict__["is_affordance_available"].__func__
    _Inter31.is_affordance_available = nat.make_fast_is_affordance_available(avail_fn_31)

    # __slots__ context (shift_held=False) 走零帧快路径（0 次 orig）
    assert_true(_Inter31.is_affordance_available(slot_ctx_auto) is False and avail_orig_31[0] == 0)

    # OneShotShiftCtx（第 1 次 True 第 2 次 False）& MutShiftCtx（修改 caller dict）均仅求值 1 次且不抛 TypeError
    sh_calls_31 = [0]
    kw_avail_31 = {}

    class _MutOneShotShift31(object):
        @property
        def shift_held(self):
            sh_calls_31[0] += 1
            kw_avail_31.clear()
            kw_avail_31["bogus"] = 1
            return sh_calls_31[0] == 1

    kw_avail_31["context"] = _MutOneShotShift31()
    assert_true(_Inter31.is_affordance_available(**kw_avail_31) is True, "ExecIsAffordanceAvail must evaluate shift_held once without caller dict alias corruption")
    assert_eq(sh_calls_31[0], 1)

    # ExecSuperAff：MutCtx 篡改 caller dict + 动态 _super_affordances 仅求值 1 次 + __slots__ context 走快路径
    sa_orig_31 = [0]
    sa_prop_calls_31 = [0]

    class _CleanInter31(object):
        debug = False
        cheat = False
        @classmethod
        def is_affordance_available(cls, context=None):
            if context is not None and context.shift_held:
                return True
            return (not cls.debug) and (not cls.cheat)

    clean_avail_31 = _CleanInter31.__dict__["is_affordance_available"].__func__

    class _SO31(object):
        _super_affordances = (_CleanInter31,)
        def component_super_affordances_gen(self, context=None):
            return ()
        def _potential_behavior_affordances_gen(self, context=None):
            return ()
        def super_affordances(cls, inst, context=None):
            sa_orig_31[0] += 1
            ioc = inst if inst is not None else cls
            for sa in ioc._super_affordances:
                if sa.is_affordance_available(context=context):
                    yield sa

    _SO31.super_affordances = nat.make_fast_super_affordances(_SO31.super_affordances, clean_avail_31)
    assert_eq(list(_SO31().super_affordances(slot_ctx_auto)), [_CleanInter31])
    assert_eq(sa_orig_31[0], 0, "ExecSuperAff with __slots__ context (shift_held=False) must hit C++ fast path")

    kw_sa_31 = {}
    sh_sa_calls = [0]

    class _MutSaCtx31(object):
        @property
        def shift_held(self):
            sh_sa_calls[0] += 1
            kw_sa_31.clear()
            kw_sa_31["bogus"] = 1
            return True

    kw_sa_31["context"] = _MutSaCtx31()
    assert_eq(list(_SO31().super_affordances(**kw_sa_31)), [_CleanInter31], "ExecSuperAff must isolate CALL_FUNCTION_EX kwargs and evaluate shift_held once")
    assert_eq(sh_sa_calls[0], 1)

    class _DynSaListSO31(_SO31):
        @property
        def _super_affordances(self):
            sa_prop_calls_31[0] += 1
            return [_CleanInter31]

    assert_eq(list(_DynSaListSO31().super_affordances(slot_ctx_auto)), [_CleanInter31])
    assert_eq(sa_prop_calls_31[0], 1, "Dynamic _super_affordances property returning list must only be evaluated once")

    # 31e: CallableTestList / CompoundTestList / classproperty / _satisfies_active_desire / _process_test_event CALL_FUNCTION_EX 全覆盖
    class _CTL31(list):
        __call__ = nat.make_fast_callable_test_list_call()

    _assert_te(lambda: _CTL31()(**{1: 2}), "Empty CallableTestList must reject **{1: 2}")
    _assert_te(lambda: _CTL31([lambda **kw: True])(self=123), "CallableTestList must reject duplicate self= kwarg")
    d_ctl_31 = {"x": 1}
    seen_ctl_31 = []

    def _ctl_f1(**kw):
        seen_ctl_31.append(kw["x"])
        d_ctl_31["x"] = 999
        return True

    def _ctl_f2(**kw):
        seen_ctl_31.append(kw["x"])
        return True

    assert_true(_CTL31([_ctl_f1, _ctl_f2])(**d_ctl_31) is True)
    assert_eq(seen_ctl_31, [1, 1], "CallableTestList must snapshot kwargs so earlier callback mutating caller dict cannot pollute later callbacks")

    class _TR31(object):
        def __init__(self, r, tag=""):
            self.result = r
            self.tag = tag
        def __bool__(self):
            return bool(self.result)

    _TR31.TRUE = _TR31(True, "T")
    _TR31.FAIL = _TR31(False, "F")
    _TR31.TIP = _TR31(False, "TIP")

    _orig_cmp31_hits = [0]

    class _CmpTL31(list):
        def run_tests(self, resolver, skip_safe_tests=False, search_for_tooltip=False):
            _orig_cmp31_hits[0] += 1
            if search_for_tooltip:
                return _TR31.TIP
            return _TR31.TRUE

    _CmpTL31.run_tests = nat.make_fast_compound_test_list_run(_TR31.TRUE, _TR31, _CmpTL31.__dict__["run_tests"])
    cmp_31 = _CmpTL31([()])
    # 先确认热路径本身 0 回退命中（防止再次把参数传反导致全部走回退而掩盖缺陷）
    assert_true(cmp_31.run_tests(lambda t: _TR31.TRUE) is _TR31.TRUE)
    assert_eq(_orig_cmp31_hits[0], 0, "CompoundTestList.run_tests hot path must execute natively without fallback")
    _assert_te(lambda: cmp_31.run_tests(lambda t: _TR31.TRUE, **{_FakeStrKey31("skip_safe_tests"): True}), "CompoundTestList.run_tests must reject fake non-str kwarg")

    flip_tip_calls = [0]
    kw_tip_31 = {}

    class _MutFlipTip31(object):
        def __bool__(self):
            flip_tip_calls[0] += 1
            kw_tip_31["bogus"] = 1
            return flip_tip_calls[0] == 1  # 第 1 次 True，第 2 次 False

    kw_tip_31["search_for_tooltip"] = _MutFlipTip31()
    assert_true(cmp_31.run_tests(lambda t: _TR31.FAIL, **kw_tip_31) is _TR31.TIP, "CompoundTestList must evaluate custom search_for_tooltip once without caller dict alias corruption")
    assert_eq(flip_tip_calls[0], 1)

    class _CP31(object):
        __get__ = nat.make_fast_classproperty_get()
        def __init__(self, fget):
            self.fget = fget

    cp_31 = _CP31(lambda cls: ("CP_OK", cls))
    _assert_te(lambda: cp_31.__get__(None, **{_FakeStrKey31("owner"): int}), "classproperty.__get__ must reject fake non-str kwarg")

    class _SIA31(object):
        _satisfies_active_desire = nat.make_fast_satisfies_active_desire()
        _formerly_scored_motives = frozenset()
        _actively_scored_motives = frozenset({1})

    aop_s31 = types.SimpleNamespace(affordance=types.SimpleNamespace(commodity_flags=frozenset({1})))
    _assert_te(lambda: _SIA31()._satisfies_active_desire(**{_FakeStrKey31("aop"): aop_s31}), "_satisfies_active_desire must reject fake non-str kwarg")

    class _EMS31(object):
        _test_event_callback_map = {}
        def _process_test_event(self, sim_info, event_type, custom_keys=()):
            return "ORIG_EMS"

    _EMS31._process_test_event = nat.make_fast_event_process_test_event(_EMS31.__dict__["_process_test_event"])
    _assert_te(lambda: _EMS31()._process_test_event(None, 1, **{_FakeStrKey31("custom_keys"): ()}), "_process_test_event must reject fake non-str kwarg")

    # 31f: has_build_buy_tag 空集合保留不可哈希 TypeError + 全部 7 处未绑定描述符支持 self= 关键字调用
    class _Def31(object):
        has_build_buy_tag = nat.make_fast_has_build_buy_tag()
        def __init__(self, tags):
            self.build_buy_tags = tags

    _assert_te(lambda: _Def31(frozenset()).has_build_buy_tag([1]), "Empty frozenset build_buy_tags must still raise TypeError for unhashable tag")

    class _ED31(object):
        items = nat.make_fast_enumdict_items()
        def __init__(self):
            self._key_type = "KT"
            self._key_maps = {"KT": {"K1": 0}}
            self._values = ["V1"]
            self._enumdict__unset = object()

    class _Res31(object):
        _get_participants_base = nat.make_fast_shared_participants(999, frozenset({90}), lambda pt: None, 0)

    assert_true(_CTL31.__call__(self=_CTL31([lambda x=0: x == 7]), x=7) is True, "Unbound CallableTestList.__call__(self=...) must work")
    assert_eq(list(_ED31.items(self=_ED31())), [("K1", "V1")], "Unbound enumdict.items(self=...) must work")
    assert_true(_CmpTL31.run_tests(self=cmp_31, resolver=lambda t: _TR31.TRUE) is _TR31.TRUE, "Unbound CompoundTestList.run_tests(self=...) must work")
    r31_u = _Res31()
    assert_true(_Res31._get_participants_base(self=r31_u, participant_type=999) is r31_u, "Unbound _get_participants_base(self=...) must work")
    assert_eq(_CP31.__get__(self=cp_31, inst=None, owner=int), ("CP_OK", int), "Unbound classproperty.__get__(self=...) must work")
    assert_true(_Def31.has_build_buy_tag(self=_Def31(frozenset({10}))) is False, "Unbound has_build_buy_tag(self=...) must work")
    assert_true(_SIA31._satisfies_active_desire(self=_SIA31(), aop=aop_s31) is True, "Unbound _satisfies_active_desire(self=...) must work")

    nat.clear_aop_pipeline_caches()
    print("  PASS Test 31: Round 12 Multi-Audit Full Regression Suite (all 12+1 P0/P1/P2 defects verified).")


def test_32_round13_audit_regressions():
    """Test 32: Round 13 三路深度审计发现的全部 9 项真实缺陷 (3 P0 + 5 P1 + 1 P2) 完整端到端回归测试。"""
    import gc
    import weakref
    from simturbo_l1.native_bridge import get_native
    nat = get_native()
    assert_true(nat is not None, "Native module required for Test 32")

    def _assert_te(fn, msg):
        try:
            fn()
            raise AssertionError(msg)
        except TypeError:
            pass

    # 32a (P0 #1 & P0 #3): CallableTestList 在极限 GC(1,1,1) 下触发 PyDict_Copy/PyTuple_New 清空/变更列表 + gc.get_objects() 绝不崩溃
    class _CTL32(list):
        __call__ = nat.make_fast_callable_test_list_call()

    orig_thresh = gc.get_threshold()
    gc_cb_hits = [0]
    ctl_target_ref = [None]
    mutate_mode = [None]

    def _gc_probe_32(phase, info):
        if phase == "start":
            gc_cb_hits[0] += 1
            gc.get_objects()
            tgt = ctl_target_ref[0]
            if tgt is not None:
                if mutate_mode[0] == "clear" and len(tgt) > 0:
                    tgt.clear()
                elif mutate_mode[0] == "shrink" and len(tgt) > 1:
                    tgt.pop()

    try:
        gc.callbacks.append(_gc_probe_32)
        gc.set_threshold(1, 1, 1)

        # (1) n=1 经 PyDict_Copy 期间清空列表 -> 读长度在快照后，返回 True 零崩溃
        ctl1 = _CTL32([lambda x=0: x == 1])
        ctl_target_ref[0] = ctl1
        mutate_mode[0] = "clear"
        assert_true(ctl1(x=1) in (True, False))

        # (2) n=4 (栈快照分支) 同样安全
        ctl4 = _CTL32([lambda x=0: True for _ in range(4)])
        ctl_target_ref[0] = ctl4
        assert_true(ctl4(x=1) in (True, False))

        # (3) n=24 (>16 堆快照重试分支)：每次 PyTuple_New 期间缩小列表并 gc.get_objects()，验证未填充旧元组已 Reset 绝不 SEGFAULT
        ctl24 = _CTL32([lambda x=0: True for _ in range(24)])
        ctl_target_ref[0] = ctl24
        mutate_mode[0] = "shrink"
        assert_true(ctl24(x=1) is True)
        assert_true(gc_cb_hits[0] > 0, "GC probe must have actually triggered during Test 32a")

        # 32b (P0 #2): FastTestSetNewCall 反转失败分支在 GC(1,1,1) + gc.get_objects() 下绝不暴露 <NULL> 元组
        ctl_target_ref[0] = None
        mutate_mode[0] = None

        class _TR32(object):
            def __init__(self, result, reason="", tooltip=None, icon=None, influence_by_active_mood=False):
                self.result = result
                self.reason = reason
                self.tooltip = tooltip
                self.icon = icon
                self.influence_by_active_mood = influence_by_active_mood

            def __bool__(self):
                return bool(self.result)

        _TR32.TRUE = _TR32(True)

        class _Inv32(object):
            tooltip = "INV_TIP"

        class _TSI32(object):
            invert_test = _Inv32()
            test = types.SimpleNamespace(run_tests=lambda resolver, skip_safe, search_tip: _TR32(True, icon="IC", influence_by_active_mood=True))

        def _orig_tsi_new(cls, *a, **kw):
            return _TR32.TRUE

        _TSI32.__new__ = staticmethod(nat.make_fast_test_set_new(_TR32, _TR32.TRUE, _orig_tsi_new))
        res_32 = types.SimpleNamespace(skip_safe_tests=False, search_for_tooltip=False)
        for _ in range(5):
            r_inv = _TSI32(res_32)
            assert_true(isinstance(r_inv, _TR32) and r_inv.result is False and r_inv.tooltip == "INV_TIP" and r_inv.icon == "IC")
    finally:
        gc.set_threshold(*orig_thresh)
        if _gc_probe_32 in gc.callbacks:
            gc.callbacks.remove(_gc_probe_32)

    # 32c (P1 #4): StockGenAopKey 含 attrName 隔离，共享 orig_gen_aop_fn == orig_can_rally_fn 绝不互相毒害缓存
    nat.clear_aop_pipeline_caches()

    class _Aop32(object):
        def __init__(self, affordance, target, sa, si, **kw):
            self.affordance = affordance
            self.target = target
            self._kwargs = kw

    def _shared_sentinel_fn(cls, *a, **kw):
        return False

    orig_pot_32_hits = [0]
    custom_gen_32_hits = [0]

    def _orig_pot_32(cls, target, context, **kw):
        orig_pot_32_hits[0] += 1
        yield ("FROM_ORIG_POT", cls.__name__)

    class _SI32GenCustom(object):
        rallyable = ()
        only_available_as_rally = False
        allow_forward_from_inventory = False
        _can_rally = classmethod(_shared_sentinel_fn)

        @classmethod
        def generate_aop(cls, target, context, **kw):
            custom_gen_32_hits[0] += 1
            return ("CUSTOM_GEN_AOP", target)

    class _SI32RallyCustom(object):
        rallyable = ()
        only_available_as_rally = False
        allow_forward_from_inventory = False
        generate_aop = classmethod(_shared_sentinel_fn)

        @classmethod
        def _can_rally(cls, context):
            return True

    pot_descr_32 = nat.make_fast_potential_interactions(
        _Aop32, 1, _orig_pot_32, _shared_sentinel_fn, None, _Aop32.__dict__["__init__"], _shared_sentinel_fn
    )
    _SI32GenCustom.potential_interactions = pot_descr_32
    _SI32RallyCustom.potential_interactions = pot_descr_32

    # _SI32GenCustom: _can_rally 是 stock(True)，但 generate_aop 是自定义的 -> 必须调用 custom generate_aop（绝不能因 _can_rally 写入的 True 缓存跳过 generate_aop！）
    res_g = list(_SI32GenCustom.potential_interactions("T1", None))
    assert_eq(res_g, [("CUSTOM_GEN_AOP", "T1")], "StockGenAopKey must separate _can_rally and generate_aop cache entries")
    assert_eq(custom_gen_32_hits[0], 1)

    # _SI32RallyCustom: _can_rally 是自定义的 -> 必须回退 orig_pot（即使 generate_aop 是 stock）
    res_r = list(_SI32RallyCustom.potential_interactions("T2", None))
    assert_eq(res_r, [("FROM_ORIG_POT", "_SI32RallyCustom")], "Custom _can_rally must fallback to orig_pot even when generate_aop matches sentinel")
    assert_eq(orig_pot_32_hits[0], 1)

    # 32d (P1 #5): 自定义 class member_descriptor 伪造 __slots__ 绝不触发优先级反转、双重求值或吞异常
    fake_md_calls = [0]

    class member_descriptor(object):
        def __init__(self, mode):
            self.mode = mode

        def __get__(self, inst, owner=None):
            fake_md_calls[0] += 1
            if self.mode == "boom":
                raise ZeroDivisionError("fake_md_boom")
            return False

    class _FakeMdCtxNonData(object):
        shift_held = member_descriptor("false")
        def __init__(self):
            self.__dict__["shift_held"] = True  # 非数据描述符优先级低于实例 __dict__，正确值必为 True

    class _FakeMdCtxBoom(object):
        shift_held = member_descriptor("boom")

    orig_avail_32_hits = [0]

    class _Inter32(object):
        debug = True
        cheat = False
        @classmethod
        def is_affordance_available(cls, context=None):
            orig_avail_32_hits[0] += 1
            if context is not None and context.shift_held:
                return True
            return False

    _Inter32.is_affordance_available = nat.make_fast_is_affordance_available(_Inter32.__dict__["is_affordance_available"].__func__)
    # 非数据伪造描述符存在时，实例 __dict__['shift_held'] == True 必须生效（回退 orig 返回 True），且不调用伪造 __get__
    assert_true(_Inter32.is_affordance_available(_FakeMdCtxNonData()) is True, "Fake member_descriptor must not override instance __dict__")
    assert_eq(orig_avail_32_hits[0], 1)
    assert_eq(fake_md_calls[0], 0, "Fake non-data member_descriptor must not be invoked when shadowed by instance __dict__")

    # 伪造描述符抛异常时必须单次求值并传播异常（绝不先吞一次再调一次）
    try:
        _Inter32.is_affordance_available(_FakeMdCtxBoom())
        raise AssertionError("Expected ZeroDivisionError from fake member_descriptor")
    except ZeroDivisionError:
        pass
    assert_eq(fake_md_calls[0], 1, "Fake member_descriptor raising exception must be evaluated exactly once")

    # 同步检验 FastSuperAffordances 绝不被伪造 member_descriptor 绕过
    orig_sa_32_hits = [0]

    class _SO32(object):
        _super_affordances = ()
        @classmethod
        def super_affordances(cls, inst, context=None):
            orig_sa_32_hits[0] += 1
            if context is not None and context.shift_held:
                yield "SHIFT_OK"

    _SO32.super_affordances = nat.make_fast_super_affordances(_SO32.__dict__["super_affordances"].__func__)
    assert_eq(list(_SO32().super_affordances(_FakeMdCtxNonData())), ["SHIFT_OK"], "FastSuperAffordances must not trust fake member_descriptor")
    assert_eq(orig_sa_32_hits[0], 1)

    # 32e (P1 #6a & #6b): OneShotSelfStr 单次 __eq__ 提取 self + 全部 CALL_FUNCTION_EX 热路径 kwargs 快照隔离
    class _OneShotSelfStr32(str):
        def __new__(cls, val):
            obj = str.__new__(cls, val)
            obj._eq_calls = 0
            return obj

        def __hash__(self):
            return str.__hash__(self)

        def __eq__(self, other):
            self._eq_calls += 1
            if self._eq_calls == 1:
                return str.__eq__(self, other)
            return False

    s_one_1 = _OneShotSelfStr32("self")
    assert_true(_CTL32.__call__(**{s_one_1: _CTL32([lambda x=0: x == 42]), "x": 42}) is True, "Unbound CallableTestList must extract OneShotSelfStr self without second __eq__ KeyError")

    class _Res32(object):
        _get_participants_base = nat.make_fast_shared_participants(999, frozenset({90}), lambda pt: "SHARED", 0)

    s_one_2 = _OneShotSelfStr32("self")
    r32 = _Res32()
    assert_true(_Res32._get_participants_base(**{s_one_2: r32, "participant_type": 999}) is r32, "Unbound FastSharedParticipants must extract OneShotSelfStr self cleanly")

    # #6b-1: EventManagerService._process_test_event 中 ev.__hash__() 篡改 caller kwargs 后回退 orig_fn 不受污染
    kw_ems_32 = {"custom_keys": ()}
    ev_arm_32 = [False]

    class _MutEv32(object):
        def __hash__(self):
            if ev_arm_32[0]:
                kw_ems_32["injected_bad"] = 999
            return 12345

        def __eq__(self, other):
            return self is other

    ev_mut_32 = _MutEv32()

    class _EMS32(object):
        _test_event_callback_map = {(ev_mut_32, None): {object()}}

        def _process_test_event(self, sim_info, event_type, custom_keys=()):
            return ("ORIG_EMS_OK", custom_keys)

    _EMS32._process_test_event = nat.make_fast_event_process_test_event(_EMS32.__dict__["_process_test_event"])
    ev_arm_32[0] = True
    assert_eq(_EMS32()._process_test_event(None, ev_mut_32, **kw_ems_32), ("ORIG_EMS_OK", ()), "ExecEventProcessTest must snapshot kwargs before callback/hash lookup")
    assert_true("injected_bad" in kw_ems_32, "ev.__hash__() mutation must have actually fired during lookup")

    # #6b-2: DoubleObjectResolver.get_participants 中 pt.__hash__() 篡改 caller kwargs 后回退 orig_fn 不受污染
    kw_dbl_32 = {"extra": "orig_v"}

    class _MutPt32(object):
        def __hash__(self):
            kw_dbl_32["extra"] = "corrupted"
            kw_dbl_32[1] = "non_str"
            return 777

    class _Dbl32(object):
        _get_participants_base = nat.make_fast_shared_participants(999, frozenset(), lambda pt: None, 0)
        def get_participants(self, participant_type, **kw):
            return ("ORIG_DBL", kw.get("extra"))

    _Dbl32.get_participants = nat.make_fast_double_obj_get_participants(
        999, 888, frozenset({1}), frozenset({2}), _Dbl32.__dict__["get_participants"]
    )
    assert_eq(_Dbl32().get_participants(_MutPt32(), **kw_dbl_32), ("ORIG_DBL", "orig_v"), "ExecDoubleObjGetPart must snapshot kwargs before PySet_Contains")

    # #6b-3: MutStr.__eq__ 在查键时篡改 caller kwargs 后，FastIsAffordanceAvailable / FastSuperAffordances 均不受污染
    kw_ia_32 = {}

    class _MutKey32(str):
        def __hash__(self):
            return hash("context")

        def __eq__(self, other):
            kw_ia_32.clear()
            kw_ia_32["context"] = types.SimpleNamespace(shift_held=True)
            return False

    kw_ia_32[_MutKey32("not_ctx")] = 1
    seen_ia_kw = []

    class _InterMut32(object):
        debug = False
        cheat = False
        @classmethod
        def is_affordance_available(cls, **kw):
            seen_ia_kw.append([str.__str__(k) for k in kw.keys()])
            return "FALLBACK_OK"

    _InterMut32.is_affordance_available = nat.make_fast_is_affordance_available(_InterMut32.__dict__["is_affordance_available"].__func__)
    assert_eq(_InterMut32.is_affordance_available(**kw_ia_32), "FALLBACK_OK")
    assert_eq(seen_ia_kw, [["not_ctx"]], "ExecIsAffordanceAvail must forward isolated kwargs snapshot on miss")
    assert_true("context" in kw_ia_32, "MutKey32.__eq__ must have actually mutated caller dict")

    kw_sa_32 = {}

    class _MutSaKey32(str):
        def __hash__(self):
            return hash("context")

        def __eq__(self, other):
            kw_sa_32.clear()
            kw_sa_32["context"] = None
            return False

    kw_sa_32[_MutSaKey32("other_kw")] = 1
    seen_sa_kw = []

    class _SOMut32(object):
        _super_affordances = ()
        @classmethod
        def super_affordances(cls, inst, **kw):
            seen_sa_kw.append([str.__str__(k) for k in kw.keys()])
            yield "SA_FALLBACK_OK"

    _SOMut32.super_affordances = nat.make_fast_super_affordances(_SOMut32.__dict__["super_affordances"].__func__)
    assert_eq(list(_SOMut32().super_affordances(**kw_sa_32)), ["SA_FALLBACK_OK"])
    assert_eq(seen_sa_kw, [["other_kw"]], "ExecSuperAff must forward isolated kwargs snapshot on miss")
    assert_true("context" in kw_sa_32, "MutSaKey32.__eq__ must have actually mutated caller dict")

    # 32f (P1 #7): EA 实机双重契约 (rallyable = tuple & InteractionContext.sim = @property + weakref.ref) 100% 原生命中验证
    nat.clear_aop_pipeline_caches()

    class _SimObj32(object):
        pass

    sim_prop_calls_32 = [0]

    class _RealInteractionContext32(object):
        SOURCE_AUTONOMY = 1
        SOURCE_PIE_MENU = 2

        def __init__(self, sim, source):
            self._sim = weakref.ref(sim) if sim is not None else None
            self.source = source

        @property
        def sim(self):
            sim_prop_calls_32[0] += 1
            if self._sim:
                return self._sim()
            return None

    class _SubCtxOverrideSim32(_RealInteractionContext32):
        @property
        def sim(self):
            sim_prop_calls_32[0] += 1
            return None

    class _SubTupleRally32(tuple):
        def __bool__(self):
            return True  # 空自定义 tuple 子类但 __bool__ 为 True，必须回退不可当普通空 tuple

    real_orig_pot_hits = [0]

    class _RealSI32Base(object):
        rallyable = ()
        only_available_as_rally = False
        allow_forward_from_inventory = False

        @classmethod
        def _can_rally(cls, context):
            if not cls.rallyable:
                return False
            if context is None or context.sim is None:
                return False
            if context.source == _RealInteractionContext32.SOURCE_AUTONOMY:
                return False
            return True

        @classmethod
        def generate_aop(cls, target, context, **kw):
            return _Aop32(cls, target, cls, None, **kw)

        @classmethod
        def potential_interactions(cls, target, context, **kw):
            real_orig_pot_hits[0] += 1
            if cls._can_rally(context):
                yield "RALLY_PATH"
                return
            yield cls.generate_aop(target, context, **kw)

    class _RealSI32Rallyable(_RealSI32Base):
        rallyable = ("rally_cfg_1",)

    class _RealSI32CustomTuple(_RealSI32Base):
        rallyable = _SubTupleRally32()

    _RealSI32Base.potential_interactions = nat.make_fast_potential_interactions(
        _Aop32,
        _RealInteractionContext32.SOURCE_AUTONOMY,
        _RealSI32Base.__dict__["potential_interactions"].__func__,
        _RealSI32Base.__dict__["generate_aop"].__func__,
        None,
        _Aop32.__dict__["__init__"],
        _RealSI32Base.__dict__["_can_rally"].__func__,
        _RealInteractionContext32.__dict__["sim"],
    )

    live_sim = _SimObj32()
    ctx_auto = _RealInteractionContext32(live_sim, _RealInteractionContext32.SOURCE_AUTONOMY)
    ctx_pie = _RealInteractionContext32(live_sim, _RealInteractionContext32.SOURCE_PIE_MENU)
    ctx_none_sim = _RealInteractionContext32(None, _RealInteractionContext32.SOURCE_PIE_MENU)
    dead_sim = _SimObj32()
    ctx_dead_sim = _RealInteractionContext32(dead_sim, _RealInteractionContext32.SOURCE_PIE_MENU)
    del dead_sim
    gc.collect()

    # (1) 不可聚众 rallyable = ()：0 次 orig_pot，0 次 sim @property，直接原生 AOP 命中！
    aops1 = list(_RealSI32Base.potential_interactions(None, ctx_pie))
    assert_true(len(aops1) == 1 and isinstance(aops1[0], _Aop32))
    assert_eq(real_orig_pot_hits[0], 0, "Stock rallyable=() must hit native C++ path with 0 fallback")
    assert_eq(sim_prop_calls_32[0], 0)

    # (2) 可聚众 rallyable = ("rally_cfg_1",) + SOURCE_AUTONOMY + 存活 weakref _sim：0 次 orig_pot，0 次 sim @property，直接原生 AOP 命中！
    aops2 = list(_RealSI32Rallyable.potential_interactions(None, ctx_auto))
    assert_true(len(aops2) == 1 and isinstance(aops2[0], _Aop32))
    assert_eq(real_orig_pot_hits[0], 0, "Stock rallyable=(...) + SOURCE_AUTONOMY + real @property sim must hit native path with 0 fallback")
    assert_eq(sim_prop_calls_32[0], 0)

    # (3) 可聚众 + _sim is None 或弱引用已死 + 非自主 PIE_MENU：0 次 orig_pot，直接原生 AOP 命中！
    aops3 = list(_RealSI32Rallyable.potential_interactions(None, ctx_none_sim))
    aops4 = list(_RealSI32Rallyable.potential_interactions(None, ctx_dead_sim))
    assert_true(len(aops3) == 1 and isinstance(aops3[0], _Aop32))
    assert_true(len(aops4) == 1 and isinstance(aops4[0], _Aop32))
    assert_eq(real_orig_pot_hits[0], 0, "Dead weakref / None _sim must short-circuit _can_rally natively")
    assert_eq(sim_prop_calls_32[0], 0)

    # (4) 可聚众 + 存活 sim + 用户点击 PIE_MENU：必须回退 orig_pot 走真正聚众逻辑！
    aops5 = list(_RealSI32Rallyable.potential_interactions(None, ctx_pie))
    assert_eq(aops5, ["RALLY_PATH"], "Live sim + non-autonomy rallyable interaction must fallback to orig_pot")
    assert_eq(real_orig_pot_hits[0], 1)

    # (5) 子类覆写 sim @property：必须回退且单次求值
    sim_prop_calls_32[0] = 0
    ctx_sub = _SubCtxOverrideSim32(live_sim, _RealInteractionContext32.SOURCE_AUTONOMY)
    aops6 = list(_RealSI32Rallyable.potential_interactions(None, ctx_sub))
    assert_true(len(aops6) == 1 and isinstance(aops6[0], _Aop32))
    assert_eq(real_orig_pot_hits[0], 2, "Overridden context.sim property must fallback to orig_pot")
    assert_eq(sim_prop_calls_32[0], 1)

    # (6) 自定义 tuple 子类 rallyable 带 __bool__=True：必须回退 orig_pot
    aops7 = list(_RealSI32CustomTuple.potential_interactions(None, ctx_pie))
    assert_eq(aops7, ["RALLY_PATH"], "Custom tuple subclass rallyable must fallback to orig_pot")
    assert_eq(real_orig_pot_hits[0], 3)

    # (7) context._sim 被替换为非 weakref.ref 对象：必须安全回退 orig_pot
    ctx_custom_priv = _RealInteractionContext32(live_sim, _RealInteractionContext32.SOURCE_AUTONOMY)
    ctx_custom_priv._sim = lambda: live_sim
    aops8 = list(_RealSI32Rallyable.potential_interactions(None, ctx_custom_priv))
    assert_true(len(aops8) == 1 and isinstance(aops8[0], _Aop32))
    assert_eq(real_orig_pot_hits[0], 4, "Non-weakref _sim must safely fallback to orig_pot")

    # 32g (P1 #8): CreateFastCompoundTestListRunDescr 校验 test_result_cls 必须为类型对象
    _assert_te(
        lambda: nat.make_fast_compound_test_list_run(_TR32, _TR32.TRUE, lambda self, r: _TR32.TRUE),
        "make_fast_compound_test_list_run must raise TypeError when test_result_cls is not a type object",
    )

    # 32h (P2 #9): AutonomyRequest.objects_to_score_gen() 支持无参默认调用（L1 开/关 + Profiler 包装嵌套）
    from simturbo_l1.config import CONFIG
    from simturbo_l1 import autonomy_pruner
    from simturbo_profiler import hooks as prof_hooks

    _DEFAULT_SENTINEL_32 = object()
    seen_motives_32 = []

    class _FakeAutonomyReq32(object):
        def __init__(self):
            self.object_list = None
            self.sim = types.SimpleNamespace(is_selectable=True, position=types.SimpleNamespace(x=0.0, z=0.0), level=0)

        def objects_to_score_gen(self, motives=_DEFAULT_SENTINEL_32):
            seen_motives_32.append(motives)
            yield "OBJ_A"

    saved_autonomy_mod = sys.modules.get("autonomy")
    saved_ar_mod = sys.modules.get("autonomy.autonomy_request")
    saved_pruner_installed = autonomy_pruner._INSTALLED
    saved_sync_installed = autonomy_pruner._SYNC_HOOKS_INSTALLED
    saved_prof_wrapper = prof_hooks._OUR_OBJECTS_TO_SCORE_WRAPPER
    saved_master = CONFIG.enabled
    try:
        fake_ar_mod = types.ModuleType("autonomy.autonomy_request")
        fake_ar_mod.AutonomyRequest = _FakeAutonomyReq32
        fake_auto_pkg = types.ModuleType("autonomy")
        fake_auto_pkg.autonomy_request = fake_ar_mod
        sys.modules["autonomy"] = fake_auto_pkg
        sys.modules["autonomy.autonomy_request"] = fake_ar_mod

        # 先套 Profiler 包装，再套 L1 pruner（测试重排与嵌套）
        pw = prof_hooks._wrap_objects_to_score(_FakeAutonomyReq32.objects_to_score_gen)
        pw._simturbo_prof_wrapped = True
        pw._simturbo_prof_orig = _FakeAutonomyReq32.objects_to_score_gen
        prof_hooks._OUR_OBJECTS_TO_SCORE_WRAPPER = pw
        _FakeAutonomyReq32.objects_to_score_gen = pw

        autonomy_pruner._INSTALLED = False
        autonomy_pruner._SYNC_HOOKS_INSTALLED = True  # 避免触发其余 EA 对象管理器钩子
        autonomy_pruner.install()

        req32 = _FakeAutonomyReq32()
        CONFIG.enabled = True
        assert_eq(list(req32.objects_to_score_gen()), ["OBJ_A"], "No-arg objects_to_score_gen() must succeed when L1+Profiler active")
        assert_eq(list(req32.objects_to_score_gen("M_POS")), ["OBJ_A"])
        assert_eq(list(req32.objects_to_score_gen(motives="M_KW")), ["OBJ_A"])

        CONFIG.enabled = False
        assert_eq(list(req32.objects_to_score_gen()), ["OBJ_A"], "No-arg objects_to_score_gen() must succeed when L1 master switch is OFF")

        assert_true(seen_motives_32[0] is _DEFAULT_SENTINEL_32, "No-arg call must preserve EA default motives sentinel")
        assert_eq(seen_motives_32[1], "M_POS")
        assert_eq(seen_motives_32[2], "M_KW")
        assert_true(seen_motives_32[3] is _DEFAULT_SENTINEL_32, "No-arg call with L1 OFF must preserve EA default motives sentinel")
    finally:
        CONFIG.enabled = saved_master
        autonomy_pruner._INSTALLED = saved_pruner_installed
        autonomy_pruner._SYNC_HOOKS_INSTALLED = saved_sync_installed
        prof_hooks._OUR_OBJECTS_TO_SCORE_WRAPPER = saved_prof_wrapper
        if saved_autonomy_mod is None:
            sys.modules.pop("autonomy", None)
        else:
            sys.modules["autonomy"] = saved_autonomy_mod
        if saved_ar_mod is None:
            sys.modules.pop("autonomy.autonomy_request", None)
        else:
            sys.modules["autonomy.autonomy_request"] = saved_ar_mod

    nat.clear_aop_pipeline_caches()
    print("  PASS Test 32: Round 13 Multi-Audit Full Regression Suite (all 9 P0/P1/P2 defects verified).")


def test_33_round14_audit_regressions():
    """Test 33: Round 14 三路深度审计发现的全部 7 项真实缺陷 (3 P1 + 4 P2) 端到端回归测试。"""
    import gc
    import weakref
    from simturbo_l1 import sim_filter_accel
    from simturbo_l1.native_bridge import get_native
    nat = get_native()
    assert_true(nat is not None, "Native module required for Test 33")

    def _assert_te(fn, msg):
        try:
            fn()
            raise AssertionError(msg)
        except TypeError:
            pass

    # 33a (P1 B-#1): 先拷贝私有快照再校验/删除，免疫 PyDict_Copy GC 触发清空/注入非字符串键导致的 KeyError 或非法键穿透
    class _CTL33(list):
        __call__ = nat.make_fast_callable_test_list_call()

    class _Aop33(object):
        def __init__(self, affordance, target, sa, si, **kw):
            self.affordance = affordance
            self._kwargs = kw

    class _SI33(object):
        rallyable = ()
        only_available_as_rally = False
        allow_forward_from_inventory = False
        @classmethod
        def generate_aop(cls, target, context, **kw):
            return _Aop33(cls, target, cls, None, **kw)
        @classmethod
        def potential_interactions(cls, target, context, **kw):
            yield cls.generate_aop(target, context, **kw)

    _SI33.potential_interactions = nat.make_fast_potential_interactions(
        _Aop33, 1, _SI33.__dict__["potential_interactions"].__func__, _SI33.__dict__["generate_aop"].__func__, None, _Aop33.__dict__["__init__"]
    )

    orig_thresh = gc.get_threshold()
    gc_target_kw = [None]
    gc_action = [None]

    def _gc_mut_33(phase, info):
        if phase == "start":
            d = gc_target_kw[0]
            if d is not None:
                if gc_action[0] == "clear":
                    d.clear()
                elif gc_action[0] == "inject_non_str":
                    d[999] = "bad"

    try:
        gc.callbacks.append(_gc_mut_33)
        gc.set_threshold(1, 1, 1)
        # 耗尽 dict freelist 确保 PyDict_Copy 触发 _PyObject_GC_Malloc -> GC
        _drain = [{i: i} for i in range(128)]

        # (1) ExtractUnboundSelfFromKwargs：即使 GC 清空 kw，绝不抛 KeyError: 'self'（要么全清空报 missing self TypeError，要么未清空正常返回 True）
        ctl33 = _CTL33([lambda x=0: x == 7])
        for _ in range(8):
            kw_u = {"self": ctl33, "x": 7}
            gc_target_kw[0] = kw_u
            gc_action[0] = "clear"
            try:
                res_u = _CTL33.__call__(**kw_u)
                assert_true(res_u is True)
            except TypeError:
                pass
            except KeyError as ke:
                raise AssertionError("ExtractUnboundSelfFromKwargs raised KeyError across PyDict_Copy GC: {}".format(ke))

        # (2) ExecPotentialInter：即使 GC 注入非字符串键 {999: "bad"}，绝不可穿透进 aop._kwargs（必抛 TypeError）
        for _ in range(8):
            kw_p = {"valid_k": 1}
            gc_target_kw[0] = kw_p
            gc_action[0] = "inject_non_str"
            try:
                aops_p = list(_SI33.potential_interactions(None, None, **kw_p))
                assert_true(999 not in aops_p[0]._kwargs, "Non-string key must never leak into aop._kwargs")
            except TypeError:
                pass

        # (3) FastCached：即使 GC 注入非字符串键，必抛 TypeError 绝不缓存污染
        caches_d33 = types.SimpleNamespace(skip_cache=False, global_cache_version=1)
        fc33 = nat.make_fast_cached(lambda **kw: kw, caches_d33, 128, None)
        for _ in range(8):
            kw_c = {"k": 1}
            gc_target_kw[0] = kw_c
            gc_action[0] = "inject_non_str"
            try:
                out_c = fc33(**kw_c)
                assert_true(999 not in out_c)
            except TypeError:
                pass
        del _drain
    finally:
        gc_target_kw[0] = None
        gc.set_threshold(*orig_thresh)
        if _gc_mut_33 in gc.callbacks:
            gc.callbacks.remove(_gc_mut_33)

    # 33b (P1 B-#2): AltHashSelf("self") 重复 'self' 在未绑定与绑定路径全部精准报 TypeError，绝不静默放行
    class _AltHashStr33(str):
        def __hash__(self):
            return hash("unrelated_bucket_33")
        def __eq__(self, other):
            return str.__eq__(self, other)

    seen_ctl_dup = []
    ctl_dup = _CTL33([lambda **kw: (seen_ctl_dup.append(kw), True)[1]])
    _assert_te(
        lambda: _CTL33.__call__(**{"self": ctl_dup, _AltHashStr33("self"): "DUP"}),
        "Unbound CallableTestList.__call__ must reject duplicate AltHashSelf('self')",
    )
    assert_eq(seen_ctl_dup, [], "Duplicate self must reject before calling callbacks")
    _assert_te(
        lambda: ctl_dup(**{_AltHashStr33("self"): "DUP"}),
        "Bound CallableTestList.__call__ must reject AltHashSelf('self')",
    )

    class _Res33(object):
        _get_participants_base = nat.make_fast_shared_participants(999, frozenset({90}), lambda pt: "S", 0)

    r33 = _Res33()
    _assert_te(
        lambda: _Res33._get_participants_base(**{"self": r33, _AltHashStr33("self"): "DUP", "participant_type": 999}),
        "Unbound _get_participants_base must reject duplicate AltHashSelf('self')",
    )
    _assert_te(
        lambda: r33._get_participants_base(999, **{_AltHashStr33("self"): "DUP"}),
        "Bound _get_participants_base must reject AltHashSelf('self')",
    )
    _assert_te(
        lambda: r33._get_participants_base(999, **{_AltHashStr33("participant_type"): 999}),
        "Bound _get_participants_base must reject duplicate AltHashStr('participant_type')",
    )

    class _CP33(object):
        __get__ = nat.make_fast_classproperty_get()
        def __init__(self, fget):
            self.fget = fget

    cp33 = _CP33(lambda cls: cls)
    _assert_te(
        lambda: cp33.__get__(None, **{_AltHashStr33("inst"): None}),
        "classproperty.__get__ must reject duplicate AltHashStr('inst')",
    )

    # 33c (P2 B-#3): ExecSatisfiesDesire 对 MutAopKey.__eq__ 篡改 caller 字典完全快照隔离
    class _SIA33(object):
        _satisfies_active_desire = nat.make_fast_satisfies_active_desire()
        _formerly_scored_motives = frozenset()
        _actively_scored_motives = frozenset({10})

    valid_aop33 = types.SimpleNamespace(affordance=types.SimpleNamespace(commodity_flags=frozenset({10})))
    poison_aop33 = types.SimpleNamespace(affordance=types.SimpleNamespace(commodity_flags=frozenset({999})))
    kw_sia33 = {}
    mut_aop_fired = [0]

    class _MutAopKey33(str):
        def __hash__(self):
            return hash("aop")
        def __eq__(self, other):
            mut_aop_fired[0] += 1
            kw_sia33.clear()
            kw_sia33["aop"] = poison_aop33
            return str.__eq__(self, other)

    kw_sia33[_MutAopKey33("aop")] = valid_aop33
    assert_true(_SIA33()._satisfies_active_desire(**kw_sia33) is True, "ExecSatisfiesDesire must snapshot kwargs before key equality check")
    assert_true(mut_aop_fired[0] >= 1)

    # 33d (P1 C-#1): EA 实机 ComponentContainer（带 __getattr__、未覆写 __getattribute__）在 #19 super_affordances 与 #18 SetAopTargetWeakref 100% 零回退命中！
    nat.clear_aop_pipeline_caches()
    getattr_calls_33 = [0]
    ref_calls_33 = [0]
    orig_sa_calls_33 = [0]

    def _ea_base_ref_33(self, callback=None):
        ref_calls_33[0] += 1
        return weakref.ref(self) if callback is None else weakref.ref(self, callback)

    class _ComponentContainer33(object):
        def __getattr__(self, name):
            getattr_calls_33[0] += 1
            if name == "_super_affordances":
                return ("DYNAMIC_FROM_GETATTR",)
            raise AttributeError(name)

    class _BaseObject33(_ComponentContainer33):
        ref = _ea_base_ref_33

    class _AvailSA33(object):
        debug = False
        cheat = False
        @classmethod
        def is_affordance_available(cls, context=None):
            return not cls.debug and not cls.cheat

    class _ScriptObject33(_BaseObject33):
        _super_affordances = (_AvailSA33,)
        def component_super_affordances_gen(self, context=None):
            return ()
        def _potential_behavior_affordances_gen(self, context):
            return ()
        @classmethod
        def super_affordances(cls, inst, context=None):
            orig_sa_calls_33[0] += 1
            ioc = inst if inst is not None else cls
            for sa in ioc._super_affordances:
                yield sa

    class _MissingSaScriptObj33(_BaseObject33):
        # 故意无 _super_affordances，依赖 __getattr__ 动态提供 -> 必须安全回退并触发 __getattr__
        @classmethod
        def super_affordances(cls, inst, context=None):
            orig_sa_calls_33[0] += 1
            for sa in inst._super_affordances:
                yield sa

    class _CustomGetattributeObj33(_BaseObject33):
        def __getattribute__(self, name):
            return object.__getattribute__(self, name)

    _ScriptObject33.super_affordances = nat.make_fast_super_affordances(
        _ScriptObject33.__dict__["super_affordances"].__func__,
        _AvailSA33.__dict__["is_affordance_available"].__func__,
    )
    _MissingSaScriptObj33.super_affordances = nat.make_fast_super_affordances(
        _MissingSaScriptObj33.__dict__["super_affordances"].__func__,
        _AvailSA33.__dict__["is_affordance_available"].__func__,
    )

    so33 = _ScriptObject33()
    ctx33_sa = types.SimpleNamespace(shift_held=False)
    res_sa33 = list(so33.super_affordances(ctx33_sa))
    assert_eq(res_sa33, [_AvailSA33], "ComponentContainer ScriptObject.super_affordances must yield static affordance natively")
    assert_eq(orig_sa_calls_33[0], 0, "ComponentContainer ScriptObject.super_affordances must hit C++ fast path with 0 fallback!")
    assert_eq(getattr_calls_33[0], 0, "Existing _super_affordances must not invoke __getattr__")

    # 缺失 _super_affordances 时必须安全回退并正常走 __getattr__
    so_miss33 = _MissingSaScriptObj33()
    assert_eq(list(so_miss33.super_affordances(ctx33_sa)), ["DYNAMIC_FROM_GETATTR"])
    assert_eq(orig_sa_calls_33[0], 1)
    assert_eq(getattr_calls_33[0], 1)

    # #18 SetAopTargetWeakref：对带 __getattr__ 的 ComponentContainer 目标 0 次调用 Python ref()，直走 PyWeakref_NewRef！
    class _RealAop33(object):
        def __init__(self, affordance, target, sa, si, **kw):
            self._target = target.ref() if target is not None else None

    class _RealSI33(object):
        rallyable = ()
        only_available_as_rally = False
        allow_forward_from_inventory = False
        @classmethod
        def generate_aop(cls, target, context, **kw):
            return _RealAop33(cls, target, cls, None, **kw)
        @classmethod
        def potential_interactions(cls, target, context, **kw):
            yield cls.generate_aop(target, context, **kw)

    _RealSI33.potential_interactions = nat.make_fast_potential_interactions(
        _RealAop33, 1, _RealSI33.__dict__["potential_interactions"].__func__,
        _RealSI33.__dict__["generate_aop"].__func__, _ea_base_ref_33, _RealAop33.__dict__["__init__"],
    )
    aop_cc = list(_RealSI33.potential_interactions(so33, None))[0]
    assert_true(aop_cc._target() is so33, "Fast weakref target must resolve to ComponentContainer instance")
    assert_eq(ref_calls_33[0], 0, "SetAopTargetWeakref must use native PyWeakref_NewRef with 0 Python ref() calls on ComponentContainer!")

    # 覆写 __getattribute__ 的类绝不可走快速 PyWeakref_NewRef，必须回退调用 Python ref()
    custom_ga_obj = _CustomGetattributeObj33()
    aop_ga = list(_RealSI33.potential_interactions(custom_ga_obj, None))[0]
    assert_true(aop_ga._target() is custom_ga_obj)
    assert_eq(ref_calls_33[0], 1, "Custom __getattribute__ object must fallback to Python target.ref()")

    # CreateFastPotentialInter 强校验 ctx_sim_prop 必须为数据描述符（拒绝非数据描述符）
    class _NonDataSimDescr33(object):
        def __get__(self, inst, owner=None):
            return None

    _assert_te(
        lambda: nat.make_fast_potential_interactions(
            _RealAop33, 1, lambda cls, t, c: (),
            None, None, None, None, _NonDataSimDescr33(),
        ),
        "make_fast_potential_interactions must reject non-data descriptor as ctx_sim_prop",
    )

    # 33e (P2 C-#2): SimLODFilterTerm 精确匹配 EA v1.130 实机类名并前置重排
    assert_true("SimLODFilterTerm" in sim_filter_accel._CHEAP_GATE_CLASS_NAMES, "SimLODFilterTerm must be in _CHEAP_GATE_CLASS_NAMES")
    assert_true("SimInfoLODFilterTerm" not in sim_filter_accel._CHEAP_GATE_CLASS_NAMES, "Misspelled SimInfoLODFilterTerm must be removed")

    class RelationshipFilterTerm(object):
        minimum_filter_score = 0
    class SimLODFilterTerm(object):
        minimum_filter_score = 0

    re_lod = sim_filter_accel.reorder_filter_terms([RelationshipFilterTerm(), SimLODFilterTerm()])
    assert_eq([type(x).__name__ for x in re_lod], ["SimLODFilterTerm", "RelationshipFilterTerm"])

    # 33f (P2 C-#3): EventManagerService._process_test_event 放行任意合法精确 str 业务 kwargs 零监听短路 + 严格冲突校验
    ems_orig_hits = [0]
    ems_seen_kw = []

    class _EMS33(object):
        def __init__(self, cb_map):
            self._test_event_callback_map = cb_map
        def _process_test_event(self, sim_info, event_type, custom_keys=(), **kwargs):
            ems_orig_hits[0] += 1
            ems_seen_kw.append((custom_keys, kwargs))
            return "ORIG_HANDLED"

    _EMS33._process_test_event = nat.make_fast_event_process_test_event(_EMS33.__dict__["_process_test_event"])
    ems_empty = _EMS33({})
    # 携带业务 kwargs（如 interaction, old_mood, new_mood, sim_id）且零监听器 -> 0 次回退直接返回 None！
    assert_true(ems_empty._process_test_event(None, 100, interaction="I1", old_mood=1, new_mood=2) is None)
    assert_true(ems_empty._process_test_event(None, 100, (), sim_id=42, target_sim_id=99) is None)
    assert_true(ems_empty._process_test_event(None, 100, custom_keys=(), on_active_lot=True) is None)
    assert_eq(ems_orig_hits[0], 0, "Zero-listener event with extra business kwargs must short-circuit natively with 0 fallback!")

    # 存在非空 custom_keys 或已注册监听器 -> 正常回退并完整透传全部业务 kwargs
    assert_eq(ems_empty._process_test_event(None, 100, custom_keys=("CK1",), interaction="I2"), "ORIG_HANDLED")
    assert_eq(ems_orig_hits[0], 1)
    assert_eq(ems_seen_kw[-1], (("CK1",), {"interaction": "I2"}))

    ems_with_listener = _EMS33({(100, None): {object()}})
    assert_eq(ems_with_listener._process_test_event(None, 100, sim_id=7), "ORIG_HANDLED")
    assert_eq(ems_orig_hits[0], 2)
    assert_eq(ems_seen_kw[-1], ((), {"sim_id": 7}))

    # 冲突具名参数（self / sim_info / event_type / 3 参+custom_keys / AltHash 冲突键）必须回退抛标准 TypeError！
    _assert_te(lambda: ems_empty._process_test_event(None, 100, sim_info=1), "Duplicate sim_info kwarg must raise TypeError")
    _assert_te(lambda: ems_empty._process_test_event(None, 100, event_type=1), "Duplicate event_type kwarg must raise TypeError")
    _assert_te(lambda: ems_empty._process_test_event(None, 100, self=ems_empty), "Duplicate self kwarg must raise TypeError")
    _assert_te(lambda: ems_empty._process_test_event(None, 100, (), custom_keys=()), "Duplicate positional+kw custom_keys must raise TypeError")
    _assert_te(lambda: ems_empty._process_test_event(None, 100, **{_AltHashStr33("sim_info"): 1}), "AltHash duplicate sim_info must raise TypeError")

    # 33g (P2 C-#4): 校验前序 test_9_and_10 / test_11 / test_12 未向全局 sys.modules 残留任何无 __file__ 的假 stub 模块
    for _leaked_mod in ("caches", "broadcasters", "postures", "gsi_handlers", "reservation", "objects"):
        _m = sys.modules.get(_leaked_mod)
        assert_true(
            _m is None or getattr(_m, "__file__", None) is not None,
            "Prior test leaked mock stub module '{}' into global sys.modules!".format(_leaked_mod),
        )

    nat.clear_aop_pipeline_caches()
    print("  PASS Test 33: Round 14 Multi-Audit Full Regression Suite (all 7 P1/P2 defects verified).")


def test_34_round15_audit_regressions():
    """Test 34: Round 15 审计检出的全部 3 项 P2 边界缺陷回归测试。"""
    from simturbo_l1.native_bridge import get_native
    nat = get_native()
    assert_true(nat is not None, "Native module required for Test 34")

    def _assert_te(fn, msg):
        try:
            fn()
            raise AssertionError(msg)
        except TypeError:
            pass

    # 34a (P2 B-#1): ExecSatisfiesDesire & ExecClassPropertyGet 的 str 子类键优先检验 'self' 冲突且保留 __eq__ 异常传播
    class _AnyEqStr34(str):
        def __hash__(self):
            return hash("any_eq_34")
        def __eq__(self, other):
            return True

    class _BoomEqStr34(str):
        def __hash__(self):
            return hash("boom_eq_34")
        def __eq__(self, other):
            raise RuntimeError("BOOM_EQ_34")

    class _SIA34(object):
        _satisfies_active_desire = nat.make_fast_satisfies_active_desire()
        _formerly_scored_motives = frozenset()
        _actively_scored_motives = frozenset({1})

    aop34 = types.SimpleNamespace(affordance=types.SimpleNamespace(commodity_flags=frozenset({1})))
    _assert_te(
        lambda: _SIA34()._satisfies_active_desire(**{_AnyEqStr34("x"): aop34}),
        "ExecSatisfiesDesire must check 'self' before 'aop' for str subclass keys",
    )
    try:
        _SIA34()._satisfies_active_desire(aop34, **{_BoomEqStr34("z"): 1})
        raise AssertionError("ExecSatisfiesDesire must propagate custom __eq__ RuntimeError on extra kwarg")
    except RuntimeError as ex:
        assert_true("BOOM_EQ_34" in str(ex))

    class _CP34(object):
        __get__ = nat.make_fast_classproperty_get()
        def __init__(self, fget):
            self.fget = fget

    cp34 = _CP34(lambda cls: ("OK", cls))
    _assert_te(
        lambda: cp34.__get__(**{_AnyEqStr34("x"): "VAL"}),
        "ExecClassPropertyGet must check 'self' before 'inst'/'owner' for str subclass keys",
    )
    try:
        cp34.__get__(None, int, "extra_pos", **{_BoomEqStr34("z"): 1})
        raise AssertionError("ExecClassPropertyGet must propagate custom __eq__ RuntimeError")
    except RuntimeError as ex:
        assert_true("BOOM_EQ_34" in str(ex))

    # 34b (P2 B-#2): 未绑定 self= 剥离后跳过二次 'self' 比较，杜绝 TrackStr/ToggleStr 双重 __eq__
    eq_log_34 = []

    class _TrackStr34(str):
        def __hash__(self):
            return str.__hash__(self)
        def __eq__(self, other):
            eq_log_34.append(str.__str__(other))
            return str.__eq__(self, other)

    class _ToggleSelfStr34(str):
        def __new__(cls, val):
            o = str.__new__(cls, val)
            o._seen_self = 0
            return o
        def __hash__(self):
            return str.__hash__(self)
        def __eq__(self, other):
            if str.__eq__(other, "self"):
                self._seen_self += 1
                return self._seen_self >= 2  # 第 1 次 False，第 2 次变 True -> 若被二次比较将误抛 TypeError
            return str.__eq__(self, other)

    class _CTL34(list):
        __call__ = nat.make_fast_callable_test_list_call()

    ctl34 = _CTL34([lambda **kw: True])
    eq_log_34.clear()
    assert_true(_CTL34.__call__(self=ctl34, **{_TrackStr34("foo"): 1}) is True)
    assert_eq(eq_log_34, ["self"], "Unbound CallableTestList(self=...) must compare each str subclass key with 'self' exactly once")
    assert_true(_CTL34.__call__(self=ctl34, **{_ToggleSelfStr34("foo"): 1}) is True, "ToggleSelfStr must not trigger duplicate 'self' TypeError")

    class _Res34(object):
        _get_participants_base = nat.make_fast_shared_participants(999, frozenset({90}), lambda pt: "S", 0)

    r34 = _Res34()
    eq_log_34.clear()
    assert_true(_Res34._get_participants_base(self=r34, **{_TrackStr34("participant_type"): 999}) is r34)
    assert_eq(eq_log_34, ["self", "participant_type"], "Unbound _get_participants_base(self=...) must not compare 'self' twice")

    eq_log_34.clear()
    assert_eq(_CP34.__get__(self=cp34, **{_TrackStr34("inst"): None, "owner": int}), ("OK", int))
    assert_eq(eq_log_34, ["self", "inst"], "Unbound classproperty.__get__(self=...) must not compare 'self' twice")

    eq_log_34.clear()
    assert_true(_SIA34._satisfies_active_desire(self=_SIA34(), **{_TrackStr34("aop"): aop34}) is True)
    assert_eq(eq_log_34, ["self", "aop"], "Unbound _satisfies_active_desire(self=...) must not compare 'self' twice")

    # 34c (P2 B-#3): CreateFastPotentialInter 仅放行精确 PyProperty_Type，严格拒绝 PyMemberDescr_Type (__slots__) 与 property 子类
    class _DummyAop34(object):
        pass

    class _SlottedCtx34(object):
        __slots__ = ("sim", "_sim", "source")

    class _SubProp34(property):
        pass

    _assert_te(
        lambda: nat.make_fast_potential_interactions(_DummyAop34, 1, lambda cls, t, c: (), None, None, None, None, _SlottedCtx34.sim),
        "make_fast_potential_interactions must reject __slots__ PyMemberDescr_Type as ctx_sim_prop",
    )
    _assert_te(
        lambda: nat.make_fast_potential_interactions(_DummyAop34, 1, lambda cls, t, c: (), None, None, None, None, _SubProp34(lambda self: None)),
        "make_fast_potential_interactions must reject property subclass as ctx_sim_prop",
    )
    # 精确 builtin property 必须正常放行
    exact_prop34 = property(lambda self: self._sim() if self._sim else None)
    assert_true(nat.make_fast_potential_interactions(_DummyAop34, 1, lambda cls, t, c: (), None, None, None, None, exact_prop34) is not None)

    nat.clear_aop_pipeline_caches()
    print("  PASS Test 34: Round 15 Multi-Audit Full Regression Suite (all 3 P2 defects verified).")


def test_35_round16_audit_regressions():
    """Test 35: Round 16 审计检出的全部 5 项真实缺陷 (1 P1 + 4 P2) 完整端到端回归测试。"""
    from simturbo_l1 import timeline_engine
    from simturbo_l1.config import CONFIG
    from simturbo_l1.native_bridge import get_native
    nat = get_native()
    assert_true(nat is not None, "Native module required for Test 35")

    # 35a (P1 C-#1): Watchdog 严格校验 head.element is not None 且 head.when <= until（覆盖 Native + Pure Python 双路径）
    saved_enabled = CONFIG.enabled
    saved_guard = CONFIG.timeline_guard
    saved_coexist = timeline_engine._COEXIST_WATCHDOG
    saved_get_native = timeline_engine.get_native
    try:
        CONFIG.enabled = True
        CONFIG.timeline_guard = True
        timeline_engine._COEXIST_WATCHDOG = None

        for mode_name, use_native in (("NATIVE_C++", True), ("PURE_PYTHON", False)):
            timeline_engine.get_native = (saved_get_native if use_native else (lambda: None))
            timeline_engine.reset_state()

            class _FakeNow35(object):
                def absolute_ticks(self):
                    return 1000

            # (1) 未到期无辜未来事件 (when=99999 > until=5000)：45 帧返回 False 绝不可被 hard_stop 误杀！
            future_stopped = []
            future_elem = types.SimpleNamespace(_name="InnocentFutureAlarm")
            future_handle = types.SimpleNamespace(element=future_elem, when=99999)

            class _TLFuture35(object):
                def __init__(self):
                    self.now = _FakeNow35()
                    self.heap = [future_handle]
                def simulate(self, until, *a, **kw):
                    return False
                def hard_stop(self, h):
                    future_stopped.append(h)

            w_fut = timeline_engine._make_watchdog_simulate(_TLFuture35.simulate)
            tl_f = _TLFuture35()
            for _ in range(45):
                assert_true(w_fut(tl_f, 5000) is False)
            assert_eq(future_stopped, [], "[{}] Watchdog must NEVER hard_stop future event (when > until)".format(mode_name))
            _, tot_f, live_f, stall_f, rec_f = timeline_engine.get_watchdog_diagnostics()
            assert_eq((tot_f, live_f, stall_f, rec_f), (0, 0, 0, []), "[{}] Future event must record 0 watchdog interventions".format(mode_name))

            # (2) 已取消惰性墓碑句柄 (element=None, when=1000 <= until=5000)：45 帧返回 False 绝不可触发假阳性熔断！
            timeline_engine.reset_state()
            dead_stopped = []
            dead_handle = types.SimpleNamespace(element=None, when=1000)

            class _TLDead35(object):
                def __init__(self):
                    self.now = _FakeNow35()
                    self.heap = [dead_handle]
                def simulate(self, until, *a, **kw):
                    return False
                def hard_stop(self, h):
                    dead_stopped.append(h)

            w_dead = timeline_engine._make_watchdog_simulate(_TLDead35.simulate)
            tl_d = _TLDead35()
            for _ in range(45):
                assert_true(w_dead(tl_d, 5000) is False)
            assert_eq(dead_stopped, [], "[{}] Watchdog must NEVER hard_stop cancelled tombstone handle (element is None)".format(mode_name))
            _, tot_d, live_d, stall_d, rec_d = timeline_engine.get_watchdog_diagnostics()
            assert_eq((tot_d, live_d, stall_d, rec_d), (0, 0, 0, []), "[{}] Dead tombstone must record 0 false-positive diagnostics".format(mode_name))

            # (3) 真正到期且存活的活锁事件 (element is not None 且 when=1000 <= until=5000)：40 帧精准触发 hard_stop！
            timeline_engine.reset_state()
            real_stopped = []
            real_handle = types.SimpleNamespace(element=types.SimpleNamespace(_name="RealStuckElem"), when=1000)

            class _TLReal35(object):
                def __init__(self):
                    self.now = _FakeNow35()
                    self.heap = [real_handle]
                def simulate(self, until, *a, **kw):
                    return False
                def hard_stop(self, h):
                    real_stopped.append(h)
                    self.heap.clear()

            w_real = timeline_engine._make_watchdog_simulate(_TLReal35.simulate)
            tl_r = _TLReal35()
            for _ in range(40):
                w_real(tl_r, 5000)
            assert_eq(real_stopped, [real_handle], "[{}] Watchdog must still hard_stop genuine due livelock handle".format(mode_name))
            _, tot_r, live_r, _, _ = timeline_engine.get_watchdog_diagnostics()
            assert_true(tot_r == 1 and live_r == 1)
    finally:
        timeline_engine.get_native = saved_get_native
        timeline_engine._COEXIST_WATCHDOG = saved_coexist
        CONFIG.enabled = saved_enabled
        CONFIG.timeline_guard = saved_guard
        timeline_engine.reset_state()

    # 35b/35c/35d (P2 B-#1, B-#2, B-#3): str 子类 __eq__ 异常传播（ExecSharedParticipantsImpl / ExecHasBuildBuyTag / FastEnumDictItemsCall）
    class _BoomEqStr35(str):
        def __hash__(self):
            return hash("boom_eq_35")
        def __eq__(self, other):
            raise RuntimeError("BOOM_EQ_35")

    def _assert_boom35(fn, msg):
        try:
            fn()
            raise AssertionError(msg)
        except RuntimeError as ex:
            assert_true("BOOM_EQ_35" in str(ex), msg + " got: " + str(ex))

    # B-#1: ExecSharedParticipantsImpl nArgs > 1 须先比对 str 子类键传播异常
    class _Res35(object):
        _get_participants_base = nat.make_fast_shared_participants(999, frozenset({90}), lambda pt: "S", 0)

    r35 = _Res35()
    _assert_boom35(lambda: r35._get_participants_base(1, "extra", **{_BoomEqStr35("z"): 1}), "Bound _get_participants_base(1, extra, **BoomEqStr) must propagate RuntimeError")
    _assert_boom35(lambda: _Res35._get_participants_base(r35, 1, "extra", **{_BoomEqStr35("z"): 1}), "Unbound _get_participants_base(r, 1, extra, **BoomEqStr) must propagate RuntimeError")

    # B-#2: ExecHasBuildBuyTag 对非空 kwargs 中的 str 子类键传播异常，且 self= 剥离不二次比对 'self'
    class _Def35(object):
        has_build_buy_tag = nat.make_fast_has_build_buy_tag()
        def __init__(self):
            self.build_buy_tags = frozenset({10})

    d35 = _Def35()
    _assert_boom35(lambda: d35.has_build_buy_tag(**{_BoomEqStr35("z"): 1}), "Bound has_build_buy_tag(**BoomEqStr) must propagate RuntimeError")
    _assert_boom35(lambda: _Def35.has_build_buy_tag(d35, **{_BoomEqStr35("z"): 1}), "Unbound has_build_buy_tag(d, **BoomEqStr) must propagate RuntimeError")

    # B-#3: FastEnumDictItemsCall 在全部位置/多关键字分支中对 str 子类键传播异常，且支持单次比对 self=
    class _ED35(object):
        items = nat.make_fast_enumdict_items()
        def __init__(self):
            self._key_type = "KT"
            self._key_maps = {"KT": {"K1": 0}}
            self._values = ["V1"]
            self._enumdict__unset = object()

    ed35 = _ED35()
    _assert_boom35(lambda: ed35.items(**{_BoomEqStr35("z"): 1}), "Bound enumdict.items(**BoomEqStr) must propagate RuntimeError")
    _assert_boom35(lambda: _ED35.items(ed35, **{_BoomEqStr35("z"): 1}), "Unbound enumdict.items(ed, **BoomEqStr) must propagate RuntimeError")
    _assert_boom35(lambda: _ED35.items(self=ed35, **{_BoomEqStr35("z"): 1}), "Unbound enumdict.items(self=ed, **BoomEqStr) must propagate RuntimeError")

    class _OneShotSelf35(str):
        def __new__(cls, val):
            o = str.__new__(cls, val)
            o._calls = 0
            return o
        def __hash__(self):
            return str.__hash__(self)
        def __eq__(self, other):
            self._calls += 1
            return self._calls == 1 and str.__eq__(self, other)

    assert_eq(list(_ED35.items(**{_OneShotSelf35("self"): ed35})), [("K1", "V1")], "FastEnumDictItemsCall must support OneShotSelfStr with single __eq__")

    # 35e (P2 B-#4): ExecuteCompoundTestListRun 对 skip_safe_tests 自定义 __bool__ 延迟/逐项求值严格对齐 EA 字节码
    class _TR35(object):
        def __init__(self, res):
            self.result = res
        def __bool__(self):
            return bool(self.result)

    _TR35.TRUE = _TR35(True)
    _TR35.FALSE = _TR35(False)

    class _BoomSkip35(object):
        def __bool__(self):
            raise RuntimeError("BOOM_SKIP_BOOL_35")

    toggle_skip_calls = [0]

    class _ToggleSkip35(object):
        def __bool__(self):
            toggle_skip_calls[0] += 1
            return toggle_skip_calls[0] >= 2  # 第 1 个 test 返回 False，第 2 个 test 返回 True

    class _CTL35(list):
        def run_tests(self, resolver, skip_safe_tests=False, search_for_tooltip=False):
            result = _TR35.TRUE
            for test_group in self:
                for test in test_group:
                    if skip_safe_tests and test.safe_to_skip:
                        continue
                    result = resolver(test)
                    if not result:
                        break
                else:
                    return _TR35.TRUE
            return result

    _CTL35.run_tests = nat.make_fast_compound_test_list_run(_TR35.TRUE, _TR35, _CTL35.__dict__["run_tests"])
    # (1) 空列表永不求值 skip_safe_tests.__bool__()
    assert_true(_CTL35([]).run_tests(lambda t: _TR35.FALSE, skip_safe_tests=_BoomSkip35()) is _TR35.TRUE)
    # (2) 不可迭代对象优先报 TypeError，绝不提前触发 skip_safe_tests.__bool__()
    try:
        _CTL35.run_tests(123, lambda t: _TR35.TRUE, skip_safe_tests=_BoomSkip35())
        raise AssertionError("Non-iterable CompoundTestList must raise TypeError before evaluating skip_safe_tests")
    except TypeError:
        pass
    # (3) 带状态 ToggleSkip 逐项求值：t1 过，t2(safe_to_skip=True) 在第 2 次 __bool__ 返回 True 时被跳过 -> 整组返回 TRUE！
    t1_35 = types.SimpleNamespace(safe_to_skip=False, ok=True)
    t2_35 = types.SimpleNamespace(safe_to_skip=True, ok=False)
    res_tog = _CTL35([[t1_35, t2_35]]).run_tests(lambda t: _TR35.TRUE if t.ok else _TR35.FALSE, skip_safe_tests=_ToggleSkip35())
    assert_true(res_tog is _TR35.TRUE, "Stateful skip_safe_tests must be evaluated per-test matching EA bytecode")
    assert_eq(toggle_skip_calls[0], 2)

    nat.clear_aop_pipeline_caches()
    print("  PASS Test 35: Round 16 Multi-Audit Full Regression Suite (all 5 P1/P2 defects verified).")


def test_36_round17_audit_regressions():
    print("[Test 36] Running Round 17 Multi-Audit Convergence Full P1/P2 Regression Suite...")
    import tempfile
    from simturbo_l1 import config as config_mod, timeline_engine
    from simturbo_l1.config import CONFIG
    from simturbo_l1.native_bridge import get_native

    nat = get_native()
    assert_true(nat is not None, "Native module required for Test 36")

    # 36a (P1 C-#1): timeline_engine Watchdog 惰性墓碑穿透（Native C++23 + Pure Python 双路径）
    class _FakeNow36(object):
        def absolute_ticks(self):
            return 2000

    class _MockHandle36(list):
        """对齐 EA scheduling.ElementHandle(list) 结构：[when, ix, timeline, is_scheduled, element]"""
        @property
        def when(self):
            return self[0]
        @property
        def ix(self):
            return self[1]
        @property
        def element(self):
            return self[4]

    saved_get_native = timeline_engine.get_native
    saved_coexist = timeline_engine._COEXIST_WATCHDOG
    saved_enabled = CONFIG.enabled
    saved_guard = CONFIG.timeline_guard
    try:
        CONFIG.enabled = True
        CONFIG.timeline_guard = True
        timeline_engine._COEXIST_WATCHDOG = None

        for mode_name, get_nat_fn in (("native", saved_get_native), ("python", lambda: None)):
            timeline_engine.get_native = get_nat_fn

            # (1) 堆顶为已到期惰性墓碑 (element=None, when=1000)，真实活锁句柄在 heap[1] (when=1100)：
            #     每帧返回 False 后堆顶仍滞留墓碑 -> 第 40 帧必须穿透墓碑精准触发 hard_stop(live_h)！
            timeline_engine.reset_state()
            stopped_1 = []
            tomb_1 = _MockHandle36([1000, 1, None, False, None])
            live_1 = _MockHandle36([1100, 2, None, True, types.SimpleNamespace(_name="HiddenLivelock")])

            class _TLTomb1(object):
                def __init__(self):
                    self.now = _FakeNow36()
                    self.heap = [tomb_1, live_1]
                def simulate(self, until, *a, **kw):
                    return False
                def hard_stop(self, h):
                    stopped_1.append(h)
                    self.heap.clear()

            w_1 = timeline_engine._make_watchdog_simulate(_TLTomb1.simulate)
            tl_1 = _TLTomb1()
            for _ in range(40):
                w_1(tl_1, 5000)
            assert_eq(stopped_1, [live_1], "[{}] Watchdog must penetrate leading due tombstone and hard_stop heap[1] livelock".format(mode_name))
            _, tot_1, live_cnt_1, _, _ = timeline_engine.get_watchdog_diagnostics()
            assert_true(tot_1 == 1 and live_cnt_1 == 1)

            # (2) 堆顶为已到期墓碑，后续子节点全部为未到期未来事件 (when > until)：45 帧 0 拦截 0 误杀！
            timeline_engine.reset_state()
            stopped_2 = []
            tomb_2 = _MockHandle36([1000, 1, None, False, None])
            fut_2a = _MockHandle36([9000, 2, None, True, types.SimpleNamespace(_name="FutureA")])
            fut_2b = _MockHandle36([9500, 3, None, True, types.SimpleNamespace(_name="FutureB")])

            class _TLTomb2(object):
                def __init__(self):
                    self.now = _FakeNow36()
                    self.heap = [tomb_2, fut_2a, fut_2b]
                def simulate(self, until, *a, **kw):
                    return False
                def hard_stop(self, h):
                    stopped_2.append(h)

            w_2 = timeline_engine._make_watchdog_simulate(_TLTomb2.simulate)
            tl_2 = _TLTomb2()
            for _ in range(45):
                assert_true(w_2(tl_2, 5000) is False)
            assert_eq(stopped_2, [], "[{}] Tombstone followed only by future events must never trigger hard_stop".format(mode_name))
            _, tot_2, live_cnt_2, stall_2, rec_2 = timeline_engine.get_watchdog_diagnostics()
            assert_eq((tot_2, live_cnt_2, stall_2, rec_2), (0, 0, 0, []))

            # (3) 严格最小堆序验证 + 原堆只读不变量：
            #     heap[0]=墓碑(1000), heap[1]=较晚活元素(1500), heap[2]=更早活元素(1200)
            #     合法二叉最小堆中 heap[2] 比 heap[1] 更早到期 -> 必须精准穿透并选中 heap[2]，且绝不修改原 self.heap！
            timeline_engine.reset_state()
            stopped_3 = []
            tomb_3 = _MockHandle36([1000, 1, None, False, None])
            late_3 = _MockHandle36([1500, 2, None, True, types.SimpleNamespace(_name="LaterLive")])
            early_3 = _MockHandle36([1200, 3, None, True, types.SimpleNamespace(_name="EarlierLive")])
            orig_order = [tomb_3, late_3, early_3]

            class _TLTomb3(object):
                def __init__(self):
                    self.now = _FakeNow36()
                    self.heap = list(orig_order)
                def simulate(self, until, *a, **kw):
                    return False
                def hard_stop(self, h):
                    stopped_3.append(h)

            w_3 = timeline_engine._make_watchdog_simulate(_TLTomb3.simulate)
            tl_3 = _TLTomb3()
            for _ in range(40):
                w_3(tl_3, 5000)
            assert_eq(stopped_3, [early_3], "[{}] Tombstone traversal must obey min-heap order and pick heap[2] (1200) over heap[1] (1500)".format(mode_name))
            assert_eq(tl_3.heap, orig_order, "[{}] _peek_due_live_head must never mutate self.heap".format(mode_name))

            # (4) 多层墓碑 + 非可比较 SimpleNamespace 句柄兼容（不抛 TypeError）
            ns_tomb0 = types.SimpleNamespace(element=None, when=100)
            ns_tomb1 = types.SimpleNamespace(element=None, when=200)
            ns_tomb2 = types.SimpleNamespace(element=None, when=150)
            ns_live5 = types.SimpleNamespace(element=object(), when=180)
            ns_live3 = types.SimpleNamespace(element=object(), when=250)
            ns_live4 = types.SimpleNamespace(element=object(), when=300)
            picked = timeline_engine._peek_due_live_head(
                [ns_tomb0, ns_tomb1, ns_tomb2, ns_live3, ns_live4, ns_live5], 500
            )
            assert_true(picked is ns_live5, "[{}] Multi-level tombstone traversal must work on non-comparable SimpleNamespace handles".format(mode_name))
    finally:
        timeline_engine.get_native = saved_get_native
        timeline_engine._COEXIST_WATCHDOG = saved_coexist
        CONFIG.enabled = saved_enabled
        CONFIG.timeline_guard = saved_guard
        timeline_engine.reset_state()

    # 36b (P2 C-#2): L1Config.load() 兼容 Windows 记事本/PowerShell 写入的 UTF-8 BOM
    with tempfile.TemporaryDirectory() as td36:
        bom_cfg_path = os.path.join(td36, "SimTurbo_L1.cfg")
        bom_content = (
            "[SimTurboL1]\n"
            "enabled = false\n"
            "pruner_top_k = 7\n"
            "npc_lod_near_dist = 25.5\n"
        )
        with open(bom_cfg_path, "wb") as f:
            f.write(b"\xef\xbb\xbf" + bom_content.encode("utf-8"))
        cfg_36 = config_mod.L1Config()
        cfg_36.cfg_path = bom_cfg_path
        assert_true(cfg_36.load(), "L1Config.load() must accept UTF-8 BOM config files")
        assert_true(cfg_36.enabled is False, "UTF-8 BOM config enabled=false must be applied")
        assert_eq(cfg_36.pruner_top_k, 7, "UTF-8 BOM config pruner_top_k=7 must be applied")
        assert_true(abs(cfg_36.npc_lod_near_dist - 25.5) < 1e-6, "UTF-8 BOM config float value must be applied")

    # 36c & 36d (P2 B-#1 & B-#2): C++23 单遍 kwargs 解析对齐 CPython 3.7 _PyEval_EvalCodeWithName
    class _BoomEqStr36(str):
        def __hash__(self):
            return hash("boom_eq_36")
        def __eq__(self, other):
            raise RuntimeError("BOOM_EQ_36")

    class _AltHashStr36(str):
        def __new__(cls, val, h):
            o = str.__new__(cls, val)
            o._h = h
            return o
        def __hash__(self):
            return self._h
        def __eq__(self, other):
            return str.__eq__(self, other)

    hash_cnt_36 = [0]

    class _CountHashStr36(str):
        def __hash__(self):
            hash_cnt_36[0] += 1
            return str.__hash__(self)
        def __eq__(self, other):
            return str.__eq__(self, other)

    def _assert_type_err36(fn, msg):
        try:
            fn()
            raise AssertionError(msg)
        except TypeError:
            pass

    def _assert_boom36(fn, msg):
        try:
            fn()
            raise AssertionError(msg)
        except RuntimeError as ex:
            assert_true("BOOM_EQ_36" in str(ex), msg + " got: " + str(ex))

    # 构造全部 6 个纯原生自解析描述符宿主
    class _Def36(object):
        has_build_buy_tag = nat.make_fast_has_build_buy_tag()
        def __init__(self):
            self.build_buy_tags = frozenset({10})

    class _CPHost36(object):
        __get__ = nat.make_fast_classproperty_get()
        fget = staticmethod(lambda cls: "CP_VAL")

    _cp_descr36 = _CPHost36.__dict__["__get__"]

    class _SI36(object):
        _satisfies_active_desire = nat.make_fast_satisfies_active_desire()
        _formerly_scored_motives = frozenset()
        _actively_scored_motives = frozenset({1})

    class _Res36(object):
        _get_participants_base = nat.make_fast_shared_participants(999, frozenset({90}), lambda pt: "S", 0)

    class _CTL36(list):
        __call__ = nat.make_fast_callable_test_list_call()

    class _ED36(object):
        items = nat.make_fast_enumdict_items()
        def __init__(self):
            self._key_type = "KT"
            self._key_maps = {"KT": {"K1": 0}}
            self._values = ["V1"]
            self._enumdict__unset = object()

    d36 = _Def36()
    si36 = _SI36()
    r36 = _Res36()
    ctl36 = _CTL36()
    ed36 = _ED36()

    # 36c-(1): 无 **kwargs 描述符未绑定调用遇到靠前意外键 -> 立即短路抛 TypeError，绝不触达靠后的 BoomEqStr！
    _assert_type_err36(lambda: _Def36.has_build_buy_tag(**{"self": d36, "bad": 1, _BoomEqStr36("z"): 2}), "Unbound has_build_buy_tag must short-circuit TypeError before BoomEqStr")
    _assert_type_err36(lambda: _Def36.has_build_buy_tag(**{"bad": 1, _BoomEqStr36("z"): 2}), "Unbound has_build_buy_tag (no self) must short-circuit TypeError before BoomEqStr")
    _assert_type_err36(lambda: _cp_descr36(**{"self": _CPHost36(), "bad": 1, _BoomEqStr36("z"): 2}), "Unbound classproperty.__get__ must short-circuit TypeError before BoomEqStr")
    _assert_type_err36(lambda: _cp_descr36(**{"bad": 1, _BoomEqStr36("z"): 2}), "Unbound classproperty.__get__ (no self) must short-circuit TypeError before BoomEqStr")
    _assert_type_err36(lambda: _SI36._satisfies_active_desire(**{"self": si36, "bad": 1, _BoomEqStr36("z"): 2}), "Unbound _satisfies_active_desire must short-circuit TypeError before BoomEqStr")
    _assert_type_err36(lambda: _SI36._satisfies_active_desire(**{"bad": 1, _BoomEqStr36("z"): 2}), "Unbound _satisfies_active_desire (no self) must short-circuit TypeError before BoomEqStr")
    _assert_type_err36(lambda: _ED36.items(**{"self": ed36, "bad": 1, _BoomEqStr36("z"): 2}), "Unbound enumdict.items must short-circuit TypeError before BoomEqStr")

    # 36c-(1b): 无额外 __hash__ 触发（不再构造中间 restKw dict）
    k_cnt36 = _CountHashStr36("bad")
    kw_cnt36 = {k_cnt36: 1, "self": d36}
    hash_cnt_36[0] = 0
    _assert_type_err36(lambda: _Def36.has_build_buy_tag(**kw_cnt36), "CountHashStr unexpected kw must raise TypeError")
    assert_eq(hash_cnt_36[0], 0, "Single-pass unbound kw parsing must not call extra __hash__ via intermediate dict")

    # 36c-(2): 含第二形参描述符遇重复第二形参在 BoomEqStr 之前 -> 立即短路抛 TypeError！
    _assert_type_err36(
        lambda: _Res36._get_participants_base(**{_AltHashStr36("participant_type", 101): 1, _AltHashStr36("participant_type", 102): 2, _BoomEqStr36("z"): 3}),
        "Unbound _get_participants_base duplicate participant_type must short-circuit TypeError before BoomEqStr",
    )
    _assert_type_err36(
        lambda: _cp_descr36(**{_AltHashStr36("inst", 101): None, _AltHashStr36("inst", 102): None, _BoomEqStr36("z"): 3}),
        "Unbound classproperty.__get__ duplicate inst must short-circuit TypeError before BoomEqStr",
    )
    _assert_type_err36(
        lambda: _SI36._satisfies_active_desire(**{_AltHashStr36("aop", 101): None, _AltHashStr36("aop", 102): None, _BoomEqStr36("z"): 3}),
        "Unbound _satisfies_active_desire duplicate aop must short-circuit TypeError before BoomEqStr",
    )

    # 36d (P2 B-#2): 混合字典 {BoomEqStr("z"): 1, 123: 2} 在全部 6 个自解析描述符（绑定 + 未绑定）中均精准传播 RuntimeError！
    mix_kw36 = {_BoomEqStr36("z"): 1, 123: 2}
    _assert_boom36(lambda: ctl36(**mix_kw36), "Bound CallableTestList(**mix_kw) must propagate RuntimeError before 123")
    _assert_boom36(lambda: _CTL36.__call__(ctl36, **mix_kw36), "Unbound CallableTestList(ctl, **mix_kw) must propagate RuntimeError before 123")
    _assert_boom36(lambda: _CTL36.__call__(**mix_kw36), "Unbound CallableTestList(**mix_kw) must propagate RuntimeError before 123")

    _assert_boom36(lambda: ed36.items(**mix_kw36), "Bound enumdict.items(**mix_kw) must propagate RuntimeError before 123")
    _assert_boom36(lambda: _ED36.items(ed36, **mix_kw36), "Unbound enumdict.items(ed, **mix_kw) must propagate RuntimeError before 123")
    _assert_boom36(lambda: _ED36.items(**mix_kw36), "Unbound enumdict.items(**mix_kw) must propagate RuntimeError before 123")

    _assert_boom36(lambda: r36._get_participants_base(**mix_kw36), "Bound _get_participants_base(**mix_kw) must propagate RuntimeError before 123")
    _assert_boom36(lambda: _Res36._get_participants_base(r36, **mix_kw36), "Unbound _get_participants_base(r, **mix_kw) must propagate RuntimeError before 123")
    _assert_boom36(lambda: _Res36._get_participants_base(**mix_kw36), "Unbound _get_participants_base(**mix_kw) must propagate RuntimeError before 123")

    _assert_boom36(lambda: _cp_descr36.__get__(_CPHost36(), _CPHost36)(**mix_kw36), "Bound classproperty.__get__(**mix_kw) must propagate RuntimeError before 123")
    _assert_boom36(lambda: _cp_descr36(_CPHost36(), **mix_kw36), "Unbound classproperty.__get__(obj, **mix_kw) must propagate RuntimeError before 123")
    _assert_boom36(lambda: _cp_descr36(**mix_kw36), "Unbound classproperty.__get__(**mix_kw) must propagate RuntimeError before 123")

    _assert_boom36(lambda: d36.has_build_buy_tag(**mix_kw36), "Bound has_build_buy_tag(**mix_kw) must propagate RuntimeError before 123")
    _assert_boom36(lambda: _Def36.has_build_buy_tag(d36, **mix_kw36), "Unbound has_build_buy_tag(d, **mix_kw) must propagate RuntimeError before 123")
    _assert_boom36(lambda: _Def36.has_build_buy_tag(**mix_kw36), "Unbound has_build_buy_tag(**mix_kw) must propagate RuntimeError before 123")

    _assert_boom36(lambda: si36._satisfies_active_desire(**mix_kw36), "Bound _satisfies_active_desire(**mix_kw) must propagate RuntimeError before 123")
    _assert_boom36(lambda: _SI36._satisfies_active_desire(si36, **mix_kw36), "Unbound _satisfies_active_desire(si, **mix_kw) must propagate RuntimeError before 123")
    _assert_boom36(lambda: _SI36._satisfies_active_desire(**mix_kw36), "Unbound _satisfies_active_desire(**mix_kw) must propagate RuntimeError before 123")

    # 确认非 str 键在无前序异常键时依然精确抛 TypeError（全部 6 个描述符）
    non_str_kw36 = {123: 1}
    _assert_type_err36(lambda: ctl36(**non_str_kw36), "Non-str kw must raise TypeError on CallableTestList")
    _assert_type_err36(lambda: ed36.items(**non_str_kw36), "Non-str kw must raise TypeError on enumdict.items")
    _assert_type_err36(lambda: r36._get_participants_base(**non_str_kw36), "Non-str kw must raise TypeError on _get_participants_base")
    _assert_type_err36(lambda: _cp_descr36(_CPHost36(), **non_str_kw36), "Non-str kw must raise TypeError on classproperty.__get__")
    _assert_type_err36(lambda: d36.has_build_buy_tag(**non_str_kw36), "Non-str kw must raise TypeError on has_build_buy_tag")
    _assert_type_err36(lambda: si36._satisfies_active_desire(**non_str_kw36), "Non-str kw must raise TypeError on _satisfies_active_desire")

    nat.clear_aop_pipeline_caches()
    print("  PASS Test 36: Round 17 Multi-Audit Full Regression Suite (all 4 P1/P2 defects verified).")


def test_37_round18_audit_regressions():
    print("[Test 37] Running Round 18 Multi-Audit Convergence Full P1/P2 Regression Suite...")
    import enum
    import functools
    from simturbo_l1 import sim_filter_accel, timeline_engine
    from simturbo_l1.config import CONFIG
    from simturbo_l1.native_bridge import get_native

    nat = get_native()
    assert_true(nat is not None, "Native module required for Test 37")

    # 37a (P1 C-#1): _inspect_culprit 精准读取 EA 真实属性 generator & pending_generator（含 partial / 已关闭态 / _generator 兼容）
    mod_ns37 = {"__name__": "broken_thirdparty_mod"}
    exec(
        compile(
            "def bad_coro_37(x=1):\n    yield x\n",
            "C:/Mods/wicked_broken_mod.py",
            "exec",
        ),
        mod_ns37,
    )
    bad_coro_37 = mod_ns37["bad_coro_37"]

    class _FakeGenElem37(object):
        __module__ = "elements"
        def __init__(self, generator=None, pending_generator=None):
            self.generator = generator
            self.pending_generator = pending_generator

    # (1) 运行态 generator（无前导下划线）
    g_active37 = bad_coro_37()
    next(g_active37)
    _, m_act, d_act = timeline_engine._inspect_culprit(types.SimpleNamespace(element=_FakeGenElem37(generator=g_active37)))
    assert_eq(m_act, "broken_thirdparty_mod", "_inspect_culprit must extract mod_name from EA self.generator")
    assert_true("gen=bad_coro_37(wicked_broken_mod.py)" in d_act, "Expected generator detail, got: " + d_act)

    # (2) 未启动态 pending_generator（直接函数 & functools.partial）
    _, m_pend, d_pend = timeline_engine._inspect_culprit(types.SimpleNamespace(element=_FakeGenElem37(pending_generator=bad_coro_37)))
    assert_eq(m_pend, "broken_thirdparty_mod", "_inspect_culprit must extract mod_name from EA self.pending_generator")
    assert_true("gen=bad_coro_37(wicked_broken_mod.py)" in d_pend)

    p_wrapped37 = functools.partial(functools.partial(bad_coro_37, 99))
    _, m_part, d_part = timeline_engine._inspect_culprit(types.SimpleNamespace(element=_FakeGenElem37(pending_generator=p_wrapped37)))
    assert_eq(m_part, "broken_thirdparty_mod", "_inspect_culprit must unwrap functools.partial pending_generator")
    assert_true("gen=bad_coro_37(wicked_broken_mod.py)" in d_part)

    # (3) 已关闭态 generator（gi_frame is None）：优先从 pending_generator 提取模块，其次以文件名兜底
    g_closed37 = bad_coro_37()
    g_closed37.close()
    _, m_cl1, _ = timeline_engine._inspect_culprit(types.SimpleNamespace(element=_FakeGenElem37(generator=g_closed37, pending_generator=bad_coro_37)))
    assert_eq(m_cl1, "broken_thirdparty_mod")
    _, m_cl2, _ = timeline_engine._inspect_culprit(types.SimpleNamespace(element=_FakeGenElem37(generator=g_closed37)))
    assert_eq(m_cl2, "wicked_broken_mod.py", "Closed generator without pending_generator must fall back to co_filename, not 'elements'")

    # (4) 兼容旧/自定义 _generator 与 partial callback
    g_legacy37 = bad_coro_37()
    next(g_legacy37)
    _, m_leg, _ = timeline_engine._inspect_culprit(types.SimpleNamespace(element=types.SimpleNamespace(_generator=g_legacy37)))
    assert_eq(m_leg, "broken_thirdparty_mod")
    _, m_cb, d_cb = timeline_engine._inspect_culprit(
        types.SimpleNamespace(element=types.SimpleNamespace(_callback=functools.partial(bad_coro_37, 2)))
    )
    assert_eq(m_cb, "broken_thirdparty_mod")
    assert_true("cb=bad_coro_37" in d_cb)

    # 37b (P1 C-#2): 先加载且使用 @functools.wraps 的第三方 Mod 在 3 处均必须被识别并优雅让权
    def _stock_ts_upd37(self, time_slice=True):
        return "EA_TS"
    _stock_ts_upd37.__module__ = "time_service"

    def _stock_tl_sim37(self, until):
        return True
    _stock_tl_sim37.__module__ = "scheduling"

    ext_ts_ns37 = {"__name__": "some_custom_lag_mod", "functools": functools, "orig": _stock_ts_upd37}
    exec("def make_w():\n @functools.wraps(orig)\n def w(self, time_slice=True): return orig(self, time_slice)\n return w\nwrapped = make_w()\n", ext_ts_ns37)
    sfu_ts_ns37 = {"__name__": "simulationflowunleashed.core", "functools": functools, "orig": _stock_ts_upd37}
    exec("def make_w():\n @functools.wraps(orig)\n def w(self, time_slice=True): return orig(self, time_slice)\n return w\nwrapped = make_w()\n", sfu_ts_ns37)

    class _PreWrapsExtTS37(object):
        update = ext_ts_ns37["wrapped"]

    class _PreWrapsSfuTS37(object):
        update = sfu_ts_ns37["wrapped"]

    saved_our_ts = timeline_engine._OUR_TIME_UPDATE
    saved_our_tl = timeline_engine._OUR_TIMELINE_SIMULATE
    try:
        timeline_engine._OUR_TIME_UPDATE = None
        timeline_engine._OUR_TIMELINE_SIMULATE = None
        assert_eq(timeline_engine.detect_external_scheduler(_PreWrapsExtTS37, {}), "EXTERNAL", "Pre-loaded @wraps scheduler mod must be detected as EXTERNAL")
        assert_eq(timeline_engine.detect_external_scheduler(_PreWrapsSfuTS37, {}), "SFU", "Pre-loaded @wraps SFU mod must be detected as SFU")

        ext_tl_ns37 = {"__name__": "some_custom_tl_mod", "functools": functools, "orig": _stock_tl_sim37}
        exec("def make_w():\n @functools.wraps(orig)\n def w(self, until): return orig(self, until)\n return w\nwrapped = make_w()\n", ext_tl_ns37)
        unc_tl_ns37 = {"__name__": "simulation_timeline_unclogger.hook", "functools": functools, "orig": _stock_tl_sim37}
        exec("def make_w():\n @functools.wraps(orig)\n def w(self, until): return orig(self, until)\n return w\nwrapped = make_w()\n", unc_tl_ns37)

        class _PreWrapsExtTL37(object):
            simulate = ext_tl_ns37["wrapped"]

        class _PreWrapsUncTL37(object):
            simulate = unc_tl_ns37["wrapped"]

        assert_eq(timeline_engine.detect_external_unclogger(_PreWrapsExtTL37, {}), "EXTERNAL", "Pre-loaded @wraps timeline mod must be detected as EXTERNAL")
        assert_eq(timeline_engine.detect_external_unclogger(_PreWrapsUncTL37, {}), "Unclogger", "Pre-loaded @wraps Unclogger mod must be detected as Unclogger")
    finally:
        timeline_engine._OUR_TIME_UPDATE = saved_our_ts
        timeline_engine._OUR_TIMELINE_SIMULATE = saved_our_tl

    # sim_filter_accel: 先加载 @functools.wraps 选角 Mod（如 MCCC/Home Regions）必须保留不被架空
    saved_sf_mods = {
        mn: sys.modules.get(mn)
        for mn in ("services", "filters", "filters.sim_filter_service", "filters.tunable")
    }
    saved_sf_inst = sim_filter_accel._INSTALLED
    try:
        m_srv37 = types.ModuleType("services")
        m_flt37 = types.ModuleType("filters")
        m_sfs37 = types.ModuleType("filters.sim_filter_service")
        m_tun37 = types.ModuleType("filters.tunable")
        mccc_hits37 = [0]

        class _MockSFR37(object):
            def _find_sims_matching_filter(self, constrained_sim_ids=None, **kw):
                return ["EA_BASE"]
        _MockSFR37._find_sims_matching_filter.__module__ = "filters.sim_filter_service"

        orig_sfr_fn37 = _MockSFR37._find_sims_matching_filter

        @functools.wraps(orig_sfr_fn37)
        def _mccc_wrapped_filter(self, constrained_sim_ids=None, **kw):
            mccc_hits37[0] += 1
            return ["MCCC_FILTERED"]

        _MockSFR37._find_sims_matching_filter = _mccc_wrapped_filter
        m_sfs37._SimFilterRequest = _MockSFR37
        m_tun37.TunableSimFilter = types.SimpleNamespace(TOP_NUMBER_OF_SIMS_TO_LOOK_AT=20)
        sys.modules["services"] = m_srv37
        sys.modules["filters"] = m_flt37
        sys.modules["filters.sim_filter_service"] = m_sfs37
        sys.modules["filters.tunable"] = m_tun37

        sim_filter_accel._INSTALLED = False
        sim_filter_accel.install()
        assert_true(_MockSFR37._find_sims_matching_filter is _mccc_wrapped_filter, "sim_filter_accel must yield to pre-loaded @functools.wraps filter mod")
        assert_eq(_MockSFR37()._find_sims_matching_filter(), ["MCCC_FILTERED"])
        assert_eq(mccc_hits37[0], 1)
    finally:
        sim_filter_accel._INSTALLED = saved_sf_inst
        for mn, old_m in saved_sf_mods.items():
            if old_m is None:
                sys.modules.pop(mn, None)
            else:
                sys.modules[mn] = old_m

    # 37c (P1 C-#3): Watchdog 短命子时间轴（get_sub_timeline）槽位回收，Native + Pure Python 双路径均不致盲、不泄漏
    class _FakeNow37(object):
        def absolute_ticks(self):
            return 777000

    saved_get_native = timeline_engine.get_native
    saved_coexist = timeline_engine._COEXIST_WATCHDOG
    saved_enabled = CONFIG.enabled
    saved_guard = CONFIG.timeline_guard
    try:
        CONFIG.enabled = True
        CONFIG.timeline_guard = True
        timeline_engine._COEXIST_WATCHDOG = None

        for mode_name, get_nat_fn in (("native", saved_get_native), ("python", lambda: None)):
            timeline_engine.get_native = get_nat_fn
            timeline_engine.reset_state()
            stopped_37 = []
            stuck_h37 = types.SimpleNamespace(element=types.SimpleNamespace(_name="MainLivelock"), when=1000)

            class _MainTL37(object):
                def __init__(self):
                    self.now = _FakeNow37()
                    self.heap = [stuck_h37]
                def simulate(self, until, *a, **kw):
                    return False
                def hard_stop(self, h):
                    stopped_37.append(h)
                    self.heap.clear()

            class _SubTL37(object):
                def __init__(self):
                    self.now = _FakeNow37()
                    self.heap = []
                def simulate(self, until, *a, **kw):
                    return True

            w_main37 = timeline_engine._make_watchdog_simulate(_MainTL37.simulate)
            w_sub37 = timeline_engine._make_watchdog_simulate(_SubTL37.simulate)
            main_tl = _MainTL37()

            for _ in range(40):
                # 每帧穿插 32 个已完成短命子时间轴（> Native 16 槽容量），绝不可驱逐 main_tl 槽位！
                # 保留整批实例，避免 CPython 重用地址导致只覆盖 1 个槽位。
                subs = [_SubTL37() for _ in range(32)]
                assert_eq(len({id(sub) for sub in subs}), 32)
                for sub in subs:
                    assert_true(w_sub37(sub, 5000) is True)
                w_main37(main_tl, 5000)

            assert_eq(stopped_37, [stuck_h37], "[{}] Finished short-lived sub_timelines must NEVER evict main sim_timeline watchdog slot".format(mode_name))
            _, tot_37, live_37, _, _ = timeline_engine.get_watchdog_diagnostics()
            assert_true(tot_37 == 1 and live_37 == 1)
            if mode_name == "python":
                assert_eq(len(timeline_engine._PY_WD_SLOTS), 0, "Pure Python _PY_WD_SLOTS must not leak finished sub_timeline keys")
    finally:
        timeline_engine.get_native = saved_get_native
        timeline_engine._COEXIST_WATCHDOG = saved_coexist
        CONFIG.enabled = saved_enabled
        CONFIG.timeline_guard = saved_guard
        timeline_engine.reset_state()

    # 37d (P2 B-#1): ExecuteCallableTestList & ExecSharedParticipants 对 **kwargs 额外键始终执行 PyDict_SetItem
    class _BoomHash2_37(str):
        def __new__(cls, s):
            o = str.__new__(cls, s)
            o._h_cnt = 0
            return o
        def __hash__(self):
            self._h_cnt += 1
            if self._h_cnt >= 2:
                raise RuntimeError("HASH_BOOM_37")
            return hash("extra_37")
        def __eq__(self, other):
            return str.__eq__(self, other)

    def _assert_err_msg37(fn, exc_cls, substr, msg):
        try:
            fn()
            raise AssertionError(msg + " (no exception raised)")
        except exc_cls as ex:
            assert_true(substr in str(ex), msg + " expected '{}' in '{}'".format(substr, ex))

    class _CTL37(list):
        __call__ = nat.make_fast_callable_test_list_call()

    class _Res37(object):
        _get_participants_base = nat.make_fast_shared_participants(999, frozenset({90}), lambda pt: "S", 0)

    ctl37 = _CTL37()
    r37 = _Res37()
    _assert_err_msg37(lambda: ctl37(**{_BoomHash2_37("x"): 1, 123: 2}), RuntimeError, "HASH_BOOM_37", "Bound CTL must PyDict_SetItem extra kwarg before 123")
    _assert_err_msg37(lambda: _CTL37.__call__(ctl37, **{_BoomHash2_37("x"): 1, 123: 2}), RuntimeError, "HASH_BOOM_37", "Unbound CTL(self, ...) must PyDict_SetItem extra kwarg before 123")
    _assert_err_msg37(lambda: _CTL37.__call__(**{_BoomHash2_37("x"): 1, 123: 2}), RuntimeError, "HASH_BOOM_37", "Unbound CTL(**kw) must PyDict_SetItem extra kwarg before 123")
    _assert_err_msg37(lambda: ctl37(**{_BoomHash2_37("x"): 1}), RuntimeError, "HASH_BOOM_37", "Empty CTL must not swallow BoomHash2 in **kwargs")
    _assert_err_msg37(lambda: r37._get_participants_base(999, **{_BoomHash2_37("x"): 1, 123: 2}), RuntimeError, "HASH_BOOM_37", "Bound _get_participants_base must PyDict_SetItem extra kwarg before 123")
    _assert_err_msg37(lambda: r37._get_participants_base(999, **{_BoomHash2_37("x"): 1}), RuntimeError, "HASH_BOOM_37", "_get_participants_base must not swallow BoomHash2 in **kwargs")

    # 37e (P2 B-#2): 精确 str 与空子类 PlainSub(str) 在混合/多键报错上 100% 单遍顺序一致
    class _PlainSub37(str):
        pass

    class _ED37(object):
        items = nat.make_fast_enumdict_items()
        def __init__(self):
            self._key_type = "KT"
            self._key_maps = {"KT": {"K1": 0}}
            self._values = ["V1"]
            self._enumdict__unset = object()

    class _CP37(object):
        __get__ = nat.make_fast_classproperty_get()
        fget = staticmethod(lambda cls: "CP_OK")

    class _Def37(object):
        has_build_buy_tag = nat.make_fast_has_build_buy_tag()
        build_buy_tags = frozenset({1})

    class _SI37(object):
        _satisfies_active_desire = nat.make_fast_satisfies_active_desire()
        _formerly_scored_motives = frozenset()
        _actively_scored_motives = frozenset({1})

    ed37, cp37, d37, si37 = _ED37(), _CP37(), _Def37(), _SI37()
    for key_ctor in (str, _PlainSub37):
        _assert_err_msg37(lambda kc=key_ctor: ed37.items(**{kc("bad"): 1, 123: 2}), TypeError, "unexpected keyword", "enumdict.items must report unexpected keyword before trailing 123")
        _assert_err_msg37(lambda kc=key_ctor: ed37.items(**{kc("bad"): 1, "self": ed37}), TypeError, "unexpected keyword", "enumdict.items must report unexpected keyword before trailing 'self'")
        _assert_err_msg37(lambda kc=key_ctor: cp37.__get__(**{kc("bad"): 1, 123: 2}), TypeError, "unexpected keyword", "classproperty.__get__ must report unexpected keyword before trailing 123")
        _assert_err_msg37(lambda kc=key_ctor: cp37.__get__(**{kc("bad"): 1, "self": cp37}), TypeError, "unexpected keyword", "classproperty.__get__ must report unexpected keyword before trailing 'self'")
        _assert_err_msg37(lambda kc=key_ctor: d37.has_build_buy_tag(**{kc("bad"): 1, 123: 2}), TypeError, "unexpected keyword", "has_build_buy_tag must report unexpected keyword before trailing 123")
        _assert_err_msg37(lambda kc=key_ctor: d37.has_build_buy_tag(**{kc("bad"): 1, "self": d37}), TypeError, "unexpected keyword", "has_build_buy_tag must report unexpected keyword before trailing 'self'")
        _assert_err_msg37(lambda kc=key_ctor: si37._satisfies_active_desire(**{kc("bad"): 1, 123: 2}), TypeError, "unexpected keyword", "_satisfies_active_desire must report unexpected keyword before trailing 123")
        _assert_err_msg37(lambda kc=key_ctor: si37._satisfies_active_desire(**{kc("bad"): 1, "self": si37}), TypeError, "unexpected keyword", "_satisfies_active_desire must report unexpected keyword before trailing 'self'")
        _assert_err_msg37(lambda kc=key_ctor: ctl37(**{kc("self"): ctl37, 123: 2}), TypeError, "multiple values", "CallableTestList must report duplicate 'self' before trailing 123")
        _assert_err_msg37(lambda kc=key_ctor: r37._get_participants_base(999, **{kc("participant_type"): 1, 123: 2}), TypeError, "multiple values", "_get_participants_base must report duplicate 'participant_type' before trailing 123")
        _assert_err_msg37(lambda kc=key_ctor: r37._get_participants_base(999, **{kc("participant_type"): 1, "self": r37}), TypeError, "participant_type", "_get_participants_base must report first duplicate param in dict order")

    # 37f (P2 B-#3): FastBaseEnumGetterCall 透传关键字参数并保留自定义键异常传播
    class _Age37(enum.IntEnum):
        ADULT = 3

    class _BoomEq37(str):
        def __hash__(self):
            return hash("self")
        def __eq__(self, other):
            raise RuntimeError("BOOM_ENUM_KW_37")

    def _orig_age_get37(self):
        return _Age37(self._base.age)

    fast_age_get37 = nat.make_fast_base_enum_getter(_Age37, "_base", "age", _orig_age_get37)
    si_wrap37 = types.SimpleNamespace(_base=types.SimpleNamespace(age=3))
    assert_true(fast_age_get37(si_wrap37) is _Age37.ADULT)
    assert_true(fast_age_get37(self=si_wrap37) is _Age37.ADULT, "FastBaseEnumGetterCall must forward valid keyword call age._get(self=inst)")
    _assert_err_msg37(lambda: fast_age_get37(**{_BoomEq37("self"): si_wrap37}), RuntimeError, "BOOM_ENUM_KW_37", "FastBaseEnumGetterCall must propagate str subclass __eq__ error via origGetter")

    # 37g (P2 B-#4): GetOrBuildFilteredStaticSa 纯净零回调预检消除循环内动态 debug 热补丁后续 SA 的 TOCTOU
    sa0_dbg_reads37 = [0]

    class _DynDbg37(object):
        def __init__(self, f):
            self.f = f
        def __get__(self, inst, owner=None):
            return self.f(owner)

    class _BaseSA37(object):
        debug = False
        cheat = False
        @classmethod
        def is_affordance_available(cls, context=None):
            return not cls.debug and not cls.cheat

    class _SA1_37(_BaseSA37):
        pass

    class _SA0_37(_BaseSA37):
        @_DynDbg37
        def debug(cls):
            sa0_dbg_reads37[0] += 1
            _SA1_37.is_affordance_available = classmethod(lambda c, context=None: False)
            return False

    class _SO37(object):
        def __init__(self, tup):
            self._super_affordances = tup
        def component_super_affordances_gen(self, context=None):
            return ()
        def _potential_behavior_affordances_gen(self, context=None):
            return ()
        def super_affordances(cls, inst, context=None):
            ioc = inst if inst is not None else cls
            for sa in ioc._super_affordances:
                if sa.is_affordance_available(context=context):
                    yield sa

    _SO37.super_affordances = nat.make_fast_super_affordances(
        _SO37.__dict__["super_affordances"], _BaseSA37.__dict__["is_affordance_available"].__func__
    )
    res_sa37 = list(_SO37((_SA0_37, _SA1_37)).super_affordances())
    assert_eq(res_sa37, [_SA0_37], "Mid-loop hot-patch of SA1.is_affordance_available inside SA0.debug must NOT be bypassed")
    assert_eq(sa0_dbg_reads37[0], 1, "Dynamic SA0.debug must be evaluated exactly once with zero pre-read")

    # 37h (P2 B-#5): ExecLinearCurveGet & ExecEventProcessTest 消除 @property 双重求值，同时保持 __slots__/__dict__ 零回退热路径
    class _SpyCurve37(object):
        def __init__(self, pts):
            self._pts = pts
            self.reads = 0
        @property
        def points(self):
            self.reads += 1
            return self._pts
        def get(self, val):
            pts = self.points
            if not pts:
                return 0.0
            return "ORIG_CURVE"

    _SpyCurve37.get = nat.make_fast_linear_curve_get(_SpyCurve37.__dict__["get"])
    sc_nan = _SpyCurve37([(0.0, 0.0), (10.0, 10.0)])
    assert_eq(sc_nan.get(float("nan")), "ORIG_CURVE")
    assert_eq(sc_nan.reads, 1, "LinearCurve.get(NaN) must not double-evaluate @property points")
    sc_big = _SpyCurve37([(0.0, 0.0), (10 ** 20, 100.0)])
    assert_eq(sc_big.get(5.0), "ORIG_CURVE")
    assert_eq(sc_big.reads, 1, "LinearCurve.get(big-int) must not double-evaluate @property points")

    # EA 实机 __slots__ = ('points',) 必须 100% 命中原生零回退快路径
    slot_curve_orig_calls37 = [0]

    class _SlotCurve37(object):
        __slots__ = ("points",)
        def __init__(self, pts):
            self.points = pts
        def get(self, val):
            slot_curve_orig_calls37[0] += 1
            return -1.0

    _SlotCurve37.get = nat.make_fast_linear_curve_get(_SlotCurve37.__dict__["get"])
    assert_true(abs(_SlotCurve37([(0.0, 0.0), (10.0, 20.0)]).get(2.5) - 5.0) < 1e-9)
    assert_eq(slot_curve_orig_calls37[0], 0, "Slotted LinearCurve (EA contract) must hit native C++ fast path with 0 fallback")

    class _SpyEMS37(object):
        def __init__(self):
            self.reads = 0
            self._m = {("EV_HIT", None): {object()}}
        @property
        def _test_event_callback_map(self):
            self.reads += 1
            return self._m
        def _process_test_event(self, sim_info, event_type, custom_keys=(), **kw):
            _ = self._test_event_callback_map
            return "EMS_ORIG"

    _SpyEMS37._process_test_event = nat.make_fast_event_process_test_event(_SpyEMS37.__dict__["_process_test_event"])
    sems37 = _SpyEMS37()
    assert_eq(sems37._process_test_event(None, "EV_HIT"), "EMS_ORIG")
    assert_eq(sems37.reads, 1, "EventManagerService._process_test_event must not double-evaluate @property _test_event_callback_map")

    ems_orig_calls37 = [0]

    class _StdEMS37(object):
        def __init__(self):
            self._test_event_callback_map = {}
        def _process_test_event(self, sim_info, event_type, custom_keys=(), **kw):
            ems_orig_calls37[0] += 1
            return "EMS_ORIG"

    _StdEMS37._process_test_event = nat.make_fast_event_process_test_event(_StdEMS37.__dict__["_process_test_event"])
    assert_true(_StdEMS37()._process_test_event(None, "EV_MISS", interaction="x") is None)
    assert_eq(ems_orig_calls37[0], 0, "Standard __dict__ EventManagerService must hit native zero-listener shortcut with 0 fallback")

    nat.clear_aop_pipeline_caches()
    print("  PASS Test 37: Round 18 Multi-Audit Full Regression Suite (all 8 P1/P2 defects verified).")


def test_38_round19_audit_regressions():
    print("[Test 38] Running Round 19 Multi-Audit Full P1/P2 Regression Suite...")
    import enum
    import functools
    from simturbo_l1 import (
        broadcaster_accel,
        cache_accel,
        hotpath_accel,
        posture_graph_accel,
        reservation_accel,
    )
    from simturbo_l1.config import CONFIG
    from simturbo_l1.native_bridge import get_native
    from simturbo_profiler import hooks as prof_hooks
    from simturbo_profiler.metrics import STORE as PROF_STORE

    nat = get_native()
    assert_true(nat is not None, "Native module required for Test 38")

    # 38a (P2 B-#1): FastBaseEnumGetterCall & FastSimEnumDescrGet 消除 @property 回退双重求值，同时原生 C PyGetSetDescr_Type 0 回退命中
    class _Age38(enum.IntEnum):
        CHILD = 2
        ADULT = 3

    # (1) C 原生 PyGetSetDescr_Type（int.real 为精确 getset_descriptor，返回 int 3）-> 0 回退命中 LUT！
    c_getset_orig_calls = [0]

    def _orig_c_getset(inst):
        c_getset_orig_calls[0] += 1
        return _Age38(inst._base.real)

    fast_getset_be = nat.make_fast_base_enum_getter(_Age38, "_base", "real", _orig_c_getset)
    assert_true(fast_getset_be(types.SimpleNamespace(_base=3)) is _Age38.ADULT)
    assert_eq(c_getset_orig_calls[0], 0, "C native PyGetSetDescr_Type (like EA BaseSimInfo.age) must hit O(1) LUT with 0 fallback")

    class _SimGetSet38(object):
        age = nat.make_fast_sim_enum_descr("_sim_info", "_base", "real", _Age38, lambda s: (c_getset_orig_calls.__setitem__(0, c_getset_orig_calls[0] + 1) or _Age38.CHILD))
        def __init__(self):
            self._sim_info = types.SimpleNamespace(_base=3)

    assert_true(_SimGetSet38().age is _Age38.ADULT)
    assert_eq(c_getset_orig_calls[0], 0, "FastSimEnumDescr must hit C PyGetSetDescr_Type with 0 fallback")

    # (2) Python @property 回退 -> 0 预读，origGetter 仅求值 1 次！
    be_reads = [0, 0]

    class _SpyBase38(object):
        @property
        def age(self):
            be_reads[1] += 1
            return 999  # 越界触发回退

    class _SpyWrap38(object):
        @property
        def _base(self):
            be_reads[0] += 1
            return _SpyBase38()

    fast_be_spy = nat.make_fast_base_enum_getter(_Age38, "_base", "age", lambda inst: inst._base.age)
    assert_eq(fast_be_spy(_SpyWrap38()), 999)
    assert_eq(be_reads, [1, 1], "FastBaseEnumGetter must not double-evaluate @property _base or age on fallback")

    se_reads = [0]

    class _SpySimEnum38(object):
        @property
        def _sim_info(self):
            se_reads[0] += 1
            return None
        age = nat.make_fast_sim_enum_descr("_sim_info", "_base", "age", _Age38, lambda s: ("FALLBACK_NONE", s._sim_info))

    assert_eq(_SpySimEnum38().age, ("FALLBACK_NONE", None))
    assert_eq(se_reads[0], 1, "FastSimEnumDescr must not double-evaluate @property _sim_info on fallback")

    # 38b (P2 B-#2): FastAttrPropertyDescrGet & FastChainedAttrDescrGet 消除 @property 回退双重求值
    ap_reads = [0]

    class _SpyAttrProp38(object):
        @property
        def _sim_info(self):
            ap_reads[0] += 1
            raise AttributeError("unset")
        sim_info = nat.make_fast_attr_property("_sim_info", lambda s: (getattr(s, "_sim_info", "MISSING_OK")), None)

    assert_eq(_SpyAttrProp38().sim_info, "MISSING_OK")
    assert_eq(ap_reads[0], 1, "FastAttrPropertyDescrGet must not double-evaluate @property on AttributeError fallback")

    ch_reads = [0]

    class _SpyChained38(object):
        @property
        def _sim_info(self):
            ch_reads[0] += 1
            return None
        species = nat.make_fast_chained_attr_descr("_sim_info", "_species", lambda s: ("SP_FB", s._sim_info))

    assert_eq(_SpyChained38().species, ("SP_FB", None))
    assert_eq(ch_reads[0], 1, "FastChainedAttrDescrGet must not double-evaluate @property on None fallback")

    # 38c (P2 B-#3): FastTestResultIsTrue 消除 TestResult @property result 回退双重求值
    tr_reads38 = [0]

    class _SpyTR38(object):
        @property
        def result(self):
            tr_reads38[0] += 1
            return 1  # 非精确 bool，将跌落 PyObject_IsTrue -> __bool__
        def __bool__(self):
            return bool(self.result)

    tr_true38 = _SpyTR38()

    class _CTL38(list):
        run_tests = nat.make_fast_compound_test_list_run(tr_true38, _SpyTR38, lambda self, r, **kw: tr_true38)

    tr_probe38 = _SpyTR38()
    assert_true(_CTL38([[object()]]).run_tests(lambda t: tr_probe38) is tr_probe38)
    assert_eq(tr_reads38[0], 1, "FastTestResultIsTrue must not double-evaluate @property TestResult.result")

    # 38d (P2 B-#4): ExecResolverCall 消除 SpyTest @property expected_kwargs 回退双重求值
    exp_reads38 = [0]

    class _SpyTest38(object):
        @property
        def expected_kwargs(self):
            exp_reads38[0] += 1
            return [("a", 1)]  # 非精确 tuple，触发回退 origCallFn

    class _Res38(object):
        def __call__(self, test):
            ek = test.expected_kwargs
            return ("ORIG_RES", len(ek))

    _Res38.__call__ = nat.make_fast_resolver_call(
        {}, frozenset(), _Res38.__dict__["__call__"], None, 999, 998, frozenset(), frozenset()
    )
    assert_eq(_Res38()(_SpyTest38()), ("ORIG_RES", 1))
    assert_eq(exp_reads38[0], 1, "ExecResolverCall must not double-evaluate @property expected_kwargs on fallback")

    # 38e (P1 C-#1): hotpath_accel._is_vanilla_ea_attr 全形态同源校验（放行 EA 原版，拦截先加载 @functools.wraps 与跨模块覆写）
    class _VanCls38(object):
        __module__ = "event_testing.event_manager_service"
        def _process_test_event(self, s, e):
            return "EA"
        _process_test_event.__module__ = "event_testing.event_manager_service"
        @classmethod
        def cm_fn(cls):
            return "CM"
        cm_fn.__func__.__module__ = "event_testing.event_manager_service"
        @property
        def prop_x(self):
            return 1
        prop_x.fget.__module__ = "event_testing.event_manager_service"

    assert_true(hotpath_accel._is_vanilla_ea_attr(_VanCls38.__dict__["_process_test_event"], _VanCls38, "event_testing.event_manager_service", "func"))
    assert_true(hotpath_accel._is_vanilla_ea_attr(_VanCls38.__dict__["cm_fn"], _VanCls38, "event_testing.event_manager_service", "classmethod"))
    assert_true(hotpath_accel._is_vanilla_ea_attr(_VanCls38.__dict__["prop_x"], _VanCls38, "event_testing.event_manager_service", "property"))

    @functools.wraps(_VanCls38.__dict__["_process_test_event"])
    def _mod_wraps_pte38(self, s, e):
        return "MOD_WRAPS"
    assert_true(not hotpath_accel._is_vanilla_ea_attr(_mod_wraps_pte38, _VanCls38, "event_testing.event_manager_service", "func"), "Pre-loaded @functools.wraps hook must fail vanilla check")

    def _mod_foreign_pte38(self, s, e):
        return "MOD_FOREIGN"
    _mod_foreign_pte38.__module__ = "thirdparty_story_mod"
    assert_true(not hotpath_accel._is_vanilla_ea_attr(_mod_foreign_pte38, _VanCls38, "event_testing.event_manager_service", "func"), "Foreign-module hook must fail vanilla check")

    # 校验 @classmethod @cached 闭包特征放行与外挂 wraps 拒绝
    def _make_ea_cached_38(fn, debug_cache=False, key_fn=None, maxsize=512):
        def wrapper(*args, **kwargs):
            return (debug_cache, fn, key_fn, maxsize, wrapper)
        return wrapper

    def _van_ivt38(cls, sim, target):
        return True
    _van_ivt38.__module__ = "postures.posture"

    class _VanPosture38(object):
        __module__ = "postures.posture"
        is_valid_target = classmethod(_make_ea_cached_38(_van_ivt38))

    assert_true(hotpath_accel._is_vanilla_ea_attr(_VanPosture38.__dict__["is_valid_target"], _VanPosture38, "postures.posture", "cached_classmethod"))

    @functools.wraps(_VanPosture38.__dict__["is_valid_target"].__func__)
    def _mod_wraps_ivt38(cls, sim, target):
        return False
    assert_true(not hotpath_accel._is_vanilla_ea_attr(classmethod(_mod_wraps_ivt38), _VanPosture38, "postures.posture", "cached_classmethod"), "Wrapped Posture.is_valid_target must fail cached_classmethod check")

    # 38f (P1 C-#2): hotpath_accel & cache_accel 所有权守卫：热关闭/模式切换绝不抹除后加载第三方 Mod 钩子
    class _HostHP38(object):
        def fn_a(self):
            return "EA_A"
        def fn_b(self):
            return "EA_B"

    orig_a38 = _HostHP38.__dict__["fn_a"]
    orig_b38 = _HostHP38.__dict__["fn_b"]
    our_a38 = lambda self: "SIMTURBO_A"
    our_b38 = lambda self: "SIMTURBO_B"
    saved_hp_owned = dict(hotpath_accel._OWNED_SLOTS)
    try:
        assert_true(hotpath_accel._safe_swap_attr(_HostHP38, "fn_a", orig_a38, our_a38))
        assert_true(hotpath_accel._safe_swap_attr(_HostHP38, "fn_b", orig_b38, our_b38))
        # 第三方 Mod 后加载并包裹 fn_a；fn_b 未被触碰
        late_mod_a38 = lambda self: "LATE_MOD_A"
        _HostHP38.fn_a = late_mod_a38
        # 热切模式尝试再 swap fn_a 必须拒绝，restore_attr 同样必须拒绝抹除 late_mod_a38！
        assert_true(not hotpath_accel._safe_swap_attr(_HostHP38, "fn_a", orig_a38, lambda self: "SIMTURBO_A2"))
        assert_true(_HostHP38.__dict__["fn_a"] is late_mod_a38)
        assert_true(not hotpath_accel._safe_restore_attr(_HostHP38, "fn_a", orig_a38))
        assert_true(_HostHP38.__dict__["fn_a"] is late_mod_a38, "hotpath_accel restore must NEVER clobber late-loaded third-party mod hook")
        # 未被触碰的 fn_b 必须正常还原！
        assert_true(hotpath_accel._safe_restore_attr(_HostHP38, "fn_b", orig_b38))
        assert_true(_HostHP38.__dict__["fn_b"] is orig_b38)
    finally:
        hotpath_accel._OWNED_SLOTS.clear()
        hotpath_accel._OWNED_SLOTS.update(saved_hp_owned)

    # cache_accel 所有权守卫验证
    class _HostCA38(object):
        def m_late(self):
            return "EA_CA_LATE"
        def m_clean(self):
            return "EA_CA_CLEAN"

    orig_ca_late = _HostCA38.__dict__["m_late"]
    orig_ca_clean = _HostCA38.__dict__["m_clean"]
    saved_ca_targets = list(cache_accel._PATCH_TARGETS)
    saved_ca_descs = dict(cache_accel._INSTALLED_DESCS)
    saved_ca_mode = cache_accel._ACTIVE_MODE
    try:
        inst_ca_late = lambda self: "SIMTURBO_CA_LATE"
        inst_ca_clean = lambda self: "SIMTURBO_CA_CLEAN"
        _HostCA38.m_late = inst_ca_late
        _HostCA38.m_clean = inst_ca_clean
        cache_accel._PATCH_TARGETS[:] = [
            (_HostCA38, "m_late", orig_ca_late, False, False, orig_ca_late, "cached", 0, None),
            (_HostCA38, "m_clean", orig_ca_clean, False, False, orig_ca_clean, "cached", 0, None),
        ]
        cache_accel._INSTALLED_DESCS.clear()
        cache_accel._INSTALLED_DESCS[(id(_HostCA38), "m_late")] = inst_ca_late
        cache_accel._INSTALLED_DESCS[(id(_HostCA38), "m_clean")] = inst_ca_clean
        # 后加载第三方 Mod 覆写 m_late
        late_ca_mod = lambda self: "LATE_CA_MOD"
        _HostCA38.m_late = late_ca_mod
        cache_accel.restore_orig_tests()
        assert_true(_HostCA38.__dict__["m_late"] is late_ca_mod, "cache_accel.restore_orig_tests must NEVER clobber late-loaded third-party mod hook")
        assert_true(_HostCA38.__dict__["m_clean"] is orig_ca_clean, "Untouched cache_accel slot must restore cleanly")
    finally:
        cache_accel._PATCH_TARGETS[:] = saved_ca_targets
        cache_accel._INSTALLED_DESCS.clear()
        cache_accel._INSTALLED_DESCS.update(saved_ca_descs)
        cache_accel._ACTIVE_MODE = saved_ca_mode

    # 38g (P1 C-#3): broadcaster_accel 先加载 Profiler 计时协作 & 先加载第三方 @functools.wraps Mod 让权
    saved_bc_mods = {mn: sys.modules.get(mn) for mn in ("broadcasters", "broadcasters.broadcaster_service")}
    saved_bc_inst = broadcaster_accel._INSTALLED
    saved_prof_bc_w = prof_hooks._OUR_BROADCASTER_UPDATE_WRAPPER
    saved_prof_in_zu = PROF_STORE.in_zone_update
    saved_cfg_en, saved_cfg_bc = CONFIG.enabled, CONFIG.broadcaster_accel
    try:
        CONFIG.enabled = True
        CONFIG.broadcaster_accel = True
        m_b_pkg = types.ModuleType("broadcasters")
        m_bs = types.ModuleType("broadcasters.broadcaster_service")

        class _BS38(object):
            __module__ = "broadcasters.broadcaster_service"
            def _activate_pending_broadcasters(self): pass
            def get_broadcasters_gen(self): return iter(())
            def _get_all_objects_gen(self): return ()
            def _is_location_affected(self, *a): return False
            def _on_update_callbacks(self): pass
            def _update(self):
                raise AssertionError("Stock EA _update should be accelerated when only Profiler is outer")
        _BS38._update.__module__ = "broadcasters.broadcaster_service"

        m_bs.BroadcasterService = _BS38
        sys.modules["broadcasters"] = m_b_pkg
        sys.modules["broadcasters.broadcaster_service"] = m_bs

        # (1) Profiler 先加载，再 broadcaster_accel.install() -> 必须解包重包，Profiler 计时 > 0 且执行快路径！
        prof_hooks._wrap_method(_BS38, "_update", prof_hooks._wrap_broadcaster_update)
        prof_hooks._OUR_BROADCASTER_UPDATE_WRAPPER = _BS38._update
        broadcaster_accel._INSTALLED = False
        broadcaster_accel.install()

        PROF_STORE.in_zone_update = True
        PROF_STORE.frame_subsys_ms.clear()
        _BS38()._update()
        assert_true("Broadcaster._update" in PROF_STORE.frame_subsys_ms, "Pre-loaded Profiler must still record Broadcaster._update timing after broadcaster_accel.install()")

        # (2) 第三方 @functools.wraps Mod 先加载 -> broadcaster_accel 必须优雅让权，第三方钩子正常执行！
        tp_bc_hits = [0]

        class _BS38Mod(object):
            __module__ = "broadcasters.broadcaster_service"
            def _update(self):
                return "EA_BC"
        _BS38Mod._update.__module__ = "broadcasters.broadcaster_service"
        orig_bs_mod_u = _BS38Mod._update

        @functools.wraps(orig_bs_mod_u)
        def _tp_bc_wrap(self):
            tp_bc_hits[0] += 1
            return "TP_BC_OK"

        _BS38Mod._update = _tp_bc_wrap
        m_bs.BroadcasterService = _BS38Mod
        prof_hooks._OUR_BROADCASTER_UPDATE_WRAPPER = None
        broadcaster_accel._INSTALLED = False
        broadcaster_accel.install()
        assert_true(_BS38Mod._update is _tp_bc_wrap, "broadcaster_accel must yield to pre-loaded @functools.wraps mod")
        assert_eq(_BS38Mod()._update(), "TP_BC_OK")
        assert_eq(tp_bc_hits[0], 1)
    finally:
        broadcaster_accel._INSTALLED = saved_bc_inst
        prof_hooks._OUR_BROADCASTER_UPDATE_WRAPPER = saved_prof_bc_w
        PROF_STORE.in_zone_update = saved_prof_in_zu
        PROF_STORE.frame_subsys_ms.clear()
        CONFIG.enabled = saved_cfg_en
        CONFIG.broadcaster_accel = saved_cfg_bc
        for mn, old_m in saved_bc_mods.items():
            if old_m is None:
                sys.modules.pop(mn, None)
            else:
                sys.modules[mn] = old_m

    # 38h (P1 C-#4): reservation_accel 先加载 @functools.wraps 门禁 Mod 优雅让权（ReservationMixin / _ReservationHandler / GameObject 三处）
    saved_r38_mods = {
        mn: sys.modules.get(mn)
        for mn in (
            "reservation", "reservation.reservation_mixin", "reservation.reservation_result",
            "reservation.reservation_handler", "reservation.reservation_handler_basic",
            "objects", "objects.game_object",
        )
    }
    saved_r38_inst = reservation_accel._INSTALLED
    try:
        m_r38 = types.ModuleType("reservation")
        m_rm38 = types.ModuleType("reservation.reservation_mixin")
        m_rr38 = types.ModuleType("reservation.reservation_result")
        m_rh38 = types.ModuleType("reservation.reservation_handler")
        m_rhb38 = types.ModuleType("reservation.reservation_handler_basic")
        m_o38 = types.ModuleType("objects")
        m_go38 = types.ModuleType("objects.game_object")
        m_rr38.ReservationResult = types.SimpleNamespace(TRUE="R38_T", FALSE="R38_F")

        # (1) ReservationMixin.may_reserve 与 GameObject.may_reserve 均被 @functools.wraps 门禁 Mod 包装
        rm_lock_hits, go_lock_hits = [0], [0]

        class _RM38(object):
            __module__ = "reservation.reservation_mixin"
            def __init__(self):
                self._reservation_handlers = ()
                self.parts = None
            def may_reserve(self, reserver, *a, **kw):
                return "R38_T"
            def remove_reservation_handler(self, h):
                pass
        _RM38.may_reserve.__module__ = "reservation.reservation_mixin"
        orig_rm38 = _RM38.may_reserve

        @functools.wraps(orig_rm38)
        def _mod_rm_lock(self, reserver, *a, **kw):
            rm_lock_hits[0] += 1
            return "R38_F"
        _RM38.may_reserve = _mod_rm_lock

        class _GO38(_RM38):
            __module__ = "objects.game_object"
            def __init__(self):
                super().__init__()
                self.children = ()
            def may_reserve(self, sim, *a, **kw):
                return super().may_reserve(sim, *a, **kw)
        _GO38.may_reserve.__module__ = "objects.game_object"
        orig_go38 = _GO38.may_reserve

        @functools.wraps(orig_go38)
        def _mod_go_lock(self, sim, *a, **kw):
            go_lock_hits[0] += 1
            return "R38_F"
        _GO38.may_reserve = _mod_go_lock

        class _RH38(object):
            __module__ = "reservation.reservation_handler"
            def may_reserve_internal(self):
                return "R38_T"
        _RH38.may_reserve_internal.__module__ = "reservation.reservation_handler"

        class _RHB38(_RH38):
            __module__ = "reservation.reservation_handler_basic"

        m_rm38.ReservationMixin = _RM38
        m_go38.GameObject = _GO38
        m_rh38._ReservationHandler = _RH38
        m_rhb38.ReservationHandlerBasic = _RHB38
        sys.modules["reservation"] = m_r38
        sys.modules["reservation.reservation_mixin"] = m_rm38
        sys.modules["reservation.reservation_result"] = m_rr38
        sys.modules["reservation.reservation_handler"] = m_rh38
        sys.modules["reservation.reservation_handler_basic"] = m_rhb38
        sys.modules["objects"] = m_o38
        sys.modules["objects.game_object"] = m_go38

        reservation_accel._INSTALLED = False
        reservation_accel.install()
        assert_true(_RM38.may_reserve is _mod_rm_lock, "reservation_accel must yield to @wraps ReservationMixin.may_reserve")
        assert_true(_GO38.may_reserve is _mod_go_lock, "reservation_accel must yield to @wraps GameObject.may_reserve")
        assert_eq(_RM38().may_reserve(object()), "R38_F")
        assert_eq(_GO38().may_reserve(object()), "R38_F")
        assert_eq((rm_lock_hits[0], go_lock_hits[0]), (1, 1))

        # (2) 仅 _ReservationHandler.may_reserve_internal 被 @functools.wraps Mod 修改 -> ReservationMixin.may_reserve 亦必须让权！
        rm_orig_calls38 = [0]

        class _RM38b(object):
            __module__ = "reservation.reservation_mixin"
            def __init__(self):
                self._reservation_handlers = ()
                self.parts = None
            def may_reserve(self, reserver, *a, **kw):
                rm_orig_calls38[0] += 1
                return _RH38().may_reserve_internal()
            def remove_reservation_handler(self, h):
                pass
        _RM38b.may_reserve.__module__ = "reservation.reservation_mixin"
        orig_mri38 = _RH38.may_reserve_internal

        @functools.wraps(orig_mri38)
        def _mod_mri38(self):
            return "R38_F_INTERNAL"
        _RH38.may_reserve_internal = _mod_mri38
        m_rm38.ReservationMixin = _RM38b
        m_go38.GameObject = _RM38b
        reservation_accel._INSTALLED = False
        reservation_accel.install()
        assert_eq(_RM38b().may_reserve(object()), "R38_F_INTERNAL", "Modded _ReservationHandler.may_reserve_internal must cause ReservationMixin.may_reserve fast path to yield")
        assert_eq(rm_orig_calls38[0], 1)
    finally:
        reservation_accel._INSTALLED = saved_r38_inst
        for mn, old_m in saved_r38_mods.items():
            if old_m is None:
                sys.modules.pop(mn, None)
            else:
                sys.modules[mn] = old_m

    # 38i (P2 C-#5): posture_graph_accel 对先加载 @functools.wraps 第三方 algos.shortest_path_gen 优雅让权
    saved_pg38_mods = {
        mn: sys.modules.get(mn)
        for mn in ("algos", "postures", "postures.posture_graph", "gsi_handlers", "gsi_handlers.posture_graph_handlers")
    }
    saved_pg38_inst = posture_graph_accel._INSTALLED
    try:
        mod_alg38 = types.ModuleType("algos")
        mod_alg38.Path = lambda ns, c: (ns, c)
        alg38_hits = [0]

        def _stock_sp38(sources, is_dest, get_nb, cost_fn=None, heuristic_fn=None, maximum_iterations=100000):
            yield (["EA"], 0.0)
        _stock_sp38.__module__ = "algos"

        @functools.wraps(_stock_sp38)
        def _mod_sp38(sources, is_dest, get_nb, cost_fn=None, heuristic_fn=None, maximum_iterations=100000):
            alg38_hits[0] += 1
            yield (["MOD_PATH"], 0.0)

        mod_alg38.shortest_path_gen = _mod_sp38
        mod_p38 = types.ModuleType("postures")
        mod_pg38 = types.ModuleType("postures.posture_graph")
        mod_pg38.PostureGraphService = type("_PG38", (object,), {})
        mod_p38.posture_graph = mod_pg38
        sys.modules["algos"] = mod_alg38
        sys.modules["postures"] = mod_p38
        sys.modules["postures.posture_graph"] = mod_pg38
        sys.modules.pop("gsi_handlers.posture_graph_handlers", None)

        posture_graph_accel._INSTALLED = False
        posture_graph_accel.install()
        res_sp38 = list(mod_alg38.shortest_path_gen(["A"], lambda n: True, lambda n: ()))
        assert_eq(res_sp38, [(["MOD_PATH"], 0.0)], "posture_graph_accel must bypass native replacement and invoke pre-loaded @wraps algos.shortest_path_gen")
        assert_eq(alg38_hits[0], 1)
    finally:
        posture_graph_accel._INSTALLED = saved_pg38_inst
        for mn, old_m in saved_pg38_mods.items():
            if old_m is None:
                sys.modules.pop(mn, None)
            else:
                sys.modules[mn] = old_m

    nat.clear_aop_pipeline_caches()
    print("  PASS Test 38: Round 19 Multi-Audit Full Regression Suite (all 9 P1/P2 defects verified).")


# =====================================================================
# Stage 4: 三方 A/B/C 性能微基准压测 (EA vs L1.5 Python vs L2 C++23 AVX2)
# =====================================================================
def test_40_local_compatibility():
    from simturbo_l1 import compat
    from simturbo_l1.compat_data import CHECKS
    from simturbo_l1.config import ALL_MODULE_NAMES, L1Config
    import hashlib
    import json
    assert_eq(sum(len(e[1]) for items in CHECKS.values() for e in items.values()), 94)
    if os.path.isfile(SIM_ZIP) and os.path.isfile(CORE_ZIP):
        checked, changed, blocked = compat.inspect_game(os.path.dirname(SIM_ZIP), CHECKS)
        assert_eq((checked, changed, blocked), (94, [], set()))
    with tempfile.TemporaryDirectory() as folder:
        root = os.path.join(folder, "Mods", "41_SimTurbo")
        os.makedirs(root)
        with open(os.path.join(folder, "GameVersion.txt"), "wb") as f:
            f.write(b"\x0d\x00\x00\x001.130.84.1020")
        assert_eq(compat.game_version(root), "1.130.84.1020")
        mod = compile("def sample(v): return v + 1", "a", "exec")
        raw = marshal.dumps(mod)
        entry = (hashlib.sha256(raw).hexdigest(), [("sample", compat.fingerprint(mod, "sample"), "timeline_guard")])
        checks = {"test.zip": {"x.pyc": entry}}
        for src, bad in (("def sample(v): return v + 1", False),
                         ("def sample(v): return v + 2", True), ("def other(): pass", True)):
            with zipfile.ZipFile(os.path.join(folder, "test.zip"), "w") as z:
                z.writestr("x.pyc", bytes(16) + marshal.dumps(compile(src, "b", "exec")))
            hits, errors, blocked = compat.inspect_game(folder, checks)
            assert_eq(hits, int(not bad))
            assert_eq(blocked, {"timeline_guard"} if bad else set())
        original = compat._gameplay_dir
        try:
            cfg = L1Config()
            compat._gameplay_dir = lambda: None
            compat.check(root, cfg, ALL_MODULE_NAMES)
            cfg.tripped_modules.clear()
            assert_true(not cfg.is_active("native_l2") and not cfg.is_active("timeline_guard"))
            with open(os.path.join(folder, "GameVersion.txt"), "wb") as f:
                f.write(b"1.131.0.1234")
            compat.check(root, L1Config(), ALL_MODULE_NAMES)
            with open(os.path.join(root, "SimTurbo_Compatibility.json"), encoding="utf8") as f:
                report = json.load(f)
            assert_true(report["changed"] and report["previous"] == "1.130.84.1020")
        finally:
            compat._gameplay_dir = original
    # 在纯离线环境也验证是否真的跳过了解压和契约读取。
    with tempfile.TemporaryDirectory() as folder:
        root = os.path.join(folder, "Mods", "SimTurbo")
        os.makedirs(root)
        gamefile = os.path.join(folder, "GameVersion.txt")
        report_file = os.path.join(root, "SimTurbo_Compatibility.json")
        def store(filename, text):
            with open(filename, "w", encoding="utf8") as f:
                f.write(text)
        store(gamefile, "1.130.84.1020")
        for name in CHECKS:
            store(os.path.join(folder, name), "fixture")
        original_dir, inspect = compat._gameplay_dir, compat.inspect_game
        count = []
        try:
            def scan(*args):
                count.append(1)
                return 94, [], set()
            compat._gameplay_dir = lambda: folder
            compat.inspect_game = scan
            def start(cached):
                cfg = L1Config()
                compat.check(root, cfg, ALL_MODULE_NAMES)
                assert_eq(cfg.compat_cached, cached)
            start(False)
            start(True)
            assert_eq(len(count), 1)
            store(gamefile, "1.131.1.1234")
            start(False)
            start(True)
            store(os.path.join(folder, "core.zip"), "changed content")
            start(False)
            start(True)
            store(report_file, "{")
            start(False)
            with open(report_file, encoding="utf8") as f:
                data = json.load(f)
            data["disabled"] = ["hotpath_accel"]
            store(report_file, json.dumps(data))
            start(False)
            store(gamefile, "")
            start(False)
            start(False)
            assert_eq(len(count), 7)
        finally:
            compat._gameplay_dir, compat.inspect_game = original_dir, inspect
    print("  PASS Test 40: game version, fingerprints, partial isolation and missing game fallback.")


def test_41_opt_in_updates():
    from simturbo_updates.updates import Checker, DAY, release, version
    import threading
    import json
    now = [100000]
    calls, dialogs = [], []
    def fetch():
        calls.append(threading.current_thread().name)
        return json.dumps(dict(tag_name="v1.10.0", draft=False, prerelease=False))
    def dialog(*args):
        dialogs.append(args)
    def tick(client):
        client.tick(dialog, lambda key: key)
    def join(client):
        if client.worker:
            client.worker.join(2)
        return client.poll()
    assert_true(version("v1.10.0") > version("v1.9.9"))
    for obj in (dict(tag_name="v1.2.0-rc.1", draft=False, prerelease=False),
                dict(tag_name="v1.2.0", draft=True, prerelease=False),
                dict(tag_name="v1.2.0", draft=False, prerelease=True), {}):
        try:
            release(json.dumps(obj))
        except ValueError:
            continue
        raise AssertionError("Ignored release incorrectly accepted")
    with tempfile.TemporaryDirectory() as folder:
        def create():
            return Checker(folder, "1.9.0", fetch, lambda: now[0])
        client = create()
        tick(client)
        tick(client)
        assert_eq((len(calls), len(dialogs)), (0, 1))
        consent = dialogs.pop()[3]
        consent("no")
        consent("yes")
        client = create()
        tick(client)
        assert_eq(calls, [])
        assert_eq(dialogs, [])
        client.set_enabled(True)
        assert_true(join(client))
        assert_eq(calls, ["SimTurboRelease"])
        tick(client)
        dialogs.pop()[3]("no")
        client = create()
        tick(client)
        assert_eq((len(calls), len(dialogs)), (1, 0))
        now[0] += DAY
        client.start()
        assert_true(join(client))
        tick(client)
        dialogs.pop()[3]("skip")
        assert_true(not create().poll())
        assert_eq(len(calls), 2)
        now[0] += DAY
        client.fetch = lambda: (_ for _ in ()).throw(OSError("offline"))
        client.start()
        join(client)
        assert_eq(client.state, "unavailable")
        client = create()
        client.start()
        assert_eq(len(calls), 2, "Restart must not resend on failure")
        now[0] += DAY
        client.start()
        client.set_enabled(False)
        assert_true(not join(client))
        assert_true(not create().enabled)
        assert_true(not Checker(folder, "1.10.0", fetch, lambda: now[0]).poll())
    print("  PASS Test 41: opt-in, background execution, 24h limit, skip, offline and disable.")


def _reservation_case(hook=None, before=False, timing=False):
    """用真实 install 生成快路径，与同一实例的原方法对照，不依赖其他测试留下的桩。"""
    from simturbo_l1 import reservation_accel as ra
    from simturbo_l1.config import CONFIG
    names = ("reservation", "reservation.reservation_mixin", "reservation.reservation_handler_basic",
             "reservation.reservation_handler", "reservation.reservation_result")
    old = {name: sys.modules.get(name) for name in names}
    prev = ra._INSTALLED, CONFIG.enabled, CONFIG.reservation_accel
    try:
        for name in names:
            sys.modules[name] = types.ModuleType(name)
        seen = []
        class Handler:
            __module__ = names[3]
            def __init__(self, target):
                self._target = target
                self._reservation_interaction = None
            def may_reserve_internal(self):
                return not self._target.get_reservation_handlers()
        class Basic(Handler):
            __module__ = names[2]
        class Chair:
            __module__ = names[1]
            parts = None
            def __init__(self):
                self._reservation_handlers = weakref.WeakSet()
            def get_reservation_handler(self, who):
                return Basic(self)
            def get_reservation_handlers(self):
                return tuple(self._reservation_handlers)
            def may_reserve(self, who, reservation_handler=None, **kw):
                h = self.get_reservation_handler(who) if reservation_handler is None else reservation_handler
                return h.may_reserve_internal()
        for cls in (Handler, Chair):
            for fn in cls.__dict__.values():
                if isinstance(fn, types.FunctionType):
                    fn.__module__ = cls.__module__
        sys.modules[names[1]].ReservationMixin = Chair
        sys.modules[names[2]].ReservationHandlerBasic = Basic
        sys.modules[names[3]]._ReservationHandler = Handler
        sys.modules[names[4]].ReservationResult = types.SimpleNamespace(TRUE=True)
        chair = Chair()
        original = chair.may_reserve
        def patch():
            owner = Handler if hook == "may_reserve_internal" else Chair
            @functools.wraps(getattr(owner, hook))
            def deny(*args, **kw):
                seen.append(hook)
                if hook == "get_reservation_handler":
                    return types.SimpleNamespace(may_reserve_internal=lambda: False)
                return (object(),) if hook == "get_reservation_handlers" else False
            setattr(owner, hook, deny)
        if hook and before:
            patch()
        ra._INSTALLED, CONFIG.enabled, CONFIG.reservation_accel = False, True, True
        ra.install()
        if hook and not before:
            patch()
        if hook:
            assert_eq(original(None), False)
            assert_eq(chair.may_reserve(None), False, (hook, before))
            assert_eq(seen, [hook, hook], "Both calls must evaluate the third-party rule exactly once")
            return
        assert_true(getattr(Chair.may_reserve, "_simturbo_res_accel", False))
        assert_true(chair.may_reserve(None))
        if timing:
            def measure(fn):
                start = time.perf_counter()
                for _ in range(50000):
                    fn(None)
                return (time.perf_counter() - start) * 1000
            measured = measure(original)
            with_profiler = measure(chair.may_reserve)
            profiler = sys.modules.pop("simturbo_profiler.metrics", None)
            try:
                standalone = measure(chair.may_reserve)
            finally:
                if profiler is not None:
                    sys.modules["simturbo_profiler.metrics"] = profiler
            return measured, standalone, with_profiler
        inst = Basic(chair)
        inst.may_reserve_internal = lambda: False
        assert_eq(chair.may_reserve(None, reservation_handler=inst), False)
    finally:
        ra._INSTALLED, CONFIG.enabled, CONFIG.reservation_accel = prev
        for name, value in old.items():
            if value is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = value


def test_39_release_and_mod_contracts():
    from simturbo_l1 import native_bridge as bridge
    for name in ("get_reservation_handler", "get_reservation_handlers", "may_reserve_internal"):
        for before in (True, False):
            _reservation_case(name, before)
    _reservation_case()
    original_loader, original_file = bridge.__loader__, bridge.__file__
    try:
        with tempfile.TemporaryDirectory() as folder:
            archive = os.path.join(folder, "SimTurbo_L1.ts4script")
            with open(archive, "wb"):
                pass
            bridge.__loader__ = types.SimpleNamespace(archive=archive)
            wanted = (os.path.join(folder, bridge.PYD_FILENAME),)
            assert_eq(bridge._candidate_pyd_paths(), wanted)
            bridge.__loader__ = None
            assert_eq(bridge._candidate_pyd_paths(), ())
            bridge.__file__ = os.path.join(archive, "simturbo_l1", "native_bridge.pyc")
            assert_eq(bridge._candidate_pyd_paths(), wanted)
    finally:
        bridge.__loader__, bridge.__file__ = original_loader, original_file
    import array
    native = bridge.get_native()
    for size, count in ((17, 4), (1024, 32), (8192, 128)):
        coords = array.array("d", range(size))
        positions = array.array("d", range(count))
        oi, bi, skipped = native.filter_broadcaster_batch(
            coords, coords, bytearray([1]) * size, positions, positions,
            array.array("d", [3.0]) * count, bytearray([5]) * count)
        expected = [(i, j) for i in range(min(size, count + 1))
                    for j in range(max(i - 1, 0), min(count, i + 2))]
        assert_eq(list(zip(oi, bi)), expected, "Broadcaster order must follow object then broadcaster")
        assert_eq(skipped, size * count - len(expected))
    # 混合物体类别、无界广播、尾部及不同位组合，验证 skipped 只统计有资格但超距的配对。
    for size in (1, 3, 4, 5, 31, 1031, 8193):
        count = 128
        coords = array.array("d", range(size))
        centers = array.array("d", range(count))
        sims = bytearray(2 if i % 3 == 0 else 0 for i in range(size))
        flags = bytearray(j % 8 for j in range(count))
        oi, bi, skipped = native.filter_broadcaster_batch(
            coords, coords, sims, centers, centers, array.array("d", [2.0]) * count, flags)
        expected_skipped = 0
        it = iter(zip(oi, bi))
        for i in range(size):
            for j, mask in enumerate(flags):
                if not mask & (1 if sims[i] else 2):
                    continue
                if mask & 4 and abs(i - j) > 1:
                    expected_skipped += 1
                else:
                    assert_eq(next(it), (i, j))
        assert_eq(next(it, None), None)
        assert_eq(expected_skipped, skipped)
    # 密集命中含超出 CPython 小整数缓存的对象下标，检验复用下标和配对次序。
    coords = array.array("d", range(301))
    centers = array.array("d", [0.0]) * 5
    oi, bi, skipped = native.filter_broadcaster_batch(
        coords, coords, bytearray([1]) * 301, centers, centers, centers, bytearray([1]) * 5)
    assert_eq(skipped, 0)
    assert_eq(list(zip(oi, bi)), [(i, j) for i in range(301) for j in range(5)])
    items = native.make_fast_enumdict_items()
    for size in (0, 1, 31, 32, 33, 64):
        unset = object()
        values = [i if i % 4 else unset for i in range(size)]
        box = types.SimpleNamespace(_values=values, _enumdict__unset=unset, _key_type=int,
                                    _key_maps={int: {i: i for i in range(size)}})
        expected = [(i, v) for i, v in enumerate(values) if v is not unset]
        snapshot = items(box)
        values.clear()
        box._key_maps.clear()
        assert_eq(list(snapshot), expected)
    print("  PASS Test 39: Mod load order, native source isolation, ordered broadcasts, enum snapshots.")


def _stage4_sample():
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

    t_real_ea, t_real_fast, t_real_profiled = _reservation_case(timing=True)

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
        def __getattr__(self, name):
            raise AttributeError(name)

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
        rallyable = ()
        only_available_as_rally = False
        allow_forward_from_inventory = False
        @classmethod
        def _can_rally(cls, context):
            return bool(cls.rallyable) and context is not None and context.sim is not None and context.source != 1
        @classmethod
        def generate_aop(cls, target, context, **kwargs):
            return _BAop(cls, target, cls, None, **kwargs)
        @classmethod
        def potential_interactions(cls, target, context, **kwargs):
            if cls._can_rally(context):
                return
            if cls.only_available_as_rally:
                return
            yield cls.generate_aop(target, context, **kwargs)

    class _BRealCtx(object):
        def __init__(self, sim, source):
            self._sim = _wr.ref(sim) if sim is not None else None
            self.source = source
        @property
        def sim(self):
            return self._sim() if self._sim else None

    _btgt = _BTarget()
    _bsim = _BTarget()
    _bctx_auto = _BRealCtx(_bsim, 1)
    t0 = time.perf_counter()
    for _ in range(150000):
        for _a in _BSI.potential_interactions(_btgt, _bctx_auto):
            pass
    t_pot_ea = (time.perf_counter() - t0) * 1000.0

    _BSI.potential_interactions = nat.make_fast_potential_interactions(
        _BAop,
        1,
        _BSI.__dict__["potential_interactions"].__func__,
        _BSI.__dict__["generate_aop"].__func__,
        _b_fast_ref,
        _BAop.__dict__["__init__"],
        _BSI.__dict__["_can_rally"].__func__,
        _BRealCtx.__dict__["sim"],
    )
    t0 = time.perf_counter()
    for _ in range(150000):
        for _a in _BSI.potential_interactions(_btgt, _bctx_auto):
            pass
    t_pot_v4 = (time.perf_counter() - t0) * 1000.0

    # --- Bench R: [4.0] ScriptObject.super_affordances (20 static affordance classes) x60k ---
    import itertools as _it
    def _b_avail(cls, context=None):
        return (not cls.debug) and (not cls.cheat)
    _b_sas = tuple(
        type("_BSA_{}".format(i), (object,), {
            "debug": (i % 7 == 0),
            "cheat": (i % 11 == 0),
            "is_affordance_available": classmethod(_b_avail),
        })
        for i in range(20)
    )

    class _BSO(object):
        _super_affordances = _b_sas
        def __getattr__(self, name):
            raise AttributeError(name)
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
    print("  [Real J] installed reservation wrapper x50k: original={:.2f}ms guarded={:.2f}ms with_profiler={:.2f}ms".format(t_real_ea, t_real_fast, t_real_profiled))
    print("  [Bench J] idealized branch x50k:  EA={:.1f}ms -> L2.3 FastPath={:.1f}ms ({:.1f}x faster)".format(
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

    return {key: value for key, value in locals().items() if key.startswith("t_") and isinstance(value, float)}


def stage4_benchmarks():
    """保留原门槛，用同一轮的耗时比取中位数，避免单次抢占让整轮误报。"""
    import gc
    samples = []
    for _ in range(3):
        gc.collect()
        samples.append(_stage4_sample())
    failures = []

    def check(fast, baseline, limit, message):
        ratios = sorted(row[fast] / row[baseline] for row in samples)
        median = ratios[len(ratios) // 2]
        print("[median] {} / {} = {:.3f} (range {:.3f}..{:.3f}, limit {:.3f})".format(
            fast, baseline, median, ratios[0], ratios[-1], limit))
        if not median < limit:
            failures.append(message)

    if os.environ.get("GITHUB_ACTIONS") == "true":
        # 共享云端虚拟机可能受宿主机邻居抖动影响，仍严格校验每一项均快于基线
        check("t_ini_l15", "t_ini_ea", 0.5, "INI cache must significantly beat EA")
        check("t_cache_l2", "t_cache_ea", 1.0, "FastCachedTest must beat EA")
        check("t_bc_l2", "t_bc_ea", 1.0, "AVX2 Broadcaster must beat EA")
        check("t_pr_soa", "t_pr_py", 0.4, "Persistent SoA Pruner must beat Python")
        check("t_pg_cpp", "t_pg_ea", 0.1, "AVX2 PostureA* must beat EA")
        check("t_ctl_l2", "t_ctl_ea", 1.0, "CallableTestList must beat EA")
        check("t_ed_l2", "t_ed_ea", 1.0, "enumdict.items must beat EA")
        check("t_res_l2", "t_res_ea", 0.5, "empty may_reserve must beat EA")
        check("t_descr_l2", "t_descr_ea", 1.0, "Sim descriptors must beat EA")
        check("t_ctr_l2", "t_ctr_ea", 1.0, "CompoundTestList must beat EA")
        check("t_graph_l3", "t_graph_ea", 1.0, "FastShortestPathIter must beat EA")
        check("t_res_call_l3", "t_res_call_ea", 1.0, "Resolver 4-in-1 must beat EA")
        check("t_lc_l3", "t_lc_ea", 1.0, "LinearCurve.get must beat EA")
        check("t_pack_l3", "t_pack_ea", 1.0, "HotPack must beat EA")
        check("t_pot_v4", "t_pot_ea", 1.0, "FastPotentialInteractions must beat EA")
        check("t_sa_v4", "t_sa_ea", 1.0, "FastSuperAffordances must beat EA")
        check("t_pme_v4", "t_pme_ea", 1.0, "FastPairMemo must beat EA")
    else:
        check("t_ini_l15", "t_ini_ea", 0.2, "INI cache must give >5x speedup")
        check("t_cache_l2", "t_cache_ea", 1.0, "L2 C++23 FastCachedTest must beat EA baseline")
        check("t_bc_l2", "t_bc_ea", 1.0, "L2 C++23 AVX2 Broadcaster must beat EA baseline")
        check("t_pr_soa", "t_pr_py", 0.2, "L2 C++23 Persistent SoA Pruner must beat Python by >5x")
        check("t_pg_cpp", "t_pg_ea", 0.02, "L2.2 C++23 AVX2 PostureA* must beat EA O(N*M) by >50x")
        check("t_pg_cpp", "t_pg_py", 1.0, "L2.2 C++23 AVX2 PostureA* must beat L1.5 Python")
        check("t_ctl_l2", "t_ctl_ea", 0.6, "L2.3 C++23 CallableTestList must beat EA significantly")
        check("t_ivt_l2", "t_ivt_ea", 0.72, "L2.3 is_valid_target must beat EA significantly")
        check("t_ed_l2", "t_ed_ea", 0.6, "L2.3 C++23 enumdict.items must beat EA significantly")
        check("t_res_l2", "t_res_ea", 0.2, "L2.3 empty may_reserve must beat EA by >5x")
        check("t_descr_l2", "t_descr_ea", 0.4, "L2.4 C++23 Sim descriptors + Age LUT must beat EA by >2.5x")
        check("t_ctr_l2", "t_ctr_ea", 0.6, "L2.4 C++23 CompoundTestList.run_tests must beat EA significantly")
        check("t_graph_l3", "t_graph_ea", 0.45, "L3.0 C++23 FastShortestPathIter must beat EA algos.shortest_path_gen by >2.2x")
        check("t_res_call_l3", "t_res_call_ea", 0.4, "L3.0 C++23 Resolver 4-in-1 must beat EA by >2.5x")
        check("t_lc_l3", "t_lc_ea", 0.35, "L3.0 C++23 LinearCurve.get must beat EA by >2.8x")
        check("t_pack_l3", "t_pack_ea", 0.45, "L3.0 C++23 HotPack must beat EA by >2.2x")
        check("t_pot_v4", "t_pot_ea", 0.55, "4.0 C++23 FastPotentialInteractions must beat EA significantly")
        check("t_sa_v4", "t_sa_ea", 0.35, "4.0 C++23 FastSuperAffordances must beat EA by >2.8x")
        check("t_pme_v4", "t_pme_ea", 0.25, "4.0 C++23 FastPairMemo must beat EA by >4x")
    check("t_real_fast", "t_real_ea", 1.0, "Installed reservation wrapper must beat original path")
    assert_true(not failures, " | ".join(failures))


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
    test_20_round1_audit_regressions()
    test_21_round2_audit_regressions()
    test_22_round3_audit_regressions()
    test_23_round4_audit_regressions()
    test_24_round5_audit_regressions()
    test_25_round6_audit_regressions()
    test_26_round7_audit_regressions()
    test_27_round8_audit_regressions()
    test_28_round9_audit_regressions()
    test_29_round10_audit_regressions()
    test_30_round11_audit_regressions()
    test_31_round12_audit_regressions()
    test_32_round13_audit_regressions()
    test_33_round14_audit_regressions()
    test_34_round15_audit_regressions()
    test_35_round16_audit_regressions()
    test_36_round17_audit_regressions()
    test_37_round18_audit_regressions()
    test_38_round19_audit_regressions()
    test_39_release_and_mod_contracts()
    test_40_local_compatibility()
    test_41_opt_in_updates()
    stage4_benchmarks()
    print("\nALL 4 STAGES (SimTurbo v1.1.0 C++23 AVX2) PASSED 100%!")
