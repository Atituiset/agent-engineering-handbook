# 第 07 / 14 章「动态工作流与多智能体编排」的可运行示例

全部使用桩智能体（普通 Python 函数）和本地夹具，**不调用任何模型，不需要 API key**，只用 Python 标准库（信箱部分用到 POSIX 的 `fcntl`，Linux / macOS 可用）。

这些是**结构演示**，不是 Claude Code、Codex 或任何编排工具的真实接口：

- `workflow.py` 的 `agent / parallel / pipeline` 对应第 07 章 §10 讲的三个原语，函数签名和语义是为了讲清楚结构而自拟的。
- `agent_mailbox.py` 用文件和一次原子写入表达第 14 章 §8 的信箱、事务性发件箱、Task / Dispatch ID；真实系统常用 SQLite 或数据库事务。

| 文件 | 作用 |
| --- | --- |
| `workflow.py` | 工作流骨架：`agent`（一个子智能体）、`parallel`（屏障，按序返回）、`pipeline`（条目间并行、条目内按序）；预算、检查点恢复、能力检查；`Quarantine` + `Schema`（读不可信内容的智能体不能有高权限，输出必须先过模式校验） |
| `triage_demo.py` | 分诊工作流：读取者（只读、隔离）→ 校验 → 去重（代码节点）→ 行动者（可写，只看得到 Clean 数据）；被注入的条目会交给人 |
| `agent_mailbox.py` | `Store`（单文件原子事务）、`Mailbox`（每个 agent 一个信箱，忙时排队，按消息 ID 幂等）、`Orchestrator`（任务、发件箱、Dispatch ID、过期结果隔离、交接） |
| `handoff.py` | 交接记录校验；`ThreadTable`（AppThread / ProviderThread 两层会话表，切回某个 harness 时只补缺的轮次） |
| `demo_mailbox.py` | 端到端演示：投递后崩溃再重放、超时改派、过期 worker 回报被丢弃、点对点问答、交接 |
| `templates/handoff-record.json` | 交接记录字段示例 |
| `templates/quarantine-checklist.md` | 隔离自查清单 |
| `fixtures/triage/` | 正常 issue 与带提示注入的 issue |
| `tests/` | 单元测试 |

## 跑起来

在本目录下：

```bash
python -m unittest discover -s tests -v
python triage_demo.py --issues fixtures/triage/issues.json
python triage_demo.py --issues fixtures/triage/issues_injection.json   # 两条注入的 issue 进入 escalated
python demo_mailbox.py                                                  # 打印一份 JSON 摘要
```

## 它证明了什么，没证明什么

证明了：

- 读不可信内容的智能体被配置成只读，即使被劫持也做不了事（越权尝试会抛 `PermissionDenied` 并记录）；它的输出只有通过固定模式校验才会流到有权限的智能体，否则交给人。
- 「状态更新 + 待派发指令」同一次原子写入；在「已投递、未标记」之间崩溃，重启后重放不会产生重复消息，已经处理过的消息也不会复活。
- 每次（重新）派工都有新的 Dispatch ID；带旧 ID 回报的 worker 的结果被丢弃，同一次派工的重复回报是幂等的。

没证明：

- 真实模型是否会被注入，以及注入后会做什么——这里的「被劫持」是桩代码模拟的。
- 并发写入下的性能与多机场景：这里是单机、单文件锁。
- 结构化校验能挡住所有信息泄露：如果允许自由文本字段流向有权限的智能体，隔离就失效了，示例里刻意不留这个口子。

## 对应章节

- [第 07 章 §10 · 动态工作流](../../docs/handbook/07-harness-tools.md)
- [第 14 章 §8 · 多智能体编排层](../../docs/handbook/14-async-agents.md)
- [第 11 章 §15 · 清单](../../docs/handbook/11-checklists.md)
