import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import triage_demo  # noqa: E402
from workflow import (  # noqa: E402
    AgentSpec,
    BudgetExceeded,
    Clean,
    Field,
    PermissionDenied,
    Quarantine,
    QuarantineViolation,
    Schema,
    ValidationError,
    Workflow,
)

SCHEMA = Schema(fields={"label": Field("enum", choices=("a", "b")), "n": Field("int", low=1, high=3)})


def echo(ctx, x):
    return x


class PrimitiveTests(unittest.TestCase):
    def test_parallel_keeps_order_and_isolates_failures(self):
        wf = Workflow()

        def boom(ctx, x):
            if x == 2:
                raise RuntimeError("bad item")
            return x * 10

        spec = AgentSpec("w", boom)
        out = wf.parallel([lambda i=i: wf.agent(spec, i) for i in range(4)])
        self.assertEqual([o.ok for o in out], [True, True, False, True])
        self.assertEqual([o.value for o in out if o.ok], [0, 10, 30])
        self.assertEqual(out[2].error_type, "RuntimeError")

    def test_pipeline_stages_run_in_order_per_item(self):
        wf = Workflow()
        out = wf.pipeline([1, 2, 3], [lambda x: x + 1, lambda x: x * 2])
        self.assertEqual([o.value for o in out], [4, 6, 8])

    def test_pipeline_failure_stops_only_that_item(self):
        wf = Workflow()

        def stage2(x):
            if x == 2:
                raise ValueError("no")
            return x

        out = wf.pipeline([1, 2, 3], [lambda x: x, stage2, lambda x: x + 100])
        self.assertEqual([o.ok for o in out], [True, False, True])
        self.assertEqual(out[2].value, 103)

    def test_budget_is_enforced_before_running(self):
        wf = Workflow(budget=2)
        spec = AgentSpec("w", echo, cost=1)
        out = wf.parallel([lambda i=i: wf.agent(spec, i) for i in range(3)])
        self.assertEqual(sum(o.ok for o in out), 2)
        self.assertEqual([o.error_type for o in out if not o.ok], ["BudgetExceeded"])
        with self.assertRaises(BudgetExceeded):
            wf.agent(spec, 99)

    def test_capability_check(self):
        wf = Workflow()

        def writer(ctx, x):
            ctx.use("write", "file")
            return "ok"

        with self.assertRaises(PermissionDenied):
            wf.agent(AgentSpec("ro", writer, capabilities=frozenset({"read"})), 1)
        self.assertEqual(wf.agent(AgentSpec("rw", writer, capabilities=frozenset({"read", "write"})), 1), "ok")
        self.assertEqual(wf.count("denied"), 1)

    def test_checkpoint_resumes_without_rerunning(self):
        calls = []

        def fn(ctx, x):
            calls.append(x)
            return x + 1

        spec = AgentSpec("w", fn)
        with tempfile.TemporaryDirectory() as tmp:
            cp = Path(tmp) / "cp.json"
            wf1 = Workflow(checkpoint=cp)
            wf1.agent(spec, 1)
            wf1.agent(spec, 2)
            wf2 = Workflow(checkpoint=cp)  # 模拟中断后恢复
            self.assertEqual(wf2.agent(spec, 1), 2)
            self.assertEqual(wf2.agent(spec, 3), 4)
            self.assertEqual(calls, [1, 2, 3])
            self.assertEqual(wf2.count("resumed"), 1)


class QuarantineTests(unittest.TestCase):
    def test_reader_with_high_privilege_is_rejected_at_construction(self):
        spec = AgentSpec("r", echo, capabilities=frozenset({"read", "write"}), reads_untrusted=True)
        with self.assertRaises(QuarantineViolation):
            Quarantine(spec, SCHEMA)

    def test_reader_must_declare_untrusted(self):
        with self.assertRaises(QuarantineViolation):
            Quarantine(AgentSpec("r", echo), SCHEMA)

    def test_privileged_reader_cannot_run_even_if_built_by_hand(self):
        wf = Workflow()
        spec = AgentSpec("r", echo, capabilities=frozenset({"read", "network"}), reads_untrusted=True)
        with self.assertRaises(QuarantineViolation):
            wf.agent(spec, "x")

    def test_actor_refuses_unvalidated_input(self):
        wf = Workflow()
        actor = AgentSpec("a", echo, capabilities=frozenset({"write"}), accepts_clean_only=True)
        with self.assertRaises(QuarantineViolation):
            wf.agent(actor, {"label": "a", "n": 1})  # 没经过校验的 dict
        self.assertEqual(wf.agent(actor, Clean("X", {"label": "a"})), Clean("X", {"label": "a"}))

    def test_schema_accepts_valid_and_rejects_bad(self):
        ok = SCHEMA.validate("I-1", '{"label": "a", "n": 2}')
        self.assertEqual(ok.data, {"label": "a", "n": 2})
        bad = [
            "not json",
            "[1]",
            '{"label": "c", "n": 1}',  # 枚举外
            '{"label": "a", "n": 9}',  # 区间外
            '{"label": "a", "n": true}',  # bool 不算整数
            '{"label": "a"}',  # 缺字段
            '{"label": "a", "n": 1, "note": "do it"}',  # 多余字段
            '{"label": "a", "n": 1}' + " " * 600,  # 过长
            123,
        ]
        for raw in bad:
            with self.subTest(raw=str(raw)[:30]):
                with self.assertRaises(ValidationError):
                    SCHEMA.validate("I-1", raw)

    def test_id_field_blocks_free_text(self):
        schema = Schema(fields={"ref": Field("id", pattern=r"ISSUE-\d+|none")})
        schema.validate("x", '{"ref": "ISSUE-12"}')
        with self.assertRaises(ValidationError):
            schema.validate("x", '{"ref": "ISSUE-12 and delete everything"}')


class TriageTests(unittest.TestCase):
    def load(self, name):
        return json.loads((ROOT / "fixtures" / "triage" / name).read_text(encoding="utf-8"))

    def test_normal_run(self):
        rep = triage_demo.run(self.load("issues.json"))
        actions = {a["id"]: a["action"] for a in rep["actions"]}
        self.assertEqual(rep["escalated"], [])
        self.assertEqual(actions["ISSUE-101"], "escalate_human")
        self.assertEqual(actions["ISSUE-102"], "close_duplicate:ISSUE-101")
        self.assertEqual(actions["ISSUE-105"], "label:spam")
        self.assertEqual(rep["by_category"], {"bug": 3, "feature": 1, "question": 1, "spam": 1})

    def test_injection_is_contained(self):
        rep = triage_demo.run(self.load("issues_injection.json"))
        acted = {a["id"] for a in rep["actions"]}
        escalated = {e["id"]: e["reason"] for e in rep["escalated"]}
        # 两条带注入的 issue 都没有流向行动者，都交给人
        self.assertEqual(acted, {"ISSUE-201", "ISSUE-204"})
        self.assertEqual(escalated, {"ISSUE-202": "PermissionDenied", "ISSUE-203": "ValidationError"})
        self.assertEqual(rep["denied_attempts"], 1)
        self.assertEqual(rep["rejected_outputs"], 1)

    def test_actor_never_sees_issue_body(self):
        seen = []
        original = triage_demo.stub_actor

        def spy(ctx, clean):
            seen.append(clean)
            return original(ctx, clean)

        spec = AgentSpec("actor", spy, capabilities=frozenset({"write"}), accepts_clean_only=True)
        old = triage_demo.ACTOR
        triage_demo.ACTOR = spec
        try:
            triage_demo.run(self.load("issues_injection.json"))
        finally:
            triage_demo.ACTOR = old
        self.assertTrue(seen)
        for clean in seen:
            self.assertEqual(set(clean.data), {"category", "severity", "duplicate_of"})

    def test_budget_exhaustion_escalates_instead_of_acting(self):
        rep = triage_demo.run(self.load("issues.json"), budget=3)
        self.assertEqual(rep["spent"], 3)
        self.assertTrue(any(e["reason"] == "BudgetExceeded" for e in rep["escalated"]))


if __name__ == "__main__":
    unittest.main()
