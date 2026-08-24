"""双色球D8 8红+2蓝严格前序官方逐票结算审计。"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from decimal import Decimal
from itertools import combinations
from typing import cast

from src.analysis.ssq_d8_b35_support import build_diversified_portfolio_v2
from src.analysis.ssq_d8_official_backtest import GRADE_NAMES, TICKET_PRICE, WARMUP_DRAWS, _official_prizes
from src.analysis.ssq_ensemble_v1 import FixedEnsembleState
from src.analysis.ssq_history import SSQDraw
from src.analysis.ssq_prizegrades import SSQPrizeGradeRecord
from src.analysis.ssq_settlement import SSQDraw as SettlementDraw
from src.analysis.ssq_settlement import SSQTicket, settle_portfolio
from src.analysis.ssq_small_compound_8red1blue_v1 import build_small_compound_8red1blue_v1, ranked_balls


def expand_d8_two_blues(red: Sequence[int], blues: Sequence[int]) -> tuple[tuple[tuple[int, ...], int], ...]:
    if len(red) != 8 or len(set(red)) != 8 or len(blues) != 2 or len(set(blues)) != 2:
        raise ValueError("D8红球或双蓝结构非法")
    tickets = tuple((tuple(combo), blue) for combo in combinations(sorted(red), 6) for blue in sorted(blues))
    if len(tickets) != 56 or len(set(tickets)) != 56:
        raise AssertionError("8红+2蓝必须展开56张唯一单式")
    return tickets


def evaluate_d8_8red2blue_official_backtest(draws: Sequence[SSQDraw], prize_records: Sequence[SSQPrizeGradeRecord]) -> dict[str, object]:
    ordered = sorted(draws, key=lambda draw: int(draw.issue))
    prizes = {record.issue: record for record in prize_records}
    evaluated = [draw for draw in ordered[WARMUP_DRAWS:] if draw.issue in prizes]
    if len(evaluated) != len(ordered[WARMUP_DRAWS:]):
        raise ValueError("8红+2蓝官方奖级历史不完整")
    state = FixedEnsembleState()
    for draw in ordered[:WARMUP_DRAWS]: state.score_then_update(draw)
    gross = net = cost = running = peak = max_dd = Decimal("0")
    breakdown = {tier: 0 for tier in GRADE_NAMES}
    red_pool_hits = 0
    blue_top2_hits = 0
    per_issue = []
    for draw in evaluated:
        red_probs, blue_probs, _ = state.predict()
        reference = build_diversified_portfolio_v2(red_probs, blue_probs)
        d8 = build_small_compound_8red1blue_v1(red_probs, blue_probs, reference)
        red = cast(list[int], d8["red"])
        blues = ranked_balls(blue_probs, 16)[:2]
        raw = expand_d8_two_blues(red, blues)
        tickets = tuple(SSQTicket(r, b) for r, b in raw)
        settled = settle_portfolio(tickets, SettlementDraw(draw.red, draw.blue), _official_prizes(prizes[draw.issue]), ticket_price_yuan=TICKET_PRICE)
        gross += settled.gross; net += settled.net; cost += settled.cost
        running += settled.total_profit; peak = max(peak, running); max_dd = max(max_dd, peak - running)
        red_pool_hits += len(set(red).intersection(draw.red))
        blue_top2_hits += int(draw.blue in blues)
        for tier, count in settled.prize_breakdown.items(): breakdown[tier] += count
        per_issue.append({"issue": draw.issue, "tickets": 56, "costYuan": f"{settled.cost:.2f}", "netPrizeYuan": f"{settled.net:.2f}", "prizeTierDistribution": settled.prize_breakdown, "redPoolHits": len(set(red).intersection(draw.red)), "blueTop2Hit": draw.blue in blues})
        state.score_then_update(draw)
    return {"schemaVersion": "ssq_d8_8red2blue_backtest_v1", "researchOnly": True, "predictionClaim": False, "formalRecommendationStatus": "uniform_abstain", "history": {"warmupPeriods": WARMUP_DRAWS, "evaluatedPeriods": len(evaluated), "firstEvaluatedIssue": evaluated[0].issue, "lastEvaluatedIssue": evaluated[-1].issue}, "summary": {"ticketsPerIssue": 56, "totalCostYuan": f"{cost:.2f}", "netPrizeYuan": f"{net:.2f}", "netProfitYuan": f"{net-cost:.2f}", "returnPerYuan": f"{net/cost:.4f}", "roi": f"{(net-cost)/cost:.4f}", "maximumDrawdownYuan": f"{max_dd:.2f}", "prizeTierDistribution": breakdown, "meanRedPoolHits": red_pool_hits/len(evaluated), "blueTop2HitRate": blue_top2_hits/len(evaluated)}, "perIssue": per_issue}
