from collections import Counter

from src.analysis.group6_balanced_coverage_v1 import select_balanced_group6


def test_balanced_group6_spreads_exposure_when_base_scores_tie():
    groups = [
        ((0, 1, 2), 1.0), ((0, 1, 3), 1.0), ((0, 1, 4), 1.0),
        ((2, 3, 4), 1.0), ((5, 6, 7), 1.0), ((5, 6, 8), 1.0),
        ((5, 7, 9), 1.0), ((6, 8, 9), 1.0), ((7, 8, 9), 1.0),
        ((2, 3, 9), 1.0), ((4, 5, 8), 1.0), ((1, 6, 7), 1.0),
    ]

    selected = select_balanced_group6(groups, count=10, exposure_penalty=1.0)
    exposure = Counter(digit for group in selected for digit in group)

    assert len(selected) == len(set(selected)) == 10
    assert max(exposure.values()) - min(exposure.values()) <= 2
