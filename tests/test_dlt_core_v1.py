# -*- coding: utf-8 -*-
"""大乐透核心规则 v1 的 TDD 契约。"""

from __future__ import annotations

from itertools import combinations

import pytest

from src.analysis.dlt_core_v1 import (
    FORMAL_TICKET_COUNT,
    FULL_POOL_SIZE,
    DLTDraw,
    build_candidate_pool,
    classify_prize,
    parse_official_draw,
    prize_amounts_from_official,
    select_35_tickets,
)


def official_record(**overrides: object) -> dict[str, object]:
    record: dict[str, object] = {
        "lotteryDrawNum": "24001",
        "lotteryDrawTime": "2024-01-01",
        "lotteryDrawResult": "01 02 03 04 05 01 02",
        "prizeLevelList": [
            {"prizeLevel": "一等奖", "stakeAmountFormat": "10000000"},
            {"prizeLevel": "一等奖(追加)", "stakeAmountFormat": "8000000"},
            {"prizeLevel": "二等奖", "stakeAmountFormat": "100000"},
            {"prizeLevel": "三等奖", "stakeAmountFormat": "10000"},
            {"prizeLevel": "四等奖", "stakeAmountFormat": "3000"},
            {"prizeLevel": "五等奖", "stakeAmountFormat": "300"},
            {"prizeLevel": "六等奖", "stakeAmountFormat": "200"},
            {"prizeLevel": "七等奖", "stakeAmountFormat": "100"},
            {"prizeLevel": "八等奖", "stakeAmountFormat": "15"},
        ],
    }
    record.update(overrides)
    return record


def test_parse_official_draw_splits_five_front_and_two_back_and_extracts_amounts():
    draw = parse_official_draw(official_record())

    assert draw == DLTDraw(
        issue="24001",
        draw_date="2024-01-01",
        front=(1, 2, 3, 4, 5),
        back=(1, 2),
        prize_amounts={
            "一等奖": 10_000_000,
            "二等奖": 100_000,
            "三等奖": 10_000,
            "四等奖": 3_000,
            "五等奖": 300,
            "六等奖": 200,
            "七等奖": 100,
            "八等奖": 15,
        },
    )


@pytest.mark.parametrize(
    ("result", "message"),
    [
        ("01 02 03 04 05 01", "7个"),
        ("01 02 03 04 36 01 02", "前区"),
        ("01 02 03 04 05 00 02", "后区"),
        ("01 01 03 04 05 01 02", "前区"),
        ("01 02 03 04 05 01 01", "后区"),
    ],
)
def test_parse_official_draw_rejects_wrong_count_out_of_range_or_duplicate_numbers(
    result: str, message: str
):
    with pytest.raises(ValueError, match=message):
        parse_official_draw(official_record(lotteryDrawResult=result))


def test_candidate_pool_ranks_frequency_descending_then_number_ascending_and_is_full_168():
    history = (
        DLTDraw("1", "2024-01-01", (1, 2, 3, 4, 5), (1, 2), {}),
        DLTDraw("2", "2024-01-02", (1, 2, 3, 4, 6), (1, 3), {}),
        DLTDraw("3", "2024-01-03", (1, 2, 3, 7, 8), (2, 3), {}),
    )

    pool = build_candidate_pool(history)

    assert pool.front == (1, 2, 3, 4, 5, 6, 7, 8)
    assert pool.back == (1, 2, 3)
    assert len(pool.tickets) == FULL_POOL_SIZE == 168
    assert pool.tickets == tuple(
        (front, back)
        for front in combinations(pool.front, 5)
        for back in combinations(pool.back, 2)
    )


def test_select_35_tickets_is_deterministic_unique_and_from_the_full_pool():
    pool = build_candidate_pool(
        (DLTDraw("1", "2024-01-01", (1, 2, 3, 4, 5), (1, 2), {}),)
    )
    # 直接用完整 Top8/Top3，以避免历史不足以覆盖所有候选号码。
    tickets = select_35_tickets(tuple(range(1, 9)), (1, 2, 3))

    full = {
        (front, back)
        for front in combinations(range(1, 9), 5)
        for back in combinations((1, 2, 3), 2)
    }
    assert tickets == select_35_tickets(tuple(range(1, 9)), (1, 2, 3))
    assert len(tickets) == len(set(tickets)) == FORMAL_TICKET_COUNT == 35
    assert set(tickets) <= full
    assert len(full) == FULL_POOL_SIZE
    assert pool.tickets  # pool API returns a concrete, non-empty expansion.


@pytest.mark.parametrize(
    ("front_hits", "back_hits", "expected"),
    [
        (5, 2, "一等奖"),
        (5, 1, "二等奖"),
        (5, 0, "三等奖"),
        (4, 2, "四等奖"),
        (4, 1, "五等奖"),
        (3, 2, "六等奖"),
        (4, 0, "七等奖"),
        (3, 1, "七等奖"),
        (2, 2, "七等奖"),
        (3, 0, "八等奖"),
        (2, 1, "八等奖"),
        (1, 2, "八等奖"),
        (0, 2, "八等奖"),
        (2, 0, None),
        (1, 1, None),
        (0, 0, None),
    ],
)
def test_non_additional_prize_mapping_is_official(
    front_hits: int, back_hits: int, expected: str | None
):
    assert classify_prize(front_hits, back_hits) == expected


def test_prize_amounts_only_use_non_additional_official_prize_level_list_entries():
    amounts = prize_amounts_from_official(official_record()["prizeLevelList"])

    assert amounts["一等奖"] == 10_000_000
    assert "一等奖(追加)" not in amounts


def test_prize_amounts_reject_malformed_official_amount():
    with pytest.raises(ValueError, match="金额"):
        prize_amounts_from_official(
            [{"prizeLevel": "一等奖", "stakeAmountFormat": "未知"}]
        )
