"""散文盘点与事先登记的中位数删减规则。夹具是编的，不代表任何真实评测。"""

from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from prose_audit import (  # noqa: E402
    AuditError,
    evaluate_prune,
    inventory,
    is_agent_facing,
    load_claims,
    median,
)

FIXTURES = ROOT / "fixtures"
SAMPLE = FIXTURES / "sample-repo"


def scores(margin, groups):
    return {
        "margin": margin,
        "order": list(groups),
        "conditions": {name: {"scores": values} for name, values in groups.items()},
    }


class InventoryTests(unittest.TestCase):
    def test_matcher_ignores_ordinary_source_and_readme(self):
        self.assertTrue(is_agent_facing(Path("AGENTS.md")))
        self.assertTrue(is_agent_facing(Path("skills/review/SKILL.md")))
        self.assertTrue(is_agent_facing(Path(".cursor/rules/style.md")))
        self.assertTrue(is_agent_facing(Path("docs/architecture.md")))
        self.assertFalse(is_agent_facing(Path("src/app.py")))
        self.assertFalse(is_agent_facing(Path("README.md")))
        self.assertFalse(is_agent_facing(Path("docs/readme.md")))

    def test_fixture_lists_byte_sizes_and_does_not_invent_classes(self):
        report = inventory(SAMPLE, load_claims(FIXTURES / "claims.json"))
        paths = [item["path"] for item in report["files"]]
        self.assertEqual(
            paths,
            [
                ".cursor/rules/style.md",
                "AGENTS.md",
                "docs/architecture.md",
                "skills/review/SKILL.md",
            ],
        )
        self.assertNotIn("src/app.py", paths)
        self.assertNotIn("README.md", paths)
        for item in report["files"]:
            self.assertEqual(item["bytes"], (SAMPLE / item["path"]).stat().st_size)
            self.assertGreater(item["bytes"], 0)
        agents = next(item for item in report["files"] if item["path"] == "AGENTS.md")
        text = (SAMPLE / "AGENTS.md").read_text(encoding="utf-8")
        self.assertNotEqual(agents["bytes"], len(text))
        self.assertEqual(agents["bytes"], len(text.encode("utf-8")))
        arch = next(item for item in report["files"] if item["path"] == "docs/architecture.md")
        self.assertEqual(arch["claims"], [])
        self.assertFalse(arch["classified"])
        self.assertEqual(report["unclassified_files"], 1)
        self.assertEqual(report["claim_counts"]["restates_code"], 2)
        self.assertEqual(report["claim_counts"]["mechanically_enforceable"], 1)
        self.assertEqual(report["claim_counts"]["irreducible_judgment"], 1)
        self.assertEqual(report["total_bytes"], sum(item["bytes"] for item in report["files"]))

    def test_without_claims_every_file_stays_unclassified(self):
        report = inventory(SAMPLE, {})
        self.assertEqual(report["unclassified_files"], report["file_count"])
        self.assertTrue(all(item["claims"] == [] for item in report["files"]))
        self.assertEqual(sum(report["claim_counts"].values()), 0)

    def test_unknown_class_is_rejected(self):
        with self.assertRaises(AuditError):
            load_claims_from({"AGENTS.md": [{"id": "x", "class": "vibes"}]})

    def test_claim_for_a_missing_file_is_rejected(self):
        with self.assertRaises(AuditError):
            inventory(SAMPLE, {"nope.md": [{"id": "x", "class": "restates_code"}]})


class PruneTests(unittest.TestCase):
    def test_median_odd_and_even(self):
        self.assertEqual(median([10, 12, 11]), 11)
        self.assertEqual(median([1, 2, 3, 4]), 2.5)

    def test_drop_unless_median_margin_is_met(self):
        dropped = evaluate_prune(scores(2, {"A": [10, 11, 12], "B": [10, 11, 11]}))
        self.assertEqual(dropped["decisions"][0]["delta"], 0)
        self.assertEqual(dropped["decisions"][0]["decision"], "drop")
        self.assertEqual(dropped["drop"], ["A"])
        self.assertEqual(dropped["baseline"], "B")

        exact = evaluate_prune(scores(2, {"A": [12, 12, 12], "B": [10, 10, 10]}))
        self.assertEqual(exact["decisions"][0]["delta"], 2)
        self.assertEqual(exact["decisions"][0]["decision"], "keep")
        self.assertEqual(exact["keep"], ["A"])

        short = evaluate_prune(scores(2, {"A": [11.9, 11.9, 11.9], "B": [10, 10, 10]}))
        self.assertLess(short["decisions"][0]["delta"], 2)
        self.assertEqual(short["drop"], ["A"])

    def test_layers_are_judged_against_the_next_smaller_set(self):
        report = evaluate_prune(json.loads((FIXTURES / "scores.json").read_text(encoding="utf-8")))
        self.assertEqual(report["margin"], 2)
        self.assertEqual([(item["larger"], item["decision"], item["delta"]) for item in report["decisions"]], [("A", "drop", 0), ("B", "drop", 1)])
        self.assertEqual(report["baseline"], "C")
        self.assertEqual(report["keep"], [])
        self.assertEqual(report["drop"], ["A", "B"])

    def test_a_layer_can_stay_while_a_larger_one_drops(self):
        report = evaluate_prune(
            scores(2, {"A": [10, 10, 10], "B": [14, 14, 14], "C": [10, 10, 10]})
        )
        self.assertEqual(report["drop"], ["A"])
        self.assertEqual(report["keep"], ["B"])
        self.assertEqual(report["baseline"], "C")

    def test_margin_must_be_pre_registered(self):
        with self.assertRaises(AuditError):
            evaluate_prune({"order": ["A", "B"], "conditions": {"A": {"scores": [1]}, "B": {"scores": [1]}}})

    def test_negative_margin_is_rejected(self):
        with self.assertRaises(AuditError):
            evaluate_prune(scores(-1, {"A": [3, 3, 3], "B": [1, 1, 1]}))

    def test_missing_condition_is_rejected(self):
        with self.assertRaises(AuditError):
            evaluate_prune({"margin": 2, "order": ["A", "B"], "conditions": {"A": {"scores": [1]}}})


class CliTests(unittest.TestCase):
    def test_inventory_and_prune_commands(self):
        inventory_run = subprocess.run(
            [sys.executable, str(ROOT / "inventory.py")],
            cwd=ROOT,
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(inventory_run.returncode, 0, inventory_run.stderr)
        self.assertIn("AGENTS.md", inventory_run.stdout)
        self.assertIn("unclassified_files=1", inventory_run.stdout)
        self.assertNotIn("src/app.py", inventory_run.stdout)
        self.assertIn("restates_code=2", inventory_run.stdout)

        prune_run = subprocess.run(
            [sys.executable, str(ROOT / "prune.py")],
            cwd=ROOT,
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(prune_run.returncode, 0, prune_run.stderr)
        self.assertIn("margin 2 (pre-registered)", prune_run.stdout)
        self.assertIn("A vs B  median 11 vs 11  delta 0  drop A", prune_run.stdout)
        self.assertIn("B vs C  median 11 vs 10  delta 1  drop B", prune_run.stdout)
        self.assertIn("baseline C", prune_run.stdout)
        self.assertIn("keep -", prune_run.stdout)
        self.assertIn("drop A, B", prune_run.stdout)


def load_claims_from(raw: dict) -> dict:
    path = FIXTURES / "_tmp_claims.json"
    path.write_text(json.dumps(raw), encoding="utf-8")
    try:
        return load_claims(path)
    finally:
        path.unlink()


if __name__ == "__main__":
    unittest.main()
