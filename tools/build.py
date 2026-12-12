# -*- coding: utf-8 -*-
"""
SimTurbo 构建脚本（使用游戏自带 Python 3.7 编译 .pyc 并打包独立 .ts4script 与配置）
"""
import os
import py_compile
import re
import shutil
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(ROOT, "src")
DIST_DIR = os.path.join(ROOT, "dist")


def build_ts4script(pkg_name, out_filename):
    pkg_dir = os.path.join(SRC_DIR, pkg_name)
    if not os.path.isdir(pkg_dir):
        raise RuntimeError("Missing package directory: {}".format(pkg_dir))

    build_tmp = os.path.join(ROOT, "_build_tmp", pkg_name)
    if os.path.exists(build_tmp):
        shutil.rmtree(build_tmp)
    os.makedirs(build_tmp, exist_ok=True)

    out_path = os.path.join(DIST_DIR, out_filename)
    os.makedirs(DIST_DIR, exist_ok=True)

    compiled = []
    for dirpath, _, filenames in os.walk(pkg_dir):
        for fn in sorted(filenames):
            if not fn.endswith(".py"):
                continue
            src_py = os.path.join(dirpath, fn)
            rel_py = os.path.relpath(src_py, SRC_DIR)
            # 兼容检查和可选更新逻辑直接从 ZIP 内的明文 .py 导入。
            if fn in ("compat.py", "compat_data.py", "notices.py") or (
                    pkg_name == "simturbo_updates" and fn != "__init__.py"):
                compiled.append((src_py, rel_py.replace(os.sep, "/")))
                continue
            # GitHub 打包时写入本次标签，避免新版一直把自己当成旧版本。
            tag = os.environ.get("RELEASE_TAG", "")
            if pkg_name == "simturbo_l1" and fn == "__init__.py" and re.fullmatch(
                    r"v[0-9]+\.[0-9]+\.[0-9]+(?:[.-][0-9A-Za-z.-]+)?", tag):
                with open(src_py, encoding="utf8") as src:
                    text, changed = re.subn(r'(?m)^__version__ = "[^"]+"$', '__version__ = "' + tag[1:] + '"', src.read())
                if changed != 1:
                    raise ValueError("Expected one SimTurbo version declaration")
                src_py = os.path.join(build_tmp, "package_version.py")
                with open(src_py, "w", encoding="utf8") as src:
                    src.write(text)
            rel_pyc = rel_py + "c"
            dst_pyc = os.path.join(build_tmp, rel_pyc)
            os.makedirs(os.path.dirname(dst_pyc), exist_ok=True)
            py_compile.compile(src_py, cfile=dst_pyc, dfile=rel_py, doraise=True, optimize=1)
            compiled.append((dst_pyc, rel_pyc.replace("\\", "/")))

    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for disk_path, arcname in compiled:
            zf.write(disk_path, arcname=arcname)

    shutil.rmtree(build_tmp, ignore_errors=True)
    print("[BUILD OK] {} ({} modules, {} bytes)".format(out_path, len(compiled), os.path.getsize(out_path)))
    return out_path


def write_default_cfg():
    cfg_path = os.path.join(DIST_DIR, "SimTurbo_L1.cfg")
    content = (
        "# SimTurbo v1.1.0 (C++23 + AVX2 Native) Configuration\n"
        "# All native acceleration modules, adaptive pacing, and deterministic watchdog are enabled by default.\n"
        "# Automatically yields (COEXIST) when SFU v3 or Simulation Timeline Unclogger is detected.\n"
        "# In-game cheat console (Ctrl+Shift+C): simturbo.status | simturbo.diag | simturbo.l1 on|off\n\n"
        "[SimTurboL1]\n"
        "enabled = true\n"
        "autonomy_pruner = true\n"
        "cache_accel = true\n"
        "broadcaster_accel = true\n"
        "npc_lod = true\n"
        "ini_cache = true\n"
        "env_score_accel = true\n"
        "posture_cache = true\n"
        "posture_graph_accel = true\n"
        "hotpath_accel = true\n"
        "reservation_accel = true\n"
        "sim_filter_accel = true\n"
        "frame_governor = true\n"
        "pacing_controller = true\n"
        "timeline_guard = true\n"
        "native_l2 = true\n"
        "pruner_top_k = 3\n"
        "pruner_player_top_k = 4\n"
        "pruner_min_candidates = 24\n"
        "npc_lod_near_dist = 22.0\n"
        "npc_lod_far_dist = 36.0\n"
        "npc_autonomy_timeslice_ms = 10.0\n"
    )
    with open(cfg_path, "w", encoding="utf-8") as f:
        f.write(content)
    print("[CFG OK]   {}".format(cfg_path))
    return cfg_path


if __name__ == "__main__":
    if sys.version_info[:2] != (3, 7):
        raise SystemExit(
            "SimTurbo .ts4script MUST be compiled with CPython 3.7 (matching The Sims 4), got {}".format(
                sys.version.split()[0]
            )
        )
    print("Python:", sys.version.split()[0])
    build_ts4script("simturbo_profiler", "SimTurbo_Profiler.ts4script")
    build_ts4script("simturbo_l1", "SimTurbo_L1.ts4script")
    build_ts4script("simturbo_updates", "SimTurbo_UpdateChecker.ts4script")
    write_default_cfg()
    shutil.rmtree(os.path.join(ROOT, "_build_tmp"), ignore_errors=True)
