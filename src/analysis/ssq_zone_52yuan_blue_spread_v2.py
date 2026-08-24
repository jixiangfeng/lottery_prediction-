"""双色球52元三区组合的蓝球分散覆盖版本。"""
from __future__ import annotations

from collections.abc import Sequence
from itertools import combinations
from typing import cast

from src.analysis.ssq_zone_52yuan_v1 import build_zone_52yuan_portfolio


def build_zone_52yuan_blue_spread_portfolio(red_ranking: Sequence[int], blue_ranking: Sequence[int]) -> dict[str, object]:
    """保留V1红球与三区形态，将8个蓝球排名分配给8张原始票。"""
    if len(blue_ranking) != 16 or set(blue_ranking) != set(range(1, 17)):
        raise ValueError("蓝球完整排名必须恰好包含01—16且不重复")
    base = build_zone_52yuan_portfolio(red_ranking, blue=blue_ranking[0])
    raw_groups = cast(list[dict[str, object]], base["sevenRedGroups"])
    raw_singles = cast(list[dict[str, object]], base["singleTickets"])
    groups = [{**group, "blue": blue_ranking[index]} for index, group in enumerate(raw_groups)]
    singles = [{**ticket, "blue": blue_ranking[index + 3]} for index, ticket in enumerate(raw_singles)]
    expanded = [
        {"red": list(red6), "blue": cast(int, group["blue"])}
        for group in groups
        for red6 in combinations(cast(list[int], group["red"]), 6)
    ] + [{"red": ticket["red"], "blue": ticket["blue"]} for ticket in singles]
    identities = {(tuple(cast(list[int], item["red"])), cast(int, item["blue"])) for item in expanded}
    if len(expanded) != 26 or len(identities) != 26:
        raise AssertionError("52元蓝球分散组合必须展开为26张唯一单式")
    return {
        "schemaVersion": "ssq_zone_52yuan_blue_spread_v2",
        "researchOnly": True,
        "predictionClaim": False,
        "formalRecommendationStatus": "uniform_abstain",
        "sevenRedGroups": groups,
        "singleTickets": singles,
        "expandedTickets": expanded,
        "audit": {"expandedUniqueTicketCount": 26, "costYuan": 52, "distinctAssignedBlues": len(set(blue_ranking[:8]))},
    }
