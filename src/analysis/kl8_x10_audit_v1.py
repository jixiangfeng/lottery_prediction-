# -*- coding: utf-8 -*-
"""独立快乐8选10三组11码复式审计 v1（仅研究用途）。"""

from __future__ import annotations

import csv
import hashlib
import itertools
import json
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Callable, Mapping, Sequence

KL8_API_URL = "https://www.cwl.gov.cn/cwl_admin/front/cwlkj/search/kjxx/findDrawNotice"
KL8_PRIZE_TYPES = tuple(f"x10z{n}" for n in (10, 9, 8, 7, 6, 5, 0))
KL8_QUERY_KEYS = frozenset(
    (
        "name",
        "pageNo",
        "pageSize",
        "issueCount",
        "issueStart",
        "issueEnd",
        "dayStart",
        "dayEnd",
        "week",
        "systemType",
    )
)


@dataclass(frozen=True)
class KL8Record:
    issue: str
    draw_date: str
    numbers: tuple[int, ...]
    prizegrades: Mapping[str, Decimal | None]
    source_url: str
    raw_hash: str
    raw: Mapping[str, object]


@dataclass(frozen=True)
class AuditConfig:
    warmup: int = 240
    development: int = 500
    validation: int = 500
    freeze: int = 500
    block_bootstrap: int = 20
    unit_cost: int = 2

    @property
    def total_periods(self) -> int:
        return self.warmup + self.development + self.validation + self.freeze

    def require_complete(self, count: int) -> None:
        if count < self.total_periods:
            raise ValueError(
                "数据不足，uniform_abstain：严格前序预热240+开发500+验证500+冻结500未满足"
            )


@dataclass(frozen=True)
class Settlement:
    ticket_count: int
    hit_counts: Mapping[int, int]
    return_yuan: int
    cost_yuan: int
    awards: Mapping[str, int]


def build_kl8_source_url(page_no: int) -> str:
    if page_no < 1 or page_no > 1000:
        raise ValueError("页码非法")
    query = urllib.parse.urlencode(
        {
            "name": "kl8",
            "pageNo": page_no,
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
    return f"{KL8_API_URL}?{query}"


def _validate_url(url: str) -> None:
    p = urllib.parse.urlparse(url)
    if (
        p.scheme != "https"
        or p.hostname != "www.cwl.gov.cn"
        or p.path != urllib.parse.urlparse(KL8_API_URL).path
    ):
        raise ValueError("快乐8来源不是官方白名单")
    q = urllib.parse.parse_qs(p.query, keep_blank_values=True)
    if (
        frozenset(q) != KL8_QUERY_KEYS
        or q.get("name") != ["kl8"]
        or q.get("pageSize") != ["100"]
    ):
        raise ValueError("快乐8来源参数不符合固定协议")


def _amount(value: object) -> Decimal | None:
    text = "" if value is None else str(value).strip()
    if text == "":
        return None
    try:
        amount = Decimal(text)
    except InvalidOperation as error:
        raise ValueError("官方奖级金额必须为非负数字或空") from error
    exponent = amount.as_tuple().exponent
    if amount < 0 or not isinstance(exponent, int) or exponent < -2:
        raise ValueError("官方奖级金额必须为非负且最多两位小数")
    return amount


def validate_kl8_record(raw: Mapping[str, object], source_url: str) -> KL8Record:
    _validate_url(source_url)
    if raw.get("name") != "快乐8":
        raise ValueError("玩法身份不是快乐8")
    issue = str(raw.get("code", "")).strip()
    if not issue.isdigit():
        raise ValueError("快乐8期号非法")
    date = str(raw.get("date", ""))[:10]
    datetime.strptime(date, "%Y-%m-%d")
    values = str(raw.get("red", "")).strip().split(",")
    nums = tuple(sorted(int(x) for x in values if x.strip()))
    if len(nums) != 20 or len(set(nums)) != 20 or not all(1 <= n <= 80 for n in nums):
        raise ValueError("快乐8开奖号码必须为1-80且恰20个不重复号码")
    raw_grades = raw.get("prizegrades")
    if not isinstance(raw_grades, list):
        raise ValueError("快乐8 prizegrades 非列表")
    grades: dict[str, Decimal | None] = {}
    for item in raw_grades:
        if not isinstance(item, Mapping):
            raise ValueError("快乐8奖级项非法")
        key = str(item.get("type", "")).strip()
        if key not in KL8_PRIZE_TYPES:
            continue
        if key in grades:
            raise ValueError("快乐8选十奖级重复")
        grades[key] = _amount(item.get("typemoney"))
    if set(grades) != set(KL8_PRIZE_TYPES):
        raise ValueError("快乐8奖级必须完整包含x10z10至x10z0")
    digest = hashlib.sha256(
        json.dumps(
            {"sourceUrl": source_url, "raw": raw},
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode()
    ).hexdigest()
    return KL8Record(issue, date, nums, grades, source_url, digest, dict(raw))


def fetch_kl8_history(
    request_json: Callable[[str], Mapping[str, object]], pages: int = 1000
) -> list[KL8Record]:
    records: dict[str, KL8Record] = {}
    for page in range(1, pages + 1):
        url = build_kl8_source_url(page)
        payload = request_json(url)
        if payload.get("message") != "查询成功":
            raise RuntimeError("快乐8官方接口失败")
        rows = payload.get("result")
        if not isinstance(rows, list):
            raise ValueError("快乐8 result 非列表")
        if not rows:
            break
        for row in rows:
            if not isinstance(row, Mapping):
                raise ValueError("快乐8记录非法")
            rec = validate_kl8_record(row, url)
            if rec.issue in records and records[rec.issue].raw_hash != rec.raw_hash:
                raise ValueError("同一期官方记录冲突")
            records[rec.issue] = rec
        if len(rows) < 100:
            break
    return sorted(records.values(), key=lambda x: int(x.issue))


def write_kl8_evidence(path: str | Path, records: Sequence[KL8Record]) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        {
            "schemaVersion": 1,
            "lottery": "kl8",
            "sourceUrl": r.source_url,
            "rawHash": r.raw_hash,
            "raw": r.raw,
        }
        for r in records
    ]
    p.write_text(
        "".join(
            json.dumps(x, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
            + "\n"
            for x in lines
        ),
        encoding="utf-8",
    )


def load_kl8_history(path: str | Path) -> list[KL8Record]:
    p = Path(path)
    if p.suffix.lower() == ".jsonl":
        out = []
        for line in p.read_text(encoding="utf-8").splitlines():
            obj = json.loads(line)
            out.append(validate_kl8_record(obj["raw"], obj["sourceUrl"]))
        return sorted(out, key=lambda x: int(x.issue))
    with p.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    out = []
    for row in rows:
        nums = tuple(int(x) for x in row["numbers"].split())
        out.append(
            KL8Record(
                row["issue"],
                row["date"],
                nums,
                {},
                row.get("source_url", ""),
                row.get("raw_hash", ""),
                row,
            )
        )
    return sorted(out, key=lambda x: int(x.issue))


def expand_group(group: Sequence[int]) -> tuple[tuple[int, ...], ...]:
    if (
        len(group) != 11
        or len(set(group)) != 11
        or not all(1 <= int(n) <= 80 for n in group)
    ):
        raise ValueError("每组必须是11个不重复号码")
    return tuple(
        tuple(n for i, n in enumerate(sorted(group)) if i != omit) for omit in range(11)
    )


def _top11(freq: Sequence[float]) -> tuple[int, ...]:
    if len(freq) != 80:
        raise ValueError("频率向量必须为80维")
    return tuple(sorted(sorted(range(1, 81), key=lambda n: (-freq[n - 1], n))[:11]))


def greedy_groups(
    freq: Sequence[float], group_count: int = 3
) -> tuple[tuple[int, ...], ...]:
    """固定贪心：先Top11，再以展开票唯一性、联合覆盖、词典序固定打破平局。"""
    if group_count != 3:
        raise ValueError("v1 固定三组")
    base = list(_top11(freq))
    groups: list[tuple[int, ...]] = []
    used: set[tuple[int, ...]] = set()
    for _ in range(3):
        pool = sorted(range(1, 81), key=lambda n: (-freq[n - 1], n))
        best = None
        for candidate in itertools.combinations(pool[: min(22, len(pool))], 11):
            tickets = set(expand_group(candidate))
            score = (
                len(tickets - used),
                len(
                    set(candidate) - set().union(*map(set, groups))
                    if groups
                    else set(candidate)
                ),
                tuple(-n for n in candidate),
            )
            if best is None or score > best[0]:
                best = (score, candidate)
        group = tuple(best[1]) if best else tuple(base)
        groups.append(group)
        used.update(expand_group(group))
    return tuple(groups)


def settle_tickets(
    groups: Sequence[Sequence[int]],
    draw: set[int],
    prizes: Mapping[str, int | None],
    unit_cost: int = 2,
) -> Settlement:
    tickets = [set(t) for group in groups for t in expand_group(group)]
    hits = [len(t & draw) for t in tickets]
    counts = {h: hits.count(h) for h in range(11)}
    awards = {f"x10z{h}": counts[h] for h in range(11)}
    total = 0
    for h in hits:
        amount = prizes.get(f"x10z{h}")
        if amount is None and h != 0:
            raise ValueError("命中奖级金额为空，uniform_abstain：拒绝推算奖金")
        total += amount or 0
    return Settlement(len(tickets), counts, total, len(tickets) * unit_cost, awards)
