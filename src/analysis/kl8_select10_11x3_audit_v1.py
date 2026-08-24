# -*- coding: utf-8 -*-
"""快乐8选十：3组11码复式（33注）严格前序审计。"""

from __future__ import annotations

import json
import urllib.parse
import urllib.request
from collections import Counter
from itertools import combinations
from pathlib import Path
from typing import Iterable

WARMUP, SPLIT, WINDOWS, COST = 240, 500, 3, 66
PRIZE_TYPES = {
    "x10z10": "x10z10",
    "x10z9": "x10z9",
    "x10z8": "x10z8",
    "x10z7": "x10z7",
    "x10z6": "x10z6",
    "x10z5": "x10z5",
    "x10z0": "x10z0",
}


def fetch_history(pages: int = 30) -> list[dict]:
    out = []
    for page in range(1, pages + 1):
        query = urllib.parse.urlencode(
            {
                "name": "kl8",
                "pageNo": page,
                "pageSize": 100,
                "issueCount": "",
                "issueStart": "",
                "issueEnd": "",
                "dayStart": "",
                "dayEnd": "",
                "week": "",
                "systemType": "PC",
            }
        )
        url = (
            "https://www.cwl.gov.cn/cwl_admin/front/cwlkj/search/kjxx/findDrawNotice?"
            + query
        )
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=25) as r:
            payload = json.load(r)
        rows = payload.get("result", [])
        if not rows:
            break
        out.extend(rows)
        if len(rows) < 100:
            break
    return sorted(out, key=lambda x: int(x["code"]))


def top11(draws: list[dict]) -> tuple[int, ...]:
    c = Counter(n for d in draws for n in map(int, d["red"].split(",")))
    return tuple(sorted(range(1, 81), key=lambda n: (-c[n], n))[:11])


def build_three_11(top: tuple[int, ...]) -> tuple[tuple[int, ...], ...]:
    if len(top) != 11:
        raise ValueError("Top11必须为11个号码")
    pool = tuple(top) + tuple(n for n in range(1, 81) if n not in top)
    groups = (
        tuple(sorted(pool[:11])),
        tuple(sorted(pool[:9] + pool[11:13])),
        tuple(sorted(pool[:7] + pool[13:17])),
    )
    return groups


def expand(groups: Iterable[tuple[int, ...]]) -> tuple[tuple[int, ...], ...]:
    tickets = tuple(tuple(c) for g in groups for c in combinations(g, 10))
    if len(tickets) != 33 or len(set(tickets)) != 33:
        raise ValueError("展开票必须为33张唯一选十单式")
    return tickets


def settle(
    tickets: Iterable[tuple[int, ...]], draw: set[int], prizes: dict[str, int]
) -> dict:
    hits: Counter[int] = Counter()
    gross = 0
    for t in tickets:
        h = len(set(t) & draw)
        if h == 0:
            key = "x10z0"
        elif h >= 5:
            key = f"x10z{h}"
        else:
            key = ""
        hits[h] += 1
        gross += prizes.get(key, 0) if key else 0
    return {
        "hits": dict(sorted(hits.items())),
        "gross": gross,
        "winningTickets": sum(v for k, v in hits.items() if k == 0 or k >= 5),
    }


def audit(rows: list[dict], output: str | Path) -> dict:
    if len(rows) < WARMUP + SPLIT * WINDOWS:
        raise ValueError("至少需要1740期历史")
    rows = sorted(rows, key=lambda x: int(x["code"]))[-(WARMUP + SPLIT * WINDOWS) :]
    records = []
    for i in range(WARMUP, len(rows)):
        hist = rows[:i]
        groups = build_three_11(top11(hist))
        tickets = expand(groups)
        draw = set(map(int, rows[i]["red"].split(",")))
        pg = {
            x["type"]: int(float(x["typemoney"] or 0))
            for x in rows[i].get("prizegrades", [])
            if x["type"] in PRIZE_TYPES
        }
        s = settle(tickets, draw, pg)
        records.append({"issue": rows[i]["code"], "cost": COST, **s})
    seg = {}
    for name, a, b in [
        ("development", 0, 500),
        ("validation", 500, 1000),
        ("freeze", 1000, 1500),
    ]:
        rr = records[a:b]
        cost = sum(x["cost"] for x in rr)
        gross = sum(x["gross"] for x in rr)
        seg[name] = {
            "periods": len(rr),
            "cost": cost,
            "gross": gross,
            "roi": (gross - cost) / cost,
            "winningTickets": sum(x["winningTickets"] for x in rr),
            "hitDistribution": dict(
                Counter(h for x in rr for h, n in x["hits"].items() for _ in range(n))
            ),
        }
    report = {
        "schemaVersion": "kl8_select10_11x3_audit_v1",
        "researchOnly": True,
        "formalRecommendationStatus": "uniform_abstain",
        "history": {
            "warmup": WARMUP,
            "development": 500,
            "validation": 500,
            "freeze": 500,
        },
        "groupsPerIssue": 3,
        "numbersPerGroup": 11,
        "expandedTicketsPerIssue": 33,
        "costYuanPerIssue": COST,
        "segments": seg,
        "perIssue": records,
    }
    p = Path(output)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return report
