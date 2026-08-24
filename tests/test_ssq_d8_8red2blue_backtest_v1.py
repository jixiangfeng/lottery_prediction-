from src.analysis.ssq_d8_8red2blue_backtest_v1 import expand_d8_two_blues


def test_expand_d8_two_blues_creates_56_distinct_tickets():
    reds = (1, 2, 3, 4, 5, 6, 7, 8)
    tickets = expand_d8_two_blues(reds, (1, 2))

    assert len(tickets) == len(set(tickets)) == 56
    assert {blue for _, blue in tickets} == {1, 2}
