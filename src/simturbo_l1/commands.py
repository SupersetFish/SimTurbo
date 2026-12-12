# -*- coding: utf-8 -*-
"""
SimTurbo v1.1.0 (C++23 Native) - 游戏内控制台热切换与诊断命令
用法（Ctrl+Shift+C）:
  simturbo.status              查看总开关、v1.1.0 原生引擎状态、节拍器与死锁卫士遥测及统计
  simturbo.diag                查看确定性死锁卫士熔断记录（精准溯源卡死时间轴的坏 Mod / 元素）
  simturbo.l1 on               热开启全部原生加速（并自动切换 Profiler 阶段）
  simturbo.l1 off              热关闭并无损还原全部原版实现（切回 BASELINE 对比）
  simturbo.l1 save_on|save_off 持久化开关到 SimTurbo_L1.cfg
  simturbo.mod <模块> on|off   单独开关子模块
  simturbo.compat              查看本地兼容性检查报告
  simturbo.updates             查看可选更新通知状态（on/off/check/skip/unskip）
  simturbo.topk <数量>         实时调整同款家具保留数量 (1-12)
"""
import sims4.commands

from simturbo_l1 import __version__, autonomy_pruner, cache_accel, hotpath_accel, ini_cache, posture_accel, timeline_engine
from simturbo_l1.config import ALL_MODULE_NAMES, CONFIG
from simturbo_l1.native_bridge import get_native_status
from simturbo_l1.strings import TEXT, tr


def _state(enabled):
    return tr("on" if enabled else "off")


def _module(name, coexist):
    if name in CONFIG.compat_blocked:
        return tr("blocked")
    if name in CONFIG.tripped_modules:
        return tr("tripped")
    if not getattr(CONFIG, name):
        return tr("off")
    if not CONFIG.enabled:
        return tr("masteroff")
    other = dict(zip(("pacing_controller", "timeline_guard"), coexist)).get(name)
    if other is not None:
        return tr("coexist", tr("another") if other == "EXTERNAL" else other)
    if name == "native_l2" and not get_native_status().startswith("LOADED"):
        return tr("failed")
    return tr("on")


def _compat_line():
    data = CONFIG.compat_report
    if not data or "error" in data:
        return tr("missing")
    state = tr("cached" if CONFIG.compat_cached else "full")
    if data.get("passed") == 0 and data.get("disabled"):
        state = tr("missing")
    return tr("passed", data.get("passed", 0)) + "  ·  " + state


def _engine():
    if not CONFIG.enabled:
        return tr("off")
    if CONFIG.compat_blocked.issuperset(ALL_MODULE_NAMES):
        return tr("blocked")
    if get_native_status().startswith("LOADED"):
        return tr("native")
    return tr("fallback") + "  ·  " + _module("native_l2", (None, None))


def _phase(phase):
    key = {"BASELINE": "baseline", "L1_ON": "local", "L1_L2_ON": "native"}.get(phase)
    return tr(key) if key else phase


@sims4.commands.Command("simturbo.help", command_type=sims4.commands.CommandType.Live)
def cmd_help(_connection=None):
    out = sims4.commands.CheatOutput(_connection)
    out("[SimTurbo v{}]  {}".format(__version__, tr("help")))
    for command, key in (("status", "session"), ("compat", "comp"), ("updates status", "updates"),
                         ("modules", "modules"), ("stats", "stats"), ("diag", "timeline_guard"),
                         ("l1 on / off", "session"), ("mod <id> on / off", "modules")):
        out("  simturbo.{}  ·  {}".format(command, tr(key)))
    out("  simturbo.topk 1–12  ·  " + tr("autonomy_pruner"))


@sims4.commands.Command("simturbo.status", command_type=sims4.commands.CommandType.Live)
def cmd_simturbo_status(_connection=None):
    out = sims4.commands.CheatOutput(_connection)
    out("[SimTurbo v{}]  {}  ·  {}".format(__version__, tr("session"), _state(CONFIG.enabled)))
    out("  {}  ·  {}".format(tr("engine"), _engine()))
    out("  {}  ·  {}".format(tr("comp"), _compat_line()))
    if CONFIG.compat_blocked:
        out("  {}  →  simturbo.compat".format(tr("isolated", len(CONFIG.compat_blocked))))
    if CONFIG.tripped_modules:
        out("  {}  →  simturbo.modules".format(tr("tripped")))
    co = timeline_engine.get_coexist_status()
    for name in ("pacing_controller", "timeline_guard"):
        out("  {}  ·  {}".format(tr(name), _module(name, co)))
    out("  {}  →  simturbo.modules / simturbo.stats / simturbo.help".format(tr("details")))


@sims4.commands.Command("simturbo.modules", command_type=sims4.commands.CommandType.Live)
def cmd_modules(_connection=None):
    out = sims4.commands.CheatOutput(_connection)
    out("[SimTurbo]  {}  ·  {}".format(tr("modules"), _state(CONFIG.enabled)))
    co = timeline_engine.get_coexist_status()
    for name in ALL_MODULE_NAMES:
        out("  {}  ·  {}  ({})".format(tr(name), _module(name, co), name))
    out("  {}  ·  simturbo.mod <id> on / off".format(tr("usage")))


@sims4.commands.Command("simturbo.stats", command_type=sims4.commands.CommandType.Live)
def cmd_stats(_connection=None):
    from simturbo_l1 import native_bridge
    out = sims4.commands.CheatOutput(_connection)
    out("[SimTurbo]  {}  ·  {}".format(tr("stats"), _engine()))
    t_cnt, c_cnt, _ = cache_accel.get_patched_counts()
    out("  " + tr("tests", t_cnt, c_cnt))
    out("  " + tr("top", CONFIG.pruner_top_k, CONFIG.pruner_player_top_k))
    out("  {}  ·  {:.1f} ms".format(tr("budget"), CONFIG.npc_autonomy_timeslice_ms))
    total, unfinished, bursts, pulses, avg, _, budget, peak, _ = timeline_engine.get_pacing_stats()
    if total:
        out("  " + tr("timing", avg, budget, peak))
        out("  " + tr("pulses", total, unfinished, bursts, pulses))
    spatial = autonomy_pruner.get_spatial_registry_stats()
    if spatial is not None:
        active, hits, refreshes, dirty = spatial
        out("  " + tr("spatial", active, hits, 100.0 * hits / max(1, hits + refreshes)))
        out("  " + tr("dirty", refreshes, dirty))
    if native_bridge._LOADED_PATH:
        out("  {}  ·  {}".format(tr("dll"), native_bridge._LOADED_PATH))
    elif native_bridge._LOAD_ERROR:
        out("  {}  ·  {}".format(tr("failed"), native_bridge._LOAD_ERROR))
    labels = {"autonomy_objs_pruned": "pruned", "broadcaster_pairs_skipped": "pairs",
              "reservation_empty_fastpaths": "reservations"}
    for key, label in labels.items():
        if key in CONFIG.stats:
            out("  {}  ·  {:,}".format(tr(label), CONFIG.stats[key]))
    out("  {}  →  simturbo.counters".format(tr("raw")))


@sims4.commands.Command("simturbo.counters", command_type=sims4.commands.CommandType.Live)
def cmd_counters(_connection=None):
    out = sims4.commands.CheatOutput(_connection)
    out("[SimTurbo]  " + tr("raw"))
    if not CONFIG.stats:
        out("  " + tr("no_stats"))
    for name, value in sorted(CONFIG.stats.items()):
        out("  {}  ·  {:,}".format(tr(name) if name in TEXT else name, value))


@sims4.commands.Command("simturbo.diag", command_type=sims4.commands.CommandType.Live)
def cmd_simturbo_diag(_connection=None):
    out = sims4.commands.CheatOutput(_connection)
    state = _module("timeline_guard", timeline_engine.get_coexist_status())
    out("[SimTurbo]  {}  ·  {}".format(tr("timeline_guard"), state))
    checks, total, live, stall, recent = timeline_engine.get_watchdog_diagnostics()
    out("  " + tr("diag", checks, total))
    if not recent:
        out("  " + tr("clean"))
        return
    out("  {} {}  ·  {} {}".format(tr("livelock"), live, tr("stall"), stall))
    for idx, (reason, elem, mod, detail, ticks, ms, age) in enumerate(recent, 1):
        label = tr("livelock") if reason == "LIVELOCK" else tr("stall")
        out("  #{}  {}  ·  {}".format(idx, label, tr("event", age, ticks, ms)))
        out("    {}  ·  {} / {}".format(tr("source"), mod, elem))
        if detail:
            out("    " + str(detail))


@sims4.commands.Command("simturbo.l1", command_type=sims4.commands.CommandType.Live)
def cmd_simturbo_l1(action="status", _connection=None):
    out = sims4.commands.CheatOutput(_connection)
    act = str(action).strip().lower()
    if act in ("on", "enable", "1", "true", "save_on"):
        CONFIG.enabled = True
        cache_accel.apply_state()
        hotpath_accel.apply_state()
        _, _, mode = cache_accel.get_patched_counts()
        phase = "L1_L2_ON" if mode == "NATIVE" else "L1_ON"
        switched = CONFIG.notify_profiler_phase(phase)
        out("[SimTurbo]  {}  ·  {}".format(tr("session"), _engine()))
        if switched:
            out("  {}  ·  {}".format(tr("phase"), _phase(phase)))
    elif act in ("off", "disable", "0", "false", "save_off"):
        CONFIG.enabled = False
        cache_accel.apply_state()
        hotpath_accel.apply_state()
        autonomy_pruner.clear_spatial_registry()
        posture_accel.clear_posture_cache()
        ini_cache.clear_ini_cache()
        timeline_engine.reset_state()
        switched = CONFIG.notify_profiler_phase("BASELINE")
        out("[SimTurbo]  {}  ·  {}".format(tr("session"), tr("off")))
        if switched:
            out("  {}  ·  {}".format(tr("phase"), _phase("BASELINE")))
    else:
        if act == "status":
            cmd_simturbo_status(_connection=_connection)
        else:
            out(tr("usage") + "  ·  simturbo.l1 on / off / save_on / save_off")
        return
    if act in ("save_on", "save_off"):
        out("  " + tr("saved" if CONFIG.save() else "savefail", "SimTurbo_L1.cfg"))


@sims4.commands.Command("simturbo.mod", command_type=sims4.commands.CommandType.Live)
def cmd_simturbo_mod(mod_name="", state="", _connection=None):
    out = sims4.commands.CheatOutput(_connection)
    name = str(mod_name).strip().lower()
    st = str(state).strip().lower()
    if name not in ALL_MODULE_NAMES:
        out("{}  ·  {}  →  simturbo.modules".format(tr("unknownmod"), name))
        return
    if st in ("on", "1", "true"):
        if name in CONFIG.compat_blocked:
            out("{}  ·  {}  →  simturbo.compat".format(tr(name), tr("blocked")))
            return
        setattr(CONFIG, name, True)
        CONFIG.tripped_modules.discard(name)
        CONFIG.errors[name] = 0
    elif st in ("off", "0", "false"):
        setattr(CONFIG, name, False)
    else:
        out("{}  ·  simturbo.mod {} on / off".format(tr("usage"), name))
        return
    if name in ("cache_accel", "native_l2"):
        # 切换 native_l2 或 cache_accel 时同步热重建/还原原生缓存描述符
        cache_accel.restore_orig_tests()
        cache_accel.apply_state()
    if name in ("hotpath_accel", "native_l2"):
        hotpath_accel.restore_orig()
        hotpath_accel.apply_state()
    if name in ("autonomy_pruner", "native_l2") and not getattr(CONFIG, name):
        autonomy_pruner.clear_spatial_registry()
    if name == "posture_cache" and not CONFIG.posture_cache:
        posture_accel.clear_posture_cache()
    if name == "ini_cache" and not CONFIG.ini_cache:
        ini_cache.clear_ini_cache()
    if name in ("pacing_controller", "timeline_guard") and not getattr(CONFIG, name):
        timeline_engine.reset_state()
    out("[SimTurbo]  {}  ·  {}".format(tr(name), _state(getattr(CONFIG, name))))
    state = _module(name, timeline_engine.get_coexist_status())
    if state != _state(getattr(CONFIG, name)):
        out("  " + state)


@sims4.commands.Command("simturbo.topk", command_type=sims4.commands.CommandType.Live)
def cmd_simturbo_topk(k: int = 3, _connection=None):
    out = sims4.commands.CheatOutput(_connection)
    val = max(1, min(12, int(k)))
    CONFIG.pruner_top_k = val
    CONFIG.pruner_player_top_k = min(16, val + 1)
    out("[SimTurbo]  " + tr("top", CONFIG.pruner_top_k, CONFIG.pruner_player_top_k))


@sims4.commands.Command("simturbo.compat", command_type=sims4.commands.CommandType.Live)
def cmd_compat(_connection=None):
    out = sims4.commands.CheatOutput(_connection)
    data = CONFIG.compat_report
    out("[SimTurbo]  {}  ·  {}".format(tr("comp"), _compat_line()))
    version = data.get("game")
    if not version or version == "unknown":
        version = tr("unknown")
    if data.get("changed") and data.get("previous") not in (None, "unknown"):
        version = "{} → {}".format(data["previous"], version)
    out("  {}  ·  {}".format(tr("game"), version))
    out("  {}  ·  {}".format(tr("ref"), data.get("reference", tr("unknown"))))
    if CONFIG.compat_blocked:
        out("  " + tr("isolated", len(CONFIG.compat_blocked)))
        if CONFIG.compat_blocked.issuperset(ALL_MODULE_NAMES):
            out("  " + tr("failedcheck"))
        else:
            for name in sorted(CONFIG.compat_blocked):
                out("    {}  ({})".format(tr(name), name))
    mismatches = [x for x in data.get("mismatches", ()) if ".pyc:" in x]
    if mismatches:
        out("  " + tr("differences"))
        for x in mismatches[:5]:
            out("    " + x)
    filename = "SimTurbo_Compatibility.json"
    if data.get("report_write_failed") or "error" in data:
        out("  " + (tr("savefail", filename) if "error" not in data else str(data["error"])))
    elif len(mismatches) > 5:
        out("  " + tr("more", len(mismatches) - 5, filename))
    elif data:
        out("  {}  ·  {}".format(tr("report"), filename))


@sims4.commands.Command("simturbo.updates", command_type=sims4.commands.CommandType.Live)
def cmd_updates(action="status", _connection=None):
    out = sims4.commands.CheatOutput(_connection)
    try:
        from simturbo_l1 import notices
        for line in notices.command(str(action).strip().lower()):
            out(line)
    except Exception as exc:
        out("[SimTurbo]  {}  ·  {}".format(tr("ui_error"), type(exc).__name__))
