# -*- coding: utf-8 -*-
"""快乐8选十审计 v1 的 TDD 契约。"""

from __future__ import annotations

import pytest

from src.analysis.kl8_x10_audit_v1 import (
    KL8_PRIZE_TYPES,
    AuditConfig,
    build_kl8_source_url,
    expand_group,
    greedy_groups,
    settle_tickets,
    validate_kl8_record,
)


def test_official_url_is_fixed_to_kl8():
    url = build_kl8_source_url(2)
    assert "name=kl8" in url and "pageNo=2" in url
    assert "pageSize=100" in url


def test_validate_official_kl8_record_and_prize_types():
    raw = {
        "name": "快乐8",
        "code": "2026001",
        "date": "2026-01-02",
        "red": ",".join(f"{n:02d}" for n in range(1, 21)),
        "blue": "",
        "prizegrades": [
            {"type": key, "typenum": "0", "typemoney": "100"} for key in KL8_PRIZE_TYPES
        ],
    }
    record = validate_kl8_record(raw, build_kl8_source_url(1))
    assert record.numbers == tuple(range(1, 21))
    assert set(record.prizegrades) == set(KL8_PRIZE_TYPES)


def test_expand_each_11_group_to_eleven_distinct_10_tickets():
    tickets = expand_group(tuple(range(1, 12)))
    assert len(tickets) == 11
    assert len(set(tickets)) == 11
    assert all(len(ticket) == 10 for ticket in tickets)


def test_greedy_groups_are_three_11_codes_and_deterministic():
    groups = greedy_groups([1] * 80, group_count=3)
    assert groups == greedy_groups([1] * 80, group_count=3)
    assert len(groups) == 3 and all(len(group) == 11 for group in groups)
    assert len({ticket for group in groups for ticket in expand_group(group)}) == 33


def test_settlement_maps_each_ticket_to_official_x10z_grade():
    groups = [
        (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11),
        (12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22),
        (23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33),
    ]
    prizes = {key: (1 if key == "x10z10" else 0) for key in KL8_PRIZE_TYPES}
    result = settle_tickets(groups, set(range(1, 21)), prizes, unit_cost=2)
    assert result.ticket_count == 33
    assert result.hit_counts[10] == 11
    assert result.return_yuan == 11


def test_audit_gate_fails_closed_when_blocks_are_incomplete():
    config = AuditConfig(warmup=240, development=500, validation=500, freeze=500)
    with pytest.raises(ValueError, match="uniform_abstain"):
        config.require_complete(1239)
