"""排列五前3位层级平滑、后2位指数衰减的无泄漏分段直选模型。"""
from __future__ import annotations

import itertools
import math
from collections.abc import Sequence


def split_front3_tail2_lines(
    history: Sequence[tuple[int, int, int, int, int]], tail_half_life: float, line_count: int = 10
) -> list[tuple[int, int, int, int, int]]:
    if not history or tail_half_life <= 0 or not 1 <= line_count <= 243:
        raise ValueError("参数非法")
    if any(len(draw) != 5 or any(not 0 <= d <= 9 for d in draw) for draw in history):
        raise ValueError("历史格式非法")
    front_scores = []
    recent = history[-120:]
    for pos in range(3):
        all_counts = [0] * 10
        recent_counts = [0] * 10
        for draw in history: all_counts[draw[pos]] += 1
        for draw in recent: recent_counts[draw[pos]] += 1
        front_scores.append([
            .25 * (recent_counts[d] + 1) / (len(recent) + 10)
            + .75 * (all_counts[d] + 1) / (len(history) + 10)
            for d in range(10)
        ])
    tail_scores = [[0.0] * 10 for _ in range(2)]
    size = len(history)
    for index, draw in enumerate(history):
        weight = math.pow(.5, (size - 1 - index) / tail_half_life)
        for tail_pos, pos in enumerate((3, 4)):
            tail_scores[tail_pos][draw[pos]] += weight
    front_top = [sorted(range(10), key=lambda d: (-front_scores[p][d], d))[:3] for p in range(3)]
    tail_top = [sorted(range(10), key=lambda d: (-tail_scores[p][d], d))[:3] for p in range(2)]
    ranked = sorted(
        itertools.product(*front_top, *tail_top),
        key=lambda ticket: (
            -sum(front_scores[p][ticket[p]] for p in range(3))
            -sum(tail_scores[p][ticket[p + 3]] for p in range(2)),
            ticket,
        ),
    )
    return list(ranked[:line_count])
