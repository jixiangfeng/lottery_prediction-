# -*- coding: utf-8 -*-
"""双色球4胆9拖1蓝 recent120 单一挑战者测试。"""

from __future__ import annotations

import pytest

from src.analysis.ssq_history import SSQDraw


def _draw(issue: int, red: tuple[int, ...], blue: int = 1) -> SSQDraw:
    return SSQDraw(
        issue=str(issue),
        draw_date="2026-01-01",
        red=red,
        blue=blue,
        source_url="https://www.cwl.gov.cn/example",
        raw_hash=f"{issue:064x}"[-64:],
        raw={},
    )


def test_recent120_frequency_ranking_ignores_older_draw_and_uses_ball_tie_break() -> (
    None
):
    from src.analysis.ssq_dantuo_4dan_9tuo_blue1_recent120_v1 import (
        rank_recent120_reds,
    )

    history = [_draw(1, (28, 29, 30, 31, 32, 33))]
    history.extend(_draw(issue, (1, 2, 3, 4, 5, 6)) for issue in range(2, 122))

    assert rank_recent120_reds(history)[:13] == tuple(range(1, 14))


def test_challenger_reuses_current_baseline_blue_and_keeps_frozen_contract(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import src.analysis.ssq_dantuo_4dan_9tuo_blue1_recent120_v1 as module

    history = [
        _draw(issue, (1, 2, 3, 4, 5, 6), blue=issue % 16 + 1) for issue in range(1, 121)
    ]
    calls: list[tuple[str, ...]] = []

    def fake_baseline(draws: list[SSQDraw]) -> dict[str, object]:
        calls.append(tuple(draw.issue for draw in draws))
        return {
            "basisIssue": draws[-1].issue,
            "redDan": ["20", "21", "22", "23"],
            "redTuo": [f"{ball:02d}" for ball in range(24, 33)],
            "blue": ["16"],
            "betCount": 36,
            "costYuan": 72,
        }

    monkeypatch.setattr(module, "generate_baseline_candidate", fake_baseline)
    candidate = module.generate_recent120_candidate(history)

    assert calls == [tuple(str(issue) for issue in range(1, 121))]
    assert candidate["candidateId"] == "PYTHON_SSQ_DANTUO_4DAN_9TUO_BLUE1_RECENT120_V1"
    assert candidate["status"] == "SHADOW_RESEARCH"
    assert candidate["formalRecommendationStatus"] == "uniform_abstain"
    assert candidate["redDan"] == ["01", "02", "03", "04"]
    assert candidate["redTuo"] == [f"{ball:02d}" for ball in range(5, 14)]
    assert candidate["blue"] == ["16"]
    assert candidate["betCount"] == 36
    assert candidate["costYuan"] == 72


def test_recent120_fails_closed_when_prefix_is_short_or_draw_is_malformed() -> None:
    from src.analysis.ssq_dantuo_4dan_9tuo_blue1_recent120_v1 import (
        generate_recent120_candidate,
        rank_recent120_reds,
    )

    with pytest.raises(ValueError, match="至少需要120期"):
        rank_recent120_reds(
            [_draw(issue, (1, 2, 3, 4, 5, 6)) for issue in range(1, 120)]
        )

    malformed = [_draw(issue, (1, 2, 3, 4, 5, 6)) for issue in range(1, 121)]
    malformed[-1] = _draw(120, (1, 1, 2, 3, 4, 5))
    with pytest.raises(ValueError, match="6个唯一红球"):
        generate_recent120_candidate(malformed)
