# -*- coding: utf-8 -*-
"""
SimTurbo v1.0.1 (C++23 Native) - 游戏内控制台热切换与诊断命令
用法（Ctrl+Shift+C）:
  simturbo.status              查看总开关、v1.0.1 原生引擎状态、节拍器与死锁卫士遥测及统计
  simturbo.diag                查看确定性死锁卫士熔断记录（精准溯源卡死时间轴的坏 Mod / 元素）
  simturbo.l1 on               热开启全部原生加速（并自动切换 Profiler 阶段）
  simturbo.l1 off              热关闭并无损还原全部原版实现（切回 BASELINE 对比）
  simturbo.l1 save_on|save_off 持久化开关到 SimTurbo_L1.cfg
  simturbo.mod <模块> on|off   单独开关子模块
  simturbo.topk <数量>         实时调整同款家具保留数量 (1-12)
"""
import sims4.commands

from simturbo_l1 import autonomy_pruner, cache_accel, hotpath_accel, ini_cache, posture_accel, timeline_engine
from simturbo_l1.config import ALL_MODULE_NAMES, CONFIG
from simturbo_l1.native_bridge import get_native_status


_LOCALE_TEXT = {
    "en": {
        "diag_clean": "  No zero-progress timeline livelocks detected in this session (all modules and native scheduling healthy).",
        "diag_header": "  Recent interventions (newest first, up to 16 entries):",
        "diag_row": "  #{:02d} [{}] {:.0f}s ago | mod={} | elem={} | ticks={} ({:.1f}ms) | {}",
        "l1_on": "[SimTurbo] Enabled (mode={}, patched {} test classes + {} cached funcs{}).",
        "l1_on_prof": ", profiler -> {}",
        "l1_off": "[SimTurbo] Disabled and restored stock implementations.{}",
        "l1_off_prof": " Profiler switched to BASELINE.",
        "mod_unknown": "[SimTurbo] Unknown module '{}'. Available: {}",
        "mod_usage": "[SimTurbo] Usage: simturbo.mod {} on|off",
        "mod_set": "[SimTurbo] Module {} -> {} (master={}).",
        "topk_set": "[SimTurbo] Top-K identical object retention set to: NPC={} / Player={}.",
    },
    "zh-cn": {
        "diag_clean": "  当前会话未检测到任何时间轴零推进活锁（全部模组与原生调度运行正常）。",
        "diag_header": "  最近熔断记录（按时间倒序，最多保留 16 条）：",
        "diag_row": "  #{:02d} [{}] {:.0f}s前 | mod={} | elem={} | ticks={} ({:.1f}ms) | {}",
        "l1_on": "[SimTurbo] 已热启用（模式={}, 已升级 {} 测试类 + {} 缓存函数{}）。",
        "l1_on_prof": "，Profiler 已切换至 {}",
        "l1_off": "[SimTurbo] 已热关闭并无损还原原版实现。{}",
        "l1_off_prof": " Profiler 已切换回 BASELINE。",
        "mod_unknown": "[SimTurbo] 未知模块 '{}'，可选: {}",
        "mod_usage": "[SimTurbo] 用法: simturbo.mod {} on|off",
        "mod_set": "[SimTurbo] 子模块 {} -> {}（总开关: {}）。",
        "topk_set": "[SimTurbo] 同款家具保留数量已设为: NPC={} / Player={}。",
    },
    "zh-tw": {
        "diag_clean": "  目前工作階段未偵測到任何時間軸零推進活鎖（所有模組與原生排程運作正常）。",
        "diag_header": "  最近熔斷紀錄（依時間倒序，最多保留 16 筆）：",
        "diag_row": "  #{:02d} [{}] {:.0f}秒前 | mod={} | elem={} | ticks={} ({:.1f}ms) | {}",
        "l1_on": "[SimTurbo] 已熱啟用（模式={}, 已升級 {} 測試類別 + {} 快取函式{}）。",
        "l1_on_prof": "，Profiler 已切換至 {}",
        "l1_off": "[SimTurbo] 已熱關閉並無損還原原版實作。{}",
        "l1_off_prof": " Profiler 已切換回 BASELINE。",
        "mod_unknown": "[SimTurbo] 未知模組 '{}'，可用項目: {}",
        "mod_usage": "[SimTurbo] 用法: simturbo.mod {} on|off",
        "mod_set": "[SimTurbo] 子模組 {} -> {}（總開關: {}）。",
        "topk_set": "[SimTurbo] 同款家具保留數量已設為: NPC={} / Player={}。",
    },
    "ja": {
        "diag_clean": "  このセッションではゼロ進行ライブロックは検出されていません（すべて正常稼働中）。",
        "diag_header": "  最近の介入履歴（新しい順、最大 16 件）：",
        "diag_row": "  #{:02d} [{}] {:.0f}秒前 | mod={} | elem={} | ticks={} ({:.1f}ms) | {}",
        "l1_on": "[SimTurbo] 有効化しました（mode={}, テストクラス {} + キャッシュ関数 {}{}）。",
        "l1_on_prof": "、Profiler -> {}",
        "l1_off": "[SimTurbo] 無効化し、標準実装へ無損失で復元しました。{}",
        "l1_off_prof": " Profiler -> BASELINE。",
        "mod_unknown": "[SimTurbo] 不明なモジュール '{}'。指定可能: {}",
        "mod_usage": "[SimTurbo] 使用法: simturbo.mod {} on|off",
        "mod_set": "[SimTurbo] モジュール {} -> {}（master={}）。",
        "topk_set": "[SimTurbo] 同一オブジェクト保持数 (Top-K): NPC={} / Player={}。",
    },
    "ko": {
        "diag_clean": "  현재 세션에서 타임라인 무진행 라이브락이 감지되지 않았습니다 (정상 작동 중).",
        "diag_header": "  최근 개입 기록 (최신순, 최대 16건):",
        "diag_row": "  #{:02d} [{}] {:.0f}초 전 | mod={} | elem={} | ticks={} ({:.1f}ms) | {}",
        "l1_on": "[SimTurbo] 활성화됨 (mode={}, 테스트 클래스 {} + 캐시 함수 {}{}).",
        "l1_on_prof": ", Profiler -> {}",
        "l1_off": "[SimTurbo] 비활성화 및 순정 구현 복원 완료.{}",
        "l1_off_prof": " Profiler -> BASELINE.",
        "mod_unknown": "[SimTurbo] 알 수 없는 모듈 '{}'. 사용 가능: {}",
        "mod_usage": "[SimTurbo] 사용법: simturbo.mod {} on|off",
        "mod_set": "[SimTurbo] 모듈 {} -> {} (master={}).",
        "topk_set": "[SimTurbo] 동일 가구 Top-K 유지 수 설정: NPC={} / Player={}.",
    },
}


def _get_msg(key):
    lang = "en"
    try:
        import services
        raw = str(services.get_locale() or "").strip().lower().replace("_", "-")
        if raw.startswith("zh-tw") or raw.startswith("zh-hk") or raw.startswith("zh-hant"):
            lang = "zh-tw"
        elif raw.startswith("zh"):
            lang = "zh-cn"
        elif raw.startswith("ja"):
            lang = "ja"
        elif raw.startswith("ko"):
            lang = "ko"
    except Exception:
        pass
    return _LOCALE_TEXT.get(lang, _LOCALE_TEXT["en"])[key]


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
    out("[SimTurbo v1.0.1] Master={} | Native={} | CacheAccel={} (Tests={} / Cached={}) | TopK={}/{} | NpcSlice={}ms".format(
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
    out("[SimTurbo v1.0.1 Watchdog Diag] State={} | Evals={} | Rescued={} (Livelock={}, StallMs={})".format(
        "COEXIST({})".format(coexist_wd) if coexist_wd else ("ACTIVE" if CONFIG.is_active("timeline_guard") else "OFF"),
        wd_evals, wd_tot, wd_live, wd_stall,
    ))
    if not recent:
        out(_get_msg("diag_clean"))
        return
    out(_get_msg("diag_header"))
    row_fmt = _get_msg("diag_row")
    for idx, rec in enumerate(recent, 1):
        reason, elem_type, mod_name, detail, st_ticks, st_ms, age_sec = rec
        out(row_fmt.format(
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
        out(_get_msg("l1_on").format(
            mode, t_cnt, c_cnt,
            _get_msg("l1_on_prof").format(phase) if switched else ""
        ))
    elif act in ("off", "disable", "0", "false", "save_off"):
        CONFIG.enabled = False
        hotpath_accel.apply_state()
        cache_accel.apply_state()
        autonomy_pruner.clear_spatial_registry()
        posture_accel.clear_posture_cache()
        ini_cache.clear_ini_cache()
        timeline_engine.reset_state()
        switched = CONFIG.notify_profiler_phase("BASELINE")
        if act == "save_off":
            CONFIG.save()
        out(_get_msg("l1_off").format(
            _get_msg("l1_off_prof") if switched else ""
        ))
    else:
        cmd_simturbo_status(_connection=_connection)


@sims4.commands.Command("simturbo.mod", command_type=sims4.commands.CommandType.Live)
def cmd_simturbo_mod(mod_name="", state="", _connection=None):
    out = sims4.commands.CheatOutput(_connection)
    name = str(mod_name).strip().lower()
    st = str(state).strip().lower()
    if name not in ALL_MODULE_NAMES:
        out(_get_msg("mod_unknown").format(name, ", ".join(ALL_MODULE_NAMES)))
        return
    if st in ("on", "1", "true"):
        setattr(CONFIG, name, True)
        CONFIG.tripped_modules.discard(name)
        CONFIG.errors[name] = 0
    elif st in ("off", "0", "false"):
        setattr(CONFIG, name, False)
    else:
        out(_get_msg("mod_usage").format(name))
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
    if name == "ini_cache" and not CONFIG.ini_cache:
        ini_cache.clear_ini_cache()
    if name in ("pacing_controller", "timeline_guard") and not getattr(CONFIG, name):
        timeline_engine.reset_state()
    out(_get_msg("mod_set").format(
        name, "ON" if getattr(CONFIG, name) else "OFF", "ON" if CONFIG.enabled else "OFF"
    ))


@sims4.commands.Command("simturbo.topk", command_type=sims4.commands.CommandType.Live)
def cmd_simturbo_topk(k: int = 3, _connection=None):
    out = sims4.commands.CheatOutput(_connection)
    val = max(1, min(12, int(k)))
    CONFIG.pruner_top_k = val
    CONFIG.pruner_player_top_k = min(16, val + 1)
    out(_get_msg("topk_set").format(
        CONFIG.pruner_top_k, CONFIG.pruner_player_top_k
    ))
