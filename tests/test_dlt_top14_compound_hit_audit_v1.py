from src.analysis.dlt_top14_compound_hit_audit_v1 import build_top14_compounds

def test_top14_build_is_39_unique_compound_expansions():
 t=build_top14_compounds((1,2,3,4,5,6,7,18,19,20,21,22,23,24),(1,2,3))
 assert len(t)==39 and len(set(t))==39
 assert all(len(f)==5 and len(b)==2 for f,b in t)
