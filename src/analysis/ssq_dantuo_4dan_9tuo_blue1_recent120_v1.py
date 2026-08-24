# -*- coding: utf-8 -*-
"""双色球4胆9拖1蓝 recent120 单一影子研究挑战者。"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence

from src.analysis.ssq_dantuo_4dan_9tuo_blue1_v1 import (
    generate_candidate as generate_baseline_candidate,
)
from src.analysis.ssq_dantuo_4dan_9tuo_blue1_v1 import (
    official_history_sha256,
)
from src.analysis.ssq_history import SSQDraw

CHALLENGER_ID = "PYTHON_SSQ_DANTUO_4DAN_9TUO_BLUE1_RECENT120_V1"
STATUS = "SHADOW_RESEARCH"
FORMAL_RECOMMENDATION_STATUS = "uniform_abstain"
WINDOW_PERIODS = 120
BET_COUNT = 36
COST_YUAN = 72


def _integer(value: object, label: str) -> int:
    if isinstance(value, bool):
        raise ValueError(f"{label}必须是整数")
    try:
        return int(str(value))
    except (TypeError, ValueError) as error:
        raise ValueError(f"{label}必须是整数") from error


def validate_history(
    draws: Sequence[SSQDraw], *, minimum_periods: int = WINDOW_PERIODS
) -> tuple[SSQDraw, ...]:
    """严格校验并按数字期号升序返回历史，不读取任何外部状态。

    示例：``validate_history(draws, minimum_periods=120)``。
    """

    if isinstance(draws, (str, bytes)) or not isinstance(draws, Sequence):
        raise ValueError("双色球历史必须是开奖序列")
    if len(draws) < minimum_periods:
        raise ValueError(f"recent120挑战者至少需要{minimum_periods}期严格前序历史")
    validated: list[SSQDraw] = []
    for index, draw in enumerate(draws, start=1):
        if not isinstance(draw, SSQDraw):
            raise ValueError(f"双色球历史第{index}项类型非法")
        if not draw.issue or not draw.issue.isdigit():
            raise ValueError(f"双色球历史第{index}项期号必须为数字")
        if not isinstance(draw.draw_date, str) or not draw.draw_date.strip():
            raise ValueError(f"双色球历史第{index}项开奖日期不能为空")
        if len(draw.red) != 6 or len(set(draw.red)) != 6:
            raise ValueError(f"双色球历史第{index}项必须包含6个唯一红球")
        if any(
            isinstance(ball, bool) or not isinstance(ball, int) or not 1 <= ball <= 33
            for ball in draw.red
        ):
            raise ValueError(f"双色球历史第{index}项红球必须位于1至33")
        if (
            isinstance(draw.blue, bool)
            or not isinstance(draw.blue, int)
            or not 1 <= draw.blue <= 16
        ):
            raise ValueError(f"双色球历史第{index}项蓝球必须位于1至16")
        validated.append(draw)
    ordered = tuple(sorted(validated, key=lambda draw: int(draw.issue)))
    if len({draw.issue for draw in ordered}) != len(ordered):
        raise ValueError("双色球历史包含重复期号")
    return ordered


def rank_recent120_reds(draws: Sequence[SSQDraw]) -> tuple[int, ...]:
    """按最后120期红球等权频率降序、球号升序返回完整排名。

    示例：``rank_recent120_reds(draws)[:4]`` 返回固定4胆码。
    """

    ordered = validate_history(draws)
    counts = Counter(ball for draw in ordered[-WINDOW_PERIODS:] for ball in draw.red)
    ranking = tuple(sorted(range(1, 34), key=lambda ball: (-counts[ball], ball)))
    if len(ranking) != 33 or set(ranking) != set(range(1, 34)):
        raise ValueError("recent120红球排名结构非法")
    return ranking


def _baseline_blue(
    baseline_candidate: Mapping[str, object], expected_basis_issue: str
) -> int:
    try:
        basis_issue = str(baseline_candidate["basisIssue"])
        raw_blue = baseline_candidate["blue"]
    except KeyError as error:
        raise ValueError(f"当前基线候选缺少字段：{error.args[0]}") from error
    if basis_issue != expected_basis_issue:
        raise ValueError("当前基线候选basisIssue与严格前序历史不一致")
    if not isinstance(raw_blue, Sequence) or isinstance(raw_blue, (str, bytes)):
        raise ValueError("当前基线候选蓝球结构非法")
    if len(raw_blue) != 1:
        raise ValueError("当前基线候选必须恰好提供1个蓝球")
    blue = _integer(raw_blue[0], "当前基线候选蓝球")
    if not 1 <= blue <= 16:
        raise ValueError("当前基线候选蓝球必须位于1至16")
    return blue


def validate_recent120_candidate(candidate: Mapping[str, object]) -> None:
    """校验挑战者固定ID、研究状态与4胆9拖1蓝输出合同。

    示例：``validate_recent120_candidate(candidate)`` 在非法时失败关闭。
    """

    if candidate.get("candidateId") != CHALLENGER_ID:
        raise ValueError("recent120挑战者ID非法")
    if candidate.get("status") != STATUS:
        raise ValueError("recent120挑战者状态必须为SHADOW_RESEARCH")
    if candidate.get("formalRecommendationStatus") != FORMAL_RECOMMENDATION_STATUS:
        raise ValueError("recent120挑战者初始建议必须为uniform_abstain")
    try:
        raw_dan = candidate["redDan"]
        raw_tuo = candidate["redTuo"]
        raw_blue = candidate["blue"]
        bet_count = _integer(candidate["betCount"], "注数")
        cost_yuan = _integer(candidate["costYuan"], "固定成本")
    except KeyError as error:
        raise ValueError(f"recent120挑战者缺少字段：{error.args[0]}") from error
    if not isinstance(raw_dan, Sequence) or isinstance(raw_dan, (str, bytes)):
        raise ValueError("recent120胆码结构非法")
    if not isinstance(raw_tuo, Sequence) or isinstance(raw_tuo, (str, bytes)):
        raise ValueError("recent120拖码结构非法")
    if not isinstance(raw_blue, Sequence) or isinstance(raw_blue, (str, bytes)):
        raise ValueError("recent120蓝球结构非法")
    red_dan = tuple(_integer(ball, "胆码") for ball in raw_dan)
    red_tuo = tuple(_integer(ball, "拖码") for ball in raw_tuo)
    blue = tuple(_integer(ball, "蓝球") for ball in raw_blue)
    if len(red_dan) != 4 or len(set(red_dan)) != 4:
        raise ValueError("recent120必须包含4个唯一胆码")
    if len(red_tuo) != 9 or len(set(red_tuo)) != 9:
        raise ValueError("recent120必须包含9个唯一拖码")
    if set(red_dan) & set(red_tuo):
        raise ValueError("recent120胆码与拖码不得重叠")
    if any(ball < 1 or ball > 33 for ball in red_dan + red_tuo):
        raise ValueError("recent120红球必须位于1至33")
    if len(blue) != 1 or not 1 <= blue[0] <= 16:
        raise ValueError("recent120必须包含1个合法蓝球")
    if bet_count != BET_COUNT or cost_yuan != COST_YUAN:
        raise ValueError("recent120固定合同必须为36张、72元")


def build_recent120_candidate(
    draws: Sequence[SSQDraw], baseline_candidate: Mapping[str, object]
) -> dict[str, object]:
    """使用严格前序历史与同前缀基线蓝球构造唯一挑战者。

    示例：``build_recent120_candidate(prefix, baseline_candidate)``。
    """

    ordered = validate_history(draws)
    ranking = rank_recent120_reds(ordered)
    blue = _baseline_blue(baseline_candidate, ordered[-1].issue)
    candidate: dict[str, object] = {
        "candidateId": CHALLENGER_ID,
        "basisIssue": ordered[-1].issue,
        "historyHash": official_history_sha256(ordered),
        "status": STATUS,
        "formalRecommendationStatus": FORMAL_RECOMMENDATION_STATUS,
        "redDan": [f"{ball:02d}" for ball in ranking[:4]],
        "redTuo": [f"{ball:02d}" for ball in ranking[4:13]],
        "blue": [f"{blue:02d}"],
        "betCount": BET_COUNT,
        "costYuan": COST_YUAN,
        "methodology": (
            "红球仅使用目标期前最近120期，等权频率降序、球号升序打破平局；"
            "前4为胆、后9为拖。蓝球原样复用当前全历史频率基线候选生成器"
            "在同一严格前序历史上产生的唯一蓝球。"
        ),
        "disclaimer": (
            "仅供单一预注册SHADOW_RESEARCH覆盖研究，不承诺提高命中率，"
            "不得据结果扫描窗口、权重或特征。"
        ),
    }
    validate_recent120_candidate(candidate)
    return candidate


def generate_recent120_candidate(draws: Sequence[SSQDraw]) -> dict[str, object]:
    """调用当前基线生成器复用蓝球，并返回独立纯函数挑战者结果。

    示例：``generate_recent120_candidate(prefix)`` 不写文件、不修改状态。
    """

    ordered = validate_history(draws)
    baseline_candidate = generate_baseline_candidate(list(ordered))
    return build_recent120_candidate(ordered, baseline_candidate)


__all__ = [
    "BET_COUNT",
    "CHALLENGER_ID",
    "COST_YUAN",
    "FORMAL_RECOMMENDATION_STATUS",
    "STATUS",
    "WINDOW_PERIODS",
    "build_recent120_candidate",
    "generate_recent120_candidate",
    "rank_recent120_reds",
    "validate_history",
    "validate_recent120_candidate",
]
