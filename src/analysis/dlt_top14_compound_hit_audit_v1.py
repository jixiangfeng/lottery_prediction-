"""大乐透Top14两张复式的固定覆盖构造。"""
from __future__ import annotations
from itertools import combinations
from typing import Sequence
Ticket=tuple[tuple[int,...],tuple[int,...]]
def build_top14_compounds(front:Sequence[int],back:Sequence[int])->tuple[Ticket,...]:
    if len(front)!=14 or len(set(front))!=14 or len(back)!=3 or len(set(back))!=3: raise ValueError('要求前区Top14、后区Top3')
    lo=[n for n in front if n<=17];hi=[n for n in front if n>=18]
    l1=max(3,10-len(hi));h1=7-l1
    if len(lo)<l1+3 or len(hi)<h1+3: raise ValueError('Top14无法满足固定高低区分配')
    a=lo[:l1]+hi[:h1];b=lo[l1:l1+3]+hi[h1:h1+3]
    tickets=tuple((tuple(sorted(r)),tuple(sorted(back[:2]))) for r in combinations(a,5))+tuple((tuple(sorted(r)),tuple(sorted(q))) for r in combinations(b,5) for q in combinations(back,2))
    if len(tickets)!=39 or len(set(tickets))!=39: raise AssertionError('必须是39张唯一展开票')
    return tickets
