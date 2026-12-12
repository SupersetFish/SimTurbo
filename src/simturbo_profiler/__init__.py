# -*- coding: utf-8 -*-
"""
SimTurbo Profiler (L0) 模组入口
"""
import sims4.log

logger = sims4.log.Logger("SimTurboProfiler", default_owner="SimTurbo")


def _bootstrap():
    try:
        from simturbo_profiler.hooks import install_hooks
        import simturbo_profiler.commands  # noqa: F401
        install_hooks()
        logger.info("SimTurbo Profiler (L0) loaded successfully.")
    except Exception:
        logger.exception("SimTurbo Profiler failed to initialize.")


_bootstrap()
