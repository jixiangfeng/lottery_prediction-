# -*- coding: utf-8 -*-
"""运行Top14 5张7+1联合覆盖审计v2。"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from scripts.ssq_d8_plus7_official_backtest import _records
from src.analysis.ssq_history import load_official_history_csv
from src.analysis.ssq_top14_5_7plus1_union_coverage_audit_v2 import (
    evaluate_top14_five_7plus1_union_coverage_audit_v2,
)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--csv", default="data/ssq/official_history.csv")
    p.add_argument("--prizegrades", default="data/ssq/prizegrades_snapshot.json")
    p.add_argument(
        "--output",
        default="reports/research/ssq_top14_5_7plus1_union_coverage_audit_v2.json",
    )
    a = p.parse_args(argv)
    try:
        x = evaluate_top14_five_7plus1_union_coverage_audit_v2(
            load_official_history_csv(a.csv), _records(Path(a.prizegrades))
        )
        o = Path(a.output)
        o.parent.mkdir(parents=True, exist_ok=True)
        o.write_text(
            json.dumps(x, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
    except (OSError, RuntimeError, TypeError, ValueError, KeyError) as e:
        print(f"Top14联合覆盖审计失败：{e}")
        return 1
    print("Top14 5张7+1联合覆盖审计完成，状态=uniform_abstain。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
