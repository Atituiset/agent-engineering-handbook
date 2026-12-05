#!/usr/bin/env python3
"""列出写给智能体的文本文件、字节数，以及人已经标好的主张分类。

用法（在 examples/prose-audit 下）：

  python inventory.py --root fixtures/sample-repo
  python inventory.py --root fixtures/sample-repo --claims fixtures/claims.json
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from prose_audit import AuditError, format_inventory, inventory, load_claims

ROOT = Path(__file__).resolve().parent


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="盘点写给智能体的散文")
    parser.add_argument("--root", type=Path, default=ROOT / "fixtures" / "sample-repo")
    parser.add_argument("--claims", type=Path, default=ROOT / "fixtures" / "claims.json")
    args = parser.parse_args(argv)
    claims_path = args.claims if args.claims.exists() else None
    report = inventory(args.root, load_claims(claims_path))
    sys.stdout.write(format_inventory(report))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, AuditError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc
