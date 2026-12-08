---
title: "pstack：先深入再提速的 Agent 编码工作流"
date: 2026-12-06
source:
  - https://openfabrica.github.io/pstack-guide/
  - https://openfabrica.github.io/pstack-guide/skill-report/
  - https://github.com/OpenFabrica/pstack-guide
  - https://github.com/cursor/plugins/tree/main/pstack
---

[[toc]]

pstack 是一套把「复述目标、先证明、再并行」写成 skill 与 playbook 的 Agent 工作流，中文教程页只是它的使用说明。源码里的机制扎实，但没有任何效果数据，成本与自治默认值需要自己兜底。

## 来源

- **入口：** https://openfabrica.github.io/pstack-guide/ ：一页中文教程，加一页 skill-report 检查报告
- **教程作者：** Mike（@daveylan2），开源组织 OpenFabrica。教程仓库 OpenFabrica/pstack-guide 只有 4 个提交，2026-12-05 15:12 到 2026-12-06 21:48（北京时间），内容只有 HTML、封面图和 README，没有 LICENSE
- **被讲解的项目：** pstack，作者 Lauren Tan（README 自称 poteto，写明在 Meta、Netflix、Cursor 工作过，并参与 React Compiler，均为作者自报）
- **源码：** github.com/cursor/plugins 的 pstack 目录。pstack/plugin.json 版本 0.15.51，许可 MIT（pstack/LICENSE，Copyright 2026 Lauren Tan；该仓库根目录没有许可证文件，GitHub 接口显示 license 为空）
- **仓库规模（读取时）：** 整个 cursor/plugins 单体仓库 22,051 星、2,772 个 fork、765 个未关闭 issue。这是所有插件的合计，不是 pstack 单项
- **最近提交：** pstack 目录最近一次提交是 lauren 在 2026-12-03 20:00（UTC-6，即北京时间 12 月 4 日 10:00），内容是新增 /no-prose 和 /reframe 配方；仓库整体最近提交在 12 月 6 日 06:25（北京时间）
- **提交节奏：** 在我拉取的最近 50 个仓库提交里，pstack 目录有 10 个提交，全部来自同一作者，跨度约三周（11 月 14 日到 12 月 3 日）。这是我数的，不是官方统计
- **读到的范围：** 教程两页全文；pstack 的 README、plugin.json、poteto-mode、worker.md、poteto-agent、swarm、arena、interrogate、blast-radius、tdd、correct、figure-it-out、show-me-your-work、autopilot-full、bug-fix playbook、多条 principle，以及官方 10 章英文 guide 里的几章；没有逐个读完 60 个 skill

## 结论先行

> **机制可借鉴，但没有一个效果数字**
>
> pstack 的核心判断是：与其让 agent 写得更多更快，不如让它先复述目标、定出可验证的完成条件、用能跑的证据说话，再放心地并行。源码里的做法非常具体，比如「只有跑出来的问题才保留」「缺口不算通过」「先消除共享再谈加锁」。弱点也同样明确：README、教程和检查报告里都没有任何关于质量或速度的实测，示例是教程自己声明的虚构场景；多模型面板、子代理扇出的 token 成本没有给数字；自治默认值（可逆操作与外部动作直接做）在没有沙箱的环境里要自己加防护。

## 它是什么：三层材料

| 层 | 内容 | 性质 |
| --- | --- | --- |
| 上游 pstack | Lauren Tan 写的一套 skill、子代理和 playbook。入口 /poteto-mode，配 22 个 playbook、24 条原则、共 60 个 skill 目录（含 /no-prose） | 一手来源，可读源码 |
| Mike 的中文教程 | 讲解他维护的 47 个 skill 的精选版，针对 Claude Code 适配，并把 blast-radius 与 why 改成可自动触发 | 二手讲解，精选版本身没有在教程里链接，我找不到它的仓库 |
| skill-report 检查报告 | 用 skillevaluator 对 pstack 0.15.50 原版 59 个 skill 做的 7 个 harness 兼容性检查和质量评分 | 工具产出，范围是原版而不是精选版 |

README 的自我定位很直白：目标不是最大化代码行数，恰好相反，要「写得少但质量更高」。口号是 if you want to go fast, go deep first。它还明说不做规划类 skill：作者不相信计划，认为最好的规格就是代码，需要计划时由 poteto-mode 的 multi-phase-plan 之类 playbook 处理。

## 工作流机制

一句话概括：入口 skill 负责选 playbook、抄步骤进待办清单、按需调用其他 skill；其他 skill 各管一种「怎么不被模型自己骗」的办法。

### 入口：poteto-mode

- 第一条消息先复述目标和满足目标的最小改动；每个子代理的任务书、PR 的 Why 和最终报告都以目标开头。
- 匹配 22 个 playbook 之一（调查、修 bug、性能、爬坡、重构、原型、评测、盯 PR、合并、自主长跑、批量 PR 等），把步骤原样抄进待办清单。没有合适的就转给 figure-it-out，让它先设计流程再执行。
- 启动任何子代理时，第一行必须是「先读 worker.md」。原因写在源码里：运营者的规则放在只能由斜杠命令加载的 skill 里，只有这样才能传给另一个 agent。
- 应用原则时，回复要点名这条原则改变了哪个决定，并且只能引用本次会话里读过叶子 SKILL.md 的原则。这是靠模型自觉的约束，源码里没有机制去核对。
- 回复本身要过 unslop（33 条左右的去 AI 腔规则）。其中第 26 条把 harness 也列进了「抽象比喻名词」里，教程没提这一点。

### 并行与多模型：arena、swarm、interrogate

| skill | 机制（来自源码） | 值得注意的细节 |
| --- | --- | --- |
| arena | 同一提示交给 N 个候选，先写 3 到 6 条评分标准，再由不同厂商的评审打分，选一个底版，把落选者的长处手工移植进来，最后验证 | 候选各自用独立 worktree 或目录；几版差异极大说明任务描述不清，要重写后重跑，而不是取平均 |
| swarm | 切片分发或同一任务竞速，汇总成一张表，每个 worker 标 PASS、ISSUES 或 BLOCKED | 没记录要求的 SHA 和方法的结果直接丢弃，重派一次；二次缺失记为缺口，缺口不算通过 |
| interrogate | 几个对手尽力攻破改动，每个发现必须附真实运行的命令和输出，由主线重跑一遍确认，只报告不修复 | 风格、命名、结构、以及要未来改动才成立的风险一律不收；没有发现是合法结果 |
| autopilot-full | 每个 PR 一个责任 agent，从分支起并行（不叠 PR），由从未写过这段代码的 swarm 在 code-ready 的提交上验证后才合并 | 只有能展示的问题才阻断合并；只允许对自己的分支用 --force-with-lease；假设虚拟机会死，定期把决策记录推到仓库 |

默认模型分工在 README 里写得很具体：代码、文章、判断类任务用 Opus 5.5 的 xhigh，评审面板用 Fable 5.2、Opus 5.5、Gemini 4 Neon 三家各一席，任何角色都不超过 xhigh。这些模型名和配置是 README 原样写的，我没有办法独立核实。

### 验证与证据

- blast-radius 把证据分成五级：只是声称、指到 file:line、推演排除、跑脚本证明、在运行的应用里复现；每个「改动之所以安全」的事实要说明停在第几级，证明不了就写未证明。
- tdd 只在有便宜的本地测试入口时才先写失败测试；源码明说「宁可不要新测试也不要坏测试」，需要大量 mock 或慢速端到端环境时改用最接近的可执行检查。
- prove-it-works：验证对象必须是真实产物，修改时间、自我报告、「能编译」都不算；检查失败时先怀疑观察方法，再怀疑系统。
- benchmark-checklist 用七个问题审查一个性能数字，结论可以是更快、更慢、无可测差异或无法判断。
- correct 把反复出现的错误按层级处理：架构、类型、写明修法的 lint、测试，文档最后；每条新检查必须在一个真实的历史错误上失败过一次。

### 状态、自治与长任务

- show-me-your-work 维护一份只追加的 TSV 决策日志，列为 ts、phase、decision、why、evidence、result，证据只放指针（提交号、file:line），默认不提交到 git。
- 自治规则：任何 MCP 工具可直接用；可逆操作和外部动作（团队聊天、更新工单、启动评测）不用问；只有强推共享分支、部署、删数据、给客户发消息才暂停。「别问我、先做再展示」被写成了 never-block-on-the-human。
- 「不」是可接受的答案：被问到要不要做、或被邀请加范围时，要给真实判断，源码原话是 candor over sycophancy。
- 官方 guide 的过夜章强调：循环的终止条件必须是能通过或失败的判定，「干 4 小时」不是完成条件。

## 对照源码核查教程

| 教程的说法 | 源码里看到的 | 结论 |
| --- | --- | --- |
| 22 个 playbook、24 条原则 | playbooks 目录 22 个文件，principle 目录 24 个 | 一致 |
| why 与 blast-radius 上游只能手动调用，本仓库改成可自动触发 | 除 setup-pstack 外，所有 skill 都带 disable-model-invocation: true | 一致；自动触发的改动无法核对，因为精选版没公开 |
| 多数 skill 开头要求先读 claude-code.md，遇到 Cursor 专有功能输出一行 Skipped | Claude Code 的生成树里共 26 个文件引用 claude-code.md；README 写明此类步骤会带一行说明后跳过 | 一致 |
| 原则正文 10 到 20 行 | 24 个叶子文件平均约 14 行，最长 21 行（含头部） | 基本一致 |
| poteto-mode 每次读入约 2.5 万字符 | SKILL.md 11,238 字节，worker.md 1,352 字节，单个 playbook 最长约 6.8 KB，再加按需读的原则文件 | 我算的量级合理，但精确值取决于匹配了哪个 playbook、读了几条原则，无法复现 |
| statechart 需要 ~/.local/share/tlaplus/tla2tools.jar（TLC v1.7.4）和 Java 21，缺 jar 就停下提示 | 当前源码首次运行用 mise 安装 TLC 和 Java（java@temurin-25），可用环境变量 TLA2TOOLS 指定 jar，错误信息写的是 Java 11 或更高 | 对不上 0.15.51；可能是旧版或精选版的说法，未能确认 |
| 47 个 skill 的精选版 | 上游现有 60 个 skill 目录；检查报告对应 0.15.50 的 59 个 | 无法核对：没有链接精选版，看不到删了哪些、改了什么 |
| 完整示例（修复重复退款） | 教程自己写明是教学用的虚构场景，输出是示意 | 没有证据价值，只用来展示流程 |
| show-me-your-work 的列：时间、阶段、决策、原因、证据、结果 | 模板头行是 ts、phase、decision、why、evidence、result | 一致 |

教程在事实层面比较克制：没有夸大效果，也自己标明了示例是虚构的。需要小心的是，它隐去了一个适配细节，见下文「多模型在 Claude Code 里会退化」。

## 证据强度

| 说法或数字 | 来源 | 强度 |
| --- | --- | --- |
| pstack 让并行更安全、写得更少更好 | README 与教程的断言，没有任何对照实验或统计 | 无数据，只是作者主张 |
| 作者每天用这套 skill 交付高质量代码 | README 自述，无法核实 | 作者自报 |
| 59 个 skill 描述共 11,975 字符，超过 Claude Code 技能清单约 8,000 字符的预算 | skillevaluator 报告，工具产出；我没有复跑 | 中：机制说得清，数字未经复现 |
| 质量评分 83.5 分（B），A 级 2 个、B 级 48 个、C 级 9 个；严重和高级问题 0 | 同一报告；正确性 75.8、可发现性 87.5、可靠性 80.6、效率 99.8 | 弱：从扣分项看，主要是缺 metadata.author、metadata.tags、没有 Purpose 小节这类格式规范，衡量的是写法合规，不是 skill 是否让 agent 变好 |
| Codex、Hermes、OpenCode 忽略 disable-model-invocation；pi 把这类 skill 对模型隐藏 | 同一报告的发现项 | 中：这是对 harness 行为的陈述，可以逐个验证 |
| 教程中的退款示例 | 虚构 | 无 |

质量评分的名字容易让人误以为是效果评分。我在报告扣分项里看到的是规范完整度，所以分数不能推出「pstack 好用」。

## 批评、局限与风险

- **没有效果证据。** 无论是 README、教程还是检查报告，都没有对比「用 pstack 与不用」的质量、返工率或耗时。pstack 自带 eval playbook 和 no-prose 的盲测消融，说明作者在意评测，但我没有在这几份材料里找到公开结果。
- **成本没有数字。** 官方 guide 只说子代理和评审面板会多花 token，「这是严谨的代价」。arena 默认三席并行，interrogate 与 swarm 按需扇出，autopilot-full 一个 PR 一个责任 agent 再加验证 swarm，叠起来的成本是几倍无从估计。HarnessTax 那一页的结论是不同 harness 成本能差几倍（作者自报），这里同样需要自己测。
- **多模型在 Claude Code 里会退化。** 适配文档的模型表写明：非 Claude 的模型名（含 gemini 席位）一律省略 model，让 agent 跑在会话模型上。也就是说，arena 的「评审不能来自父模型厂商」「同一提示换一家厂商才算第二意见」在 Claude Code 里并不成立，教程只字未提。
- **对 Cursor 原语有绑定。** Task、待办清单、云环境、/loop、Origin、bugbot、automations 都是 Cursor 的东西；Claude Code 适配靠一张映射表，并把 cloud 映射成本地 worktree。官方 guide 提醒笔记本只能同时跑「一小撮」worktree。
- **并行安全的设计靠提示，不靠运行时。** principle-separate-before-serializing 说得对：指令不是并发控制，先消除共享。但 pstack 自己的执行就是 markdown 指令，没有运行时的锁、配额或隔离检查。worktree 之外的共享资源（数据库、端口、CI 配额）没有被覆盖，这是我的判断。
- **自治默认值偏激进。** 外部动作和 MCP 工具无需确认，只有少数不可逆操作才暂停；而团队消息、工单更新其实并不容易撤回。教程完全没有讨论沙箱、读不可信内容的 agent 与有权限的 agent 如何隔离。
- **验证由模型自己完成。** interrogate 只保留重跑后复现的发现，能压低误报，但也会漏掉需要未来改动才成立的风险和设计层问题（源码明确排除）；「swarm 从未写过这段代码」降低自评偏差，却仍是 LLM 判 LLM。
- **上游迭代很快。** 三周内 10 个提交，检查报告测的是 0.15.50 而源码已是 0.15.51，意味着教程里的阈值、模型默认值、工具前置条件很容易过期，statechart 那一条已经对不上。
- **单一作者、风格化。** README 自己写着「poteto-mode 是我的风格，你可能不想要完全这样」；教程仓库同样是单人维护，且没有许可证文件，复用教程文本前要先问。

## 与已有分析的关系

| 已读材料 | 关系 |
| --- | --- |
| Yarchi：六个决定 | pstack 在「谁说完成」上远比那篇细（证明阶梯、interrogate、prove-it-works），在「状态」上用决策日志替代了 SPEC 和 PLAN 文件，并明确不做规划，与那篇的四个状态文件形成对照；「权限与沙箱」那条 pstack 几乎是空白，那篇的 OS 边界和白名单代理正好补上。 |
| Addy Osmani：Claude Code 团队的评审 | interrogate 与 blast-radius 是同一精神：评审结论要有可复跑的证据。Addy 那一页给的是团队自报的分层与轮次上限，pstack 给的是可安装的实现，但没有对应的团队数字。 |
| Hanako：Loops and Graphs | pstack 的 never-block-on-the-human 加 autopilot 的「验证放在最后一步」，与「只批准最后一步」同向；autopilot 的责任 agent 加验证 swarm 就是 graph，不是单个 loop。 |
| trq212：动态工作流 | figure-it-out 现场设计流程，对应动态工作流；pstack 有扇出和汇总，却没有 quarantine（读不可信内容的 agent 不持有高权限动作），这是两者最大的差距。 |
| Erwin 的多 Agent 编排 | pstack 用分支、PR 和 TSV 日志做通道，没有信箱和事务性发件箱；make-operations-idempotent 与「根代理记录子代理 id、状态、卡住时长」是最接近的对应。 |
| Grootendorst：Agent Harness 图解 | 那篇拆内层 harness；pstack 是装在外层的一套分发物，教程的检查报告又把它放到 7 个 harness 上测加载差异，补上了「同一份 skill 在不同 harness 里表现不同」这一点。 |
| LangChain：线上轨迹建评测集 | correct 与 no-prose 在方法上相近（拿真实错误做回归检查、用盲测剪枝），但 pstack 没有公开任何评测结果，LangChain 给了数字，pstack 没有。 |
| HarnessTax 论文 | 那一页的结论是同一模型换 harness，成功率几乎不变，成本差几倍（作者自报）。pstack 的价值主张是质量而不是成功率，所以必须自己测质量与成本，不能拿成功率当证据。 |
| onevcat：中大型 AI 项目治理 | 都反对聊天驱动的随性开发。onevcat 倾向先讨论再委托，pstack 默认先复述再动手，并在可逆处不打断人；两者的分歧在「是否先对齐方案」。 |
| Versun：评审九条 | Versun 的角色分离和事故变评测，在 pstack 里大致对应 fresh subagents、swarm 的 worker 分工，以及 correct 与 eval；轮次上限我没有在读过的 pstack 文件里找到直接对应。pstack 是更重的完整版，Versun 是个人缩减版。 |

另外，pstack 的作者就是 poteto。此前整理进手册的「文字审计」做法来自 poteto 的另一条帖子，这里的 unslop 与 no-prose 是同一思路在 skill 里的落地。

## 可以带走的做法

1. **每个安全断言标证明等级。** 照 blast-radius 的五级阶梯，要求评审输出写明「停在第几级」，证明不了就写未证明。对代码智能和静态分析加 LLM 的工具，这能直接变成输出字段。
2. **只保留能复跑的发现。** 照 interrogate：每条发现带命令和输出，主线重跑确认，排除风格、命名和纯推测。这是降误报最便宜的一步。以上是对 pstack 做法的转用，不是它对静态分析场景的结论。
3. **汇总时「缺口不算通过」。** swarm 的规则：结果缺少要求记录的版本和方法就丢弃重做，二次缺失记缺口。自己做并行检查或批量审查时，在聚合脚本里加这条。
4. **并行之前先消除共享。** 每个 worker 独立 worktree 或输出目录，只在读取时合并；需要共享写入才用锁或串行阶段。不要用提示词充当并发控制。
5. **把重复纠正变成可执行的检查。** 照 correct：同类错误出现两次就按架构、类型、报错写明修法的 lint、测试的顺序处理，并在一次真实历史错误上证明检查会失败。同时保留一张规则与执法手段的对照表。
6. **先查你的 harness 是否真的多厂商。** 多模型面板只有在 harness 能真调度多家模型时才有价值；否则别为它多花钱。
7. **不要照抄自治默认值。** 外部动作（发消息、改工单）保持确认，并把读不可信内容与高权限动作拆开，加沙箱和白名单代理。pstack 在这一块是缺位的，这点是我的补充。
8. **测出指令加载成本。** 报告里 59 个描述超出清单预算的现象提醒我们：技能越多，常驻描述越占上下文。把低频 skill 设为手动调用，并量一量描述总字符。

## 放进手册的位置

- 第 06 章评审与协作：新增「证明驱动的评审」小节，收 blast-radius 的证明阶梯和 interrogate 的「只留能复跑的发现」，可配一个小脚本检查评审输出每条断言是否标了等级。
- 第 14 章跨 harness 编排：收「并行之前先消除共享」「缺口不算通过」两条，并附 pstack 在 Claude Code 里多模型会退化这个案例。
- 第 07 章 harness：加一节「skill 分发与跨 harness 兼容」，用检查报告里的 disable-model-invocation 忽略和描述预算两条做例子。
- 第 16 章评测：只引用 correct 的「检查必须在真实历史错误上失败一次」，不引用任何 pstack 效果数字，因为没有。
- 手册里写到 pstack 时只讲机制，数字一律标出处，教程中的退款示例不要当证据引用。

## 相关链接

- [pstack skill 使用教程（中文）](https://openfabrica.github.io/pstack-guide/)（OpenFabrica · Mike，2026-12-05）
- [pstack 0.15.50 skillevaluator 检查报告](https://openfabrica.github.io/pstack-guide/skill-report/)（OpenFabrica · Mike，2026-12-06）
- [教程仓库 OpenFabrica/pstack-guide](https://github.com/OpenFabrica/pstack-guide)
- [pstack 源码（cursor/plugins 的 pstack 目录）](https://github.com/cursor/plugins/tree/main/pstack)（GitHub · Lauren Tan）
