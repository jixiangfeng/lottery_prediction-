# -*- coding: utf-8 -*-
"""大乐透39张唯一覆盖构造v2；不生成未来候选。"""
from __future__ import annotations

import itertools
from typing import Sequence

from src.analysis.dlt_top8_top3_audit_v1 import Ticket


def build_39_unique_cover(front: Sequence[int], back: Sequence[int]) -> tuple[Ticket, ...]:
    """从Top8×Top3的168张池中确定性选39张唯一票。"""
    if len(front) != 8 or len(set(front)) != 8 or len(back) != 3 or len(set(back)) != 3:
        raise ValueError("固定构造要求前区Top8与后区Top3")
    front_rank = {n: 8 - i for i, n in enumerate(front)}
    back_rank = {n: 3 - i for i, n in enumerate(back)}
    remaining = {
        (tuple(sorted(red)), tuple(sorted(blue)))
        for red in itertools.combinations(front, 5)
        for blue in itertools.combinations(back, 2)
    }
    selected: list[Ticket] = []
    covered_pairs: set[tuple[int, int]] = set()
    covered_front: set[tuple[int, ...]] = set()
    covered_back: set[tuple[int, ...]] = set()
    while len(selected) < 39:
        def key(ticket: Ticket) -> tuple[int, int, int, tuple[tuple[int, ...], tuple[int, ...]]]:
            red, blue = ticket
            pairs = {(r, b) for r in red for b in blue}
            return (
                len(pairs - covered_pairs),
                int(red not in covered_front) + int(blue not in covered_back),
                sum(front_rank[n] for n in red) + sum(back_rank[n] for n in blue),
                tuple(tuple(-n for n in part) for part in ticket),
            )
        best = max(remaining, key=key)
        selected.append(best)
        remaining.remove(best)
        red, blue = best
        covered_pairs |= {(r, b) for r in red for b in blue}
        covered_front.add(red)
        covered_back.add(blue)
    return tuple(selected)
