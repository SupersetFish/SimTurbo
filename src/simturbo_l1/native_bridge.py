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
    """发行包只接受同目录原生库。未知加载器、缺失或符号链接均回退到 Python。"""
    archive = getattr(__loader__, "archive", None)
    if not archive:
        # 部分游戏加载器只提供带有归档前缀的 __file__。
        prefix = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        if not prefix.lower().endswith(".ts4script"):
            return ()
        archive = prefix
    archive = os.path.abspath(archive)
    if not archive.lower().endswith(".ts4script") or not os.path.isfile(archive):
        return ()
    path = os.path.join(os.path.dirname(archive), PYD_FILENAME)
    if os.path.islink(archive) or os.path.islink(path):
        return ()
    return (path,)


def load_native(force_retry=False):
    global _NATIVE_MOD, _LOAD_ATTEMPTED, _LOAD_ERROR, _LOADED_PATH
    from simturbo_l1.config import CONFIG
    if "native_l2" in CONFIG.compat_blocked:
        return None
    if _NATIVE_MOD is not None or (_LOAD_ATTEMPTED and not force_retry):
        return _NATIVE_MOD
    _LOAD_ATTEMPTED = True
    _LOADED_PATH = ""
    _LOAD_ERROR = "No local " + PYD_FILENAME
    try:
        for path in _candidate_pyd_paths():
            if not os.path.isfile(path):
                return None
            loader = importlib.machinery.ExtensionFileLoader("simturbo_native_x64", path)
            spec = importlib.util.spec_from_loader("simturbo_native_x64", loader)
            mod = importlib.util.module_from_spec(spec)
            loader.exec_module(mod)
            _NATIVE_MOD = mod
            _LOADED_PATH = path
            _LOAD_ERROR = ""
            return mod
    except Exception as exc:
        _LOAD_ERROR = repr(exc)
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
    from simturbo_l1.config import CONFIG
    if "native_l2" in CONFIG.compat_blocked:
        return "INCOMPATIBLE"
    if "native_l2" in CONFIG.tripped_modules:
        return "TRIPPED"
    if not CONFIG.enabled or not CONFIG.native_l2:
        return "DISABLED (loaded)" if _NATIVE_MOD is not None else "DISABLED"
    if not _LOAD_ATTEMPTED:
        load_native()
    if _NATIVE_MOD is None:
        return "UNAVAILABLE ({})".format(_LOAD_ERROR or "not loaded")
    try:
        ver, feat, threads = _NATIVE_MOD.get_build_info()
        return "LOADED {} [{}] ({}T) {}".format(ver, feat, threads, _LOADED_PATH)
    except Exception as exc:
        return "ERROR ({})".format(exc)
