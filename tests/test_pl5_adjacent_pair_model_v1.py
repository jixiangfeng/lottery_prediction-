from src.analysis.pl5_adjacent_pair_model_v1 import adjacent_pair_lines


def test_adjacent_pair_lines_prioritize_repeated_joint_pattern():
    history = [
        (1, 2, 3, 4, 5),
        (1, 2, 3, 4, 5),
        (9, 9, 9, 9, 9),
    ]

    lines = adjacent_pair_lines(history, pair_weight=1.0, line_count=10)

    assert len(lines) == len(set(lines)) == 10
    assert lines[0] == (1, 2, 3, 4, 5)
