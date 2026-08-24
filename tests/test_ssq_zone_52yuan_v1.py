from src.analysis.ssq_zone_52yuan_v1 import build_zone_52yuan_portfolio


def test_zone_52yuan_portfolio_has_fixed_groups_shapes_and_unique_expansion():
    red_ranking = tuple(range(1, 34))
    portfolio = build_zone_52yuan_portfolio(red_ranking, blue=1)

    assert [item["zoneShape"] for item in portfolio["sevenRedGroups"]] == [
        (2, 3, 2),
        (3, 2, 2),
        (2, 2, 3),
    ]
    assert [item["zoneShape"] for item in portfolio["singleTickets"]] == [
        (2, 2, 2),
        (1, 3, 2),
        (2, 3, 1),
        (3, 1, 2),
        (1, 2, 3),
    ]
    assert portfolio["audit"]["expandedUniqueTicketCount"] == 26
    assert portfolio["audit"]["costYuan"] == 52
