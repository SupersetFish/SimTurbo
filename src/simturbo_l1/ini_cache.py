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
import collections
import configparser
import functools
import os

from simturbo_l1.config import CONFIG

_INSTALLED = False
_MAX_SNAPSHOTS = 256
# 全局缓存代数：任何 ConfigParser.write() 或 clear_ini_cache() 均递增，确保既有实例的 _simturbo_ini_sig 同步失效
_CACHE_EPOCH = 0
# cache_key -> (ok_mask_tuple, defaults_tuple, sections_tuple)
_SNAPSHOT_CACHE = {}


def _stat_file_sig(path_like):
    try:
        path_str = os.fspath(path_like)
        abs_p = os.path.abspath(path_str)
        st = os.stat(abs_p)
        return (abs_p, st.st_mtime_ns, st.st_size)
    except Exception:
        return None


_RE_PATTERN_TYPE = type(configparser.RawConfigParser.SECTCRE)
_STANDARD_DICT_TYPES = (dict, collections.OrderedDict)
_PURE_OPTIONXFORM_FNS = (str, str.lower, str.upper)
_STANDARD_INTERPOLATION_TYPES = (
    type(None),
    configparser.Interpolation,
    configparser.BasicInterpolation,
    configparser.ExtendedInterpolation,
)


def _is_cacheable_parser(parser, raw_cls):
    """仅对未覆写解析核心方法、使用标准 dict/OrderedDict、纯无状态 optionxform/插值器与标准 re.Pattern 的解析器启用快照缓存。"""
    cls = type(parser)
    if (
        cls._read is not raw_cls._read
        or cls._join_multiline_values is not raw_cls._join_multiline_values
        or cls._handle_error is not raw_cls._handle_error
    ):
        return False
    p_dict = getattr(parser, "__dict__", None)
    if isinstance(p_dict, dict):
        if (
            "_read" in p_dict
            or "_join_multiline_values" in p_dict
            or "_handle_error" in p_dict
        ):
            return False
        if "optionxform" in p_dict and p_dict["optionxform"] not in _PURE_OPTIONXFORM_FNS:
            return False
    if cls.optionxform is not raw_cls.optionxform and cls.optionxform not in _PURE_OPTIONXFORM_FNS:
        return False
    if getattr(parser, "_dict", dict) not in _STANDARD_DICT_TYPES:
        return False
    interp = getattr(parser, "_interpolation", None)
    if type(interp) not in _STANDARD_INTERPOLATION_TYPES:
        return False
    if interp is not None:
        i_dict = getattr(interp, "__dict__", None)
        if isinstance(i_dict, dict) and "before_read" in i_dict:
            return False
    for attr in ("SECTCRE", "_optcre", "NONSPACECRE"):
        if type(getattr(parser, attr, None)) is not _RE_PATTERN_TYPE:
            return False
    return True


def _parser_options_key(parser, encoding):
    # 使用未绑定函数/类方法而非 bound method，使不同 ConfigParser 实例可共享只读快照
    inst_xform = parser.__dict__.get("optionxform") if hasattr(parser, "__dict__") else None
    xform_key = inst_xform if inst_xform is not None else getattr(type(parser), "optionxform", None)
    sectcre = parser.SECTCRE
    optcre = parser._optcre
    nonspacecre = parser.NONSPACECRE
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
        (sectcre.pattern, sectcre.flags, optcre.pattern, optcre.flags, nonspacecre.pattern, nonspacecre.flags),
    )


def _compute_read_ok_mask(file_list, read_ok):
    """按 CPython RawConfigParser.read 保序子序列语义计算每个输入路径是否读取成功。"""
    mask = []
    ok_idx = 0
    ok_len = len(read_ok)
    for fn in file_list:
        if ok_idx < ok_len and (fn == read_ok[ok_idx] or os.fspath(fn) == read_ok[ok_idx]):
            mask.append(True)
            ok_idx += 1
        else:
            mask.append(False)
    return tuple(mask)


def _materialize_read_ok(file_list, ok_mask):
    """按 CPython 3.7 RawConfigParser.read 契约还原路径列表（PathLike 规范化为 os.fspath）。"""
    return [os.fspath(fn) if isinstance(fn, os.PathLike) else fn for fn, ok in zip(file_list, ok_mask) if ok]


def _capture_snapshot(parser, file_list, read_ok):
    defaults_snap = tuple(parser._defaults.items())
    sections_snap = tuple(
        (sec_name, tuple(sec_dict.items()))
        for sec_name, sec_dict in parser._sections.items()
    )
    return (_compute_read_ok_mask(file_list, read_ok), defaults_snap, sections_snap)


def _apply_snapshot(parser, defaults_snap, sections_snap):
    dict_cls = getattr(parser, "_dict", dict)
    cur_defaults = getattr(parser, "_defaults", None)
    # 优先原地更新 _defaults，保持与原生 read() 相同的外部 cp.defaults() 字典引用语义
    if type(cur_defaults) is dict_cls and hasattr(cur_defaults, "clear") and hasattr(cur_defaults, "update"):
        cur_defaults.clear()
        cur_defaults.update(defaults_snap)
    else:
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
    global _CACHE_EPOCH
    _CACHE_EPOCH += 1
    _SNAPSHOT_CACHE.clear()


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
        if not CONFIG.is_active("ini_cache") or not _is_cacheable_parser(self, raw_cls):
            _invalidate_instance(self)
            return orig_read(self, filenames, encoding=encoding)

        # 在回退 try/except 之外物化一次性生成器，确保调用方迭代器中途异常原样传播，绝不吞异常并在耗尽生成器上重跑
        if isinstance(filenames, (str, bytes, os.PathLike)):
            file_list = (filenames,)
            orig_arg = filenames
        else:
            file_list = tuple(filenames)
            orig_arg = file_list

        if not file_list:
            return []

        cache_key = None
        was_empty = False
        try:
            # 对每个输入路径做实时 os.stat（微秒级内核查询，零陈旧窗口）
            file_sigs = []
            for fn in file_list:
                sig = _stat_file_sig(fn)
                if sig is None:
                    file_sigs.append((None, str(fn)))
                else:
                    file_sigs.append(sig)
            cache_key = (_CACHE_EPOCH, tuple(file_sigs), _parser_options_key(self, encoding))

            # 情况 1: 同一个 ConfigParser 实例反复 read 完全相同的未改动文件，且期间无任何写入、全局失效或外部暴露 defaults 字典
            defaults_exposed = bool(getattr(self, "_simturbo_defaults_exposed", False))
            if not defaults_exposed:
                last_sig = getattr(self, "_simturbo_ini_sig", None)
                if last_sig is not None and last_sig[0] == cache_key:
                    CONFIG.record_stat("ini_reads_cached_same_inst", 1)
                    return _materialize_read_ok(file_list, last_sig[1])

            # 情况 2: 严格仅当当前解析器为空时才允许整批快照填充，完整保留 cp.read(a); cp.read(b) 合并语义
            was_empty = (not self._sections and not self._defaults)
            if was_empty:
                snap = _SNAPSHOT_CACHE.get(cache_key)
                if snap is not None:
                    ok_mask, defaults_snap, sections_snap = snap
                    _apply_snapshot(self, defaults_snap, sections_snap)
                    if not defaults_exposed:
                        self._simturbo_ini_sig = (cache_key, ok_mask)
                    else:
                        _invalidate_instance(self)
                    CONFIG.record_stat("ini_reads_cached_snapshot", 1)
                    return _materialize_read_ok(file_list, ok_mask)
        except Exception:
            CONFIG.record_error("ini_cache")
            _invalidate_instance(self)
            return orig_read(self, orig_arg, encoding=encoding)

        # 缓存未命中：先撤销旧实例签名，彻底防止 orig_read 半途抛 ParsingError/UnicodeDecodeError 后残留脏签名
        _invalidate_instance(self)
        read_ok = orig_read(self, orig_arg, encoding=encoding)
        try:
            if was_empty and cache_key is not None:
                snap = _capture_snapshot(self, file_list, read_ok)
                if len(_SNAPSHOT_CACHE) >= _MAX_SNAPSHOTS:
                    _SNAPSHOT_CACHE.clear()
                _SNAPSHOT_CACHE[cache_key] = snap
                if not getattr(self, "_simturbo_defaults_exposed", False):
                    self._simturbo_ini_sig = (cache_key, snap[0])
            else:
                _invalidate_instance(self)
        except Exception:
            CONFIG.record_error("ini_cache")
            _invalidate_instance(self)
        return read_ok

    _cached_read._simturbo_ini_cached = True
    _cached_read._simturbo_ini_orig = orig_read
    raw_cls.read = _cached_read

    # 监听全部写操作、可变视图入口(defaults)与其它读取入口，一旦修改实例内存立刻撤销 _simturbo_ini_sig 保证 100% 语义安全
    for mut_name in (
        "set",
        "add_section",
        "remove_option",
        "remove_section",
        "clear",
        "defaults",
        "read_file",
        "read_string",
        "read_dict",
        "__setitem__",
        "__delitem__",
    ):
        orig_mut = getattr(raw_cls, mut_name, None)
        if orig_mut is None or getattr(orig_mut, "_simturbo_ini_mut", False):
            continue

        def _make_mut(fn, mark_defaults_exposed=False):
            @functools.wraps(fn)
            def _mut_wrapper(self, *args, **kwargs):
                _invalidate_instance(self)
                if mark_defaults_exposed:
                    try:
                        self._simturbo_defaults_exposed = True
                    except Exception:
                        pass
                return fn(self, *args, **kwargs)
            _mut_wrapper._simturbo_ini_mut = True
            return _mut_wrapper

        setattr(raw_cls, mut_name, _make_mut(orig_mut, mark_defaults_exposed=(mut_name == "defaults")))

    # 任何通过 ConfigParser.write() 落盘的操作立刻清空快照缓存，彻底消除 Windows 同毫秒覆写陈旧风险
    orig_write = getattr(raw_cls, "write", None)
    if orig_write is not None and not getattr(orig_write, "_simturbo_ini_write", False):
        @functools.wraps(orig_write)
        def _wrapped_write(self, fp, space_around_delimiters=True):
            try:
                return orig_write(self, fp, space_around_delimiters=space_around_delimiters)
            finally:
                clear_ini_cache()
        _wrapped_write._simturbo_ini_write = True
        raw_cls.write = _wrapped_write

    # 切图卸载时同步清理 INI 快照缓存，防止跨存档残留
    try:
        import zone
        orig_zone_rm = getattr(zone.Zone, "on_remove", None)
        if orig_zone_rm is not None and not getattr(orig_zone_rm, "_simturbo_ini_zone_clean", False):
            @functools.wraps(orig_zone_rm)
            def _wrapped_zone_rm(self, *args, **kwargs):
                try:
                    clear_ini_cache()
                except Exception:
                    pass
                return orig_zone_rm(self, *args, **kwargs)
            _wrapped_zone_rm._simturbo_ini_zone_clean = True
            zone.Zone.on_remove = _wrapped_zone_rm
    except Exception:
        pass
