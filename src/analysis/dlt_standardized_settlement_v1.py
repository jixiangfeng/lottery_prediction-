"""大乐透跨规则标准化普通投注结算。"""
from __future__ import annotations
from typing import Mapping, Sequence

CURRENT_PRIZES: Mapping[str,int]={"一等奖":10000000,"二等奖":343183,"三等奖":6666,"四等奖":380,"五等奖":200,"六等奖":18,"七等奖":7}
RULES={(5,2):"一等奖",(5,1):"二等奖",(5,0):"三等奖",(4,2):"三等奖",(4,1):"四等奖",(3,2):"四等奖",(4,0):"五等奖",(3,1):"五等奖",(2,2):"五等奖",(3,0):"六等奖",(2,1):"六等奖",(1,2):"六等奖",(0,2):"六等奖",(2,0):"七等奖"}
def standardized_return(tickets:Sequence[tuple[tuple[int,...],tuple[int,...]]],front:Sequence[int],back:Sequence[int])->int:
    """按冻结当前奖级表结算；不读取目标期原始奖金。"""
    fs,bs=set(front),set(back);return sum(CURRENT_PRIZES.get(RULES.get((len(set(f)&fs),len(set(b)&bs)),""),0) for f,b in tickets)
