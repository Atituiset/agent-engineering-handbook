"""路径 glob 匹配：支持 *, ?, **。供门禁脚本共用，无第三方依赖。"""
from __future__ import annotations

import re


def normalize_path(path: str) -> str:
    """只去掉前缀 ./，保留 .github 这类以点开头的目录名。"""
    path = path.replace("\\", "/")
    while path.startswith("./"):
        path = path[2:]
    return path


def glob_to_regex(pattern: str) -> re.Pattern[str]:
    pattern = normalize_path(pattern)
    if pattern.endswith("/") and not pattern.endswith("**/"):
        pattern = pattern + "**"
    out: list[str] = ["^"]
    i = 0
    n = len(pattern)
    while i < n:
        if pattern.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
        elif pattern.startswith("**", i):
            out.append(".*")
            i += 2
        elif pattern[i] == "*":
            out.append("[^/]*")
            i += 1
        elif pattern[i] == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(pattern[i]))
            i += 1
    out.append("$")
    return re.compile("".join(out))


def match_glob(path: str, pattern: str) -> bool:
    return glob_to_regex(pattern).fullmatch(normalize_path(path)) is not None
