"""不定位组六的数字暴露均衡选择器。"""
from __future__ import annotations

from collections import Counter
from collections.abc import Sequence


def select_balanced_group6(
    scored_groups: Sequence[tuple[tuple[int, int, int], float]],
    count: int = 10,
    exposure_penalty: float = 1.0,
) -> list[tuple[int, int, int]]:
    if count <= 0 or exposure_penalty < 0:
        raise ValueError("数量或暴露惩罚非法")
    unique = {group: score for group, score in scored_groups}
    if len(unique) < count or any(len(group) != 3 or tuple(sorted(group)) != group for group in unique):
        raise ValueError("组六候选不足或格式非法")
    exposure: Counter[int] = Counter()
    remaining = dict(unique)
    selected: list[tuple[int, int, int]] = []
    while len(selected) < count:
        group = min(
            remaining,
            key=lambda candidate: (
                -(remaining[candidate] - exposure_penalty * sum(exposure[digit] for digit in candidate)),
                candidate,
            ),
        )
        selected.append(group)
        exposure.update(group)
        del remaining[group]
    return selected
