# -*- coding: utf-8 -*-
"""显式运行双色球 4 胆 9 拖 1 蓝逐票覆盖审计 v1。"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.analysis.ssq_dantuo_4dan_9tuo_blue1_audit_v1 import (  # noqa: E402
    evaluate_dantuo_4dan_9tuo_blue1_audit_v1,
)
from src.analysis.ssq_history import load_official_history_csv  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    """读取历史并仅向 ``--output`` 指定路径写入审计 JSON。"""

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", required=True, help="规范官方历史CSV路径")
    parser.add_argument("--output", required=True, help="唯一审计JSON输出路径")
    args = parser.parse_args(argv)
    try:
        report = evaluate_dantuo_4dan_9tuo_blue1_audit_v1(
            load_official_history_csv(args.csv)
        )
        output = Path(args.output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(
            json.dumps(
                report,
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
                allow_nan=False,
            )
            + "\n",
            encoding="utf-8",
        )
    except (OSError, TypeError, ValueError) as error:
        print(f"双色球4胆9拖1蓝覆盖审计失败：{error}", file=sys.stderr)
        print("建议：检查历史CSV、重复期号与输出路径权限。", file=sys.stderr)
        return 1
    print(f"覆盖审计完成：{output}；状态=uniform_abstain")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
