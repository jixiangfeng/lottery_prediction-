from src.analysis.pl5_split_front3_tail2_v1 import split_front3_tail2_lines


def test_split_front3_tail2_returns_ten_unique_five_digit_tickets():
    history = [
        (1, 2, 3, 1, 1),
        (1, 2, 3, 1, 1),
        (1, 2, 3, 9, 9),
    ]

    lines = split_front3_tail2_lines(history, tail_half_life=0.5, line_count=10)

    assert len(lines) == len(set(lines)) == 10
    assert lines[0] == (1, 2, 3, 9, 9)
