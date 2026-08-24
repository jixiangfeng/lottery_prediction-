# -*- coding: utf-8 -*-
"""生成大乐透 Top8+Top3 35 注固定成本独立审计报告。"""

from __future__ import annotations

import argparse
from pathlib import Path

from src.analysis.dlt_top8_top3_audit_v1 import AuditConfig, load_and_run


def main() -> None:
    parser = argparse.ArgumentParser(description="大乐透 v1 严格前序审计（仅历史复盘）")
    parser.add_argument(
        "--history", type=Path, default=Path("data/dlt/official_history.json")
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("reports/research/dlt_top8_top3_audit_v1.json"),
    )
    parser.add_argument("--bootstrap-samples", type=int, default=2_000)
    args = parser.parse_args()
    if args.bootstrap_samples < 100:
        parser.error("--bootstrap-samples 至少为 100")
    report = load_and_run(
        args.history, args.output, AuditConfig(bootstrap_samples=args.bootstrap_samples)
    )
    print(f"已写入 {args.output}")
    print(
        f"冻结门禁：{report['freezeGate']['status']}；正式输出：{report['freezeGate']['formalOutput']}"
    )


if __name__ == "__main__":
    main()
