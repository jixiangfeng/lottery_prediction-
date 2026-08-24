"""双色球全历史边际频率Top12内的共现平滑8红构造。"""
from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from itertools import combinations


def pair_smoothed_top8(history: Sequence[Sequence[int]], pair_weight: float) -> tuple[int, ...]:
    """在边际频率Top12内，贪心融合边际概率和已选球条件共现概率。"""
    if not history or not 0 <= pair_weight <= 1:
        raise ValueError("历史不能为空且共现权重必须在0到1之间")
    frequency: Counter[int] = Counter()
    pairs: Counter[tuple[int, int]] = Counter()
    for draw in history:
        balls = tuple(sorted(draw))
        if len(balls) != 6 or len(set(balls)) != 6 or any(ball < 1 or ball > 33 for ball in balls):
            raise ValueError("历史红球必须为6个不重复的01—33号码")
        frequency.update(balls)
        pairs.update(combinations(balls, 2))
    candidates = sorted(range(1, 34), key=lambda ball: (-frequency[ball], ball))[:12]
    draws = len(history)
    selected: list[int] = []
    while len(selected) < 8:
        def score(ball: int) -> tuple[float, int]:
            marginal = frequency[ball] / draws
            if not selected:
                conditional = marginal
            else:
                conditional = sum(
                    (pairs[(chosen, ball) if chosen < ball else (ball, chosen)] + 1)
                    / (frequency[chosen] + 2)
                    for chosen in selected
                ) / len(selected)
            return ((1 - pair_weight) * marginal + pair_weight * conditional, -ball)
        chosen = max((ball for ball in candidates if ball not in selected), key=score)
        selected.append(chosen)
    return tuple(sorted(selected))
