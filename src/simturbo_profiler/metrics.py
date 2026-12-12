# -*- coding: utf-8 -*-
"""
SimTurbo Profiler (L0) - 低开销实机帧耗时与子系统分账统计器
"""
import collections
import datetime
import math
import os
import sys
import time

# 帧耗时直方图分桶边界 (毫秒)
FRAME_BUCKET_BOUNDS_MS = (2.0, 5.0, 10.0, 16.0, 33.0, 50.0, 100.0, 250.0, 500.0)
FRAME_BUCKET_LABELS = (
    "<2ms", "2-5ms", "5-10ms", "10-16ms", "16-33ms",
    "33-50ms", "50-100ms", "100-250ms", "250-500ms", ">=500ms"
)

SPIKE_THRESHOLD_MS = 40.0
MAX_SPIKES = 60
CACHE_CALLER_SAMPLE_MASK = 31  # 每 32 次 clear_all_caches 采样 1 次调用栈，几乎 0 开销


class SubsysStat(object):
    __slots__ = ("calls", "total_ms", "max_ms", "over_10ms")

    def __init__(self):
        self.calls = 0
        self.total_ms = 0.0
        self.max_ms = 0.0
        self.over_10ms = 0

    def record(self, dt_ms):
        self.calls += 1
        self.total_ms += dt_ms
        if dt_ms > self.max_ms:
            self.max_ms = dt_ms
        if dt_ms >= 10.0:
            self.over_10ms += 1


class PhaseMetrics(object):
    """单个采样阶段（如 BASELINE / L1_ON）的完整性能账本。"""

    def __init__(self, name):
        self.name = name
        self.start_wall = time.perf_counter()
        self.start_ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.end_wall = None

        # Zone.update 帧统计（区分运行态与暂停态）
        self.active_frames = 0
        self.paused_frames = 0
        self.active_total_ms = 0.0
        self.active_max_ms = 0.0
        self.buckets = [0] * len(FRAME_BUCKET_LABELS)

        # 按倍速分桶: speed_name -> [frames, total_ms, max_ms]
        self.speed_stats = {}

        # 子系统分账
        self.subsystems = {}

        # clear_all_caches 爆破统计
        self.cache_clear_total = 0
        self.cache_clear_forced = 0
        self.cache_clear_blocked = 0
        self.cache_clear_callers = collections.Counter()

        # 自主对象扫描统计
        self.autonomy_reqs = 0
        self.autonomy_objs_raw = 0
        self.autonomy_objs_yielded = 0
        self.autonomy_objs_max = 0

        # L1 加速专属计数器（由 L1 可选回写）
        self.l1_counters = collections.Counter()

        # 卡顿毛刺队列
        self.spikes = collections.deque(maxlen=MAX_SPIKES)

    def get_subsys(self, name):
        st = self.subsystems.get(name)
        if st is None:
            st = SubsysStat()
            self.subsystems[name] = st
        return st

    def record_frame(self, dt_ms, is_paused, speed_label, lot_objs, sim_count, frame_subsys_ms):
        if is_paused:
            self.paused_frames += 1
            return

        self.active_frames += 1
        self.active_total_ms += dt_ms
        if dt_ms > self.active_max_ms:
            self.active_max_ms = dt_ms

        # 线性小循环分桶（9 次比较，比 bisect 函数调用更快）
        idx = len(FRAME_BUCKET_BOUNDS_MS)
        for i, b in enumerate(FRAME_BUCKET_BOUNDS_MS):
            if dt_ms < b:
                idx = i
                break
        self.buckets[idx] += 1

        sp = self.speed_stats.get(speed_label)
        if sp is None:
            self.speed_stats[speed_label] = [1, dt_ms, dt_ms]
        else:
            sp[0] += 1
            sp[1] += dt_ms
            if dt_ms > sp[2]:
                sp[2] = dt_ms

        if dt_ms >= SPIKE_THRESHOLD_MS:
            ts = datetime.datetime.now().strftime("%H:%M:%S")
            top_sub = ""
            if frame_subsys_ms:
                best_k = max(frame_subsys_ms, key=frame_subsys_ms.get)
                top_sub = "{}={:.1f}ms".format(best_k, frame_subsys_ms[best_k])
            self.spikes.append((ts, dt_ms, speed_label, lot_objs, sim_count, top_sub))

    def record_subsys(self, name, dt_ms):
        self.get_subsys(name).record(dt_ms)

    def record_cache_clear(self, force, blocked=False):
        if blocked:
            self.cache_clear_blocked += 1
            return
        self.cache_clear_total += 1
        if force:
            self.cache_clear_forced += 1
        if (self.cache_clear_total & CACHE_CALLER_SAMPLE_MASK) == 1:
            caller = _sample_caller(depth=3)
            self.cache_clear_callers[caller] += 1

    def record_autonomy_objects(self, raw_count, yielded_count):
        self.autonomy_reqs += 1
        self.autonomy_objs_raw += raw_count
        self.autonomy_objs_yielded += yielded_count
        if yielded_count > self.autonomy_objs_max:
            self.autonomy_objs_max = yielded_count

    def record_l1_counter(self, key, delta=1):
        if delta:
            self.l1_counters[key] += delta

    def elapsed_sec(self):
        end = self.end_wall if self.end_wall is not None else time.perf_counter()
        return max(0.001, end - self.start_wall)

    def percentile_bucket_ms(self, pct):
        if self.active_frames <= 0:
            return "<2ms"
        target = max(1, int(math.ceil(self.active_frames * pct)))
        acc = 0
        for i, cnt in enumerate(self.buckets):
            acc += cnt
            if acc >= target:
                return FRAME_BUCKET_LABELS[i]
        return FRAME_BUCKET_LABELS[-1]


def _sample_caller(depth=3):
    try:
        frame = sys._getframe(depth)
        # 跳过我们自己的 wrapper 帧
        steps = 0
        while frame is not None and steps < 6:
            fn = frame.f_code.co_filename
            if "simturbo" not in fn.lower():
                short_fn = os.path.basename(fn)
                return "{}:{}({})".format(short_fn, frame.f_lineno, frame.f_code.co_name)
            frame = frame.f_back
            steps += 1
    except Exception:
        pass
    return "unknown"


class ProfilerStore(object):
    """全局采样会话容器，支持多阶段（BASELINE vs L1_ON）无缝对比。"""

    def __init__(self):
        self.session_start = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        self.phases = []
        init_name = "BASELINE"
        try:
            cfg_mod = sys.modules.get("simturbo_l1.config")
            l1_cfg = getattr(cfg_mod, "CONFIG", None) if cfg_mod is not None else None
            if l1_cfg is not None and l1_cfg.enabled:
                init_name = "L1_L2_ON" if l1_cfg.native_l2 else "L1_ON"
        except Exception:
            pass
        self.current = PhaseMetrics(init_name)
        self.phases.append(self.current)
        self.zone_name = "Unknown"
        self.last_lot_objs = 0
        self.last_sim_count = 0
        self.last_flush_wall = time.perf_counter()

        # 当前正在执行的帧内子系统耗时暂存（用于定位卡顿毛刺主因）
        self.in_zone_update = False
        self.frame_subsys_ms = {}

        # cProfile 深度采样状态
        self.cprof_obj = None
        self.cprof_end_wall = 0.0
        self.cprof_duration = 0.0
        self.cprof_reports = []  # [(label, text)]

    def switch_phase(self, new_name):
        now = time.perf_counter()
        self.current.end_wall = now
        # 若刚启动且当前阶段几乎无有效帧，则原地改名，避免空阶段
        if self.current.active_frames < 5 and len(self.phases) == 1:
            self.current.name = new_name
            self.current.end_wall = None
            return self.current
        # 避免同名冲突，自动加序号
        existing = [p.name for p in self.phases]
        final_name = new_name
        idx = 2
        while final_name in existing:
            final_name = "{}_{}".format(new_name, idx)
            idx += 1
        pm = PhaseMetrics(final_name)
        self.phases.append(pm)
        if len(self.phases) > 32:
            # 保留首个基线阶段与最近 31 个阶段，防止超长会话内存持续增长
            del self.phases[1:-31]
        self.current = pm
        return pm

    def reset_all(self, initial_name="BASELINE"):
        self.phases = []
        self.current = PhaseMetrics(initial_name)
        self.phases.append(self.current)
        self.cprof_reports = []

    def add_frame_subsys(self, name, dt_ms):
        self.current.record_subsys(name, dt_ms)
        if self.in_zone_update:
            self.frame_subsys_ms[name] = self.frame_subsys_ms.get(name, 0.0) + dt_ms

    def format_report(self):
        lines = []
        lines.append("=" * 78)
        lines.append("SimTurbo L0 Profiler Report | Generated: {}".format(
            datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ))
        lines.append("Zone: {} | Latest Objects: {} | Latest Instanced Sims: {}".format(
            self.zone_name, self.last_lot_objs, self.last_sim_count
        ))
        lines.append("=" * 78)

        for pm in self.phases:
            sec = pm.elapsed_sec()
            avg_ms = (pm.active_total_ms / pm.active_frames) if pm.active_frames else 0.0
            over33 = sum(pm.buckets[5:])  # >=33ms
            over100 = sum(pm.buckets[7:]) # >=100ms
            over33_pct = (100.0 * over33 / pm.active_frames) if pm.active_frames else 0.0

            lines.append("")
            lines.append("-" * 78)
            lines.append("[PHASE: {}] Start={} | Duration={:.1f}s | ActiveFrames={} (Paused={})".format(
                pm.name, pm.start_ts, sec, pm.active_frames, pm.paused_frames
            ))
            lines.append("  Zone.update: Avg={:.2f}ms | Max={:.1f}ms | P50={} | P95={} | P99={} | >=33ms: {} ({:.1f}%) | >=100ms: {}".format(
                avg_ms, pm.active_max_ms,
                pm.percentile_bucket_ms(0.50),
                pm.percentile_bucket_ms(0.95),
                pm.percentile_bucket_ms(0.99),
                over33, over33_pct, over100
            ))

            # 帧耗时直方图
            b_parts = ["{}:{}".format(lbl, cnt) for lbl, cnt in zip(FRAME_BUCKET_LABELS, pm.buckets) if cnt > 0]
            lines.append("  Frame Histogram: {}".format(" | ".join(b_parts) if b_parts else "(none)"))

            # 按倍速分账
            if pm.speed_stats:
                sp_parts = []
                for sname, (cnt, tot, mx) in sorted(pm.speed_stats.items()):
                    sp_parts.append("{}: {}f avg={:.2f}ms max={:.1f}ms".format(
                        sname, cnt, tot / max(1, cnt), mx
                    ))
                lines.append("  By Speed: {}".format(" | ".join(sp_parts)))

            # 子系统分账（按 total_ms 降序）
            if pm.subsystems:
                lines.append("  Subsystem Breakdown (sorted by Total ms):")
                denom = max(0.001, pm.active_total_ms)
                for sname, st in sorted(pm.subsystems.items(), key=lambda kv: kv[1].total_ms, reverse=True):
                    share = 100.0 * st.total_ms / denom
                    s_avg = st.total_ms / max(1, st.calls)
                    lines.append("    {:<36} total={:8.1f}ms ({:5.1f}%) | calls={:6d} | avg={:6.2f}ms | max={:6.1f}ms | >=10ms:{}".format(
                        sname, st.total_ms, share, st.calls, s_avg, st.max_ms, st.over_10ms
                    ))

            # 自主对象扫描统计
            if pm.autonomy_reqs > 0:
                avg_raw = pm.autonomy_objs_raw / pm.autonomy_reqs
                avg_yld = pm.autonomy_objs_yielded / pm.autonomy_reqs
                saved_pct = (100.0 * (pm.autonomy_objs_raw - pm.autonomy_objs_yielded) / max(1, pm.autonomy_objs_raw))
                lines.append("  Autonomy Objects/Req: reqs={} | avg_raw={:.1f} -> avg_scored={:.1f} (pruned={:.1f}%) | max_scored={}".format(
                    pm.autonomy_reqs, avg_raw, avg_yld, saved_pct, pm.autonomy_objs_max
                ))

            # 缓存核爆统计
            cc_per_sec = pm.cache_clear_total / sec
            lines.append("  clear_all_caches: total={} ({:.1f}/s) | forced={} | blocked_by_L1={}".format(
                pm.cache_clear_total, cc_per_sec, pm.cache_clear_forced, pm.cache_clear_blocked
            ))
            if pm.cache_clear_callers:
                top_cc = ", ".join("{}x{}".format(k, v * 32) for k, v in pm.cache_clear_callers.most_common(10))
                lines.append("    Top Cache-Clear Callers (~est): {}".format(top_cc))

            # L1 统计计数器
            if pm.l1_counters:
                l1_str = " | ".join("{}={}".format(k, v) for k, v in sorted(pm.l1_counters.items()))
                lines.append("  L1 Counters: {}".format(l1_str))

            # 最近毛刺 Top 10
            if pm.spikes:
                lines.append("  Worst Frame Spikes (>={:.0f}ms, top 10 of {}):".format(
                    SPIKE_THRESHOLD_MS, len(pm.spikes)
                ))
                worst = sorted(pm.spikes, key=lambda x: x[1], reverse=True)[:10]
                for ts, dt, spd, nobjs, nsims, top_sub in worst:
                    lines.append("    [{}] {:6.1f}ms | speed={} | objs={} sims={} | top={}".format(
                        ts, dt, spd, nobjs, nsims, top_sub or "other"
                    ))

        # 若有多个有效阶段，输出精简 A/B 对比表
        valid_phases = [p for p in self.phases if p.active_frames >= 10]
        if len(valid_phases) >= 2:
            lines.append("")
            lines.append("=" * 78)
            lines.append("A/B Phase Comparison Summary")
            lines.append("=" * 78)
            base = valid_phases[0]
            base_avg = base.active_total_ms / base.active_frames
            for p in valid_phases:
                p_avg = p.active_total_ms / p.active_frames
                delta_pct = ((p_avg - base_avg) / max(0.001, base_avg)) * 100.0
                over33_pct = 100.0 * sum(p.buckets[5:]) / p.active_frames
                lines.append("  {:<18} frames={:5d} | avg={:6.2f}ms ({:+6.1f}%) | P95={:<9} | >=33ms={:5.1f}% | cache_clr/s={:5.1f}".format(
                    p.name, p.active_frames, p_avg, delta_pct,
                    p.percentile_bucket_ms(0.95), over33_pct, p.cache_clear_total / p.elapsed_sec()
                ))

        # 附带 cProfile 真火焰图结果
        if self.cprof_reports:
            lines.append("")
            lines.append("=" * 78)
            lines.append("cProfile (_lsprof) Deep Hotspot Snapshots")
            lines.append("=" * 78)
            for label, txt in self.cprof_reports:
                lines.append("\n--- Snapshot: {} ---".format(label))
                lines.append(txt)

        return "\n".join(lines) + "\n"


def get_report_dir():
    # 优先写入 Sims 4 用户文档目录下的 SimTurbo_Reports
    candidates = [
        os.path.join(os.path.expanduser("~"), "Documents", "Electronic Arts", "The Sims 4", "SimTurbo_Reports"),
    ]
    for path in candidates:
        parent = os.path.dirname(path)
        if os.path.isdir(parent):
            try:
                os.makedirs(path, exist_ok=True)
                return path
            except Exception:
                pass
    fallback = os.path.join(os.path.expanduser("~"), "SimTurbo_Reports")
    os.makedirs(fallback, exist_ok=True)
    return fallback


def write_report_file(store, archive=False):
    report_dir = get_report_dir()
    text = store.format_report()
    latest_path = os.path.join(report_dir, "SimTurbo_Profiler_Latest.txt")
    tmp_path = latest_path + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp_path, latest_path)

    archived_path = None
    if archive:
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        archived_path = os.path.join(report_dir, "SimTurbo_Profiler_{}.txt".format(ts))
        with open(archived_path, "w", encoding="utf-8") as f:
            f.write(text)
    store.last_flush_wall = time.perf_counter()
    return latest_path, archived_path


STORE = ProfilerStore()
