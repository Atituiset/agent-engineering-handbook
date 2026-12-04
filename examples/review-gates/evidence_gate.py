#!/usr/bin/env python3
"""完成证据门禁：只有可程序判定的证据才能把任务标成「完成」。

「看起来不错」「模型很有把握」「没有报错」不算证据。
本脚本不调用任何模型，也不需要 API key。

用法（在本目录或仓库根目录）：

  python evidence_gate.py --repo fixtures/evidence/pass \\
      --plan fixtures/evidence/pass/plan.json \\
      --evidence fixtures/evidence/pass/evidence.json \\
      --changed-files fixtures/evidence/pass/changed.txt
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

from paths import match_glob, normalize_path

SOFT_PATTERNS = [
    re.compile(r"看起来不错"),
    re.compile(r"looks?\s+good", re.I),
    re.compile(r"很有把握"),
    re.compile(r"\bconfident\b", re.I),
    re.compile(r"没有报错"),
    re.compile(r"no\s+errors?\s+(were\s+)?(raised|reported|found)?", re.I),
    re.compile(r"^\s*lgtm\s*$", re.I),
]

DEFAULT_TIMEOUT = 30


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def read_changed(path: Path | None, explicit: list[str]) -> list[str]:
    files = list(explicit)
    if path is not None:
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                files.append(line)
    # normalize
    out = []
    seen = set()
    for f in files:
        f = normalize_path(f)
        if f not in seen:
            seen.add(f)
            out.append(f)
    return out


def path_allowed(changed: str, allowed: list[str]) -> bool:
    changed = normalize_path(changed)
    for pat in allowed:
        pat = normalize_path(pat)
        if pat.endswith("/"):
            if changed == pat[:-1] or changed.startswith(pat):
                return True
        elif changed == pat:
            return True
        elif pat.endswith("/**"):
            prefix = pat[:-3]
            if changed == prefix or changed.startswith(prefix + "/"):
                return True
        elif "*" in pat or "?" in pat:
            if match_glob(changed, pat):
                return True
        else:
            if changed.startswith(pat.rstrip("/") + "/"):
                return True
    return False


def soft_only_notes(notes: str) -> bool:
    text = (notes or "").strip()
    if not text:
        return False
    # 如果整段笔记去掉软证据套话之后几乎没剩下可判定内容，就视为软证据。
    residual = text
    for pat in SOFT_PATTERNS:
        residual = pat.sub(" ", residual)
    residual = re.sub(r"[\\s.,;:!?，。！？、]+", "", residual)
    return residual == ""


def check_claims(repo: Path, claims: list[dict[str, Any]]) -> list[str]:
    errors = []
    for i, claim in enumerate(claims, 1):
        statement = str(claim.get("statement") or claim.get("text") or "").strip()
        file_ = claim.get("file")
        line = claim.get("line")
        prefix = f"claim[{i}]"
        if not statement:
            errors.append(f"{prefix}: 缺少 statement")
        if not file_ or line is None:
            errors.append(f"{prefix}: 每条主张必须带 file 和 line（源文件行号）")
            continue
        rel = normalize_path(str(file_))
        target = (repo / rel).resolve()
        try:
            target.relative_to(repo.resolve())
        except ValueError:
            errors.append(f"{prefix}: 文件路径逃出仓库: {file_}")
            continue
        if not target.is_file():
            errors.append(f"{prefix}: 找不到文件 {rel}")
            continue
        try:
            line_no = int(line)
        except (TypeError, ValueError):
            errors.append(f"{prefix}: line 必须是正整数，收到 {line!r}")
            continue
        if line_no < 1:
            errors.append(f"{prefix}: line 必须 >= 1")
            continue
        lines = target.read_text(encoding="utf-8").splitlines()
        if line_no > len(lines):
            errors.append(f"{prefix}: {rel} 只有 {len(lines)} 行，无法定位到第 {line_no} 行")
    return errors


def run_commands(repo: Path, commands: list[dict[str, Any]], timeout: int) -> list[str]:
    errors = []
    repo = repo.resolve()
    for i, cmd in enumerate(commands, 1):
        argv = cmd.get("argv")
        if not isinstance(argv, list) or not argv or not all(isinstance(a, str) for a in argv):
            errors.append(f"command[{i}]: argv 必须是非空字符串列表")
            continue
        cwd_rel = str(cmd.get("cwd") or ".")
        cwd = (repo / cwd_rel).resolve()
        try:
            cwd.relative_to(repo)
        except ValueError:
            errors.append(f"command[{i}]: cwd 逃出仓库: {cwd_rel}")
            continue
        if not cwd.is_dir():
            errors.append(f"command[{i}]: cwd 不存在: {cwd_rel}")
            continue
        run_argv = list(argv)
        if run_argv[0] in {"python", "python3"}:
            run_argv[0] = sys.executable
        try:
            proc = subprocess.run(
                run_argv,
                cwd=cwd,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
        except FileNotFoundError:
            errors.append(f"command[{i}]: 找不到可执行文件 {argv[0]}")
            continue
        except subprocess.TimeoutExpired:
            errors.append(f"command[{i}]: 超时（{timeout}s）: {' '.join(argv)}")
            continue
        if proc.returncode != 0:
            tail = (proc.stdout or "")[-400:] + (proc.stderr or "")[-400:]
            errors.append(
                f"command[{i}] 退出码 {proc.returncode}（要求 0）: {' '.join(argv)}\n{tail}"
            )
    return errors


def evaluate(
    repo: Path,
    plan: dict[str, Any],
    evidence: dict[str, Any],
    changed_files: list[str],
    timeout: int,
    run_commands_flag: bool,
) -> dict[str, Any]:
    errors: list[str] = []
    allowed = list(plan.get("allowed_paths") or plan.get("allowed_files") or [])
    if not allowed:
        errors.append("plan.allowed_paths 不能为空")
    for f in changed_files:
        if not path_allowed(f, allowed):
            errors.append(f"变更文件不在计划范围内: {f}")

    notes = str(evidence.get("notes") or evidence.get("comment") or "")
    commands = evidence.get("commands") or []
    claims = evidence.get("claims") or []
    if not isinstance(commands, list):
        errors.append("evidence.commands 必须是列表")
        commands = []
    if not isinstance(claims, list):
        errors.append("evidence.claims 必须是列表")
        claims = []

    has_programmable = bool(commands) or bool(claims)
    if not has_programmable:
        errors.append(
            "缺少可程序判定的证据：需要至少一条可运行命令（exit code 为 0）"
            "或带 file+line 的主张"
        )
        if soft_only_notes(notes) or notes.strip():
            errors.append(
                "「看起来不错 / 模型很有把握 / 没有报错 / looks good」不算完成证据"
            )
    elif soft_only_notes(notes) and not commands and not claims:
        errors.append("笔记只包含软证据套话，不能代替检查")

    errors.extend(check_claims(repo, claims))
    if run_commands_flag:
        errors.extend(run_commands(repo, commands, timeout))
    elif commands:
        # 仅校验结构，不执行（--skip-run）
        for i, cmd in enumerate(commands, 1):
            argv = cmd.get("argv")
            if not isinstance(argv, list) or not argv:
                errors.append(f"command[{i}]: argv 必须是非空字符串列表")

    ok = not errors
    return {
        "ok": ok,
        "errors": errors,
        "changed_files": changed_files,
        "allowed_paths": allowed,
        "commands_run": bool(run_commands_flag and commands),
        "claim_count": len(claims),
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="完成证据门禁")
    p.add_argument("--repo", type=Path, required=True, help="被检查的工作树")
    p.add_argument("--plan", type=Path, required=True, help="计划（含 allowed_paths）")
    p.add_argument("--evidence", type=Path, required=True, help="证据包 JSON")
    p.add_argument("--changed-files", type=Path, help="变更文件列表，一行一个")
    p.add_argument("--changed", action="append", default=[], help="额外的变更文件，可重复")
    p.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT)
    p.add_argument("--skip-run", action="store_true", help="只检查结构，不执行命令")
    args = p.parse_args(argv)

    repo = args.repo.resolve()
    if not repo.is_dir():
        print(json.dumps({"ok": False, "errors": [f"仓库不存在: {repo}"]}, ensure_ascii=False, indent=2))
        return 1
    verdict = evaluate(
        repo=repo,
        plan=load_json(args.plan),
        evidence=load_json(args.evidence),
        changed_files=read_changed(args.changed_files, args.changed),
        timeout=args.timeout,
        run_commands_flag=not args.skip_run,
    )
    print(json.dumps(verdict, ensure_ascii=False, indent=2))
    return 0 if verdict["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
