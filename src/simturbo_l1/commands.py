# -*- coding: utf-8 -*-
"""
SimTurbo v1.0.0 (C++23 Native) - 游戏内控制台热切换与诊断命令
用法（Ctrl+Shift+C）:
  simturbo.status              查看总开关、v1.0.0 原生引擎状态、节拍器与死锁卫士遥测及统计
  simturbo.diag                查看确定性死锁卫士熔断记录（精准溯源卡死时间轴的坏 Mod / 元素）
  simturbo.l1 on               热开启全部原生加速（并自动切换 Profiler 阶段）
  simturbo.l1 off              热关闭并无损还原全部原版实现（切回 BASELINE 对比）
  simturbo.l1 save_on|save_off 持久化开关到 SimTurbo_L1.cfg
  simturbo.mod <模块> on|off   单独开关子模块
  simturbo.topk <数量>         实时调整同款家具保留数量 (1-12)
"""
import sims4.commands

from simturbo_l1 import autonomy_pruner, cache_accel, hotpath_accel, posture_accel, timeline_engine
from simturbo_l1.config import ALL_MODULE_NAMES, CONFIG
from simturbo_l1.native_bridge import get_native_status


def _format_module_status(mod_name, coexist_pacing, coexist_wd):
    state = "ON" if getattr(CONFIG, mod_name) else "OFF"
    if mod_name in CONFIG.tripped_modules:
        tag = "TRIPPED"
    elif mod_name == "pacing_controller" and coexist_pacing is not None:
        tag = "COEXIST({})".format(coexist_pacing)
    elif mod_name == "timeline_guard" and coexist_wd is not None:
        tag = "COEXIST({})".format(coexist_wd)
    else:
        tag = "OK"
    return "{}={}({})".format(mod_name, state, tag)


@sims4.commands.Command("simturbo.status", command_type=sims4.commands.CommandType.Live)
def cmd_simturbo_status(_connection=None):
    out = sims4.commands.CheatOutput(_connection)
    t_cnt, c_cnt, mode = cache_accel.get_patched_counts()
    coexist_pacing, coexist_wd = timeline_engine.get_coexist_status()
    out("[SimTurbo v1.0.0] Master={} | Native={} | CacheAccel={} (Tests={} / Cached={}) | TopK={}/{} | NpcSlice={}ms".format(
        "ON" if CONFIG.enabled else "OFF",
        get_native_status(),
        mode,
        t_cnt,
        c_cnt,
        CONFIG.pruner_top_k,
        CONFIG.pruner_player_top_k,
        CONFIG.npc_autonomy_timeslice_ms,
    ))
    mods_str = " | ".join(
        _format_module_status(m, coexist_pacing, coexist_wd)
        for m in ALL_MODULE_NAMES
    )
    out("  Modules: {}".format(mods_str))
    p_tot, p_unf, p_burst, p_pulse, p_ewma, p_last, p_budget, p_peak, _ = timeline_engine.get_pacing_stats()
    wd_evals, wd_tot, wd_live, wd_stall, _ = timeline_engine.get_watchdog_diagnostics()
    pacing_tag = "COEXIST({})".format(coexist_pacing) if coexist_pacing else ("ACTIVE" if CONFIG.is_active("pacing_controller") else "OFF")
    wd_tag = "COEXIST({})".format(coexist_wd) if coexist_wd else ("ACTIVE" if CONFIG.is_active("timeline_guard") else "OFF")
    out("  TimelineEngine: Pacing={} (ticks={} | ewma={:.1f}ms | budget={:.1f}ms | peak={:.1f}ms | bursts={} | pulses={}) | Watchdog={} (evals={} | rescued={} [live={}, stall={}])".format(
        pacing_tag, p_tot, p_ewma, p_budget, p_peak, p_burst, p_pulse,
        wd_tag, wd_evals, wd_tot, wd_live, wd_stall,
    ))
    soa_st = autonomy_pruner.get_spatial_registry_stats()
    if soa_st is not None:
        active, hits, refreshes, dirty = soa_st
        total = hits + refreshes
        hit_pct = (hits * 100.0 / total) if total > 0 else 0.0
        out("  SoA Registry: active={} | hits={} ({:.1f}%) | refreshes={} | dirty_marks={}".format(
            active, hits, hit_pct, refreshes, dirty
        ))
    if CONFIG.stats:
        st_str = " | ".join("{}={}".format(k, v) for k, v in sorted(CONFIG.stats.items()))
        out("  Stats: {}".format(st_str))


@sims4.commands.Command("simturbo.diag", command_type=sims4.commands.CommandType.Live)
def cmd_simturbo_diag(_connection=None):
    out = sims4.commands.CheatOutput(_connection)
    _, coexist_wd = timeline_engine.get_coexist_status()
    wd_evals, wd_tot, wd_live, wd_stall, recent = timeline_engine.get_watchdog_diagnostics()
    out("[SimTurbo v1.0.0 Watchdog Diag] State={} | Evals={} | Rescued={} (Livelock={}, StallMs={})".format(
        "COEXIST({})".format(coexist_wd) if coexist_wd else ("ACTIVE" if CONFIG.is_active("timeline_guard") else "OFF"),
        wd_evals, wd_tot, wd_live, wd_stall,
    ))
    if not recent:
        out("  当前会话未检测到任何时间轴零推进活锁（全部模组与原生调度健康运行）。")
        return
    out("  最近熔断记录（按时间倒序，最多保留 16 条）：")
    for idx, rec in enumerate(recent, 1):
        reason, elem_type, mod_name, detail, st_ticks, st_ms, age_sec = rec
        out("  #{:02d} [{}] {:.0f}s前 | mod={} | elem={} | ticks={} ({:.1f}ms) | {}".format(
            idx, reason, age_sec, mod_name, elem_type, st_ticks, st_ms, detail
        ))


@sims4.commands.Command("simturbo.l1", command_type=sims4.commands.CommandType.Live)
def cmd_simturbo_l1(action="status", _connection=None):
    out = sims4.commands.CheatOutput(_connection)
    act = str(action).strip().lower()
    if act in ("on", "enable", "1", "true", "save_on"):
        CONFIG.enabled = True
        hotpath_accel.apply_state()
        cache_accel.apply_state()
        t_cnt, c_cnt, mode = cache_accel.get_patched_counts()
        phase = "L1_L2_ON" if mode == "NATIVE" else "L1_ON"
        switched = CONFIG.notify_profiler_phase(phase)
        if act == "save_on":
            CONFIG.save()
        out("[SimTurbo] 已热开启！（模式={}, 已升级 {} 测试类 + {} 普通缓存函数{}）".format(
            mode, t_cnt, c_cnt,
            "，Profiler 已切换至 " + phase if switched else ""
        ))
    elif act in ("off", "disable", "0", "false", "save_off"):
        CONFIG.enabled = False
        hotpath_accel.apply_state()
        cache_accel.apply_state()
        autonomy_pruner.clear_spatial_registry()
        posture_accel.clear_posture_cache()
        timeline_engine.reset_state()
        switched = CONFIG.notify_profiler_phase("BASELINE")
        if act == "save_off":
            CONFIG.save()
        out("[SimTurbo] 已热关闭并无损还原原版实现。{}".format(
            "Profiler 已切换回 BASELINE 阶段。" if switched else ""
        ))
    else:
        cmd_simturbo_status(_connection=_connection)


@sims4.commands.Command("simturbo.mod", command_type=sims4.commands.CommandType.Live)
def cmd_simturbo_mod(mod_name="", state="", _connection=None):
    out = sims4.commands.CheatOutput(_connection)
    name = str(mod_name).strip().lower()
    st = str(state).strip().lower()
    if name not in ALL_MODULE_NAMES:
        out("[SimTurbo] 未知模块 '{}'，可选: {}".format(name, ", ".join(ALL_MODULE_NAMES)))
        return
    if st in ("on", "1", "true"):
        setattr(CONFIG, name, True)
        CONFIG.tripped_modules.discard(name)
    elif st in ("off", "0", "false"):
        setattr(CONFIG, name, False)
    else:
        out("[SimTurbo] 用法: simturbo.mod {} on|off".format(name))
        return
    if name in ("hotpath_accel", "native_l2"):
        hotpath_accel.restore_orig()
        hotpath_accel.apply_state()
    if name in ("cache_accel", "native_l2"):
        # 切换 native_l2 或 cache_accel 时同步热重建/还原原生缓存描述符
        cache_accel.restore_orig_tests()
        cache_accel.apply_state()
    if name in ("autonomy_pruner", "native_l2") and not getattr(CONFIG, name):
        autonomy_pruner.clear_spatial_registry()
    if name == "posture_cache" and not CONFIG.posture_cache:
        posture_accel.clear_posture_cache()
    out("[SimTurbo] 子模块 {} -> {}（总开关当前为 {}）".format(
        name, "ON" if getattr(CONFIG, name) else "OFF", "ON" if CONFIG.enabled else "OFF"
    ))


@sims4.commands.Command("simturbo.topk", command_type=sims4.commands.CommandType.Live)
def cmd_simturbo_topk(k: int = 3, _connection=None):
    out = sims4.commands.CheatOutput(_connection)
    val = max(1, min(12, int(k)))
    CONFIG.pruner_top_k = val
    CONFIG.pruner_player_top_k = min(16, val + 1)
    out("[SimTurbo] 同款家具保留数量已设为: NPC={} / Player={}".format(
        CONFIG.pruner_top_k, CONFIG.pruner_player_top_k
    ))
