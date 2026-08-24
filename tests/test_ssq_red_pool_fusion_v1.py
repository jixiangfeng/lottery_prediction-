from src.analysis.ssq_red_pool_fusion_v1 import fused_red_pool


def test_fused_red_pool_respects_extreme_weights_and_returns_eight_unique_balls():
    d8 = [0.0] * 33
    for ball in range(1, 9):
        d8[ball - 1] = 10 - ball
    frequency = [0] * 34
    for ball in range(26, 34):
        frequency[ball] = 40 - ball

    assert fused_red_pool(d8, frequency, d8_weight=1.0) == tuple(range(1, 9))
    assert fused_red_pool(d8, frequency, d8_weight=0.0) == tuple(range(26, 34))
    assert len(fused_red_pool(d8, frequency, d8_weight=0.5)) == 8
