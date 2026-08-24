# -*- coding: utf-8 -*-
import json
import itertools
import subprocess
import sys
from pathlib import Path

from fastapi.testclient import TestClient

from src.analysis.ssq_history import SSQDraw


def _draw(issue: str, red: tuple[int, ...], blue: int) -> SSQDraw:
    return SSQDraw(
        issue=issue,
        draw_date="2026-01-01",
        red=red,
        blue=blue,
        source_url="https://www.cwl.gov.cn/cwl_admin/front/cwlkj/search/kjxx/findDrawNotice",
        raw_hash="0" * 64,
        raw={},
    )


def _history() -> list[SSQDraw]:
    return [
        _draw("2026001", (1, 2, 3, 4, 5, 6), 16),
        _draw("2026002", (1, 2, 3, 4, 7, 8), 3),
        _draw("2026003", (1, 2, 3, 9, 10, 11), 3),
        _draw("2026004", (1, 2, 12, 13, 14, 15), 8),
    ]


def test_candidate_obeys_fixed_4dan_9tuo_blue1_contract():
    from src.analysis.ssq_dantuo_4dan_9tuo_blue1_v1 import generate_candidate

    candidate = generate_candidate(_history())

    assert candidate["basisIssue"] == "2026004"
    assert candidate["generatorType"] == "PYTHON_SSQ_DANTUO_4DAN_9TUO_BLUE1"
    assert candidate["generatorVersion"] == "dantuo-4dan-9tuo-blue1-v1"
    assert candidate["status"] == "SHADOW_RESEARCH"
    assert candidate["redDan"] == ["01", "02", "03", "04"]
    assert candidate["redTuo"] == [
        "05",
        "06",
        "07",
        "08",
        "09",
        "10",
        "11",
        "12",
        "13",
    ]
    assert len(candidate["redDan"]) == 4
    assert len(candidate["redTuo"]) == 9
    assert len(candidate["blue"]) == 1
    assert set(candidate["redDan"]).isdisjoint(candidate["redTuo"])
    assert candidate["betCount"] == 36
    assert candidate["costYuan"] == 72
    expected_lines = [
        {
            "red": [*candidate["redDan"], *combination],
            "blue": candidate["blue"][0],
        }
        for combination in itertools.combinations(candidate["redTuo"], 2)
    ]
    assert candidate["lines"] == expected_lines
    assert len(candidate["lines"]) == 36
    assert all(len(line["red"]) == 6 for line in candidate["lines"])
    assert all(line["blue"] == candidate["blue"][0] for line in candidate["lines"])
    assert "不属于严格前瞻模型" in candidate["methodology"]
    assert "不保证" in candidate["disclaimer"]


def test_candidate_blue_is_existing_strict_online_top1():
    from src.analysis.ssq_dantuo_4dan_9tuo_blue1_v1 import generate_candidate
    from src.analysis.ssq_ensemble_v1 import FixedEnsembleState, blue_top1

    history = _history()
    state = FixedEnsembleState()
    for draw in history:
        state.score_then_update(draw)
    _, blue_probabilities, _ = state.predict()

    candidate = generate_candidate(history)

    assert candidate["blue"] == [f"{blue_top1(blue_probabilities):02d}"]


def test_history_hash_matches_existing_ssq_next_rule_and_is_order_stable(monkeypatch):
    from src.analysis.ssq_dantuo_4dan_9tuo_blue1_v1 import generate_candidate
    from src.api.prediction_service import next_ssq_candidate

    history = _history()
    monkeypatch.setattr(
        "src.api.prediction_service.load_official_history_csv",
        lambda _path: list(reversed(history)),
    )

    candidate = generate_candidate(list(reversed(history)))
    existing = next_ssq_candidate("unused.csv")

    assert candidate["historyHash"] == existing["historyHash"]
    assert candidate["historyHash"] == generate_candidate(history)["historyHash"]


def test_candidate_rejects_empty_history():
    import pytest

    from src.analysis.ssq_dantuo_4dan_9tuo_blue1_v1 import generate_candidate

    with pytest.raises(ValueError, match="缺少官方双色球历史"):
        generate_candidate([])


def test_freeze_candidate_hash_is_stable_and_change_sensitive(tmp_path: Path):
    from src.analysis.ssq_dantuo_4dan_9tuo_blue1_v1 import (
        candidate_sha256,
        freeze_candidate,
        generate_candidate,
    )

    candidate = generate_candidate(_history())
    first_path = freeze_candidate(candidate, tmp_path, frozen_at="2026-08-23T00:00:00Z")
    second_path = freeze_candidate(
        candidate, tmp_path, frozen_at="2026-08-23T01:00:00Z"
    )
    first_artifact = json.loads(first_path.read_text(encoding="utf-8"))
    second_artifact = json.loads(second_path.read_text(encoding="utf-8"))

    assert first_artifact["response"] == candidate
    assert first_artifact["candidateHash"] == candidate_sha256(candidate)
    assert second_artifact["candidateHash"] == first_artifact["candidateHash"]

    changed_blue = dict(candidate, blue=["16"])
    changed_issue = dict(candidate, basisIssue="2026005")
    assert candidate_sha256(changed_blue) != first_artifact["candidateHash"]
    assert candidate_sha256(changed_issue) != first_artifact["candidateHash"]


def test_dantuo_endpoint_contract_consistency_and_no_write_side_effect(
    monkeypatch, tmp_path: Path
):
    from src.api.prediction_service import create_app

    history = _history()
    monkeypatch.setattr(
        "src.api.prediction_service.load_official_history_csv", lambda _path: history
    )
    monkeypatch.chdir(tmp_path)
    before = list(tmp_path.rglob("*"))
    client = TestClient(create_app("unused.csv"))

    response = client.get("/v1/ssq/dantuo-4dan-9tuo?basisIssue=2026004")

    assert response.status_code == 200
    assert response.json()["status"] == "SHADOW_RESEARCH"
    assert len(response.json()["lines"]) == 36
    assert list(tmp_path.rglob("*")) == before

    mismatch = client.get("/v1/ssq/dantuo-4dan-9tuo?basisIssue=2026003")
    assert mismatch.status_code == 409
    assert mismatch.json()["detail"] == {
        "expectedBasisIssue": "2026003",
        "actualBasisIssue": "2026004",
    }


def test_dantuo_endpoint_fails_closed_when_history_is_empty(monkeypatch):
    from src.api.prediction_service import create_app

    monkeypatch.setattr(
        "src.api.prediction_service.load_official_history_csv", lambda _path: []
    )

    response = TestClient(create_app("unused.csv")).get(
        "/v1/ssq/dantuo-4dan-9tuo?basisIssue=2026004"
    )

    assert response.status_code == 503
    assert "缺少官方双色球历史" in response.json()["detail"]


def test_freeze_cli_only_writes_when_explicitly_run(monkeypatch, tmp_path: Path):
    from scripts.ssq_dantuo_4dan_9tuo_blue1_v1 import main

    monkeypatch.setattr(
        "scripts.ssq_dantuo_4dan_9tuo_blue1_v1.load_official_history_csv",
        lambda _path: _history(),
    )
    output_dir = tmp_path / "frozen"
    assert not output_dir.exists()

    exit_code = main(
        [
            "--csv",
            "unused.csv",
            "--basis-issue",
            "2026004",
            "--output-dir",
            str(output_dir),
            "--frozen-at",
            "2026-08-23T00:00:00Z",
        ]
    )

    assert exit_code == 0
    artifacts = list(output_dir.glob("*.json"))
    assert len(artifacts) == 1
    assert (
        json.loads(artifacts[0].read_text(encoding="utf-8"))["response"]["basisIssue"]
        == "2026004"
    )


def test_freeze_cli_runs_as_documented_direct_script(tmp_path: Path):
    completed = subprocess.run(
        [
            sys.executable,
            "scripts/ssq_dantuo_4dan_9tuo_blue1_v1.py",
            "--csv",
            "data/ssq/official_history.csv",
            "--basis-issue",
            "2026096",
            "--output-dir",
            str(tmp_path),
            "--frozen-at",
            "2026-08-23T00:00:00Z",
        ],
        check=False,
        capture_output=True,
        text=True,
    )

    assert completed.returncode == 0, completed.stderr
    assert len(list(tmp_path.glob("*.json"))) == 1
