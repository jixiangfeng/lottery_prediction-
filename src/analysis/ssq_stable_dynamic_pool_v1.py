"""双色球稳定Top8与动态Top8的固定8红融合。"""
from __future__ import annotations
from collections.abc import Sequence


def stable_dynamic_red_pool(stable_ranked: Sequence[int], dynamic_ranked: Sequence[int]) -> tuple[int, ...]:
    if len(stable_ranked) != 8 or len(dynamic_ranked) != 8 or len(set(stable_ranked)) != 8 or len(set(dynamic_ranked)) != 8:
        raise ValueError("稳定或动态Top8非法")
    selected = list(stable_ranked[:6])
    for ball in dynamic_ranked:
        if ball not in selected:
            selected.append(ball)
        if len(selected) == 8:
            break
    for ball in stable_ranked:
        if ball not in selected:
            selected.append(ball)
        if len(selected) == 8:
            break
    return tuple(sorted(selected))
