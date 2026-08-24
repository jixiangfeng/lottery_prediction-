# -*- coding: utf-8 -*-
"""运行双色球全历史频率红球 TopK 信号归因审计 v1。"""

from __future__ import annotations

import argparse
from pathlib import Path

from src.analysis.ssq_topk_signal_attribution_audit_v1 import load_and_run


def main() -> None:
    """解析显式输入输出参数并生成唯一 JSON 文件。"""

    parser = argparse.ArgumentParser(
        description="双色球全历史频率红球 TopK 信号归因审计 v1（仅研究）"
    )
    parser.add_argument("--csv", type=Path, required=True, help="冻结官方历史 CSV")
    parser.add_argument("--output", type=Path, required=True, help="唯一 JSON 输出文件")
    args = parser.parse_args()
    report = load_and_run(args.csv, args.output)
    print(f"已写入 {args.output}")
    print(f"研究门禁：{report['overallStatus']}")


if __name__ == "__main__":
    main()
