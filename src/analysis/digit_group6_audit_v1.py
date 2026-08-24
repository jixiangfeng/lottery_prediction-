"""福彩3D/排列三不定位组选六候选构造。"""
from __future__ import annotations

from itertools import combinations
from collections.abc import Sequence


def _digit_counts(history: Sequence[tuple[int, int, int]]) -> list[int]:
    if not history:
        raise ValueError("历史不能为空")
    counts = [0] * 10
    for draw in history:
        if len(draw) != 3 or any(not 0 <= digit <= 9 for digit in draw):
            raise ValueError("三位数字历史非法")
        for digit in draw:
            counts[digit] += 1
    return counts


def _ranked_groups(counts: Sequence[int]) -> list[tuple[int, int, int]]:
    groups = list(combinations(range(10), 3))
    return sorted(groups, key=lambda group: (-sum(counts[digit] for digit in group), group))


def group6_five_lines(history: Sequence[tuple[int, int, int]]) -> list[tuple[int, int, int]]:
    """从120个组六组合按合并数字频率取前5注。"""
    return _ranked_groups(_digit_counts(history))[:5]


def group6_pool_compound(history: Sequence[tuple[int, int, int]], size: int) -> tuple[tuple[int, ...], list[tuple[int, int, int]]]:
    """合并数字频率TopN池展开不定位组六复式。"""
    if size not in {4, 5}:
        raise ValueError("组选六复式仅支持4码或5码")
    counts = _digit_counts(history)
    pool = tuple(sorted(range(10), key=lambda digit: (-counts[digit], digit))[:size])
    return tuple(sorted(pool)), list(combinations(sorted(pool), 3))
