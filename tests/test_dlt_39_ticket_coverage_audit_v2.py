from src.analysis.dlt_39_ticket_coverage_audit_v2 import build_39_unique_cover


def test_build_39_unique_cover_is_unique_and_bounded():
    front=(8,3,21,14,35,1,9,27); back=(12,2,7)
    tickets=build_39_unique_cover(front,back)
    assert len(tickets)==39
    assert len(set(tickets))==39
    assert tickets==build_39_unique_cover(front,back)
    for red,blue in tickets:
        assert len(red)==5 and set(red)<=set(front)
        assert len(blue)==2 and set(blue)<=set(back)
