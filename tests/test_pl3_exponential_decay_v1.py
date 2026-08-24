from src.analysis.pl3_exponential_decay_v1 import exponentially_decayed_position_lines


def test_exponential_decay_prefers_recent_position_observation_and_returns_ten_tickets():
    history = [(1, 1, 1), (1, 1, 1), (9, 9, 9)]

    lines = exponentially_decayed_position_lines(history, half_life=0.5, line_count=10)

    assert len(lines) == len(set(lines)) == 10
    assert lines[0] == (9, 9, 9)
