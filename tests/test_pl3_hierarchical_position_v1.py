from src.analysis.pl3_hierarchical_position_v1 import hierarchical_position_lines


def test_hierarchical_position_lines_returns_ten_distinct_tickets():
    history = [(1, 2, 3), (1, 2, 4), (1, 5, 3), (8, 8, 8)]

    lines = hierarchical_position_lines(history, window=3, recent_weight=0.5, line_count=10)

    assert len(lines) == len(set(lines)) == 10
    assert all(len(ticket) == 3 for ticket in lines)
