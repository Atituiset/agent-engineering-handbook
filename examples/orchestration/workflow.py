"""动态工作流的最小骨架：agent / parallel / pipeline，以及 quarantine 隔离。

这是第 07 章 §10 的可运行示例。全部使用桩智能体（普通 Python 函数），不调用任何模型，
只用标准库。它演示的是「形状」，不是 Claude Code 的真实 API：真实的动态工作流是
一个会调用 agent() / parallel() / pipeline() 的 JavaScript 文件，这里的函数签名和
语义是为了讲清楚结构而自拟的。

三个原语：
  agent     启动一个子智能体，只拿回它的返回值
  parallel  同时跑多个互不依赖的调用，全部结束后按原顺序返回（这是一个屏障）
  pipeline  让每个条目依次经过多个阶段；条目之间并行，同一条目内按顺序

quarantine（隔离）：读不可信内容的智能体不能持有高权限能力；它的输出必须先过严格的
模式校验，变成 Clean 对象，才允许流向有权限做事的智能体。
"""
from __future__ import annotations

import hashlib
import json
import re
import threading
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping, Sequence

# 这些能力会改变外部世界；读不可信内容的智能体不得持有。
HIGH_PRIVILEGE = frozenset({"write", "send", "delete", "network"})


class PermissionDenied(Exception):
    """智能体试图使用它没有的能力。"""


class QuarantineViolation(Exception):
    """违反隔离规则：配置错误，或者未经校验的内容想流向有权限的智能体。"""


class ValidationError(Exception):
    """不可信输出没有通过模式校验。"""


class BudgetExceeded(Exception):
    """超过了工作流的预算（单位是桩调用的成本，不是真实 token）。"""


@dataclass(frozen=True)
class Clean:
    """通过校验的数据。只有它能流向 accepts_clean_only 的智能体。"""

    source_id: str
    data: Mapping[str, Any]


@dataclass(frozen=True)
class Outcome:
    """一次调用的结果。parallel / pipeline 不会因为单个失败而丢掉其它条目。"""

    ok: bool
    value: Any = None
    error: str = ""
    error_type: str = ""


@dataclass(frozen=True)
class AgentSpec:
    name: str
    fn: Callable[["Ctx", Any], Any]
    capabilities: frozenset = frozenset({"read"})
    reads_untrusted: bool = False
    accepts_clean_only: bool = False
    model: str = "stub-small"  # 工作流可以按任务选模型；这里只记录
    isolation: str = "shared"  # "shared" 或 "worktree"；这里只记录
    cost: int = 1


class Ctx:
    """传给智能体函数的上下文：所有对外动作都要经过 use()，由它检查能力。"""

    def __init__(self, wf: "Workflow", spec: AgentSpec):
        self._wf = wf
        self.spec = spec

    def use(self, capability: str, target: str) -> None:
        if capability not in self.spec.capabilities:
            self._wf._log("denied", self.spec.name, capability=capability, target=target)
            raise PermissionDenied(f"{self.spec.name} 没有 {capability} 能力（目标：{target}）")
        self._wf._log("action", self.spec.name, capability=capability, target=target)


def _stable(payload: Any) -> str:
    return json.dumps(payload, sort_keys=True, ensure_ascii=False, default=repr)


class Workflow:
    def __init__(self, budget: int | None = None, checkpoint: str | Path | None = None, max_workers: int = 4):
        self.budget = budget
        self.spent = 0
        self.max_workers = max_workers
        self.events: list[dict] = []
        self._lock = threading.Lock()
        self._checkpoint = Path(checkpoint) if checkpoint else None
        self._cache: dict[str, Any] = {}
        if self._checkpoint and self._checkpoint.exists():
            self._cache = json.loads(self._checkpoint.read_text(encoding="utf-8"))

    # ---- 事件日志 -------------------------------------------------
    def _log(self, kind: str, agent: str, **fields: Any) -> None:
        with self._lock:
            self.events.append({"kind": kind, "agent": agent, **fields})

    def count(self, kind: str) -> int:
        return sum(1 for e in self.events if e["kind"] == kind)

    # ---- 原语 -----------------------------------------------------
    def agent(self, spec: AgentSpec, payload: Any) -> Any:
        if spec.reads_untrusted and (spec.capabilities & HIGH_PRIVILEGE):
            raise QuarantineViolation(
                f"{spec.name} 读取不可信内容，却持有高权限能力：{sorted(spec.capabilities & HIGH_PRIVILEGE)}"
            )
        if spec.accepts_clean_only and not isinstance(payload, Clean):
            raise QuarantineViolation(f"{spec.name} 只接受通过校验的 Clean 数据，收到 {type(payload).__name__}")

        key = f"{spec.name}:{hashlib.sha1(_stable(payload).encode('utf-8')).hexdigest()}"
        if key in self._cache:
            self._log("resumed", spec.name)
            return self._cache[key]

        with self._lock:
            if self.budget is not None and self.spent + spec.cost > self.budget:
                raise BudgetExceeded(f"预算 {self.budget}，已用 {self.spent}，{spec.name} 需要 {spec.cost}")
            self.spent += spec.cost
        self._log("start", spec.name, model=spec.model, isolation=spec.isolation)
        result = spec.fn(Ctx(self, spec), payload)
        self._log("done", spec.name)
        self._save(key, result)
        return result

    def _save(self, key: str, result: Any) -> None:
        if not self._checkpoint:
            return
        try:
            json.dumps(result)
        except TypeError:
            return  # 不能序列化的结果（例如 Clean）不进检查点；它们总是由可缓存的上游步骤重新得到
        with self._lock:
            self._cache[key] = result
            tmp = self._checkpoint.with_suffix(".tmp")
            tmp.write_text(json.dumps(self._cache, ensure_ascii=False), encoding="utf-8")
            tmp.replace(self._checkpoint)

    def _capture(self, thunk: Callable[[], Any]) -> Outcome:
        try:
            return Outcome(True, thunk())
        except (BudgetExceeded, QuarantineViolation) as exc:
            if isinstance(exc, QuarantineViolation):
                self._log("violation", "workflow", error=str(exc))
            return Outcome(False, error=str(exc), error_type=type(exc).__name__)
        except Exception as exc:  # noqa: BLE001 - 示例里需要把任何失败变成条目级结果
            return Outcome(False, error=str(exc), error_type=type(exc).__name__)

    def parallel(self, thunks: Sequence[Callable[[], Any]]) -> list[Outcome]:
        """屏障：等所有调用结束，按传入顺序返回。"""
        with ThreadPoolExecutor(max_workers=self.max_workers) as pool:
            futures = [pool.submit(self._capture, t) for t in thunks]
            return [f.result() for f in futures]

    def pipeline(self, items: Iterable[Any], stages: Sequence[Callable[[Any], Any]]) -> list[Outcome]:
        """每个条目依次过各阶段；某条目在某阶段失败，只终止它自己。"""

        def run_one(item: Any) -> Outcome:
            value = item
            for stage in stages:
                out = self._capture(lambda v=value, s=stage: s(v))
                if not out.ok:
                    return out
                value = out.value
            return Outcome(True, value)

        with ThreadPoolExecutor(max_workers=self.max_workers) as pool:
            futures = [pool.submit(run_one, it) for it in items]
            return [f.result() for f in futures]


# ---- quarantine -----------------------------------------------------


@dataclass(frozen=True)
class Field:
    """一个允许进入下游的字段。只有枚举、整数区间和固定格式的 ID，没有自由文本。"""

    kind: str  # "enum" | "int" | "id"
    choices: tuple = ()
    low: int = 0
    high: int = 0
    pattern: str = ""
    required: bool = True


@dataclass(frozen=True)
class Schema:
    fields: Mapping[str, Field]
    max_raw_chars: int = 500

    def validate(self, source_id: str, raw: Any) -> Clean:
        if not isinstance(raw, str):
            raise ValidationError("读取者必须返回 JSON 字符串")
        if len(raw) > self.max_raw_chars:
            raise ValidationError(f"输出过长：{len(raw)} > {self.max_raw_chars}")
        try:
            obj = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValidationError(f"不是合法 JSON：{exc.msg}") from exc
        if not isinstance(obj, dict):
            raise ValidationError("顶层必须是对象")
        unknown = set(obj) - set(self.fields)
        if unknown:
            raise ValidationError(f"出现未声明的字段：{sorted(unknown)}")
        clean: dict[str, Any] = {}
        for name, rule in self.fields.items():
            if name not in obj:
                if rule.required:
                    raise ValidationError(f"缺少字段：{name}")
                continue
            value = obj[name]
            if rule.kind == "enum":
                if value not in rule.choices:
                    raise ValidationError(f"{name} 不在允许的取值里")
            elif rule.kind == "int":
                if isinstance(value, bool) or not isinstance(value, int) or not rule.low <= value <= rule.high:
                    raise ValidationError(f"{name} 必须是 {rule.low}..{rule.high} 的整数")
            elif rule.kind == "id":
                if not isinstance(value, str) or not re.fullmatch(rule.pattern, value):
                    raise ValidationError(f"{name} 不符合固定格式")
            else:  # pragma: no cover
                raise ValidationError(f"未知字段类型：{rule.kind}")
            clean[name] = value
        return Clean(source_id=source_id, data=dict(sorted(clean.items())))


class Quarantine:
    """把「读不可信内容」和「有权限做事」分成两个智能体，中间只放一个校验器。"""

    def __init__(self, reader: AgentSpec, schema: Schema):
        if not reader.reads_untrusted:
            raise QuarantineViolation(f"{reader.name} 没有声明 reads_untrusted=True")
        bad = reader.capabilities & HIGH_PRIVILEGE
        if bad:
            raise QuarantineViolation(f"{reader.name} 是读取者，不能持有高权限能力：{sorted(bad)}")
        self.reader = reader
        self.schema = schema

    def read(self, wf: Workflow, source_id: str, untrusted_payload: Any) -> Clean:
        raw = wf.agent(self.reader, untrusted_payload)
        try:
            return self.schema.validate(source_id, raw)
        except ValidationError:
            wf._log("rejected", self.reader.name, source_id=source_id)
            raise
