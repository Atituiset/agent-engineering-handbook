#!/usr/bin/env python3
"""审查轮次上限：防止作者智能体与评审智能体无限来回。

默认最多 3 轮完整审查；超过后要求重新评估方案，此后只审相对上一轮的新 diff。
本脚本不调用模型，也不需要 API key。

用法：

  python review_cycle.py --config templates/review-cycle.json --state STATE.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


DEFAULTS = {
    "max_full_rounds": 3,
    "after_limit": "reevaluate_approach",
    "subsequent_scope": "new_diff_only",
}


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def decide(config: dict[str, Any], state: dict[str, Any]) -> dict[str, Any]:
    max_full = int(config.get("max_full_rounds", DEFAULTS["max_full_rounds"]))
    after_limit = str(config.get("after_limit", DEFAULTS["after_limit"]))
    subsequent = str(config.get("subsequent_scope", DEFAULTS["subsequent_scope"]))
    if max_full < 1:
        raise ValueError("max_full_rounds 必须 >= 1")

    rounds = list(state.get("rounds") or [])
    completed = len(rounds)
    current_hash = state.get("current_diff_hash")
    prev_hash = state.get("previous_diff_hash")
    if prev_hash is None and rounds:
        prev_hash = rounds[-1].get("diff_hash")

    if completed < max_full:
        action = "continue"
        scope = "full"
        reason = f"已完成 {completed} 轮，未达上限 {max_full}，本轮仍做完整审查"
    else:
        action = after_limit
        scope = subsequent
        reason = (
            f"已完成 {completed} 轮，达到上限 {max_full}。"
            "作者需要重新评估方案；此后审查范围仅限相对上一轮的新 diff"
        )

    same_diff = (
        current_hash is not None
        and prev_hash is not None
        and current_hash == prev_hash
        and completed > 0
    )
    warnings: list[str] = []
    if same_diff and action == "continue":
        warnings.append(
            "当前 diff 与上一轮相同：完整再审一遍往往只会重复发现已有问题，而不是新缺陷"
        )

    return {
        "ok": True,
        "action": action,
        "review_scope": scope,
        "completed_rounds": completed,
        "max_full_rounds": max_full,
        "reason": reason,
        "warnings": warnings,
        "current_diff_hash": current_hash,
        "previous_diff_hash": prev_hash,
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="审查轮次上限")
    p.add_argument("--config", type=Path, required=True)
    p.add_argument("--state", type=Path, required=True)
    args = p.parse_args(argv)
    try:
        verdict = decide(load_json(args.config), load_json(args.state))
    except (ValueError, json.JSONDecodeError, OSError) as exc:
        print(json.dumps({"ok": False, "errors": [str(exc)]}, ensure_ascii=False, indent=2))
        return 1
    print(json.dumps(verdict, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
