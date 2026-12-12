# -*- coding: utf-8 -*-
"""
SimTurbo v1.0.1 (C++23 Native) 通用模拟加速引擎入口
"""
import os
import sims4.log

__version__ = "1.0.1"

logger = sims4.log.Logger("SimTurbo", default_owner="SimTurbo")


def _bootstrap():
    try:
        from simturbo_l1.config import CONFIG, ALL_MODULE_NAMES
        CONFIG.load()
        packaged = bool(getattr(globals().get("__loader__"), "archive", None)) or ".ts4script" in globals().get("__file__", "").lower()
        if packaged:
            try:
                from simturbo_l1.compat import check
                check(os.path.dirname(CONFIG.cfg_path), CONFIG, ALL_MODULE_NAMES)
            except Exception as exc:
                CONFIG.compat_blocked.update(ALL_MODULE_NAMES)
                CONFIG.compat_report = {"error": type(exc).__name__, "disabled": sorted(CONFIG.compat_blocked)}
                logger.exception("SimTurbo compatibility check failed. Optimizations disabled.")
            try:
                from simturbo_l1 import notices
                notices.install()
            except Exception:
                logger.exception("SimTurbo notification UI unavailable. Use simturbo.updates status.")

        from simturbo_l1.native_bridge import get_native_status, load_native
        if CONFIG.is_active("native_l2"):
            load_native()

        from simturbo_l1 import (
            autonomy_pruner,
            broadcaster_accel,
            cache_accel,
            env_score_accel,
            frame_governor,
            hotpath_accel,
            ini_cache,
            npc_lod,
            posture_accel,
            posture_graph_accel,
            reservation_accel,
            sim_filter_accel,
            timeline_engine,
        )
        import simturbo_l1.commands  # noqa: F401

        for mod_name, installer in (
            ("ini_cache", ini_cache.install),
            ("hotpath_accel", hotpath_accel.install),
            ("autonomy_pruner", autonomy_pruner.install),
            ("cache_accel", cache_accel.install),
            ("broadcaster_accel", broadcaster_accel.install),
            ("env_score_accel", env_score_accel.install),
            ("posture_cache", posture_accel.install),
            ("posture_graph_accel", posture_graph_accel.install),
            ("reservation_accel", reservation_accel.install),
            ("sim_filter_accel", sim_filter_accel.install),
            ("frame_governor", frame_governor.install),
            ("timeline_engine", timeline_engine.install),
            ("npc_lod", npc_lod.install),
        ):
            if mod_name in CONFIG.compat_blocked:
                continue
            if mod_name == "timeline_engine" and CONFIG.compat_blocked.intersection(("timeline_guard", "pacing_controller")):
                continue
            try:
                installer()
            except ImportError:
                # 离线单测环境缺少游戏内嵌模块时静默跳过，避免污染熔断计数
                logger.warn("SimTurbo module '{}' skipped (missing game module).", mod_name)
            except Exception:
                CONFIG.record_error(mod_name)
                logger.exception("SimTurbo module '{}' failed to install (isolated).", mod_name)

        t_cnt, c_cnt, mode = cache_accel.get_patched_counts()
        if CONFIG.enabled:
            CONFIG.notify_profiler_phase("L1_L2_ON" if mode == "NATIVE" else "L1_ON")

        logger.info(
            "SimTurbo v{} initialized (enabled={}, native={}, cache_mode={}, tests={}, cached={}).",
            __version__,
            CONFIG.enabled,
            get_native_status(),
            mode,
            t_cnt,
            c_cnt,
        )
    except Exception:
        logger.exception("SimTurbo v{} failed to initialize.", __version__)


_bootstrap()
