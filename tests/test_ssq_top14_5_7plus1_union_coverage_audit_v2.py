# -*- coding: utf-8 -*-
from __future__ import annotations

import importlib.util
import json
from decimal import Decimal
from pathlib import Path

import pytest

from src.analysis.ssq_history import SSQDraw
from src.analysis.ssq_prizegrades import SSQPrizeGrade, SSQPrizeGradeRecord
from src.analysis.ssq_top14_5_7plus1_union_coverage_audit_v2 import (
    REQUIRED_HISTORY_PERIODS,
    build_top14_five_7plus1_union_coverage_v2,
    evaluate_top14_five_7plus1_union_coverage_audit_v2,
)
from src.lotteries.ssq import SSQ_RULE


def _probabilities(size: int) -> list[float]:
    return [float(size - index) for index in range(size)]


def _draws(count: int) -> list[SSQDraw]:
    draws: list[SSQDraw] = []
    for index in range(count):
        red, blue = SSQ_RULE.validate_draw(
            tuple(sorted(((index + offset * 5) % 33) + 1 for offset in range(6))),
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


def test_union_coverage_builder_uses_top14_top5_and_expands_exactly_35_unique_tickets() -> (
    None
):
    portfolio = build_top14_five_7plus1_union_coverage_v2(
        _probabilities(33), _probabilities(16)
    )

    assert portfolio["top14"] == list(range(1, 15))
    assert portfolio["blueTop5"] == [1, 2, 3, 4, 5]
    assert len(portfolio["groups"]) == 5
    assert all(len(group["red"]) == 7 for group in portfolio["groups"])
    assert len(portfolio["expandedTickets"]) == 35
    assert (
        len(
            {
                (tuple(ticket["red"]), ticket["blue"])
                for ticket in portfolio["expandedTickets"]
            }
        )
        == 35
    )
    assert portfolio["costYuan"] == 70
    assert portfolio["audit"]["redUnionCount"] == 14


def test_union_coverage_builder_prioritizes_union_then_balanced_exposure() -> None:
    portfolio = build_top14_five_7plus1_union_coverage_v2(
        _probabilities(33), _probabilities(16)
    )

    groups = [tuple(group["red"]) for group in portfolio["groups"]]
    prefixes = [len(set().union(*groups[:index])) for index in range(1, 6)]
    exposures = portfolio["audit"]["top14Exposure"]
    assert prefixes == [7, 14, 14, 14, 14]
    assert max(exposures.values()) - min(exposures.values()) <= 1
    assert (
        portfolio["audit"]["selectionOrder"]
        == "union_coverage, exposure_range, raw_d8_score, lexicographic_red"
    )


def test_audit_requires_120_plus_three_fixed_500_periods() -> None:
    with pytest.raises(ValueError, match="至少需要1620期"):
        evaluate_top14_five_7plus1_union_coverage_audit_v2(
            _draws(REQUIRED_HISTORY_PERIODS - 1), []
        )


def test_audit_reports_fixed_splits_ticket_settlement_metrics_bootstrap_and_abstains() -> (
    None
):
    draws = _draws(REQUIRED_HISTORY_PERIODS)
    report = evaluate_top14_five_7plus1_union_coverage_audit_v2(draws, _records(draws))

    assert report["formalRecommendationStatus"] == "uniform_abstain"
    assert report["history"]["warmupPeriods"] == 120
    assert report["history"]["developmentPeriods"] == 500
    assert report["history"]["validationPeriods"] == 500
    assert report["history"]["freezePeriods"] == 500
    assert report["candidate"]["summary"]["ticketsPerIssue"] == 35
    assert report["baseline"]["summary"]["ticketsPerIssue"] == 35
    assert report["candidate"]["summary"]["totalCostYuan"] == "105000.00"
    assert report["segments"]["freeze"]["candidate"]["totalCostYuan"] == "35000.00"
    assert set(report["candidate"]["summary"]["redHitCounts"]) == {
        "red3plus",
        "red4plus",
        "red5plus",
        "red6",
    }
    assert set(report["candidate"]["summary"]["prizeTierDistribution"]) == {
        "一等奖",
        "二等奖",
        "三等奖",
        "四等奖",
        "五等奖",
        "六等奖",
    }
    assert report["freezeGate"]["bootstrap"]["blockLength"] == 20
    assert report["freezeGate"]["passed"] is False
    assert len(report["candidate"]["perIssue"]) == 1500
    assert report["candidate"]["perIssue"][0]["tickets"] == 35
    assert Decimal(report["candidate"]["summary"]["grossRoi"]).is_finite()
    assert Decimal(report["candidate"]["summary"]["netRoi"]).is_finite()


def test_audit_script_writes_json_report(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location(
        "top14_union_coverage_cli",
        root / "scripts/ssq_top14_5_7plus1_union_coverage_audit_v2.py",
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    output = tmp_path / "report.json"
    expected = {"formalRecommendationStatus": "uniform_abstain"}
    monkeypatch.setattr(module, "load_official_history_csv", lambda _path: _draws(121))
    monkeypatch.setattr(module, "_records", lambda _path: _records(_draws(121)))
    monkeypatch.setattr(
        module,
        "evaluate_top14_five_7plus1_union_coverage_audit_v2",
        lambda *_: expected,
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
