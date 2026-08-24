# -*- coding: utf-8 -*-
"""大乐透 Top8+Top3 独立审计 v1 的先行 TDD 契约。"""

from __future__ import annotations

import itertools
import random

import pytest

from src.analysis.dlt_top8_top3_audit_v1 import (
    AuditConfig,
    DLTDraw,
    build_35_ticket_cover,
    candidate_pool,
    classify_prize,
    parse_official_history,
    run_audit,
    settle_tickets,
    uniform_random_tickets,
)


def draw(issue: str, front: tuple[int, ...], back: tuple[int, ...]) -> DLTDraw:
    return DLTDraw(
        issue=issue,
        draw_date="2020-01-01",
        front=front,
        back=back,
        prizes={
            "一等奖": 10000000,
            "二等奖": 100000,
            "三等奖": 10000,
            "四等奖": 3000,
            "五等奖": 300,
            "六等奖": 10,
            "七等奖": 5,
        },
    )


def test_candidate_pool_is_exactly_top8_top3_expansion():
    history = [
        draw("1", (1, 2, 3, 4, 5), (1, 2)),
        draw("2", (1, 2, 3, 4, 6), (1, 3)),
        draw("3", (1, 2, 3, 7, 8), (2, 3)),
    ]
    front, back, tickets = candidate_pool(history)
    assert front == (1, 2, 3, 4, 5, 6, 7, 8)
    assert back == (1, 2, 3)
    assert len(tickets) == 168
    assert tickets == tuple(
        (f, b)
        for f in itertools.combinations(front, 5)
        for b in itertools.combinations(back, 2)
    )


def test_cover_is_deterministic_35_unique_tickets_and_subset_of_full_pool():
    front = tuple(range(1, 9))
    back = (1, 2, 3)
    tickets = build_35_ticket_cover(front, back)
    assert tickets == build_35_ticket_cover(front, back)
    assert len(tickets) == len(set(tickets)) == 35
    assert set(tickets).issubset(
        set(candidate_pool([draw("1", front[:5], back[:2])])[2])
    )
    assert {b for _, b in tickets} == set(itertools.combinations(back, 2))


def test_prize_mapping_uses_dlt_front_and_back_match_rules_without_additional():
    assert classify_prize(5, 2, 7) == "一等奖"
    assert classify_prize(4, 2, 7) == "三等奖"
    assert classify_prize(3, 2, 7) == "四等奖"
    assert classify_prize(2, 2, 7) == "五等奖"
    assert classify_prize(0, 2, 7) == "六等奖"
    assert classify_prize(2, 0, 7) == "七等奖"
    assert classify_prize(1, 0, 7) is None
    # 历史六奖级时期不把七等奖规则追溯加入。
    assert classify_prize(2, 0, 6) is None


def test_settlement_uses_each_issue_official_non_additional_prize_amount():
    tickets = (((1, 2, 3, 4, 5), (1, 2)), ((1, 2, 3, 4, 5), (3, 4)))
    result = settle_tickets(tickets, draw("1", (1, 2, 3, 4, 5), (1, 2)))
    assert result.ticket_count == 2
    assert result.awards == {"一等奖": 1, "三等奖": 1}
    assert result.return_yuan == 10010000
    assert result.cost_yuan == 4


def test_uniform_baseline_is_fixed_seed_prior_only_and_returns_35_valid_tickets():
    first = uniform_random_tickets(random.Random(20260813), 35)
    second = uniform_random_tickets(random.Random(20260813), 35)
    assert first == second
    assert len(first) == 35
    assert all(len(f) == 5 and len(b) == 2 for f, b in first)
    assert all(len(set(f)) == 5 and len(set(b)) == 2 for f, b in first)


def test_parse_official_history_rejects_missing_non_additional_prize_data():
    raw = [
        {
            "lotteryDrawNum": "24001",
            "lotteryDrawTime": "2024-01-01",
            "lotteryDrawResult": "01 02 03 04 05 01 02",
            "prizeLevelList": [
                {"prizeLevel": "一等奖(追加)", "stakeAmountFormat": "1"}
            ],
        }
    ]
    with pytest.raises(ValueError, match="非追加"):
        parse_official_history(raw)


def test_audit_never_reads_future_draw_to_construct_a_ticket_and_reports_gate():
    records = [
        draw(str(i), tuple(range(1 + (i % 3), 6 + (i % 3))), (1, 2))
        for i in range(1, 61)
    ]
    report = run_audit(
        records,
        AuditConfig(
            warmup=10, development=20, validation=15, freeze=15, bootstrap_samples=50
        ),
    )
    assert report["protocol"]["formalCandidate"] == "top8_top3_cover35"
    assert report["candidatePool"]["fullTicketCount"] == 168
    assert report["candidatePool"]["formalTicketCount"] == 35
    assert report["integrity"]["futureCandidatesGenerated"] is False
    assert report["integrity"]["maximumConsumedIndex"] == 59
    assert report["freezeGate"]["status"] in {"pass", "fail"}
    assert set(report["segments"]) == {"development", "validation", "freeze"}
