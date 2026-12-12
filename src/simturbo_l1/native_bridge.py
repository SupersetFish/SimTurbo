# -*- coding: utf-8 -*-
"""
SimTurbo L2 Native Bridge - 无侵入动态加载同目录 simturbo_native_x64.pyd
绝不修改或污染游戏本体 Game/Bin 目录；若 .pyd 缺失或被禁用，自动无损回退纯 Python L1.5 实现。
"""
import importlib.machinery
import importlib.util
import os

_NATIVE_MOD = None
_LOAD_ATTEMPTED = False
_LOAD_ERROR = ""
_LOADED_PATH = ""

PYD_FILENAME = "simturbo_native_x64.pyd"


def _candidate_pyd_paths():
    paths = []
    # 0. 可选环境变量覆盖（用于无游戏本体的 CI 自动化验证）
    env_pyd = os.environ.get("SIMTURBO_NATIVE_PYD")
    if env_pyd:
        paths.append(os.path.abspath(env_pyd))
    # 1. 与 SimTurbo_L1.ts4script 同目录（典型：Mods/41_SimTurbo/simturbo_native_x64.pyd）
    try:
        archive = getattr(__loader__, "archive", None)
        if archive:
            paths.append(os.path.join(os.path.dirname(os.path.abspath(archive)), PYD_FILENAME))
    except Exception:
        pass
    # 2. 开发源码/单元测试时的 dist 目录
    here = os.path.dirname(os.path.abspath(__file__))
    paths.append(os.path.join(here, PYD_FILENAME))
    paths.append(os.path.abspath(os.path.join(here, "..", "..", "dist", PYD_FILENAME)))
    return paths


def load_native(force_retry=False):
    global _NATIVE_MOD, _LOAD_ATTEMPTED, _LOAD_ERROR, _LOADED_PATH
    if _LOAD_ATTEMPTED and not force_retry:
        return _NATIVE_MOD
    _LOAD_ATTEMPTED = True
    _LOAD_ERROR = ""

    for path in _candidate_pyd_paths():
        if not os.path.isfile(path):
            continue
        try:
            loader = importlib.machinery.ExtensionFileLoader("simturbo_native_x64", path)
            spec = importlib.util.spec_from_loader("simturbo_native_x64", loader)
            mod = importlib.util.module_from_spec(spec)
            loader.exec_module(mod)
            _NATIVE_MOD = mod
            _LOADED_PATH = path
            return _NATIVE_MOD
        except Exception as exc:
            _LOAD_ERROR = repr(exc)
    if not _LOAD_ERROR:
        _LOAD_ERROR = "simturbo_native_x64.pyd not found"
    return None


def get_native():
    from simturbo_l1.config import CONFIG
    if not CONFIG.is_active("native_l2"):
        return None
    if _NATIVE_MOD is None and not _LOAD_ATTEMPTED:
        load_native()
    return _NATIVE_MOD


def get_loaded_native():
    """无视运行时开关返回已加载的原生模块引用（专供关闭/切图时清理 C++ 缓存与同步状态）。"""
    return _NATIVE_MOD


def get_native_status():
    if not _LOAD_ATTEMPTED:
        load_native()
    if _NATIVE_MOD is None:
        return "UNAVAILABLE ({})".format(_LOAD_ERROR or "not loaded")
    try:
        ver, feat, threads = _NATIVE_MOD.get_build_info()
        return "LOADED {} [{}] ({}T)".format(ver, feat, threads)
    except Exception as exc:
        return "ERROR ({})".format(exc)
