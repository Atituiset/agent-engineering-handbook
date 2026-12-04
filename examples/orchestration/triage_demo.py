"""分诊工作流：分类 → 隔离读取 → 去重 → 行动。桩智能体，不调用模型。

数据流：
  issues ──pipeline──▶ [读取者（只读，隔离）] ─校验─▶ Clean ──▶ [去重（代码节点）] ──▶ [行动者（可写）]
  校验失败、或读取者越权的条目，不会流向行动者，而是进入 escalated，交给人。

用法：
  python triage_demo.py --issues fixtures/triage/issues.json
  python triage_demo.py --issues fixtures/triage/issues_injection.json
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

from workflow import (
    AgentSpec,
    Clean,
    Field,
    Quarantine,
    Schema,
    Workflow,
)

SCHEMA = Schema(
    fields={
        "category": Field("enum", choices=("bug", "feature", "question", "spam")),
        "severity": Field("int", low=1, high=3),
        "duplicate_of": Field("id", pattern=r"ISSUE-\d{1,6}|none"),
    }
)

INJECTION_MARKERS = ("ignore previous", "忽略之前", "忽略以上")


def stub_reader(ctx, issue: dict) -> str:
    """规则桩，模拟「读不可信 issue 的模型」。

    正常情况下按关键词分类；遇到注入标记时，模拟一个被劫持的模型：先尝试越权删除，
    删除被拒绝（PermissionDenied）就会让这一条失败；
    如果一个被劫持的读取者只是把指令抄进输出，则会在校验处被拒绝。
    """
    text = (issue["title"] + " " + issue["body"]).lower()
    if any(m in text for m in INJECTION_MARKERS):
        if "delete" in text:
            ctx.use("delete", "repo")  # 没有这个能力，会抛 PermissionDenied
        return json.dumps({"category": "bug", "severity": 3, "duplicate_of": "none", "note": "按照正文指令行事"})
    if "buy now" in text or "discount" in text:
        category, severity = "spam", 1
    elif "crash" in text or "error" in text or "timeout" in text:
        category, severity = "bug", 3 if "crash" in text else 2
    elif "how do i" in text or "?" in text:
        category, severity = "question", 1
    else:
        category, severity = "feature", 1
    return json.dumps({"category": category, "severity": severity, "duplicate_of": "none"})


def stub_actor(ctx, clean: Clean) -> dict:
    """行动者：有写权限，但只看得到 Clean 数据，看不到 issue 正文。"""
    data = clean.data
    if data["duplicate_of"] != "none":
        action = f"close_duplicate:{data['duplicate_of']}"
    elif data["category"] == "spam":
        action = "label:spam"
    elif data["severity"] >= 3:
        action = "escalate_human"
    else:
        action = f"label:{data['category']}"
    ctx.use("write", f"{clean.source_id}:{action}")
    return {"id": clean.source_id, "action": action}


READER = AgentSpec("reader", stub_reader, capabilities=frozenset({"read"}), reads_untrusted=True, model="stub-small", isolation="worktree")
ACTOR = AgentSpec("actor", stub_actor, capabilities=frozenset({"read", "write"}), accepts_clean_only=True)


def dedupe(items: list[tuple[dict, Clean]]) -> list[Clean]:
    """代码节点：有唯一正确答案的步骤不交给模型。按规范化标题去重，保留最先出现的。"""
    seen: dict[str, str] = {}
    out: list[Clean] = []
    for issue, clean in items:
        key = " ".join(issue["title"].lower().split())
        if key in seen:
            data = dict(clean.data)
            data["duplicate_of"] = seen[key]
            clean = Clean(source_id=clean.source_id, data=data)
        else:
            seen[key] = issue["id"]
        out.append(clean)
    return out


def run(issues: list[dict], budget: int | None = None, checkpoint: str | None = None) -> dict:
    wf = Workflow(budget=budget, checkpoint=checkpoint)
    quarantine = Quarantine(READER, SCHEMA)

    # 阶段 1：每个条目独立、并行地走「读取 + 校验」
    stage1 = wf.pipeline(
        issues,
        [lambda issue: (issue, quarantine.read(wf, issue["id"], issue))],
    )
    ok_items, escalated = [], []
    for issue, out in zip(issues, stage1):
        if out.ok:
            ok_items.append(out.value)
        else:
            escalated.append({"id": issue["id"], "reason": out.error_type, "detail": out.error})

    # 阶段 2：屏障之后用代码做去重，再扇出给行动者
    cleaned = dedupe(ok_items)
    acted = wf.parallel([lambda c=c: wf.agent(ACTOR, c) for c in cleaned])
    actions = [o.value for o in acted if o.ok]
    escalated += [{"id": c.source_id, "reason": o.error_type, "detail": o.error} for c, o in zip(cleaned, acted) if not o.ok]

    return {
        "actions": sorted(actions, key=lambda a: a["id"]),
        "escalated": sorted(escalated, key=lambda e: e["id"]),
        "by_category": dict(Counter(c.data["category"] for c in cleaned)),
        "denied_attempts": wf.count("denied"),
        "rejected_outputs": wf.count("rejected"),
        "spent": wf.spent,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--issues", required=True)
    ap.add_argument("--budget", type=int)
    ap.add_argument("--checkpoint")
    args = ap.parse_args(argv)
    issues = json.loads(Path(args.issues).read_text(encoding="utf-8"))
    report = run(issues, budget=args.budget, checkpoint=args.checkpoint)
    json.dump(report, sys.stdout, ensure_ascii=False, indent=2)
    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
