# -*- coding: utf-8 -*-
"""
SimTurbo v1.1.0 原创时间轴引擎（全自研 C++23 闭环自适应节拍器 + 确定性死锁卫士 + 智能软检测共存）

核心设计原则（100% 原创技术路线，绝不抄袭社区 Mod）：
  1. pacing_controller（NativePacingController）：
     - 摒弃手动写死固定毫秒或破坏原版双轨时钟的做法；
     - 在 C++23 层基于 Windows QueryPerformanceCounter 采集每帧 sim_timeline.simulate 真实耗时，
       用非对称 EWMA 闭环控制 + 实时倍速感知 + 玩家点击 1.5s VIP 爆发窗（42ms）+ 防饿死周期脉冲
       动态计算最优 max_time_ms，兼顾 60FPS 镜头流畅度与复杂地段模拟吞吐量。
  2. timeline_guard（DeterministicWatchdog）：
     - 摒弃粗暴墙钟超时强踢（易误杀慢帧且无法定位元凶）；
     - 在 C++23 层按 (timeline_id, head_handle_id, sim_now_ticks) 追踪零时间推进不变量：
       仅当同一队首句柄在同一模拟时刻连续未完成 >= 40 ticks，或连续 >= 3 ticks 且累计阻塞 >= 2500ms
       时，才判定为确定性活锁，调用 EA 官方 Timeline.hard_stop(handle) 安全保活，
       并将肇事元素类名/所属 Mod 模块/协程函数名写入环形诊断缓冲区供 simturbo.diag 溯源排障。
  3. 智能软检测共存（COEXIST）：
     - 单装 SimTurbo 时全托管；
     - 若检测到玩家同时安装了 Simulation Flow Unleashed (SFU v3) / Simulation Lag Fix，
       pacing_controller 自动优雅让权为 COEXIST(SFU)，绝不抢钩子；
     - 若检测到玩家同时安装了 Simulation Timeline Unclogger，
       timeline_guard 自动优雅让权为 COEXIST(Unclogger)，绝不冲突。
"""
import functools
import heapq
import math
import sys
import time

import sims4.log

from simturbo_l1.config import CONFIG
from simturbo_l1.native_bridge import get_loaded_native, get_native

logger = sims4.log.Logger("SimTurbo.Timeline", default_owner="SimTurbo")

_INSTALLED = False
_TIME_SERVICE_CLS = None
_ORIG_TIME_UPDATE = None
_OUR_TIME_UPDATE = None
_TIMELINE_CLS = None
_ORIG_TIMELINE_SIMULATE = None
_OUR_TIMELINE_SIMULATE = None
_SIM_CLS = None
_ORIG_PUSH_SA = None
_SOURCE_PIE_MENU = None

_COEXIST_PACING = None    # None | "SFU" | "EXTERNAL"
_COEXIST_WATCHDOG = None  # None | "Unclogger" | "EXTERNAL"
_SEEN_PACING_TL_IDS = set()
_SEEN_WD_TL_IDS = set()

# 纯 Python 兜底状态（仅在 native_l2 被用户手动关闭时启用）
_PY_EWMA_MS = 8.0
_PY_UNFINISHED_STREAK = 0
_PY_BURST_UNTIL = 0.0
_PY_PENDING_BURST_MS = 0.0
_PY_IS_PAUSED = False
_PY_PACING_TOTAL = 0
_PY_PACING_UNFINISHED = 0
_PY_PACING_BURST = 0
_PY_PACING_PULSE = 0
_PY_PACING_LAST_MS = 0.0
_PY_PACING_LAST_BUDGET = 22.0
_PY_PACING_PEAK_MS = 0.0

_PY_WD_SLOTS = {}
_PY_WD_RING = []
_PY_WD_EVALS = 0
_PY_WD_TOTAL = 0
_PY_WD_LIVELOCK = 0
_PY_WD_STALL = 0

_EXTERNAL_SCHEDULER_MOD_HINTS = (
    "simulationflowunleashed",
    "new_slf_injector",
    "simulation_lag_fix",
    "simulationlagfix",
    "srsa_slf",
    "turbosimulation",
)

_EXTERNAL_UNCLOGGER_MOD_HINTS = (
    "simulation_timeline_unclogger",
    "simulationtimelineunclogger",
    "timeline_unclogger",
    "turbotimelineunclogger",
)


def detect_external_scheduler(time_service_cls=None, modules_map=None):
    """
    智能软检测是否存在外部时间片调度器（如 SFU v3 / Simulation Lag Fix）。
    返回检测到的外部组件标识（如 'SFU' / 'EXTERNAL'），未检测到返回 None。
    """
    mods = sys.modules if modules_map is None else modules_map
    for mod_name in tuple(mods.keys()):
        low = str(mod_name).lower()
        for hint in _EXTERNAL_SCHEDULER_MOD_HINTS:
            if hint in low:
                return "SFU"

    cls = _TIME_SERVICE_CLS if time_service_cls is None else time_service_cls
    if cls is not None:
        upd = getattr(cls, "update", None)
        if upd is not None and upd is not _OUR_TIME_UPDATE and upd is not _ORIG_TIME_UPDATE:
            if not (_OUR_TIME_UPDATE is None and getattr(upd, "_simturbo_timeline_owned", False)):
                mod = str(getattr(upd, "__module__", "") or "").lower()
                if mod and mod != "time_service" and not mod.startswith("simturbo_"):
                    if any(h in mod for h in _EXTERNAL_SCHEDULER_MOD_HINTS):
                        return "SFU"
                    return "EXTERNAL"
                if getattr(upd, "__wrapped__", None) is not None:
                    # 兼容先加载与后加载使用 @functools.wraps 的第三方 Mod（EA 原版 TimeService.update 无 __wrapped__）
                    g_mod = str((getattr(upd, "__globals__", None) or {}).get("__name__", "") or "").lower()
                    if not g_mod.startswith("simturbo_"):
                        co_file = str(getattr(getattr(upd, "__code__", None), "co_filename", "") or "").lower()
                        if any(h in g_mod or h in co_file for h in _EXTERNAL_SCHEDULER_MOD_HINTS):
                            return "SFU"
                        return "EXTERNAL"
                if _OUR_TIME_UPDATE is not None:
                    # 即使后加载 Mod 未设置 __wrapped__ 仅拷贝了 __module__，函数身份不同亦立即识破让权
                    return "EXTERNAL"
    return None


def detect_external_unclogger(timeline_cls=None, modules_map=None):
    """
    智能软检测是否存在外部时间轴疏通器（如 Simulation Timeline Unclogger）。
    返回检测到的外部组件标识（如 'Unclogger' / 'EXTERNAL'），未检测到返回 None。
    """
    mods = sys.modules if modules_map is None else modules_map
    for mod_name in tuple(mods.keys()):
        low = str(mod_name).lower()
        for hint in _EXTERNAL_UNCLOGGER_MOD_HINTS:
            if hint in low:
                return "Unclogger"

    cls = _TIMELINE_CLS if timeline_cls is None else timeline_cls
    if cls is not None:
        sim_fn = getattr(cls, "simulate", None)
        if sim_fn is not None and sim_fn is not _OUR_TIMELINE_SIMULATE and sim_fn is not _ORIG_TIMELINE_SIMULATE:
            if not (_OUR_TIMELINE_SIMULATE is None and getattr(sim_fn, "_simturbo_timeline_owned", False)):
                mod = str(getattr(sim_fn, "__module__", "") or "").lower()
                if mod and mod != "scheduling" and not mod.startswith("simturbo_"):
                    if any(h in mod for h in _EXTERNAL_UNCLOGGER_MOD_HINTS):
                        return "Unclogger"
                    return "EXTERNAL"
                if getattr(sim_fn, "__wrapped__", None) is not None:
                    # 兼容先加载与后加载使用 @functools.wraps 的第三方 Mod（EA 原版 Timeline.simulate 无 __wrapped__）
                    g_mod = str((getattr(sim_fn, "__globals__", None) or {}).get("__name__", "") or "").lower()
                    if not g_mod.startswith("simturbo_"):
                        co_file = str(getattr(getattr(sim_fn, "__code__", None), "co_filename", "") or "").lower()
                        if any(h in g_mod or h in co_file for h in _EXTERNAL_UNCLOGGER_MOD_HINTS):
                            return "Unclogger"
                        return "EXTERNAL"
                if _OUR_TIMELINE_SIMULATE is not None:
                    return "EXTERNAL"
    return None


def refresh_coexist_state():
    """刷新软检测让权状态（兼容后加载的外部 Mod）。"""
    global _COEXIST_PACING, _COEXIST_WATCHDOG
    _COEXIST_PACING = detect_external_scheduler()
    _COEXIST_WATCHDOG = detect_external_unclogger()
    return _COEXIST_PACING, _COEXIST_WATCHDOG


def get_coexist_status():
    """返回 (pacing_coexist, watchdog_coexist) 二元组。"""
    return _COEXIST_PACING, _COEXIST_WATCHDOG


def _now_ms(native_mod):
    if native_mod is not None and hasattr(native_mod, "pacing_now_ms"):
        return native_mod.pacing_now_ms()
    return time.monotonic() * 1000.0


def notify_player_burst(duration_ms=1500.0):
    """通知节拍控制器开启玩家主动指令 VIP 爆发窗（暂停期间将延后至恢复播放首帧生效）。"""
    global _PY_BURST_UNTIL, _PY_PENDING_BURST_MS
    native_mod = get_native()
    if native_mod is not None and hasattr(native_mod, "pacing_notify_player_burst"):
        native_mod.pacing_notify_player_burst(float(duration_ms))
        return
    dur = float(duration_ms)
    if not math.isfinite(dur):
        dur = 1500.0
    clamped = max(200.0, min(4000.0, dur))
    if _PY_IS_PAUSED:
        if clamped > _PY_PENDING_BURST_MS:
            _PY_PENDING_BURST_MS = clamped
        return
    now = time.monotonic() * 1000.0
    until = now + clamped
    if until > _PY_BURST_UNTIL:
        _PY_BURST_UNTIL = until


def _py_compute_budget(clock_speed, heap_size, base_ms=33.0):
    global _PY_PACING_BURST, _PY_PACING_PULSE, _PY_PACING_LAST_BUDGET
    global _PY_IS_PAUSED, _PY_PENDING_BURST_MS, _PY_BURST_UNTIL
    safe_base = float(base_ms) if (base_ms is not None and math.isfinite(float(base_ms)) and float(base_ms) > 4.0) else 33.0
    if clock_speed <= 0:
        _PY_IS_PAUSED = True
        b = max(16.0, min(33.0, safe_base))
        _PY_PACING_LAST_BUDGET = b
        return b

    now = time.monotonic() * 1000.0
    if _PY_IS_PAUSED:
        _PY_IS_PAUSED = False
    if _PY_PENDING_BURST_MS > 0.0:
        until = now + _PY_PENDING_BURST_MS
        if until > _PY_BURST_UNTIL:
            _PY_BURST_UNTIL = until
        _PY_PENDING_BURST_MS = 0.0

    if clock_speed == 2:
        min_ms, nom_ms, max_ms = 18.0, 28.0, 38.0
    elif clock_speed == 3:
        min_ms, nom_ms, max_ms = 24.0, 35.0, 46.0
    elif clock_speed >= 4:
        min_ms, nom_ms, max_ms = 30.0, 42.0, 55.0
    else:
        min_ms, nom_ms, max_ms = 14.0, 22.0, 32.0

    if now < _PY_BURST_UNTIL:
        _PY_PACING_BURST += 1
        vip_cap = max(52.0, max_ms + 4.0)
        b = max(nom_ms + 14.0, 42.0)
        if heap_size > 250:
            b = min(b + 4.0, vip_cap)
        if _PY_EWMA_MS > 38.0:
            b = max(36.0, b - (_PY_EWMA_MS - 38.0) * 0.25)
        b = max(34.0, min(vip_cap, b))
    elif _PY_UNFINISHED_STREAK >= 6 and (_PY_UNFINISHED_STREAK % 6) == 0:
        _PY_PACING_PULSE += 1
        b = min(max_ms + 6.0, 60.0)
    else:
        b = nom_ms
        if heap_size > 160:
            b += min(4.0, (heap_size - 160) * 0.02)
        if _PY_UNFINISHED_STREAK > 0:
            b += 2.5 * min(_PY_UNFINISHED_STREAK, 4)
        if _PY_EWMA_MS > nom_ms * 1.15:
            b -= (_PY_EWMA_MS - nom_ms) * 0.35
        b = max(min_ms, min(max_ms, b))

    _PY_PACING_LAST_BUDGET = b
    return b


def _py_record_tick(elapsed_ms, finished, clock_speed=1):
    global _PY_EWMA_MS, _PY_UNFINISHED_STREAK, _PY_PACING_TOTAL, _PY_PACING_UNFINISHED
    global _PY_PACING_LAST_MS, _PY_PACING_PEAK_MS, _PY_IS_PAUSED
    global _PY_PENDING_BURST_MS, _PY_BURST_UNTIL
    if clock_speed <= 0:
        _PY_IS_PAUSED = True
        return
    if _PY_IS_PAUSED:
        _PY_IS_PAUSED = False
        if _PY_PENDING_BURST_MS > 0.0:
            until = time.monotonic() * 1000.0 + _PY_PENDING_BURST_MS
            if until > _PY_BURST_UNTIL:
                _PY_BURST_UNTIL = until
            _PY_PENDING_BURST_MS = 0.0
    raw_ms = float(elapsed_ms)
    ms = min(raw_ms, 5000.0) if (math.isfinite(raw_ms) and raw_ms >= 0.0) else 0.0
    _PY_PACING_TOTAL += 1
    _PY_PACING_LAST_MS = ms
    if ms > _PY_PACING_PEAK_MS:
        _PY_PACING_PEAK_MS = ms
    sample = min(ms, 200.0)
    alpha = 0.22 if sample > _PY_EWMA_MS else 0.12
    _PY_EWMA_MS = _PY_EWMA_MS * (1.0 - alpha) + sample * alpha
    if finished:
        _PY_UNFINISHED_STREAK = 0
    else:
        _PY_PACING_UNFINISHED += 1
        _PY_UNFINISHED_STREAK += 1


def _py_watchdog_eval(tl_id, finished, head_id, sim_now_ticks, elapsed_ms):
    global _PY_WD_EVALS, _PY_WD_TOTAL, _PY_WD_LIVELOCK, _PY_WD_STALL
    _PY_WD_EVALS += 1
    if finished or head_id == 0:
        # 立即释放已完成/短命 sub_timeline 槽位，避免字典无限增长泄漏
        _PY_WD_SLOTS.pop(tl_id, None)
        return 0, 0, 0.0
    raw_ms = float(elapsed_ms)
    safe_ms = min(raw_ms, 1000.0) if (math.isfinite(raw_ms) and raw_ms >= 0.0) else 0.0
    slot = _PY_WD_SLOTS.get(tl_id)
    if slot is not None and slot[0] == head_id and slot[1] == sim_now_ticks:
        slot[2] += 1
        slot[3] += safe_ms
    else:
        slot = [head_id, sim_now_ticks, 1, safe_ms]
        _PY_WD_SLOTS[tl_id] = slot
    st_ticks, st_ms = slot[2], slot[3]
    if st_ticks >= 40:
        _PY_WD_TOTAL += 1
        _PY_WD_LIVELOCK += 1
        _PY_WD_SLOTS.pop(tl_id, None)
        return 1, st_ticks, st_ms
    if st_ticks >= 3 and st_ms >= 2500.0:
        _PY_WD_TOTAL += 1
        _PY_WD_STALL += 1
        _PY_WD_SLOTS.pop(tl_id, None)
        return 2, st_ticks, st_ms
    return 0, st_ticks, st_ms


def _unwrap_partial_callable(fn):
    for _ in range(8):
        if isinstance(fn, functools.partial):
            fn = fn.func
        else:
            break
    return fn


def _inspect_culprit(handle):
    """从卡死的时间轴 ElementHandle 提取肇事元素类名、所属模块与具体函数/交互详情（供 simturbo.diag 溯源）。"""
    try:
        elem = getattr(handle, "element", None)
        target = elem if elem is not None else handle
        cls = type(target)
        elem_type = getattr(cls, "__qualname__", None) or getattr(cls, "__name__", str(cls))
        mod_name = getattr(cls, "__module__", "unknown") or "unknown"
        detail_parts = []

        # 1. 若是 GeneratorElement / SubclassableGeneratorElement：
        #    EA elements.GeneratorElementBase 将运行中生成器保存在 self.generator（无下划线），
        #    GeneratorElement 未启动态将工厂保存在 self.pending_generator；同时兼容自定义 _generator
        gen = getattr(target, "generator", None)
        if gen is None:
            gen = getattr(target, "_generator", None)
        if gen is not None:
            gi_code = getattr(gen, "gi_code", None)
            fn_file_base = ""
            if gi_code is not None:
                fn_name = getattr(gi_code, "co_name", "")
                fn_file = getattr(gi_code, "co_filename", "")
                if fn_file:
                    fn_file_base = fn_file.replace("\\", "/").split("/")[-1]
                detail_parts.append("gen={}({})".format(fn_name, fn_file_base))
            gi_frame = getattr(gen, "gi_frame", None)
            if gi_frame is not None:
                g_mod = gi_frame.f_globals.get("__name__", "")
                if g_mod:
                    mod_name = str(g_mod)
            else:
                pending_fb = getattr(target, "pending_generator", None)
                if pending_fb is not None:
                    p_fn = _unwrap_partial_callable(pending_fb)
                    p_mod = getattr(p_fn, "__module__", None)
                    if p_mod and p_mod not in ("elements", "scheduling"):
                        mod_name = str(p_mod)
                if mod_name in ("elements", "scheduling", "unknown") and fn_file_base:
                    mod_name = str(fn_file_base)
        else:
            pending = getattr(target, "pending_generator", None)
            if pending is not None:
                p_fn = _unwrap_partial_callable(pending)
                p_mod = getattr(p_fn, "__module__", None)
                if p_mod and p_mod not in ("elements", "scheduling"):
                    mod_name = str(p_mod)
                p_name = getattr(p_fn, "__qualname__", None) or getattr(p_fn, "__name__", "")
                p_code = getattr(p_fn, "__code__", None)
                p_file = getattr(p_code, "co_filename", "") if p_code is not None else ""
                if p_file:
                    p_file = p_file.replace("\\", "/").split("/")[-1]
                if p_name or p_file:
                    detail_parts.append("gen={}({})".format(p_name, p_file))

        # 2. 若是 FunctionElement / Callback 包装：提取真实回调函数所属 Mod 模块（自动解包 functools.partial）
        cb = getattr(target, "_callback", None) or getattr(target, "callback", None)
        if cb is not None:
            cb_fn = _unwrap_partial_callable(cb)
            cb_mod = getattr(cb_fn, "__module__", None)
            cb_name = getattr(cb_fn, "__qualname__", None) or getattr(cb_fn, "__name__", "")
            if cb_mod and cb_mod not in ("elements", "scheduling"):
                mod_name = str(cb_mod)
            if cb_name:
                detail_parts.append("cb={}".format(cb_name))

        # 3. 若关联了 Interaction / Sim：提取互动类名
        inter = getattr(target, "_interaction", None) or getattr(target, "interaction", None)
        if inter is not None:
            i_cls = type(inter)
            i_mod = getattr(i_cls, "__module__", None)
            if i_mod and mod_name in ("elements", "scheduling", "interactions.si_state"):
                mod_name = str(i_mod)
            detail_parts.append("si={}".format(getattr(i_cls, "__name__", str(inter))))

        detail = " | ".join(detail_parts) if detail_parts else repr(target)[:120]
        return str(elem_type)[:128], str(mod_name)[:160], str(detail)[:200]
    except Exception:
        return "UnknownElement", "unknown", "inspection_failed"


def _extract_sim_now_ticks(timeline):
    now_obj = getattr(timeline, "now", None)
    if now_obj is None:
        return 0
    abs_fn = getattr(now_obj, "absolute_ticks", None)
    if abs_fn is not None:
        try:
            return int(abs_fn())
        except Exception:
            pass
    try:
        return int(now_obj)
    except Exception:
        return 0


def _make_pacing_update(orig_update, services_mod, ts_logger):
    @functools.wraps(orig_update)
    def _simturbo_time_service_update(self, time_slice=True):
        if not CONFIG.is_active("pacing_controller") or not time_slice:
            return orig_update(self, time_slice=time_slice)

        sim_tl = getattr(self, "sim_timeline", None)
        if sim_tl is None:
            return orig_update(self, time_slice=time_slice)

        tl_id = id(sim_tl)
        if tl_id not in _SEEN_PACING_TL_IDS:
            if len(_SEEN_PACING_TL_IDS) >= 32:
                _SEEN_PACING_TL_IDS.clear()
            _SEEN_PACING_TL_IDS.add(tl_id)
            refresh_coexist_state()

        if _COEXIST_PACING is not None:
            return orig_update(self, time_slice=time_slice)

        # 仅在进入 simulate 之前捕获预算计算异常；一旦开始 simulate 绝不再重跑 orig_update
        try:
            native_mod = get_native()
            clock_svc = services_mod.game_clock_service()
            sim_now = clock_svc.now()
            clock_speed = int(getattr(clock_svc, "clock_speed", 1))
            heap_len = len(sim_tl.heap) if hasattr(sim_tl, "heap") else 0
            base_ms = float(getattr(self, "MAX_TIME_SLICE_MILLISECONDS", 33.0) or 33.0)

            if native_mod is not None and hasattr(native_mod, "pacing_compute_budget"):
                budget_ms = native_mod.pacing_compute_budget(clock_speed, heap_len, base_ms)
            else:
                budget_ms = _py_compute_budget(clock_speed, heap_len, base_ms)
            t0 = _now_ms(native_mod)
        except Exception:
            CONFIG.record_error("pacing_controller")
            return orig_update(self, time_slice=time_slice)

        result = sim_tl.simulate(sim_now, max_time_ms=budget_ms)

        try:
            elapsed_ms = _now_ms(native_mod) - t0
            if native_mod is not None and hasattr(native_mod, "pacing_record_tick"):
                native_mod.pacing_record_tick(elapsed_ms, 1 if result else 0, clock_speed)
            else:
                _py_record_tick(elapsed_ms, bool(result), clock_speed)
        except Exception:
            CONFIG.record_error("pacing_controller")

        if not result and ts_logger is not None and sim_tl.heap:
            ts_logger.debug("Did not finish processing Sim Timeline. Current element: {}", sim_tl.heap[0])

        wall_res = self.wall_clock_timeline.simulate(services_mod.server_clock_service().now())
        if not wall_res and ts_logger is not None and self.wall_clock_timeline.heap:
            ts_logger.error(
                "Too many iterations processing wall-clock Timeline. Likely culprit: {}",
                self.wall_clock_timeline.heap[0],
            )
        return None

    _simturbo_time_service_update._simturbo_timeline_owned = True
    return _simturbo_time_service_update


def _is_handle_due(cand, until):
    cand_when = getattr(cand, "when", None)
    if cand_when is not None and until is not None:
        try:
            if not (cand_when <= until):
                return False, cand_when
        except Exception:
            return False, cand_when
    return True, cand_when


def _peek_due_live_head(heap, until, max_tombstones=256):
    """
    严格对齐 EA scheduling.Timeline.simulate (L185-L195) 的最小堆消费顺序：
    - 热路径 O(1)：先看堆顶 heap[0]，若未到期 (when > until) 因最小堆性质直接返回 None；
      若存活 (element is not None) 直接返回 heap[0]，零分配。
    - 墓碑穿透路径：若堆顶为已到期的惰性墓碑 (element is None 且 when <= until)，
      绝不修改原 self.heap，而是用局部最小堆 frontier 严格按 (when, ix) 堆序穿透展开
      when <= until 的子节点，返回首个真实存活的到期句柄，避免堆顶墓碑致盲 Watchdog。
    """
    n = len(heap)
    if n == 0:
        return None
    first = heap[0]
    first_due, _ = _is_handle_due(first, until)
    if not first_due:
        return None
    if getattr(first, "element", None) is not None:
        return first

    frontier = []

    def _push_child(idx):
        if idx >= n:
            return
        c = heap[idx]
        due, c_when = _is_handle_due(c, until)
        if not due:
            return
        raw_ix = getattr(c, "ix", None)
        has_ix = isinstance(raw_ix, int) and not isinstance(raw_ix, bool)
        key = (
            0 if c_when is not None else 1,
            c_when if c_when is not None else 0,
            0 if has_ix else 1,
            raw_ix if has_ix else idx,
            idx,
        )
        heapq.heappush(frontier, (key, idx, c))

    tombstones = 1
    try:
        _push_child(1)
        _push_child(2)
        while frontier:
            _, idx, cand = heapq.heappop(frontier)
            if getattr(cand, "element", None) is not None:
                return cand
            tombstones += 1
            if tombstones >= max_tombstones:
                return None
            _push_child((idx << 1) + 1)
            _push_child((idx << 1) + 2)
    except Exception:
        return None
    return None


def _make_watchdog_simulate(orig_simulate):
    @functools.wraps(orig_simulate)
    def _simturbo_timeline_simulate(self, until, *args, **kwargs):
        if not CONFIG.is_active("timeline_guard"):
            return orig_simulate(self, until, *args, **kwargs)

        tl_id = id(self)
        if tl_id not in _SEEN_WD_TL_IDS:
            if len(_SEEN_WD_TL_IDS) >= 32:
                _SEEN_WD_TL_IDS.clear()
            _SEEN_WD_TL_IDS.add(tl_id)
            refresh_coexist_state()

        if _COEXIST_WATCHDOG is not None:
            return orig_simulate(self, until, *args, **kwargs)

        native_mod = get_native()
        t0 = _now_ms(native_mod)
        result = orig_simulate(self, until, *args, **kwargs)
        elapsed_ms = _now_ms(native_mod) - t0

        try:
            now_ticks = _extract_sim_now_ticks(self)
            head = None
            head_id = 0
            if not result:
                heap = getattr(self, "heap", None)
                if heap:
                    # 严格对齐 EA Timeline.simulate (L185-L195)：
                    # 仅监控存活(element is not None)且已到期(when <= until)的首个真实待执行句柄；
                    # 若堆顶为已到期惰性墓碑(element is None)，按最小堆序只读穿透而不致盲 Watchdog
                    cand = _peek_due_live_head(heap, until)
                    if cand is not None:
                        head = cand
                        head_id = id(cand)

            if native_mod is not None and hasattr(native_mod, "watchdog_eval_tick"):
                verdict, stuck_ticks, stuck_ms = native_mod.watchdog_eval_tick(
                    tl_id, 1 if result else 0, head_id, now_ticks, elapsed_ms
                )
            else:
                verdict, stuck_ticks, stuck_ms = _py_watchdog_eval(
                    tl_id, bool(result), head_id, now_ticks, elapsed_ms
                )

            if verdict != 0 and head is not None:
                elem_type, mod_name, detail = _inspect_culprit(head)
                if native_mod is not None and hasattr(native_mod, "watchdog_record_culprit"):
                    native_mod.watchdog_record_culprit(
                        int(verdict), elem_type, mod_name, detail, int(stuck_ticks), float(stuck_ms)
                    )
                else:
                    reason_str = "LIVELOCK" if verdict == 1 else "STALL_MS"
                    _PY_WD_RING.append((reason_str, elem_type, mod_name, detail, int(stuck_ticks), float(stuck_ms), time.monotonic()))
                    if len(_PY_WD_RING) > 16:
                        del _PY_WD_RING[0]

                CONFIG.record_stat("watchdog_interventions", 1)
                logger.warn(
                    "[SimTurbo Watchdog] Deterministic zero-progress livelock detected (reason={}, ticks={}, ms={:.1f}); invoking hard_stop on {} [mod={}] ({})",
                    "LIVELOCK" if verdict == 1 else "STALL_MS",
                    stuck_ticks,
                    stuck_ms,
                    elem_type,
                    mod_name,
                    detail,
                )
                try:
                    self.hard_stop(head)
                except Exception:
                    pass
        except Exception:
            CONFIG.record_error("timeline_guard")

        return result

    _simturbo_timeline_simulate._simturbo_timeline_owned = True
    return _simturbo_timeline_simulate


def _make_push_sa_burst_hook(orig_push_sa, source_pie_menu):
    @functools.wraps(orig_push_sa)
    def _simturbo_push_super_affordance(self, *args, **kwargs):
        try:
            if _COEXIST_PACING is None and CONFIG.is_active("pacing_controller"):
                context = args[2] if len(args) >= 3 else kwargs.get("context")
                if context is not None and getattr(context, "source", None) == source_pie_menu and getattr(self, "is_selectable", False):
                    notify_player_burst(1500.0)
        except Exception:
            pass
        return orig_push_sa(self, *args, **kwargs)

    _simturbo_push_super_affordance._simturbo_timeline_owned = True
    return _simturbo_push_super_affordance


def get_pacing_stats():
    """读取节拍控制器遥测 (total, unfinished, bursts, pulses, ewma_ms, last_ms, budget_ms, peak_ms, streak)。"""
    native_mod = get_native()
    if native_mod is not None and hasattr(native_mod, "pacing_get_stats"):
        return native_mod.pacing_get_stats()
    return (
        _PY_PACING_TOTAL,
        _PY_PACING_UNFINISHED,
        _PY_PACING_BURST,
        _PY_PACING_PULSE,
        _PY_EWMA_MS,
        _PY_PACING_LAST_MS,
        _PY_PACING_LAST_BUDGET,
        _PY_PACING_PEAK_MS,
        _PY_UNFINISHED_STREAK,
    )


def get_watchdog_diagnostics():
    """读取死锁卫士诊断 (evals, total, livelock, stall_ms, recent_list)。"""
    native_mod = get_native()
    if native_mod is not None and hasattr(native_mod, "watchdog_get_diagnostics"):
        return native_mod.watchdog_get_diagnostics()
    now = time.monotonic()
    recent = [
        (r[0], r[1], r[2], r[3], r[4], r[5], max(0.0, now - r[6]))
        for r in reversed(_PY_WD_RING)
    ]
    return (_PY_WD_EVALS, _PY_WD_TOTAL, _PY_WD_LIVELOCK, _PY_WD_STALL, recent)


def reset_state():
    """重置节拍器与死锁卫士统计与追踪状态（无视总开关直接清理已加载原生模块）。"""
    global _PY_EWMA_MS, _PY_UNFINISHED_STREAK, _PY_BURST_UNTIL
    global _PY_PENDING_BURST_MS, _PY_IS_PAUSED
    global _PY_PACING_TOTAL, _PY_PACING_UNFINISHED, _PY_PACING_BURST, _PY_PACING_PULSE
    global _PY_PACING_LAST_MS, _PY_PACING_LAST_BUDGET, _PY_PACING_PEAK_MS
    global _PY_WD_EVALS, _PY_WD_TOTAL, _PY_WD_LIVELOCK, _PY_WD_STALL
    native_mod = get_loaded_native()
    if native_mod is not None:
        if hasattr(native_mod, "pacing_reset"):
            native_mod.pacing_reset()
        if hasattr(native_mod, "watchdog_reset"):
            native_mod.watchdog_reset()
    _SEEN_PACING_TL_IDS.clear()
    _SEEN_WD_TL_IDS.clear()
    _PY_EWMA_MS = 8.0
    _PY_UNFINISHED_STREAK = 0
    _PY_BURST_UNTIL = 0.0
    _PY_PENDING_BURST_MS = 0.0
    _PY_IS_PAUSED = False
    _PY_PACING_TOTAL = 0
    _PY_PACING_UNFINISHED = 0
    _PY_PACING_BURST = 0
    _PY_PACING_PULSE = 0
    _PY_PACING_LAST_MS = 0.0
    _PY_PACING_LAST_BUDGET = 22.0
    _PY_PACING_PEAK_MS = 0.0
    _PY_WD_SLOTS.clear()
    _PY_WD_RING.clear()
    _PY_WD_EVALS = 0
    _PY_WD_TOTAL = 0
    _PY_WD_LIVELOCK = 0
    _PY_WD_STALL = 0


def install():
    global _INSTALLED, _TIME_SERVICE_CLS, _ORIG_TIME_UPDATE, _OUR_TIME_UPDATE
    global _TIMELINE_CLS, _ORIG_TIMELINE_SIMULATE, _OUR_TIMELINE_SIMULATE
    global _SIM_CLS, _ORIG_PUSH_SA, _SOURCE_PIE_MENU
    global _COEXIST_PACING, _COEXIST_WATCHDOG
    if _INSTALLED:
        return
    _INSTALLED = True

    # 1. 自适应节拍控制器（自动软检测 SFU v3 / Simulation Lag Fix，存在时 100% 零入侵让权）
    try:
        import services
        import time_service
        ts_cls = time_service.TimeService
        _TIME_SERVICE_CLS = ts_cls
        _COEXIST_PACING = detect_external_scheduler(ts_cls)
        if _COEXIST_PACING is None:
            orig_upd = ts_cls.update
            if not getattr(orig_upd, "_simturbo_timeline_owned", False):
                _ORIG_TIME_UPDATE = orig_upd
                ts_logger = getattr(time_service, "logger", None)
                wrapped_upd = _make_pacing_update(orig_upd, services, ts_logger)
                _OUR_TIME_UPDATE = wrapped_upd
                ts_cls.update = wrapped_upd
        else:
            logger.info(
                "[SimTurbo] External timeline scheduler detected ({}); pacing_controller entering COEXIST mode.",
                _COEXIST_PACING,
            )
    except ImportError:
        pass
    except Exception:
        CONFIG.record_error("pacing_controller")
        logger.exception("[SimTurbo] pacing_controller install failed.")

    # 2. 玩家指令 VIP 爆发窗通知（挂 Sim.push_super_affordance，与全部社区 Mod 零冲突）
    try:
        from interactions.context import InteractionContext
        from sims.sim import Sim
        _SIM_CLS = Sim
        _SOURCE_PIE_MENU = getattr(InteractionContext, "SOURCE_PIE_MENU", None)
        if _SOURCE_PIE_MENU is not None and _COEXIST_PACING is None:
            orig_push = Sim.push_super_affordance
            if not getattr(orig_push, "_simturbo_timeline_owned", False):
                _ORIG_PUSH_SA = orig_push
                Sim.push_super_affordance = _make_push_sa_burst_hook(orig_push, _SOURCE_PIE_MENU)
    except ImportError:
        pass
    except Exception:
        pass

    # 3. 确定性零推进死锁卫士（自动软检测 Simulation Timeline Unclogger，存在时 100% 零入侵让权）
    try:
        import scheduling
        tl_cls = scheduling.Timeline
        _TIMELINE_CLS = tl_cls
        _COEXIST_WATCHDOG = detect_external_unclogger(tl_cls)
        if _COEXIST_WATCHDOG is None:
            orig_sim = tl_cls.simulate
            if not getattr(orig_sim, "_simturbo_timeline_owned", False):
                _ORIG_TIMELINE_SIMULATE = orig_sim
                wrapped_sim = _make_watchdog_simulate(orig_sim)
                _OUR_TIMELINE_SIMULATE = wrapped_sim
                tl_cls.simulate = wrapped_sim
        else:
            logger.info(
                "[SimTurbo] External timeline unclogger detected ({}); timeline_guard entering COEXIST mode.",
                _COEXIST_WATCHDOG,
            )
    except ImportError:
        pass
    except Exception:
        CONFIG.record_error("timeline_guard")
        logger.exception("[SimTurbo] timeline_guard install failed.")

    # 4. 切图卸载时自动清理节拍器与死锁卫士残留槽位
    try:
        import zone
        orig_on_remove = getattr(zone.Zone, "on_remove", None)
        if orig_on_remove is not None and not getattr(orig_on_remove, "_simturbo_timeline_zone_clean", False):
            @functools.wraps(orig_on_remove)
            def _wrapped_zone_on_remove(self, *args, **kwargs):
                try:
                    reset_state()
                except Exception:
                    pass
                return orig_on_remove(self, *args, **kwargs)
            _wrapped_zone_on_remove._simturbo_timeline_zone_clean = True
            zone.Zone.on_remove = _wrapped_zone_on_remove
    except ImportError:
        pass
    except Exception:
        pass

