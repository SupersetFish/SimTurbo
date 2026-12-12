# -*- coding: utf-8 -*-
"""
SimTurbo L3.0 Module 13: 玩家优先帧预算调度器 (Frame Budget Governor)
=============================================================================
基于 54 分钟实机遥测报告的精准治理（零重叠 SFU v3 钩子，不触碰 AutonomyService._register /
_execute_request_gen / TimeService）：

1. 玩家 VIP 0 延迟通道（Player-First Queue Promotion）：
   - EA 原版 AutonomyService.queue 为纯 FIFO 列表，高负载地段（20+ NPC 高中/酒吧）下，
     玩家当前操控的小人请求会被排在 20 个 NPC 末尾苦等 1~2 秒。
   - 我们在 FullAutonomy._run_gen 切入/收尾时检查队列，将可操控/活跃玩家小人自动提拔到队首，
     绝不更改队列内容或丢弃任何 NPC 请求。
2. NPC 后台自主性自适应帧切片（NPC Adaptive Timeslice）：
   - 仅当 `timeslice` 已为正浮点数（即 EA 原生异步时间片模式）且目标为非玩家 NPC 时，
     将单次帧切片上限钳制在 `CONFIG.npc_autonomy_timeslice_ms`（默认 10 ms），
     将 100~148 ms 的 NPC 突发帧尖峰平滑摊平到相邻帧，同时保持玩家小人全速无损通过；
   - 当 `timeslice is None`（同步调用如 find_best_action）时原样透传，绝不破坏同步契约。
"""
import functools

from simturbo_l1.config import CONFIG

_INSTALLED = False


def _is_player_sim(sim):
    """安全判断 sim 是否为玩家家庭可操控小人。"""
    if sim is None:
        return False
    try:
        if getattr(sim, "is_selectable", False):
            return True
        sim_info = getattr(sim, "sim_info", None)
        if sim_info is not None and getattr(sim_info, "is_selectable", False):
            return True
    except Exception:
        pass
    return False


def promote_player_in_autonomy_queue(queue):
    """
    若队首为非玩家 NPC 而队列后段存在玩家可操控小人请求，将其提拔到队首（保持其他请求相对顺序）。
    返回 True 表示发生了提拔。
    """
    if queue is None:
        return False
    n = len(queue)
    if n < 2:
        return False
    first = queue[0]
    if _is_player_sim(getattr(first, "sim", None)):
        return False
    for i in range(1, n):
        req = queue[i]
        if _is_player_sim(getattr(req, "sim", None)):
            queue.insert(0, queue.pop(i))
            return True
    return False


def compute_effective_timeslice(sim, timeslice, npc_cap_ms=None):
    """
    计算玩家优先的生效时间片（秒）：
    - 同步调用（timeslice is None 或 <= 0）原样透传；
    - 玩家可操控小人享受 0 延迟全速通道，原样透传；
    - 非玩家 NPC 钳制到温和的单帧预算上限（默认 10 ms），削平单帧突发尖峰。
    """
    if timeslice is None:
        return None
    try:
        ts_val = float(timeslice)
    except Exception:
        return timeslice
    if ts_val <= 0.0:
        return timeslice
    if _is_player_sim(sim):
        return timeslice
    cap_ms = float(CONFIG.npc_autonomy_timeslice_ms if npc_cap_ms is None else npc_cap_ms)
    cap_sec = max(0.004, min(0.050, cap_ms / 1000.0))
    if ts_val > cap_sec:
        return cap_sec
    return timeslice


def _try_promote_global_queue():
    try:
        import services
        svc = services.autonomy_service()
        if svc is None:
            return False
        q = getattr(svc, "queue", None)
        if isinstance(q, list) and promote_player_in_autonomy_queue(q):
            CONFIG.record_stat("governor_player_promoted", 1)
            return True
    except Exception:
        pass
    return False


def install():
    global _INSTALLED
    if _INSTALLED:
        return
    _INSTALLED = True

    from autonomy.autonomy_modes import FullAutonomy

    orig_run_gen = FullAutonomy._run_gen
    if getattr(orig_run_gen, "_simturbo_frame_governor", False):
        return

    @functools.wraps(orig_run_gen)
    def _governed_full_autonomy_run_gen(self, timeline, timeslice=None, *args, **kwargs):
        if not CONFIG.is_active("frame_governor"):
            return (yield from orig_run_gen(self, timeline, timeslice, *args, **kwargs))

        eff_ts = timeslice
        try:
            sim = getattr(self, "_sim", None)
            eff_ts = compute_effective_timeslice(sim, timeslice)
            if eff_ts is not timeslice:
                CONFIG.record_stat("governor_npc_sliced", 1)
            _try_promote_global_queue()
        except Exception:
            CONFIG.record_error("frame_governor")
            eff_ts = timeslice

        try:
            return (yield from orig_run_gen(self, timeline, eff_ts, *args, **kwargs))
        finally:
            _try_promote_global_queue()

    _governed_full_autonomy_run_gen._simturbo_frame_governor = True
    _governed_full_autonomy_run_gen._simturbo_orig = orig_run_gen
    FullAutonomy._run_gen = _governed_full_autonomy_run_gen
