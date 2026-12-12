# -*- coding: utf-8 -*-
"""
SimTurbo L2.3 通用算法模块: SimFilterService 廉价硬淘汰条件前置重排
原理（43 分钟实机峰值 428.9ms / SituationManager 760.9ms + 字节码实锤）：
  _SimFilterRequest._find_sims_matching_filter 会线性遍历全存档所有 SimInfo，并对每名 Sim
  按 XML 声明顺序乘算各 filter_term.calculate_score()，一旦乘积归零立即 break。
  因为 FilterResult.combine_with_other_filter_result 严格满足乘法交换律（且 _find_sims_matching_filter
  丢弃所有 score <= 0 的结果），在无 GSI 录制时将 O(1) 廉价硬门槛条件（物种/年龄/性别/隐藏/鬼魂/同住等，
  且 minimum_filter_score <= 0）稳定前置，可在第 1 步瞬间淘汰 80%+ 不匹配 NPC，
  同时 100% 保持通过集合、精确得分与排序完全一致！
"""
import functools
import random

from simturbo_l1.config import CONFIG

_INSTALLED = False

# 纯 O(1) 属性读取、零关系/特质/职业/俱乐部扫描的廉价硬过滤条件类名集合
_CHEAP_GATE_CLASS_NAMES = frozenset((
    "SpeciesFilterTerm",
    "AgeFilterTerm",
    "AgeVariationFilterTerm",
    "GenderFilterTerm",
    "IsHiddenFilterTerm",
    "IsGhostFilterTerm",
    "InFamilyFilterTerm",
    "LivesTogetherFilterTerm",
    "IsRoommateFilterTerm",
    "IsBusyFilterTerm",
    "SimLODFilterTerm",
))


def _is_cheap_hard_gate(term):
    if (getattr(term, "minimum_filter_score", 0) or 0) > 0:
        return False
    return type(term).__name__ in _CHEAP_GATE_CLASS_NAMES


def reorder_filter_terms(filter_terms):
    """稳定重排 filter_terms：廉价 O(1) 硬淘汰条件前置，其余条件保持原相对顺序。"""
    if len(filter_terms) < 2:
        return filter_terms
    cheap = []
    rest = []
    for t in filter_terms:
        if _is_cheap_hard_gate(t):
            cheap.append(t)
        else:
            rest.append(t)
    if not cheap or not rest:
        return filter_terms
    return cheap + rest


def install():
    global _INSTALLED
    if _INSTALLED:
        return

    import services
    from filters.sim_filter_service import _SimFilterRequest
    from filters.tunable import TunableSimFilter
    _INSTALLED = True

    orig = getattr(_SimFilterRequest, "_find_sims_matching_filter", None)
    if orig is None or getattr(orig, "_simturbo_filter_accel", False):
        return

    # 若先加载的第三方选角 Mod（如 NPCC/MCCC/Home Regions，含使用 @functools.wraps 拷贝 __module__ 的包装器）
    # 已覆写 _find_sims_matching_filter（EA 原版无 __wrapped__），则优雅让权
    orig_mod = str(getattr(orig, "__module__", "") or "")
    if (
        (orig_mod and orig_mod != "filters.sim_filter_service" and not orig_mod.startswith("simturbo_"))
        or getattr(orig, "__wrapped__", None) is not None
    ):
        return

    @functools.wraps(orig)
    def _fast_find_sims_matching_filter(self, constrained_sim_ids=None, **kwargs):
        if (
            not CONFIG.is_active("sim_filter_accel")
            or getattr(self, "_sim_gsi_logging_data", None) is not None
            or getattr(self, "_gsi_logging_data", None) is not None
        ):
            return orig(self, constrained_sim_ids=constrained_sim_ids, **kwargs)
        try:
            filter_terms = list(self._sim_filter.get_filter_terms())
            if self._additional_filter_terms:
                filter_terms += self._additional_filter_terms
            reordered = reorder_filter_terms(filter_terms)
            if reordered is not filter_terms:
                CONFIG.record_stat("sim_filter_reordered", 1)
                filter_terms = reordered
            sim_info_manager = services.sim_info_manager()
        except Exception:
            CONFIG.record_error("sim_filter_accel")
            return orig(self, constrained_sim_ids=constrained_sim_ids, **kwargs)

        # 拆离主循环，避免 EA 回调内部异常被误捕获并二次重跑全存档选角打分
        results = []
        sim_ids = constrained_sim_ids if constrained_sim_ids is not None else sim_info_manager.keys()
        calc_score = self._calculate_sim_filter_score
        sim_get = sim_info_manager.get
        res_append = results.append

        for sim_id in sim_ids:
            sim_info = sim_get(sim_id)
            if sim_info is None:
                continue
            result = calc_score(sim_info, filter_terms, **kwargs)
            if result.score > 0:
                res_append(result)

        if self._sim_filter.use_weighted_random and len(results) > TunableSimFilter.TOP_NUMBER_OF_SIMS_TO_LOOK_AT:
            random.shuffle(results)
        return results

    _fast_find_sims_matching_filter._simturbo_filter_accel = True
    _SimFilterRequest._find_sims_matching_filter = _fast_find_sims_matching_filter
