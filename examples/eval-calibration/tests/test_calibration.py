"""判分、两次判分、排名和留出集选择效应的自测。夹具是编的。"""

from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from calibration import (  # noqa: E402
    CAVEAT,
    CalibrationError,
    attempt_label,
    build_report,
    grade_agreement,
    grade_twice,
    label_verifier,
    model_score,
    question_score,
    ranking_check,
    score_attempt,
    selection_report,
    selection_report_from_tasks,
)

FIXTURES = ROOT / "fixtures"


def load(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


class ScoreTests(unittest.TestCase):
    def test_three_labels(self):
        self.assertEqual(score_attempt("correct"), 1.0)
        self.assertEqual(score_attempt("short"), 0.0)
        self.assertEqual(score_attempt("confident_wrong"), -0.5)

    def test_unknown_label(self):
        with self.assertRaises(CalibrationError):
            score_attempt("maybe")

    def test_confident_wrong_scores_below_merely_short(self):
        short = question_score(["correct", "short"])
        wrong = question_score(["correct", "confident_wrong"])
        self.assertEqual(short, 0.5)
        self.assertEqual(wrong, 0.25)
        self.assertLess(wrong, short)

    def test_average_over_eight_attempts(self):
        attempts = ["correct"] * 6 + ["short", "confident_wrong"]
        self.assertEqual(len(attempts), 8)
        self.assertEqual(question_score(attempts, n=8), 5.5 / 8)

    def test_attempt_count_must_match(self):
        with self.assertRaises(CalibrationError):
            question_score(["correct"] * 7, n=8)

    def test_empty_attempts(self):
        with self.assertRaises(CalibrationError):
            question_score([])

    def test_model_score_is_mean_of_question_means(self):
        tasks = [
            {"id": "a", "attempts": {"m": ["correct"] * 8}},
            {"id": "b", "attempts": {"m": ["correct"] * 4 + ["confident_wrong"] * 4}},
        ]
        per_question = [1.0, (4 + 4 * -0.5) / 8]
        self.assertEqual(model_score(tasks, "m", n=8), sum(per_question) / 2)

    def test_tool_calls_do_not_change_the_score(self):
        few = [{"label": "correct", "tool_calls": 5}] * 8
        many = [{"label": "correct", "tool_calls": 40}] * 8
        self.assertEqual(question_score(few, n=8), question_score(many, n=8))
        self.assertEqual(attempt_label({"label": "short", "tool_calls": 99}), "short")


class ConsistencyTests(unittest.TestCase):
    def test_grading_the_same_run_twice_agrees(self):
        run = load("tasks.json")["double_grade_run"]
        report = grade_twice(run, label_verifier)
        self.assertEqual(report["agreement"], 1.0)
        self.assertTrue(report["consistent"])
        self.assertEqual(report["first"], report["second"])
        self.assertEqual(report["matches"], report["n"])

    def test_one_flipped_label_is_not_consistent(self):
        run = [
            {"id": "a", "label": "correct"},
            {"id": "b", "label": "short"},
            {"id": "c", "label": "correct"},
            {"id": "d", "label": "short"},
        ]
        seen: set[str] = set()

        def flaky(item):
            if item["id"] in seen and item["id"] == "c":
                return "confident_wrong"
            seen.add(item["id"])
            return item["label"]

        report = grade_twice(run, flaky)
        self.assertEqual(report["matches"], 3)
        self.assertEqual(report["agreement"], 0.75)
        self.assertFalse(report["consistent"])
        self.assertEqual(report["first"][2], "correct")
        self.assertEqual(report["second"][2], "confident_wrong")

    def test_length_mismatch(self):
        with self.assertRaises(CalibrationError):
            grade_agreement(["correct", "short"], ["correct"])

    def test_empty_run(self):
        with self.assertRaises(CalibrationError):
            grade_twice([], label_verifier)


class RankingTests(unittest.TestCase):
    def test_strong_must_strictly_outrank_weak(self):
        report = ranking_check({"strong": 0.9, "mid": 0.6, "weak": 0.1}, ["strong", "mid", "weak"])
        self.assertTrue(report["ok"])
        self.assertEqual(report["violations"], [])

    def test_tie_fails(self):
        report = ranking_check({"strong": 0.5, "weak": 0.5}, ["strong", "weak"])
        self.assertFalse(report["ok"])
        self.assertEqual(report["violations"][0]["stronger"], "strong")

    def test_inversion_fails(self):
        report = ranking_check({"strong": 0.2, "weak": 0.8}, ["strong", "weak"])
        self.assertFalse(report["ok"])

    def test_missing_model(self):
        with self.assertRaises(CalibrationError):
            ranking_check({"strong": 1.0}, ["strong", "weak"])


class SelectionTests(unittest.TestCase):
    def test_fixture_counts_come_from_flags(self):
        tasks = load("tasks.json")["tasks"]
        report = selection_report_from_tasks(tasks)
        selected = sum(1 for task in tasks if task["selected_because_base_struggled"])
        self.assertEqual(report["held_out"], len(tasks))
        self.assertEqual(report["selected_because_base_struggled"], selected)
        self.assertEqual(report["selected_because_base_struggled"], 3)
        self.assertEqual(report["headroom_fraction"], 3 / 4)
        self.assertIn("不能直接当成在全部生产流量上的提升", report["caveat"])
        self.assertEqual(report["caveat"], CAVEAT)

    def test_reported_headroom_is_the_published_78_of_128(self):
        raw = load("reported_headroom.json")
        report = selection_report(
            held_out=raw["held_out"],
            selected_because_base_struggled=raw["selected_because_base_struggled"],
            source=raw["source"],
            label=raw["label"],
            note=raw["note"],
        )
        self.assertEqual(report["held_out"], 128)
        self.assertEqual(report["selected_because_base_struggled"], 78)
        self.assertEqual(report["headroom_fraction"], 78 / 128)
        self.assertEqual(report["label"], "团队自报")
        self.assertEqual(report["source"], "EV21")

    def test_selected_count_cannot_exceed_held_out(self):
        with self.assertRaises(CalibrationError):
            selection_report(held_out=10, selected_because_base_struggled=11)

    def test_missing_flag(self):
        with self.assertRaises(CalibrationError):
            selection_report_from_tasks([{"id": "q"}])


class ReportTests(unittest.TestCase):
    def test_shipped_fixtures_pass_the_gates(self):
        report = build_report(load("tasks.json"), load("reported_headroom.json"))
        self.assertEqual(report["scores"]["strong"], 0.90625)
        self.assertEqual(report["scores"]["mid"], 0.625)
        self.assertEqual(report["scores"]["weak"], -0.15625)
        self.assertTrue(report["ranking"]["ok"])
        self.assertTrue(report["double_grade"]["consistent"])
        self.assertEqual(report["selection"]["selected_because_base_struggled"], 3)
        self.assertEqual(report["reported_headroom"]["selected_because_base_struggled"], 78)
        self.assertTrue(report["gates"]["ok"])

    def test_cli_prints_agreement_ranking_and_headroom(self):
        completed = subprocess.run(
            [sys.executable, str(ROOT / "report.py")],
            cwd=ROOT,
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        text = completed.stdout
        self.assertIn("strong   0.90625", text)
        self.assertIn("mid      0.625", text)
        self.assertIn("weak     -0.15625", text)
        self.assertIn("ranking strong > mid > weak  ok", text)
        self.assertIn("double_grade agreement=1 (4/4) consistent", text)
        self.assertIn("held_out=4 selected_because_base_struggled=3 fraction=0.75", text)
        self.assertIn("reported EV21 团队自报 held_out=128 selected_because_base_struggled=78 fraction=0.609375", text)
        self.assertIn(CAVEAT, text)
        self.assertIn("gates ok", text)


if __name__ == "__main__":
    unittest.main()
