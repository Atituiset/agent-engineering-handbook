"""从线上轨迹建评测集时用到的四个检查。

对应第 16 章 §9。全部是本地计算，不调用任何模型：

- 1 / 0 / −0.5 计分，再对每题 N 次尝试取平均
- 同一条运行用同一个判分器判两次，报告一致比例
- 更强的模型必须严格高于更弱的
- 留出集里有多少题是因为基座做不好才选进来的，并带上选择效应说明

夹具里的分数是编的，用来让这四件事能跑。博客里的 78/128 只作为标了「团队自报」的输入打印，不是这里测出来的。
"""

from __future__ import annotations

from typing import Any, Callable, Mapping, Sequence

# 正确且完整 / 没达到 / 自信地错。第三档单独扣分，避免和「没答全」混成同一个 0。
LABELS = {
    "correct": 1.0,
    "short": 0.0,
    "confident_wrong": -0.5,
}

CAVEAT = (
    "留出集里有一部分题是因为基座模型做不好才选进来的。"
    "训练前后的分差不能直接当成在全部生产流量上的提升。"
)


class CalibrationError(ValueError):
    """夹具或调用方式不符合这套检查的前提。"""


def attempt_label(attempt: Any) -> str:
    """接受标签字符串，或带 label 的记录。工具调用次数等其他字段不参与计分。"""
    if isinstance(attempt, str):
        label = attempt
    elif isinstance(attempt, dict) and "label" in attempt:
        label = attempt["label"]
    else:
        raise CalibrationError("attempt must be a label or an object with label")
    if label not in LABELS:
        raise CalibrationError(f"unknown label: {label!r}")
    return label


def score_attempt(attempt: Any) -> float:
    return LABELS[attempt_label(attempt)]


def question_score(attempts: Sequence[Any], *, n: int | None = None) -> float:
    """一道题的分数：N 次尝试的算术平均。"""
    if not attempts:
        raise CalibrationError("a question needs at least one attempt")
    if n is not None and len(attempts) != n:
        raise CalibrationError(f"expected {n} attempts, got {len(attempts)}")
    return sum(score_attempt(attempt) for attempt in attempts) / len(attempts)


def model_score(tasks: Sequence[Mapping[str, Any]], model: str, *, n: int | None = None) -> float:
    """模型分数：每题平均分，再在题目上平均。每题尝试次数相同，两种平均顺序结果一样。"""
    if not tasks:
        raise CalibrationError("no tasks")
    scores = []
    for task in tasks:
        try:
            attempts = task["attempts"][model]
        except KeyError as exc:
            raise CalibrationError(f"task {task.get('id')!r} has no attempts for {model}") from exc
        scores.append(question_score(attempts, n=n))
    return sum(scores) / len(scores)


def grade_agreement(first: Sequence[Any], second: Sequence[Any]) -> dict[str, Any]:
    """比较两次判分。一致看标签是否逐条相同，不看分数碰巧相等。"""
    if not first or len(first) != len(second):
        raise CalibrationError("the two gradings must be non-empty and the same length")
    matches = sum(attempt_label(a) == attempt_label(b) for a, b in zip(first, second))
    return {
        "n": len(first),
        "matches": matches,
        "agreement": matches / len(first),
        "consistent": matches == len(first),
    }


def grade_twice(run: Sequence[Mapping[str, Any]], verifier: Callable[[Mapping[str, Any]], Any]) -> dict[str, Any]:
    """用同一个判分器把同一条运行判两遍，再报告一致比例。"""
    if not run:
        raise CalibrationError("run is empty")
    first = [verifier(item) for item in run]
    second = [verifier(item) for item in run]
    report = grade_agreement(first, second)
    report["first"] = [attempt_label(label) for label in first]
    report["second"] = [attempt_label(label) for label in second]
    return report


def label_verifier(item: Mapping[str, Any]) -> str:
    """稳定判分器：只读条目上已经写好的 label。判两次必然一致。"""
    if "label" not in item:
        raise CalibrationError("run item missing label")
    return attempt_label(item["label"])


def ranking_check(scores: Mapping[str, float], strong_to_weak: Sequence[str]) -> dict[str, Any]:
    """更强的模型必须严格高于更弱的。打平或逆序都算没通过。"""
    if len(strong_to_weak) < 2:
        raise CalibrationError("ranking needs at least two models")
    missing = [name for name in strong_to_weak if name not in scores]
    if missing:
        raise CalibrationError(f"missing scores: {', '.join(missing)}")
    violations = []
    for higher, lower in zip(strong_to_weak, strong_to_weak[1:]):
        if not scores[higher] > scores[lower]:
            violations.append(
                {
                    "stronger": higher,
                    "weaker": lower,
                    "stronger_score": scores[higher],
                    "weaker_score": scores[lower],
                }
            )
    return {"ok": not violations, "order": list(strong_to_weak), "violations": violations}


def selection_report(
    *,
    held_out: int,
    selected_because_base_struggled: int,
    source: str = "fixture",
    label: str | None = None,
    note: str | None = None,
) -> dict[str, Any]:
    """留出集有多大，其中多少题是为了留出上升空间才选进来的。"""
    if isinstance(held_out, bool) or isinstance(selected_because_base_struggled, bool):
        raise CalibrationError("counts must be integers")
    if not isinstance(held_out, int) or not isinstance(selected_because_base_struggled, int):
        raise CalibrationError("counts must be integers")
    if held_out < 1:
        raise CalibrationError("held_out must be positive")
    if selected_because_base_struggled < 0 or selected_because_base_struggled > held_out:
        raise CalibrationError("selected count out of range")
    report: dict[str, Any] = {
        "source": source,
        "held_out": held_out,
        "selected_because_base_struggled": selected_because_base_struggled,
        "headroom_fraction": selected_because_base_struggled / held_out,
        "caveat": CAVEAT,
    }
    if label is not None:
        report["label"] = label
    if note is not None:
        report["note"] = note
    return report


def selection_report_from_tasks(tasks: Sequence[Mapping[str, Any]], *, source: str = "fixture") -> dict[str, Any]:
    if not tasks:
        raise CalibrationError("no tasks")
    selected = 0
    for task in tasks:
        if "selected_because_base_struggled" not in task:
            raise CalibrationError(f"task {task.get('id')!r} missing selected_because_base_struggled")
        if task["selected_because_base_struggled"]:
            selected += 1
    return selection_report(
        held_out=len(tasks),
        selected_because_base_struggled=selected,
        source=source,
    )


def build_report(tasks_doc: Mapping[str, Any], headroom_doc: Mapping[str, Any]) -> dict[str, Any]:
    n = tasks_doc["attempts_per_question"]
    if not isinstance(n, int) or isinstance(n, bool) or n < 1:
        raise CalibrationError("attempts_per_question must be a positive integer")
    tasks = tasks_doc["tasks"]
    order = list(tasks_doc["expected_rank"])
    scores = {model: model_score(tasks, model, n=n) for model in order}
    ranking = ranking_check(scores, order)
    double = grade_twice(tasks_doc["double_grade_run"], label_verifier)
    selection = selection_report_from_tasks(tasks, source="fixture")
    reported = selection_report(
        held_out=headroom_doc["held_out"],
        selected_because_base_struggled=headroom_doc["selected_because_base_struggled"],
        source=str(headroom_doc.get("source") or "reported"),
        label=headroom_doc.get("label"),
        note=headroom_doc.get("note"),
    )
    return {
        "attempts_per_question": n,
        "scores": scores,
        "ranking": ranking,
        "double_grade": double,
        "selection": selection,
        "reported_headroom": reported,
        "gates": {"ok": bool(ranking["ok"] and double["consistent"])},
    }


def fmt_score(score: float) -> str:
    text = f"{score:.6f}".rstrip("0").rstrip(".")
    return "0" if text in {"-0", ""} else text


def format_report(report: Mapping[str, Any]) -> str:
    n = report["attempts_per_question"]
    lines = [f"scores (mean of per-question means, {n} attempts)"]
    for name, score in report["scores"].items():
        lines.append(f"  {name:<8} {fmt_score(score)}")
    order = " > ".join(report["ranking"]["order"])
    lines.append(f"ranking {order}  {'ok' if report['ranking']['ok'] else 'FAILED'}")
    double = report["double_grade"]
    lines.append(
        "double_grade agreement="
        f"{fmt_score(double['agreement'])} ({double['matches']}/{double['n']}) "
        f"{'consistent' if double['consistent'] else 'INCONSISTENT'}"
    )
    lines.extend(_selection_lines("selection fixture", report["selection"]))
    lines.extend(_selection_lines("reported", report["reported_headroom"]))
    lines.append("gates ok" if report["gates"]["ok"] else "gates failed")
    return "\n".join(lines) + "\n"


def _selection_lines(prefix: str, report: Mapping[str, Any]) -> list[str]:
    label = report.get("label")
    head = prefix
    if report.get("source") and prefix == "reported":
        head = f"reported {report['source']}"
        if label:
            head = f"{head} {label}"
    lines = [
        (
            f"{head} held_out={report['held_out']} "
            f"selected_because_base_struggled={report['selected_because_base_struggled']} "
            f"fraction={fmt_score(report['headroom_fraction'])}"
        ),
        f"  caveat: {report['caveat']}",
    ]
    if report.get("note"):
        lines.append(f"  note: {report['note']}")
    return lines
