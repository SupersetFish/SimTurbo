# -*- coding: utf-8 -*-
"""
SimTurbo L1 Module 4: 远距离背景路人 NPC 动态 LOD 降频
Hook 点: AutonomyComponent._create_full_autonomy_alarm (完全避开 SFU v3 / SFURetryBreather 校验链)

原理:
  大高中/社区地段常有 20-30 名背景路人同时刷自主思考。
  本模块对玩家操控家庭成员完全不介入；仅对离当前活跃主角较远的非玩家家庭 NPC，
  将其下一次自主思考闹钟延迟平滑放大 1.8x~2.4x（上限封顶 45 模拟分钟，且绝不缩短原本更长的延迟）。
"""
import functools

from simturbo_l1.config import CONFIG

_INSTALLED = False


def _extract_xz(obj):
    pos = getattr(obj, "position", None)
    if pos is None:
        return None, None
    z = getattr(pos, "z", None)
    if z is not None:
        return pos.x, z
    return pos.x, getattr(pos, "y", 0.0)


def compute_lod_timespan(owner, active_sim, orig_timespan, create_time_span_fn, timespan_cls):
    """纯函数计算 LOD 调整后的 TimeSpan（便于单元测试）。返回 (new_ts, throttled_bool)。"""
    if owner is None or active_sim is None or owner is active_sim:
        return orig_timespan, False

    # 玩家可控家庭成员及同家庭宠物/婴儿等成员一律绝不降频
    if getattr(owner, "is_selectable", False):
        return orig_timespan, False
    owner_hh = getattr(owner, "household_id", None)
    active_hh = getattr(active_sim, "household_id", None)
    if owner_hh and active_hh and owner_hh == active_hh:
        return orig_timespan, False

    # 正在执行玩家指派交互的 NPC 不降频
    queue = getattr(owner, "queue", None)
    if queue is not None:
        running = getattr(queue, "running", None)
        if running is not None and getattr(running, "is_user_directed", False):
            return orig_timespan, False

    ox, oz = _extract_xz(owner)
    ax, az = _extract_xz(active_sim)
    if ox is None or ax is None:
        return orig_timespan, False

    dx = ox - ax
    dz = oz - az
    dist_sq = dx * dx + dz * dz

    near_d = CONFIG.npc_lod_near_dist
    far_d = CONFIG.npc_lod_far_dist
    same_level = (getattr(owner, "level", 0) == getattr(active_sim, "level", 0))

    mult = 1.0
    if dist_sq >= (far_d * far_d):
        mult = CONFIG.npc_lod_far_mult
    elif dist_sq >= (near_d * near_d):
        mult = CONFIG.npc_lod_near_mult
    elif (not same_level) and dist_sq >= ((near_d * 0.72) ** 2):
        mult = CONFIG.npc_lod_near_mult

    if mult <= 1.0:
        return orig_timespan, False

    orig_ticks = orig_timespan.in_ticks()
    if orig_ticks <= 0:
        return orig_timespan, False

    max_ticks = create_time_span_fn(minutes=CONFIG.npc_lod_max_minutes).in_ticks()
    # 若原本延迟（例如 SFURetryBreather 算出来的喘息延迟）已经大于等于上限，原样尊重不缩短
    if orig_ticks >= max_ticks:
        return orig_timespan, False

    new_ticks = int(orig_ticks * mult)
    if new_ticks > max_ticks:
        new_ticks = max_ticks
    if new_ticks <= orig_ticks:
        return orig_timespan, False

    return timespan_cls(new_ticks), True


def install():
    global _INSTALLED
    if _INSTALLED:
        return
    _INSTALLED = True

    import services
    from date_and_time import TimeSpan, create_time_span
    from autonomy.autonomy_component import AutonomyComponent

    orig = AutonomyComponent._create_full_autonomy_alarm
    if getattr(orig, "_simturbo_l1_lod", False):
        return

    @functools.wraps(orig)
    def _lod_create_full_autonomy_alarm(self, time_until_trigger, *args, **kwargs):
        if CONFIG.is_active("npc_lod") and time_until_trigger is not None:
            try:
                active_sim = services.get_active_sim()
                owner = getattr(self, "owner", None)
                new_ts, throttled = compute_lod_timespan(
                    owner, active_sim, time_until_trigger, create_time_span, TimeSpan
                )
                if throttled:
                    time_until_trigger = new_ts
                    CONFIG.record_stat("npc_lod_throttled", 1)
            except Exception:
                CONFIG.record_error("npc_lod")
        return orig(self, time_until_trigger, *args, **kwargs)

    _lod_create_full_autonomy_alarm._simturbo_l1_lod = True
    _lod_create_full_autonomy_alarm._simturbo_l1_orig = orig
    AutonomyComponent._create_full_autonomy_alarm = _lod_create_full_autonomy_alarm
