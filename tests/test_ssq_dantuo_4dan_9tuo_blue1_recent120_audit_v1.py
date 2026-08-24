# -*- coding: utf-8 -*-
"""双色球4胆9拖1蓝 recent120 冻结三路审计测试。"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from typing import Iterable

import pytest

from src.analysis.ssq_history import SSQDraw


def _draws(count: int) -> list[SSQDraw]:
    return [
        SSQDraw(
            issue=str(2020000 + index),
            draw_date="2026-01-01",
            red=tuple(((index + offset - 1) % 33) + 1 for offset in range(6)),
            blue=(index - 1) % 16 + 1,
            source_url="https://www.cwl.gov.cn/example",
            raw_hash=f"{index:064x}"[-64:],
            raw={},
        )
        for index in range(1, count + 1)
    ]


def _candidate(
    history: Iterable[SSQDraw],
    dan: tuple[int, ...] = (1, 2, 3, 4),
    tuo: tuple[int, ...] = tuple(range(5, 14)),
    blue: int = 1,
) -> dict[str, object]:
    ordered = list(history)
    return {
        "basisIssue": ordered[-1].issue,
        "redDan": [f"{ball:02d}" for ball in dan],
        "redTuo": [f"{ball:02d}" for ball in tuo],
        "blue": [f"{blue:02d}"],
        "betCount": 36,
        "costYuan": 72,
    }


def _random_plan(
    target_issue: str,
    dan: tuple[int, ...] = (1, 2, 3, 4),
    tuo: tuple[int, ...] = tuple(range(5, 14)),
    blue: int = 1,
) -> dict[str, object]:
    return {
        "targetIssue": target_issue,
        "redDan": list(dan),
        "redTuo": list(tuo),
        "blue": blue,
        "ticketsPerIssue": 36,
        "costYuan": 72,
    }


def _all_keys(value: object) -> list[str]:
    if isinstance(value, dict):
        return [str(key) for key in value] + [
            nested for child in value.values() for nested in _all_keys(child)
        ]
    if isinstance(value, list):
        return [nested for child in value for nested in _all_keys(child)]
    return []


def test_audit_requires_exact_fixed_history_blocks() -> None:
    from src.analysis.ssq_dantuo_4dan_9tuo_blue1_recent120_audit_v1 import (
        REQUIRED_HISTORY_PERIODS,
        evaluate_recent120_challenger_audit,
    )

    with pytest.raises(ValueError, match="至少需要1740期"):
        evaluate_recent120_challenger_audit(_draws(REQUIRED_HISTORY_PERIODS - 1))


def test_audit_is_strict_prefix_and_reports_fixed_three_way_segments(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import src.analysis.ssq_dantuo_4dan_9tuo_blue1_recent120_audit_v1 as module

    draws = _draws(module.REQUIRED_HISTORY_PERIODS + 5)
    baseline_calls: list[tuple[str, ...]] = []
    challenger_calls: list[tuple[str, ...]] = []

    def baseline(history: list[SSQDraw]) -> dict[str, object]:
        baseline_calls.append(tuple(draw.issue for draw in history))
        return _candidate(history)

    def challenger(
        history: list[SSQDraw], baseline_candidate: dict[str, object]
    ) -> dict[str, object]:
        challenger_calls.append(tuple(draw.issue for draw in history))
        result = _candidate(history)
        result.update(
            {
                "candidateId": module.CHALLENGER_ID,
                "status": "SHADOW_RESEARCH",
                "formalRecommendationStatus": "uniform_abstain",
                "blue": baseline_candidate["blue"],
            }
        )
        return result

    monkeypatch.setattr(module, "generate_baseline_candidate", baseline)
    monkeypatch.setattr(module, "build_recent120_candidate", challenger)
    monkeypatch.setattr(module, "build_equal_cost_baseline", _random_plan)

    report = module.evaluate_recent120_challenger_audit(draws)

    assert len(baseline_calls) == 1500
    assert challenger_calls == baseline_calls
    assert len(baseline_calls[0]) == 245
    assert baseline_calls[0][-1] == draws[244].issue
    assert baseline_calls[-1][-1] == draws[-2].issue
    assert int(baseline_calls[-1][-1]) < int(draws[-1].issue)
    assert report["split"] == {
        "warmup": 240,
        "development": 500,
        "validation": 500,
        "freeze": 500,
    }
    assert set(report["segments"]) == {"development", "validation", "freeze"}
    assert set(report["comparators"]) == {
        "full_history_frequency_baseline",
        module.CHALLENGER_ID,
        "deterministic_72yuan_random_baseline",
    }
    assert report["selectedCandidateId"] is None
    assert report["formalRecommendationStatus"] == "coverage_research_only"
    assert report["gate"]["productionEligible"] is False
    assert report["gate"]["forecastWhitelistChanged"] is False
    for segment in report["segments"].values():
        assert segment["issueCount"] == 500
        for summary in segment["metrics"].values():
            assert set(summary["danHitDistribution"]) == {"0", "1", "2", "3", "4"}
            assert set(summary) == {
                "issueCount",
                "danHitDistribution",
                "danAtLeast2",
                "danAtLeast3",
                "danAll4",
                "redPoolCoverage",
                "ticketRedAtLeast3",
                "ticketRedAtLeast4",
                "ticketRedAtLeast5",
                "ticketRedAtLeast6",
                "blueHits",
            }


def test_any_gate_failure_forces_uniform_abstain(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import src.analysis.ssq_dantuo_4dan_9tuo_blue1_recent120_audit_v1 as module

    monkeypatch.setattr(module, "generate_baseline_candidate", _candidate)
    monkeypatch.setattr(
        module,
        "build_recent120_candidate",
        lambda history, baseline_candidate: {
            **_candidate(
                history, dan=(28, 29, 30, 31), tuo=(1, 2, 3, 4, 5, 6, 7, 8, 9)
            ),
            "candidateId": module.CHALLENGER_ID,
            "status": "SHADOW_RESEARCH",
            "formalRecommendationStatus": "uniform_abstain",
            "blue": baseline_candidate["blue"],
        },
    )
    monkeypatch.setattr(module, "build_equal_cost_baseline", _random_plan)
    monkeypatch.setattr(
        module,
        "_metric_row",
        lambda _draw, red_dan, _red_tuo, _blue: {
            "danHits": 4 if red_dan == (1, 2, 3, 4) else 0,
            "redPoolHits": 6 if red_dan == (1, 2, 3, 4) else 0,
            "ticketRedAtLeast3": red_dan == (1, 2, 3, 4),
            "ticketRedAtLeast4": red_dan == (1, 2, 3, 4),
            "ticketRedAtLeast5": red_dan == (1, 2, 3, 4),
            "ticketRedAtLeast6": red_dan == (1, 2, 3, 4),
            "blueHit": False,
        },
    )

    report = module.evaluate_recent120_challenger_audit(
        _draws(module.REQUIRED_HISTORY_PERIODS)
    )

    assert report["formalRecommendationStatus"] == "uniform_abstain"
    assert report["selectedCandidateId"] is None
    assert any(not item["passed"] for item in report["gate"]["criteria"])


def test_report_contains_no_prize_roi_or_profit_fields(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import src.analysis.ssq_dantuo_4dan_9tuo_blue1_recent120_audit_v1 as module

    monkeypatch.setattr(module, "generate_baseline_candidate", _candidate)
    monkeypatch.setattr(
        module,
        "build_recent120_candidate",
        lambda history, baseline_candidate: {
            **_candidate(history),
            "candidateId": module.CHALLENGER_ID,
            "status": "SHADOW_RESEARCH",
            "formalRecommendationStatus": "uniform_abstain",
            "blue": baseline_candidate["blue"],
        },
    )
    monkeypatch.setattr(module, "build_equal_cost_baseline", _random_plan)

    report = module.evaluate_recent120_challenger_audit(
        _draws(module.REQUIRED_HISTORY_PERIODS)
    )

    forbidden = ("prize", "roi", "profit", "payout", "return", "revenue")
    assert not any(
        token in key.lower() for key in _all_keys(report) for token in forbidden
    )
    assert report["researchOnly"] is True
    assert report["predictionClaim"] is False
    assert report["model"]["candidateId"] == module.CHALLENGER_ID
    assert report["model"]["windowPeriods"] == 120
    assert report["model"]["windowsScanned"] == []
    assert report["disclaimer"]


def test_cli_writes_only_the_explicit_json_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location(
        "recent120_audit_cli",
        root / "scripts/ssq_dantuo_4dan_9tuo_blue1_recent120_audit_v1.py",
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    output = tmp_path / "explicit" / "audit.json"
    expected = {
        "model": {"candidateId": "PYTHON_SSQ_DANTUO_4DAN_9TUO_BLUE1_RECENT120_V1"},
        "selectedCandidateId": None,
        "formalRecommendationStatus": "uniform_abstain",
    }
    monkeypatch.setattr(module, "load_official_history_csv", lambda _path: _draws(1740))
    monkeypatch.setattr(
        module, "evaluate_recent120_challenger_audit", lambda _draws: expected
    )

    assert module.main(["--csv", "history.csv", "--output", str(output)]) == 0
    assert json.loads(output.read_text(encoding="utf-8")) == expected
    assert sorted(path for path in tmp_path.rglob("*") if path.is_file()) == [output]
