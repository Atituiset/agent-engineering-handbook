---
title: "阅读笔记"
date: 2026-12-05
---

# 阅读笔记

[[toc]]

这里收录对**单篇**公开文章与论文的深度阅读笔记。一次只拆一篇，方便对照原文自己判断。

这些笔记**不是**实践手册的推荐结论。手册把多条来源收成可执行的做法，并回链到 [原始报告](/sources/) 的条目编号；本栏不替代那些条目，也不把单篇分析升成全书建议。

文中出现的数字，按来源标为 **作者自报**、**团队自报** 或 **厂商自报**。本站没有复现这些数字。要核对主张、日期或图表，请优先打开笔记里的原文链接，以原文为准。

## 篇目

- [Addy Osmani：Claude Code 团队如何做代码评审](./2026-12-05-addy-osmani-claude-code-review) — 分层评审、按路径风险批准、审查轮次上限，以及用事故回归评测集守住质量。文中数字均为团队自报。
- [Hanako：Loops and Graphs——只批准最后一步](./2026-12-05-hanako-loops-and-graphs) — loop 保证一个工作单元自己能做对，graph 决定有哪些单元、怎么排、结果往哪回流。
- [trq212：Claude Code 的动态工作流](./2026-12-05-trq212-dynamic-workflows) — 用 agent / pipeline / parallel 现场写 harness，并用 quarantine 把读不可信内容的智能体与高权限动作拆开。全文为厂商员工自述（作者自报）。
- [Edison 译 Erwin：从零设计多 Agent 编排工具](./2026-12-05-edison-erwin-multi-agent-orchestration) — 跨 harness 编排的核心不在提示词，而在 MCP 与 CLI+Skill 的取舍、信箱、事务性发件箱、Task/Dispatch 两级 ID，以及交接时的增量上下文。这是作者观点，文中没有评测数据。
- [一页繁华译 Grootendorst：Agent Harness 图解指南](./2026-12-05-grootendorst-agent-harness-visual-guide) — 同一个模型放进不同的 harness，跑出来就是四个不同的 Agent。文中阈值都是作者读源码得出的，属于作者自报。
- [LangChain：用线上轨迹微调开源模型](./2026-12-05-langchain-trace-finetune) — 用线上轨迹做成可 hill-climb 的 benchmark，再比较 SFT、自蒸馏、GRPO 和 answer-only DPO。文中所有数字均为团队自报。
- [HarnessTax：Coding Agent 的 Harness 到底值多少钱](./2026-12-05-harnesstax-how-much-harness-matters) — 同一个模型换 Harness，成功率几乎不变，成本差几倍。文中所有数字均为作者自报，凡我自己算的会注明。
- [onevcat：中大型 AI 项目工程治理（上）](./2026-12-05-onevcat-surviving-large-codebases) — 聊天驱动开发何以让中大型项目失控，以及用决策锚点、切片和「先讨论、再委托」把治理拉回来。文中规模、切片上限和时间分配均为作者自报。
- [Yarchi：如何设计 Agent Harness——六个决定](./2026-12-06-yarchi-agent-harness-six-decisions) — 把 harness 拆成循环、工具、记忆、状态、权限、验证六个决定的清单，每条带「怎么做」与「何时可跳过」。引用的数字大多没给出处，按作者自报或厂商自报看待。
- [Versun：把 Anthropic 的代码评审方法压缩成个人可用的九条](./2026-12-06-versun-code-review-tips) — 对 Claude Code 团队评审长文的个人版浓缩：逐条对照原文，分清转述与作者自己加的 checkpoint 基线、角色分离和评审 artifact。文中数字均为原文团队自报，作者本人没有给出新数据。
- [Jasper 转发的「五套免费 AI 配置」：逐项核查与共同原则](./2026-12-06-jasper-five-free-ai-configs) — 逐项核对 Matt Pocock、Addy Osmani、Cloudflare、Obsidian、Google 五个技能仓库的说法，并抽出共同原则：产出者与检验者隔离上下文、阶段结果落盘、人来批准。文中 Cloudflare 数字为厂商自报，星数为 12 月 6 日读到的当前值。
- [pstack：先深入再提速的 Agent 编码工作流](./2026-12-06-pstack-guide-go-deep-first) — 把「复述目标、先证明、再并行」写成 skill 与 playbook 的工作流：证明阶梯、只留能复跑的发现、缺口不算通过、先消除共享再加锁。没有任何效果数据，成本与自治默认值需自行兜底；教程示例为虚构，检查报告数字为工具产出。
- [Whitemon：Harness、Loop、Graph 三层——逐项核查与取舍](./2026-12-06-whitemon-harness-loop-graph) — 用 harness、loop、graph 三层解释 agent 为什么不靠谱，附症状分诊表；引用基本准确，但自身没有数据，loop 与 graph 部分与 Hanako 高度重叠。文中 OpenAI 数字为团队自报，Anthropic 描述为厂商自述。
- [servasyy：用 Orca 把多个编码智能体编成「9 人团队」——逐项核查与取舍](./2026-12-09-servasyy-orca-nine-bot-team) — 逐项核对 Orca 的许可、默认权限、Look around、precheck 与 Webhook 说法（多数能在官方文档对上），并拆开作者「1 个总管 + 8 个 Bot」的运行记录：派工比对文件归属、实施与复核分离、故障必须上报总管，以及 Bot 擅自恢复主人关掉的开关这个反例。耗时、磁盘、额度与复核数字均为作者自报，无日志与对照。
