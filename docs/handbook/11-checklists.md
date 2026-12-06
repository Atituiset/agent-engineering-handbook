# 11 · 速查表

[[toc]]

## 要点

- 本章只收**可直接复制**的清单与模板，理由与证据都在对应章节，每条后面的编号可回查来源。
- 新仓库从第 1 节「第一周清单」开始；写规则前先用第 5 节判断它该放在哪一层。
- 流水线与合并门禁看第 11 节（摘自第 12 章），引入第三方 skill 看第 12 节（摘自第 13 章），分层评审门禁看第 14 节，动态工作流与多智能体编排看第 15 节，写给智能体的散文看第 16 节。
- 每换一代模型，用第 10 节复盘 harness，删掉不再需要的东西。

> 可直接复制使用的清单与模板。每条后面的编号可回查来源。

## 1. 新仓库接入智能体：第一周清单

- [ ] 测试、lint、类型检查、构建都能**一条命令**跑通，且足够快（[X04](/sources/x-posts#x04)）
- [ ] 应用能在本地/worktree 一键启动，日志可读（[OA01](/sources/openai#oa01)、[PR17](/sources/practitioners#pr17)）
- [ ] 写一份不超过约 100 行的 AGENTS.md：命令、边界、非标准约定、坑点、文档索引（[OA01](/sources/openai#oa01)、[VD19](/sources/vendors#vd19)）
- [ ] 格式化与 lint 用 hook 自动执行（[AN03](/sources/anthropic#an03)）
- [ ] 受保护文件（CI、lint 配置、架构测试、迁移）禁止智能体修改（[AN18](/sources/anthropic#an18)）
- [ ] 把最重要的 3–5 条架构规则写成可执行检查（[OS13](/sources/open-source#os13)、[OS14](/sources/open-source#os14)、[OS15](/sources/open-source#os15)）
- [ ] 沙箱：工作区外只读、网络白名单（[AN27](/sources/anthropic#an27)）
- [ ] 指定一名负责人维护 harness（[X04](/sources/x-posts#x04)）

## 2. AGENTS.md 模板

```markdown
# AGENTS.md

## 命令
- 安装：pnpm install
- 测试：pnpm test            # 改动后必须通过
- 单测某文件：pnpm test path/to/file
- Lint + 类型：pnpm check
- 启动：pnpm dev             # 日志见 ./logs/dev.log

## 边界
- 总是：改动后运行 pnpm check 与相关测试
- 先问：新增依赖；修改公共 API；数据库迁移
- 绝不：修改 ci/、.eslintrc*、tests/architecture/；提交密钥

## 非标准约定（模型不可能猜到的）
- 领域层禁止直接 import 基础设施层，经 ports/ 接口访问（由 tests/architecture 强制）
- 金额一律用 Money 类型，禁止 number
- 时间统一 UTC，展示层再转换

## 坑点
- orders 模块的 legacyStatus 字段仍被外部系统读取，不能删
- 本地测试需要先启动 docker compose up db

## 更多文档（按需阅读）
- 架构总览：docs/architecture.md
- ADR：docs/adr/
- 领域术语：docs/glossary.md
```

依据：命令前置、边界三级（[BT16](/sources/bigtech#bt16)）；只写非标准实践（[RS06](/sources/research#rs06)）；地图而非百科（[OA01](/sources/openai#oa01)）；坑点优先（[X07](/sources/x-posts#x07)）。

## 3. 任务说明模板

```markdown
## Goal
（要达成什么，用户可见的结果）

## Context
- 相关文件：
- 报错 / 截图：
- 参考：

## Constraints
- 不改动：
- 必须遵守：
- 不做（范围外）：

## Done when
- [ ] 测试 xxx 通过（先写失败测试，确认红，再实现）
- [ ] pnpm check 通过
- [ ] 本地启动后，在 /path 能看到 xxx
- [ ] 附手工验证记录
```

交给云端或 CI 里的智能体异步执行之前，再对照 [第 14 章 §3](./14-async-agents#_3-什么任务适合交出去) 的委派清单。

依据：Goal / Context / Constraints / Done when（[OA04](/sources/openai#oa04)）；red/green（[PR09](/sources/practitioners#pr09)）；手工验证（[PR13](/sources/practitioners#pr13)）。

## 4. 选流程：任务规模速查

| 任务 | 流程 |
| --- | --- |
| 改文案、小 bug、明确的单文件修改 | 直接一段提示 + Done when |
| 常规功能（几个文件） | Plan Mode → 人审计划 → 新上下文执行 → 自证 |
| 跨模块功能 / 存量大代码库 | 研究 → 计划 → 实现，每阶段产物人审（[VD20](/sources/vendors#vd20)） |
| 长程 / 绿地大项目 | 规格 + 里程碑 + 进度文件 + 功能清单（[OA06](/sources/openai#oa06)、[AN17](/sources/anthropic#an17)） |
| 批量迁移 | 人写迁移手册与样例 → 拆成单文件任务并行执行 → 每步机器门禁 → 差分测试（[VD08](/sources/vendors#vd08)、[AN18](/sources/anthropic#an18)、[QB13](/sources/quality/bigtech#qb13)；详见[第 03 章 §6](./03-spec-and-plan#_6-存量代码库与大规模迁移)） |

## 5. 规则该放哪儿

```text
这条规则能被机器判定吗？
├─ 能 → 必须无例外吗？
│       ├─ 是 → lint / 结构测试 / hook / CI（硬门禁）
│       └─ 否 → lint 警告 + 观察模式
└─ 不能 → 每个任务都需要吗？
        ├─ 是 → AGENTS.md（一行，必要时链接文档）
        └─ 否 → skill / 子目录规则 / docs 按需
写进去之后仍反复被违反？→ 尝试机械化；做不到 → 升级为人工评审重点
换了新模型？→ 逐条验证是否还需要，删掉多余的
```

依据：[AN01](/sources/anthropic#an01)、[TW01](/sources/thoughtworks#tw01)、[TW20](/sources/thoughtworks#tw20)、[AN18](/sources/anthropic#an18)。

## 6. 提交 PR 前自查（作者）

- [ ] 我运行过，亲眼看到它工作（[PR04](/sources/practitioners#pr04)）
- [ ] 测试先失败后通过；没有删除、跳过、放宽任何测试（[PR09](/sources/practitioners#pr09)、[PR15](/sources/practitioners#pr15)）
- [ ] 没有修改 CI、lint 配置、架构测试
- [ ] 没有新增未经确认的依赖（[SC04](/sources/security#sc04)）
- [ ] diff 足够小；无关改动已拆出（[PR12](/sources/practitioners#pr12)）
- [ ] 我理解每一处改动，能回答评审者的问题（[X04](/sources/x-posts#x04)、[PR27](/sources/practitioners#pr27)）
- [ ] PR 描述我读过并修改过；附验证证据
- [ ] 已用 AI 评审自查一轮并处理（[CN01](/sources/chinese#cn01)）

## 7. 评审者速查（按风险）

| 风险 | 看什么 |
| --- | --- |
| 低 | 自动检查是否全绿；范围是否符合描述 |
| 中 | 是否符合计划与架构约定；测试是否真的断言了行为（变异测试分数）；有无重复抽象 |
| 高 | 前置方案是否评审过；逐行；失败模式与回滚方案；安全与数据影响 |

依据：[TW26](/sources/thoughtworks#tw26)、[TW16](/sources/thoughtworks#tw16)、[AN19](/sources/anthropic#an19)、[TW23](/sources/thoughtworks#tw23)。

## 8. 会话卫生

- 一个任务一个会话；新任务开新会话（[CN11](/sources/chinese#cn11)）
- 走错路就回溯，不要追加纠正（[CN11](/sources/chinese#cn11)）
- 计划确认后在新上下文中执行（[X08](/sources/x-posts#x08)）
- 噪声大的工作交给子智能体（[TW28](/sources/thoughtworks#tw28)）
- 上下文接近一半就考虑把进展写成文件、重开（[VD20](/sources/vendors#vd20)）
- 会话中途不改系统提示、工具集和模型，保住提示缓存；不需要延续就开新会话，而不是压缩（[AN38](/sources/anthropic#an38)、[第 07 章 §9](./07-harness-tools#_9-成本与模型选择)）
- 要长期生效的指令写进 AGENTS.md / CLAUDE.md，不要只在聊天里说（[AN02](/sources/anthropic#an02)）

## 9. 安全基线

> 完整的默认值表以 [第 09 章 §5](./09-security#_5-一个最小安全基线) 为准，这里是可勾选的版本。

- [ ] 至少切断致命三要素中的一条边（[SC01](/sources/security#sc01)）；按「二选规则」，不可信输入、私有数据、改状态／外联三项最多占两项，三项全有就要人工审批（[SC10](/sources/security#sc10)）
- [ ] 沙箱 + 网络白名单（[AN27](/sources/anthropic#an27)、[TW24](/sources/thoughtworks#tw24)）
- [ ] 专用、最小权限、短期凭据；机密不进上下文
- [ ] 规则文件 / hooks / MCP 配置 / 记忆文件纳入代码评审（[TW12](/sources/thoughtworks#tw12)）
- [ ] MCP 服务器：可信来源、锁定版本与工具定义哈希、OAuth 不透传令牌、最小权限范围（[SC08](/sources/security#sc08)、[SC09](/sources/security#sc09)；完整清单见[第 09 章 §3](./09-security#_3-供应链-新的攻击面)）
- [ ] 新增依赖人工确认（[SC03](/sources/security#sc03)）
- [ ] 危险命令 deny 规则

## 10. 每季度（或每换一代模型）的 harness 复盘

- [ ] 用 10–20 个代表任务组成的回归集跑一遍（[AN31](/sources/anthropic#an31)）
- [ ] 逐条检查 AGENTS.md / skills / hooks：它解决的失败还会发生吗？（[TW20](/sources/thoughtworks#tw20)、[AN30](/sources/anthropic#an30)）
- [ ] 删除过时文档与计划文件（[TW31](/sources/thoughtworks#tw31)）
- [ ] 看指标：回滚率、缺陷逃逸、评审等待、规则违规趋势（[TW32](/sources/thoughtworks#tw32)）
- [ ] 把反复出现的评审意见升级为机械检查（[OA01](/sources/openai#oa01)）
- [ ] 翻看智能体的自动记忆，删掉过时或错误的条目（[AN02](/sources/anthropic#an02)）
- [ ] 看成本：每个合并 PR 的成本、缓存命中率、按模型的花费（[AN38](/sources/anthropic#an38)、[第 08 章 §8](./08-team-process#_8-遥测-看见智能体在做什么)）

症状先对到环境、反馈或流程再改，分诊表见 [Whitemon：Harness、Loop、Graph 三层——逐项核查与取舍](/notes/2026-12-06-whitemon-harness-loop-graph)。

## 11. CI 与合并门禁（摘自第 12 章）

- [ ] 主分支规则集：必需检查 + 至少一位人工批准 + 禁止绕过；智能体账号不在可批准者之列，发起任务的人也不能批准该 PR（[QT15](/sources/quality/tools#qt15)、[QT16](/sources/quality/tools#qt16)）
- [ ] 测试改动守卫 + CODEOWNERS：删测试、断言变少、快照被批量重写时要求指定的人批准（[第 12 章示例 B](./12-quality-cicd#example-b)）
- [ ] CI 回合数设上限，超过就交回人（[QB01](/sources/quality/bigtech#qb01)）
- [ ] AI 评审以建议性方式运行，只报高严重度问题，记录解决率（[QT10](/sources/quality/tools#qt10)、[QT21](/sources/quality/tools#qt21)）
- [ ] prompts、skills、agent 配置的改动触发回归评测（[第 12 章示例 C](./12-quality-cicd#example-c)）
- [ ] CI 里的 AI 步骤不在 `pull_request_target` 中拿密钥，fork PR 不给密钥（[QT05](/sources/quality/tools#qt05)、[QT06](/sources/quality/tools#qt06)）
- [ ] 开启合并队列（[QT17](/sources/quality/tools#qt17)）

完整清单（第一周 / 第一个月 / 每季度）见 [第 12 章 §5](./12-quality-cicd#checklist)。

## 12. 引入第三方 skill（摘自第 13 章）

- [ ] 先问：这个 skill 解决的是哪一个反复出现的失败？说不出来就不装（[第 13 章 §5](./13-skills-catalog#choose)）
- [ ] 读完所有文件，不只看 `SKILL.md`；把 `allowed-tools` 当作权限申请来审
- [ ] 扫描器过一遍并进 CI；扫描只能降低风险，不能证明安全
- [ ] 从官方仓库安装，固定 commit；更新时重新审 diff
- [ ] 在沙箱中运行，不把密钥放进环境变量；skill 目录加 CODEOWNERS（[第 09 章 §3](./09-security#_3-供应链-新的攻击面)）
- [ ] 换模型时重新评估，确认它仍会被调用、仍有帮助（[XC-021](/sources/x/context#xc-021)）

逐项说明与公开的恶意 skill 数据见 [第 13 章 §6](./13-skills-catalog#security)。

## 13. 智能体评测（摘自第 16 章） {#eval-checklist}

- [ ] 回归集至少 20 个任务，每个任务写明来自哪次真实失败；能力集单独放，不阻止合并（[第 16 章 §1](./16-agent-evals#design)）
- [ ] 每个任务跑多次：回归集看 pass^k，能力集看 pass@k，总成功率附置信区间
- [ ] 隐藏测试和评分脚本不进智能体的环境；受保护文件做哈希比对；过程记录扫描禁用工具（[EV01](/sources/evals#ev01)）
- [ ] LLM 裁判用人工标签校准，看 kappa 和失败召回率，并和「永远判通过」的笨基线比（[第 16 章 §2](./16-agent-evals#judge)）
- [ ] 裁判的模型版本和提示词钉死；换版本前先跑校准集（[EV05](/sources/evals#ev05)）
- [ ] 两两比较换位各问一次，两种顺序都胜出才算赢（[EV03](/sources/evals#ev03)）
- [ ] 同时记录成本、token 和延迟分位数
- [ ] 线上 trace 抽样打分，失败样本回流进回归集（[第 16 章 §4](./16-agent-evals#online)）
- [ ] 引用基准分数时注明版本、试验次数、置信区间和资源配置（[EV06](/sources/evals#ev06)）
- [ ] 从生产轨迹按使用模式生成任务时，每题有答案要点和自动判分器，评测环境镜像生产配置（[第 16 章 §9](./16-agent-evals#trace-to-train)）
- [ ] 留出集若故意选基座做不好的题，报告里写明入选比例，不把分差说成全量流量上的提升
- [ ] 判分把「自信地错」和「没达到」分开；同一条运行判两次必须得到同一分数；更强的模型必须排在更弱的上面
- [ ] 分数上涨时同时看工具调用次数；奖励跟调用次数正相关时，先查是不是被「多调工具」刷高
- [ ] 全量切换前先做流量分流，用线上评测看质量和延迟长尾，再决定是否接全部流量

可运行的最小示例见 [`examples/evals/`](https://github.com/Atituiset/agent-engineering-handbook/tree/main/examples/evals)。轨迹建集、1 / 0 / −0.5 计分、判两次、排名和选择效应报告见 [`examples/eval-calibration/`](https://github.com/Atituiset/agent-engineering-handbook/tree/main/examples/eval-calibration)。

## 14. 分层评审门禁（摘自第 05、06、16 章） {#review-gates}

可运行示例在 [`examples/review-gates/`](https://github.com/Atituiset/agent-engineering-handbook/tree/main/examples/review-gates)。

**完成证据**（[第 05 章 §9](./05-verification#evidence-gate)）

- [ ] 「完成」附上可运行命令，退出码必须为 0
- [ ] 主张带文件路径和行号，不接受「看起来不错 / 很有把握 / 没有报错」
- [ ] diff 只改计划内文件
- [ ] 用新上下文的子代理审一遍 diff，再开 PR

**REVIEW.md 与审查轮次**（[第 06 章](./06-review-collaboration#review-cycles)）

- [ ] 仓库根目录有 `REVIEW.md`：写清什么算失败、禁止空泛风格意见、忽略路径、意见必须带文件和行号、摘要要给出条数或写明「无问题」
- [ ] 规则从基础分支读取
- [ ] 完整审查最多三轮；超过后重新评估方案，此后只审新 diff
- [ ] `Important` 必须修或写理由关闭

**按路径批准**（[第 06 章](./06-review-collaboration#risk-paths)）

- [ ] 用 CODEOWNERS 指定高风险路径的负责人
- [ ] 低 / 中 / 高三档写明需要几名**人工**批准；分级看路径，不看作者
- [ ] 机器人批准不能代替人工；新提交作废旧批准
- [ ] 智能体开的 PR 里，操作者始终是必需审查者之一

**事故回归评测集**（[第 16 章 §8.1](./16-agent-evals#review-evals)）

- [ ] 案例来自事故 PR、forward fix、回滚，缺陷位置由熟悉代码的人确认
- [ ] 另备已知干净的 PR，用来测误报
- [ ] 改提示词、工具或模型后，对整集重新打分
- [ ] 主看召回和干净案例上的误报，并用人工如何处置评论来观察噪声

## 15. 动态工作流与多智能体编排（摘自第 07、14 章） {#orchestration-checklist}

可运行示例在 [`examples/orchestration/`](https://github.com/Atituiset/agent-engineering-handbook/tree/main/examples/orchestration)。

**用不用动态工作流**（[第 07 章 §10](./07-harness-tools#dynamic-workflows)）

- [ ] 任务确实长、并行度高或需要对抗验证；普通编码任务先用单智能体 + 子智能体
- [ ] 先设预算（token 或调用数），预算用完后交给人，不悄悄降低标准
- [ ] 每个智能体写明用什么模型、是否需要独立 worktree
- [ ] 合并、排序、去重用代码节点，不交给模型
- [ ] 「循环直到完成」的停止条件程序可判定，并且有回合上限
- [ ] 共享出去的工作流文件像 skill 一样审：看它给了每个智能体哪些能力

**隔离（quarantine）**（[第 07 章 §10.4](./07-harness-tools#dynamic-workflows)）

- [ ] 列出不可信输入：issue、评论、网页、邮件、第三方文档
- [ ] 读这些输入的智能体只有只读能力，没有写、发消息、联网、删除
- [ ] 读取者的输出是固定模式（枚举、有范围的整数、固定格式的 ID），没有自由文本，多余字段拒绝
- [ ] 校验由代码完成；校验失败的条目交给人，不重试到通过
- [ ] 有权限的智能体只收到校验后的数据，看不到原始正文
- [ ] 拒绝、越权尝试和预算耗尽都有日志

**多智能体编排**（[第 14 章 §8](./14-async-agents#orchestration)）

- [ ] 先确认真的需要多个 harness；默认「单协调者 + 子任务」
- [ ] 任务有 Task ID，每次（重新）派工有新的 Dispatch ID；带旧 ID 回报的结果丢弃
- [ ] 任务状态更新和待派发指令在同一个事务里写入（发件箱），由单独的循环投递
- [ ] 投递端按消息 ID 去重，接收端按 Dispatch ID 去重；重放不会产生重复，也不会让已处理的消息复活
- [ ] 超时改派时，旧的未投递指令作废
- [ ] 交接记录有固定字段：被交出的 Dispatch ID、做了什么、未决问题、产物路径（相对路径）
- [ ] 切换 harness 时只补它缺的轮次，复用原会话；注意提示缓存会过期
- [ ] 用 CLI 接入编排工具时，命令自带参数校验和清楚的报错

## 16. 写给智能体的散文（摘自第 02 章 §8） {#prose-audit-checklist}

可复制的提示词在 [`examples/prose-audit/templates/prose-audit-prompt.zh.md`](https://github.com/Atituiset/agent-engineering-handbook/blob/main/examples/prose-audit/templates/prose-audit-prompt.zh.md)。盘点和删减规则的示例在 [`examples/prose-audit/`](https://github.com/Atituiset/agent-engineering-handbook/tree/main/examples/prose-audit)。来源是作者观点，帖子没有分数（[XC-046](/sources/x/context#xc-046)）。

- [ ] 列出每一份 AGENTS.md、skill、规则和规格文档，记下字节数
- [ ] 每条主张归入一类：复述代码或类型（删）、可以机械执行（先写成 lint / 类型 / 测试，再删散文）、无法再化约的判断（只有短才留下）
- [ ] 根目录说明只保留自动检查抓不到的事
- [ ] 跑评测之前先写下删减规则。帖子里的例子是：较大的那组文字，除非中位数比更小的那组至少高 2 分，否则丢掉。2 分是例子，不是结果
- [ ] 每种条件 3 次全新的隔离重复；提交之间只差被测的文字。A 为全部说明，B 为领域说明，C 为最短根说明
- [ ] 核对过程记录：文件是被打开了，还是只出现在系统提示里
- [ ] 打分只看去掉分支名、SHA 和笔记之后的 diff 与构建产物；裁判用另一个模型，并加上自动探测测试
- [ ] 记分表要写出从未打开的文档、文字在哪里有帮助或有害；没通过规则的删掉。反复出现的失败写成测试或 lint

## 与传统软件工程认知的对比

这些清单里大部分条目并不新：一键构建、快速测试、小 PR、最小权限、代码评审、ADR、度量交付结果——都是经典的工程纪律。新增的只有三类：

1. **面向智能体的上下文管理**（AGENTS.md 写法、会话卫生、按需加载）；
2. **保护检查本身**（受保护文件、规则从基础分支读取、监视作弊）；
3. **harness 的定期删减**（progression testing）。

**选择理由**：如果你的团队已经有扎实的工程基础，接入智能体的大部分工作是「把已有纪律机械化并对智能体可读」；如果没有，智能体会以更快的速度放大这些缺失（[RS03](/sources/research#rs03)）。先补基础，再谈提效。
