from src.analysis.digit_group6_audit_v1 import (
    group6_five_lines,
    group6_pool_compound,
)


def test_group6_five_lines_selects_five_distinct_unordered_groups():
    history = [(1, 2, 3), (1, 2, 4), (1, 5, 3)]

    lines = group6_five_lines(history)

    assert lines == [(1, 2, 3), (1, 2, 4), (1, 2, 5), (1, 3, 4), (1, 3, 5)]
    assert len(lines) == len(set(lines)) == 5


def test_group6_compounds_expand_exactly_four_and_ten_groups():
    history = [(1, 2, 3), (1, 2, 4), (1, 5, 3)]

    four_digits, four_groups = group6_pool_compound(history, 4)
    five_digits, five_groups = group6_pool_compound(history, 5)

    assert four_digits == (1, 2, 3, 4)
    assert len(four_groups) == 4
    assert five_digits == (1, 2, 3, 4, 5)
    assert len(five_groups) == 10
