# -*- coding: utf-8 -*-
"""双色球4胆9拖1蓝 recent120 单一挑战者冻结影子审计。"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from typing import cast

from src.analysis.ssq_dantuo_4dan_9tuo_blue1_audit_v1 import (
    build_equal_cost_baseline,
    expand_dantuo_tickets,
)
from src.analysis.ssq_dantuo_4dan_9tuo_blue1_recent120_v1 import (
    CHALLENGER_ID,
    build_recent120_candidate,
    validate_history,
)
from src.analysis.ssq_dantuo_4dan_9tuo_blue1_v1 import (
    generate_candidate as generate_baseline_candidate,
)
from src.analysis.ssq_history import SSQDraw

WARMUP_PERIODS = 240
DEVELOPMENT_PERIODS = 500
VALIDATION_PERIODS = 500
FREEZE_PERIODS = 500
REQUIRED_HISTORY_PERIODS = (
    WARMUP_PERIODS + DEVELOPMENT_PERIODS + VALIDATION_PERIODS + FREEZE_PERIODS
)
FULL_HISTORY_BASELINE_ID = "full_history_frequency_baseline"
RANDOM_BASELINE_ID = "deterministic_72yuan_random_baseline"
TICKETS_PER_ISSUE = 36

MetricRow = dict[str, object]


def _integer(value: object, label: str) -> int:
    if isinstance(value, bool):
        raise ValueError(f"{label}必须是整数")
    try:
        return int(str(value))
    except (TypeError, ValueError) as error:
        raise ValueError(f"{label}必须是整数") from error


def _numbers(value: object, label: str) -> tuple[int, ...]:
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes)):
        raise ValueError(f"{label}必须是号码序列")
    return tuple(_integer(item, label) for item in value)


def _plan(
    candidate: Mapping[str, object], expected_basis_issue: str, *, random_plan: bool
) -> tuple[tuple[int, ...], tuple[int, ...], int]:
    try:
        red_dan = _numbers(candidate["redDan"], "胆码")
        red_tuo = _numbers(candidate["redTuo"], "拖码")
        raw_blue = candidate["blue"]
        if random_plan:
            blue = _integer(raw_blue, "蓝球")
            tickets = _integer(candidate["ticketsPerIssue"], "注数")
        else:
            blue_values = _numbers(raw_blue, "蓝球")
            if len(blue_values) != 1:
                raise ValueError("候选必须恰好包含1个蓝球")
            blue = blue_values[0]
            tickets = _integer(candidate["betCount"], "注数")
            if str(candidate["basisIssue"]) != expected_basis_issue:
                raise ValueError("候选basisIssue与严格前序历史不一致")
        cost = _integer(candidate["costYuan"], "固定成本")
    except KeyError as error:
        raise ValueError(f"候选结构非法，缺少字段：{error.args[0]}") from error
    if tickets != TICKETS_PER_ISSUE or cost != 72:
        raise ValueError("候选结构非法：固定合同必须为36张、72元")
    try:
        expand_dantuo_tickets(red_dan, red_tuo, blue)
    except ValueError as error:
        raise ValueError(f"候选结构非法：{error}") from error
    return tuple(sorted(red_dan)), tuple(sorted(red_tuo)), blue


def _metric_row(
    draw: SSQDraw, red_dan: tuple[int, ...], red_tuo: tuple[int, ...], blue: int
) -> MetricRow:
    tickets = expand_dantuo_tickets(red_dan, red_tuo, blue)
    winning_red = set(draw.red)
    dan_hits = len(set(red_dan) & winning_red)
    red_pool_hits = len((set(red_dan) | set(red_tuo)) & winning_red)
    ticket_hits = [len(set(ticket_red) & winning_red) for ticket_red, _ in tickets]
    return {
        "danHits": dan_hits,
        "redPoolHits": red_pool_hits,
        "ticketRedAtLeast3": any(hits >= 3 for hits in ticket_hits),
        "ticketRedAtLeast4": any(hits >= 4 for hits in ticket_hits),
        "ticketRedAtLeast5": any(hits >= 5 for hits in ticket_hits),
        "ticketRedAtLeast6": any(hits >= 6 for hits in ticket_hits),
        "blueHit": blue == draw.blue,
    }


def _count_rate(count: int, total: int) -> dict[str, object]:
    return {"count": count, "rate": count / total}


def _summary(rows: Sequence[Mapping[str, object]]) -> dict[str, object]:
    total = len(rows)
    if total == 0:
        raise ValueError("固定分段不得为空")
    dan_distribution = Counter(_integer(row["danHits"], "胆码命中数") for row in rows)
    pool_distribution = Counter(
        _integer(row["redPoolHits"], "红球池覆盖数") for row in rows
    )

    def event_count(key: str) -> int:
        return sum(bool(row[key]) for row in rows)

    dan_at_least_2 = sum(count for hits, count in dan_distribution.items() if hits >= 2)
    dan_at_least_3 = sum(count for hits, count in dan_distribution.items() if hits >= 3)
    dan_all_4 = dan_distribution[4]
    return {
        "issueCount": total,
        "danHitDistribution": {str(hits): dan_distribution[hits] for hits in range(5)},
        "danAtLeast2": _count_rate(dan_at_least_2, total),
        "danAtLeast3": _count_rate(dan_at_least_3, total),
        "danAll4": _count_rate(dan_all_4, total),
        "redPoolCoverage": {
            "distribution": {str(hits): pool_distribution[hits] for hits in range(7)},
            "mean": sum(hits * count for hits, count in pool_distribution.items())
            / total,
        },
        "ticketRedAtLeast3": _count_rate(event_count("ticketRedAtLeast3"), total),
        "ticketRedAtLeast4": _count_rate(event_count("ticketRedAtLeast4"), total),
        "ticketRedAtLeast5": _count_rate(event_count("ticketRedAtLeast5"), total),
        "ticketRedAtLeast6": _count_rate(event_count("ticketRedAtLeast6"), total),
        "blueHits": _count_rate(event_count("blueHit"), total),
    }


def _metric_count(summary: Mapping[str, object], metric: str) -> int:
    value = summary[metric]
    if not isinstance(value, Mapping):
        raise ValueError(f"门禁指标{metric}结构非法")
    return _integer(value["count"], f"门禁指标{metric}")


def evaluate_coverage_gate(
    segments: Mapping[str, Mapping[str, object]],
) -> dict[str, object]:
    """仅按预注册 validation/freeze 六项比较返回研究状态。

    示例：全部六项通过时也最多返回 ``coverage_research_only``。
    """

    criteria: list[dict[str, object]] = []
    for segment_name in ("validation", "freeze"):
        segment = segments[segment_name]
        metrics = cast(Mapping[str, Mapping[str, object]], segment["metrics"])
        challenger = metrics[CHALLENGER_ID]
        original = metrics[FULL_HISTORY_BASELINE_ID]
        random_baseline = metrics[RANDOM_BASELINE_ID]
        for metric in ("danAtLeast2", "danAtLeast3"):
            challenger_count = _metric_count(challenger, metric)
            original_count = _metric_count(original, metric)
            random_count = _metric_count(random_baseline, metric)
            criteria.append(
                {
                    "segment": segment_name,
                    "criterion": f"{metric}_not_below_original_and_random",
                    "challenger": challenger_count,
                    "fullHistoryBaseline": original_count,
                    "randomBaseline": random_count,
                    "passed": challenger_count >= original_count
                    and challenger_count >= random_count,
                }
            )
        metric = "ticketRedAtLeast4"
        challenger_count = _metric_count(challenger, metric)
        original_count = _metric_count(original, metric)
        criteria.append(
            {
                "segment": segment_name,
                "criterion": f"{metric}_not_below_original",
                "challenger": challenger_count,
                "fullHistoryBaseline": original_count,
                "passed": challenger_count >= original_count,
            }
        )
    passed = all(bool(item["passed"]) for item in criteria)
    return {
        "criteria": criteria,
        "allPassed": passed,
        "decision": "coverage_research_only" if passed else "uniform_abstain",
        "productionEligible": False,
        "forecastWhitelistChanged": False,
    }


def evaluate_recent120_challenger_audit(
    draws: Sequence[SSQDraw],
) -> dict[str, object]:
    """执行唯一recent120挑战者、原始基线与确定性随机基线冻结审计。

    示例：``evaluate_recent120_challenger_audit(draws)`` 只返回JSON结构。
    """

    ordered_all = validate_history(draws, minimum_periods=REQUIRED_HISTORY_PERIODS)
    ordered = ordered_all[-REQUIRED_HISTORY_PERIODS:]
    block_start = len(ordered_all) - REQUIRED_HISTORY_PERIODS
    first_target_index = block_start + WARMUP_PERIODS
    rows: dict[str, list[MetricRow]] = {
        FULL_HISTORY_BASELINE_ID: [],
        CHALLENGER_ID: [],
        RANDOM_BASELINE_ID: [],
    }
    per_issue: list[dict[str, object]] = []
    for index in range(first_target_index, len(ordered_all)):
        target = ordered_all[index]
        prefix = list(ordered_all[:index])
        baseline_candidate = generate_baseline_candidate(prefix)
        challenger_candidate = build_recent120_candidate(prefix, baseline_candidate)
        random_candidate = build_equal_cost_baseline(target.issue)
        plans = {
            FULL_HISTORY_BASELINE_ID: _plan(
                baseline_candidate, prefix[-1].issue, random_plan=False
            ),
            CHALLENGER_ID: _plan(
                challenger_candidate, prefix[-1].issue, random_plan=False
            ),
            RANDOM_BASELINE_ID: _plan(
                random_candidate, prefix[-1].issue, random_plan=True
            ),
        }
        issue_metrics: dict[str, MetricRow] = {}
        for model_id, (red_dan, red_tuo, blue) in plans.items():
            metric_row = _metric_row(target, red_dan, red_tuo, blue)
            rows[model_id].append(metric_row)
            issue_metrics[model_id] = metric_row
        per_issue.append(
            {
                "targetIssue": target.issue,
                "basisIssue": prefix[-1].issue,
                "metrics": issue_metrics,
            }
        )

    boundaries = {
        "development": (0, DEVELOPMENT_PERIODS),
        "validation": (
            DEVELOPMENT_PERIODS,
            DEVELOPMENT_PERIODS + VALIDATION_PERIODS,
        ),
        "freeze": (
            DEVELOPMENT_PERIODS + VALIDATION_PERIODS,
            DEVELOPMENT_PERIODS + VALIDATION_PERIODS + FREEZE_PERIODS,
        ),
    }
    segments: dict[str, dict[str, object]] = {}
    for segment_name, (start, end) in boundaries.items():
        segments[segment_name] = {
            "issueCount": end - start,
            "firstTargetIssue": per_issue[start]["targetIssue"],
            "lastTargetIssue": per_issue[end - 1]["targetIssue"],
            "metrics": {
                model_id: _summary(model_rows[start:end])
                for model_id, model_rows in rows.items()
            },
        }
    gate = evaluate_coverage_gate(segments)
    return {
        "schemaVersion": "ssq_dantuo_4dan_9tuo_blue1_recent120_audit_v1",
        "researchOnly": True,
        "predictionClaim": False,
        "status": "SHADOW_RESEARCH",
        "formalRecommendationStatus": gate["decision"],
        "selectedCandidateId": None,
        "model": {
            "candidateId": CHALLENGER_ID,
            "windowPeriods": 120,
            "redWeighting": "uniform_frequency",
            "redRanking": "count_desc_ball_asc",
            "redDanCount": 4,
            "redTuoCount": 9,
            "blueSource": "current_full_history_baseline_same_strict_prefix_top1",
            "ticketsPerIssue": 36,
            "fixedCostYuanPerIssue": 72,
            "windowsScanned": [],
            "weightsScanned": [],
            "featuresScanned": [],
        },
        "split": {
            "warmup": WARMUP_PERIODS,
            "development": DEVELOPMENT_PERIODS,
            "validation": VALIDATION_PERIODS,
            "freeze": FREEZE_PERIODS,
        },
        "history": {
            "inputPeriods": len(ordered_all),
            "usedPeriods": REQUIRED_HISTORY_PERIODS,
            "selection": "latest_1740_periods_at_frozen_input_snapshot",
            "firstUsedIssue": ordered[0].issue,
            "lastUsedIssue": ordered[-1].issue,
            "strictPrefix": True,
        },
        "comparators": {
            FULL_HISTORY_BASELINE_ID: {
                "red": "current_full_history_uniform_frequency",
                "blue": "current_strict_online_top1",
            },
            CHALLENGER_ID: {
                "red": "recent120_uniform_frequency",
                "blue": "reused_from_full_history_frequency_baseline_same_prefix",
            },
            RANDOM_BASELINE_ID: {
                "redBlue": "fixed_salt_target_issue_deterministic_random",
                "ticketsPerIssue": 36,
                "fixedCostYuanPerIssue": 72,
            },
        },
        "segments": segments,
        "gate": gate,
        "perIssue": per_issue,
        "researchProtocol": {
            "singleChallengerOnly": True,
            "developmentUsedForTuning": False,
            "validationUsedForModelSelection": False,
            "freezeUsedForModelSelection": False,
            "resultBasedRetuningAllowed": False,
            "freezeFailureNextAction": "stop_optimization_and_move_to_future_blind_observation",
        },
        "disclaimer": (
            "该报告仅比较预注册覆盖事件，不计算奖金、ROI或盈利，不承诺提高命中率；"
            "无论结果如何均不得修改Forecast、Python公开桥接端点或白名单。"
        ),
    }


__all__ = [
    "CHALLENGER_ID",
    "DEVELOPMENT_PERIODS",
    "FREEZE_PERIODS",
    "FULL_HISTORY_BASELINE_ID",
    "RANDOM_BASELINE_ID",
    "REQUIRED_HISTORY_PERIODS",
    "VALIDATION_PERIODS",
    "WARMUP_PERIODS",
    "evaluate_coverage_gate",
    "evaluate_recent120_challenger_audit",
]
