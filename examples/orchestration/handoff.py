"""交接：任务交接记录，以及切换 harness 时的增量上下文补齐。

两部分都是第 14 章 §8 的可运行示例，只用标准库。

1. 交接记录（handoff record）：一个 worker 把任务交给另一个 worker 时留下的、
   可被程序校验的文件，字段固定，不接受「做完了」这种空话。
2. ThreadTable：把一次对话拆成两层——
   AppThread  用户视角的完整轮次记录；
   ProviderThread  每个底层 harness 的原生会话 ID 以及它上次同步到第几轮。
   切回某个 harness 时，只补它缺的那几轮，而不是新开会话把全部历史重灌一遍。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

REQUIRED_FIELDS = ("task_id", "dispatch_id", "from_agent", "to_agent", "summary", "done", "open_questions", "artifacts")


class HandoffError(ValueError):
    pass


def validate_record(rec: dict[str, Any]) -> dict[str, Any]:
    missing = [f for f in REQUIRED_FIELDS if f not in rec]
    if missing:
        raise HandoffError(f"交接记录缺少字段：{missing}")
    for name in ("task_id", "dispatch_id", "from_agent", "to_agent", "summary"):
        if not isinstance(rec[name], str) or not rec[name].strip():
            raise HandoffError(f"{name} 必须是非空字符串")
    if rec["from_agent"] == rec["to_agent"]:
        raise HandoffError("不能交给自己")
    for name in ("done", "open_questions", "artifacts"):
        if not isinstance(rec[name], list) or not all(isinstance(x, str) and x.strip() for x in rec[name]):
            raise HandoffError(f"{name} 必须是非空字符串组成的列表")
    if not rec["done"] and not rec["open_questions"]:
        raise HandoffError("done 和 open_questions 至少要有一项：交接不能只写一句总结")
    for path in rec["artifacts"]:
        if path.startswith("/") or ".." in path.split("/"):
            raise HandoffError(f"artifacts 只能写仓库内的相对路径：{path}")
    return rec


@dataclass
class ProviderThread:
    session_id: str
    synced_turn: int = 0


@dataclass
class ThreadTable:
    turns: list[dict[str, str]] = field(default_factory=list)  # AppThread
    providers: dict[str, ProviderThread] = field(default_factory=dict)  # ProviderThread 映射表

    def begin_turn(self, harness: str) -> list[dict[str, str]]:
        """返回这个 harness 还没见过的轮次。新 harness 没有会话，需要全部补齐。"""
        thread = self.providers.get(harness)
        synced = thread.synced_turn if thread else 0
        return [t for t in self.turns if int(t["turn"]) > synced]

    def finish_turn(self, harness: str, prompt: str, reply: str, session_id: str | None = None) -> int:
        turn = len(self.turns) + 1
        self.turns.append({"turn": str(turn), "harness": harness, "prompt": prompt, "reply": reply})
        thread = self.providers.get(harness)
        if thread is None:
            thread = self.providers[harness] = ProviderThread(session_id or f"{harness}-session-1")
        thread.synced_turn = turn  # 它刚回答完，所以已经看过到这一轮为止的全部内容
        return turn
