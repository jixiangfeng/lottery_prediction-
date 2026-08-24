# -*- coding: utf-8 -*-
"""双色球全历史频率红球 TopK 信号归因审计 v1 测试。"""

from __future__ import annotations

import csv
import json
from fractions import Fraction
from pathlib import Path

import pytest

from scripts import ssq_topk_signal_attribution_audit_v1 as cli
from src.analysis.ssq_topk_signal_attribution_audit_v1 import (
    AuditDraw,
    apply_research_gate,
    circular_block_bootstrap,
    deterministic_random_pool,
    frequency_ranking,
    hypergeometric_theory,
    load_official_csv,
    run_audit,
    segment_target_indices,
)


def _draw(issue: int, red: tuple[int, ...]) -> AuditDraw:
    return AuditDraw(str(issue), red)


def _history(count: int, *, issue_start: int = 1) -> list[AuditDraw]:
    return [
        _draw(
            issue_start + index,
            tuple(sorted((((index + offset) % 33) + 1) for offset in range(6))),
        )
        for index in range(count)
    ]


def _gate_segment(lower: float, model_ge4: int, random_ge4: int) -> dict[str, object]:
    return {
        "model": {"atLeast4": {"count": model_ge4}},
        "random": {"atLeast4": {"count": random_ge4}},
        "bootstrap20": {"ci95": {"lower": lower, "upper": lower + 0.1}},
    }


def test_frequency_ranking_uses_strict_prior_and_number_ascending_tie_break() -> None:
    draws = [
        _draw(1, (1, 2, 3, 4, 5, 6)),
        _draw(2, (1, 2, 7, 8, 9, 10)),
        _draw(3, (3, 4, 5, 6, 7, 8)),
    ]

    assert frequency_ranking(draws, target_index=2)[:10] == (
        1,
        2,
        3,
        4,
        5,
        6,
        7,
        8,
        9,
        10,
    )


def test_hypergeometric_theory_is_exact_and_respects_support() -> None:
    theory = hypergeometric_theory(4)
    denominator = 1_107_568  # C(33, 6)
    expected_ge4 = Fraction(406, denominator)

    assert theory["mean"] == {
        "numerator": 8,
        "denominator": 11,
        "decimal": pytest.approx(8 / 11),
    }
    assert theory["atLeast4"]["fraction"] == {
        "numerator": expected_ge4.numerator,
        "denominator": expected_ge4.denominator,
    }
    assert theory["atLeast5"]["fraction"] == {"numerator": 0, "denominator": 1}
    assert theory["exactly6"]["fraction"] == {"numerator": 0, "denominator": 1}
    assert "C(K,x)" in theory["formula"]


def test_latest_1740_targets_have_fixed_segments() -> None:
    indices = segment_target_indices(2_054)

    assert indices["warmup"] == range(314, 554)
    assert indices["development"] == range(554, 1_054)
    assert indices["validation"] == range(1_054, 1_554)
    assert indices["freeze"] == range(1_554, 2_054)
    with pytest.raises(ValueError, match="不足1740"):
        segment_target_indices(1_739)


def test_first_frozen_target_uses_untruncated_full_history_prefix() -> None:
    draws = [_draw(1, (28, 29, 30, 31, 32, 33)), *_history(1_740, issue_start=2)]

    ranking = frequency_ranking(
        draws, segment_target_indices(len(draws))["warmup"].start
    )

    assert 33 in ranking[:20]


def test_random_pool_is_repeatable_and_has_same_k() -> None:
    first = deterministic_random_pool("2026096", 13)
    second = deterministic_random_pool("2026096", 13)

    assert first == second
    assert len(first) == 13
    assert len(set(first)) == 13
    assert all(1 <= number <= 33 for number in first)
    assert first != deterministic_random_pool("2026097", 13)


def test_circular_block_bootstrap_has_frozen_fields() -> None:
    result = circular_block_bootstrap(
        [1, -1] * 10,
        seed=20260823,
        replicates=2_000,
        block_length=20,
    )

    assert result["observedMeanDifference"] == 0.0
    assert result["ci95"] == {"lower": 0.0, "upper": 0.0}
    assert result["blockLength"] == 20
    assert result["replicates"] == 2_000
    assert result["seed"] == 20260823
    assert result["method"] == "fixed_20_period_circular_block_bootstrap"


def test_report_contains_no_financial_pick_or_blue_fields() -> None:
    report = run_audit(_history(1_740))
    serialized = json.dumps(report, ensure_ascii=False).lower()

    for forbidden in (
        "prize",
        "roi",
        "profit",
        "ticket",
        "blue",
        "奖级",
        "奖金",
        "盈利",
        "票面",
        "选号",
        "蓝球",
    ):
        assert forbidden not in serialized
    assert report["researchOnly"] is True
    assert report["predictionClaim"] is False
    assert report["selectedCandidateId"] is None


def test_any_k_gate_failure_forces_global_stop() -> None:
    passing = {
        "validation": _gate_segment(0.01, 2, 1),
        "freeze": _gate_segment(0.02, 3, 3),
    }
    failing = {
        "validation": _gate_segment(0.0, 2, 1),
        "freeze": _gate_segment(0.02, 3, 3),
    }

    gate = apply_research_gate({4: passing, 8: passing, 13: failing, 20: passing})

    assert gate["byK"]["13"]["status"] == "uniform_abstain"
    assert (
        gate["overallStatus"] == "stop_historical_tuning_and_future_blind_observation"
    )
    assert gate["selectedCandidateId"] is None
    assert gate["researchOnly"] is True
    assert gate["predictionClaim"] is False


def test_all_k_gate_passes_at_most_signal_research_only() -> None:
    passing = {
        "validation": _gate_segment(0.01, 2, 1),
        "freeze": _gate_segment(0.02, 3, 3),
    }

    gate = apply_research_gate({4: passing, 8: passing, 13: passing, 20: passing})

    assert gate["overallStatus"] == "signal_research_only"
    assert gate["selectedCandidateId"] is None
    assert gate["researchOnly"] is True
    assert gate["predictionClaim"] is False


def test_csv_rejects_duplicate_issue_and_illegal_numbers(tmp_path: Path) -> None:
    csv_path = tmp_path / "history.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=("issue", "red", "blue"))
        writer.writeheader()
        writer.writerow({"issue": "1", "red": "01 02 03 04 05 06", "blue": "01"})
        writer.writerow({"issue": "1", "red": "01 02 03 04 05 34", "blue": "01"})

    with pytest.raises(ValueError, match="重复期号"):
        load_official_csv(csv_path)


def test_cli_requires_csv_and_output_and_only_writes_requested_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    csv_path = tmp_path / "input.csv"
    output_path = tmp_path / "nested" / "requested.json"
    csv_path.write_text("issue,red,blue\n", encoding="utf-8")

    def fake_load_and_run(source: Path, destination: Path) -> dict[str, object]:
        assert source == csv_path
        destination.parent.mkdir(parents=True, exist_ok=True)
        payload = {"overallStatus": "signal_research_only"}
        destination.write_text(json.dumps(payload), encoding="utf-8")
        return payload

    monkeypatch.setattr(cli, "load_and_run", fake_load_and_run)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        "sys.argv",
        [
            "ssq_topk_signal_attribution_audit_v1",
            "--csv",
            str(csv_path),
            "--output",
            str(output_path),
        ],
    )

    cli.main()

    assert output_path.exists()
    assert list(tmp_path.rglob("*.json")) == [output_path]
