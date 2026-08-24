# -*- coding: utf-8 -*-
"""D8 动态窗口影子审计 v1：严格前序、只读历史、永远不输出未来候选。"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from decimal import Decimal
from itertools import combinations
from random import Random
from typing import cast

from src.analysis.ssq_d8_b35_support import ranked_balls
from src.analysis.ssq_d8_plus7_singles import build_d8_plus7_singles
from src.analysis.ssq_ensemble_v1 import FixedEnsembleState
from src.analysis.ssq_history import SSQDraw
from src.analysis.ssq_prizegrades import SSQPrizeGradeRecord
from src.analysis.ssq_settlement import SSQDraw as SettlementDraw
from src.analysis.ssq_settlement import SSQTicket, settle_portfolio

WARMUP_PERIODS = 240
SPLIT_PERIODS = 500
REQUIRED_HISTORY_PERIODS = WARMUP_PERIODS + SPLIT_PERIODS * 3
WINDOWS = (120, 240)
TICKET_COUNT = 35
TICKET_PRICE = Decimal("2")
BLOCK_LENGTH = 20
BOOTSTRAP_REPLICATES = 2000
BOOTSTRAP_SEED = 20260812
GRADE_NAMES = ("一等奖", "二等奖", "三等奖", "四等奖", "五等奖", "六等奖")


def frequency_top_balls(
    draws: Sequence[SSQDraw], window: int, size: int
) -> tuple[int, ...]:
    """仅按传入的严格前序窗口，频率降序、号码升序取红球。"""
    if len(draws) < window:
        raise ValueError(f"动态窗口至少需要{window}期前序开奖")
    if size <= 0 or size > 33:
        raise ValueError("红球TopK范围非法")
    counts = Counter(ball for draw in draws[-window:] for ball in draw.red)
    return tuple(sorted(range(1, 34), key=lambda ball: (-counts[ball], ball))[:size])


def build_dynamic_window_tickets(
    top8: tuple[int, ...], top14: tuple[int, ...], blue: int
) -> dict[str, object]:
    """按 D8 的28注展开，再按固定5核心+1边界规则补足7张单式。"""
    if len(top8) != 8 or len(top14) != 14 or not set(top8).issubset(top14):
        raise ValueError("动态Top8/Top14关系非法")
    if not 1 <= blue <= 16:
        raise ValueError("蓝球范围非法")
    core = tuple(sorted(top8))
    base = [tuple(red) for red in combinations(core, 6)]
    boundary = tuple(ball for ball in top14 if ball not in set(core))
    supplements = [
        tuple(sorted((*core5, edge)))
        for core5 in combinations(core, 5)
        for edge in boundary
    ]
    supplements.sort()
    # D8+7 的确定性补票优先序：核心5球字典序、再边界球字典序；基础28注已排除。
    selected = supplements[:7]
    all_red = [*base, *selected]
    if len(all_red) != TICKET_COUNT or len(set(all_red)) != TICKET_COUNT:
        raise ValueError("动态D8+7必须产生35张唯一单式")
    return {
        "redTop8": list(top8),
        "redTop14": list(top14),
        "blue": blue,
        "expandedTickets": [{"red": list(red), "blue": blue} for red in all_red],
        "costYuan": 70,
    }


def _official_prizes(record: SSQPrizeGradeRecord) -> dict[str, int]:
    if {grade.grade for grade in record.prizegrades} != set(range(1, 7)):
        raise ValueError(f"双色球期号{record.issue}官方奖级不完整")
    return {GRADE_NAMES[grade.grade - 1]: grade.amount for grade in record.prizegrades}


def _tickets(raw: object) -> tuple[SSQTicket, ...]:
    if not isinstance(raw, list) or len(raw) != TICKET_COUNT:
        raise ValueError("35单式票结构非法")
    tickets = tuple(
        SSQTicket(
            tuple(cast(list[int], cast(Mapping[str, object], item)["red"])),
            cast(int, cast(Mapping[str, object], item)["blue"]),
        )
        for item in raw
        if isinstance(item, Mapping)
    )
    if len(tickets) != TICKET_COUNT:
        raise ValueError("35单式票字段非法")
    return tickets


def _ticket_rows(settlement: object) -> list[dict[str, object]]:
    return [
        {
            "red": list(item.ticket.red),
            "blue": item.ticket.blue,
            "redHits": item.red_hits,
            "blueHit": item.blue_hit,
            "prizeTier": item.prize_tier,
            "grossPrizeYuan": f"{item.gross_prize:.2f}",
            "netPrizeYuan": f"{item.net_prize:.2f}",
        }
        for item in getattr(settlement, "tickets")
    ]


def _row(
    draw: SSQDraw,
    top8: tuple[int, ...],
    top14: tuple[int, ...],
    settlement: object,
    raw_hash: str,
) -> dict[str, object]:
    ticket_rows = _ticket_rows(settlement)
    return {
        "issue": draw.issue,
        "date": draw.draw_date,
        "tickets": TICKET_COUNT,
        "top8": list(top8),
        "top14": list(top14),
        "top8Hits": len(set(top8).intersection(draw.red)),
        "top14FullCoverage": set(draw.red).issubset(top14),
        "costYuan": f"{getattr(settlement, 'cost'):.2f}",
        "grossPrizeYuan": f"{getattr(settlement, 'gross'):.2f}",
        "netPrizeYuan": f"{getattr(settlement, 'net'):.2f}",
        "prizeTierDistribution": {
            tier: getattr(settlement, "prize_breakdown").get(tier, 0)
            for tier in GRADE_NAMES
        },
        "ticketSettlements": ticket_rows,
        "officialPrizeRawHash": raw_hash,
    }


def _summary(rows: Sequence[Mapping[str, object]]) -> dict[str, object]:
    cost = sum((Decimal(str(row["costYuan"])) for row in rows), Decimal())
    gross = sum((Decimal(str(row["grossPrizeYuan"])) for row in rows), Decimal())
    net = sum((Decimal(str(row["netPrizeYuan"])) for row in rows), Decimal())
    running = peak = drawdown = Decimal()
    dry = longest_dry = 0
    for row in rows:
        running += Decimal(str(row["netPrizeYuan"])) - Decimal(str(row["costYuan"]))
        peak = max(peak, running)
        drawdown = max(drawdown, peak - running)
        dry = dry + 1 if Decimal(str(row["grossPrizeYuan"])) == 0 else 0
        longest_dry = max(longest_dry, dry)
    return {
        "periods": len(rows),
        "ticketsPerIssue": TICKET_COUNT,
        "totalCostYuan": f"{cost:.2f}",
        "grossPrizeYuan": f"{gross:.2f}",
        "netPrizeYuan": f"{net:.2f}",
        "roi": f"{((net - cost) / cost):.4f}",
        "maximumDrawdownYuan": f"{drawdown:.2f}",
        "longestNoPrizePeriods": longest_dry,
        "top8MeanHits": sum(cast(int, row["top8Hits"]) for row in rows) / len(rows),
        "top8Red3PlusPeriods": sum(cast(int, row["top8Hits"]) >= 3 for row in rows),
        "top14FullCoveragePeriods": sum(bool(row["top14FullCoverage"]) for row in rows),
        "prizeTierDistribution": {
            tier: sum(
                cast(Mapping[str, int], row["prizeTierDistribution"])[tier]
                for row in rows
            )
            for tier in GRADE_NAMES
        },
    }


def _bootstrap(differences: Sequence[float], metric: str) -> dict[str, object]:
    if not differences:
        raise ValueError("bootstrap差异序列不能为空")
    random = Random(BOOTSTRAP_SEED)
    samples: list[float] = []
    for _ in range(BOOTSTRAP_REPLICATES):
        sample: list[float] = []
        while len(sample) < len(differences):
            start = random.randrange(len(differences))
            sample.extend(
                differences[(start + offset) % len(differences)]
                for offset in range(BLOCK_LENGTH)
            )
        samples.append(sum(sample[: len(differences)]))
    samples.sort()
    return {
        "metric": metric,
        "blockLength": BLOCK_LENGTH,
        "replicates": BOOTSTRAP_REPLICATES,
        "seed": BOOTSTRAP_SEED,
        "observedDifference": f"{sum(differences):.4f}",
        "ci95": {"lower": f"{samples[49]:.4f}", "upper": f"{samples[1949]:.4f}"},
    }


def _comparison(
    candidate: Sequence[Mapping[str, object]], baseline: Sequence[Mapping[str, object]]
) -> dict[str, object]:
    changes = [
        len(
            set(cast(list[int], left["top8"])).symmetric_difference(
                cast(list[int], right["top8"])
            )
        )
        // 2
        for left, right in zip(candidate, baseline)
    ]
    return {
        "meanTop8ChangedNumbers": sum(changes) / len(changes),
        "top8UnchangedRate": sum(change == 0 for change in changes) / len(changes),
        "bootstrap": {
            "netPrizeDifference": _bootstrap(
                [
                    float(
                        Decimal(str(left["netPrizeYuan"]))
                        - Decimal(str(right["netPrizeYuan"]))
                    )
                    for left, right in zip(candidate, baseline)
                ],
                "netPrizeYuan",
            ),
            "top8HitsDifference": _bootstrap(
                [
                    cast(int, left["top8Hits"]) - cast(int, right["top8Hits"])
                    for left, right in zip(candidate, baseline)
                ],
                "top8Hits",
            ),
            "top14FullCoverageDifference": _bootstrap(
                [
                    int(bool(left["top14FullCoverage"]))
                    - int(bool(right["top14FullCoverage"]))
                    for left, right in zip(candidate, baseline)
                ],
                "top14FullCoverage",
            ),
        },
    }


def evaluate_d8_dynamic_window_shadow_audit_v1(
    draws: Sequence[SSQDraw], prize_records: Sequence[SSQPrizeGradeRecord]
) -> dict[str, object]:
    """评估120/240期等权频率候选；不写状态、不产生未来候选、不作推荐。"""
    ordered = sorted(draws, key=lambda draw: int(draw.issue))
    if len(ordered) < REQUIRED_HISTORY_PERIODS:
        raise ValueError("D8动态窗口影子审计至少需要1740期完整历史")
    if len({draw.issue for draw in ordered}) != len(ordered):
        raise ValueError("D8动态窗口影子审计历史包含重复期号")
    ordered = ordered[-REQUIRED_HISTORY_PERIODS:]
    records = {record.issue: record for record in prize_records}
    evaluated = ordered[WARMUP_PERIODS:]
    missing = [draw.issue for draw in evaluated if draw.issue not in records]
    if missing:
        raise ValueError(f"D8动态窗口影子审计缺少官方奖级：{', '.join(missing[:5])}")
    state = FixedEnsembleState()
    for draw in ordered[:WARMUP_PERIODS]:
        state.score_then_update(draw)
    candidate_rows: dict[int, list[dict[str, object]]] = {
        window: [] for window in WINDOWS
    }
    baseline_rows: list[dict[str, object]] = []
    for index, draw in enumerate(evaluated, start=WARMUP_PERIODS):
        red_probs, blue_probs, _ = state.predict()
        baseline_doc = build_d8_plus7_singles(red_probs, blue_probs)
        baseline_top8 = tuple(cast(list[int], baseline_doc["red"]))
        baseline_top14 = tuple(cast(list[int], baseline_doc["top14RedRanking"]))
        baseline_settlement = settle_portfolio(
            _tickets(baseline_doc["expandedTickets"]),
            SettlementDraw(draw.red, draw.blue),
            _official_prizes(records[draw.issue]),
            ticket_price_yuan=TICKET_PRICE,
        )
        baseline_rows.append(
            _row(
                draw,
                baseline_top8,
                baseline_top14,
                baseline_settlement,
                records[draw.issue].raw_hash,
            )
        )
        for window in WINDOWS:
            top8 = frequency_top_balls(ordered[:index], window, 8)
            top14 = frequency_top_balls(ordered[:index], window, 14)
            document = build_dynamic_window_tickets(
                top8, top14, ranked_balls(blue_probs, 16)[0]
            )
            settlement = settle_portfolio(
                _tickets(document["expandedTickets"]),
                SettlementDraw(draw.red, draw.blue),
                _official_prizes(records[draw.issue]),
                ticket_price_yuan=TICKET_PRICE,
            )
            candidate_rows[window].append(
                _row(draw, top8, top14, settlement, records[draw.issue].raw_hash)
            )
        state.score_then_update(draw)

    def segments(rows: Sequence[Mapping[str, object]]) -> dict[str, dict[str, object]]:
        return {
            "development": _summary(rows[:500]),
            "validation": _summary(rows[500:1000]),
            "freeze": _summary(rows[1000:]),
        }

    report_candidates: dict[str, object] = {}
    for window, rows in candidate_rows.items():
        freeze_compare = _comparison(rows[1000:], baseline_rows[1000:])
        c_freeze, b_freeze = _summary(rows[1000:]), _summary(baseline_rows[1000:])
        candidate_top8_hits = cast(float, c_freeze["top8MeanHits"])
        baseline_top8_hits = cast(float, b_freeze["top8MeanHits"])
        candidate_top14_coverage = cast(int, c_freeze["top14FullCoveragePeriods"])
        baseline_top14_coverage = cast(int, b_freeze["top14FullCoveragePeriods"])
        bootstrap = cast(Mapping[str, object], freeze_compare["bootstrap"])
        net_prize = cast(Mapping[str, object], bootstrap["netPrizeDifference"])
        net_prize_ci = cast(Mapping[str, object], net_prize["ci95"])
        criteria = {
            "top8MeanHitsStrictlyHigher": candidate_top8_hits > baseline_top8_hits,
            "top14FullCoverageStrictlyHigher": candidate_top14_coverage
            > baseline_top14_coverage,
            "netPrizeCiLowerAboveZero": Decimal(cast(str, net_prize_ci["lower"])) > 0,
            "drawdownNotWorseAndNoPrizeNotLonger": Decimal(
                cast(str, c_freeze["maximumDrawdownYuan"])
            )
            <= Decimal(cast(str, b_freeze["maximumDrawdownYuan"]))
            and cast(int, c_freeze["longestNoPrizePeriods"])
            <= cast(int, b_freeze["longestNoPrizePeriods"]),
            "allSegmentsComplete": len(rows) == 1500,
        }
        report_candidates[f"dynamic{window}"] = {
            "windowPeriods": window,
            "summary": _summary(rows),
            "perIssue": rows,
            "segments": segments(rows),
            "vsBaseline": {"freeze": freeze_compare},
            "freezeGate": {
                "criteria": criteria,
                "passed": all(criteria.values()),
                "decision": "uniform_abstain",
            },
        }
    return {
        "schemaVersion": "ssq_d8_dynamic_window_shadow_audit_v1",
        "researchOnly": True,
        "predictionClaim": False,
        "formalRecommendationStatus": "uniform_abstain",
        "history": {
            "warmupPeriods": 240,
            "developmentPeriods": 500,
            "validationPeriods": 500,
            "freezePeriods": 500,
            "firstEvaluatedIssue": evaluated[0].issue,
            "lastEvaluatedIssue": evaluated[-1].issue,
        },
        "baseline": {
            "schemaVersion": "ssq_d8_plus7_singles_v1",
            "summary": _summary(baseline_rows),
            "perIssue": baseline_rows,
            "segments": segments(baseline_rows),
        },
        "candidates": report_candidates,
    }


__all__ = [
    "REQUIRED_HISTORY_PERIODS",
    "build_dynamic_window_tickets",
    "evaluate_d8_dynamic_window_shadow_audit_v1",
    "frequency_top_balls",
]
