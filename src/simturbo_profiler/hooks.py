# -*- coding: utf-8 -*-
"""
SimTurbo Profiler (L0) - 零冲突引擎采样 Hook
严格避开 SimulationFlowUnleashed / SFURetryBreather 校验的全部方法。
"""
import atexit
import cProfile
import functools
import io
import pstats
import sys
import time

from simturbo_profiler.metrics import STORE, write_report_file

_INSTALLED = False
_AUTO_FLUSH_INTERVAL_SEC = 180.0
_COUNTER_TICK = 0
_OUR_OBJECTS_TO_SCORE_WRAPPER = None
_OUR_BROADCASTER_UPDATE_WRAPPER = None
_OUR_CLEAR_ALL_CACHES = None
_MOTIVES_UNSET = object()


def _wrap_method(cls, attr_name, wrapper_factory):
    orig = getattr(cls, attr_name, None)
    if orig is None:
        return False
    if getattr(orig, "_simturbo_prof_wrapped", False):
        return False
    wrapped = wrapper_factory(orig)
    wrapped._simturbo_prof_wrapped = True
    wrapped._simturbo_prof_orig = orig
    setattr(cls, attr_name, wrapped)
    return True


def start_cprofile(duration_sec=15.0):
    if STORE.cprof_obj is not None:
        return False, "cProfile 采样已在运行中，剩余 {:.1f} 秒。".format(
            max(0.0, STORE.cprof_end_wall - time.perf_counter())
        )
    prof = cProfile.Profile()
    try:
        prof.enable()
    except Exception as exc:
        return False, "无法启动 cProfile（可能有其他分析器正在运行）: {}".format(exc)
    STORE.cprof_obj = prof
    STORE.cprof_duration = float(duration_sec)
    STORE.cprof_end_wall = time.perf_counter() + float(duration_sec)
    return True, "已启动 C 级 _lsprof 深度采样（时长 {:.0f} 秒，期间正常游玩，结束后自动写入报告）。".format(duration_sec)


def finish_cprofile_if_due(force=False):
    prof = STORE.cprof_obj
    if prof is None:
        return False
    if not force and time.perf_counter() < STORE.cprof_end_wall:
        return False
    try:
        prof.disable()
    except Exception:
        pass
    STORE.cprof_obj = None
    try:
        buf = io.StringIO()
        st = pstats.Stats(prof, stream=buf)
        buf.write("=== Top 35 by Cumulative Time (cumtime) ===\n")
        st.sort_stats("cumulative").print_stats(35)
        buf.write("\n=== Top 35 by Self Time (tottime) ===\n")
        st.sort_stats("tottime").print_stats(35)
        label = "{} | {:.1f}s | Zone={}".format(STORE.current.name, STORE.cprof_duration, STORE.zone_name)
        STORE.cprof_reports.append((label, buf.getvalue()))
        if len(STORE.cprof_reports) > 8:
            del STORE.cprof_reports[:-8]
        write_report_file(STORE, archive=True)
    except Exception as e:
        STORE.cprof_reports.append(("ERROR", repr(e)))
        if len(STORE.cprof_reports) > 8:
            del STORE.cprof_reports[:-8]
    return True


def _get_clock_info(services_mod, clock_speed_enum):
    try:
        gc = services_mod.game_clock_service()
        if gc is None:
            return True, "NONE"
        spd = gc.clock_speed
        is_paused = (spd == clock_speed_enum.PAUSED)
        return is_paused, getattr(spd, "name", str(spd))
    except Exception:
        return False, "UNK"


def _refresh_lot_counts(services_mod, zone_obj):
    try:
        om = services_mod.object_manager()
        if om is not None:
            STORE.last_lot_objs = len(om)
        sim_mgr = services_mod.sim_info_manager()
        if sim_mgr is not None:
            STORE.last_sim_count = sum(1 for _ in sim_mgr.instanced_sims_gen())
        lot = getattr(zone_obj, "lot", None)
        if lot is not None:
            zname = getattr(lot, "get_lot_name", None)
            if callable(zname):
                STORE.zone_name = str(zname() or STORE.zone_name)
            else:
                STORE.zone_name = "Zone_{}".format(getattr(zone_obj, "id", 0))
        else:
            STORE.zone_name = "Zone_{}".format(getattr(zone_obj, "id", 0))
    except Exception:
        pass


def _wrap_objects_to_score(orig):
    """
    统计 AutonomyRequest.objects_to_score_gen 真实枚举耗时（分段计时排除 yield 期间消费者耗时）
    与剪枝前后物体计数；支持 L0/L1 任意加载顺序且零实例属性污染。
    """
    @functools.wraps(orig)
    def wrapper(self, motives=_MOTIVES_UNSET):
        gen = orig(self) if motives is _MOTIVES_UNSET else orig(self, motives)
        it = iter(gen)
        count = 0
        total_ms = 0.0
        try:
            while True:
                t0 = time.perf_counter()
                try:
                    obj = next(it)
                except StopIteration:
                    total_ms += (time.perf_counter() - t0) * 1000.0
                    break
                except BaseException:
                    total_ms += (time.perf_counter() - t0) * 1000.0
                    raise
                total_ms += (time.perf_counter() - t0) * 1000.0
                count += 1
                yield obj
        finally:
            if hasattr(gen, "close"):
                try:
                    gen.close()
                except Exception:
                    pass
            STORE.add_frame_subsys("Autonomy.objects_to_score", total_ms)
            raw = count
            pruner_mod = sys.modules.get("simturbo_l1.autonomy_pruner")
            consume_fn = getattr(pruner_mod, "consume_last_raw_count", None) if pruner_mod is not None else None
            if callable(consume_fn):
                raw = consume_fn(self, count)
            STORE.current.record_autonomy_objects(raw, count)
    return wrapper


def _wrap_broadcaster_update(orig):
    """BroadcasterService._update 计时包装工厂（独立为模块级函数以支持 L0/L1 任意加载顺序协同重包）。"""
    @functools.wraps(orig)
    def wrapper(*args, **kwargs):
        t0 = time.perf_counter()
        try:
            return orig(*args, **kwargs)
        finally:
            STORE.add_frame_subsys("Broadcaster._update", (time.perf_counter() - t0) * 1000.0)
    return wrapper


def install_hooks():
    global _INSTALLED, _OUR_OBJECTS_TO_SCORE_WRAPPER, _OUR_BROADCASTER_UPDATE_WRAPPER, _OUR_CLEAR_ALL_CACHES
    if _INSTALLED:
        return
    _INSTALLED = True

    import caches
    import services
    from clock import ClockSpeedMode
    from zone import Zone
    from autonomy.autonomy_modes import FullAutonomy
    from autonomy.autonomy_request import AutonomyRequest
    from broadcasters.broadcaster_service import BroadcasterService
    from postures.posture_graph import PostureGraphService
    from situations.situation_manager import SituationManager
    from filters.sim_filter_service import SimFilterService
    from sims.sim_spawner_service import SimSpawnerService

    # 1. Zone.update - 总入口帧耗时与自动落盘（完全不碰 TimeService.update，与 SFU 零冲突）
    def _wrap_zone_update(orig):
        @functools.wraps(orig)
        def wrapper(self, absolute_ticks):
            global _COUNTER_TICK
            is_paused, speed_label = _get_clock_info(services, ClockSpeedMode)
            _COUNTER_TICK += 1
            if (_COUNTER_TICK & 63) == 1:
                _refresh_lot_counts(services, self)

            STORE.in_zone_update = True
            STORE.frame_subsys_ms.clear()
            t0 = time.perf_counter()
            try:
                return orig(self, absolute_ticks)
            finally:
                dt_ms = (time.perf_counter() - t0) * 1000.0
                STORE.in_zone_update = False
                STORE.current.record_frame(
                    dt_ms,
                    is_paused,
                    speed_label,
                    STORE.last_lot_objs,
                    STORE.last_sim_count,
                    STORE.frame_subsys_ms,
                )
                if STORE.cprof_obj is not None:
                    finish_cprofile_if_due(force=False)
                if (time.perf_counter() - STORE.last_flush_wall) >= _AUTO_FLUSH_INTERVAL_SEC:
                    try:
                        write_report_file(STORE, archive=False)
                    except Exception:
                        pass
        return wrapper

    _wrap_method(Zone, "update", _wrap_zone_update)

    # 2. Zone.on_remove - 切图/回世界自动落盘归档
    def _wrap_zone_remove(orig):
        @functools.wraps(orig)
        def wrapper(self, *args, **kwargs):
            try:
                finish_cprofile_if_due(force=True)
                if STORE.current.active_frames >= 5:
                    write_report_file(STORE, archive=True)
            except Exception:
                pass
            return orig(self, *args, **kwargs)
        return wrapper

    _wrap_method(Zone, "on_remove", _wrap_zone_remove)

    # 3. 通用子系统计时包装器
    def _make_timed_wrapper(label):
        def _factory(orig):
            @functools.wraps(orig)
            def wrapper(*args, **kwargs):
                t0 = time.perf_counter()
                try:
                    return orig(*args, **kwargs)
                finally:
                    STORE.add_frame_subsys(label, (time.perf_counter() - t0) * 1000.0)
            return wrapper
        return _factory

    if _wrap_method(BroadcasterService, "_update", _wrap_broadcaster_update):
        _OUR_BROADCASTER_UPDATE_WRAPPER = BroadcasterService._update
    _wrap_method(PostureGraphService, "get_segmented_paths", _make_timed_wrapper("PostureGraph.segmented_paths"))
    _wrap_method(SituationManager, "update", _make_timed_wrapper("SituationManager.update"))
    _wrap_method(SimFilterService, "update", _make_timed_wrapper("SimFilterService.update"))
    _wrap_method(SimSpawnerService, "update", _make_timed_wrapper("SimSpawnerService.update"))

    # 4. FullAutonomy._run_gen - 生成器每次步进的真实 CPU 时间累计（单 yield 状态机 + finally 关闭）
    def _wrap_full_autonomy_run_gen(orig):
        @functools.wraps(orig)
        def wrapper(self, timeline, *args, **kwargs):
            gen = orig(self, timeline, *args, **kwargs)
            send_val = None
            pending_exc = None
            try:
                while True:
                    t0 = time.perf_counter()
                    try:
                        if pending_exc is not None:
                            exc = pending_exc
                            pending_exc = None
                            yielded = gen.throw(exc)
                        else:
                            yielded = gen.send(send_val)
                    except StopIteration as stop:
                        STORE.add_frame_subsys("FullAutonomy._run_gen", (time.perf_counter() - t0) * 1000.0)
                        return stop.value
                    except BaseException:
                        STORE.add_frame_subsys("FullAutonomy._run_gen", (time.perf_counter() - t0) * 1000.0)
                        raise
                    STORE.add_frame_subsys("FullAutonomy._run_gen", (time.perf_counter() - t0) * 1000.0)
                    try:
                        send_val = yield yielded
                    except GeneratorExit:
                        gen.close()
                        raise
                    except BaseException as exc:
                        pending_exc = exc
                        send_val = None
            finally:
                try:
                    gen.close()
                except Exception:
                    pass
        return wrapper

    _wrap_method(FullAutonomy, "_run_gen", _wrap_full_autonomy_run_gen)

    # 5. AutonomyRequest.objects_to_score_gen - 统计每次自主请求扫了多少物体（分段计时排除 yield 挂起）
    if _wrap_method(AutonomyRequest, "objects_to_score_gen", _wrap_objects_to_score):
        _OUR_OBJECTS_TO_SCORE_WRAPPER = AutonomyRequest.objects_to_score_gen

    # 6. caches.clear_all_caches - 统计全局缓存核爆频率（严格按身份比对解包 L1，绝不丢弃第三方 @functools.wraps 钩子）
    orig_clear = caches.clear_all_caches
    if not getattr(orig_clear, "_simturbo_prof_wrapped", False):
        cache_mod = sys.modules.get("simturbo_l1.cache_accel")
        our_l1_clear = getattr(cache_mod, "_OUR_CLEAR_ALL_CACHES", None) if cache_mod is not None else None
        if our_l1_clear is not None and orig_clear is our_l1_clear:
            real_clear = getattr(orig_clear, "_simturbo_l1_orig", orig_clear)
            run_blocker_here = True
        else:
            real_clear = orig_clear
            # 若 L1 包装器已在内层（中间夹了第三方 Mod），由内层 L1 执行拦截，外层绝不绕过第三方 Mod 或重复拦截
            run_blocker_here = (our_l1_clear is None)

        @functools.wraps(real_clear)
        def _prof_clear_all_caches(force=False):
            # 允许 L1 cache_accel 注册一个轻量拦截钩子
            if run_blocker_here:
                blocker = getattr(caches, "_simturbo_clear_blocker", None)
                if blocker is not None and not force and blocker():
                    STORE.current.record_cache_clear(force=False, blocked=True)
                    return
            STORE.current.record_cache_clear(force=bool(force), blocked=False)
            return real_clear(force=force)

        _prof_clear_all_caches._simturbo_prof_wrapped = True
        _prof_clear_all_caches._simturbo_prof_orig = real_clear
        _OUR_CLEAR_ALL_CACHES = _prof_clear_all_caches
        caches.clear_all_caches = _prof_clear_all_caches

    # 7. 进程正常退出时强制落盘一次
    def _on_exit():
        try:
            finish_cprofile_if_due(force=True)
            if STORE.current.active_frames > 0:
                write_report_file(STORE, archive=True)
        except Exception:
            pass

    atexit.register(_on_exit)
