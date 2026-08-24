# -*- coding: utf-8 -*-
"""大乐透普通单式的可复用核心规则。

只处理前区 5 个（1--35）、后区 2 个（1--12）的非追加玩法；候选池和
票面选择均为确定性函数，方便复现与审计。
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from itertools import combinations
from typing import Mapping, Sequence

FRONT_UPPER = 35
BACK_UPPER = 12
FRONT_COUNT = 5
BACK_COUNT = 2
TOP_FRONT_COUNT = 8
TOP_BACK_COUNT = 3
FORMAL_TICKET_COUNT = 35
FULL_POOL_SIZE = 168

Ticket = tuple[tuple[int, ...], tuple[int, ...]]

PRIZE_RULES: Mapping[tuple[int, int], str] = {
    (5, 2): "一等奖",
    (5, 1): "二等奖",
    (5, 0): "三等奖",
    (4, 2): "四等奖",
    (4, 1): "五等奖",
    (3, 2): "六等奖",
    (4, 0): "七等奖",
    (3, 1): "七等奖",
    (2, 2): "七等奖",
    (3, 0): "八等奖",
    (2, 1): "八等奖",
    (1, 2): "八等奖",
    (0, 2): "八等奖",
}


@dataclass(frozen=True)
class DLTDraw:
    """一期开奖结果及从官方 ``prizeLevelList`` 提取的非追加单注奖金。"""

    issue: str
    draw_date: str
    front: tuple[int, ...]
    back: tuple[int, ...]
    prize_amounts: Mapping[str, int]


@dataclass(frozen=True)
class CandidatePool:
    """按历史频率产生的 Top8/Top3 及其完整 168 张单式展开。"""

    front: tuple[int, ...]
    back: tuple[int, ...]
    tickets: tuple[Ticket, ...]


def _parse_zone(
    value: object, expected_count: int, upper: int, label: str
) -> tuple[int, ...]:
    try:
        numbers = tuple(
            sorted(int(part) for part in str(value).replace(",", " ").split())
        )
    except ValueError as exc:
        raise ValueError(f"{label}号码必须为整数") from exc
    if len(numbers) != expected_count:
        raise ValueError(f"{label}号码数量必须为{expected_count}个")
    if len(set(numbers)) != expected_count:
        raise ValueError(f"{label}号码不能重复")
    if not all(1 <= number <= upper for number in numbers):
        raise ValueError(f"{label}号码必须在1至{upper}范围内")
    return numbers


def prize_amounts_from_official(prize_levels: object) -> dict[str, int]:
    """从官方奖级列表读取非追加奖级的单注金额，不推算或混入追加奖金。"""
    if not isinstance(prize_levels, list):
        raise ValueError("官方prizeLevelList必须为列表")

    amounts: dict[str, int] = {}
    for entry in prize_levels:
        if not isinstance(entry, Mapping):
            raise ValueError("官方奖级项必须为对象")
        level = str(entry.get("prizeLevel", "")).strip()
        if not level or "追加" in level:
            continue
        raw_amount = str(entry.get("stakeAmountFormat", "")).replace(",", "").strip()
        if not raw_amount.isdigit():
            raise ValueError(f"官方奖级{level}金额非法")
        amounts[level] = int(raw_amount)
    return amounts


def parse_official_draw(record: Mapping[str, object]) -> DLTDraw:
    """解析一条官方大乐透历史记录，并严格验证 5 前区 + 2 后区范围。"""
    issue = str(record.get("lotteryDrawNum", "")).strip()
    if not issue:
        raise ValueError("官方记录缺少期号")
    tokens = str(record.get("lotteryDrawResult", "")).replace(",", " ").split()
    if len(tokens) != FRONT_COUNT + BACK_COUNT:
        raise ValueError("官方大乐透结果必须恰有7个号码")
    front = _parse_zone(
        " ".join(tokens[:FRONT_COUNT]), FRONT_COUNT, FRONT_UPPER, "前区"
    )
    back = _parse_zone(" ".join(tokens[FRONT_COUNT:]), BACK_COUNT, BACK_UPPER, "后区")
    return DLTDraw(
        issue=issue,
        draw_date=str(record.get("lotteryDrawTime", ""))[:10],
        front=front,
        back=back,
        prize_amounts=prize_amounts_from_official(record.get("prizeLevelList")),
    )


def _top_by_frequency(
    history: Sequence[DLTDraw], zone: str, upper: int, count: int
) -> tuple[int, ...]:
    frequencies: Counter[int] = Counter()
    for draw in history:
        frequencies.update(getattr(draw, zone))
    return tuple(
        sorted(range(1, upper + 1), key=lambda number: (-frequencies[number], number))[
            :count
        ]
    )


def build_candidate_pool(history: Sequence[DLTDraw]) -> CandidatePool:
    """按频率降序、号码升序打破平手，展开 ``C(8,5)*C(3,2)=168`` 张票。"""
    if not history:
        raise ValueError("候选池至少需要一条历史记录")
    front = _top_by_frequency(history, "front", FRONT_UPPER, TOP_FRONT_COUNT)
    back = _top_by_frequency(history, "back", BACK_UPPER, TOP_BACK_COUNT)
    tickets = tuple(
        (front_ticket, back_ticket)
        for front_ticket in combinations(front, FRONT_COUNT)
        for back_ticket in combinations(back, BACK_COUNT)
    )
    if len(tickets) != FULL_POOL_SIZE:
        raise AssertionError("Top8/Top3完整候选池必须为168张")
    return CandidatePool(front, back, tickets)


def select_35_tickets(front: Sequence[int], back: Sequence[int]) -> tuple[Ticket, ...]:
    """从合法 Top8/Top3 完整池按确定性字典序选择 35 张唯一普通单式。"""
    normalized_front = _parse_zone(
        " ".join(map(str, front)), TOP_FRONT_COUNT, FRONT_UPPER, "前区"
    )
    normalized_back = _parse_zone(
        " ".join(map(str, back)), TOP_BACK_COUNT, BACK_UPPER, "后区"
    )
    full_pool = tuple(
        (front_ticket, back_ticket)
        for front_ticket in combinations(normalized_front, FRONT_COUNT)
        for back_ticket in combinations(normalized_back, BACK_COUNT)
    )
    if len(full_pool) != FULL_POOL_SIZE:
        raise AssertionError("完整池大小必须为168")
    tickets = full_pool[:FORMAL_TICKET_COUNT]
    if len(tickets) != FORMAL_TICKET_COUNT or len(set(tickets)) != FORMAL_TICKET_COUNT:
        raise AssertionError("正式候选必须是35张唯一票")
    return tickets


def classify_prize(front_hits: int, back_hits: int) -> str | None:
    """返回大乐透普通（非追加）单式奖级；未中奖时返回 ``None``。"""
    if not 0 <= front_hits <= FRONT_COUNT:
        raise ValueError("前区命中数必须在0至5范围内")
    if not 0 <= back_hits <= BACK_COUNT:
        raise ValueError("后区命中数必须在0至2范围内")
    return PRIZE_RULES.get((front_hits, back_hits))
