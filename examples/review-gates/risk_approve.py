#!/usr/bin/env python3
"""按路径风险分级的人工批准规则。

分级看的是这次变更碰到了哪些路径，而不是谁提交的。
机器人批准不能代替人工；一次批准只覆盖一个 commit；
智能体开的 PR 里，操作者始终算必需审查者之一。

用法：

  python risk_approve.py --rules templates/risk-rules.json --pr PR.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from paths import match_glob, normalize_path


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def file_tier(path: str, rules: dict[str, Any]) -> tuple[str, int]:
    """返回 (tier_name, required_humans)。多个规则命中时取 required_humans 最大者。"""
    tiers = rules.get("tiers") or {}
    default_name = None
    default_n = 1
    best_name = None
    best_n = -1
    for name, spec in tiers.items():
        n = int(spec.get("required_humans", 0))
        if spec.get("default"):
            default_name, default_n = name, n
        for pat in spec.get("globs") or []:
            if match_glob(path, pat):
                if n > best_n:
                    best_n, best_name = n, name
    if best_name is not None:
        return best_name, best_n
    if default_name is not None:
        return default_name, default_n
    return "medium", 1


def classify(changed_files: list[str], rules: dict[str, Any]) -> dict[str, Any]:
    per_file = []
    required = 0
    tier_name = "low"
    for f in changed_files:
        name, n = file_tier(f, rules)
        per_file.append({"file": f, "tier": name, "required_humans": n})
        if n > required:
            required = n
            tier_name = name
        elif n == required:
            # 同票时保留已有名称；若当前是 high 优先 high
            if name == "high":
                tier_name = name
    if not changed_files:
        # 没有变更文件时，走默认档
        for name, spec in (rules.get("tiers") or {}).items():
            if spec.get("default"):
                return {
                    "tier": name,
                    "required_humans": int(spec.get("required_humans", 1)),
                    "files": [],
                }
        return {"tier": "medium", "required_humans": 1, "files": []}
    return {"tier": tier_name, "required_humans": required, "files": per_file}


def valid_human_approvals(
    approvals: list[dict[str, Any]],
    commit: str,
    rules: dict[str, Any],
) -> list[dict[str, Any]]:
    bot_counts = bool(rules.get("bot_approvals_count", False))
    one_commit = rules.get("approval_covers_one_commit", True)
    valid = []
    seen = set()
    for a in approvals:
        reviewer = str(a.get("reviewer") or "")
        typ = str(a.get("type") or "human").lower()
        cov = str(a.get("commit") or "")
        if typ == "bot" and not bot_counts:
            continue
        if typ != "human" and typ != "bot":
            # 未知类型不当作人工
            if typ != "human":
                continue
        if typ != "human":
            continue
        if one_commit and cov != commit:
            continue
        if not reviewer or reviewer in seen:
            continue
        seen.add(reviewer)
        valid.append({"reviewer": reviewer, "commit": cov, "type": typ})
    return valid


def evaluate(rules: dict[str, Any], pr: dict[str, Any]) -> dict[str, Any]:
    changed = [normalize_path(str(f)) for f in (pr.get("changed_files") or [])]
    cls = classify(changed, rules)
    required = int(cls["required_humans"])
    commit = str(pr.get("commit") or "")
    if not commit:
        return {"ok": False, "errors": ["PR 缺少 commit"], "classified": cls}

    approvals = list(pr.get("approvals") or [])
    humans = valid_human_approvals(approvals, commit, rules)
    ignored = []
    for a in approvals:
        typ = str(a.get("type") or "human").lower()
        if typ == "bot" and not rules.get("bot_approvals_count", False):
            ignored.append({"reviewer": a.get("reviewer"), "reason": "机器人批准不能代替人工"})
        elif rules.get("approval_covers_one_commit", True) and str(a.get("commit") or "") != commit:
            ignored.append({"reviewer": a.get("reviewer"), "reason": "批准只覆盖一个 commit，已过期"})

    errors: list[str] = []
    author_type = str(pr.get("author_type") or "human").lower()
    operator = str(pr.get("operator") or "")
    operator_required = bool(rules.get("agent_pr_operator_is_required_reviewer", True))
    if author_type == "agent" and operator_required:
        if not operator:
            errors.append("智能体开的 PR 必须标明操作者（operator）")
        else:
            names = {h["reviewer"] for h in humans}
            if operator not in names:
                errors.append(f"智能体开的 PR 中，操作者 {operator} 必须是批准者之一")

    if len(humans) < required:
        errors.append(f"需要 {required} 名有效人工批准，当前只有 {len(humans)} 名")

    ok = not errors
    return {
        "ok": ok,
        "errors": errors,
        "tier": cls["tier"],
        "required_humans": required,
        "valid_human_approvals": humans,
        "ignored_approvals": ignored,
        "files": cls["files"],
        "commit": commit,
        "author_type": author_type,
        "operator": operator or None,
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="按路径风险分级的批准检查")
    p.add_argument("--rules", type=Path, required=True)
    p.add_argument("--pr", type=Path, required=True)
    args = p.parse_args(argv)
    verdict = evaluate(load_json(args.rules), load_json(args.pr))
    print(json.dumps(verdict, ensure_ascii=False, indent=2))
    return 0 if verdict["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
