from src.analysis.ssq_zone_52yuan_blue_spread_v2 import build_zone_52yuan_blue_spread_portfolio


def test_zone_52yuan_blue_spread_assigns_eight_distinct_ranked_blues():
    portfolio = build_zone_52yuan_blue_spread_portfolio(tuple(range(1, 34)), tuple(range(1, 17)))

    assert [group["blue"] for group in portfolio["sevenRedGroups"]] == [1, 2, 3]
    assert [ticket["blue"] for ticket in portfolio["singleTickets"]] == [4, 5, 6, 7, 8]
    assert portfolio["audit"]["expandedUniqueTicketCount"] == 26
    assert portfolio["audit"]["distinctAssignedBlues"] == 8
