"""排列三近期位置频率与全历史先验的层级平滑直选模型。"""
from __future__ import annotations

import itertools
from collections.abc import Sequence


def hierarchical_position_lines(
    history: Sequence[tuple[int, int, int]], window: int, recent_weight: float, line_count: int = 10
) -> list[tuple[int, int, int]]:
    if not history or window <= 0 or not 0 <= recent_weight <= 1 or not 1 <= line_count <= 27:
        raise ValueError("参数非法")
    if any(len(draw) != 3 or any(not 0 <= digit <= 9 for digit in draw) for draw in history):
        raise ValueError("历史格式非法")
    recent = history[-window:]
    scores = []
    for pos in range(3):
        all_counts = [0] * 10
        recent_counts = [0] * 10
        for draw in history: all_counts[draw[pos]] += 1
        for draw in recent: recent_counts[draw[pos]] += 1
        total_all, total_recent = len(history), len(recent)
        scores.append([
            recent_weight * (recent_counts[d] + 1) / (total_recent + 10)
            + (1 - recent_weight) * (all_counts[d] + 1) / (total_all + 10)
            for d in range(10)
        ])
    top = [sorted(range(10), key=lambda d: (-scores[p][d], d))[:3] for p in range(3)]
    ranked = sorted(itertools.product(*top), key=lambda t: (-sum(scores[p][d] for p,d in enumerate(t)), t))
    return list(ranked[:line_count])
