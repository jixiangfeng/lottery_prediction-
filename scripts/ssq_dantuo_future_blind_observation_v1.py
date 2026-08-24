# -*- coding: utf-8 -*-
"""显式操作双色球4胆9拖1蓝三路未来盲观察链 v1。"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.analysis.ssq_dantuo_future_blind_observation_v1 import (  # noqa: E402
    FRESHNESS_DECLARATION,
    register,
    settle,
    snapshot,
    status,
    validate_registered_history,
    verify,
)
from src.analysis.ssq_history import load_official_history_csv  # noqa: E402


def _common(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--state-dir", required=True, help="本地状态根目录")
    parser.add_argument("--key", required=True, help="state目录外的绝对HMAC密钥路径")
    parser.add_argument("--history", required=True, help="本地规范官方历史CSV")
    parser.add_argument("--target", required=True, help="数字目标期号")


def _freshness(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--freshness",
        required=True,
        help=f"必须严格为：{FRESHNESS_DECLARATION}",
    )


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    register_parser = commands.add_parser("register", help="独占注册一个未来目标")
    _common(register_parser)
    _freshness(register_parser)
    register_parser.add_argument("--basis", required=True, help="数字历史边界期号")
    register_parser.add_argument(
        "--source-fingerprint", required=True, help="非空本地来源指纹"
    )
    register_parser.add_argument("--created-at", help="可选UTC注册时间")

    snapshot_parser = commands.add_parser("snapshot", help="一次性冻结三臂方案")
    _common(snapshot_parser)
    _freshness(snapshot_parser)
    snapshot_parser.add_argument("--created-at", help="可选UTC快照时间")

    settle_parser = commands.add_parser("settle", help="追加精确目标覆盖观察")
    _common(settle_parser)
    settle_parser.add_argument("--red", nargs=6, required=True, type=int)
    settle_parser.add_argument("--blue", required=True, type=int)
    settle_parser.add_argument("--observed-at", help="可选UTC观察时间")

    verify_parser = commands.add_parser("verify", help="验证完整认证链")
    _common(verify_parser)

    status_parser = commands.add_parser("status", help="显示认证后的链阶段")
    _common(status_parser)
    return parser


def _print(document: object) -> None:
    print(
        json.dumps(
            document,
            ensure_ascii=False,
            sort_keys=True,
            indent=2,
            allow_nan=False,
        )
    )


def main(argv: list[str] | None = None) -> int:
    """执行纯离线显式命令；任何失败均关闭并返回非零。"""

    args = _parser().parse_args(argv)
    try:
        if args.command in {"register", "snapshot"}:
            if args.freshness != FRESHNESS_DECLARATION:
                raise ValueError("freshness字符串不匹配；纯离线声明不替代官方核验")
        history = load_official_history_csv(args.history)
        if args.command == "register":
            result = register(
                state_dir=args.state_dir,
                key_path=args.key,
                history=history,
                basis_issue=args.basis,
                target_issue=args.target,
                source_fingerprint=args.source_fingerprint,
                freshness=args.freshness,
                created_at=args.created_at,
            )
        elif args.command == "snapshot":
            result = snapshot(
                state_dir=args.state_dir,
                key_path=args.key,
                history=history,
                target_issue=args.target,
                freshness=args.freshness,
                created_at=args.created_at,
            )
        elif args.command == "settle":
            validate_registered_history(args.state_dir, args.key, history, args.target)
            result = settle(
                state_dir=args.state_dir,
                key_path=args.key,
                target_issue=args.target,
                winning_red=args.red,
                winning_blue=args.blue,
                observed_at=args.observed_at,
            )
        elif args.command == "verify":
            validate_registered_history(args.state_dir, args.key, history, args.target)
            result = verify(args.state_dir, args.key, args.target)
        else:
            validate_registered_history(args.state_dir, args.key, history, args.target)
            result = status(args.state_dir, args.key, args.target)
    except (FileExistsError, OSError, TypeError, ValueError) as error:
        print(f"未来盲观察链操作失败：{error}", file=sys.stderr)
        return 1
    _print(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
