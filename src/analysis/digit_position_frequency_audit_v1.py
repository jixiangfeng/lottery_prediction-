"""数字型玩法的位置频率严格前序纯命中审计。"""
from __future__ import annotations

import itertools
import random
from collections.abc import Sequence
from typing import Any

WARMUP = 240
BLOCK = 500


def position_frequency_lines(history: Sequence[tuple[int, ...]], width: int, line_count: int) -> list[tuple[int, ...]]:
    if not history or any(len(draw) != width for draw in history):
        raise ValueError("历史为空或号码宽度非法")
    counts = [[0] * 10 for _ in range(width)]
    for draw in history:
        for position, digit in enumerate(draw):
            if not 0 <= digit <= 9:
                raise ValueError("数字超出0—9范围")
            counts[position][digit] += 1
    top = [sorted(range(10), key=lambda digit: (-row[digit], digit))[:3] for row in counts]
    ranked = sorted(
        itertools.product(*top),
        key=lambda candidate: (-sum(counts[p][digit] for p, digit in enumerate(candidate)), candidate),
    )
    return list(ranked[:line_count])


def two_by_two_by_two_plus2_lines(history: Sequence[tuple[int, ...]]) -> list[tuple[int, ...]]:
    """三位玩法：每位Top2的8张核心，加Top3池中2张非核心边界票。"""

    if not history or any(len(draw) != 3 for draw in history):
        raise ValueError("2+2+2仅支持三位完整历史")
    counts = [[0] * 10 for _ in range(3)]
    for draw in history:
        for position, digit in enumerate(draw):
            if not 0 <= digit <= 9:
                raise ValueError("数字超出0—9范围")
            counts[position][digit] += 1
    ranked_digits = [
        sorted(range(10), key=lambda digit: (-row[digit], digit)) for row in counts
    ]
    core = list(itertools.product(*(digits[:2] for digits in ranked_digits)))
    all_top3 = sorted(
        itertools.product(*(digits[:3] for digits in ranked_digits)),
        key=lambda candidate: (-sum(counts[p][digit] for p, digit in enumerate(candidate)), candidate),
    )
    boundary = [candidate for candidate in all_top3 if candidate not in set(core)][:2]
    tickets = core + boundary
    if len(tickets) != 10 or len(set(tickets)) != 10:
        raise AssertionError("2+2+2+2必须生成10张不同直选")
    return tickets


def two_by_two_by_two_plus3_lines(history: Sequence[tuple[int, ...]]) -> list[tuple[int, ...]]:
    """三位玩法：每位Top2的8张核心，加Top3池中3张非核心边界票。"""

    if not history or any(len(draw) != 3 for draw in history):
        raise ValueError("2+2+2仅支持三位完整历史")
    counts = [[0] * 10 for _ in range(3)]
    for draw in history:
        for position, digit in enumerate(draw):
            if not 0 <= digit <= 9:
                raise ValueError("数字超出0—9范围")
            counts[position][digit] += 1
    ranked_digits = [
        sorted(range(10), key=lambda digit: (-row[digit], digit)) for row in counts
    ]
    core = list(itertools.product(*(digits[:2] for digits in ranked_digits)))
    all_top3 = sorted(
        itertools.product(*(digits[:3] for digits in ranked_digits)),
        key=lambda candidate: (-sum(counts[p][digit] for p, digit in enumerate(candidate)), candidate),
    )
    boundary = [candidate for candidate in all_top3 if candidate not in set(core)][:3]
    tickets = core + boundary
    if len(tickets) != 11 or len(set(tickets)) != 11:
        raise AssertionError("2+2+2+3必须生成11张不同直选")
    return tickets


def _random_lines(rng: random.Random, width: int, line_count: int) -> list[tuple[int, ...]]:
    lines: set[tuple[int, ...]] = set()
    while len(lines) < line_count:
        lines.add(tuple(rng.randrange(10) for _ in range(width)))
    return sorted(lines)


def _outcome(lines: Sequence[tuple[int, ...]], actual: tuple[int, ...]) -> dict[str, int]:
    exact = sum(ticket == actual for ticket in lines)
    max_position_hits = max(sum(a == b for a, b in zip(ticket, actual)) for ticket in lines)
    return {"exact": int(exact > 0), "exactTickets": exact, "maxPositionHits": max_position_hits}


def _bootstrap(differences: Sequence[int], seed: int, samples: int = 5000) -> dict[str, Any]:
    if len(differences) != BLOCK:
        raise ValueError("Bootstrap只接受固定500期冻结段")
    blocks = [list(differences[index:index + 20]) for index in range(0, BLOCK, 20)]
    rng = random.Random(seed)
    simulated = sorted(sum(sum(rng.choice(blocks)) for _ in range(len(blocks))) / BLOCK for _ in range(samples))
    return {"blockLength": 20, "samples": samples, "meanDelta": sum(differences) / BLOCK,
            "ci95": [simulated[int(samples * 0.025)], simulated[int(samples * 0.975) - 1]]}


def audit_position_frequency(draws: Sequence[tuple[int, ...]], width: int, line_count: int, seed: int = 260821) -> dict[str, Any]:
    if len(draws) < WARMUP + BLOCK * 3:
        raise ValueError("严格审计至少需要1740期完整官方历史")
    if any(len(draw) != width or any(not 0 <= digit <= 9 for digit in draw) for draw in draws):
        raise ValueError("官方数字历史格式非法")
    rows: list[dict[str, Any]] = []
    rng = random.Random(seed)
    for index in range(WARMUP, WARMUP + BLOCK * 3):
        actual = draws[index]
        candidate = _outcome(position_frequency_lines(draws[:index], width, line_count), actual)
        baseline = _outcome(_random_lines(rng, width, line_count), actual)
        rows.append({"candidate": candidate, "uniform": baseline})
    segments = {"development": rows[:BLOCK], "validation": rows[BLOCK:2 * BLOCK], "freeze": rows[2 * BLOCK:]}
    def summary(segment: Sequence[dict[str, Any]], key: str) -> dict[str, float | int]:
        return {"periods": len(segment), "exactHitPeriods": sum(row[key]["exact"] for row in segment),
                "exactTickets": sum(row[key]["exactTickets"] for row in segment),
                "meanMaxPositionHits": sum(row[key]["maxPositionHits"] for row in segment) / len(segment)}
    report: dict[str, Any] = {"protocol": {"warmup": WARMUP, "development": BLOCK, "validation": BLOCK, "freeze": BLOCK,
                                            "baseline": f"uniform_{line_count}_distinct_straight"}, "segments": {}}
    for name, segment in segments.items():
        report["segments"][name] = {"candidate": summary(segment, "candidate"), "uniform": summary(segment, "uniform")}
    delta = [row["candidate"]["exact"] - row["uniform"]["exact"] for row in segments["freeze"]]
    bootstrap = _bootstrap(delta, seed + 1)
    report["freezeBootstrap"] = bootstrap
    report["formalRecommendationStatus"] = "coverage_research_only" if bootstrap["ci95"][0] > 0 else "uniform_abstain"
    return report
