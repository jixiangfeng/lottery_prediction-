# -*- coding: utf-8 -*-
"""双色球全历史频率红球 TopK 信号归因审计 v1。

本模块只读取冻结的官方历史快照并生成归因统计，不生成未来期结果，
也不接入任何现有预测、候选或公开桥接端点。

示例：
    report = load_and_run(Path("history.csv"), Path("audit.json"))
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import random
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from statistics import fmean
from typing import Mapping, Sequence

RED_BALL_COUNT = 33
DRAW_RED_COUNT = 6
TOP_K_VALUES = (4, 8, 13, 20)
SEGMENT_LENGTHS: tuple[tuple[str, int], ...] = (
    ("warmup", 240),
    ("development", 500),
    ("validation", 500),
    ("freeze", 500),
)
FROZEN_TARGET_COUNT = 1_740
RANDOM_SALT = "ssq_topk_signal_attribution_audit_v1:uniform_pool:v1"
BOOTSTRAP_SEED = 20_260_823
BOOTSTRAP_REPLICATES = 2_000
BOOTSTRAP_BLOCK_LENGTH = 20


@dataclass(frozen=True)
class AuditDraw:
    """审计所需的最小官方开奖记录。"""

    issue: str
    red: tuple[int, ...]


def _validate_red(red: Sequence[int], *, context: str) -> tuple[int, ...]:
    normalized = tuple(int(number) for number in red)
    if (
        len(normalized) != DRAW_RED_COUNT
        or len(set(normalized)) != DRAW_RED_COUNT
        or tuple(sorted(normalized)) != normalized
        or not all(1 <= number <= RED_BALL_COUNT for number in normalized)
    ):
        raise ValueError(f"{context}红球号码非法")
    return normalized


def _validate_draws(draws: Sequence[AuditDraw]) -> None:
    seen_issues: set[str] = set()
    seen_numeric_issues: set[int] = set()
    for draw in draws:
        issue = draw.issue.strip()
        if not issue.isdigit():
            raise ValueError("期号非法")
        numeric_issue = int(issue)
        if issue in seen_issues or numeric_issue in seen_numeric_issues:
            raise ValueError(f"重复期号：{issue}")
        seen_issues.add(issue)
        seen_numeric_issues.add(numeric_issue)
        _validate_red(draw.red, context=f"期号 {issue} 的")


def load_official_csv(path: str | Path) -> list[AuditDraw]:
    """只读加载官方 CSV；重复期号或非法号码立即失败。"""

    csv_path = Path(path)
    draws: list[AuditDraw] = []
    seen_issues: set[str] = set()
    seen_numeric_issues: set[int] = set()
    with csv_path.open("r", encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        required = {"issue", "red", "blue"}
        if reader.fieldnames is None or not required.issubset(reader.fieldnames):
            raise ValueError("双色球 CSV 必须包含 issue、red、blue 表头")
        for row_number, row in enumerate(reader, start=2):
            issue = str(row.get("issue", "")).strip()
            if not issue.isdigit():
                raise ValueError(f"双色球 CSV 第 {row_number} 行期号非法")
            numeric_issue = int(issue)
            if issue in seen_issues or numeric_issue in seen_numeric_issues:
                raise ValueError(f"双色球 CSV 存在重复期号：{issue}")
            seen_issues.add(issue)
            seen_numeric_issues.add(numeric_issue)

            red_tokens = str(row.get("red", "")).replace(",", " ").split()
            if len(red_tokens) != DRAW_RED_COUNT or any(
                not token.isdigit() for token in red_tokens
            ):
                raise ValueError(f"双色球 CSV 第 {row_number} 行红球号码非法")
            red = _validate_red(
                tuple(int(token) for token in red_tokens),
                context=f"双色球 CSV 第 {row_number} 行",
            )
            raw_blue = str(row.get("blue", "")).strip()
            if not raw_blue.isdigit() or not 1 <= int(raw_blue) <= 16:
                raise ValueError(f"双色球 CSV 第 {row_number} 行附加号码非法")
            draws.append(AuditDraw(issue=issue, red=red))
    draws.sort(key=lambda draw: int(draw.issue))
    _validate_draws(draws)
    return draws


def frequency_ranking(draws: Sequence[AuditDraw], target_index: int) -> tuple[int, ...]:
    """仅用目标期严格之前的全部输入历史生成频率排名。"""

    if not 0 <= target_index < len(draws):
        raise IndexError("目标期索引越界")
    counts = [0] * (RED_BALL_COUNT + 1)
    for draw in draws[:target_index]:
        for number in _validate_red(draw.red, context=f"期号 {draw.issue} 的"):
            counts[number] += 1
    return tuple(
        sorted(
            range(1, RED_BALL_COUNT + 1), key=lambda number: (-counts[number], number)
        )
    )


def deterministic_random_pool(
    target_issue: str, k: int, *, salt: str = RANDOM_SALT
) -> tuple[int, ...]:
    """按固定盐、目标期和 K 派生 SHA-256 种子，并用 MT19937 取一次样本。"""

    if k not in TOP_K_VALUES:
        raise ValueError(f"K 必须固定为 {TOP_K_VALUES}")
    material = f"{salt}|{target_issue}|{k}".encode("utf-8")
    seed = int.from_bytes(hashlib.sha256(material).digest(), "big")
    generator = random.Random(seed)
    remaining = list(range(1, RED_BALL_COUNT + 1))
    pool: list[int] = []
    for _ in range(k):
        pool.append(remaining.pop(generator.randrange(len(remaining))))
    return tuple(sorted(pool))


def _exact_value(value: Fraction) -> dict[str, object]:
    return {
        "numerator": value.numerator,
        "denominator": value.denominator,
        "decimal": float(value),
    }


def _probability_value(value: Fraction) -> dict[str, object]:
    return {
        "fraction": {
            "numerator": value.numerator,
            "denominator": value.denominator,
        },
        "decimal": float(value),
    }


def hypergeometric_theory(k: int) -> dict[str, object]:
    """返回均匀 K 子集与实际 6 红交集的精确超几何理论值。"""

    if k not in TOP_K_VALUES:
        raise ValueError(f"K 必须固定为 {TOP_K_VALUES}")
    denominator = math.comb(RED_BALL_COUNT, DRAW_RED_COUNT)

    def probability(exact: int) -> Fraction:
        if exact < 0 or exact > DRAW_RED_COUNT or exact > k:
            return Fraction(0, 1)
        outside = DRAW_RED_COUNT - exact
        if outside < 0 or outside > RED_BALL_COUNT - k:
            return Fraction(0, 1)
        return Fraction(
            math.comb(k, exact) * math.comb(RED_BALL_COUNT - k, outside),
            denominator,
        )

    probabilities = {exact: probability(exact) for exact in range(DRAW_RED_COUNT + 1)}
    return {
        "formula": "P(X=x)=C(K,x)*C(33-K,6-x)/C(33,6); E[X]=6K/33",
        "mean": _exact_value(Fraction(DRAW_RED_COUNT * k, RED_BALL_COUNT)),
        "atLeast4": _probability_value(
            sum((probabilities[x] for x in range(4, 7)), Fraction())
        ),
        "atLeast5": _probability_value(
            sum((probabilities[x] for x in range(5, 7)), Fraction())
        ),
        "exactly6": _probability_value(probabilities[6]),
    }


def segment_target_indices(total_count: int) -> dict[str, range]:
    """将完整输入中的最新 1740 期固定切成四段。"""

    if total_count < FROZEN_TARGET_COUNT:
        raise ValueError("官方历史不足1740期，审计失败关闭")
    cursor = total_count - FROZEN_TARGET_COUNT
    segments: dict[str, range] = {}
    for name, length in SEGMENT_LENGTHS:
        segments[name] = range(cursor, cursor + length)
        cursor += length
    return segments


def _percentile(sorted_values: Sequence[float], probability: float) -> float:
    if not sorted_values:
        raise ValueError("分位数输入不能为空")
    position = (len(sorted_values) - 1) * probability
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return float(sorted_values[lower])
    weight = position - lower
    return float(sorted_values[lower] * (1 - weight) + sorted_values[upper] * weight)


def circular_block_bootstrap(
    differences: Sequence[int | float],
    *,
    seed: int = BOOTSTRAP_SEED,
    replicates: int = BOOTSTRAP_REPLICATES,
    block_length: int = BOOTSTRAP_BLOCK_LENGTH,
) -> dict[str, object]:
    """对每期交集差执行固定长度的循环块 bootstrap。"""

    values = tuple(float(value) for value in differences)
    if not values:
        raise ValueError("bootstrap 差异序列不能为空")
    if replicates <= 0 or block_length <= 0:
        raise ValueError("bootstrap 参数必须为正整数")
    sample_size = len(values)
    full_blocks, remainder = divmod(sample_size, block_length)
    circular = values + values[: max(0, block_length - 1)]
    block_sums = [
        sum(circular[start : start + block_length]) for start in range(sample_size)
    ]
    remainder_sums = (
        [sum(circular[start : start + remainder]) for start in range(sample_size)]
        if remainder
        else []
    )
    generator = random.Random(seed)
    replicate_means: list[float] = []
    for _ in range(replicates):
        total = sum(
            block_sums[generator.randrange(sample_size)] for _ in range(full_blocks)
        )
        if remainder:
            total += remainder_sums[generator.randrange(sample_size)]
        replicate_means.append(total / sample_size)
    replicate_means.sort()
    return {
        "method": "fixed_20_period_circular_block_bootstrap",
        "blockLength": block_length,
        "replicates": replicates,
        "seed": seed,
        "observedMeanDifference": fmean(values),
        "ci95": {
            "lower": _percentile(replicate_means, 0.025),
            "upper": _percentile(replicate_means, 0.975),
        },
    }


def _rate(count: int, periods: int) -> dict[str, object]:
    return {"count": count, "periodRate": count / periods}


def _intersection_metrics(values: Sequence[int]) -> dict[str, object]:
    if not values:
        raise ValueError("交集序列不能为空")
    periods = len(values)
    return {
        "meanIntersections": fmean(values),
        "atLeast4": _rate(sum(value >= 4 for value in values), periods),
        "atLeast5": _rate(sum(value >= 5 for value in values), periods),
        "atLeast6": _rate(sum(value >= 6 for value in values), periods),
    }


def _gate_count(segment: Mapping[str, object], side: str) -> int:
    side_metrics = segment.get(side)
    if not isinstance(side_metrics, Mapping):
        raise ValueError(f"门禁缺少 {side} 指标")
    coverage = side_metrics.get("atLeast4")
    if not isinstance(coverage, Mapping) or not isinstance(coverage.get("count"), int):
        raise ValueError(f"门禁缺少 {side} 的 >=4 次数")
    return int(coverage["count"])


def _gate_lower(segment: Mapping[str, object]) -> float:
    bootstrap = segment.get("bootstrap20")
    if not isinstance(bootstrap, Mapping):
        raise ValueError("门禁缺少 bootstrap20")
    ci95 = bootstrap.get("ci95")
    if not isinstance(ci95, Mapping) or not isinstance(ci95.get("lower"), (int, float)):
        raise ValueError("门禁缺少 bootstrap CI 下界")
    return float(ci95["lower"])


def apply_research_gate(
    metrics_by_k: Mapping[int, Mapping[str, Mapping[str, object]]],
) -> dict[str, object]:
    """仅以 validation 和 freeze 对四个固定 K 执行研究门禁。"""

    if set(metrics_by_k) != set(TOP_K_VALUES):
        raise ValueError(f"门禁必须且只能包含 K={TOP_K_VALUES}")
    by_k: dict[str, object] = {}
    all_passed = True
    for k in TOP_K_VALUES:
        segments = metrics_by_k[k]
        checks: dict[str, object] = {}
        passed = True
        for segment_name in ("validation", "freeze"):
            segment = segments.get(segment_name)
            if not isinstance(segment, Mapping):
                raise ValueError(f"K={k} 缺少 {segment_name} 指标")
            lower_positive = _gate_lower(segment) > 0
            coverage_not_lower = _gate_count(segment, "model") >= _gate_count(
                segment, "random"
            )
            segment_passed = lower_positive and coverage_not_lower
            checks[segment_name] = {
                "bootstrapCiLowerAboveZero": lower_positive,
                "atLeast4CoverageNotBelowRandom": coverage_not_lower,
                "passed": segment_passed,
            }
            passed = passed and segment_passed
        by_k[str(k)] = {
            "status": "signal_research_only" if passed else "uniform_abstain",
            "checks": checks,
        }
        all_passed = all_passed and passed
    return {
        "byK": by_k,
        "overallStatus": (
            "signal_research_only"
            if all_passed
            else "stop_historical_tuning_and_future_blind_observation"
        ),
        "selectedCandidateId": None,
        "researchOnly": True,
        "predictionClaim": False,
    }


def run_audit(draws: Sequence[AuditDraw]) -> dict[str, object]:
    """对完整输入历史执行一次冻结的 TopK 信号归因审计。"""

    ordered = sorted(draws, key=lambda draw: int(draw.issue))
    _validate_draws(ordered)
    target_ranges = segment_target_indices(len(ordered))
    segment_by_index = {
        index: name for name, indices in target_ranges.items() for index in indices
    }
    observations: dict[str, list[dict[str, object]]] = {
        name: [] for name, _ in SEGMENT_LENGTHS
    }
    model_values: dict[str, dict[int, list[int]]] = {
        name: {k: [] for k in TOP_K_VALUES} for name, _ in SEGMENT_LENGTHS
    }
    random_values: dict[str, dict[int, list[int]]] = {
        name: {k: [] for k in TOP_K_VALUES} for name, _ in SEGMENT_LENGTHS
    }
    counts = [0] * (RED_BALL_COUNT + 1)
    for index, draw in enumerate(ordered):
        segment_name = segment_by_index.get(index)
        if segment_name is not None:
            ranking = tuple(
                sorted(
                    range(1, RED_BALL_COUNT + 1),
                    key=lambda number: (-counts[number], number),
                )
            )
            actual = set(draw.red)
            intersections: dict[str, object] = {}
            for k in TOP_K_VALUES:
                model_intersection = len(actual.intersection(ranking[:k]))
                random_intersection = len(
                    actual.intersection(deterministic_random_pool(draw.issue, k))
                )
                model_values[segment_name][k].append(model_intersection)
                random_values[segment_name][k].append(random_intersection)
                intersections[str(k)] = {
                    "model": model_intersection,
                    "random": random_intersection,
                }
            observations[segment_name].append(
                {"targetIssue": draw.issue, "intersectionsByK": intersections}
            )
        for number in draw.red:
            counts[number] += 1

    segments: dict[str, object] = {}
    metrics_by_k: dict[int, dict[str, Mapping[str, object]]] = {
        k: {} for k in TOP_K_VALUES
    }
    for segment_name, expected_length in SEGMENT_LENGTHS:
        by_k: dict[str, object] = {}
        for k in TOP_K_VALUES:
            model = model_values[segment_name][k]
            baseline = random_values[segment_name][k]
            metrics: dict[str, object] = {
                "model": _intersection_metrics(model),
                "random": _intersection_metrics(baseline),
                "theory": hypergeometric_theory(k),
                "bootstrap20": circular_block_bootstrap(
                    [left - right for left, right in zip(model, baseline, strict=True)]
                ),
            }
            by_k[str(k)] = metrics
            metrics_by_k[k][segment_name] = metrics
        segments[segment_name] = {
            "periodCount": expected_length,
            "byK": by_k,
            "observations": observations[segment_name],
        }

    gate = apply_research_gate(metrics_by_k)
    report: dict[str, object] = {
        "schemaVersion": 1,
        "auditId": "ssq_topk_signal_attribution_audit_v1",
        "lottery": "ssq",
        "protocol": {
            "ranking": "all_strict_prior_official_history_equal_weight_frequency_desc_number_asc",
            "fixedK": list(TOP_K_VALUES),
            "latestTargetPeriods": FROZEN_TARGET_COUNT,
            "segments": {name: length for name, length in SEGMENT_LENGTHS},
            "randomMethod": "fixed_salt_target_issue_k_sha256_mt19937_single_sample",
            "randomSalt": RANDOM_SALT,
            "bootstrap": {
                "method": "fixed_20_period_circular_block_bootstrap",
                "blockLength": BOOTSTRAP_BLOCK_LENGTH,
                "replicates": BOOTSTRAP_REPLICATES,
                "seed": BOOTSTRAP_SEED,
            },
        },
        "input": {
            "completeHistoryPeriods": len(ordered),
            "targetStartIssue": ordered[-FROZEN_TARGET_COUNT].issue,
            "targetEndIssue": ordered[-1].issue,
            "priorHistoryBeforeTargetBlock": len(ordered) - FROZEN_TARGET_COUNT,
        },
        "segments": segments,
        "gate": gate,
        "overallStatus": gate["overallStatus"],
        "selectedCandidateId": None,
        "researchOnly": True,
        "predictionClaim": False,
    }
    canonical = json.dumps(
        report, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )
    report["reportSha256"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return report


def load_and_run(csv_path: str | Path, output_path: str | Path) -> dict[str, object]:
    """加载指定 CSV，并且只向指定输出文件写入 JSON 报告。"""

    report = run_audit(load_official_csv(csv_path))
    destination = Path(output_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return report


__all__ = [
    "AuditDraw",
    "apply_research_gate",
    "circular_block_bootstrap",
    "deterministic_random_pool",
    "frequency_ranking",
    "hypergeometric_theory",
    "load_and_run",
    "load_official_csv",
    "run_audit",
    "segment_target_indices",
]
