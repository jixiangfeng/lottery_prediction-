# -*- coding: utf-8 -*-
"""运行大乐透39注覆盖构造审计v2（只生成历史研究报告）。"""

from __future__ import annotations

import argparse
from typing import Any

from src.analysis.dlt_39_ticket_coverage_audit_v2 import load_and_run


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--history", default="data/dlt/official_history.json")
    parser.add_argument(
        "--output",
        default="reports/research/dlt_39_ticket_coverage_audit_v2.json",
    )
    args = parser.parse_args(argv)
    try:
        report: dict[str, Any] = load_and_run(args.history, args.output)
    except (OSError, TypeError, ValueError, KeyError) as error:
        print(f"大乐透39注覆盖构造审计v2失败：{error}")
        return 1
    print(
        "大乐透39注覆盖构造审计v2完成："
        f"冻结门禁={report['freezeGate']['decision']}（不生成未来候选）。"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
