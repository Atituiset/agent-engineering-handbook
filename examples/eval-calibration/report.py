#!/usr/bin/env python3
"""打印判分、两次判分的一致比例、排名检查和留出集选择效应。

用法（在 examples/eval-calibration 下）：

  python report.py
  python report.py --tasks fixtures/tasks.json --headroom fixtures/reported_headroom.json

夹具通过时退出码为 0。排名不严格，或同一条运行判两次不一致，退出码为 1。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from calibration import build_report, format_report

ROOT = Path(__file__).resolve().parent


def load_json(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} must be a JSON object")
    return data


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="判分校准与留出集选择效应报告")
    parser.add_argument("--tasks", type=Path, default=ROOT / "fixtures" / "tasks.json")
    parser.add_argument("--headroom", type=Path, default=ROOT / "fixtures" / "reported_headroom.json")
    args = parser.parse_args(argv)
    report = build_report(load_json(args.tasks), load_json(args.headroom))
    sys.stdout.write(format_report(report))
    return 0 if report["gates"]["ok"] else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc
