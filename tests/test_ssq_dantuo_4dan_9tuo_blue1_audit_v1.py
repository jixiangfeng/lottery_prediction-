# -*- coding: utf-8 -*-
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from typing import Mapping

import pytest

from src.analysis.ssq_dantuo_4dan_9tuo_blue1_audit_v1 import (
    BASELINE_SALT,
    audit_plan_against_draw,
    build_equal_cost_baseline,
    evaluate_dantuo_4dan_9tuo_blue1_audit_v1,
    expand_dantuo_tickets,
)
from src.analysis.ssq_history import SSQDraw


def _draws(count: int) -> list[SSQDraw]:
    draws: list[SSQDraw] = []
    for index in range(1, count + 1):
        start = (index - 1) % 28 + 1
        red = tuple(sorted(((start + offset - 1) % 33) + 1 for offset in range(6)))
        draws.append(
            SSQDraw(
                issue=f"{2026000 + index}",
                draw_date=f"2026-{((index - 1) // 28) % 12 + 1:02d}-{(index - 1) % 28 + 1:02d}",
                red=red,
                blue=(index - 1) % 16 + 1,
                source_url="fixture",
                raw_hash=f"{index:064x}",
                raw={},
            )
        )
    return draws


def _candidate_for_history(history: list[SSQDraw]) -> dict[str, object]:
    offset = int(history[-1].issue) % 20
    red_pool = [((offset + index) % 33) + 1 for index in range(13)]
    return {
        "basisIssue": history[-1].issue,
        "redDan": [f"{ball:02d}" for ball in sorted(red_pool[:4])],
        "redTuo": [f"{ball:02d}" for ball in sorted(red_pool[4:])],
        "blue": [f"{(offset % 16) + 1:02d}"],
        "betCount": 36,
        "costYuan": 72,
    }


def _all_keys(value: object) -> set[str]:
    if isinstance(value, Mapping):
        keys = {str(key) for key in value}
        for nested in value.values():
            keys.update(_all_keys(nested))
        return keys
    if isinstance(value, list):
        keys: set[str] = set()
        for nested in value:
            keys.update(_all_keys(nested))
        return keys
    return set()


def test_expand_creates_36_unique_legal_tickets_with_every_dan() -> None:
    tickets = expand_dantuo_tickets(
        red_dan=(1, 2, 3, 4), red_tuo=tuple(range(5, 14)), blue=7
    )

    assert len(tickets) == len(set(tickets)) == 36
    assert all(len(red) == 6 and len(set(red)) == 6 for red, _blue in tickets)
    assert all({1, 2, 3, 4}.issubset(red) for red, _blue in tickets)
    assert {blue for _red, blue in tickets} == {7}


def test_equal_cost_baseline_is_deterministic_and_matches_candidate_cost() -> None:
    first = build_equal_cost_baseline("2026121")
    second = build_equal_cost_baseline("2026121")

    assert first == second
    assert first["salt"] == BASELINE_SALT
    assert first["seedProtocol"]["algorithm"] == "SHA-256"
    assert len(first["redDan"]) == 4
    assert len(first["redTuo"]) == 9
    assert len(set(first["redDan"] + first["redTuo"])) == 13
    assert len(first["expandedTickets"]) == 36
    assert (
        len(
            {
                (tuple(ticket["red"]), ticket["blue"])
                for ticket in first["expandedTickets"]
            }
        )
        == 36
    )
    assert first["ticketsPerIssue"] == 36
    assert first["costYuan"] == 72


def test_red_pool_coverage_is_not_misreported_as_same_ticket_event() -> None:
    plan = {
        "redDan": [1, 2, 3, 4],
        "redTuo": list(range(5, 14)),
        "blue": 9,
    }
    result = audit_plan_against_draw(
        plan, winning_red=(1, 2, 3, 5, 6, 7), winning_blue=9
    )

    assert result["redPoolHits"] == 6
    assert result["maxTicketRedHits"] == 5
    assert result["anyTicketRedAtLeast5"] is True
    assert result["anyTicketRedAtLeast6"] is False
    assert result["blueHit"] is True


def test_strict_prefix_and_future_append_do_not_change_existing_targets(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import src.analysis.ssq_dantuo_4dan_9tuo_blue1_audit_v1 as audit_module

    calls: list[tuple[str, ...]] = []

    def fake_generate_candidate(history: list[SSQDraw]) -> dict[str, object]:
        calls.append(tuple(draw.issue for draw in history))
        return _candidate_for_history(history)

    monkeypatch.setattr(audit_module, "generate_candidate", fake_generate_candidate)
    original = evaluate_dantuo_4dan_9tuo_blue1_audit_v1(_draws(124))
    extended = evaluate_dantuo_4dan_9tuo_blue1_audit_v1(_draws(127))

    assert calls[0] == tuple(draw.issue for draw in _draws(120))
    original_rows = {row["targetIssue"]: row for row in original["perIssue"]}
    extended_rows = {row["targetIssue"]: row for row in extended["perIssue"]}
    assert original_rows.keys() <= extended_rows.keys()
    for issue, row in original_rows.items():
        assert extended_rows[issue] == row
        assert row["candidate"]["basisIssue"] != issue
        assert int(row["candidate"]["basisIssue"]) < int(issue)


def test_fixed_seventy_thirty_split_and_non_financial_abstention(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import src.analysis.ssq_dantuo_4dan_9tuo_blue1_audit_v1 as audit_module

    monkeypatch.setattr(audit_module, "generate_candidate", _candidate_for_history)
    report = evaluate_dantuo_4dan_9tuo_blue1_audit_v1(_draws(130))

    assert report["researchOnly"] is True
    assert report["predictionClaim"] is False
    assert report["formalRecommendationStatus"] == "uniform_abstain"
    assert report["history"]["warmupPeriods"] == 120
    assert report["segments"]["development"]["issueCount"] == 7
    assert report["segments"]["validation"]["issueCount"] == 3
    assert report["segments"]["overall"]["issueCount"] == 10
    assert report["segments"]["development"]["candidate"]["ticketsPerIssue"] == 36
    assert report["segments"]["validation"]["baseline"]["costYuanPerIssue"] == 72
    assert report["financialEvaluationPerformed"] is False
    forbidden = ("roi", "payout", "prize", "profit", "return")
    assert not any(
        token in key.lower() for key in _all_keys(report) for token in forbidden
    )


def test_input_insufficient_duplicate_issue_and_malformed_candidate_fail_closed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import src.analysis.ssq_dantuo_4dan_9tuo_blue1_audit_v1 as audit_module

    with pytest.raises(ValueError, match="至少需要121期"):
        evaluate_dantuo_4dan_9tuo_blue1_audit_v1(_draws(120))

    duplicated = _draws(121)
    duplicated[-1] = duplicated[-2]
    with pytest.raises(ValueError, match="重复期号"):
        evaluate_dantuo_4dan_9tuo_blue1_audit_v1(duplicated)

    malformed = _candidate_for_history(_draws(120))
    malformed["redTuo"] = malformed["redTuo"][:-1]
    monkeypatch.setattr(audit_module, "generate_candidate", lambda _history: malformed)
    with pytest.raises(ValueError, match="候选结构非法"):
        evaluate_dantuo_4dan_9tuo_blue1_audit_v1(_draws(121))


def test_cli_only_writes_requested_json(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location(
        "ssq_dantuo_audit_cli",
        root / "scripts/ssq_dantuo_4dan_9tuo_blue1_audit_v1.py",
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    output = tmp_path / "explicit" / "audit.json"
    expected = {
        "researchOnly": True,
        "predictionClaim": False,
        "formalRecommendationStatus": "uniform_abstain",
    }
    monkeypatch.setattr(module, "load_official_history_csv", lambda _path: _draws(121))
    monkeypatch.setattr(
        module,
        "evaluate_dantuo_4dan_9tuo_blue1_audit_v1",
        lambda _draws: expected,
    )

    assert module.main(["--csv", "history.csv", "--output", str(output)]) == 0
    assert json.loads(output.read_text(encoding="utf-8")) == expected
    assert sorted(path for path in tmp_path.rglob("*") if path.is_file()) == [output]
