# -*- coding: utf-8 -*-
"""
SimTurbo L2.3 通用算法模块: ReservationMixin.may_reserve 空预约 O(1) 零分配快路径 + 空 WeakSet 回收
原理（20 秒实机 cProfile 铁证 110,042 次 may_reserve + 119,200 次 Handler 分配 + 209,648 次 WeakSet.__iter__）：
  1. EA 校验任何无人使用的空家具时，仍每次现场分配 ReservationHandlerBasic/AllParts 对象并拷贝遍历 WeakSet；
  2. 且物体一旦被使用过一次，_reservation_handlers 就永久停留在 WeakSet（删光后不会变回空元组 ()），
     后续每次查询白跑 WeakSet.__iter__ / __enter__ / __exit__。
  本模块在 _reservation_handlers 为空且无交互自定义预约校验、无 GSI 录制时直接返回 ReservationResult.TRUE，
  并在 remove_reservation_handler 删空时将空 WeakSet 归还为空元组 ()，100% 语义等价。
"""
import functools
import weakref

from simturbo_l1.config import CONFIG

_INSTALLED = False


def install():
    global _INSTALLED
    if _INSTALLED:
        return

    from reservation.reservation_mixin import ReservationMixin
    from reservation.reservation_result import ReservationResult
    _INSTALLED = True

    res_true = ReservationResult.TRUE
    basic_handler_cls = None
    try:
        from reservation.reservation_handler_basic import ReservationHandlerBasic
        basic_handler_cls = ReservationHandlerBasic
    except Exception:
        basic_handler_cls = None

    gsi_archiver = None
    try:
        import gsi_handlers.sim_handlers_log as shl
        gsi_archiver = getattr(shl, "sim_reservation_archiver", None)
    except Exception:
        gsi_archiver = None

    # 1. ReservationMixin.may_reserve 空预约零分配 O(1) 快路径
    orig_may_reserve = getattr(ReservationMixin, "may_reserve", None)
    if orig_may_reserve is not None and not getattr(orig_may_reserve, "_simturbo_res_accel", False):
        @functools.wraps(orig_may_reserve)
        def _fast_may_reserve(self, reserver, *args, reservation_handler=None, _from_reservation_call=False, **kwargs):
            if CONFIG.is_active("reservation_accel"):
                try:
                    # 仅对无预约处理器、无多部件 (parts)、无自定义参数且未开 GSI 的纯空单件对象走 O(1) 短路
                    if (
                        not self._reservation_handlers
                        and not getattr(self, "parts", None)
                        and not args
                        and not kwargs
                        and (gsi_archiver is None or not getattr(gsi_archiver, "enabled", False))
                    ):
                        if reservation_handler is None:
                            CONFIG.record_stat("reservation_empty_fastpaths", 1)
                            return res_true
                        if (
                            basic_handler_cls is not None
                            and type(reservation_handler) is basic_handler_cls
                            and getattr(reservation_handler, "_reservation_interaction", None) is None
                        ):
                            CONFIG.record_stat("reservation_empty_fastpaths", 1)
                            return res_true
                except Exception:
                    CONFIG.record_error("reservation_accel")
            return orig_may_reserve(
                self,
                reserver,
                *args,
                reservation_handler=reservation_handler,
                _from_reservation_call=_from_reservation_call,
                **kwargs,
            )

        _fast_may_reserve._simturbo_res_accel = True
        ReservationMixin.may_reserve = _fast_may_reserve

    # 2. ReservationMixin.remove_reservation_handler 删空时将僵尸空 WeakSet 归回空元组 ()
    orig_remove = getattr(ReservationMixin, "remove_reservation_handler", None)
    if orig_remove is not None and not getattr(orig_remove, "_simturbo_res_reclaim", False):
        @functools.wraps(orig_remove)
        def _reclaiming_remove(self, reservation_handler):
            res = orig_remove(self, reservation_handler)
            if CONFIG.is_active("reservation_accel"):
                try:
                    handlers = self._reservation_handlers
                    if (
                        isinstance(handlers, weakref.WeakSet)
                        and not getattr(handlers, "_iterating", None)
                        and len(handlers) == 0
                    ):
                        self._reservation_handlers = ()
                        CONFIG.record_stat("reservation_weaksets_reclaimed", 1)
                except Exception:
                    CONFIG.record_error("reservation_accel")
            return res

        _reclaiming_remove._simturbo_res_reclaim = True
        ReservationMixin.remove_reservation_handler = _reclaiming_remove

    # 3. GameObject.may_reserve 无子物体直通快路径（省去空 children 遍历 + super() 对象构造）
    try:
        from objects.game_object import GameObject

        # 严格校验 MRO 中 GameObject 与 ReservationMixin 之间无其他 may_reserve 覆写
        mro = GameObject.__mro__
        go_idx = mro.index(GameObject)
        rm_idx = mro.index(ReservationMixin)
        middle_override = any("may_reserve" in cls.__dict__ for cls in mro[go_idx + 1:rm_idx])
        orig_go_may_reserve = GameObject.__dict__.get("may_reserve")
        if (not middle_override) and orig_go_may_reserve is not None and not getattr(orig_go_may_reserve, "_simturbo_go_res_accel", False):
            @functools.wraps(orig_go_may_reserve)
            def _fast_go_may_reserve(self, sim, *args, **kwargs):
                can_bypass = False
                if CONFIG.is_active("reservation_accel"):
                    try:
                        can_bypass = not self.children
                    except Exception:
                        CONFIG.record_error("reservation_accel")
                        can_bypass = False
                if can_bypass:
                    # 动态读取 ReservationMixin.may_reserve，确保不绕过后加载 Mod 的同类钩子
                    return ReservationMixin.may_reserve(self, sim, *args, **kwargs)
                return orig_go_may_reserve(self, sim, *args, **kwargs)

            _fast_go_may_reserve._simturbo_go_res_accel = True
            GameObject.may_reserve = _fast_go_may_reserve
    except Exception:
        pass
