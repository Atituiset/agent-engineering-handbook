import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import demo_mailbox  # noqa: E402
from agent_mailbox import Orchestrator, SimulatedCrash, TaskError  # noqa: E402
from handoff import HandoffError, ThreadTable, validate_record  # noqa: E402


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.orch = Orchestrator(self._tmp.name)
        self.mb = self.orch.mailbox


class OutboxTests(Base):
    def test_dispatch_writes_state_and_outbox_together(self):
        self.orch.create_task("T-1", "do it")
        d = self.orch.dispatch("T-1", "a")
        st = self.orch.store.read()
        self.assertEqual(d, "T-1.d1")
        self.assertEqual(st["tasks"]["T-1"]["current_dispatch"], d)
        self.assertEqual(st["outbox"][d]["status"], "pending")
        self.assertEqual(self.mb.pending("a"), 0)  # 还没有投递，投递由 relay 负责

    def test_failed_transaction_changes_nothing(self):
        self.orch.create_task("T-1", "do it")
        with self.assertRaises(TaskError):
            with self.orch.store.transaction() as st:
                st["tasks"]["T-1"]["status"] = "broken"
                raise TaskError("rollback")
        self.assertEqual(self.orch.store.read()["tasks"]["T-1"]["status"], "queued")

    def test_crash_between_deliver_and_mark_is_replayed_without_duplicate(self):
        self.orch.create_task("T-1", "do it")
        d = self.orch.dispatch("T-1", "a")

        def crash(_):
            raise SimulatedCrash()

        with self.assertRaises(SimulatedCrash):
            self.orch.relay_outbox(after_deliver=crash)
        self.assertEqual(self.orch.store.read()["outbox"][d]["status"], "pending")
        self.assertEqual(self.mb.pending("a"), 1)
        self.assertEqual(self.orch.relay_outbox(), [d])  # 重启后重投
        self.assertEqual(self.mb.pending("a"), 1)  # 没有第二份
        self.assertEqual(self.orch.store.read()["outbox"][d]["status"], "delivered")
        self.assertEqual(self.orch.relay_outbox(), [])  # 已投递的不再扫描

    def test_replay_after_ack_does_not_resurrect_message(self):
        self.orch.create_task("T-1", "do it")
        d = self.orch.dispatch("T-1", "a")
        with self.assertRaises(SimulatedCrash):
            self.orch.relay_outbox(after_deliver=lambda _: (_ for _ in ()).throw(SimulatedCrash()))
        msg = self.mb.receive("a")
        self.mb.ack("a", msg["id"])  # worker 已经处理完
        self.orch.relay_outbox()  # 发件箱仍把它当作 pending，重投
        self.assertEqual(self.mb.pending("a"), 0)
        self.assertIsNone(self.mb.receive("a"))

    def test_dispatch_twice_is_refused_but_done_task_cannot_be_redispatched(self):
        self.orch.create_task("T-1", "x")
        d = self.orch.dispatch("T-1", "a")
        with self.assertRaises(TaskError):
            self.orch.dispatch("T-1", "b")
        self.orch.accept_result("T-1", d, "a", "ok")
        with self.assertRaises(TaskError):
            self.orch.redispatch("T-1", "b")


class DispatchIdTests(Base):
    def test_stale_worker_cannot_overwrite_new_result(self):
        self.orch.create_task("T-1", "x")
        d1 = self.orch.dispatch("T-1", "a")
        d2 = self.orch.redispatch("T-1", "b")
        self.assertNotEqual(d1, d2)
        self.assertEqual(self.orch.accept_result("T-1", d2, "b", "new"), "accepted")
        self.assertEqual(self.orch.accept_result("T-1", d1, "a", "old"), "stale")
        task = self.orch.store.read()["tasks"]["T-1"]
        self.assertEqual(task["result"], "new")
        self.assertIn("stale_rejected", [h["event"] for h in task["history"]])

    def test_stale_report_before_new_one_arrives_is_also_rejected(self):
        self.orch.create_task("T-1", "x")
        d1 = self.orch.dispatch("T-1", "a")
        d2 = self.orch.redispatch("T-1", "b")
        self.assertEqual(self.orch.accept_result("T-1", d1, "a", "old"), "stale")
        self.assertEqual(self.orch.store.read()["tasks"]["T-1"]["status"], "dispatched")
        self.assertEqual(self.orch.accept_result("T-1", d2, "b", "new"), "accepted")

    def test_duplicate_report_is_idempotent(self):
        self.orch.create_task("T-1", "x")
        d = self.orch.dispatch("T-1", "a")
        self.assertEqual(self.orch.accept_result("T-1", d, "a", "r"), "accepted")
        before = self.orch.store.read()["tasks"]["T-1"]
        self.assertEqual(self.orch.accept_result("T-1", d, "a", "r2"), "duplicate")
        self.assertEqual(self.orch.store.read()["tasks"]["T-1"], before)

    def test_redispatch_supersedes_undelivered_outbox_entry(self):
        self.orch.create_task("T-1", "x")
        d1 = self.orch.dispatch("T-1", "a")
        d2 = self.orch.redispatch("T-1", "b")  # d1 还没投出去
        self.assertEqual(self.orch.relay_outbox(), [d2])
        self.assertEqual(self.mb.pending("a"), 0)
        self.assertEqual(self.mb.pending("b"), 1)
        self.assertEqual(self.orch.store.read()["outbox"][d1]["status"], "superseded")


class MailboxTests(Base):
    def test_busy_recipient_queues_messages(self):
        self.mb.set_status("b", "busy")
        self.mb.send("a", "b", "question", "q1")
        self.assertIsNone(self.mb.receive("b"))
        self.assertEqual(self.mb.pending("b"), 1)
        self.mb.set_status("b", "idle")
        self.assertEqual(self.mb.receive("b")["body"], "q1")

    def test_messages_are_read_in_send_order(self):
        for body in ("one", "two", "three"):
            self.mb.send("a", "b", "question", body)
        got = []
        while (m := self.mb.receive("b")):
            got.append(m["body"])
            self.mb.ack("b", m["id"])
        self.assertEqual(got, ["one", "two", "three"])

    def test_peer_to_peer_does_not_touch_coordinator(self):
        qid = self.mb.send("backend", "docs", "question", "字段名是什么？")
        q = self.mb.receive("docs")
        self.mb.send("docs", "backend", "reply", "user_id", in_reply_to=q["id"])
        r = self.mb.receive("backend")
        self.assertEqual((r["in_reply_to"], r["body"]), (qid, "user_id"))
        self.assertEqual(self.mb.pending("orchestrator"), 0)

    def test_deliver_is_idempotent_by_id(self):
        msg = {"id": "X-1", "seq": 1, "to": "a", "from": "b", "kind": "q", "body": "hi"}
        self.assertTrue(self.mb.deliver(msg))
        self.assertFalse(self.mb.deliver(msg))
        self.assertEqual(self.mb.pending("a"), 1)


class HandoffTests(Base):
    def setUp(self):
        super().setUp()
        self.orch.create_task("T-1", "migrate")
        self.d1 = self.orch.dispatch("T-1", "a")
        self.orch.relay_outbox()

    def args(self, **over):
        base = dict(summary="迁移了一半", done=["loader.py"], open_questions=["兼容性？"], artifacts=["src/loader.py"])
        base.update(over)
        return base

    def test_handoff_creates_new_dispatch_and_carries_record(self):
        d2 = self.orch.handoff("T-1", "a", "b", **self.args())
        self.orch.relay_outbox()
        msg = self.mb.receive("b")
        self.assertEqual(msg["dispatch_id"], d2)
        self.assertEqual(msg["handoff"]["from_agent"], "a")
        self.assertEqual(msg["handoff"]["dispatch_id"], self.d1)  # 记录的是被交出的那次派工
        self.assertEqual(self.orch.accept_result("T-1", self.d1, "a", "late"), "stale")
        self.assertEqual(self.orch.accept_result("T-1", d2, "b", "done"), "accepted")

    def test_only_current_assignee_can_hand_off(self):
        with self.assertRaises(TaskError):
            self.orch.handoff("T-1", "z", "b", **self.args())

    def test_invalid_record_leaves_task_unchanged(self):
        before = self.orch.store.read()["tasks"]["T-1"]
        with self.assertRaises(HandoffError):
            self.orch.handoff("T-1", "a", "b", **self.args(done=[], open_questions=[]))
        self.assertEqual(self.orch.store.read()["tasks"]["T-1"], before)
        self.assertEqual(len(self.orch.store.read()["outbox"]), 1)

    def test_validate_record_rules(self):
        good = {
            "task_id": "T", "dispatch_id": "T.d1", "from_agent": "a", "to_agent": "b",
            "summary": "s", "done": ["x"], "open_questions": [], "artifacts": ["a/b.py"],
        }
        validate_record(dict(good))
        for patch in (
            {"to_agent": "a"},
            {"summary": "  "},
            {"artifacts": ["/etc/passwd"]},
            {"artifacts": ["../x"]},
            {"done": "x"},
        ):
            with self.subTest(patch=patch):
                with self.assertRaises(HandoffError):
                    validate_record({**good, **patch})
        with self.assertRaises(HandoffError):
            validate_record({k: v for k, v in good.items() if k != "summary"})


class ThreadTableTests(unittest.TestCase):
    def test_switching_back_only_replays_missing_turns(self):
        t = ThreadTable()
        for i in range(1, 4):
            self.assertEqual(t.begin_turn("codex"), [])  # 自己刚答完，没有缺的轮次
            t.finish_turn("codex", f"p{i}", f"r{i}", session_id="codex-s1")
        # 第 4、5 轮切到 claude：它是新 harness，需要补齐前 3 轮
        self.assertEqual([x["turn"] for x in t.begin_turn("claude")], ["1", "2", "3"])
        t.finish_turn("claude", "p4", "r4")
        self.assertEqual([x["turn"] for x in t.begin_turn("claude")], [])
        t.finish_turn("claude", "p5", "r5")
        # 第 6 轮切回 codex：它只同步到第 3 轮，只缺 4、5
        self.assertEqual([x["turn"] for x in t.begin_turn("codex")], ["4", "5"])
        self.assertEqual(t.providers["codex"].session_id, "codex-s1")  # 复用原会话，没有新开
        t.finish_turn("codex", "p6", "r6")
        self.assertEqual(t.providers["codex"].synced_turn, 6)
        # 第 7 轮切回 claude：它只同步到第 5 轮，只缺第 6
        self.assertEqual([x["turn"] for x in t.begin_turn("claude")], ["6"])


class DemoTests(unittest.TestCase):
    def test_demo_runs_and_asserts(self):
        with tempfile.TemporaryDirectory() as tmp:
            s = demo_mailbox.run(tmp)
        self.assertEqual(s["results"], {"worker-b": "accepted", "stale_worker-a": "stale", "duplicate": "duplicate"})
        self.assertTrue(s["crash_replayed_without_duplicate"])
        self.assertEqual(s["coordinator_inbox"], 0)
        json.dumps(s)


if __name__ == "__main__":
    unittest.main()
