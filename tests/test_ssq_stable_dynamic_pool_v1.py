from src.analysis.ssq_stable_dynamic_pool_v1 import stable_dynamic_red_pool


def test_stable_dynamic_pool_keeps_top6_and_adds_dynamic_only_outside_stable_pool():
    stable = (1, 2, 3, 4, 5, 6, 7, 8)
    dynamic = (9, 10, 3, 4, 5, 6, 7, 8)

    pool = stable_dynamic_red_pool(stable, dynamic)

    assert pool == (1, 2, 3, 4, 5, 6, 9, 10)


def test_stable_dynamic_pool_fills_from_stable_when_dynamic_has_no_new_balls():
    stable = (1, 2, 3, 4, 5, 6, 7, 8)

    assert stable_dynamic_red_pool(stable, stable) == stable
