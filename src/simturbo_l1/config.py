# -*- coding: utf-8 -*-
"""
SimTurbo L1.5 + L2 - 运行时配置、统计桥接与异常熔断器
"""
import collections
import configparser
import os
import sys

CFG_FILENAME = "SimTurbo_L1.cfg"
MAX_MODULE_ERRORS = 3

ALL_MODULE_NAMES = (
    "autonomy_pruner",
    "cache_accel",
    "broadcaster_accel",
    "npc_lod",
    "ini_cache",
    "env_score_accel",
    "posture_cache",
    "posture_graph_accel",
    "hotpath_accel",
    "reservation_accel",
    "sim_filter_accel",
    "frame_governor",
    "pacing_controller",
    "timeline_guard",
    "native_l2",
)


class L1Config(object):
    def __init__(self):
        # 一步到位默认开启 L1.5 + L2 C++23；进游戏随时 simturbo.l1 off 可无损热还原对比基线
        self.enabled = True
        self.autonomy_pruner = True
        self.cache_accel = True
        self.broadcaster_accel = True
        self.npc_lod = True
        self.ini_cache = True
        self.env_score_accel = True
        self.posture_cache = True
        self.posture_graph_accel = True
        self.hotpath_accel = True
        self.reservation_accel = True
        self.sim_filter_accel = True
        self.frame_governor = True
        self.pacing_controller = True
        self.timeline_guard = True
        self.native_l2 = True

        self.pruner_top_k = 3
        self.pruner_player_top_k = 4
        self.pruner_min_candidates = 24
        self.npc_autonomy_timeslice_ms = 10.0

        self.npc_lod_near_dist = 22.0
        self.npc_lod_far_dist = 36.0
        self.npc_lod_near_mult = 1.8
        self.npc_lod_far_mult = 2.4
        self.npc_lod_max_minutes = 45.0

        self.cfg_path = self._resolve_cfg_path()
        self.stats = collections.Counter()
        self.errors = collections.Counter()
        self.tripped_modules = set()

    def _resolve_cfg_path(self):
        try:
            archive = getattr(__loader__, "archive", None)
            if archive:
                return os.path.join(os.path.dirname(os.path.abspath(archive)), CFG_FILENAME)
        except Exception:
            pass
        return os.path.join(os.path.dirname(os.path.abspath(__file__)), CFG_FILENAME)

    def load(self):
        if not os.path.isfile(self.cfg_path):
            return False
        cp = configparser.ConfigParser()
        try:
            cp.read(self.cfg_path, encoding="utf-8")
            sec = "SimTurboL1"
            if not cp.has_section(sec):
                return False
            self.enabled = cp.getboolean(sec, "enabled", fallback=self.enabled)
            for mod in ALL_MODULE_NAMES:
                setattr(self, mod, cp.getboolean(sec, mod, fallback=getattr(self, mod)))
            self.pruner_top_k = max(1, min(12, cp.getint(sec, "pruner_top_k", fallback=self.pruner_top_k)))
            self.pruner_player_top_k = max(1, min(16, cp.getint(sec, "pruner_player_top_k", fallback=self.pruner_player_top_k)))
            self.pruner_min_candidates = max(8, min(200, cp.getint(sec, "pruner_min_candidates", fallback=self.pruner_min_candidates)))
            self.npc_lod_near_dist = max(10.0, min(80.0, cp.getfloat(sec, "npc_lod_near_dist", fallback=self.npc_lod_near_dist)))
            self.npc_lod_far_dist = max(self.npc_lod_near_dist + 4.0, min(120.0, cp.getfloat(sec, "npc_lod_far_dist", fallback=self.npc_lod_far_dist)))
            self.npc_autonomy_timeslice_ms = max(4.0, min(50.0, cp.getfloat(sec, "npc_autonomy_timeslice_ms", fallback=self.npc_autonomy_timeslice_ms)))
            return True
        except Exception:
            return False

    def save(self):
        cp = configparser.ConfigParser()
        sec_data = {"enabled": "true" if self.enabled else "false"}
        for mod in ALL_MODULE_NAMES:
            sec_data[mod] = "true" if getattr(self, mod) else "false"
        sec_data["pruner_top_k"] = str(self.pruner_top_k)
        sec_data["pruner_player_top_k"] = str(self.pruner_player_top_k)
        sec_data["pruner_min_candidates"] = str(self.pruner_min_candidates)
        sec_data["npc_lod_near_dist"] = str(self.npc_lod_near_dist)
        sec_data["npc_lod_far_dist"] = str(self.npc_lod_far_dist)
        sec_data["npc_autonomy_timeslice_ms"] = str(self.npc_autonomy_timeslice_ms)
        cp["SimTurboL1"] = sec_data
        try:
            with open(self.cfg_path, "w", encoding="utf-8") as f:
                f.write("# SimTurbo v1.0.1 (C++23 + AVX2 Native) Configuration\n")
                f.write("# Runtime console commands: simturbo.status | simturbo.diag | simturbo.l1 on|off\n\n")
                cp.write(f)
            return True
        except Exception:
            return False

    def is_active(self, module_name):
        if not self.enabled:
            return False
        if module_name in self.tripped_modules:
            return False
        return bool(getattr(self, module_name, False))

    def record_stat(self, key, delta=1):
        if not delta:
            return
        self.stats[key] += delta
        prof_mod = sys.modules.get("simturbo_profiler.metrics")
        if prof_mod is not None:
            try:
                prof_mod.STORE.current.record_l1_counter(key, delta)
            except Exception:
                pass

    def record_error(self, module_name):
        self.errors[module_name] += 1
        if self.errors[module_name] >= MAX_MODULE_ERRORS:
            self.tripped_modules.add(module_name)
            return True
        return False

    def notify_profiler_phase(self, phase_name):
        prof_mod = sys.modules.get("simturbo_profiler.metrics")
        if prof_mod is None:
            return False
        try:
            prof_mod.STORE.switch_phase(phase_name)
            return True
        except Exception:
            return False


CONFIG = L1Config()
