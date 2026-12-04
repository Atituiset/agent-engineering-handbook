"""分层评审门禁的自测：证据、轮次、路径批准、事故评测集。

    python -m unittest discover -s tests -v      （在 examples/review-gates 目录下）
"""
from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from paths import match_glob  # noqa: E402
from review_cycle import decide  # noqa: E402
from risk_approve import classify, evaluate as eval_risk  # noqa: E402
from score_review import load_jsonl, score  # noqa: E402

PY = sys.executable


def run(*args: str, cwd: Path = ROOT) -> subprocess.CompletedProcess[str]:
    return subprocess.run([PY, *args], cwd=cwd, capture_output=True, text=True, timeout=60)


def load(proc: subprocess.CompletedProcess[str]) -> dict:
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise AssertionError(f"stdout 不是 JSON ({exc}): {proc.stdout!r}\nstderr={proc.stderr!r}") from exc


class GlobTest(unittest.TestCase):
    def test_patterns(self):
        self.assertTrue(match_glob("docs/a.md", "docs/**"))
        self.assertTrue(match_glob("docs/handbook/x.md", "docs/**"))
        self.assertTrue(match_glob("README.md", "*.md"))
        self.assertTrue(match_glob("docs/a.md", "**/*.md"))
        self.assertTrue(match_glob(".github/workflows/ci.yml", ".github/workflows/**"))
        self.assertTrue(match_glob("src/auth/session.py", "**/auth/**"))
        self.assertFalse(match_glob("src/app.py", "docs/**"))
        self.assertFalse(match_glob("src/auth.py", "**/auth/**"))
        self.assertTrue(match_glob(".github/CODEOWNERS", ".github/CODEOWNERS"))


class EvidenceGateTest(unittest.TestCase):
    def _run(self, name: str) -> subprocess.CompletedProcess[str]:
        base = Path("fixtures/evidence") / name
        return run(
            "evidence_gate.py",
            "--repo",
            str(base),
            "--plan",
            str(base / "plan.json"),
            "--evidence",
            str(base / "evidence.json"),
            "--changed-files",
            str(base / "changed.txt"),
        )

    def test_pass(self):
        proc = self._run("pass")
        data = load(proc)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertTrue(data["ok"])
        self.assertEqual(data["errors"], [])

    def test_reject_soft_evidence(self):
        proc = self._run("fail_soft")
        data = load(proc)
        self.assertNotEqual(proc.returncode, 0)
        self.assertFalse(data["ok"])
        blob = " ".join(data["errors"])
        self.assertIn("看起来不错", blob)

    def test_reject_scope_creep(self):
        proc = self._run("fail_scope")
        data = load(proc)
        self.assertNotEqual(proc.returncode, 0)
        self.assertTrue(any("extra.py" in e for e in data["errors"]))

    def test_reject_claim_without_line(self):
        proc = self._run("fail_claim")
        data = load(proc)
        self.assertNotEqual(proc.returncode, 0)
        self.assertTrue(any("file" in e and "line" in e for e in data["errors"]))

    def test_reject_failing_command(self):
        proc = self._run("fail_command")
        data = load(proc)
        self.assertNotEqual(proc.returncode, 0)
        self.assertTrue(any("退出码" in e for e in data["errors"]))


class ReviewCycleTest(unittest.TestCase):
    def setUp(self):
        self.config = json.loads((ROOT / "templates/review-cycle.json").read_text())

    def test_before_limit_is_full(self):
        proc = run(
            "review_cycle.py",
            "--config",
            "templates/review-cycle.json",
            "--state",
            "fixtures/cycle/state_round2.json",
        )
        data = load(proc)
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(data["action"], "continue")
        self.assertEqual(data["review_scope"], "full")
        self.assertEqual(data["completed_rounds"], 2)

    def test_at_limit_requires_replan(self):
        proc = run(
            "review_cycle.py",
            "--config",
            "templates/review-cycle.json",
            "--state",
            "fixtures/cycle/state_round3.json",
        )
        data = load(proc)
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(data["action"], "reevaluate_approach")
        self.assertEqual(data["review_scope"], "new_diff_only")
        self.assertEqual(data["completed_rounds"], 3)

    def test_same_diff_warns(self):
        verdict = decide(
            self.config,
            {
                "current_diff_hash": "same",
                "previous_diff_hash": "same",
                "rounds": [{"id": 1, "diff_hash": "same"}],
            },
        )
        self.assertEqual(verdict["action"], "continue")
        self.assertTrue(verdict["warnings"])


class RiskApproveTest(unittest.TestCase):
    def setUp(self):
        self.rules = json.loads((ROOT / "templates/risk-rules.json").read_text())

    def test_docs_are_low(self):
        cls = classify(["docs/handbook/06-review-collaboration.md"], self.rules)
        self.assertEqual(cls["tier"], "low")
        self.assertEqual(cls["required_humans"], 0)
        proc = run(
            "risk_approve.py",
            "--rules",
            "templates/risk-rules.json",
            "--pr",
            "fixtures/risk/pr_docs.json",
        )
        data = load(proc)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertTrue(data["ok"])
        self.assertEqual(data["tier"], "low")

    def test_bot_approval_does_not_count(self):
        proc = run(
            "risk_approve.py",
            "--rules",
            "templates/risk-rules.json",
            "--pr",
            "fixtures/risk/pr_medium_bot_only.json",
        )
        data = load(proc)
        self.assertNotEqual(proc.returncode, 0)
        self.assertEqual(data["required_humans"], 1)
        self.assertTrue(any("机器人" in i["reason"] for i in data["ignored_approvals"]))

    def test_medium_human_passes(self):
        proc = run(
            "risk_approve.py",
            "--rules",
            "templates/risk-rules.json",
            "--pr",
            "fixtures/risk/pr_medium_human.json",
        )
        data = load(proc)
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertTrue(data["ok"])

    def test_high_needs_two(self):
        one = load(
            run(
                "risk_approve.py",
                "--rules",
                "templates/risk-rules.json",
                "--pr",
                "fixtures/risk/pr_high_one_human.json",
            )
        )
        self.assertFalse(one["ok"])
        self.assertEqual(one["tier"], "high")
        self.assertEqual(one["required_humans"], 2)
        two = load(
            run(
                "risk_approve.py",
                "--rules",
                "templates/risk-rules.json",
                "--pr",
                "fixtures/risk/pr_high_two_humans.json",
            )
        )
        self.assertTrue(two["ok"])
        self.assertEqual(two["files"][0]["file"], ".github/workflows/ci.yml")

    def test_agent_pr_requires_operator(self):
        missing = load(
            run(
                "risk_approve.py",
                "--rules",
                "templates/risk-rules.json",
                "--pr",
                "fixtures/risk/pr_agent_without_operator.json",
            )
        )
        self.assertFalse(missing["ok"])
        self.assertTrue(any("操作者" in e for e in missing["errors"]))
        present = load(
            run(
                "risk_approve.py",
                "--rules",
                "templates/risk-rules.json",
                "--pr",
                "fixtures/risk/pr_agent_with_operator.json",
            )
        )
        self.assertTrue(present["ok"], present)

    def test_stale_approval(self):
        proc = run(
            "risk_approve.py",
            "--rules",
            "templates/risk-rules.json",
            "--pr",
            "fixtures/risk/pr_stale_approval.json",
        )
        data = load(proc)
        self.assertNotEqual(proc.returncode, 0)
        self.assertTrue(any("过期" in i["reason"] for i in data["ignored_approvals"]))


class ScoreReviewTest(unittest.TestCase):
    def test_good_findings(self):
        proc = run(
            "score_review.py",
            "--cases",
            "fixtures/evals/cases.jsonl",
            "--findings",
            "fixtures/evals/findings_good.jsonl",
        )
        data = load(proc)
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(data["defect_total"], 2)
        self.assertEqual(data["defect_hits"], 2)
        self.assertEqual(data["recall"], 1.0)
        self.assertEqual(data["false_positive_rate"], 0.0)

    def test_noisy_findings(self):
        proc = run(
            "score_review.py",
            "--cases",
            "fixtures/evals/cases.jsonl",
            "--findings",
            "fixtures/evals/findings_noisy.jsonl",
        )
        data = load(proc)
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(data["defect_hits"], 1)
        self.assertEqual(data["recall"], 0.5)
        self.assertEqual(data["clean_flagged"], 1)
        self.assertEqual(data["false_positive_rate"], 0.5)

    def test_line_window(self):
        cases = load_jsonl(ROOT / "fixtures/evals/cases.jsonl")
        # inc-001 缺陷在 88 行，命中窗口默认 ±3，90 行算命中；窗口为 0 则不算
        findings = [
            {
                "case_id": "inc-001",
                "findings": [{"file": "src/auth.py", "line": 90}],
            }
        ]
        tight = score(cases[:1], findings, window=0)
        self.assertEqual(tight["defect_hits"], 0)
        wide = score(cases[:1], findings, window=3)
        self.assertEqual(wide["defect_hits"], 1)


if __name__ == "__main__":
    unittest.main()
