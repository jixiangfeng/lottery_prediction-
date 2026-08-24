"""双色球52元三区覆盖组合：3张7+1与5张6+1。"""
from __future__ import annotations

from collections.abc import Sequence
from itertools import combinations

ZONE_SHAPES_7 = ((2, 3, 2), (3, 2, 2), (2, 2, 3))
ZONE_SHAPES_6 = ((2, 2, 2), (1, 3, 2), (2, 3, 1), (3, 1, 2), (1, 2, 3))
ZONES = (range(1, 12), range(12, 23), range(23, 34))


def _zone_rankings(red_ranking: Sequence[int]) -> tuple[tuple[int, ...], ...]:
    if len(red_ranking) != 33 or set(red_ranking) != set(range(1, 34)):
        raise ValueError("红球完整排名必须恰好包含01—33且不重复")
    return tuple(tuple(ball for ball in red_ranking if ball in zone) for zone in ZONES)


def build_zone_52yuan_portfolio(red_ranking: Sequence[int], blue: int) -> dict[str, object]:
    """按固定三区形态和区内排名轮换构造26张唯一单式，成本52元。"""
    if blue < 1 or blue > 16:
        raise ValueError("蓝球范围必须为01—16")
    rankings = _zone_rankings(red_ranking)
    cursors = [0, 0, 0]

    def candidate(shape: tuple[int, int, int], shift: int = 0) -> tuple[int, ...]:
        balls: list[int] = []
        for index, count in enumerate(shape):
            zone = rankings[index]
            balls.extend(zone[(cursors[index] + shift + offset) % len(zone)] for offset in range(count))
        return tuple(sorted(balls))

    def select(shape: tuple[int, int, int], blocked: set[tuple[int, ...]]) -> tuple[int, ...]:
        for shift in range(33):
            red = candidate(shape, shift)
            if red not in blocked:
                for index, count in enumerate(shape):
                    cursors[index] = (cursors[index] + shift + count) % len(rankings[index])
                return red
        raise ValueError("固定分区形态无法构造唯一红球组合")

    seven_groups: list[tuple[int, ...]] = []
    expanded_reds: set[tuple[int, ...]] = set()
    for shape in ZONE_SHAPES_7:
        group = select(shape, set(seven_groups))
        seven_groups.append(group)
        expanded_reds.update(combinations(group, 6))
    singles: list[tuple[int, ...]] = []
    blocked = expanded_reds.copy()
    for shape in ZONE_SHAPES_6:
        ticket = select(shape, blocked)
        singles.append(ticket)
        blocked.add(ticket)
    expanded = [(*red, blue) for group in seven_groups for red in combinations(group, 6)]
    expanded.extend([(*red, blue) for red in singles])
    if len(expanded) != 26 or len(set(expanded)) != 26:
        raise AssertionError("52元组合必须展开为26张全局唯一单式")
    return {
        "schemaVersion": "ssq_zone_52yuan_v1",
        "researchOnly": True,
        "predictionClaim": False,
        "formalRecommendationStatus": "uniform_abstain",
        "sevenRedGroups": [{"red": list(red), "blue": blue, "zoneShape": shape} for red, shape in zip(seven_groups, ZONE_SHAPES_7)],
        "singleTickets": [{"red": list(red), "blue": blue, "zoneShape": shape} for red, shape in zip(singles, ZONE_SHAPES_6)],
        "expandedTickets": [{"red": list(item[:6]), "blue": item[6]} for item in expanded],
        "audit": {"expandedUniqueTicketCount": len(set(expanded)), "costYuan": len(expanded) * 2},
    }
