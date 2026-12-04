#!/usr/bin/env python3
"""事故回归评测集：给代码评审系统打分。

案例来自事故 PR、forward fix、回滚，以及已知干净的 PR（测误报）。
缺陷位置应由熟悉代码的人确认。本目录下的 fixtures 是演示数据，不是真实事故。

改评审提示词、工具或模型之后，应对整集重新打分。

用法：

  python score_review.py --cases fixtures/evals/cases.jsonl \\
      --findings fixtures/evals/findings.jsonl
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = []
    for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path}:{i}: {exc}") from exc
    return rows


def loc_hit(defect: dict[str, Any], finding: dict[str, Any], window: int) -> bool:
    dfile = str(defect.get("file") or "").replace("\\", "/").lstrip("./")
    ffile = str(finding.get("file") or "").replace("\\", "/").lstrip("./")
    if dfile != ffile:
        return False
    try:
        dline = int(defect["line"])
        fline = int(finding["line"])
    except (KeyError, TypeError, ValueError):
        return False
    return abs(dline - fline) <= window


def score(
    cases: list[dict[str, Any]],
    findings_rows: list[dict[str, Any]],
    window: int = 3,
) -> dict[str, Any]:
    by_case: dict[str, list[dict[str, Any]]] = {}
    for row in findings_rows:
        cid = str(row.get("case_id") or "")
        if not cid:
            raise ValueError("findings 行缺少 case_id")
        by_case.setdefault(cid, []).extend(row.get("findings") or [])

    defect_total = 0
    defect_hits = 0
    clean_total = 0
    clean_flagged = 0
    per_case = []

    for case in cases:
        cid = str(case.get("id") or "")
        if not cid:
            raise ValueError("case 缺少 id")
        clean = bool(case.get("clean"))
        defects = list(case.get("defects") or [])
        found = list(by_case.get(cid, []))
        hits = 0
        missed = []
        for d in defects:
            if any(loc_hit(d, f, window) for f in found):
                hits += 1
            else:
                missed.append(d)
        if clean:
            clean_total += 1
            # 已知干净案例上，任何带 file+line 的发现都算误报
            harmful = [f for f in found if f.get("file") and f.get("line") is not None]
            if harmful:
                clean_flagged += 1
            per_case.append(
                {
                    "id": cid,
                    "clean": True,
                    "false_positive": bool(harmful),
                    "finding_count": len(found),
                }
            )
        else:
            defect_total += len(defects)
            defect_hits += hits
            per_case.append(
                {
                    "id": cid,
                    "clean": False,
                    "defects": len(defects),
                    "hits": hits,
                    "missed": missed,
                    "finding_count": len(found),
                }
            )

    recall = (defect_hits / defect_total) if defect_total else None
    fp_rate = (clean_flagged / clean_total) if clean_total else None
    return {
        "ok": True,
        "defect_total": defect_total,
        "defect_hits": defect_hits,
        "recall": recall,
        "clean_total": clean_total,
        "clean_flagged": clean_flagged,
        "false_positive_rate": fp_rate,
        "line_window": window,
        "cases": per_case,
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="事故回归评测集打分")
    p.add_argument("--cases", type=Path, required=True)
    p.add_argument("--findings", type=Path, required=True)
    p.add_argument("--window", type=int, default=3, help="行号匹配窗口（默认 ±3）")
    args = p.parse_args(argv)
    try:
        verdict = score(load_jsonl(args.cases), load_jsonl(args.findings), window=args.window)
    except (ValueError, OSError) as exc:
        print(json.dumps({"ok": False, "errors": [str(exc)]}, ensure_ascii=False, indent=2))
        return 1
    print(json.dumps(verdict, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
