# -*- coding: utf-8 -*-
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

from src.analysis.ssq_history import SSQDraw
from src.analysis.ssq_prizegrades import SSQPrizeGrade, SSQPrizeGradeRecord
from src.lotteries.ssq import SSQ_RULE


def _draws(count: int) -> list[SSQDraw]:
    draws: list[SSQDraw] = []
    for index in range(count):
        red, blue = SSQ_RULE.validate_draw(
            tuple(sorted(((index * 3 + offset * 5) % 33) + 1 for offset in range(6))),
            index % 16 + 1,
        )
        draws.append(
            SSQDraw(
                str(2024001 + index),
                "2024-01-01",
                red,
                blue,
                "fixture",
                f"{index:064x}",
                {},
            )
        )
    return draws


def _records(draws: list[SSQDraw]) -> list[SSQPrizeGradeRecord]:
    return [
        SSQPrizeGradeRecord(
            issue=draw.issue,
            prizegrades=tuple(
                SSQPrizeGrade(grade, 1, grade * 10) for grade in range(1, 7)
            ),
            source_url="fixture",
            raw_hash="f" * 64,
            raw={},
            fetched_at="2026-01-01T00:00:00+00:00",
        )
        for draw in draws
    ]


def test_frequency_ranking_uses_only_window_counts_descending_then_ball_ascending() -> (
    None
):
    from src.analysis.ssq_d8_dynamic_window_shadow_audit_v1 import frequency_top_balls

    draws = [
        SSQDraw("1", "2024-01-01", (1, 2, 3, 4, 5, 6), 1, "x", "a" * 64, {}),
        SSQDraw("2", "2024-01-02", (1, 2, 7, 8, 9, 10), 2, "x", "b" * 64, {}),
        SSQDraw("3", "2024-01-03", (3, 4, 7, 8, 11, 12), 3, "x", "c" * 64, {}),
    ]

    assert frequency_top_balls(draws, 2, 8) == (7, 8, 1, 2, 3, 4, 9, 10)


def test_dynamic_ticket_builder_expands_core_and_d8_plus7_supplements_to_35_unique_singles() -> (
    None
):
    from src.analysis.ssq_d8_dynamic_window_shadow_audit_v1 import (
        build_dynamic_window_tickets,
    )

    portfolio = build_dynamic_window_tickets(tuple(range(1, 9)), tuple(range(1, 15)), 9)

    assert portfolio["redTop8"] == list(range(1, 9))
    assert portfolio["redTop14"] == list(range(1, 15))
    assert portfolio["blue"] == 9
    assert len(portfolio["expandedTickets"]) == 35
    assert portfolio["costYuan"] == 70
    assert (
        len(
            {
                (tuple(ticket["red"]), ticket["blue"])
                for ticket in portfolio["expandedTickets"]
            }
        )
        == 35
    )
    assert all(ticket["blue"] == 9 for ticket in portfolio["expandedTickets"])


def test_audit_requires_240_warmup_and_three_fixed_500_periods() -> None:
    from src.analysis.ssq_d8_dynamic_window_shadow_audit_v1 import (
        REQUIRED_HISTORY_PERIODS,
        evaluate_d8_dynamic_window_shadow_audit_v1,
    )

    with pytest.raises(ValueError, match="至少需要1740期"):
        evaluate_d8_dynamic_window_shadow_audit_v1(
            _draws(REQUIRED_HISTORY_PERIODS - 1), []
        )


def test_audit_reports_two_independent_candidates_all_required_metrics_and_uniform_abstention() -> (
    None
):
    from src.analysis.ssq_d8_dynamic_window_shadow_audit_v1 import (
        REQUIRED_HISTORY_PERIODS,
        evaluate_d8_dynamic_window_shadow_audit_v1,
    )

    draws = _draws(REQUIRED_HISTORY_PERIODS)
    report = evaluate_d8_dynamic_window_shadow_audit_v1(draws, _records(draws))

    assert report["formalRecommendationStatus"] == "uniform_abstain"
    assert report["history"] == {
        "warmupPeriods": 240,
        "developmentPeriods": 500,
        "validationPeriods": 500,
        "freezePeriods": 500,
        "firstEvaluatedIssue": draws[240].issue,
        "lastEvaluatedIssue": draws[-1].issue,
    }
    assert set(report["candidates"]) == {"dynamic120", "dynamic240"}
    for candidate in report["candidates"].values():
        assert candidate["summary"]["ticketsPerIssue"] == 35
        assert len(candidate["perIssue"]) == 1500
        assert candidate["perIssue"][0]["tickets"] == 35
        assert len(candidate["perIssue"][0]["ticketSettlements"]) == 35
        assert set(candidate["segments"]) == {"development", "validation", "freeze"}
        assert set(candidate["vsBaseline"]["freeze"]["bootstrap"]) == {
            "netPrizeDifference",
            "top8HitsDifference",
            "top14FullCoverageDifference",
        }
        assert (
            candidate["vsBaseline"]["freeze"]["bootstrap"]["netPrizeDifference"][
                "replicates"
            ]
            == 2000
        )
        assert (
            candidate["vsBaseline"]["freeze"]["bootstrap"]["netPrizeDifference"][
                "blockLength"
            ]
            == 20
        )
        assert set(candidate["freezeGate"]["criteria"]) == {
            "top8MeanHitsStrictlyHigher",
            "top14FullCoverageStrictlyHigher",
            "netPrizeCiLowerAboveZero",
            "drawdownNotWorseAndNoPrizeNotLonger",
            "allSegmentsComplete",
        }
        assert candidate["freezeGate"]["decision"] == "uniform_abstain"


def test_audit_script_writes_only_research_report(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location(
        "dynamic_window_cli", root / "scripts/ssq_d8_dynamic_window_shadow_audit_v1.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    output = tmp_path / "report.json"
    expected = {"formalRecommendationStatus": "uniform_abstain"}
    monkeypatch.setattr(module, "load_official_history_csv", lambda _path: _draws(241))
    monkeypatch.setattr(module, "_records", lambda _path: _records(_draws(241)))
    monkeypatch.setattr(
        module, "evaluate_d8_dynamic_window_shadow_audit_v1", lambda *_: expected
    )

    assert (
        module.main(
            [
                "--csv",
                "history.csv",
                "--prizegrades",
                "prizes.json",
                "--output",
                str(output),
            ]
        )
        == 0
    )
    assert json.loads(output.read_text(encoding="utf-8")) == expected
