"""排列五连续指数衰减位置频率直选模型。"""
from __future__ import annotations

import itertools
import math
from collections.abc import Sequence


def exponentially_decayed_pl5_lines(
    history: Sequence[tuple[int, int, int, int, int]], half_life: float, line_count: int = 10
) -> list[tuple[int, int, int, int, int]]:
    if not history or half_life <= 0 or not 1 <= line_count <= 243:
        raise ValueError("半衰期或注数非法")
    if any(len(draw) != 5 or any(not 0 <= d <= 9 for d in draw) for draw in history):
        raise ValueError("历史格式非法")
    scores = [[0.0] * 10 for _ in range(5)]
    size = len(history)
    for index, draw in enumerate(history):
        weight = math.pow(0.5, (size - 1 - index) / half_life)
        for pos, digit in enumerate(draw):
            scores[pos][digit] += weight
    top = [sorted(range(10), key=lambda digit: (-scores[pos][digit], digit))[:3] for pos in range(5)]
    ranked = sorted(itertools.product(*top), key=lambda ticket: (-sum(scores[pos][d] for pos, d in enumerate(ticket)), ticket))
    return list(ranked[:line_count])
