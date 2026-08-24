# -*- coding: utf-8 -*-
"""双色球 4 胆 9 拖 1 蓝影子研究候选与冻结协议。"""

from __future__ import annotations

import hashlib
import itertools
import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Mapping, Sequence

from src.analysis.ssq_ensemble_v1 import FixedEnsembleState, blue_top1
from src.analysis.ssq_history import SSQDraw

GENERATOR_TYPE = "PYTHON_SSQ_DANTUO_4DAN_9TUO_BLUE1"
GENERATOR_VERSION = "dantuo-4dan-9tuo-blue1-v1"
STATUS = "SHADOW_RESEARCH"
BET_COUNT = 36
COST_YUAN = 72
_CANDIDATE_HASH_FIELDS = (
    "generatorType",
    "generatorVersion",
    "basisIssue",
    "historyHash",
    "redDan",
    "redTuo",
    "blue",
    "betCount",
    "costYuan",
)


def official_history_sha256(draws: Sequence[SSQDraw]) -> str:
    """按既有 SSQ next 接口规则计算规范历史 SHA-256。

    示例：``official_history_sha256(draws)`` 会先按数字期号升序规范化。
    """

    ordered = sorted(draws, key=lambda draw: int(draw.issue))
    canonical_history = "".join(
        ",".join(
            [draw.issue, *(f"{ball:02d}" for ball in draw.red), f"{draw.blue:02d}"]
        )
        + "\n"
        for draw in ordered
    )
    return hashlib.sha256(canonical_history.encode("utf-8")).hexdigest()


def generate_candidate(draws: Sequence[SSQDraw]) -> dict[str, object]:
    """生成固定 4 胆 9 拖 1 蓝的影子研究候选。

    示例：``generate_candidate(draws)`` 返回 36 注、固定成本 72 元的响应。
    """

    if not draws:
        raise ValueError("缺少官方双色球历史，无法生成4胆9拖1蓝研究候选")
    ordered = sorted(draws, key=lambda draw: int(draw.issue))
    red_counts = [0] * 34
    state = FixedEnsembleState()
    for draw in ordered:
        for ball in draw.red:
            red_counts[ball] += 1
        state.score_then_update(draw)
    ranked_red = sorted(range(1, 34), key=lambda ball: (-red_counts[ball], ball))
    _, blue_probabilities, _ = state.predict()
    red_dan = [f"{ball:02d}" for ball in ranked_red[:4]]
    red_tuo = [f"{ball:02d}" for ball in ranked_red[4:13]]
    blue = f"{blue_top1(blue_probabilities):02d}"
    return {
        "basisIssue": ordered[-1].issue,
        "historyHash": official_history_sha256(ordered),
        "generatorType": GENERATOR_TYPE,
        "generatorVersion": GENERATOR_VERSION,
        "status": STATUS,
        "redDan": red_dan,
        "redTuo": red_tuo,
        "blue": [blue],
        "betCount": BET_COUNT,
        "costYuan": COST_YUAN,
        "lines": [
            {"red": [*red_dan, *combination], "blue": blue}
            for combination in itertools.combinations(red_tuo, 2)
        ],
        "methodology": (
            "红球以basisIssue为截止期，使用完整官方历史等权频率排序，"
            "计数降序且号码升序打破平局；Top4为胆码、后续9个为拖码。"
            "该红球全历史频率方法仅用于覆盖研究，不属于严格前瞻模型；"
            "蓝球使用既有严格在线概率Top1。"
        ),
        "disclaimer": (
            "仅供SHADOW_RESEARCH覆盖研究，不代表预测能力，不保证中奖或收益。"
        ),
    }


def candidate_sha256(candidate: Mapping[str, object]) -> str:
    """对冻结合同字段按固定 UTF-8 规范计算候选 SHA-256。

    示例：相同响应调用 ``candidate_sha256(candidate)`` 始终得到相同结果。
    """

    try:
        canonical_payload = {
            field: candidate[field] for field in _CANDIDATE_HASH_FIELDS
        }
    except KeyError as error:
        raise ValueError(f"候选缺少冻结字段：{error.args[0]}") from error
    canonical = json.dumps(
        canonical_payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def freeze_candidate(
    candidate: Mapping[str, object],
    output_dir: Path | str,
    *,
    frozen_at: str | None = None,
) -> Path:
    """显式写入包含完整响应、冻结时间与候选哈希的 JSON 工件。

    示例：``freeze_candidate(candidate, "reports/frozen")`` 原子写入一个文件。
    """

    timestamp = frozen_at or datetime.now(timezone.utc).isoformat().replace(
        "+00:00", "Z"
    )
    digest = candidate_sha256(candidate)
    artifact = {
        "response": dict(candidate),
        "frozenAt": timestamp,
        "candidateHash": digest,
    }
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"ssq-dantuo-4dan-9tuo-{candidate['basisIssue']}-{digest}.json"
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{path.name}.", dir=directory
    )
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
            json.dump(
                artifact,
                stream,
                ensure_ascii=False,
                sort_keys=True,
                indent=2,
                allow_nan=False,
            )
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
    return path


__all__ = [
    "BET_COUNT",
    "COST_YUAN",
    "GENERATOR_TYPE",
    "GENERATOR_VERSION",
    "STATUS",
    "candidate_sha256",
    "freeze_candidate",
    "generate_candidate",
    "official_history_sha256",
]
