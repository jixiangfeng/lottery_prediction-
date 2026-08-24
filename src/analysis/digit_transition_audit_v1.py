"""三位数字玩法的一阶位置转移与长期频率平滑模型。"""
from __future__ import annotations

import itertools
from collections.abc import Sequence


def transition_smoothed_lines(
    history: Sequence[tuple[int, int, int]],
    line_count: int = 10,
    transition_weight: float = 0.5,
) -> list[tuple[int, int, int]]:
    if len(history) < 2 or any(len(draw) != 3 for draw in history):
        raise ValueError("转移模型至少需要两期三位历史")
    if not 0.0 <= transition_weight <= 1.0 or not 1 <= line_count <= 27:
        raise ValueError("转移权重或注数非法")
    marginal = [[0] * 10 for _ in range(3)]
    transition = [[[0] * 10 for _ in range(10)] for _ in range(3)]
    for draw in history:
        for position, digit in enumerate(draw):
            if not 0 <= digit <= 9:
                raise ValueError("数字超出0—9范围")
            marginal[position][digit] += 1
    for previous, current in zip(history, history[1:]):
        for position, previous_digit in enumerate(previous):
            transition[position][previous_digit][current[position]] += 1
    previous = history[-1]
    scores: list[list[float]] = []
    for position in range(3):
        m_total = sum(marginal[position])
        t_total = sum(transition[position][previous[position]])
        scores.append([
            transition_weight * ((transition[position][previous[position]][digit] + 1) / (t_total + 10))
            + (1 - transition_weight) * ((marginal[position][digit] + 1) / (m_total + 10))
            for digit in range(10)
        ])
    top = [sorted(range(10), key=lambda digit: (-scores[pos][digit], digit))[:3] for pos in range(3)]
    ranked = sorted(
        itertools.product(*top),
        key=lambda ticket: (-sum(scores[pos][digit] for pos, digit in enumerate(ticket)), ticket),
    )
    return list(ranked[:line_count])
