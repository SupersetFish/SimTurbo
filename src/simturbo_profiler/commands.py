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


def language():
    """Game locale order: English, 简体中文, 繁體中文, 日本語, 한국어."""
    try:
        import services
        code = str(services.get_locale() or "").strip().lower().replace("_", "-")
    except Exception:
        return 0
    if code.startswith(("zh-tw", "zh-hk", "zh-mo", "zh-hant", "zh-cht")):
        return 2
    return 1 if code.startswith("zh") else 3 if code.startswith("ja") else 4 if code.startswith("ko") else 0


def tr(key, *args):
    return TEXT[key][language()].format(*args)


TEXT = {
    "phase": ("Phase", "采样阶段", "取樣階段", "計測区間", "측정 구간"),
    "baseline": ("Base game", "原版基线", "原版基準", "標準状態", "기본 게임"),
    "native": ("Native C++", "C++ 原生加速", "C++ 原生加速", "C++ ネイティブ", "C++ 네이티브"),
    "local": ("Python only", "仅 Python 加速", "僅 Python 加速", "Python のみ", "Python만 사용"),
    "frames": ("{:.0f}s elapsed · {:,} active frames", "已采样 {:.0f} 秒 · 有效帧 {:,}", "已取樣 {:.0f} 秒 · 有效幀 {:,}", "計測 {:.0f} 秒 · 有効フレーム {:,}", "측정 {:.0f}초 · 유효 프레임 {:,}"),
    "timing": ("Average {:.2f} ms · peak {:.1f} ms", "平均耗时 {:.2f} ms · 峰值 {:.1f} ms", "平均耗時 {:.2f} ms · 峰值 {:.1f} ms", "平均 {:.2f} ms · 最大 {:.1f} ms", "평균 {:.2f} ms · 최대 {:.1f} ms"),
    "long": ("Frames ≥33 ms · {:.1f}%", "耗时 ≥33 ms 的帧占 {:.1f}%", "耗時 ≥33 ms 的幀佔 {:.1f}%", "33 ms 以上の割合 {:.1f}%", "33 ms 이상 프레임 {:.1f}%"),
    "lot": ("Objects {:,} · Sims {:,}", "地段物体 {:,} · 市民 {:,}", "地段物件 {:,} · 市民 {:,}", "オブジェクト {:,} · シム {:,}", "물체 {:,} · 심 {:,}"),
    "cache": ("Cache clears {:.1f}/s · blocked {:,}", "缓存清空 {:.1f} 次/秒 · 已拦截 {:,} 次", "快取清除 {:.1f} 次/秒 · 已攔截 {:,} 次", "キャッシュ消去 {:.1f} 回/秒 · 抑止 {:,} 回", "캐시 초기화 초당 {:.1f}회 · 차단 {:,}회"),
    "spikes": ("Recorded spikes ≥40 ms · {}", "记录到的 ≥40 ms 卡顿 · {} 次", "記錄到的 ≥40 ms 停頓 · {} 次", "記録した 40 ms 以上の遅延 · {} 回", "기록된 40 ms 이상 지연 · {}회"),
    "heavy": ("Highest cumulative times", "累计耗时最高的部分", "累計耗時最高的部分", "累積時間の上位項目", "누적 시간이 가장 긴 항목"),
    "empty": ("No active frames yet. Resume the game to collect samples.", "暂无有效帧，请让游戏运行一会儿再查看。", "尚無有效幀，請讓遊戲運行一會再查看。", "有効なフレームがありません。ゲームを進めてください。", "유효한 프레임이 없습니다. 게임을 잠시 진행하세요."),
    "saved": ("Report saved", "报告已保存", "報告已儲存", "レポートを保存しました", "보고서 저장 완료"),
    "archive": ("Archive", "存档副本", "封存副本", "アーカイブ", "보관본"),
    "failed": ("Could not save report", "报告写入失败", "報告寫入失敗", "保存に失敗しました", "보고서 저장 실패"),
    "mark": ("New phase", "开始新阶段", "開始新階段", "新しい計測区間", "새 측정 구간"),
    "busy": ("Sampling · {:.1f}s left", "正在采样 · 剩余 {:.1f} 秒", "正在取樣 · 剩餘 {:.1f} 秒", "計測中 · 残り {:.1f} 秒", "측정 중 · {:.1f}초 남음"),
    "start": ("Profiling for {:.0f}s. Keep playing.", "开始深度采样，接下来 {:.0f} 秒请正常游玩。", "開始深度取樣，接下來 {:.0f} 秒請正常遊玩。", "{:.0f} 秒間計測します。そのままプレイしてください。", "{:.0f}초 동안 측정합니다. 평소처럼 플레이하세요."),
    "error": ("Could not start profiling. Check other profilers.", "启动采样失败，请检查其他分析器是否在运行。", "啟動取樣失敗，請檢查其他分析工具是否執行中。", "計測を開始できません。他のプロファイラーを確認してください。", "측정을 시작할 수 없습니다. 다른 분석 도구를 확인하세요."),
    "reset": ("Counters reset", "统计已清零", "統計已歸零", "統計をリセットしました", "통계 초기화 완료"),
}


def phase_label(name):
    key = {"BASELINE": "baseline", "L1_ON": "local", "L1_L2_ON": "native"}.get(name)
    return tr(key) if key else name


@sims4.commands.Command("simprof.status", command_type=sims4.commands.CommandType.Live)
def cmd_simprof_status(_connection=None):
    out = sims4.commands.CheatOutput(_connection)
    pm = STORE.current
    seconds = pm.elapsed_sec()
    out("[SimTurbo Profiler]  {}  ·  {}".format(tr("phase"), phase_label(pm.name)))
    if not pm.active_frames:
        out("  " + tr("empty"))
        return
    out("  " + tr("frames", seconds, pm.active_frames))
    out("  " + tr("timing", pm.active_total_ms / pm.active_frames, pm.active_max_ms))
    out("  P95 {}  ·  P99 {}".format(pm.percentile_bucket_ms(0.95), pm.percentile_bucket_ms(0.99)))
    out("  " + tr("long", 100.0 * sum(pm.buckets[5:]) / pm.active_frames))
    out("  " + tr("spikes", len(pm.spikes)))
    out("  " + tr("lot", STORE.last_lot_objs, STORE.last_sim_count))
    out("  " + tr("cache", pm.cache_clear_total / seconds, pm.cache_clear_blocked))
    if pm.subsystems:
        out("  " + tr("heavy"))
        for rank, (name, sample) in enumerate(sorted(pm.subsystems.items(), key=lambda x: -x[1].total_ms)[:4], 1):
            out("    {}. {}  ·  {:,.1f} ms".format(rank, name, sample.total_ms))


@sims4.commands.Command("simprof.dump", command_type=sims4.commands.CommandType.Live)
def cmd_simprof_dump(_connection=None):
    out = sims4.commands.CheatOutput(_connection)
    try:
        finish_cprofile_if_due(force=True)
        latest, archived = write_report_file(STORE, archive=True)
        out("[SimTurbo Profiler]  " + tr("saved"))
        out("  " + str(latest))
        if archived:
            out("  {}  ·  {}".format(tr("archive"), archived))
    except Exception as exc:
        out("[SimTurbo Profiler]  {}  ·  {}".format(tr("failed"), exc))


@sims4.commands.Command("simprof.mark", command_type=sims4.commands.CommandType.Live)
def cmd_simprof_mark(label="MARK", _connection=None):
    out = sims4.commands.CheatOutput(_connection)
    pm = STORE.switch_phase(str(label).strip() or "MARK")
    out("[SimTurbo Profiler]  {}  ·  {}".format(tr("mark"), pm.name))


@sims4.commands.Command("simprof.cprof", command_type=sims4.commands.CommandType.Live)
def cmd_simprof_cprof(seconds: float = 15.0, _connection=None):
    import time
    out = sims4.commands.CheatOutput(_connection)
    sec = max(3.0, min(60.0, float(seconds)))
    if STORE.cprof_obj is not None:
        msg = tr("busy", max(0.0, STORE.cprof_end_wall - time.perf_counter()))
    else:
        try:
            ok, _ = start_cprofile(sec)
            msg = tr("start", sec) if ok else tr("error")
        except Exception:
            msg = tr("error")
    out("[SimTurbo Profiler]  " + msg)


@sims4.commands.Command("simprof.reset", command_type=sims4.commands.CommandType.Live)
def cmd_simprof_reset(_connection=None):
    out = sims4.commands.CheatOutput(_connection)
    STORE.reset_all(STORE.current.name)
    out("[SimTurbo Profiler]  {}  ·  {}".format(tr("reset"), phase_label(STORE.current.name)))
