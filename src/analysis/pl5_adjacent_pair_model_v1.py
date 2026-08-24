"""排列五相邻位置二元共现与边际频率平滑模型。"""
from __future__ import annotations

import itertools
from collections import Counter
from collections.abc import Sequence


def adjacent_pair_lines(
    history: Sequence[tuple[int, int, int, int, int]], pair_weight: float, line_count: int = 10
) -> list[tuple[int, int, int, int, int]]:
    if not history or not 0 <= pair_weight <= 1 or not 1 <= line_count <= 100000:
        raise ValueError("参数非法")
    if any(len(draw) != 5 or any(not 0 <= d <= 9 for d in draw) for draw in history):
        raise ValueError("历史格式非法")
    marginal = [[0] * 10 for _ in range(5)]
    pairs = [Counter() for _ in range(4)]
    for draw in history:
        for pos, digit in enumerate(draw): marginal[pos][digit] += 1
        for pos in range(4): pairs[pos][(draw[pos], draw[pos + 1])] += 1
    max_marginal = [max(row) or 1 for row in marginal]
    max_pairs = [max(counter.values()) or 1 for counter in pairs]
    candidates = []
    for ticket in itertools.product(range(10), repeat=5):
        margin_score = sum(marginal[pos][digit] / max_marginal[pos] for pos, digit in enumerate(ticket))
        pair_score = sum(pairs[pos][(ticket[pos], ticket[pos + 1])] / max_pairs[pos] for pos in range(4))
        score = (1 - pair_weight) * margin_score / 5 + pair_weight * pair_score / 4
        candidates.append((score, ticket))
    candidates.sort(key=lambda item: (-item[0], item[1]))
    return [ticket for _, ticket in candidates[:line_count]]
