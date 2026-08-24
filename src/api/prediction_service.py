"""面向 Forecast Java 后端的双色球预测与复盘HTTP服务。"""

from __future__ import annotations

import itertools
import os
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

from src.analysis.digit_group6_audit_v1 import group6_pool_compound
from src.analysis.ssq_dantuo_4dan_9tuo_blue1_v1 import (
    generate_candidate as generate_dantuo_candidate,
)
from src.analysis.ssq_dantuo_4dan_9tuo_blue1_v1 import (
    official_history_sha256,
)
from src.analysis.ssq_ensemble_v1 import FixedEnsembleState
from src.analysis.ssq_history import load_official_history_csv

DEFAULT_HISTORY_PATH = Path("data/ssq/official_history.csv")
GENERATOR_TYPE = "PYTHON_SSQ_FULL_HISTORY_FREQUENCY_TOP8"


class ReviewRequest(BaseModel):
    """由Java传入的开奖前冻结候选与官方开奖结果。"""

    candidate_red: list[str] = Field(alias="candidateRed", min_length=8, max_length=8)
    candidate_blue: list[str] = Field(alias="candidateBlue", min_length=1, max_length=2)
    actual_red: list[str] = Field(alias="actualRed", min_length=6, max_length=6)
    actual_blue: str = Field(alias="actualBlue", min_length=2, max_length=2)


class DigitPredictionRequest(BaseModel):
    """Java已校验官方数字型开奖历史的算法推理请求。"""

    game_code: str = Field(alias="gameCode")
    basis_issue: str = Field(alias="basisIssue", min_length=1, max_length=32)
    draws: list[str] = Field(min_length=1, max_length=100)
    line_count: int = Field(alias="lineCount", ge=1, le=10)


DIGIT_GAME_CONFIG = {"FC3D": (3, 10), "PL3": (3, 10), "PL5": (5, 10)}
GROUP6_GAME_CODES = {"FC3D_G6", "PL3_G6"}


def _validate_numbers(
    values: list[str], minimum: int, maximum: int, label: str
) -> list[int]:
    parsed: list[int] = []
    for value in values:
        if not isinstance(value, str) or not value.isdigit():
            raise ValueError(f"{label}号码格式非法")
        number = int(value)
        if not minimum <= number <= maximum:
            raise ValueError(f"{label}号码超出范围")
        parsed.append(number)
    return parsed


def next_ssq_candidate(history_path: Path | str) -> dict[str, object]:
    """基于严格在线D8状态生成下一期结构化候选。"""

    draws = list(load_official_history_csv(history_path))
    if not draws:
        raise ValueError("缺少官方双色球历史，无法生成候选")
    draws.sort(key=lambda draw: int(draw.issue))
    state = FixedEnsembleState()
    for draw in draws:
        state.score_then_update(draw)
    _, blue_probabilities, _ = state.predict()
    red_counts = [0] * 34
    for draw in draws:
        for ball in draw.red:
            red_counts[ball] += 1
    ranked_red = sorted(range(1, 34), key=lambda ball: (-red_counts[ball], ball))[:8]
    ranked_blue = sorted(
        range(1, 17), key=lambda ball: (-blue_probabilities[ball - 1], ball)
    )[:2]
    return {
        "basisIssue": draws[-1].issue,
        "historyHash": official_history_sha256(draws),
        "generatorType": GENERATOR_TYPE,
        "generatorVersion": "full-history-frequency-top8-v1",
        "red": [f"{ball:02d}" for ball in sorted(ranked_red)],
        "blue": [f"{ball:02d}" for ball in ranked_blue],
        "methodology": "红球使用此前全部官方历史等权频率Top8；蓝球保留严格在线模型Top2。",
        "disclaimer": "历史模型候选，不保证中奖或收益。",
    }


def dantuo_4dan_9tuo_candidate(history_path: Path | str) -> dict[str, object]:
    """从官方历史生成独立的4胆9拖1蓝影子研究候选。"""

    return generate_dantuo_candidate(load_official_history_csv(history_path))


def digit_group6_candidate(request: DigitPredictionRequest) -> dict[str, object]:
    """生成5码复式展开的10组不定位组六研究候选。"""
    if request.game_code not in GROUP6_GAME_CODES or request.line_count != 10:
        raise ValueError("组选六请求玩法或注数不一致")
    history: list[tuple[int, int, int]] = []
    for raw_draw in request.draws:
        values = raw_draw.split()
        if len(values) != 3 or any(
            len(value) != 1 or not value.isdigit() for value in values
        ):
            raise ValueError("Java传入的官方三位历史格式非法")
        history.append((int(values[0]), int(values[1]), int(values[2])))
    pool, groups = group6_pool_compound(history, 5)
    return {
        "basisIssue": request.basis_issue,
        "generatorType": "PYTHON_DIGIT_GROUP6_COMPOUND5",
        "generatorVersion": "group6-unpositioned-compound5-v1",
        "lines": [[str(digit) for digit in group] for group in groups],
        "methodology": (
            "Python不定位组选六：仅使用Java传入的已校验官方历史，"
            "按全历史数字频率Top5展开10组组六；组三与豹子不属于该参考范围。"
        ),
        "disclaimer": "探索性历史模型候选，不保证中奖或收益。",
        "digitPool": [str(digit) for digit in pool],
    }


def digit_position_frequency_candidate(
    request: DigitPredictionRequest,
) -> dict[str, object]:
    """对Java传入的官方数字历史做逐位置频率直选推理。"""

    config = DIGIT_GAME_CONFIG.get(request.game_code)
    if config is None:
        raise ValueError("不支持的数字型彩种")
    width, fixed_lines = config
    if request.line_count != fixed_lines:
        raise ValueError("请求注数与玩法固定规则不一致")
    counts = [[0] * 10 for _ in range(width)]
    for raw_draw in request.draws:
        values = raw_draw.split()
        if len(values) != width or any(
            len(value) != 1 or not value.isdigit() for value in values
        ):
            raise ValueError("Java传入的官方数字历史格式非法")
        for position, value in enumerate(values):
            counts[position][int(value)] += 1
    top_digits = [
        sorted(range(10), key=lambda digit: (-position_counts[digit], digit))[:3]
        for position_counts in counts
    ]
    candidates = sorted(
        itertools.product(*top_digits),
        key=lambda values: (
            -sum(counts[position][value] for position, value in enumerate(values)),
            values,
        ),
    )
    lines = [
        [str(value) for value in candidate] for candidate in candidates[:fixed_lines]
    ]
    return {
        "basisIssue": request.basis_issue,
        "generatorType": "PYTHON_DIGIT_POSITION_FREQUENCY",
        "generatorVersion": "position-frequency-v1",
        "lines": lines,
        "methodology": "Python逐位置频率：只使用Java传入的已校验官方历史，按位置Top3组合总分输出固定直选候选。",
        "disclaimer": "历史模型候选，不保证中奖或收益。",
    }


def review_ssq_candidate(request: ReviewRequest) -> dict[str, object]:
    """对冻结候选做不含奖金推算的命中复盘。"""

    candidate_red = _validate_numbers(request.candidate_red, 1, 33, "候选红球")
    candidate_blue = _validate_numbers(request.candidate_blue, 1, 16, "候选蓝球")
    actual_red = _validate_numbers(request.actual_red, 1, 33, "实际红球")
    actual_blue = _validate_numbers([request.actual_blue], 1, 16, "实际蓝球")[0]
    if len(set(candidate_red)) != 8 or len(set(actual_red)) != 6:
        raise ValueError("红球候选或实际号码存在重复")
    red_hits = len(set(candidate_red).intersection(actual_red))
    blue_hits = int(actual_blue in candidate_blue)
    return {
        "redHits": red_hits,
        "blueHits": blue_hits,
        "narrative": (
            f"冻结D8候选红球命中{red_hits}个，蓝球{'命中' if blue_hits else '未命中'}；"
            "该结果仅用于开奖后研究复盘，不构成收益结论。"
        ),
    }


def create_app(history_path: Path | str = DEFAULT_HISTORY_PATH) -> FastAPI:
    """构造可嵌入测试或独立运行的预测服务。"""

    app = FastAPI(title="Lottery Prediction Bridge", version="1.0.0")

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/v1/ssq/next")
    def next_issue(
        basis_issue: Annotated[str | None, Query(alias="basisIssue")] = None,
    ) -> dict[str, object]:
        try:
            candidate = next_ssq_candidate(history_path)
        except ValueError as error:
            raise HTTPException(status_code=503, detail=str(error)) from error
        if basis_issue is not None and basis_issue != candidate["basisIssue"]:
            raise HTTPException(
                status_code=409,
                detail={
                    "expectedBasisIssue": basis_issue,
                    "actualBasisIssue": candidate["basisIssue"],
                },
            )
        return candidate

    @app.get("/v1/ssq/dantuo-4dan-9tuo")
    def dantuo_4dan_9tuo(
        basis_issue: Annotated[str, Query(alias="basisIssue")],
    ) -> dict[str, object]:
        try:
            candidate = dantuo_4dan_9tuo_candidate(history_path)
        except ValueError as error:
            raise HTTPException(status_code=503, detail=str(error)) from error
        if basis_issue != candidate["basisIssue"]:
            raise HTTPException(
                status_code=409,
                detail={
                    "expectedBasisIssue": basis_issue,
                    "actualBasisIssue": candidate["basisIssue"],
                },
            )
        return candidate

    @app.post("/v1/digits/next")
    def digit_next(request: DigitPredictionRequest) -> dict[str, object]:
        try:
            return (
                digit_group6_candidate(request)
                if request.game_code in GROUP6_GAME_CODES
                else digit_position_frequency_candidate(request)
            )
        except ValueError as error:
            raise HTTPException(status_code=422, detail=str(error)) from error

    @app.post("/v1/ssq/review")
    def review(request: ReviewRequest) -> dict[str, object]:
        try:
            return review_ssq_candidate(request)
        except ValueError as error:
            raise HTTPException(status_code=422, detail=str(error)) from error

    return app


app = create_app(os.environ.get("PREDICTION_HISTORY_PATH", str(DEFAULT_HISTORY_PATH)))
