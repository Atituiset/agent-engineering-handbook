#!/usr/bin/env python3
"""按事先登记的中位数分差，决定较大的文字集留下还是丢掉。

用法（在 examples/prose-audit 下）：

  python prune.py --scores fixtures/scores.json

分数文件里必须有 margin。缺了就退出，脚本不会默认成 2。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from prose_audit import AuditError, evaluate_prune, format_prune

ROOT = Path(__file__).resolve().parent


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="事先登记的散文删减规则")
    parser.add_argument("--scores", type=Path, default=ROOT / "fixtures" / "scores.json")
    args = parser.parse_args(argv)
    document = json.loads(args.scores.read_text(encoding="utf-8"))
    if not isinstance(document, dict):
        raise AuditError("scores file must be a JSON object")
    sys.stdout.write(format_prune(evaluate_prune(document)))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, AuditError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc
