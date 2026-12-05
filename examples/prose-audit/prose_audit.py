"""盘点写给智能体的散文，并执行事先登记的删减规则。

对应第 02 章 §8。不调用模型。分类必须由人写进 claims 文件，脚本不猜测一条主张属于哪一类。
删减规则只比较各组重复试验的中位数：较大的那组除非比更小的那组高出事先登记的分数，否则丢掉。
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

CLASSES = ("restates_code", "mechanically_enforceable", "irreducible_judgment")

AGENT_FILENAMES = {"AGENTS.md", "CLAUDE.md", "SKILL.md"}
TEXT_SUFFIXES = {".md", ".mdc", ".txt"}
# 这些目录下的文本文件算写给智能体的说明。顺序无关，按路径片段匹配。
RULE_DIRS = (
    (".cursor", "rules"),
    (".cursor", "skills"),
    ("skills",),
    (".agents",),
)
SKIP_DIRS = {".git", "node_modules", "__pycache__", "dist", ".vitepress"}


class AuditError(ValueError):
    """夹具或调用方式不符合盘点或删减规则的前提。"""


def is_agent_facing(relative: Path) -> bool:
    """AGENTS.md / CLAUDE.md / SKILL.md，规则与 skill 目录里的文本，以及 docs 下带 spec / architecture 的 markdown。"""
    if relative.name in AGENT_FILENAMES:
        return True
    parts = relative.parts
    suffix = relative.suffix.lower()
    if suffix in TEXT_SUFFIXES and _has_prefix(parts, RULE_DIRS):
        return True
    if "docs" in parts and suffix == ".md":
        stem = relative.stem.lower()
        if "spec" in stem or "architecture" in stem:
            return True
    return False


def _has_prefix(parts: tuple[str, ...], prefixes: Iterable[tuple[str, ...]]) -> bool:
    for prefix in prefixes:
        width = len(prefix)
        if any(parts[i : i + width] == prefix for i in range(len(parts) - width + 1)):
            return True
    return False


def iter_agent_files(root: Path) -> list[Path]:
    root = root.resolve()
    if not root.is_dir():
        raise AuditError(f"not a directory: {root}")
    found: list[Path] = []
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.relative_to(root).parts):
            continue
        relative = path.relative_to(root)
        if is_agent_facing(relative):
            found.append(path)
    found.sort(key=lambda item: item.relative_to(root).as_posix())
    return found


def load_claims(path: Path | None) -> dict[str, list[dict[str, Any]]]:
    if path is None:
        return {}
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise AuditError("claims file must be a JSON object keyed by relative path")
    claims: dict[str, list[dict[str, Any]]] = {}
    for key, value in raw.items():
        rel = Path(key).as_posix()
        if not isinstance(value, list):
            raise AuditError(f"{rel}: claims must be a list")
        parsed = []
        for item in value:
            if not isinstance(item, dict) or "class" not in item:
                raise AuditError(f"{rel}: each claim needs a class")
            kind = item["class"]
            if kind not in CLASSES:
                raise AuditError(f"{rel}: unknown class {kind!r}")
            parsed.append({"id": item.get("id"), "class": kind})
        claims[rel] = parsed
    return claims


def inventory(root: Path, claims: Mapping[str, Sequence[Mapping[str, Any]]] | None = None) -> dict[str, Any]:
    root = root.resolve()
    claims = dict(claims or {})
    files = []
    claim_counts = {name: 0 for name in CLASSES}
    unclassified_files = 0
    total_bytes = 0
    seen = set()
    for path in iter_agent_files(root):
        rel = path.relative_to(root).as_posix()
        seen.add(rel)
        size = path.stat().st_size
        total_bytes += size
        file_claims = list(claims.get(rel, []))
        if file_claims:
            for claim in file_claims:
                claim_counts[claim["class"]] += 1
        else:
            unclassified_files += 1
        files.append(
            {
                "path": rel,
                "bytes": size,
                "claims": file_claims,
                "classified": bool(file_claims),
            }
        )
    missing = sorted(set(claims) - seen)
    if missing:
        raise AuditError("claims refer to files that are not agent-facing text: " + ", ".join(missing))
    return {
        "root": str(root),
        "files": files,
        "file_count": len(files),
        "total_bytes": total_bytes,
        "claim_counts": claim_counts,
        "unclassified_files": unclassified_files,
    }


def median(scores: Sequence[float]) -> float:
    if not scores:
        raise AuditError("a condition needs at least one score")
    ordered = sorted(float(score) for score in scores)
    mid = len(ordered) // 2
    if len(ordered) % 2 == 1:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / 2


def evaluate_prune(doc: Mapping[str, Any]) -> dict[str, Any]:
    """较大的文字集，除非中位数比更小的那组至少高出 margin，否则丢掉。

    order 从大到小。最小的那组是基线，这条规则不删除它。
    margin 必须写在输入里，脚本不替你假定 2 分。
    """
    if "margin" not in doc:
        raise AuditError("margin must be pre-registered in the scores file")
    margin = doc["margin"]
    if isinstance(margin, bool) or not isinstance(margin, (int, float)):
        raise AuditError("margin must be a number")
    if margin < 0:
        raise AuditError("margin must be >= 0")
    order = list(doc.get("order") or [])
    if len(order) < 2:
        raise AuditError("order needs at least two conditions, largest first")
    if len(set(order)) != len(order):
        raise AuditError("order has duplicate conditions")
    conditions = doc.get("conditions")
    if not isinstance(conditions, dict):
        raise AuditError("conditions must be an object")
    scores = {}
    for name in order:
        if name not in conditions:
            raise AuditError(f"missing scores for {name}")
        raw = conditions[name].get("scores") if isinstance(conditions[name], dict) else None
        if not isinstance(raw, list) or not raw:
            raise AuditError(f"{name} needs a non-empty scores list")
        scores[name] = [float(item) for item in raw]
    decisions = []
    for larger, smaller in zip(order, order[1:]):
        larger_median = median(scores[larger])
        smaller_median = median(scores[smaller])
        delta = larger_median - smaller_median
        keep = delta >= margin
        decisions.append(
            {
                "larger": larger,
                "smaller": smaller,
                "median_larger": larger_median,
                "median_smaller": smaller_median,
                "delta": delta,
                "margin": margin,
                "decision": "keep" if keep else "drop",
            }
        )
    return {
        "margin": margin,
        "baseline": order[-1],
        "decisions": decisions,
        "keep": [item["larger"] for item in decisions if item["decision"] == "keep"],
        "drop": [item["larger"] for item in decisions if item["decision"] == "drop"],
    }


def fmt_num(value: float) -> str:
    text = f"{value:.6f}".rstrip("0").rstrip(".")
    return "0" if text in {"-0", ""} else text


def format_inventory(report: Mapping[str, Any]) -> str:
    lines = [f"files {report['file_count']}  bytes {report['total_bytes']}"]
    for item in report["files"]:
        mark = "classified" if item["classified"] else "unclassified"
        lines.append(f"  {item['path']}  {item['bytes']} B  {mark}  claims={len(item['claims'])}")
    counts = report["claim_counts"]
    lines.append(
        "claims "
        + " ".join(f"{name}={counts[name]}" for name in CLASSES)
        + f"  unclassified_files={report['unclassified_files']}"
    )
    return "\n".join(lines) + "\n"


def format_prune(report: Mapping[str, Any]) -> str:
    lines = [f"margin {fmt_num(report['margin'])} (pre-registered)"]
    for item in report["decisions"]:
        lines.append(
            f"{item['larger']} vs {item['smaller']}  "
            f"median {fmt_num(item['median_larger'])} vs {fmt_num(item['median_smaller'])}  "
            f"delta {fmt_num(item['delta'])}  {item['decision']} {item['larger']}"
        )
    lines.append("baseline " + report["baseline"])
    lines.append("keep " + (", ".join(report["keep"]) if report["keep"] else "-"))
    lines.append("drop " + (", ".join(report["drop"]) if report["drop"] else "-"))
    return "\n".join(lines) + "\n"
