# -*- coding: utf-8 -*-
"""双色球4胆9拖1蓝三路未来盲观察链测试。"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

from src.analysis.ssq_history import SSQDraw

FRESHNESS = "operator_verified_current_official_boundary_and_pre_draw_cutoff"


def _history(count: int = 120) -> list[SSQDraw]:
    return [
        SSQDraw(
            issue=str(2026000 + index),
            draw_date=f"2026-01-{(index - 1) % 28 + 1:02d}",
            red=tuple(sorted({((index + offset * 5) % 33) + 1 for offset in range(6)})),
            blue=index % 16 + 1,
            source_url="https://www.cwl.gov.cn/example",
            raw_hash=f"{index:064x}",
            raw={},
        )
        for index in range(1, count + 1)
    ]


def _key(path: Path, mode: int = 0o600) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"blind-observation-test-key-material-32-bytes")
    path.chmod(mode)
    return path.resolve()


def _register(tmp_path: Path):
    from src.analysis.ssq_dantuo_future_blind_observation_v1 import register

    history = _history()
    state_dir = tmp_path / "state"
    key_path = _key(tmp_path / "external" / "key")
    registration = register(
        state_dir=state_dir,
        key_path=key_path,
        history=history,
        basis_issue=history[-1].issue,
        target_issue=str(int(history[-1].issue) + 1),
        source_fingerprint="official-csv:sha256:abc123",
        freshness=FRESHNESS,
        created_at="2026-08-23T00:00:00Z",
    )
    return state_dir, key_path, history, registration


def _all_keys(value: object) -> list[str]:
    if isinstance(value, dict):
        return [str(key) for key in value] + [
            nested for item in value.values() for nested in _all_keys(item)
        ]
    if isinstance(value, list):
        return [nested for item in value for nested in _all_keys(item)]
    return []


def test_key_must_be_absolute_external_regular_and_mode_0600_or_stricter(
    tmp_path: Path,
) -> None:
    from src.analysis.ssq_dantuo_future_blind_observation_v1 import register

    history = _history()
    common = {
        "state_dir": tmp_path / "state",
        "history": history,
        "basis_issue": history[-1].issue,
        "target_issue": str(int(history[-1].issue) + 1),
        "source_fingerprint": "official-csv:sha256:abc123",
        "freshness": FRESHNESS,
        "created_at": "2026-08-23T00:00:00Z",
    }
    with pytest.raises(ValueError, match="绝对路径"):
        register(key_path=Path("relative.key"), **common)

    insecure = _key(tmp_path / "insecure.key", 0o644)
    with pytest.raises(ValueError, match="0600"):
        register(key_path=insecure, **common)

    inside = _key(tmp_path / "state" / "inside.key")
    with pytest.raises(ValueError, match="state目录外"):
        register(key_path=inside, **common)

    directory = tmp_path / "external-directory"
    directory.mkdir()
    directory.chmod(0o600)
    with pytest.raises(ValueError, match="普通文件"):
        register(key_path=directory.resolve(), **common)


def test_register_binds_required_fields_and_never_overwrites_target(
    tmp_path: Path,
) -> None:
    from src.analysis.ssq_dantuo_future_blind_observation_v1 import (
        protocol_sha256,
        register,
        verify,
    )

    state_dir, key_path, history, registration = _register(tmp_path)
    payload = registration["payload"]
    assert payload["basisIssue"] == history[-1].issue
    assert payload["targetIssue"] == str(int(history[-1].issue) + 1)
    assert payload["canonicalHistorySha256"]
    assert payload["sourceFingerprint"] == "official-csv:sha256:abc123"
    assert payload["protocolSha256"] == protocol_sha256()
    assert payload["createdAt"] == "2026-08-23T00:00:00Z"
    assert payload["freshness"] == FRESHNESS
    assert verify(state_dir, key_path, payload["targetIssue"])["valid"] is True

    with pytest.raises(FileExistsError, match="已存在"):
        register(
            state_dir=state_dir,
            key_path=key_path,
            history=history,
            basis_issue=history[-1].issue,
            target_issue=payload["targetIssue"],
            source_fingerprint="official-csv:sha256:abc123",
            freshness=FRESHNESS,
        )


@pytest.mark.parametrize(
    ("basis_issue", "target_issue", "source_fingerprint"),
    [
        ("not-number", "2026121", "fp"),
        ("2026120", "same", "fp"),
        ("2026120", "2026120", "fp"),
        ("2026120", "2026121", ""),
    ],
)
def test_register_rejects_non_numeric_non_future_or_empty_fingerprint(
    tmp_path: Path,
    basis_issue: str,
    target_issue: str,
    source_fingerprint: str,
) -> None:
    from src.analysis.ssq_dantuo_future_blind_observation_v1 import register

    with pytest.raises(ValueError):
        register(
            state_dir=tmp_path / "state",
            key_path=_key(tmp_path / "external" / "key"),
            history=_history(),
            basis_issue=basis_issue,
            target_issue=target_issue,
            source_fingerprint=source_fingerprint,
            freshness=FRESHNESS,
        )


def test_snapshot_validates_registration_history_and_freezes_three_arm_contracts(
    tmp_path: Path,
) -> None:
    from src.analysis.ssq_dantuo_future_blind_observation_v1 import snapshot, verify

    state_dir, key_path, history, registration = _register(tmp_path)
    target_issue = registration["payload"]["targetIssue"]
    artifact = snapshot(
        state_dir=state_dir,
        key_path=key_path,
        history=history,
        target_issue=target_issue,
        freshness=FRESHNESS,
        created_at="2026-08-23T00:01:00Z",
    )
    payload = artifact["payload"]
    assert payload["previousArtifactSha256"] == registration["artifactSha256"]
    assert set(payload["arms"]) == {"full_history", "recent120", "random"}
    for arm_id, arm in payload["arms"].items():
        assert arm["armId"] == arm_id
        assert arm["status"] == "SHADOW_RESEARCH"
        assert arm["formalRecommendationStatus"] == "uniform_abstain"
        assert arm["betCount"] == 36
        assert arm["costYuan"] == 72
        assert len(arm["planSha256"]) == 64
        plan = arm["plan"]
        assert len(plan["redDan"]) == 4
        assert len(plan["redTuo"]) == 9
    serialized = json.dumps(payload, ensure_ascii=False).lower()
    assert "winningred" not in serialized
    assert "winningblue" not in serialized
    assert payload["artifactType"] == "snapshot"
    assert "coverageByArm" not in payload
    assert verify(state_dir, key_path, target_issue)["phase"] == "snapshotted"

    with pytest.raises(FileExistsError, match="已存在"):
        snapshot(
            state_dir=state_dir,
            key_path=key_path,
            history=history,
            target_issue=target_issue,
            freshness=FRESHNESS,
        )


def test_snapshot_rejects_wrong_history_tail_hash_or_target(tmp_path: Path) -> None:
    from src.analysis.ssq_dantuo_future_blind_observation_v1 import snapshot

    state_dir, key_path, history, registration = _register(tmp_path)
    target_issue = registration["payload"]["targetIssue"]
    with pytest.raises(ValueError, match="最后期"):
        snapshot(
            state_dir=state_dir,
            key_path=key_path,
            history=history[:-1],
            target_issue=target_issue,
            freshness=FRESHNESS,
        )
    altered = list(history)
    altered[0] = SSQDraw(
        issue=altered[0].issue,
        draw_date=altered[0].draw_date,
        red=(1, 2, 3, 4, 5, 33),
        blue=altered[0].blue,
        source_url=altered[0].source_url,
        raw_hash=altered[0].raw_hash,
        raw={},
    )
    with pytest.raises(ValueError, match="history hash"):
        snapshot(
            state_dir=state_dir,
            key_path=key_path,
            history=altered,
            target_issue=target_issue,
            freshness=FRESHNESS,
        )
    with pytest.raises(ValueError, match="target"):
        snapshot(
            state_dir=state_dir,
            key_path=key_path,
            history=history,
            target_issue=str(int(target_issue) + 1),
            freshness=FRESHNESS,
        )


def test_settle_accepts_exact_target_once_and_only_records_coverage_facts(
    tmp_path: Path,
) -> None:
    from src.analysis.ssq_dantuo_future_blind_observation_v1 import settle, snapshot

    state_dir, key_path, history, registration = _register(tmp_path)
    target_issue = registration["payload"]["targetIssue"]
    snapshot(
        state_dir=state_dir,
        key_path=key_path,
        history=history,
        target_issue=target_issue,
        freshness=FRESHNESS,
    )
    observation = settle(
        state_dir=state_dir,
        key_path=key_path,
        target_issue=target_issue,
        winning_red=[1, 2, 3, 4, 5, 6],
        winning_blue=7,
        observed_at="2026-08-24T00:00:00Z",
    )
    payload = observation["payload"]
    assert payload["targetIssue"] == target_issue
    assert set(payload["coverageByArm"]) == {"full_history", "recent120", "random"}
    assert all(
        facts["ticketsPerIssue"] == 36 for facts in payload["coverageByArm"].values()
    )
    forbidden = (
        "roi",
        "payout",
        "prize",
        "profit",
        "return",
        "revenue",
        "奖金",
        "奖级",
    )
    assert not any(
        token in key.lower() for key in _all_keys(payload) for token in forbidden
    )
    assert not (state_dir / str(int(target_issue) + 1)).exists()

    with pytest.raises(FileExistsError, match="已存在"):
        settle(
            state_dir=state_dir,
            key_path=key_path,
            target_issue=target_issue,
            winning_red=[1, 2, 3, 4, 5, 6],
            winning_blue=7,
        )


def test_settle_rejects_wrong_issue_or_invalid_draw(tmp_path: Path) -> None:
    from src.analysis.ssq_dantuo_future_blind_observation_v1 import settle, snapshot

    state_dir, key_path, history, registration = _register(tmp_path)
    target_issue = registration["payload"]["targetIssue"]
    snapshot(
        state_dir=state_dir,
        key_path=key_path,
        history=history,
        target_issue=target_issue,
        freshness=FRESHNESS,
    )
    with pytest.raises(ValueError, match="target"):
        settle(
            state_dir=state_dir,
            key_path=key_path,
            target_issue=str(int(target_issue) + 1),
            winning_red=[1, 2, 3, 4, 5, 6],
            winning_blue=7,
        )
    with pytest.raises(ValueError, match="6个唯一红球"):
        settle(
            state_dir=state_dir,
            key_path=key_path,
            target_issue=target_issue,
            winning_red=[1, 1, 2, 3, 4, 5],
            winning_blue=7,
        )
    with pytest.raises(ValueError, match="蓝球"):
        settle(
            state_dir=state_dir,
            key_path=key_path,
            target_issue=target_issue,
            winning_red=[1, 2, 3, 4, 5, 6],
            winning_blue=17,
        )


def test_verify_fails_on_payload_or_chain_tampering(tmp_path: Path) -> None:
    from src.analysis.ssq_dantuo_future_blind_observation_v1 import snapshot, verify

    state_dir, key_path, history, registration = _register(tmp_path)
    target_issue = registration["payload"]["targetIssue"]
    snapshot(
        state_dir=state_dir,
        key_path=key_path,
        history=history,
        target_issue=target_issue,
        freshness=FRESHNESS,
    )
    snapshot_path = state_dir / target_issue / "snapshot.json"
    document = json.loads(snapshot_path.read_text(encoding="utf-8"))
    document["payload"]["arms"]["random"]["plan"]["blue"] = 16
    snapshot_path.write_text(json.dumps(document), encoding="utf-8")
    with pytest.raises(ValueError, match="认证|摘要|链"):
        verify(state_dir, key_path, target_issue)


def test_status_reports_registered_snapshotted_and_settled(tmp_path: Path) -> None:
    from src.analysis.ssq_dantuo_future_blind_observation_v1 import (
        settle,
        snapshot,
        status,
    )

    state_dir, key_path, history, registration = _register(tmp_path)
    target_issue = registration["payload"]["targetIssue"]
    assert status(state_dir, key_path, target_issue)["phase"] == "registered"
    snapshot(
        state_dir=state_dir,
        key_path=key_path,
        history=history,
        target_issue=target_issue,
        freshness=FRESHNESS,
    )
    assert status(state_dir, key_path, target_issue)["phase"] == "snapshotted"
    settle(
        state_dir=state_dir,
        key_path=key_path,
        target_issue=target_issue,
        winning_red=[1, 2, 3, 4, 5, 6],
        winning_blue=7,
    )
    assert status(state_dir, key_path, target_issue)["phase"] == "settled"


def test_cli_register_and_snapshot_reject_wrong_freshness(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location(
        "ssq_dantuo_future_blind_observation_cli",
        root / "scripts/ssq_dantuo_future_blind_observation_v1.py",
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    key_path = _key(tmp_path / "external" / "key")
    common = [
        "--state-dir",
        str(tmp_path / "state"),
        "--key",
        str(key_path),
        "--history",
        "unused.csv",
        "--target",
        "2026121",
        "--freshness",
        "not-verified",
    ]
    assert (
        module.main(
            ["register", *common, "--basis", "2026120", "--source-fingerprint", "fp"]
        )
        == 1
    )
    assert module.main(["snapshot", *common]) == 1


def test_protocol_document_forbids_automatic_real_chain_start() -> None:
    path = (
        Path(__file__).resolve().parents[1]
        / "docs/ssq_dantuo_future_blind_observation_v1.md"
    )
    content = path.read_text(encoding="utf-8")
    assert "不能自动启动真实链" in content
    assert FRESHNESS in content
    assert "纯离线声明不替代官方核验" in content
