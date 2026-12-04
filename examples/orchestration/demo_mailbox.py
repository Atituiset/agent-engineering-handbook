"""信箱 / 发件箱 / 交接的端到端演示：崩溃、改派、过期 worker、交接。

用法：
  python demo_mailbox.py                 # 在临时目录里跑
  python demo_mailbox.py --root ./runtime
输出一份 JSON 摘要。演示失败（任何断言不成立）时以非零状态退出。
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile

from agent_mailbox import Orchestrator, SimulatedCrash


def run(root: str) -> dict:
    orch = Orchestrator(root)
    mb = orch.mailbox

    # 1. 派工，然后在「已投递、未标记」之间崩溃
    orch.create_task("T-0001", "补全 API 文档里缺失的字段说明")
    d1 = orch.dispatch("T-0001", "worker-a")

    def crash(_dispatch_id: str) -> None:
        raise SimulatedCrash("投递后、标记前崩溃")

    crashed = False
    try:
        orch.relay_outbox(after_deliver=crash)
    except SimulatedCrash:
        crashed = True
    assert crashed
    # 2. 重启后重新扫描：消息已经在信箱里，重放不会产生第二份
    orch.relay_outbox()
    replayed_without_duplicate = mb.pending("worker-a") == 1
    assert replayed_without_duplicate, "重放产生了重复消息"

    # 3. worker-a 卡住，协调者改派给 worker-b，生成新的 Dispatch ID
    d2 = orch.redispatch("T-0001", "worker-b")
    orch.relay_outbox()
    msg = mb.receive("worker-b")
    assert msg and msg["dispatch_id"] == d2
    first = orch.accept_result("T-0001", d2, "worker-b", "字段说明已补全，见 docs/api.md")
    mb.ack("worker-b", msg["id"])

    # 4. worker-a 复活，带着旧 ID 回报：被丢弃，不会覆盖 worker-b 的结果
    stale = orch.accept_result("T-0001", d1, "worker-a", "旧结果，不应该被采纳")
    dup = orch.accept_result("T-0001", d2, "worker-b", "同一次派工的重复回报")

    # 5. 点对点问答：worker 之间直接发消息，协调者信箱里什么都没有
    mb.set_status("worker-b", "busy")
    q = mb.send("worker-a", "worker-b", "question", "createdAt 字段的时区是什么？")
    queued_while_busy = mb.receive("worker-b") is None
    mb.set_status("worker-b", "idle")
    question = mb.receive("worker-b")
    mb.send("worker-b", "worker-a", "reply", "UTC", in_reply_to=question["id"])
    mb.ack("worker-b", question["id"])
    reply = mb.receive("worker-a")  # worker-a 的信箱里还有一条旧的任务消息 d1，seq 更小，先读它
    mb.ack("worker-a", reply["id"])
    reply = mb.receive("worker-a")

    # 6. 交接：worker-a 做了一半，把任务连同记录交给 worker-b
    orch.create_task("T-0002", "把配置加载迁移到新的校验库")
    orch.dispatch("T-0002", "worker-a")
    orch.relay_outbox()
    h = orch.handoff(
        "T-0002",
        "worker-a",
        "worker-b",
        summary="配置解析已迁移，错误信息还没改",
        done=["迁移 loader.py", "旧测试全部通过"],
        open_questions=["错误信息要不要保持向后兼容"],
        artifacts=["src/loader.py", "notes/migration.md"],
    )
    orch.relay_outbox()
    handoff_msg = [m for m in [mb.receive("worker-b")] if m][0]
    late = orch.accept_result("T-0002", "T-0002.d1", "worker-a", "交出去以后又回报")

    state = orch.store.read()
    summary = {
        "t1": {"status": state["tasks"]["T-0001"]["status"], "result": state["tasks"]["T-0001"]["result"], "dispatches": [d1, d2]},
        "results": {"worker-b": first, "stale_worker-a": stale, "duplicate": dup},
        "crash_replayed_without_duplicate": replayed_without_duplicate,
        "queued_while_busy": queued_while_busy,
        "reply": {"in_reply_to": reply["in_reply_to"], "body": reply["body"], "question_id": q},
        "coordinator_inbox": mb.pending("orchestrator"),
        "t2": {"new_dispatch": h, "handoff_in_message": bool(handoff_msg.get("handoff")), "late_report": late},
    }
    assert summary["results"] == {"worker-b": "accepted", "stale_worker-a": "stale", "duplicate": "duplicate"}
    assert summary["t1"]["result"].startswith("字段说明已补全")
    assert summary["t2"]["late_report"] == "stale"
    return summary


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root")
    args = ap.parse_args(argv)
    if args.root:
        summary = run(args.root)
    else:
        with tempfile.TemporaryDirectory() as tmp:
            summary = run(tmp)
    json.dump(summary, sys.stdout, ensure_ascii=False, indent=2)
    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
