from src.analysis.ssq_ensemble_v1 import (
    FixedEnsembleState,
    generate_next_issue_d8_candidate,
)


def test_next_issue_d8_candidate_is_explicitly_enabled_and_valid():
    state = FixedEnsembleState()
    red, blue, _ = state.predict()

    candidate = generate_next_issue_d8_candidate(red, blue)

    assert candidate["outputMode"] == "next_issue_candidate"
    assert candidate["predictionClaim"] is True
    assert candidate["red"] == ["01", "02", "03", "04", "05", "06", "07", "08"]
    assert candidate["blue"] == "01"
    assert candidate["disclaimer"] == "历史模型候选，不保证中奖或收益。"
