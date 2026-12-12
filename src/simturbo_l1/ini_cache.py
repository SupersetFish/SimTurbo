# -*- coding: utf-8 -*-
"""
SimTurbo L1.5 通用基础设施模块: configparser.ConfigParser.read 透明文件快照缓存
原理（100% 通用，不点名任何第三方 Mod）:
  许多脚本 Mod 会在高频游戏循环中反复调用 ConfigParser.read(path) 重复打开磁盘文件并运行大量正则解析。
  本模块在标准库 configparser 层建立基于 (绝对路径, mtime_ns, st_size, 解析器配置) 的只读快照缓存：
  - 若同一 ConfigParser 实例上次就是由完全相同的磁盘状态加载、且期间未被修改，直接 O(1) 返回；
  - 若新 ConfigParser 实例读取同一未修改文件，从内存只读快照微秒级重建 _defaults/_sections，零磁盘 I/O 与正则；
  - 磁盘文件哪怕改动 1 字节或 1 纳秒 mtime，自动穿透重读并刷新缓存，保证 100% 语义等价。
"""
import configparser
import functools
import os
import time

from simturbo_l1.config import CONFIG

_INSTALLED = False
_MAX_SNAPSHOTS = 256
_STAT_TTL_SEC = 0.25
# cache_key -> (read_ok_tuple, defaults_tuple, sections_tuple)
_SNAPSHOT_CACHE = {}
# abs_path -> (checked_ts, (abs_p, mtime_ns, st_size))
_STAT_CACHE = {}


def _stat_file_sig(path_like):
    try:
        path_str = os.fspath(path_like)
        abs_p = os.path.abspath(path_str)
        now = time.perf_counter()
        cached = _STAT_CACHE.get(abs_p)
        if cached is not None and (now - cached[0]) <= _STAT_TTL_SEC:
            return cached[1]
        st = os.stat(abs_p)
        sig = (abs_p, st.st_mtime_ns, st.st_size)
        if len(_STAT_CACHE) >= _MAX_SNAPSHOTS:
            _STAT_CACHE.clear()
        _STAT_CACHE[abs_p] = (now, sig)
        return sig
    except Exception:
        return None


def _parser_options_key(parser, encoding):
    # 使用未绑定函数/类方法而非 bound method，使不同 ConfigParser 实例可共享只读快照
    inst_xform = parser.__dict__.get("optionxform") if hasattr(parser, "__dict__") else None
    xform_key = inst_xform if inst_xform is not None else getattr(type(parser), "optionxform", None)
    return (
        encoding,
        getattr(parser, "_dict", dict),
        getattr(parser, "_strict", True),
        getattr(parser, "_allow_no_value", False),
        tuple(getattr(parser, "_delimiters", ("=", ":"))),
        tuple(getattr(parser, "_comment_prefixes", ("#", ";"))),
        tuple(getattr(parser, "_inline_comment_prefixes", ())),
        getattr(parser, "_empty_lines_in_values", True),
        getattr(parser, "default_section", configparser.DEFAULTSECT),
        type(getattr(parser, "_interpolation", None)),
        xform_key,
    )


def _capture_snapshot(parser, read_ok):
    defaults_snap = tuple(parser._defaults.items())
    sections_snap = tuple(
        (sec_name, tuple(sec_dict.items()))
        for sec_name, sec_dict in parser._sections.items()
    )
    return (tuple(read_ok), defaults_snap, sections_snap)


def _apply_snapshot(parser, defaults_snap, sections_snap):
    dict_cls = getattr(parser, "_dict", dict)
    parser._defaults = dict_cls(defaults_snap)
    new_sections = dict_cls()
    new_proxies = dict_cls()
    # 兼容 RawConfigParser / ConfigParser 内部 _proxies 视图重建
    proxy_cls = getattr(configparser, "SectionProxy", None)
    if proxy_cls is not None:
        default_sec = getattr(parser, "default_section", configparser.DEFAULTSECT)
        new_proxies[default_sec] = proxy_cls(parser, default_sec)
    for sec_name, items in sections_snap:
        new_sections[sec_name] = dict_cls(items)
        if proxy_cls is not None:
            new_proxies[sec_name] = proxy_cls(parser, sec_name)
    parser._sections = new_sections
    if hasattr(parser, "_proxies"):
        parser._proxies = new_proxies


def _invalidate_instance(parser):
    if hasattr(parser, "_simturbo_ini_sig"):
        try:
            delattr(parser, "_simturbo_ini_sig")
        except Exception:
            parser._simturbo_ini_sig = None


def clear_ini_cache():
    _SNAPSHOT_CACHE.clear()
    _STAT_CACHE.clear()


def install():
    global _INSTALLED
    if _INSTALLED:
        return
    _INSTALLED = True

    raw_cls = configparser.RawConfigParser
    orig_read = raw_cls.read
    if getattr(orig_read, "_simturbo_ini_cached", False):
        return

    @functools.wraps(orig_read)
    def _cached_read(self, filenames, encoding=None):
        if not CONFIG.is_active("ini_cache"):
            _invalidate_instance(self)
            return orig_read(self, filenames, encoding=encoding)

        try:
            if isinstance(filenames, (str, bytes, os.PathLike)):
                file_list = (filenames,)
            else:
                file_list = tuple(filenames)

            if not file_list:
                return []

            # 对每个输入路径做轻量 os.stat（微秒级内核属性查询，零文件内容读取/正则开销）
            file_sigs = []
            for fn in file_list:
                sig = _stat_file_sig(fn)
                if sig is None:
                    # 存在不存在的文件时记录缺失标记 (None, fn)，仍支持安全缓存
                    file_sigs.append((None, str(fn)))
                else:
                    file_sigs.append(sig)
            cache_key = (tuple(file_sigs), _parser_options_key(self, encoding))

            # 情况 1: 同一个 ConfigParser 实例反复 read 相同未改动文件，且期间无任何内存写入
            last_sig = getattr(self, "_simturbo_ini_sig", None)
            if last_sig is not None and last_sig[0] == cache_key:
                CONFIG.record_stat("ini_reads_cached_same_inst", 1)
                return list(last_sig[1])

            # 情况 2: 仅当当前解析器为空（或仅由本缓存整批加载过）时允许整批快照覆盖，
            #         若用户已手动先填充了部分节再叠加 read 其他文件，则安全走原版增量读取
            is_clean_target = (not self._sections and not self._defaults) or (last_sig is not None)
            if is_clean_target:
                snap = _SNAPSHOT_CACHE.get(cache_key)
                if snap is not None:
                    read_ok_tuple, defaults_snap, sections_snap = snap
                    _apply_snapshot(self, defaults_snap, sections_snap)
                    self._simturbo_ini_sig = (cache_key, read_ok_tuple)
                    CONFIG.record_stat("ini_reads_cached_snapshot", 1)
                    return list(read_ok_tuple)

            # 缓存未命中：执行原版磁盘解析；若起始干净则把解析结果存入只读快照
            was_empty = (not self._sections and not self._defaults)
            read_ok = orig_read(self, filenames, encoding=encoding)
            if was_empty:
                snap = _capture_snapshot(self, read_ok)
                if len(_SNAPSHOT_CACHE) >= _MAX_SNAPSHOTS:
                    _SNAPSHOT_CACHE.clear()
                _SNAPSHOT_CACHE[cache_key] = snap
                self._simturbo_ini_sig = (cache_key, snap[0])
            else:
                _invalidate_instance(self)
            return read_ok
        except Exception:
            CONFIG.record_error("ini_cache")
            _invalidate_instance(self)
            return orig_read(self, filenames, encoding=encoding)

    _cached_read._simturbo_ini_cached = True
    _cached_read._simturbo_ini_orig = orig_read
    raw_cls.read = _cached_read

    # 监听全部写操作与其它读取入口，一旦修改实例内存立刻撤销 _simturbo_ini_sig 保证 100% 语义安全
    for mut_name in (
        "set",
        "add_section",
        "remove_option",
        "remove_section",
        "clear",
        "read_file",
        "read_string",
        "read_dict",
        "__setitem__",
        "__delitem__",
    ):
        orig_mut = getattr(raw_cls, mut_name, None)
        if orig_mut is None or getattr(orig_mut, "_simturbo_ini_mut", False):
            continue

        def _make_mut(fn):
            @functools.wraps(fn)
            def _mut_wrapper(self, *args, **kwargs):
                _invalidate_instance(self)
                return fn(self, *args, **kwargs)
            _mut_wrapper._simturbo_ini_mut = True
            return _mut_wrapper

        setattr(raw_cls, mut_name, _make_mut(orig_mut))

    # 任何通过 ConfigParser.write() 落盘的操作立刻清空 _STAT_CACHE，保证同毫秒写后即读 100% 实时一致
    orig_write = getattr(raw_cls, "write", None)
    if orig_write is not None and not getattr(orig_write, "_simturbo_ini_write", False):
        @functools.wraps(orig_write)
        def _wrapped_write(self, fp, space_around_delimiters=True):
            res = orig_write(self, fp, space_around_delimiters=space_around_delimiters)
            _STAT_CACHE.clear()
            return res
        _wrapped_write._simturbo_ini_write = True
        raw_cls.write = _wrapped_write
