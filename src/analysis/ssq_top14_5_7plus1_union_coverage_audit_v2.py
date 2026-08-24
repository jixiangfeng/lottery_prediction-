# -*- coding: utf-8 -*-
"""Top14 五张 7+1 联合覆盖审计 v2；只做严格前序回测，不输出未来候选。"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from decimal import Decimal
from itertools import combinations
from random import Random
from typing import cast

from src.analysis.ssq_d8_b35_support import ranked_balls
from src.analysis.ssq_ensemble_v1 import FixedEnsembleState
from src.analysis.ssq_history import SSQDraw
from src.analysis.ssq_prizegrades import SSQPrizeGradeRecord
from src.analysis.ssq_settlement import SSQDraw as SettlementDraw
from src.analysis.ssq_settlement import SSQTicket, settle_portfolio
from src.analysis.ssq_top14_5_7plus1 import build_top14_five_7plus1

WARMUP_PERIODS = 120
SPLIT_PERIODS = 500
REQUIRED_HISTORY_PERIODS = WARMUP_PERIODS + SPLIT_PERIODS * 3
GROUP_COUNT = 5
RED_PER_GROUP = 7
EXPANDED_TICKETS_PER_ISSUE = 35
TICKET_PRICE = Decimal("2")
GRADE_NAMES = ("一等奖", "二等奖", "三等奖", "四等奖", "五等奖", "六等奖")
BLOCK_LENGTH = 20
BOOTSTRAP_REPLICATES = 2000
BOOTSTRAP_SEED = 20260812
SELECTION_ORDER = "union_coverage, exposure_range, raw_d8_score, lexicographic_red"


def _official_prizes(record: SSQPrizeGradeRecord) -> dict[str, int]:
    grades = [grade.grade for grade in record.prizegrades]
    if len(grades) != 6 or set(grades) != set(range(1, 7)):
        raise ValueError(f"双色球期号{record.issue}官方奖级不完整")
    return {GRADE_NAMES[grade.grade - 1]: grade.amount for grade in record.prizegrades}


def _expanded(
    groups: Sequence[tuple[int, ...]], blues: Sequence[int]
) -> list[dict[str, object]]:
    tickets = [
        {"red": list(red6), "blue": blue}
        for red7, blue in zip(groups, blues)
        for red6 in combinations(red7, 6)
    ]
    identities = {
        (tuple(cast(list[int], ticket["red"])), ticket["blue"]) for ticket in tickets
    }
    if len(tickets) != EXPANDED_TICKETS_PER_ISSUE or len(identities) != len(tickets):
        raise ValueError("Top14 5张7+1必须展开为35注全局唯一单式票")
    return tickets


def build_top14_five_7plus1_union_coverage_v2(
    red_probabilities: Sequence[float], blue_probabilities: Sequence[float]
) -> dict[str, object]:
    """按固定联合覆盖→均衡→D8原始分数→字典序规则构造当期研究票面。"""

    red_ranking = ranked_balls(red_probabilities, 33)
    blue_ranking = ranked_balls(blue_probabilities, 16)
    top14 = red_ranking[:14]
    blues = blue_ranking[:GROUP_COUNT]
    candidates = tuple(
        tuple(item) for item in combinations(sorted(top14), RED_PER_GROUP)
    )
    selected: list[tuple[int, ...]] = []
    covered: set[int] = set()
    exposures = Counter({ball: 0 for ball in top14})
    for _ in range(GROUP_COUNT):
        remaining = (candidate for candidate in candidates if candidate not in selected)

        def key(candidate: tuple[int, ...]) -> tuple[int, int, float, tuple[int, ...]]:
            next_exposures = exposures.copy()
            next_exposures.update(candidate)
            exposure_range = max(next_exposures.values()) - min(next_exposures.values())
            raw_d8_score = sum(red_probabilities[ball - 1] for ball in candidate)
            return (
                -len(covered.union(candidate)),
                exposure_range,
                -raw_d8_score,
                candidate,
            )

        chosen = min(remaining, key=key)
        selected.append(chosen)
        covered.update(chosen)
        exposures.update(chosen)
    groups = tuple(selected)
    expanded = _expanded(groups, blues)
    return {
        "schemaVersion": "ssq_top14_5_7plus1_union_coverage_v2",
        "researchOnly": True,
        "predictionClaim": False,
        "formalRecommendationStatus": "uniform_abstain",
        "top14": list(top14),
        "blueTop5": list(blues),
        "groups": [
            {"group": index, "red": list(red), "blue": blue}
            for index, (red, blue) in enumerate(zip(groups, blues), start=1)
        ],
        "expandedTickets": expanded,
        "costYuan": 70,
        "audit": {
            "redUnionCount": len(covered),
            "top14Exposure": dict(sorted(exposures.items())),
            "selectionOrder": SELECTION_ORDER,
            "expandedUniqueTicketCount": len(expanded),
        },
    }


def _baseline_groups(
    red_probabilities: Sequence[float], blue_probabilities: Sequence[float]
) -> tuple[tuple[tuple[int, ...], ...], tuple[int, ...]]:
    baseline = build_top14_five_7plus1(red_probabilities, blue_probabilities)
    raw = baseline["tickets"]
    if not isinstance(raw, list) or len(raw) != GROUP_COUNT:
        raise ValueError("v1 Top14票面结构非法")
    groups: list[tuple[int, ...]] = []
    blues: list[int] = []
    for item in raw:
        if not isinstance(item, Mapping):
            raise ValueError("v1 Top14票面项非法")
        red, blue = item.get("red"), item.get("blue")
        if not isinstance(red, list) or not isinstance(blue, int):
            raise ValueError("v1 Top14红蓝字段非法")
        groups.append(tuple(cast(list[int], red)))
        blues.append(blue)
    return tuple(groups), tuple(blues)


def _tickets(expanded: Sequence[Mapping[str, object]]) -> tuple[SSQTicket, ...]:
    result: list[SSQTicket] = []
    for item in expanded:
        red, blue = item.get("red"), item.get("blue")
        if not isinstance(red, list) or not isinstance(blue, int):
            raise ValueError("展开单式票字段非法")
        result.append(SSQTicket(tuple(cast(list[int], red)), blue))
    if len(result) != EXPANDED_TICKETS_PER_ISSUE:
        raise ValueError("展开单式票必须恰好35注")
    return tuple(result)


def _per_issue(
    draw: SSQDraw,
    groups: Sequence[tuple[int, ...]],
    tickets: Sequence[SSQTicket],
    settlement: object,
    raw_hash: str,
) -> dict[str, object]:
    typed = cast(object, settlement)
    # PortfolioSettlement is deliberately consumed by attributes to retain ticket-level official results.
    prize_breakdown = dict(getattr(typed, "prize_breakdown"))
    red_hits = [len(set(group).intersection(draw.red)) for group in groups]
    return {
        "issue": draw.issue,
        "date": draw.draw_date,
        "tickets": len(tickets),
        "bestRedHits": max(red_hits),
        "redHitCounts": {
            "red3plus": sum(hit >= 3 for hit in red_hits),
            "red4plus": sum(hit >= 4 for hit in red_hits),
            "red5plus": sum(hit >= 5 for hit in red_hits),
            "red6": sum(hit >= 6 for hit in red_hits),
        },
        "blueHitGroups": sum(
            ticket.blue == draw.blue for ticket in tickets[::RED_PER_GROUP]
        ),
        "costYuan": f"{getattr(typed, 'cost'):.2f}",
        "grossPrizeYuan": f"{getattr(typed, 'gross'):.2f}",
        "netPrizeYuan": f"{getattr(typed, 'net'):.2f}",
        "prizeTierDistribution": {
            tier: prize_breakdown.get(tier, 0) for tier in GRADE_NAMES
        },
        "officialPrizeRawHash": raw_hash,
    }


def _summary(per_issue: Sequence[Mapping[str, object]]) -> dict[str, object]:
    cost = sum((Decimal(str(row["costYuan"])) for row in per_issue), Decimal("0"))
    gross = sum(
        (Decimal(str(row["grossPrizeYuan"])) for row in per_issue), Decimal("0")
    )
    net = sum((Decimal(str(row["netPrizeYuan"])) for row in per_issue), Decimal("0"))
    red_counts = {
        name: sum(
            cast(Mapping[str, int], row["redHitCounts"])[name] for row in per_issue
        )
        for name in ("red3plus", "red4plus", "red5plus", "red6")
    }
    prize_counts = {
        tier: sum(
            cast(Mapping[str, int], row["prizeTierDistribution"])[tier]
            for row in per_issue
        )
        for tier in GRADE_NAMES
    }
    running_profit = Decimal("0")
    peak = Decimal("0")
    max_drawdown = Decimal("0")
    no_prize = longest_no_prize = 0
    for row in per_issue:
        running_profit += Decimal(str(row["netPrizeYuan"])) - Decimal(
            str(row["costYuan"])
        )
        peak = max(peak, running_profit)
        max_drawdown = max(max_drawdown, peak - running_profit)
        if Decimal(str(row["grossPrizeYuan"])) == 0:
            no_prize += 1
            longest_no_prize = max(longest_no_prize, no_prize)
        else:
            no_prize = 0
    return {
        "ticketsPerIssue": EXPANDED_TICKETS_PER_ISSUE,
        "totalCostYuan": f"{cost:.2f}",
        "grossPrizeYuan": f"{gross:.2f}",
        "netPrizeYuan": f"{net:.2f}",
        "grossRoi": f"{((gross - cost) / cost):.4f}",
        "netRoi": f"{((net - cost) / cost):.4f}",
        "maximumDrawdownYuan": f"{max_drawdown:.2f}",
        "longestNoPrizePeriods": longest_no_prize,
        "redHitCounts": red_counts,
        "prizeTierDistribution": prize_counts,
    }


def _circular_block_bootstrap(differences: Sequence[float]) -> dict[str, object]:
    if not differences:
        raise ValueError("bootstrap差异序列不能为空")
    size = len(differences)
    random = Random(BOOTSTRAP_SEED)
    samples: list[float] = []
    for _ in range(BOOTSTRAP_REPLICATES):
        sample: list[float] = []
        while len(sample) < size:
            start = random.randrange(size)
            sample.extend(
                differences[(start + offset) % size] for offset in range(BLOCK_LENGTH)
            )
        samples.append(sum(sample[:size]))
    samples.sort()
    lower = samples[int((BOOTSTRAP_REPLICATES - 1) * 0.025)]
    upper = samples[int((BOOTSTRAP_REPLICATES - 1) * 0.975)]
    return {
        "blockLength": BLOCK_LENGTH,
        "replicates": BOOTSTRAP_REPLICATES,
        "seed": BOOTSTRAP_SEED,
        "observedDifference": f"{sum(differences):.2f}",
        "ci95": {"lower": f"{lower:.2f}", "upper": f"{upper:.2f}"},
    }


def evaluate_top14_five_7plus1_union_coverage_audit_v2(
    draws: Sequence[SSQDraw], prize_records: Sequence[SSQPrizeGradeRecord]
) -> dict[str, object]:
    """比较 v1 与 v2，固定120+500+500+500，不产生或保存未来候选。"""

    ordered = sorted(draws, key=lambda draw: int(draw.issue))
    if len(ordered) < REQUIRED_HISTORY_PERIODS:
        raise ValueError("Top14联合覆盖审计至少需要1620期完整历史")
    if len({draw.issue for draw in ordered}) != len(ordered):
        raise ValueError("Top14联合覆盖审计历史包含重复期号")
    # 固定使用最近1620期，较早历史只作为不改变状态的样本外冗余，避免改变四段长度。
    ordered = ordered[-REQUIRED_HISTORY_PERIODS:]
    records = {record.issue: record for record in prize_records}
    evaluated = ordered[WARMUP_PERIODS:]
    missing = [draw.issue for draw in evaluated if draw.issue not in records]
    if missing:
        raise ValueError(f"Top14联合覆盖审计缺少官方奖级：{', '.join(missing[:5])}")
    state = FixedEnsembleState()
    for draw in ordered[:WARMUP_PERIODS]:
        state.score_then_update(draw)
    candidate_rows: list[dict[str, object]] = []
    baseline_rows: list[dict[str, object]] = []
    for draw in evaluated:
        red, blue, _ = state.predict()
        candidate = build_top14_five_7plus1_union_coverage_v2(red, blue)
        candidate_groups = tuple(
            tuple(cast(list[int], cast(Mapping[str, object], group)["red"]))
            for group in cast(list[object], candidate["groups"])
        )
        baseline_groups, baseline_blues = _baseline_groups(red, blue)
        candidate_tickets = _tickets(
            cast(list[Mapping[str, object]], candidate["expandedTickets"])
        )
        baseline_tickets = _tickets(_expanded(baseline_groups, baseline_blues))
        prizes = _official_prizes(records[draw.issue])
        candidate_settlement = settle_portfolio(
            candidate_tickets,
            SettlementDraw(draw.red, draw.blue),
            prizes,
            ticket_price_yuan=TICKET_PRICE,
        )
        baseline_settlement = settle_portfolio(
            baseline_tickets,
            SettlementDraw(draw.red, draw.blue),
            prizes,
            ticket_price_yuan=TICKET_PRICE,
        )
        candidate_rows.append(
            _per_issue(
                draw,
                candidate_groups,
                candidate_tickets,
                candidate_settlement,
                records[draw.issue].raw_hash,
            )
        )
        baseline_rows.append(
            _per_issue(
                draw,
                baseline_groups,
                baseline_tickets,
                baseline_settlement,
                records[draw.issue].raw_hash,
            )
        )
        state.score_then_update(draw)
    freeze_candidate = candidate_rows[-SPLIT_PERIODS:]
    freeze_baseline = baseline_rows[-SPLIT_PERIODS:]
    return_bootstrap = _circular_block_bootstrap(
        [
            float(
                Decimal(str(left["netPrizeYuan"])) - Decimal(str(right["netPrizeYuan"]))
            )
            for left, right in zip(freeze_candidate, freeze_baseline)
        ]
    )
    red_bootstrap = _circular_block_bootstrap(
        [
            float(
                cast(Mapping[str, int], left["redHitCounts"])["red3plus"]
                - cast(Mapping[str, int], right["redHitCounts"])["red3plus"]
            )
            for left, right in zip(freeze_candidate, freeze_baseline)
        ]
    )
    candidate_summary, baseline_summary = _summary(candidate_rows), _summary(
        baseline_rows
    )
    segments = {
        "development": {
            "candidate": _summary(candidate_rows[:SPLIT_PERIODS]),
            "baseline": _summary(baseline_rows[:SPLIT_PERIODS]),
        },
        "validation": {
            "candidate": _summary(candidate_rows[SPLIT_PERIODS : SPLIT_PERIODS * 2]),
            "baseline": _summary(baseline_rows[SPLIT_PERIODS : SPLIT_PERIODS * 2]),
        },
        "freeze": {
            "candidate": _summary(freeze_candidate),
            "baseline": _summary(freeze_baseline),
        },
    }
    return_lower = Decimal(
        cast(str, cast(Mapping[str, object], return_bootstrap["ci95"])["lower"])
    )
    red_lower = Decimal(
        cast(str, cast(Mapping[str, object], red_bootstrap["ci95"])["lower"])
    )
    freeze_summaries = cast(Mapping[str, Mapping[str, object]], segments["freeze"])
    freeze_candidate_summary = freeze_summaries["candidate"]
    freeze_baseline_summary = freeze_summaries["baseline"]
    drawdown_ok = Decimal(
        cast(str, freeze_candidate_summary["maximumDrawdownYuan"])
    ) <= Decimal(cast(str, freeze_baseline_summary["maximumDrawdownYuan"]))
    no_prize_ok = cast(int, freeze_candidate_summary["longestNoPrizePeriods"]) <= cast(
        int, freeze_baseline_summary["longestNoPrizePeriods"]
    )
    passed = return_lower > 0 and red_lower >= 0 and drawdown_ok and no_prize_ok
    return {
        "schemaVersion": "ssq_top14_5_7plus1_union_coverage_audit_v2",
        "researchOnly": True,
        "predictionClaim": False,
        "formalRecommendationStatus": "uniform_abstain",
        "history": {
            "warmupPeriods": WARMUP_PERIODS,
            "developmentPeriods": SPLIT_PERIODS,
            "validationPeriods": SPLIT_PERIODS,
            "freezePeriods": SPLIT_PERIODS,
            "firstEvaluatedIssue": evaluated[0].issue,
            "lastEvaluatedIssue": evaluated[-1].issue,
        },
        "baseline": {
            "schemaVersion": "ssq_top14_5_7plus1_v1",
            "summary": baseline_summary,
            "perIssue": baseline_rows,
        },
        "candidate": {
            "schemaVersion": "ssq_top14_5_7plus1_union_coverage_v2",
            "summary": candidate_summary,
            "perIssue": candidate_rows,
        },
        "segments": segments,
        "freezeGate": {
            "bootstrap": {
                "blockLength": BLOCK_LENGTH,
                "replicates": BOOTSTRAP_REPLICATES,
                "seed": BOOTSTRAP_SEED,
                "netPrizeDifference": return_bootstrap,
                "red3plusDifference": red_bootstrap,
            },
            "returnCiLowerAboveZero": return_lower > 0,
            "red3plusCiLowerNonNegative": red_lower >= 0,
            "maximumDrawdownNotWorse": drawdown_ok,
            "longestNoPrizeNotLonger": no_prize_ok,
            "passed": passed,
            "decision": "uniform_abstain",
        },
    }


__all__ = [
    "REQUIRED_HISTORY_PERIODS",
    "build_top14_five_7plus1_union_coverage_v2",
    "evaluate_top14_five_7plus1_union_coverage_audit_v2",
]
