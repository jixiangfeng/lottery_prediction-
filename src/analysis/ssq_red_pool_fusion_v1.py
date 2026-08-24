"""双色球D8概率排名与全历史频率排名融合红球池。"""
from __future__ import annotations
from collections.abc import Sequence


def fused_red_pool(d8_probabilities: Sequence[float], frequency_counts: Sequence[float], d8_weight: float) -> tuple[int, ...]:
    if len(d8_probabilities) != 33 or len(frequency_counts) != 34 or not 0 <= d8_weight <= 1:
        raise ValueError("概率、频率或权重非法")
    d8_rank = {ball: rank for rank, ball in enumerate(sorted(range(1,34),key=lambda b:(-d8_probabilities[b-1],b)),start=1)}
    freq_rank = {ball: rank for rank, ball in enumerate(sorted(range(1,34),key=lambda b:(-frequency_counts[b],b)),start=1)}
    ranked=sorted(range(1,34),key=lambda b:(d8_weight*d8_rank[b]+(1-d8_weight)*freq_rank[b],b))[:8]
    return tuple(sorted(ranked))
