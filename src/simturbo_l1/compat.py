"""Local compatibility checks. This plain source is run directly from the script ZIP.
No network, imports of EA bytecode, or game file writes. Only the report is written.
"""
import hashlib
import json
import marshal
import os
import re
import sys
import types
import zipfile


def game_version(folder):
    directory = os.path.abspath(folder)
    for _ in range(3):
        if os.path.basename(directory).lower() == "mods":
            try:
                with open(os.path.join(os.path.dirname(directory), "GameVersion.txt"), "rb") as stream:
                    raw = stream.read(100).decode("ascii", "ignore").replace("\x00", "")
                match = re.search(r"[0-9]+(?:\.[0-9]+){2,3}", raw)
                if match:
                    return match.group()
            except OSError:
                pass
            break
        directory = os.path.dirname(directory)
    return "unknown"


def _gameplay_dir():
    paths = sys.modules.get("paths")
    dirs = []
    for name in ("SCRIPT_ROOT", "DATA_ROOT", "APP_ROOT"):
        path = getattr(paths, name, None)
        if isinstance(path, str) and path:
            dirs.extend((path, os.path.join(path, "Simulation", "Gameplay"),
                         os.path.join(path, "Data", "Simulation", "Gameplay")))
    for path in sys.path:
        if isinstance(path, str) and os.path.basename(path).lower() in ("simulation.zip", "core.zip"):
            dirs.append(os.path.dirname(path))
    for name in ("services", "sims4", "zone", "caches"):
        source = getattr(sys.modules.get(name), "__file__", "") or ""
        for archive in ("simulation.zip", "core.zip"):
            pos = source.lower().find(archive)
            if pos > 0:
                dirs.append(source[:pos])
    for root in (os.path.dirname(sys.executable or ""), os.getcwd()):
        dirs.append(os.path.join(root, "..", "..", "Data", "Simulation", "Gameplay"))
    for path in dirs:
        path = os.path.abspath(path)
        if "mods" in path.lower().replace("\\", "/").split("/"):
            continue
        if all(os.path.isfile(os.path.join(path, name)) for name in ("simulation.zip", "core.zip")):
            return path
    return None


def _stable(value):
    if isinstance(value, types.CodeType):
        return (value.co_code, value.co_argcount, value.co_kwonlyargcount, value.co_flags,
                value.co_names, value.co_varnames, value.co_freevars, value.co_cellvars,
                tuple(_stable(v) for v in value.co_consts))
    if isinstance(value, frozenset):
        return ("frozen", sorted(repr(_stable(v)) for v in value))
    if isinstance(value, tuple):
        return tuple(_stable(v) for v in value)
    return value


def fingerprint(code, path):
    for name in path.split("."):
        code = next((item for item in code.co_consts
                     if isinstance(item, types.CodeType) and item.co_name == name), None)
        if code is None:
            return None
    # Omit filenames, line numbers and timestamps. Never execute the loaded code.
    return hashlib.sha256(repr(_stable(code)).encode("utf8", "backslashreplace")).hexdigest()


def inspect_game(directory, checks):
    failures = []
    blocked = set()
    passed = 0
    for archive, entries in checks.items():
        try:
            zf = zipfile.ZipFile(os.path.join(directory, archive))
        except Exception:
            zf = None
        try:
            for member, (digest, functions) in entries.items():
                code = None
                try:
                    if zf and zf.getinfo(member).file_size < 16777216:
                        payload = zf.read(member)[16:]
                        if hashlib.sha256(payload).hexdigest() == digest:
                            passed += len(functions)
                            continue
                        code = marshal.loads(payload)
                except Exception:
                    pass
                for symbol, expected, modules in functions:
                    try:
                        actual = fingerprint(code, symbol) if code else None
                    except Exception:
                        actual = None
                    if actual == expected:
                        passed += 1
                    else:
                        failures.append(member + ":" + symbol)
                        blocked.update(modules.split())
        finally:
            if zf:
                zf.close()
    return passed, failures, blocked


def _cache_key(directory, version, checks):
    """Use only file metadata and the small local rule set. Never open a game ZIP on a hit."""
    from simturbo_l1 import __version__
    if version == "unknown" or not directory:
        return None
    try:
        files = []
        for name in sorted(checks):
            st = os.stat(os.path.join(directory, name))
            files.append((name, st.st_size, st.st_mtime_ns, st.st_ctime_ns, st.st_ino))
        key = ("compat-v1", version, __version__, sys.version_info[:3], os.path.normcase(directory),
               files, checks)
        return hashlib.sha256(repr(key).encode("utf8", "backslashreplace")).hexdigest()
    except OSError:
        return None


def check(folder, config, modules):
    """Run once per game start before installing hooks or loading the native extension."""
    from simturbo_l1.compat_data import CHECKS, REFERENCE
    version = game_version(folder)
    report = os.path.join(folder, "SimTurbo_Compatibility.json")
    saved = {}
    try:
        with open(report, encoding="utf8") as stream:
            data = json.loads(stream.read(65536))
            if type(data) is dict:
                saved = data
    except (OSError, ValueError, RecursionError):
        pass
    previous = saved.get("game")
    directory = _gameplay_dir()
    config.compat_cached = False
    cache_key = None
    if sys.version_info[:2] != (3, 7) or sys.maxsize <= 2 ** 32 or not directory:
        passed, failures, blocked = 0, ["unsupported Python ABI or missing game archives"], set(modules)
    else:
        cache_key = _cache_key(directory, version, CHECKS)
        if (cache_key and saved.get("cache_key") == cache_key and previous == version
                and saved.get("reference") == REFERENCE and saved.get("passed") == 94
                and saved.get("mismatches") == [] and saved.get("disabled") == []
                and "error" not in saved and not config.compat_blocked):
            config.compat_cached = True
            config.compat_report = dict(saved, previous=version, changed=False)
            return
        passed, failures, blocked = inspect_game(directory, CHECKS)
        if "ALL" in blocked:
            blocked = set(modules)
    config.compat_blocked.update(blocked)
    config.compat_report = dict(game=version, reference=REFERENCE, passed=passed, mismatches=failures,
                                disabled=sorted(blocked), previous=previous,
                                changed=bool(previous and previous != version))
    if cache_key and not failures and not blocked and passed == 94:
        config.compat_report["cache_key"] = cache_key
    try:
        with open(report + ".tmp", "w", encoding="utf8") as stream:
            json.dump(config.compat_report, stream, indent=2, sort_keys=True)
        os.replace(report + ".tmp", report)
    except OSError:
        config.compat_report["report_write_failed"] = True
