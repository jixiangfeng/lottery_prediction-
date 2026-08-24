# -*- coding: utf-8 -*-
"""运行D8动态窗口影子审计v1。"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from scripts.ssq_d8_plus7_official_backtest import _records
from src.analysis.ssq_d8_dynamic_window_shadow_audit_v1 import (
    evaluate_d8_dynamic_window_shadow_audit_v1,
)
from src.analysis.ssq_history import load_official_history_csv


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", default="data/ssq/official_history.csv")
    parser.add_argument("--prizegrades", default="data/ssq/prizegrades_snapshot.json")
    parser.add_argument(
        "--output",
        default="reports/research/ssq_d8_dynamic_window_shadow_audit_v1.json",
    )
    args = parser.parse_args(argv)
    try:
        report = evaluate_d8_dynamic_window_shadow_audit_v1(
            load_official_history_csv(args.csv), _records(Path(args.prizegrades))
        )
        output = Path(args.output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(
            json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
    except (OSError, RuntimeError, TypeError, ValueError, KeyError) as error:
        print(f"D8动态窗口影子审计失败：{error}")
        return 1
    print("D8动态窗口影子审计完成，状态=uniform_abstain。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
