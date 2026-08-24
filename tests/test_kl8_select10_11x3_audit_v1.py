from src.analysis.kl8_select10_11x3_audit_v1 import build_three_11, expand, settle


def test_three_groups_expand_to_33_unique():
    groups = build_three_11(tuple(range(1, 12)))
    assert len(groups) == 3 and all(len(g) == 11 for g in groups)
    tickets = expand(groups)
    assert len(tickets) == 33 and len(set(tickets)) == 33


def test_settlement_counts_hits_and_prizes():
    t = ((1, 2, 3, 4, 5, 6, 7, 8, 9, 10),)
    s = settle(
        t,
        set(range(1, 21)),
        {
            "x10z10": 100,
            "x10z9": 80,
            "x10z8": 70,
            "x10z7": 60,
            "x10z6": 50,
            "x10z5": 3,
            "x10z0": 2,
        },
    )
    assert s["hits"] == {10: 1} and s["gross"] == 100 and s["winningTickets"] == 1
