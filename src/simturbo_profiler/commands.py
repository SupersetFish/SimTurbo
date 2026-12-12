# -*- coding: utf-8 -*-
"""
SimTurbo Profiler (L0) - 游戏内控制台命令
用法（Ctrl+Shift+C）:
  simprof.status         查看当前实时性能摘要
  simprof.dump           立即把完整报告写入文档目录 SimTurbo_Reports
  simprof.mark <标签>    切换一个新采样阶段（如对比不同地段或开关 L1）
  simprof.cprof [秒数]   启动 C 级 _lsprof 真火焰图深度采样（默认 15 秒）
  simprof.reset          清空统计重新计数
"""
import sims4.commands

from simturbo_profiler.hooks import finish_cprofile_if_due, start_cprofile
from simturbo_profiler.metrics import STORE, write_report_file


@sims4.commands.Command("simprof.status", command_type=sims4.commands.CommandType.Live)
def cmd_simprof_status(_connection=None):
    out = sims4.commands.CheatOutput(_connection)
    pm = STORE.current
    sec = pm.elapsed_sec()
    avg = (pm.active_total_ms / pm.active_frames) if pm.active_frames else 0.0
    over33 = sum(pm.buckets[5:])
    over33_pct = (100.0 * over33 / pm.active_frames) if pm.active_frames else 0.0
    out("[SimTurbo Profiler] Phase={} | {:.0f}s | Frames={} | Avg={:.2f}ms | Max={:.1f}ms | P95={} | >=33ms={:.1f}%".format(
        pm.name, sec, pm.active_frames, avg, pm.active_max_ms,
        pm.percentile_bucket_ms(0.95), over33_pct
    ))
    out("  Objects={} Sims={} | CacheClears={:.1f}/s (blocked={}) | Spikes(>=40ms)={}".format(
        STORE.last_lot_objs, STORE.last_sim_count,
        pm.cache_clear_total / sec, pm.cache_clear_blocked, len(pm.spikes)
    ))
    if pm.subsystems:
        top3 = sorted(pm.subsystems.items(), key=lambda kv: kv[1].total_ms, reverse=True)[:4]
        s = " | ".join("{}={:.0f}ms".format(k, v.total_ms) for k, v in top3)
        out("  Top Subsystems: {}".format(s))


@sims4.commands.Command("simprof.dump", command_type=sims4.commands.CommandType.Live)
def cmd_simprof_dump(_connection=None):
    out = sims4.commands.CheatOutput(_connection)
    try:
        finish_cprofile_if_due(force=True)
        latest, archived = write_report_file(STORE, archive=True)
        out("[SimTurbo Profiler] 报告已保存:")
        out("  Latest: {}".format(latest))
        if archived:
            out("  Archive: {}".format(archived))
    except Exception as e:
        out("[SimTurbo Profiler] 写报告失败: {}".format(e))


@sims4.commands.Command("simprof.mark", command_type=sims4.commands.CommandType.Live)
def cmd_simprof_mark(label="MARK", _connection=None):
    out = sims4.commands.CheatOutput(_connection)
    pm = STORE.switch_phase(str(label).strip() or "MARK")
    out("[SimTurbo Profiler] 已切换至新阶段: {}".format(pm.name))


@sims4.commands.Command("simprof.cprof", command_type=sims4.commands.CommandType.Live)
def cmd_simprof_cprof(seconds: float = 15.0, _connection=None):
    out = sims4.commands.CheatOutput(_connection)
    sec = max(3.0, min(60.0, float(seconds)))
    ok, msg = start_cprofile(sec)
    out("[SimTurbo Profiler] {}".format(msg))


@sims4.commands.Command("simprof.reset", command_type=sims4.commands.CommandType.Live)
def cmd_simprof_reset(_connection=None):
    out = sims4.commands.CheatOutput(_connection)
    STORE.reset_all(STORE.current.name)
    out("[SimTurbo Profiler] 统计已重置（当前阶段: {}）。".format(STORE.current.name))
