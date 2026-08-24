# -*- coding: utf-8 -*-
"""双色球4胆9拖1蓝三路未来盲观察链 v1。"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import stat
from collections.abc import Mapping, Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import cast

from src.analysis.ssq_dantuo_4dan_9tuo_blue1_audit_v1 import (
    audit_plan_against_draw,
    build_equal_cost_baseline,
    expand_dantuo_tickets,
)
from src.analysis.ssq_dantuo_4dan_9tuo_blue1_recent120_v1 import (
    generate_recent120_candidate,
    validate_history,
)
from src.analysis.ssq_dantuo_4dan_9tuo_blue1_v1 import (
    generate_candidate,
    official_history_sha256,
)
from src.analysis.ssq_history import SSQDraw

SCHEMA_VERSION = "ssq_dantuo_future_blind_observation_v1"
FRESHNESS_DECLARATION = (
    "operator_verified_current_official_boundary_and_pre_draw_cutoff"
)
STATUS = "SHADOW_RESEARCH"
FORMAL_RECOMMENDATION_STATUS = "uniform_abstain"
BET_COUNT = 36
COST_YUAN = 72
ARTIFACT_FILES = ("registration.json", "snapshot.json", "observation.json")

PROTOCOL: dict[str, object] = {
    "schemaVersion": SCHEMA_VERSION,
    "mode": "local_offline_append_only_future_blind_observation",
    "arms": {
        "full_history": "existing generate_candidate(history)",
        "recent120": "existing generate_recent120_candidate(history)",
        "random": "existing build_equal_cost_baseline(target)",
    },
    "fixedContract": {
        "betCount": BET_COUNT,
        "costYuan": COST_YUAN,
        "status": STATUS,
        "formalRecommendationStatus": FORMAL_RECOMMENDATION_STATUS,
    },
    "registrationBindings": (
        "canonicalHistorySha256",
        "basisIssue",
        "targetIssue",
        "sourceFingerprint",
        "protocolSha256",
        "createdAt",
    ),
    "chain": {
        "artifacts": ARTIFACT_FILES,
        "canonicalJson": "UTF-8, sorted keys, compact separators, no NaN",
        "digest": "SHA-256",
        "authentication": "HMAC-SHA256",
        "writePolicy": "exclusive create; one target per directory; never overwrite",
    },
    "settlement": {
        "target": "exact registered target only",
        "facts": "coverage facts from audit_plan_against_draw only",
        "financialEvaluation": False,
        "automaticNextIssue": False,
    },
    "freshnessDeclaration": FRESHNESS_DECLARATION,
    "automaticRealChainStart": False,
}


def _canonical_bytes(payload: object) -> bytes:
    return json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


def _sha256(payload: object) -> str:
    return hashlib.sha256(_canonical_bytes(payload)).hexdigest()


def protocol_sha256() -> str:
    """返回固定盲观察协议的规范 JSON SHA-256。"""

    return _sha256(PROTOCOL)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _numeric_issue(value: object, label: str) -> str:
    normalized = str(value).strip()
    if not normalized or not normalized.isdigit():
        raise ValueError(f"{label}必须是数字期号")
    return normalized


def _require_freshness(value: str) -> None:
    if value != FRESHNESS_DECLARATION:
        raise ValueError(
            "freshness必须严格等于" f"{FRESHNESS_DECLARATION}；纯离线声明不替代官方核验"
        )


def _resolved_state_dir(state_dir: Path | str) -> Path:
    return Path(state_dir).expanduser().resolve(strict=False)


def _read_key(state_dir: Path | str, key_path: Path | str) -> bytes:
    raw_path = Path(key_path).expanduser()
    if not raw_path.is_absolute():
        raise ValueError("HMAC key必须由调用者传入绝对路径")
    if raw_path.is_symlink():
        raise ValueError("HMAC key必须是非符号链接普通文件")
    resolved_key = raw_path.resolve(strict=True)
    resolved_state = _resolved_state_dir(state_dir)
    try:
        resolved_key.relative_to(resolved_state)
    except ValueError:
        pass
    else:
        raise ValueError("HMAC key必须位于state目录外")
    metadata = resolved_key.stat()
    if not stat.S_ISREG(metadata.st_mode):
        raise ValueError("HMAC key必须是普通文件")
    if stat.S_IMODE(metadata.st_mode) & 0o077:
        raise ValueError("HMAC key权限必须为0600或更严格")
    key = resolved_key.read_bytes()
    if len(key) < 32:
        raise ValueError("HMAC key至少需要32字节")
    return key


def _target_dir(state_dir: Path | str, target_issue: str) -> Path:
    return _resolved_state_dir(state_dir) / target_issue


def _envelope(payload: Mapping[str, object], key: bytes) -> dict[str, object]:
    payload_document = dict(payload)
    payload_sha256 = _sha256(payload_document)
    authentication_input = {
        "payload": payload_document,
        "payloadSha256": payload_sha256,
    }
    hmac_sha256 = hmac.new(
        key, _canonical_bytes(authentication_input), hashlib.sha256
    ).hexdigest()
    unsigned = {
        **authentication_input,
        "hmacAlgorithm": "HMAC-SHA256",
        "hmacSha256": hmac_sha256,
    }
    return {**unsigned, "artifactSha256": _sha256(unsigned)}


def _verify_envelope(
    document: object, key: bytes, *, expected_kind: str
) -> dict[str, object]:
    if not isinstance(document, Mapping):
        raise ValueError(f"{expected_kind}工件格式非法")
    payload = document.get("payload")
    if not isinstance(payload, Mapping):
        raise ValueError(f"{expected_kind}工件缺少payload")
    claimed_payload_hash = document.get("payloadSha256")
    actual_payload_hash = _sha256(payload)
    if not isinstance(claimed_payload_hash, str) or not hmac.compare_digest(
        claimed_payload_hash, actual_payload_hash
    ):
        raise ValueError(f"{expected_kind}规范摘要校验失败")
    authentication_input = {
        "payload": dict(payload),
        "payloadSha256": claimed_payload_hash,
    }
    expected_hmac = hmac.new(
        key, _canonical_bytes(authentication_input), hashlib.sha256
    ).hexdigest()
    claimed_hmac = document.get("hmacSha256")
    if not isinstance(claimed_hmac, str) or not hmac.compare_digest(
        claimed_hmac, expected_hmac
    ):
        raise ValueError(f"{expected_kind} HMAC认证失败")
    unsigned = {
        **authentication_input,
        "hmacAlgorithm": "HMAC-SHA256",
        "hmacSha256": claimed_hmac,
    }
    expected_artifact_hash = _sha256(unsigned)
    claimed_artifact_hash = document.get("artifactSha256")
    if not isinstance(claimed_artifact_hash, str) or not hmac.compare_digest(
        claimed_artifact_hash, expected_artifact_hash
    ):
        raise ValueError(f"{expected_kind}工件摘要校验失败")
    if payload.get("artifactType") != expected_kind:
        raise ValueError(f"{expected_kind}工件类型不匹配")
    return dict(document)


def _read_json(path: Path) -> object:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise ValueError(f"缺少链工件：{path.name}") from error
    except json.JSONDecodeError as error:
        raise ValueError(f"链工件JSON非法：{path.name}") from error


def _write_exclusive(path: Path, document: Mapping[str, object]) -> None:
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    descriptor = os.open(path, flags, 0o600)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
            json.dump(
                document,
                stream,
                ensure_ascii=False,
                sort_keys=True,
                indent=2,
                allow_nan=False,
            )
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def _registration(
    state_dir: Path | str, key: bytes, target_issue: str
) -> dict[str, object]:
    path = _target_dir(state_dir, target_issue) / "registration.json"
    return _verify_envelope(_read_json(path), key, expected_kind="registration")


def _validated_registration(
    state_dir: Path | str, key: bytes, target_issue: str
) -> dict[str, object]:
    registration = _registration(state_dir, key, target_issue)
    payload = cast(Mapping[str, object], registration["payload"])
    if payload.get("schemaVersion") != SCHEMA_VERSION:
        raise ValueError("registration schemaVersion不匹配")
    if payload.get("protocolSha256") != protocol_sha256():
        raise ValueError("registration协议摘要不匹配")
    if payload.get("targetIssue") != target_issue:
        raise ValueError("registration target不匹配")
    basis_issue = _numeric_issue(payload.get("basisIssue"), "registration basis")
    if int(target_issue) <= int(basis_issue):
        raise ValueError("registration target必须大于basis")
    if not str(payload.get("sourceFingerprint", "")).strip():
        raise ValueError("registration source fingerprint不能为空")
    return registration


def validate_registered_history(
    state_dir: Path | str,
    key_path: Path | str,
    history: Sequence[SSQDraw],
    target_issue: str,
) -> None:
    """验证调用者提供的严格前序历史仍与注册绑定一致。"""

    target = _numeric_issue(target_issue, "target")
    key = _read_key(state_dir, key_path)
    registration = _validated_registration(state_dir, key, target)
    payload = cast(Mapping[str, object], registration["payload"])
    ordered = validate_history(history)
    if ordered[-1].issue != payload["basisIssue"]:
        raise ValueError("历史最后期与registration basis不匹配")
    if official_history_sha256(ordered) != payload["canonicalHistorySha256"]:
        raise ValueError("历史history hash与registration不匹配")


def register(
    *,
    state_dir: Path | str,
    key_path: Path | str,
    history: Sequence[SSQDraw],
    basis_issue: str,
    target_issue: str,
    source_fingerprint: str,
    freshness: str,
    created_at: str | None = None,
) -> dict[str, object]:
    """独占创建一个目标期目录及其注册工件。"""

    _require_freshness(freshness)
    basis = _numeric_issue(basis_issue, "basis")
    target = _numeric_issue(target_issue, "target")
    if int(target) <= int(basis):
        raise ValueError("target必须大于basis")
    fingerprint = str(source_fingerprint).strip()
    if not fingerprint:
        raise ValueError("source fingerprint不能为空")
    key = _read_key(state_dir, key_path)
    ordered = validate_history(history)
    if ordered[-1].issue != basis:
        raise ValueError("历史最后期必须等于basis")
    payload: dict[str, object] = {
        "schemaVersion": SCHEMA_VERSION,
        "artifactType": "registration",
        "basisIssue": basis,
        "targetIssue": target,
        "canonicalHistorySha256": official_history_sha256(ordered),
        "sourceFingerprint": fingerprint,
        "protocolSha256": protocol_sha256(),
        "createdAt": created_at or _utc_now(),
        "freshness": freshness,
        "status": STATUS,
        "formalRecommendationStatus": FORMAL_RECOMMENDATION_STATUS,
        "previousArtifactSha256": None,
    }
    document = _envelope(payload, key)
    state = _resolved_state_dir(state_dir)
    state.mkdir(parents=True, exist_ok=True)
    directory = state / target
    try:
        directory.mkdir(mode=0o700)
    except FileExistsError as error:
        raise FileExistsError(f"target状态目录已存在，禁止覆盖：{target}") from error
    _write_exclusive(directory / "registration.json", document)
    return document


def _plan_numbers(plan: Mapping[str, object]) -> tuple[list[int], list[int], int]:
    try:
        raw_dan = plan["redDan"]
        raw_tuo = plan["redTuo"]
        raw_blue = plan["blue"]
    except KeyError as error:
        raise ValueError(f"三臂方案缺少字段：{error.args[0]}") from error
    if not isinstance(raw_dan, Sequence) or isinstance(raw_dan, (str, bytes)):
        raise ValueError("三臂方案胆码结构非法")
    if not isinstance(raw_tuo, Sequence) or isinstance(raw_tuo, (str, bytes)):
        raise ValueError("三臂方案拖码结构非法")
    if isinstance(raw_blue, Sequence) and not isinstance(raw_blue, (str, bytes)):
        if len(raw_blue) != 1:
            raise ValueError("三臂方案必须恰有1个蓝球")
        blue = int(str(raw_blue[0]))
    else:
        blue = int(str(raw_blue))
    red_dan = [int(str(value)) for value in raw_dan]
    red_tuo = [int(str(value)) for value in raw_tuo]
    expand_dantuo_tickets(red_dan, red_tuo, blue)
    return red_dan, red_tuo, blue


def _arm(arm_id: str, plan: Mapping[str, object]) -> dict[str, object]:
    _plan_numbers(plan)
    if arm_id == "random":
        count = plan.get("ticketsPerIssue")
    else:
        count = plan.get("betCount")
    if count != BET_COUNT or plan.get("costYuan") != COST_YUAN:
        raise ValueError("三臂均必须为36注72元")
    return {
        "armId": arm_id,
        "status": STATUS,
        "formalRecommendationStatus": FORMAL_RECOMMENDATION_STATUS,
        "betCount": BET_COUNT,
        "costYuan": COST_YUAN,
        "plan": dict(plan),
        "planSha256": _sha256(plan),
    }


def snapshot(
    *,
    state_dir: Path | str,
    key_path: Path | str,
    history: Sequence[SSQDraw],
    target_issue: str,
    freshness: str,
    created_at: str | None = None,
) -> dict[str, object]:
    """验证注册绑定并一次性冻结三臂完整方案。"""

    _require_freshness(freshness)
    target = _numeric_issue(target_issue, "target")
    key = _read_key(state_dir, key_path)
    directory = _target_dir(state_dir, target)
    if not directory.is_dir():
        raise ValueError("target尚未注册")
    registration = _validated_registration(state_dir, key, target)
    registration_payload = cast(Mapping[str, object], registration["payload"])
    if (
        not history
        or getattr(history[-1], "issue", None) != registration_payload["basisIssue"]
    ):
        raise ValueError("历史最后期必须等于registration basis")
    ordered = validate_history(history)
    if ordered[-1].issue != registration_payload["basisIssue"]:
        raise ValueError("历史最后期必须等于registration basis")
    if (
        official_history_sha256(ordered)
        != registration_payload["canonicalHistorySha256"]
    ):
        raise ValueError("历史history hash与registration不匹配")
    full_history = generate_candidate(ordered)
    recent120 = generate_recent120_candidate(ordered)
    random_plan = build_equal_cost_baseline(target)
    if full_history.get("basisIssue") != registration_payload["basisIssue"]:
        raise ValueError("full_history basis与registration不匹配")
    if recent120.get("basisIssue") != registration_payload["basisIssue"]:
        raise ValueError("recent120 basis与registration不匹配")
    if (
        full_history.get("historyHash")
        != registration_payload["canonicalHistorySha256"]
    ):
        raise ValueError("full_history history hash与registration不匹配")
    if recent120.get("historyHash") != registration_payload["canonicalHistorySha256"]:
        raise ValueError("recent120 history hash与registration不匹配")
    if random_plan.get("targetIssue") != target:
        raise ValueError("random target与registration不匹配")
    arms = {
        "full_history": _arm("full_history", full_history),
        "recent120": _arm("recent120", recent120),
        "random": _arm("random", random_plan),
    }
    payload: dict[str, object] = {
        "schemaVersion": SCHEMA_VERSION,
        "artifactType": "snapshot",
        "basisIssue": registration_payload["basisIssue"],
        "targetIssue": target,
        "canonicalHistorySha256": registration_payload["canonicalHistorySha256"],
        "protocolSha256": protocol_sha256(),
        "createdAt": created_at or _utc_now(),
        "freshness": freshness,
        "status": STATUS,
        "formalRecommendationStatus": FORMAL_RECOMMENDATION_STATUS,
        "previousArtifactSha256": registration["artifactSha256"],
        "arms": arms,
    }
    document = _envelope(payload, key)
    path = directory / "snapshot.json"
    try:
        _write_exclusive(path, document)
    except FileExistsError as error:
        raise FileExistsError("snapshot已存在，禁止重复或覆盖") from error
    return document


def _verified_chain(
    state_dir: Path | str, key: bytes, target_issue: str
) -> tuple[dict[str, object], dict[str, object] | None, dict[str, object] | None]:
    directory = _target_dir(state_dir, target_issue)
    if not directory.is_dir():
        raise ValueError("target状态目录不存在")
    unexpected = sorted(
        path.name for path in directory.iterdir() if path.name not in ARTIFACT_FILES
    )
    if unexpected:
        raise ValueError(f"target目录包含协议外文件：{unexpected[0]}")
    registration = _validated_registration(state_dir, key, target_issue)
    snapshot_document: dict[str, object] | None = None
    observation: dict[str, object] | None = None
    snapshot_path = directory / "snapshot.json"
    observation_path = directory / "observation.json"
    if snapshot_path.exists():
        snapshot_document = _verify_envelope(
            _read_json(snapshot_path), key, expected_kind="snapshot"
        )
        snapshot_payload = cast(Mapping[str, object], snapshot_document["payload"])
        if snapshot_payload.get("targetIssue") != target_issue:
            raise ValueError("snapshot target链绑定失败")
        if snapshot_payload.get("protocolSha256") != protocol_sha256():
            raise ValueError("snapshot协议摘要不匹配")
        if snapshot_payload.get("previousArtifactSha256") != registration.get(
            "artifactSha256"
        ):
            raise ValueError("snapshot前向链摘要不匹配")
        arms = snapshot_payload.get("arms")
        if not isinstance(arms, Mapping) or set(arms) != {
            "full_history",
            "recent120",
            "random",
        }:
            raise ValueError("snapshot三臂结构非法")
        for arm_id, raw_arm in arms.items():
            if not isinstance(raw_arm, Mapping):
                raise ValueError("snapshot三臂工件非法")
            plan = raw_arm.get("plan")
            if not isinstance(plan, Mapping):
                raise ValueError("snapshot三臂缺少完整方案")
            if raw_arm.get("planSha256") != _sha256(plan):
                raise ValueError("snapshot方案摘要不匹配")
            rebuilt = _arm(str(arm_id), plan)
            if dict(raw_arm) != rebuilt:
                raise ValueError("snapshot三臂合同不匹配")
    if observation_path.exists():
        if snapshot_document is None:
            raise ValueError("observation缺少前序snapshot链")
        observation = _verify_envelope(
            _read_json(observation_path), key, expected_kind="observation"
        )
        observation_payload = cast(Mapping[str, object], observation["payload"])
        if observation_payload.get("targetIssue") != target_issue:
            raise ValueError("observation target链绑定失败")
        if observation_payload.get("protocolSha256") != protocol_sha256():
            raise ValueError("observation协议摘要不匹配")
        if observation_payload.get("previousArtifactSha256") != snapshot_document.get(
            "artifactSha256"
        ):
            raise ValueError("observation前向链摘要不匹配")
    return registration, snapshot_document, observation


def _validated_draw(
    winning_red: Sequence[int], winning_blue: int
) -> tuple[list[int], int]:
    if isinstance(winning_red, (str, bytes)) or len(winning_red) != 6:
        raise ValueError("目标期开奖必须包含6个唯一红球")
    if any(isinstance(ball, bool) or not isinstance(ball, int) for ball in winning_red):
        raise ValueError("目标期红球必须是整数")
    normalized_red = sorted(winning_red)
    if len(set(normalized_red)) != 6:
        raise ValueError("目标期开奖必须包含6个唯一红球")
    if any(not 1 <= ball <= 33 for ball in normalized_red):
        raise ValueError("目标期红球必须位于1至33")
    if isinstance(winning_blue, bool) or not isinstance(winning_blue, int):
        raise ValueError("目标期蓝球必须是整数")
    if not 1 <= winning_blue <= 16:
        raise ValueError("目标期蓝球必须位于1至16")
    return normalized_red, winning_blue


def settle(
    *,
    state_dir: Path | str,
    key_path: Path | str,
    target_issue: str,
    winning_red: Sequence[int],
    winning_blue: int,
    observed_at: str | None = None,
) -> dict[str, object]:
    """仅对精确注册目标追加一次覆盖事实观察。"""

    target = _numeric_issue(target_issue, "target")
    key = _read_key(state_dir, key_path)
    directory = _target_dir(state_dir, target)
    if not directory.is_dir():
        raise ValueError("target与已注册目标不匹配")
    _, snapshot_document, observation = _verified_chain(state_dir, key, target)
    if snapshot_document is None:
        raise ValueError("settle前必须存在已验证snapshot")
    if observation is not None:
        raise FileExistsError("observation已存在，禁止重复结算")
    red, blue = _validated_draw(winning_red, winning_blue)
    snapshot_payload = cast(Mapping[str, object], snapshot_document["payload"])
    arms = cast(Mapping[str, Mapping[str, object]], snapshot_payload["arms"])
    coverage = {
        arm_id: audit_plan_against_draw(
            cast(Mapping[str, object], arm["plan"]), red, blue
        )
        for arm_id, arm in arms.items()
    }
    payload: dict[str, object] = {
        "schemaVersion": SCHEMA_VERSION,
        "artifactType": "observation",
        "targetIssue": target,
        "protocolSha256": protocol_sha256(),
        "observedAt": observed_at or _utc_now(),
        "status": STATUS,
        "formalRecommendationStatus": FORMAL_RECOMMENDATION_STATUS,
        "previousArtifactSha256": snapshot_document["artifactSha256"],
        "winningRed": red,
        "winningBlue": blue,
        "coverageByArm": coverage,
        "financialEvaluationPerformed": False,
        "automaticNextIssueGenerated": False,
    }
    document = _envelope(payload, key)
    try:
        _write_exclusive(directory / "observation.json", document)
    except FileExistsError as error:
        raise FileExistsError("observation已存在，禁止重复结算") from error
    return document


def verify(
    state_dir: Path | str, key_path: Path | str, target_issue: str
) -> dict[str, object]:
    """验证现有 registration/snapshot/observation 的摘要、HMAC 与链关系。"""

    target = _numeric_issue(target_issue, "target")
    key = _read_key(state_dir, key_path)
    _, snapshot_document, observation = _verified_chain(state_dir, key, target)
    phase = (
        "settled"
        if observation
        else "snapshotted" if snapshot_document else "registered"
    )
    return {
        "schemaVersion": SCHEMA_VERSION,
        "targetIssue": target,
        "valid": True,
        "phase": phase,
        "artifactCount": 1
        + int(snapshot_document is not None)
        + int(observation is not None),
    }


def status(
    state_dir: Path | str, key_path: Path | str, target_issue: str
) -> dict[str, object]:
    """返回经完整认证后的单目标链状态。"""

    return verify(state_dir, key_path, target_issue)


__all__ = [
    "ARTIFACT_FILES",
    "BET_COUNT",
    "COST_YUAN",
    "FORMAL_RECOMMENDATION_STATUS",
    "FRESHNESS_DECLARATION",
    "PROTOCOL",
    "SCHEMA_VERSION",
    "STATUS",
    "protocol_sha256",
    "register",
    "settle",
    "snapshot",
    "status",
    "validate_registered_history",
    "verify",
]
