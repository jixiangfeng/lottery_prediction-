from src.analysis.ssq_pair_smoothed_top8_v1 import pair_smoothed_top8


def test_pair_smoothed_top8_prefers_observed_cooccurrences_inside_frequency_pool():
    history = [(1, 2, 3, 4, 5, 6)] * 20 + [(1, 7, 8, 9, 10, 11)] * 20

    pool = pair_smoothed_top8(history, pair_weight=1.0)

    assert len(pool) == len(set(pool)) == 8
    assert {2, 3, 4, 5, 6}.issubset(pool)
