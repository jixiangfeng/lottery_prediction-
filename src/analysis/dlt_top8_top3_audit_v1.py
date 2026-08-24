# -*- coding: utf-8 -*-
"""独立大乐透 Top8+Top3 固定成本审计 v1（仅研究用途，不产生未来候选）。

每期候选只由该期之前的开奖记录构成：前区等权频率 Top8、后区 Top3。
完整展开为 168 注；正式候选以确定性的 35 注联合覆盖构造控制为 70 元/期。
"""

from __future__ import annotations

import hashlib
import itertools
import json
import random
from dataclasses import asdict, dataclass
from pathlib import Path
from statistics import mean
from typing import Mapping, Sequence

FRONT_SIZE = 35
BACK_SIZE = 12
FORMAL_TICKET_COUNT = 35
FULL_TICKET_COUNT = 168
UNIT_COST = 2


@dataclass(frozen=True)
class AuditConfig:
    """预注册的样本区间和 bootstrap 参数。"""

    warmup: int = 240
    development: int = 500
    validation: int = 500
    freeze: int = 500
    bootstrap_block: int = 20
    bootstrap_samples: int = 2_000
    baseline_seed: int = 20260813

    @property
    def total_periods(self) -> int:
        return self.warmup + self.development + self.validation + self.freeze

    def require_complete(self, count: int) -> None:
        if count < self.total_periods:
            raise ValueError("数据不足，uniform_abstain：预热+开发+验证+冻结样本不完整")


@dataclass(frozen=True)
class DLTDraw:
    """一期开奖结果和该期官方普通（非追加）奖级金额，单位元。"""

    issue: str
    draw_date: str
    front: tuple[int, ...]
    back: tuple[int, ...]
    prizes: Mapping[str, int | None]


@dataclass(frozen=True)
class Settlement:
    ticket_count: int
    awards: Mapping[str, int]
    return_yuan: int
    cost_yuan: int


Ticket = tuple[tuple[int, ...], tuple[int, ...]]
PRIZE_RULES: Mapping[tuple[int, int], str] = {
    (5, 2): "一等奖",
    (5, 1): "二等奖",
    (5, 0): "三等奖",
    (4, 2): "三等奖",
    (4, 1): "四等奖",
    (3, 2): "四等奖",
    (4, 0): "五等奖",
    (3, 1): "五等奖",
    (2, 2): "五等奖",
    (3, 0): "六等奖",
    (2, 1): "六等奖",
    (1, 2): "六等奖",
    (0, 2): "六等奖",
    (2, 0): "七等奖",
}


def _number_tuple(
    value: object, expected: int, upper: int, label: str
) -> tuple[int, ...]:
    numbers = tuple(sorted(int(x) for x in str(value).replace(",", " ").split()))
    if (
        len(numbers) != expected
        or len(set(numbers)) != expected
        or not all(1 <= x <= upper for x in numbers)
    ):
        raise ValueError(f"{label}号码非法")
    return numbers


def parse_official_history(
    raw_records: Sequence[Mapping[str, object]],
) -> list[DLTDraw]:
    """解析本地官方快照；拒绝缺少普通奖级的记录，绝不推算奖金。"""
    out: list[DLTDraw] = []
    for raw in raw_records:
        issue = str(raw.get("lotteryDrawNum", "")).strip()
        result = str(raw.get("lotteryDrawResult", "")).split()
        if not issue.isdigit() or len(result) != 7:
            raise ValueError("官方大乐透记录缺少期号或7个开奖号码")
        front = _number_tuple(" ".join(result[:5]), 5, FRONT_SIZE, "前区")
        back = _number_tuple(" ".join(result[5:]), 2, BACK_SIZE, "后区")
        prizes: dict[str, int | None] = {}
        grades = raw.get("prizeLevelList")
        if not isinstance(grades, list):
            raise ValueError("官方大乐透奖级非列表")
        ordinary_names = {
            str(item.get("prizeLevel", "")).strip()
            for item in grades
            if isinstance(item, Mapping)
            and "追加" not in str(item.get("prizeLevel", ""))
        }
        if "八等奖" in ordinary_names or "九等奖" in ordinary_names:
            raise ValueError(
                "检测到旧版九档大乐透奖级；当前七档结算器拒绝跨规则混算，"
                "uniform_abstain：需先完成按规则版本的标准化结算"
            )
        for grade in grades:
            if not isinstance(grade, Mapping):
                raise ValueError("官方大乐透奖级项非法")
            name = str(grade.get("prizeLevel", "")).strip()
            amount = str(grade.get("stakeAmountFormat", "")).replace(",", "")
            if "追加" in name or name not in set(PRIZE_RULES.values()):
                continue
            # 官方在无人中奖的浮动奖级以 -1 / --- 标记；保留未知，且仅在
            # 审计票实际命中时 fail-closed，绝不反推金额。
            if amount in {"-1", ""}:
                prizes[name] = None
            elif amount.isdigit() and int(amount) >= 0:
                prizes[name] = int(amount)
            else:
                raise ValueError("官方普通奖级金额格式非法")
        # 早期六奖级不要求七等奖；至少普通一至六奖必须可逐票结算。
        required = {"一等奖", "二等奖", "三等奖", "四等奖", "五等奖", "六等奖"}
        if not required.issubset(prizes):
            raise ValueError("官方非追加奖级不完整，uniform_abstain：拒绝推算奖金")
        out.append(
            DLTDraw(
                issue, str(raw.get("lotteryDrawTime", ""))[:10], front, back, prizes
            )
        )
    return sorted(out, key=lambda x: int(x.issue))


def _top_numbers(
    history: Sequence[DLTDraw], zone: str, limit: int, upper: int
) -> tuple[int, ...]:
    counts = [0] * (upper + 1)
    for record in history:
        for number in getattr(record, zone):
            counts[number] += 1
    return tuple(sorted(range(1, upper + 1), key=lambda n: (-counts[n], n))[:limit])


def candidate_pool(
    history: Sequence[DLTDraw],
) -> tuple[tuple[int, ...], tuple[int, ...], tuple[Ticket, ...]]:
    """基于严格前序等权频率生成 Top8/Top3 与完整 168 注池。"""
    if not history:
        raise ValueError("候选需要至少一期前序历史")
    front = _top_numbers(history, "front", 8, FRONT_SIZE)
    back = _top_numbers(history, "back", 3, BACK_SIZE)
    tickets = tuple(
        (f, b)
        for f in itertools.combinations(front, 5)
        for b in itertools.combinations(back, 2)
    )
    assert len(tickets) == FULL_TICKET_COUNT
    return front, back, tickets


def build_35_ticket_cover(
    front: Sequence[int], back: Sequence[int]
) -> tuple[Ticket, ...]:
    """从完整池按新增联合覆盖、频率分数、字典序确定性选出 35 注。"""
    if len(front) != 8 or len(set(front)) != 8 or len(back) != 3 or len(set(back)) != 3:
        raise ValueError("覆盖构造固定需要前区 Top8 与后区 Top3")
    # 保留 Top 列表顺序：越靠前即前序频率越高；组合内再排序，保证票面规范化。
    front_rank = {number: len(front) - index for index, number in enumerate(front)}
    back_rank = {number: len(back) - index for index, number in enumerate(back)}
    full = tuple(
        (tuple(sorted(f)), tuple(sorted(b)))
        for f in itertools.combinations(front, 5)
        for b in itertools.combinations(back, 2)
    )
    selected: list[Ticket] = []
    # 目标原子为：前区入选号码、后区入选号码和前后区号码对；先最大化尚未覆盖原子。
    covered: set[tuple[str, int, int]] = set()
    remaining = set(full)
    while len(selected) < FORMAL_TICKET_COUNT:
        best: Ticket | None = None
        best_key: tuple[int, int, tuple[tuple[int, ...], tuple[int, ...]]] | None = None
        for ticket in sorted(remaining):
            f, b = ticket
            atoms = {("f", n, 0) for n in f} | {("b", n, 0) for n in b}
            atoms |= {("j", x, y) for x in f for y in b}
            # 固定分数偏向低覆盖号码，随后字典序；不读取任何结果。
            novelty = len(atoms - covered)
            score = sum(front_rank[n] for n in f) + sum(back_rank[n] for n in b)
            key = (novelty, score, tuple(tuple(-n for n in part) for part in ticket))
            if best_key is None or key > best_key:
                best_key, best = key, ticket
        assert best is not None
        selected.append(best)
        remaining.remove(best)
        f, b = best
        covered |= {("f", n, 0) for n in f} | {("b", n, 0) for n in b}
        covered |= {("j", x, y) for x in f for y in b}
    return tuple(selected)


def classify_prize(
    front_hits: int,
    back_hits: int,
    available_levels: int | Mapping[str, int | None] = 7,
) -> str | None:
    """按普通单式大乐透规则映射；不可用的历史奖级直接不追加。"""
    grade = PRIZE_RULES.get((front_hits, back_hits))
    if grade is None:
        return None
    if isinstance(available_levels, int):
        rank = {
            "一等奖": 1,
            "二等奖": 2,
            "三等奖": 3,
            "四等奖": 4,
            "五等奖": 5,
            "六等奖": 6,
            "七等奖": 7,
        }
        return grade if rank[grade] <= available_levels else None
    return grade if grade in available_levels else None


def settle_tickets(tickets: Sequence[Ticket], draw: DLTDraw) -> Settlement:
    awards: dict[str, int] = {}
    returned = 0
    front_draw, back_draw = set(draw.front), set(draw.back)
    for front, back in tickets:
        prize = classify_prize(
            len(set(front) & front_draw), len(set(back) & back_draw), draw.prizes
        )
        if prize is not None:
            amount = draw.prizes[prize]
            if amount is None:
                raise ValueError("命中官方金额未知奖级，uniform_abstain：拒绝推算奖金")
            awards[prize] = awards.get(prize, 0) + 1
            returned += amount
    return Settlement(len(tickets), awards, returned, len(tickets) * UNIT_COST)


def uniform_random_tickets(
    rng: random.Random, count: int = FORMAL_TICKET_COUNT
) -> tuple[Ticket, ...]:
    """固定随机源的每期独立均匀单式票基线。"""
    return tuple(
        (
            tuple(sorted(rng.sample(range(1, 36), 5))),
            tuple(sorted(rng.sample(range(1, 13), 2))),
        )
        for _ in range(count)
    )


def _metrics(periods: Sequence[Mapping[str, object]]) -> dict[str, object]:
    cost = sum(int(x["costYuan"]) for x in periods)
    returned = sum(int(x["returnYuan"]) for x in periods)
    cumulative = 0
    peak = 0
    max_drawdown = 0
    current_no_prize = longest_no_prize = 0
    awards: dict[str, int] = {}
    pool_front_hits: list[int] = []
    pool_back_hits: list[int] = []
    for row in periods:
        cumulative += int(row["returnYuan"]) - int(row["costYuan"])
        peak = max(peak, cumulative)
        max_drawdown = max(max_drawdown, peak - cumulative)
        if int(row["returnYuan"]) == 0:
            current_no_prize += 1
            longest_no_prize = max(longest_no_prize, current_no_prize)
        else:
            current_no_prize = 0
        for grade, count in dict(row["awards"]).items():
            awards[grade] = awards.get(grade, 0) + int(count)
        pool_front_hits.append(int(row["poolFrontHits"]))
        pool_back_hits.append(int(row["poolBackHits"]))
    return {
        "periods": len(periods),
        "costYuan": cost,
        "returnYuan": returned,
        "roi": (returned - cost) / cost if cost else 0.0,
        "maxDrawdownYuan": max_drawdown,
        "longestNoPrizePeriods": longest_no_prize,
        "ticketAwards": awards,
        "candidatePoolHit": {
            "meanFront": mean(pool_front_hits) if pool_front_hits else 0.0,
            "meanBack": mean(pool_back_hits) if pool_back_hits else 0.0,
        },
    }


def _bootstrap_delta(
    candidate: Sequence[int], baseline: Sequence[int], config: AuditConfig
) -> dict[str, object]:
    diffs = [a - b for a, b in zip(candidate, baseline)]
    if not diffs:
        return {
            "blockLength": config.bootstrap_block,
            "samples": config.bootstrap_samples,
            "meanDeltaYuan": 0.0,
            "ci95": [0.0, 0.0],
            "pCandidateBetter": 0.0,
        }
    blocks = [
        diffs[i : i + config.bootstrap_block]
        for i in range(0, len(diffs), config.bootstrap_block)
    ]
    rng = random.Random(config.baseline_seed + 1)
    values = []
    for _ in range(config.bootstrap_samples):
        sample = [item for _ in blocks for item in rng.choice(blocks)]
        values.append(sum(sample[: len(diffs)]) / len(diffs))
    values.sort()
    return {
        "blockLength": config.bootstrap_block,
        "samples": config.bootstrap_samples,
        "meanDeltaYuan": sum(diffs) / len(diffs),
        "ci95": [
            values[int(0.025 * (len(values) - 1))],
            values[int(0.975 * (len(values) - 1))],
        ],
        "pCandidateBetter": sum(x > 0 for x in values) / len(values),
    }


def run_audit(
    records: Sequence[DLTDraw], config: AuditConfig = AuditConfig()
) -> dict[str, object]:
    """严格 walk-forward：只评估最后 1755 期，第一期仅使用其前 240 期。"""
    config.require_complete(len(records))
    records = list(records)[-config.total_periods :]
    rng = random.Random(config.baseline_seed)
    all_rows: dict[str, list[dict[str, object]]] = {
        "development": [],
        "validation": [],
        "freeze": [],
    }
    boundaries = (
        ("development", config.warmup, config.warmup + config.development),
        (
            "validation",
            config.warmup + config.development,
            config.warmup + config.development + config.validation,
        ),
        (
            "freeze",
            config.warmup + config.development + config.validation,
            config.total_periods,
        ),
    )
    maximum_consumed = config.warmup - 1
    for name, start, stop in boundaries:
        for target in range(start, stop):
            prior = records[:target]
            front, back, _ = candidate_pool(prior)
            tickets = build_35_ticket_cover(front, back)
            settled = settle_tickets(tickets, records[target])
            base = settle_tickets(uniform_random_tickets(rng), records[target])
            row = {
                "issue": records[target].issue,
                "poolFrontHits": len(set(front) & set(records[target].front)),
                "poolBackHits": len(set(back) & set(records[target].back)),
                "costYuan": settled.cost_yuan,
                "returnYuan": settled.return_yuan,
                "awards": dict(settled.awards),
                "baselineReturnYuan": base.return_yuan,
                "baselineAwards": dict(base.awards),
            }
            all_rows[name].append(row)
            maximum_consumed = max(maximum_consumed, target)
    segments = {
        name: {
            "candidate": _metrics(rows),
            "baseline": _metrics(
                [
                    {
                        **row,
                        "returnYuan": row["baselineReturnYuan"],
                        "awards": row["baselineAwards"],
                    }
                    for row in rows
                ]
            ),
            "bootstrap20": _bootstrap_delta(
                [int(r["returnYuan"]) for r in rows],
                [int(r["baselineReturnYuan"]) for r in rows],
                config,
            ),
        }
        for name, rows in all_rows.items()
    }
    validation_bootstrap = segments["validation"]["bootstrap20"]
    validation_candidate = segments["validation"]["candidate"]
    validation_baseline = segments["validation"]["baseline"]
    passed = bool(
        validation_candidate["roi"] > validation_baseline["roi"]
        and validation_bootstrap["ci95"][0] > 0
    )
    report: dict[str, object] = {
        "schemaVersion": 1,
        "lottery": "dlt",
        "protocol": {
            "warmup": config.warmup,
            "development": config.development,
            "validation": config.validation,
            "freeze": config.freeze,
            "formalCandidate": "top8_top3_cover35",
            "fullCandidate": "top8_top3_expand168",
            "baseline": "fixed_seed_prior_independent_uniform_35",
            "baselineSeed": config.baseline_seed,
            "additional": False,
        },
        "candidatePool": {
            "frontTop": 8,
            "backTop": 3,
            "fullTicketCount": FULL_TICKET_COUNT,
            "fullCostYuan": FULL_TICKET_COUNT * UNIT_COST,
            "formalTicketCount": FORMAL_TICKET_COUNT,
            "formalCostYuan": FORMAL_TICKET_COUNT * UNIT_COST,
        },
        "integrity": {
            "futureCandidatesGenerated": False,
            "maximumConsumedIndex": maximum_consumed,
            "frozenRowsAccessedForGate": 0,
        },
        "segments": segments,
        "freezeGate": {
            "source": "validation_only",
            "rule": "validation ROI > fixed-seed baseline ROI and 20-period block-bootstrap delta CI95 lower > 0",
            "status": "pass" if passed else "fail",
            "formalOutput": (
                "continue_freeze_observation" if passed else "uniform_abstain"
            ),
        },
    }
    payload = json.dumps(
        report, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )
    report["reportSha256"] = hashlib.sha256(payload.encode()).hexdigest()
    return report


def load_and_run(
    history_path: str | Path,
    output_path: str | Path,
    config: AuditConfig = AuditConfig(),
) -> dict[str, object]:
    """从官方本地快照生成可复现 JSON 报告。"""
    raw = json.loads(Path(history_path).read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise ValueError("官方历史必须为 JSON 数组")
    report = run_audit(parse_official_history(raw), config)
    destination = Path(output_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return report
