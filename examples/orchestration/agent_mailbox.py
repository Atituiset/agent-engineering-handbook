"""基于文件的信箱、事务性发件箱，以及 Task / Dispatch 两级 ID。

第 14 章 §8 的可运行示例，只用标准库（POSIX 上用 fcntl 文件锁）。

对应关系：
  state.json 里的 outbox     = Transactional Outbox：任务状态更新和「待派发指令」在同一次原子写入里落盘，
                               由 relay_outbox() 单独扫描投递；崩溃重启后重新扫描即可。
  inbox/<agent>/<id>.json    = Mailbox：每个 agent 有自己的信箱，收件人忙时消息排队。
  Task ID / Dispatch ID      = 任务是逻辑上的一件事；每次（重新）派工生成新的 Dispatch ID。
                               带着旧 Dispatch ID 回报的过期 worker，结果会被丢弃。
  投递幂等                    = 信箱按消息 ID 去重；已经处理过的消息，重放时也不会再出现。

真实系统通常用 SQLite 或数据库事务；这里用「写临时文件再原子替换」来表达同一个思想。
ID 在这里是可读的确定值，方便测试；生产环境用 UUID 即可。
"""
from __future__ import annotations

import fcntl
import json
import os
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Iterator

from handoff import validate_record


class SimulatedCrash(Exception):
    """测试里用来模拟进程在两个步骤之间崩溃。"""


class TaskError(Exception):
    pass


class Store:
    """单文件状态库。transaction() 里的修改要么整体生效，要么完全不生效。"""

    def __init__(self, root: str | Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.path = self.root / "state.json"
        self._lock_path = self.root / "state.lock"

    @contextmanager
    def transaction(self) -> Iterator[dict[str, Any]]:
        with open(self._lock_path, "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            state = self._load()
            yield state  # 抛异常就不会走到下面的写入，等于回滚
            tmp = self.path.with_suffix(".tmp")
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(state, f, ensure_ascii=False, indent=2, sort_keys=True)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, self.path)

    def _load(self) -> dict[str, Any]:
        if self.path.exists():
            return json.loads(self.path.read_text(encoding="utf-8"))
        return {"seq": 0, "tasks": {}, "outbox": {}, "agents": {}}

    def read(self) -> dict[str, Any]:
        with open(self._lock_path, "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_SH)
            return self._load()


class Mailbox:
    """每个 agent 一个目录：inbox/ 放待处理，processed/ 放已确认。"""

    def __init__(self, store: Store):
        self.store = store
        self.base = store.root / "mailboxes"

    def _dir(self, agent: str, box: str) -> Path:
        d = self.base / agent / box
        d.mkdir(parents=True, exist_ok=True)
        return d

    def deliver(self, msg: dict[str, Any]) -> bool:
        """幂等投递。返回 True 表示这次真的写入了新消息。"""
        to = msg["to"]
        name = f"{msg['id']}.json"
        if (self._dir(to, "processed") / name).exists():
            return False  # 已经处理过，发件箱重试也不要再放回来
        target = self._dir(to, "inbox") / name
        try:
            with open(target, "x", encoding="utf-8") as f:  # "x"：已存在就失败，不覆盖
                json.dump(msg, f, ensure_ascii=False, indent=2, sort_keys=True)
        except FileExistsError:
            return False
        return True

    def send(self, frm: str, to: str, kind: str, body: str, in_reply_to: str | None = None) -> str:
        """点对点消息：路由器只负责存和转，不读内容、不替任何一方回答。"""
        with self.store.transaction() as st:
            st["seq"] += 1
            seq = st["seq"]
        msg = {"id": f"M-{seq:04d}", "seq": seq, "from": frm, "to": to, "kind": kind, "body": body, "in_reply_to": in_reply_to}
        self.deliver(msg)
        return msg["id"]

    def set_status(self, agent: str, status: str) -> None:
        if status not in ("idle", "busy"):
            raise TaskError("status 只能是 idle 或 busy")
        with self.store.transaction() as st:
            st["agents"][agent] = status

    def receive(self, agent: str) -> dict[str, Any] | None:
        """收件人忙时返回 None，消息留在队列里；空闲时按 seq 取最早的一条（不删除，要 ack）。"""
        if self.store.read()["agents"].get(agent, "idle") == "busy":
            return None
        msgs = [json.loads(p.read_text(encoding="utf-8")) for p in self._dir(agent, "inbox").glob("*.json")]
        return min(msgs, key=lambda m: m["seq"]) if msgs else None

    def ack(self, agent: str, msg_id: str) -> None:
        src = self._dir(agent, "inbox") / f"{msg_id}.json"
        if src.exists():
            os.replace(src, self._dir(agent, "processed") / f"{msg_id}.json")

    def pending(self, agent: str) -> int:
        return len(list(self._dir(agent, "inbox").glob("*.json")))


class Orchestrator:
    def __init__(self, root: str | Path):
        self.store = Store(root)
        self.mailbox = Mailbox(self.store)

    # ---- 任务与派工 -----------------------------------------------
    def create_task(self, task_id: str, title: str, body: str = "") -> None:
        with self.store.transaction() as st:
            if task_id in st["tasks"]:
                raise TaskError(f"任务已存在：{task_id}")
            st["tasks"][task_id] = {
                "title": title,
                "body": body,
                "status": "queued",
                "attempts": 0,
                "assignee": None,
                "current_dispatch": None,
                "accepted_dispatch": None,
                "result": None,
                "handoffs": [],
                "history": [],
            }

    def _dispatch_in(self, st: dict[str, Any], task_id: str, to: str, extra: dict[str, Any] | None = None) -> str:
        """在调用者已打开的事务里：更新任务状态 + 写入发件箱条目。两件事同生共死。"""
        task = st["tasks"].get(task_id)
        if task is None:
            raise TaskError(f"没有这个任务：{task_id}")
        if task["status"] == "done":
            raise TaskError(f"任务已完成，不能再派工：{task_id}")
        old = task["current_dispatch"]
        if old and st["outbox"][old]["status"] == "pending":
            st["outbox"][old]["status"] = "superseded"  # 旧指令还没投出去，就别投了
        task["attempts"] += 1
        dispatch_id = f"{task_id}.d{task['attempts']}"
        st["seq"] += 1
        task.update(status="dispatched", assignee=to, current_dispatch=dispatch_id)
        task["history"].append({"event": "dispatched", "dispatch_id": dispatch_id, "to": to})
        payload = {"title": task["title"], "body": task["body"]}
        payload.update(extra or {})
        st["outbox"][dispatch_id] = {"task_id": task_id, "to": to, "seq": st["seq"], "status": "pending", "payload": payload}
        return dispatch_id

    def dispatch(self, task_id: str, to: str) -> str:
        with self.store.transaction() as st:
            if st["tasks"].get(task_id, {}).get("status") == "dispatched":
                raise TaskError("任务已经派出；要换人请用 redispatch")
            return self._dispatch_in(st, task_id, to)

    def redispatch(self, task_id: str, to: str) -> str:
        """超时后改派：生成全新的 Dispatch ID，旧 ID 立即失效。"""
        with self.store.transaction() as st:
            task = st["tasks"].get(task_id)
            if task is None or task["status"] != "dispatched":
                raise TaskError("只有已派出且未完成的任务才能改派")
            return self._dispatch_in(st, task_id, to)

    def relay_outbox(self, after_deliver: Callable[[str], None] | None = None) -> list[str]:
        """扫描发件箱，把 pending 的条目投进收件人信箱，再标记为 delivered。

        after_deliver 在「已投递、还没标记」之间调用，测试用它模拟崩溃。
        重启后再次扫描会重新投递同一条消息，信箱的幂等保证不会出现重复。
        """
        delivered = []
        for dispatch_id, entry in sorted(self.store.read()["outbox"].items(), key=lambda kv: kv[1]["seq"]):
            if entry["status"] != "pending":
                continue
            msg = {
                "id": dispatch_id,
                "seq": entry["seq"],
                "from": "orchestrator",
                "to": entry["to"],
                "kind": "task",
                "task_id": entry["task_id"],
                "dispatch_id": dispatch_id,
                **entry["payload"],
            }
            self.mailbox.deliver(msg)
            if after_deliver:
                after_deliver(dispatch_id)
            with self.store.transaction() as st:
                if st["outbox"][dispatch_id]["status"] == "pending":
                    st["outbox"][dispatch_id]["status"] = "delivered"
            delivered.append(dispatch_id)
        return delivered

    # ---- 结果与过期隔离 -------------------------------------------
    def accept_result(self, task_id: str, dispatch_id: str, worker: str, result: str) -> str:
        """返回 accepted / duplicate / stale。只有当前 Dispatch ID 的结果会被采纳。"""
        with self.store.transaction() as st:
            task = st["tasks"].get(task_id)
            if task is None:
                raise TaskError(f"没有这个任务：{task_id}")
            if task["accepted_dispatch"] == dispatch_id:
                return "duplicate"  # 同一次派工的重复回报：幂等，不改任何状态
            if dispatch_id != task["current_dispatch"] or task["status"] == "done":
                task["history"].append({"event": "stale_rejected", "dispatch_id": dispatch_id, "worker": worker})
                return "stale"
            task.update(status="done", result=result, accepted_dispatch=dispatch_id)
            task["history"].append({"event": "accepted", "dispatch_id": dispatch_id, "worker": worker})
            return "accepted"

    # ---- 交接 ------------------------------------------------------
    def handoff(self, task_id: str, from_agent: str, to_agent: str, summary: str, done: list[str], open_questions: list[str], artifacts: list[str]) -> str:
        """worker 把任务交给另一个 worker：校验记录、保存记录、新派工，在同一次事务里完成。

        新派工会产生新的 Dispatch ID，所以交出任务的 worker 之后再回报会被当作过期。
        """
        with self.store.transaction() as st:
            task = st["tasks"].get(task_id)
            if task is None or task["status"] != "dispatched":
                raise TaskError("只有已派出且未完成的任务才能交接")
            if task["assignee"] != from_agent:
                raise TaskError(f"{from_agent} 不是当前负责人（当前：{task['assignee']}）")
            record = validate_record(
                {
                    "task_id": task_id,
                    "dispatch_id": task["current_dispatch"],
                    "from_agent": from_agent,
                    "to_agent": to_agent,
                    "summary": summary,
                    "done": done,
                    "open_questions": open_questions,
                    "artifacts": artifacts,
                }
            )
            task["handoffs"].append(record)
            return self._dispatch_in(st, task_id, to_agent, extra={"handoff": record})
