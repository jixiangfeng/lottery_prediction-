# -*- coding: utf-8 -*-
"""双色球 4 胆 9 拖 1 蓝严格前序、同成本逐票覆盖审计 v1。"""

from __future__ import annotations

import hashlib
import random
from itertools import combinations
from typing import Mapping, Sequence, cast

from src.analysis.ssq_dantuo_4dan_9tuo_blue1_v1 import generate_candidate
from src.analysis.ssq_history import SSQDraw

WARMUP_PERIODS = 120
TICKETS_PER_ISSUE = 36
COST_YUAN_PER_ISSUE = 72
BASELINE_SALT = "lottery_prediction:ssq:dantuo-4dan-9tuo-blue1:audit-v1:baseline"

Ticket = tuple[tuple[int, ...], int]


def _integer(value: object, label: str) -> int:
    if isinstance(value, bool):
        raise ValueError(f"{label}必须是整数")
    try:
        number = int(str(value))
    except (TypeError, ValueError) as error:
        raise ValueError(f"{label}必须是整数") from error
    return number


def _number_sequence(value: object, label: str) -> tuple[int, ...]:
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes)):
        raise ValueError(f"{label}必须是号码序列")
    return tuple(_integer(number, label) for number in value)


def _normalized_plan(
    red_dan: Sequence[int], red_tuo: Sequence[int], blue: int
) -> tuple[tuple[int, ...], tuple[int, ...], int]:
    normalized_dan = tuple(sorted(red_dan))
    normalized_tuo = tuple(sorted(red_tuo))
    if len(normalized_dan) != 4 or len(set(normalized_dan)) != 4:
        raise ValueError("胆码必须是4个唯一红球")
    if len(normalized_tuo) != 9 or len(set(normalized_tuo)) != 9:
        raise ValueError("拖码必须是9个唯一红球")
    if set(normalized_dan) & set(normalized_tuo):
        raise ValueError("胆码与拖码不得重叠")
    if any(number < 1 or number > 33 for number in normalized_dan + normalized_tuo):
        raise ValueError("红球号码必须位于1至33")
    if blue < 1 or blue > 16:
        raise ValueError("蓝球号码必须位于1至16")
    return normalized_dan, normalized_tuo, blue


def expand_dantuo_tickets(
    red_dan: Sequence[int], red_tuo: Sequence[int], blue: int
) -> tuple[Ticket, ...]:
    """展开固定 4 胆、从 9 拖中取 2 个、固定 1 蓝的 36 张票。

    示例：``expand_dantuo_tickets((1, 2, 3, 4), range(5, 14), 7)``。
    """

    normalized_dan, normalized_tuo, normalized_blue = _normalized_plan(
        red_dan, red_tuo, blue
    )
    tickets = tuple(
        (tuple(sorted(normalized_dan + selected_tuo)), normalized_blue)
        for selected_tuo in combinations(normalized_tuo, 2)
    )
    if len(tickets) != TICKETS_PER_ISSUE or len(set(tickets)) != TICKETS_PER_ISSUE:
        raise ValueError("胆拖展开未生成36张唯一合法票")
    if any(
        len(red) != 6 or len(set(red)) != 6 or not set(normalized_dan).issubset(red)
        for red, _ in tickets
    ):
        raise ValueError("胆拖展开票结构非法")
    return tickets


def _ticket_documents(tickets: Sequence[Ticket]) -> list[dict[str, object]]:
    return [{"red": list(red), "blue": blue} for red, blue in tickets]


def build_equal_cost_baseline(target_issue: str) -> dict[str, object]:
    """按固定盐与目标期号派生确定性同成本随机基线。

    示例：``build_equal_cost_baseline("2026121")`` 对同一期始终返回同一方案。
    """

    normalized_issue = str(target_issue).strip()
    if not normalized_issue:
        raise ValueError("目标期号不能为空")
    seed_input = f"{BASELINE_SALT}|{normalized_issue}"
    seed_sha256 = hashlib.sha256(seed_input.encode("utf-8")).hexdigest()
    generator = random.Random(int(seed_sha256, 16))
    red_pool = sorted(generator.sample(range(1, 34), 13))
    red_dan = tuple(red_pool[:4])
    red_tuo = tuple(red_pool[4:])
    blue = generator.randint(1, 16)
    tickets = expand_dantuo_tickets(red_dan, red_tuo, blue)
    return {
        "targetIssue": normalized_issue,
        "salt": BASELINE_SALT,
        "seedSha256": seed_sha256,
        "seedProtocol": {
            "algorithm": "SHA-256",
            "seedInput": "UTF-8(fixedSalt + '|' + targetIssue)",
            "prng": "Python random.Random(MT19937)",
            "selection": (
                "从1..33均匀无放回抽取13红并排序，前4为胆、后9为拖；"
                "随后从1..16均匀抽取1蓝；不按开奖结果重试或优化"
            ),
        },
        "redDan": list(red_dan),
        "redTuo": list(red_tuo),
        "blue": blue,
        "ticketsPerIssue": TICKETS_PER_ISSUE,
        "costYuan": COST_YUAN_PER_ISSUE,
        "expandedTickets": _ticket_documents(tickets),
    }


def _candidate_plan(
    candidate: Mapping[str, object], expected_basis_issue: str
) -> dict[str, object]:
    try:
        red_dan = _number_sequence(candidate["redDan"], "胆码")
        red_tuo = _number_sequence(candidate["redTuo"], "拖码")
        blue_values = _number_sequence(candidate["blue"], "蓝球")
        basis_issue = str(candidate["basisIssue"])
        bet_count = _integer(candidate["betCount"], "注数")
        cost_yuan = _integer(candidate["costYuan"], "成本")
    except KeyError as error:
        raise ValueError(f"候选结构非法：缺少{error.args[0]}") from error
    if basis_issue != expected_basis_issue:
        raise ValueError("候选结构非法：basisIssue不是目标期严格前序末期")
    if len(blue_values) != 1:
        raise ValueError("候选结构非法：必须固定1个蓝球")
    if bet_count != TICKETS_PER_ISSUE or cost_yuan != COST_YUAN_PER_ISSUE:
        raise ValueError("候选结构非法：必须声明36注与72元固定成本")
    try:
        tickets = expand_dantuo_tickets(red_dan, red_tuo, blue_values[0])
    except ValueError as error:
        raise ValueError(f"候选结构非法：{error}") from error
    return {
        "basisIssue": basis_issue,
        "redDan": list(sorted(red_dan)),
        "redTuo": list(sorted(red_tuo)),
        "blue": blue_values[0],
        "tickets": tickets,
    }


def _plan_values(
    plan: Mapping[str, object],
) -> tuple[tuple[int, ...], tuple[int, ...], int]:
    try:
        red_dan = _number_sequence(plan["redDan"], "胆码")
        red_tuo = _number_sequence(plan["redTuo"], "拖码")
        blue_value = plan["blue"]
    except KeyError as error:
        raise ValueError(f"方案结构非法：缺少{error.args[0]}") from error
    if isinstance(blue_value, Sequence) and not isinstance(blue_value, (str, bytes)):
        blue_values = _number_sequence(blue_value, "蓝球")
        if len(blue_values) != 1:
            raise ValueError("方案结构非法：必须固定1个蓝球")
        blue = blue_values[0]
    else:
        blue = _integer(blue_value, "蓝球")
    return _normalized_plan(red_dan, red_tuo, blue)


def audit_plan_against_draw(
    plan: Mapping[str, object], winning_red: Sequence[int], winning_blue: int
) -> dict[str, object]:
    """计算一个方案相对单期开奖的逐票覆盖事件，不执行奖金结算。

    示例：``audit_plan_against_draw(plan, draw.red, draw.blue)``。
    """

    red_dan, red_tuo, blue = _plan_values(plan)
    tickets = expand_dantuo_tickets(red_dan, red_tuo, blue)
    winning_red_set = set(winning_red)
    if len(winning_red) != 6 or len(winning_red_set) != 6:
        raise ValueError("目标期开奖必须包含6个唯一红球")
    ticket_hits = [len(set(ticket_red) & winning_red_set) for ticket_red, _ in tickets]
    red_pool_hits = len((set(red_dan) | set(red_tuo)) & winning_red_set)
    return {
        "ticketsPerIssue": len(tickets),
        "costYuan": COST_YUAN_PER_ISSUE,
        "uniqueTickets": len(set(tickets)),
        "maxTicketRedHits": max(ticket_hits),
        "anyTicketRedAtLeast3": any(hits >= 3 for hits in ticket_hits),
        "anyTicketRedAtLeast4": any(hits >= 4 for hits in ticket_hits),
        "anyTicketRedAtLeast5": any(hits >= 5 for hits in ticket_hits),
        "anyTicketRedAtLeast6": any(hits >= 6 for hits in ticket_hits),
        "blueHit": blue == winning_blue,
        "redPoolHits": red_pool_hits,
    }


def _rate(count: int, total: int) -> float:
    return round(count / total, 6) if total else 0.0


def _summary(rows: Sequence[Mapping[str, object]]) -> dict[str, object]:
    issue_count = len(rows)
    max_hits = [cast(int, row["maxTicketRedHits"]) for row in rows]
    pool_hits = [cast(int, row["redPoolHits"]) for row in rows]

    def distribution(values: Sequence[int]) -> tuple[dict[str, int], dict[str, float]]:
        counts = {str(hits): values.count(hits) for hits in range(7)}
        rates = {hits: _rate(count, issue_count) for hits, count in counts.items()}
        return counts, rates

    max_counts, max_rates = distribution(max_hits)
    pool_counts, pool_rates = distribution(pool_hits)
    summary: dict[str, object] = {
        "ticketsPerIssue": TICKETS_PER_ISSUE,
        "costYuanPerIssue": COST_YUAN_PER_ISSUE,
        "uniqueTicketsPerIssue": TICKETS_PER_ISSUE,
        "totalCostYuan": issue_count * COST_YUAN_PER_ISSUE,
        "maxTicketRedHitsMean": (
            round(sum(max_hits) / issue_count, 6) if issue_count else 0.0
        ),
        "maxTicketRedHitsCounts": max_counts,
        "maxTicketRedHitsRates": max_rates,
        "redPoolHitsMean": (
            round(sum(pool_hits) / issue_count, 6) if issue_count else 0.0
        ),
        "redPoolHitsCounts": pool_counts,
        "redPoolHitsRates": pool_rates,
    }
    for event in (
        "anyTicketRedAtLeast3",
        "anyTicketRedAtLeast4",
        "anyTicketRedAtLeast5",
        "anyTicketRedAtLeast6",
        "blueHit",
    ):
        count = sum(bool(row[event]) for row in rows)
        summary[event] = {"count": count, "rate": _rate(count, issue_count)}
    return summary


def _segment(
    rows: Sequence[Mapping[str, object]], start: int, end: int
) -> dict[str, object]:
    selected = rows[start:end]
    candidate_rows = [cast(Mapping[str, object], row["candidate"]) for row in selected]
    baseline_rows = [cast(Mapping[str, object], row["baseline"]) for row in selected]
    return {
        "issueCount": len(selected),
        "targetIssues": [row["targetIssue"] for row in selected],
        "candidate": _summary(candidate_rows),
        "baseline": _summary(baseline_rows),
    }


def _validate_draws(draws: Sequence[SSQDraw]) -> list[SSQDraw]:
    if len(draws) < WARMUP_PERIODS + 1:
        raise ValueError("严格前序审计至少需要121期双色球历史")
    try:
        numeric_issues = [int(draw.issue) for draw in draws]
    except ValueError as error:
        raise ValueError("严格前序审计期号必须是数字") from error
    if len(set(numeric_issues)) != len(numeric_issues):
        raise ValueError("严格前序审计历史包含重复期号")
    return sorted(draws, key=lambda draw: (int(draw.issue), draw.draw_date))


def evaluate_dantuo_4dan_9tuo_blue1_audit_v1(
    draws: Sequence[SSQDraw],
) -> dict[str, object]:
    """执行从第 121 条记录开始的严格前序、同成本逐票覆盖审计。

    每个目标期仅向既有 ``generate_candidate`` 传入该期之前的历史。
    """

    ordered = _validate_draws(draws)
    per_issue: list[dict[str, object]] = []
    for target_index in range(WARMUP_PERIODS, len(ordered)):
        target = ordered[target_index]
        history = ordered[:target_index]
        raw_candidate = generate_candidate(history)
        candidate_plan = _candidate_plan(raw_candidate, history[-1].issue)
        baseline_plan = build_equal_cost_baseline(target.issue)
        candidate_metrics = audit_plan_against_draw(
            candidate_plan, target.red, target.blue
        )
        baseline_metrics = audit_plan_against_draw(
            baseline_plan, target.red, target.blue
        )
        per_issue.append(
            {
                "targetIssue": target.issue,
                "targetDate": target.draw_date,
                "candidate": {
                    "basisIssue": candidate_plan["basisIssue"],
                    "redDan": candidate_plan["redDan"],
                    "redTuo": candidate_plan["redTuo"],
                    "blue": candidate_plan["blue"],
                    **candidate_metrics,
                },
                "baseline": {
                    "salt": baseline_plan["salt"],
                    "seedSha256": baseline_plan["seedSha256"],
                    "redDan": baseline_plan["redDan"],
                    "redTuo": baseline_plan["redTuo"],
                    "blue": baseline_plan["blue"],
                    **baseline_metrics,
                },
            }
        )
    development_count = int(len(per_issue) * 0.7)
    return {
        "auditId": "ssq-dantuo-4dan-9tuo-blue1-audit-v1",
        "researchOnly": True,
        "predictionClaim": False,
        "formalRecommendationStatus": "uniform_abstain",
        "financialEvaluationPerformed": False,
        "evidenceBoundary": (
            "本地没有完整、可核验的双色球逐期官方奖级证据；"
            "本审计仅报告规则无关的逐票覆盖事件，未计算奖金、回款、收益率或盈利。"
        ),
        "methodFreeze": {
            "candidate": (
                "每个目标期仅使用按期号与日期升序排列后的严格前序 draws[:i] "
                "调用既有 generate_candidate；结构异常立即失败关闭。"
            ),
            "baseline": (
                "固定盐与目标期号经SHA-256派生种子；单次均匀无放回选13红、"
                "单次均匀选1蓝，不按结果重试或优化。"
            ),
            "split": (
                "全部目标期按期号与日期升序固定切分，前floor(N*0.70)为development，"
                "其余为validation；两段结果均不反调算法。"
            ),
            "developmentResultsUsedToTune": False,
            "validationResultsUsedToTune": False,
            "prospectiveStateCreated": False,
        },
        "baselineProtocol": {
            "salt": BASELINE_SALT,
            "algorithm": "SHA-256",
            "seedInput": "UTF-8(fixedSalt + '|' + targetIssue)",
            "prng": "Python random.Random(MT19937)",
            "redSelection": "1..33均匀无放回选13个并排序，前4为胆、后9为拖",
            "blueSelection": "1..16均匀选1个",
            "ticketsPerIssue": TICKETS_PER_ISSUE,
            "costYuanPerIssue": COST_YUAN_PER_ISSUE,
            "resultBasedRetryOrOptimization": False,
        },
        "metricDefinitions": {
            "maxTicketRedHits": "36张票中任一单票红球命中数的最大值",
            "anyTicketRedAtLeast3To6": "分别表示是否至少一张单票达到对应红球命中阈值",
            "blueHit": "方案固定蓝球是否命中",
            "redPoolHits": (
                "4胆与9拖组成的13红球池覆盖数；不得描述为同一张票的红球命中数"
            ),
        },
        "history": {
            "inputPeriods": len(ordered),
            "warmupPeriods": WARMUP_PERIODS,
            "evaluatedPeriods": len(per_issue),
            "firstTargetIssue": per_issue[0]["targetIssue"],
            "lastTargetIssue": per_issue[-1]["targetIssue"],
            "ordering": "targetIssue numeric ascending, then targetDate ascending",
        },
        "segments": {
            "development": _segment(per_issue, 0, development_count),
            "validation": _segment(per_issue, development_count, len(per_issue)),
            "overall": _segment(per_issue, 0, len(per_issue)),
        },
        "perIssue": per_issue,
    }


__all__ = [
    "BASELINE_SALT",
    "COST_YUAN_PER_ISSUE",
    "TICKETS_PER_ISSUE",
    "WARMUP_PERIODS",
    "audit_plan_against_draw",
    "build_equal_cost_baseline",
    "evaluate_dantuo_4dan_9tuo_blue1_audit_v1",
    "expand_dantuo_tickets",
]
