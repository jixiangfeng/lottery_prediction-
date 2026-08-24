from datetime import date

from fastapi.testclient import TestClient

from src.analysis.ssq_history import SSQDraw


def _draw(issue: str, red: tuple[int, ...], blue: int) -> SSQDraw:
    return SSQDraw(
        issue,
        date(2026, 1, 1).isoformat(),
        red,
        blue,
        "https://www.cwl.gov.cn/source",
        "a" * 64,
        {},
    )


def test_next_endpoint_returns_python_d8_candidate_with_basis_issue(monkeypatch):
    from src.api.prediction_service import create_app

    monkeypatch.setattr(
        "src.api.prediction_service.load_official_history_csv",
        lambda _path: [_draw("2026001", (1, 2, 3, 4, 5, 6), 7)],
    )
    response = TestClient(create_app("unused.csv")).get(
        "/v1/ssq/next?basisIssue=2026001"
    )

    assert response.status_code == 200
    body = response.json()
    assert body["basisIssue"] == "2026001"
    assert body["generatorType"] == "PYTHON_SSQ_FULL_HISTORY_FREQUENCY_TOP8"
    assert len(body["red"]) == 8
    assert len(body["blue"]) == 2
    assert body["disclaimer"] == "历史模型候选，不保证中奖或收益。"


def test_next_endpoint_returns_stable_official_history_hash(monkeypatch):
    from src.api.prediction_service import create_app

    first = _draw("2026001", (1, 2, 3, 4, 5, 6), 7)
    second = _draw("2026002", (8, 9, 10, 11, 12, 13), 14)
    history = [second, first]
    monkeypatch.setattr(
        "src.api.prediction_service.load_official_history_csv",
        lambda _path: history,
    )
    client = TestClient(create_app("unused.csv"))

    expected = "c88bc0d3ad88da0f2af0483cab1abf9acaff23c09789d12a26eb4383751256ca"
    response = client.get("/v1/ssq/next?basisIssue=2026002")
    assert response.status_code == 200
    assert response.json()["historyHash"] == expected

    history[:] = [first, second]
    assert (
        client.get("/v1/ssq/next?basisIssue=2026002").json()["historyHash"] == expected
    )

    history[:] = [first, _draw("2026002", (8, 9, 10, 11, 12, 14), 14)]
    changed_number_hash = client.get("/v1/ssq/next?basisIssue=2026002").json()[
        "historyHash"
    ]
    assert changed_number_hash != expected

    history[:] = [first, _draw("2026003", (8, 9, 10, 11, 12, 13), 14)]
    changed_issue_hash = client.get("/v1/ssq/next?basisIssue=2026003").json()[
        "historyHash"
    ]
    assert changed_issue_hash != expected


def test_review_endpoint_reports_frozen_candidate_hits(monkeypatch):
    from src.api.prediction_service import create_app

    monkeypatch.setattr(
        "src.api.prediction_service.load_official_history_csv",
        lambda _path: [_draw("2026001", (1, 2, 3, 4, 5, 6), 7)],
    )
    response = TestClient(create_app("unused.csv")).post(
        "/v1/ssq/review",
        json={
            "candidateRed": ["01", "02", "03", "04", "05", "06", "07", "08"],
            "candidateBlue": ["07", "08"],
            "actualRed": ["01", "02", "09", "10", "11", "12"],
            "actualBlue": "07",
        },
    )

    assert response.status_code == 200
    assert response.json()["redHits"] == 2
    assert response.json()["blueHits"] == 1
    assert "红球命中2个" in response.json()["narrative"]


def test_digit_endpoint_generates_position_frequency_lines_from_java_official_history(
    monkeypatch,
):
    from src.api.prediction_service import create_app

    monkeypatch.setattr(
        "src.api.prediction_service.load_official_history_csv",
        lambda _path: [_draw("2026001", (1, 2, 3, 4, 5, 6), 7)],
    )
    response = TestClient(create_app("unused.csv")).post(
        "/v1/digits/next",
        json={
            "gameCode": "FC3D",
            "basisIssue": "2026003",
            "draws": ["1 2 3", "1 2 4", "1 5 3"],
            "lineCount": 10,
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["basisIssue"] == "2026003"
    assert body["generatorType"] == "PYTHON_DIGIT_POSITION_FREQUENCY"
    assert body["lines"][0] == ["1", "2", "3"]
    assert len(body["lines"]) == 10


def test_digit_endpoint_supports_pl3_and_pl5_reference_lines(monkeypatch):
    from src.api.prediction_service import create_app

    monkeypatch.setattr(
        "src.api.prediction_service.load_official_history_csv",
        lambda _path: [_draw("2026001", (1, 2, 3, 4, 5, 6), 7)],
    )
    app = create_app("unused.csv")
    for game_code, draws, width in (
        ("PL3", ["1 2 3", "1 2 4", "1 5 3"], 3),
        ("PL5", ["1 2 3 4 5", "1 2 3 4 6", "1 5 3 4 5"], 5),
    ):
        response = TestClient(app).post(
            "/v1/digits/next",
            json={
                "gameCode": game_code,
                "basisIssue": "2026003",
                "draws": draws,
                "lineCount": 10,
            },
        )

        assert response.status_code == 200
        assert response.json()["generatorType"] == "PYTHON_DIGIT_POSITION_FREQUENCY"
        assert len(response.json()["lines"]) == 10
        assert all(len(line) == width for line in response.json()["lines"])


def test_digit_endpoint_supports_fc3d_and_pl3_group6_reference_lines(monkeypatch):
    from src.api.prediction_service import create_app

    monkeypatch.setattr(
        "src.api.prediction_service.load_official_history_csv",
        lambda _path: [_draw("2026001", (1, 2, 3, 4, 5, 6), 7)],
    )
    app = create_app("unused.csv")
    for game_code in ("FC3D_G6", "PL3_G6"):
        response = TestClient(app).post(
            "/v1/digits/next",
            json={
                "gameCode": game_code,
                "basisIssue": "2026003",
                "draws": ["1 2 3", "1 2 4", "1 5 3"],
                "lineCount": 10,
            },
        )

        assert response.status_code == 200
        body = response.json()
        assert body["generatorType"] == "PYTHON_DIGIT_GROUP6_COMPOUND5"
        assert len(body["lines"]) == len({tuple(line) for line in body["lines"]}) == 10
        assert all(
            line == sorted(line) and len(set(line)) == 3 for line in body["lines"]
        )
