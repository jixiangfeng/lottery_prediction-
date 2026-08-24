from src.analysis.digit_position_frequency_audit_v1 import (
    position_frequency_lines,
    two_by_two_by_two_plus3_lines,
)


def test_position_frequency_lines_are_prior_only_deterministic_and_unique():
    lines = position_frequency_lines([(1, 2, 3), (1, 2, 4), (1, 5, 3)], 3, 3)

    assert lines == [(1, 2, 3), (1, 2, 4), (1, 5, 3)]
    assert len(lines) == len(set(lines)) == 3


def test_two_by_two_by_two_plus3_keeps_eight_core_and_three_boundary_lines():
    history = [(1, 2, 3), (1, 2, 4), (1, 5, 3)]
    lines = two_by_two_by_two_plus3_lines(history)

    assert len(lines) == len(set(lines)) == 11
    assert set(lines[:8]) == {
        (0, 2, 3), (0, 2, 4), (0, 5, 3), (0, 5, 4),
        (1, 2, 3), (1, 2, 4), (1, 5, 3), (1, 5, 4),
    }
    assert all(line not in set(lines[:8]) for line in lines[8:])
