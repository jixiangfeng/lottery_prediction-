from src.analysis.digit_transition_audit_v1 import transition_smoothed_lines


def test_transition_smoothed_lines_returns_ten_distinct_three_digit_tickets():
    history = [
        (1, 2, 3),
        (4, 5, 6),
        (1, 2, 3),
        (4, 5, 7),
        (1, 2, 3),
    ]

    lines = transition_smoothed_lines(history, line_count=10, transition_weight=1.0)

    assert len(lines) == len(set(lines)) == 10
    assert all(len(ticket) == 3 and all(0 <= digit <= 9 for digit in ticket) for ticket in lines)
    assert lines[0] == (4, 5, 6)
