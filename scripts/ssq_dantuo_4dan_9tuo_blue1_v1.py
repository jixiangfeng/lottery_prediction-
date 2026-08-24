# -*- coding: utf-8 -*-
"""显式冻结双色球 4 胆 9 拖 1 蓝影子研究候选。"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.analysis.ssq_dantuo_4dan_9tuo_blue1_v1 import (
    freeze_candidate,
    generate_candidate,
)
from src.analysis.ssq_history import load_official_history_csv


def main(argv: list[str] | None = None) -> int:
    """加载官方历史并在显式调用时冻结候选 JSON。"""

    parser = argparse.ArgumentParser(
        description="冻结双色球4胆9拖1蓝SHADOW_RESEARCH候选"
    )
    parser.add_argument("--csv", required=True, help="规范官方历史CSV路径")
    parser.add_argument(
        "--basis-issue", required=True, help="必须与历史最新期一致的截止期号"
    )
    parser.add_argument("--output-dir", required=True, help="冻结JSON输出目录")
    parser.add_argument(
        "--frozen-at", help="可选的ISO-8601冻结时间，省略时使用当前UTC时间"
    )
    args = parser.parse_args(argv)
    try:
        candidate = generate_candidate(load_official_history_csv(args.csv))
        if candidate["basisIssue"] != args.basis_issue:
            raise ValueError(
                "冻结期号不一致："
                f"expected={args.basis_issue}，actual={candidate['basisIssue']}"
            )
        path = freeze_candidate(
            candidate, Path(args.output_dir), frozen_at=args.frozen_at
        )
    except (OSError, TypeError, ValueError) as error:
        print(f"冻结双色球4胆9拖1蓝候选失败：{error}", file=sys.stderr)
        print("建议：检查官方历史、basisIssue与输出目录权限。", file=sys.stderr)
        return 1
    print(f"冻结完成：{path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
