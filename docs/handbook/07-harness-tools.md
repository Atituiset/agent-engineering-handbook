# 07 · 工具与 Harness：hooks、skills、子智能体、MCP

[[toc]]

## 要点

- **从「朴素」开始。** Claude Code 的创建者本人的配置「出奇地朴素」；先用默认配置，遇到具体问题再加机制。
- **每种机制解决一类问题**：规则文件 → 常驻知识；skills → 按需知识与流程；hooks → 必须执行的确定性动作；子智能体 → 上下文隔离；MCP/CLI → 外部能力。
- **优先 CLI 与脚本**，它们可组合、可复用、对人和智能体都友好；MCP 用于真正需要的集成。
- **多智能体：读可以并行，写保持单线程**，并设计好编排者与评判者。循环里的检查必须可程序判定；图上的边必须是真实数据依赖，确定性合并不要走模型。见 [循环与图](#loops-graphs)。
- **动态工作流把「谁来编排」交给智能体**：agent / parallel / pipeline 三个原语 + 六种常见模式；它多花 token，只给「长、并行、对抗式」的任务用。读不可信内容的智能体与有权限的智能体要**拆开**（quarantine），中间只放校验器。见 [§10](#dynamic-workflows)。
- **harness 里的每条规则都编码了一个会过期的假设**，要定期删减。
- **成本主要由上下文决定**：让提示缓存命中、不需要延续就开新会话、按任务选模型和推理强度，并先设预算。

## 1. 术语：harness 由什么组成

Dex Horthy 把 harness engineering 定义为：设计一个现成智能体的**集成点**——commands、hooks、skills、agents、MCP 等（[X10](/sources/x-posts#x10)）。Böckeler 为编码智能体的上下文配置建立了术语表，区分「谁决定加载」（人、智能体、软件）以及「是否保证被加载」（[TW05](/sources/thoughtworks#tw05)）。据此可以画出一张选型表：

| 机制 | 谁决定加载/执行 | 是否保证 | 适合放什么 | 来源 |
| --- | --- | --- | --- | --- |
| 规则文件（AGENTS.md / CLAUDE.md） | 软件，每次会话 | 加载保证，遵守不保证 | 命令、边界、非标准约定、坑点 | [AN02](/sources/anthropic#an02)、[OA03](/sources/openai#oa03) |
| 路径规则 | 软件，按文件匹配 | 同上 | 某个子系统的约定 | [VD02](/sources/vendors#vd02)、[BT13](/sources/bigtech#bt13) |
| Skills | 智能体按描述判断 | 不保证被调用 | 专项流程、领域知识、脚本 | [AN05](/sources/anthropic#an05)、[AN14](/sources/anthropic#an14) |
| Slash 命令 / 自定义智能体 | 人显式调用 | 调用即执行 | 可复用工作流 | [BT18](/sources/bigtech#bt18)、[BT19](/sources/bigtech#bt19) |
| Hooks | 软件，生命周期事件 | **确定性** | 格式化、拦截、强制测试 | [AN03](/sources/anthropic#an03) |
| 子智能体 | 主智能体或人 | 调用即执行 | 探索、测试、评审等噪声大的工作 | [AN04](/sources/anthropic#an04) |
| MCP 服务器 / CLI | 智能体 | 工具可用 ≠ 被正确使用 | 外部系统、内部工具 | [OS12](/sources/open-source#os12) |
| 权限与沙箱 | 软件 | **确定性** | 能做什么、不能做什么 | [AN26](/sources/anthropic#an26)、[AN27](/sources/anthropic#an27) |

Yarchi 把 harness 收成循环、工具、记忆、状态、权限、验证六个决定的清单，逐段笔记见 [Yarchi：如何设计 Agent Harness——六个决定](/notes/2026-12-06-yarchi-agent-harness-six-decisions)；其中「谁说完成」对应 [第 06 章](./06-review-collaboration) 的分层评审和 [第 16 章](./16-agent-evals) 的评测集，文中数字大多没给出处。

另一个常见的术语是 **A2A（Agent2Agent）**：它是让不同厂商的智能体相互发现、通信和委派任务的开放协议。按官方的定位，MCP 连接智能体与工具和数据，A2A 连接智能体与智能体（[OS17](/sources/open-source#os17)）。对多数编码工作流来说，它目前属于平台层，本手册不展开。

## 2. 从朴素开始

Boris Cherny 说自己的配置「出奇地朴素」，开箱即用就很好，团队里每个人用法都不同（[X05](/sources/x-posts#x05)）。Anthropic 为新模型删减了大部分系统提示（[X07](/sources/x-posts#x07)）。Armin Ronacher 的原则是保持简单——自定义工具就是智能体可以直接运行的普通脚本（[PR17](/sources/practitioners#pr17)）。

**建议的演进顺序**：默认配置 → 精简的 AGENTS.md（命令 + 边界）→ 格式化/lint 的 hook → 一个 verify skill → 按需加子智能体与 MCP。每一步都由一个**具体的、反复出现的失败**驱动，而不是因为「别人都这么配」。

## 3. Hooks：把「必须」变成确定性

Hooks 在工具调用前后、会话结束等事件上执行 shell 命令（[AN03](/sources/anthropic#an03)）。典型用途：

- 编辑后自动格式化与 lint，把错误反馈给智能体；
- 拦截对受保护文件（lint 配置、CI、架构测试、迁移脚本）的修改；
- 在「宣布完成」前强制跑测试；
- 拦截危险命令。

判断标准（[AN01](/sources/anthropic#an01)）：不能有例外的规则 → hook；只是偏好 → 留在规则文件里，或删掉。Kiro 也把 hooks 作为与 specs 并列的核心机制（[VD15](/sources/vendors#vd15)）。

## 4. Skills：按需加载的专业知识

Skills 是「文件夹 + SKILL.md + 脚本/资源」，启动时只看名称与描述（[AN14](/sources/anthropic#an14)）。Anthropic 内部有数百个 skills，经验是（[AN21](/sources/anthropic#an21)）：

- 一个 skill 只做一类事；
- 重点写 **gotchas**，而不是模型已知的常识；
- 用脚本承载确定性步骤。

Simon Willison 认为 skills 可能比 MCP 更具影响力，因为它的简洁（[PR06](/sources/practitioners#pr06)）。Greg Brockman 要求 OpenAI 团队把让 Codex 做过的事都写成 skill 并提交到共享仓库（[X04](/sources/x-posts#x04)）。

**注意**：skill 可能不被调用（[VD11](/sources/vendors#vd11) 中 56% 的用例没调用）。必须执行的流程不要只靠 skill，要用 hook 或明确的命令触发。一份 skill 或规则文件要不要继续占着上下文，可以先盘点、能检查的改成 lint，再用盲法消融看较大的那组文字有没有赢过更小的（[第 02 章 §8](./02-context-engineering#prose-audit)，作者观点）。

> **现成的 skills 去哪找**：各大厂官方仓库、GitHub 高星技能集、各工具的加载路径对照，以及引入第三方 skill 的安全审查清单，见 [第 13 章 · Skills 生态](./13-skills-catalog)。

## 5. 工具设计：接口比示例重要

- 工具是确定性系统与非确定性智能体之间的契约；少而精，命名空间清晰，返回有意义的信息，用真实任务评测（[AN11](/sources/anthropic#an11)）。
- 最有价值的工具是「让模型自己找上下文」的工具（[AN20](/sources/anthropic#an20)）。
- 新一代模型下，与其给使用示例，不如设计更有表达力的参数——示例会把模型限制在特定探索空间（[X07](/sources/x-posts#x07)）。
- 自定义 lint 的报错信息写入修复说明（[OA01](/sources/openai#oa01)）。

### CLI vs MCP {#cli-vs-mcp}

Armin Ronacher 质疑 MCP 的可组合性与 token 成本，主张让模型写代码/脚本完成任务（[PR18](/sources/practitioners#pr18)）；Anthropic 自己也推出了「用代码执行调用 MCP」的方案，称 token 最多降低 98.7%（[AN15](/sources/anthropic#an15)，厂商自报）；Guillermo Rauch 提倡回归 Unix、CLI 与 Markdown（[X11](/sources/x-posts#x11)）。另一方面，MCP 已成为跨厂商的连接标准（[OS12](/sources/open-source#os12)），Greg Brockman 也建议通过 CLI **或** MCP 让内部工具对智能体可用（[X04](/sources/x-posts#x04)）。

**取舍**：内部工具优先做成好用的 CLI（人和智能体都能用、可脚本化、可测试）；需要认证、跨应用或供应商已提供的集成用 MCP；注意每个 MCP 服务器都扩大攻击面。远程 MCP 服务器按规范要走 OAuth 2.1 授权，并且不得透传令牌；第三方服务器的工具描述本身可能藏着指令。接入前的审查清单见 [第 09 章 §3](./09-security#_3-供应链-新的攻击面)。

**编排工具里的同一个选择**：当问题从「一个 harness 里的智能体怎么用工具」变成「编排工具把 Claude Code、Codex 这类彼此隔离的 harness 组成团队」时，同样的分歧出现在第一步——怎么让模型知道自己跑在编排工具里、并且能唤起其他智能体。Erwin 的文章（edison_aware 的中译，[XT-044](/sources/x/tools#xt-044)）把两条路对照如下，这是**作者观点，文中没有评测数据**。逐段阅读笔记见 [Edison 译 Erwin：从零设计多 Agent 编排工具](/notes/2026-12-05-edison-erwin-multi-agent-orchestration)。

| 维度 | MCP（文中举 T3 Code） | CLI + Skill（文中举 Orca） |
| --- | --- | --- |
| 调用可靠性 | 高：参数类型和必填字段走模型原生的工具调用协议 | 中：模型要在终端里手拼字符串，可能记混参数名、转义出错，或不读 Skill 就凭印象猜命令 |
| 复杂流程编排 | 弱：每次工具调用都是一次独立往返 | 强：一次 Bash 调用里可以把 `git diff`、`jq`、`for` 循环串成流水线，一口气派发多个子任务 |
| 接入成本 | 中：有的 Agent 要额外装插件或手动配置 | 极低：只要能跑终端就能接入 |
| 上下文开销 | 较高：启动时就把已注册工具的完整 JSON Schema 放进上下文 | 低：按需加载 |

和上文的取舍一致：**需要强约束、参数必须填对的动作用 MCP，需要在一次调用里串流水线、要零安装接入的用 CLI**。选了 CLI 路线，就要补上 MCP 本来替你做的事——命令自己做参数校验、报错信息写明怎么改，并且对重复执行安全（幂等），见 [第 14 章 §8](./14-async-agents#orchestration)。MCP 的 schema 开销与 [§9](#_9-成本与模型选择) 说的「不用的 MCP 服务器关掉」同理。

## 6. 子智能体与多智能体

**子智能体**的主要价值是**保护主上下文**：把探索、工具输出、重试、中间推理交出去，只带回结论（[TW28](/sources/thoughtworks#tw28)、[PR11](/sources/practitioners#pr11)）。不要过度拆分。

**多智能体**的演进最能说明「经验会过期」：

| 时间 | 观点 | 来源 |
| --- | --- | --- |
| 2025-06 | 不要做多智能体：共享完整轨迹；并行子智能体的隐含决策会冲突 | Cognition（[VD05](/sources/vendors#vd05)） |
| 2025 | 多智能体在广度优先研究上更好，但 token 约为对话的 15 倍 | Anthropic（[AN12](/sources/anthropic#an12)） |
| 2026-01 | 平级自协调失败；规划者/工作者/评判者分层成功 | Cursor（[VD03](/sources/vendors#vd03)） |
| 2026-04 | 修正：多个智能体贡献智能（调研、审查、规划），**写操作保持单线程** | Cognition（[VD06](/sources/vendors#vd06)） |
| 2026 | 16 个并行智能体写 C 编译器；harness 与测试是关键 | Anthropic（[AN29](/sources/anthropic#an29)） |
| 2026-06 | 智能体按任务动态编写并编排自己的多智能体 harness（扇出并行、验证者智能体） | Anthropic（[AN23](/sources/anthropic#an23)） |

2026-06 这一行的动态工作流见 [§10](#dynamic-workflows)；跨 harness 的编排层（信箱、发件箱、交接）见 [第 14 章 §8](./14-async-agents#orchestration)。

**取舍**：默认单智能体 + 子智能体；只有当任务天然可并行（批量迁移、调研、多视角评审）且有清晰的编排者与评判者时才上多智能体；**写同一份代码的并行写手**仍然风险很高。Gas Town 这类大规模编排工具是激进实验（[OS10](/sources/open-source#os10)）。

## 循环与图：先写检查，边必须是真实数据依赖 {#loops-graphs}

下面这套拆法来自 Hanako 的文章《Loops and Graphs》（[XR-015](/sources/x/review#xr-015)）。它是**作者观点**，文中没有评测数据，不能当成已验证的效果声明。和本章已引用的动态工作流（[AN23](/sources/anthropic#an23)）可以对照着看：后者是产品化的编排手段（扇出、对抗验证、循环直到结束），前者把「循环」和「图」分开讲，强调检查必须可程序判定。逐段阅读笔记见 [Hanako：Loops and Graphs——只批准最后一步](/notes/2026-12-05-hanako-loops-and-graphs)。Whitemon 的 loop 与 graph 和这里高度重叠，多出来的是 harness 层和症状分诊，见 [Whitemon：Harness、Loop、Graph 三层——逐项核查与取舍](/notes/2026-12-06-whitemon-harness-loop-graph)；这篇没有自己的数据。

- **循环**在一个节点里面：生产 → 检查 → 纠正 → 重复，直到变绿。没有能失败的检查，就只是调度器。检查要先写，并写成程序能判定的条件（见 [第 05 章 §9](./05-verification#evidence-gate)）。
- **图**在节点之间：节点是有界的工作单元，边是真实的数据依赖。如果下一步并不读取上一步的输出，就不该画这条边，也不该空等。把「然后」当成边，是多余等待的常见来源。
- **节点类型**：拆分器、工人、代码节点、门控。合并、排序、去重、对比导出这类有唯一正确答案的步骤，用代码节点，不要交给模型——否则只是给本来没有方差的步骤加上成本、延迟和方差。
- **工人要有独立上下文。** 共用一个窗口时，后写的人会跟着先写的发现走，最后得到一份意见和三份回声。
- **两条回流。** 短纠正边：门控只把**出错的那一个单元**退回，不要整批打回（否则三个已通过的单元会被重写，可能再引入新问题）。回传字段建议带 `UNIT` / `VERDICT` / `REASON` / `EVIDENCE` / `SCOPE`，并写明只允许改哪些文件；同一单元最多纠正三次，三次仍红说明问题在拆分计划里，循环看不见计划。模板见 [`correction-return.txt`](https://github.com/Atituiset/agent-engineering-handbook/blob/main/examples/review-gates/templates/correction-return.txt)。长学习边：把从**已接受结果**里抽出的约束送回拆分器，而不是塞进单个工人的提示。手册的补充提醒：学习边可能把一次碰巧正确的路径写成永久约束，所以要有人确认这条约束是否可复用，并允许删除。
- **门控看爆炸半径和可逆性，不看模型置信度。** 置信度是模型唯一能直接影响的输入。可逆且范围小的改动可以先放行；可逆但影响面宽的，要过确定性检查；难以撤回的（迁移、删除、写生产数据）则关闭该通道，而不是把阈值调高。人应放在后果最大、最难撤回的那一步，而不是图的中间——人一旦成为中间节点，整张图就只能跟人读的速度走。

## 7. 长程任务的 harness

- **初始化 + 增量**：初始化智能体建立 `init.sh`、进度日志、功能清单与首个提交；增量智能体每次推进一项并留下交接产物（[AN17](/sources/anthropic#an17)）。
- **规格 + 里程碑 + 进度**：OpenAI 25 小时任务的组合（[OA06](/sources/openai#oa06)）。
- **循环**：Ralph 技术就是一个 bash 循环加规格与强反馈，但作者明确只用于绿地项目（[PR31](/sources/practitioners#pr31)）。
- **自主运行的条件**：auto mode 处理权限、/goal 或 /loop 推动、云端运行、**端到端自我验证**（[X06](/sources/x-posts#x06)）。把任务交给云端或 CI 里的智能体时，环境、权限、交接与并发怎么管，见 [第 14 章](./14-async-agents)。
- **审批疲劳**：用户批准了 93% 的权限请求，所以 Anthropic 用分类器代替逐条确认（[AN26](/sources/anthropic#an26)，厂商自报）。

## 8. harness 会过期

Anthropic 观察到 harness 编码了「模型做不到什么」的假设，这些假设随模型进步迅速过时，因此把「大脑」「手」「会话」解耦（[AN30](/sources/anthropic#an30)）。Armin Ronacher 发现高层 SDK 抽象在真实工具调用面前会破裂（[PR19](/sources/practitioners#pr19)）。12-Factor Agents 主张拥有你的提示、上下文窗口与控制流（[OS02](/sources/open-source#os02)）。实践上：**给每条规则、hook、skill 标注它要解决的失败**，换模型时逐条验证是否仍然需要（[TW20](/sources/thoughtworks#tw20)）。

## 9. 成本与模型选择

成本不是单独的话题：花多少钱，基本由上下文怎么管决定，所以它和 [第 02 章](./02-context-engineering) 用的是同一套机制。P17「成本与 token 意识」有 167 位独立支持（[佐证](/compare/evidence#p17)）。

- **让提示缓存命中。** Anthropic 和 OpenAI 的提示缓存都按**前缀**复用：多数模型的缓存读取只按普通输入价的 0.1 倍计，写入则更贵（[AN39](/sources/anthropic#an39)、[OA12](/sources/openai#oa12)）。所以系统提示、工具定义、AGENTS.md 这些放在开头的内容，会话中途不要改；换模型、增减工具都会让缓存失效。Claude Code 的 `/usage` 会显示缓存命中率和未命中次数（[AN38](/sources/anthropic#an38)）。Anthropic API 的缓存默认 5 分钟过期（可选 1 小时），离开超过缓存寿命再回来，下一条消息就要重新处理全部上下文（[AN38](/sources/anthropic#an38)、[AN39](/sources/anthropic#an39)）。这与 Manus 总结的「前缀稳定、只追加」是同一个道理（[VD17](/sources/vendors#vd17)）。
- **能开新会话就别压缩。** `/compact` 要读一遍它要摘要的整段对话，本身就是一次大请求；不需要延续时，用 `/clear` 开新会话（[AN38](/sources/anthropic#an38)）。工具调用多的长任务，可以用 context editing 自动清掉已经过期的工具结果（[AN40](/sources/anthropic#an40)）。
- **模型和推理强度按任务选。** Anthropic 的建议是多数编码任务用较便宜的模型，复杂的架构决策和多步推理才用最强的模型，简单的子智能体可以单独指定小模型（[AN38](/sources/anthropic#an38)）。effort 主要调节模型做多少验证与边界测试：头脑风暴和小改用低档，重要的验证用高档（[AN22](/sources/anthropic#an22)）。
- **工具与并行都有账单。** 不用的 MCP 服务器关掉，有 CLI 时优先用 CLI（[AN38](/sources/anthropic#an38)，与本章 §5 一致）。每个子智能体都会单独发请求（[AN38](/sources/anthropic#an38)），多智能体研究的 token 约为普通对话的 15 倍（[AN12](/sources/anthropic#an12)），所以并行要有理由（[第 10 章 · 反模式 19](./10-anti-patterns#_19-把并行当成默认加速器)）。
- **先设预算，再扩大范围。** Anthropic 文档给出的企业部署平均成本约为每位开发者每个活跃日 13 美元（[AN38](/sources/anthropic#an38)，厂商自报），并建议先用小范围试点建立基线。团队层面设花费上限，把成本按人、按任务类型拆开，并接入遥测（[第 08 章 §8](./08-team-process#_8-遥测-看见智能体在做什么)）。比总花费更有用的指标是「每个合并 PR 的成本」。
- **本地或开放权重模型，主要是数据边界的选择。** 开放权重的编码模型也已经用大规模并行环境做智能体式训练（[AL12](/sources/research#al12)，团队自报）；商业工具的数据边界则要单独评估（[BD19](/sources/security#bd19)）。但能力和风险要实测：一项研究中开源模型推荐不存在的包的比例约为商业模型的四倍（21.7% 对 5.2%，[SC03](/sources/security#sc03)），用本地模型时依赖校验更不能省。

## 10. 动态工作流：agent / pipeline / parallel 与隔离 {#dynamic-workflows}

Anthropic Claude Code 团队的 Thariq Shihipar 与 Sid Bidasaria 介绍了动态工作流（dynamic workflows）：Claude 为当前任务现写一个 JavaScript 文件，用几个特殊函数拉起并协调子智能体，相当于「按任务现场写的 harness」（[XT-043](/sources/x/tools#xt-043)，内容基本相同的博客版见 [AN23](/sources/anthropic#an23)）。以下全部是**厂商员工的自述（作者自报）**，没有独立评测；作者自己也说最佳实践仍在形成。逐段阅读笔记见 [trq212：Claude Code 的动态工作流](/notes/2026-12-05-trq212-dynamic-workflows)。本节的可运行示例是 Python 版的结构演示，不是 Claude Code 的接口：[`examples/orchestration/`](https://github.com/Atituiset/agent-engineering-handbook/tree/main/examples/orchestration)。

### 10.1 为什么要拆出去

文章点名了单个上下文窗口里长任务容易出现的三种失败：

| 失败模式 | 文章里的描述 | 对应的手册章节 |
| --- | --- | --- |
| 智能体偷懒（agentic laziness） | 复杂的多部分任务做到一部分就宣布完成，例如安全评审 50 项只处理了 20 项 | [第 05 章](./05-verification#evidence-gate)：完成要附证据 |
| 自我偏好（self-preferential bias） | 倾向于偏爱自己的结果，尤其是让它按量表自己验证或打分时 | [第 06 章](./06-review-collaboration)：评审者用独立上下文 |
| 目标漂移（goal drift） | 多轮之后逐渐偏离原目标，压缩摘要有损，边界条件和「不要做 X」容易丢 | [第 02 章](./02-context-engineering)：把约束放进文件和检查，而不是靠对话记忆 |

做法是让多个有独立上下文、目标聚焦的智能体各管一段，而不是让一个窗口既规划又执行。

### 10.2 三个原语

| 原语 | 作用 | 示例里的对应 |
| --- | --- | --- |
| `agent()` | 拉起一个子智能体 | `Workflow.agent(spec, payload)` |
| `parallel()` | 组合多个互不依赖的调用并发执行 | `Workflow.parallel(thunks)`：全部结束后按原顺序返回，是一个**屏障** |
| `pipeline()` | 把多个阶段串起来 | `Workflow.pipeline(items, stages)`：条目之间并行，同一条目按阶段顺序，单个条目失败不连累其他条目 |

三个函数的名字和一句话说明来自博客版的图注；参数细节原文没有给出，示例里的签名是自拟的。文章还说：工作流可以决定每个智能体用哪个模型、是否放进独立的 worktree，也就是按任务选智能水平和隔离程度；工作流被中断后恢复会话，可以从断点继续（示例里用检查点文件表达）；`JSON`、`Math`、`Array` 这类普通 JavaScript 函数用来处理数据。**有唯一正确答案的步骤（合并、排序、去重）仍应写成代码节点**，不要交给模型，原因见 [循环与图](#loops-graphs)。

### 10.3 六种常用模式

文章列出的模式，可以组合使用：

| 模式 | 做法 | 手册的补充 |
| --- | --- | --- |
| 分类再行动（classify-and-act） | 先由分类智能体判断任务类型，再路由给不同的智能体；或最后用分类器决定输出 | 分类结果要限定为枚举，见 §10.4 |
| 扇出再综合（fan-out-and-synthesize） | 拆成许多小步骤各跑一个智能体，再综合；每步有干净的上下文，互不污染。综合是屏障：等所有扇出结束，把结构化输出合并成一份 | 合并用代码做；让每个子智能体返回结构化输出，而不是长文 |
| 对抗验证（adversarial verification） | 每个被拉起的智能体，都另起一个智能体按量表或标准去验证它的输出 | 验证者要有独立上下文；量表要能被程序或人复核，否则只是两个乐观的评审者互相同意 |
| 生成再过滤（generate-and-filter） | 先生成一批想法，再按量表或验证过滤、去重，只留最好的 | 去重属于代码节点 |
| 锦标赛（tournament） | N 个智能体用不同办法做同一件事，再由裁判智能体两两比较，直到决出胜者 | 文章说两两比较比绝对打分更可靠；与第 16 章的做法一致：两两比较要换位各问一次（[EV03](/sources/evals#ev03)） |
| 循环直到完成（loop until done） | 工作量未知时，循环拉起智能体，直到满足停止条件（没有新发现、日志里没有错误），而不是固定轮数 | 停止条件必须程序可判定，并且**仍要设回合上限**（[第 06 章](./06-review-collaboration#review-cycles)），否则就是不收敛的调度器 |

文章列举的用途包括迁移与重构、深度调研、逐条核实、大批量排序、规则遵守检查、根因调查（用互不相交的证据生成假设，再交给验证者和反驳者）、大规模分诊、风格类探索、轻量评测和模型路由。其中 Bun 从 Zig 重写为 Rust 用了工作流这一说法是作者转述，手册没有核对原帖，只作线索。

### 10.4 隔离（quarantine）：读不可信内容的，不做高权限的事

文章在分诊场景里提到 quarantine：禁止读取不可信公开内容的智能体执行高权限动作，高权限动作交给负责行动的智能体。这是 [第 09 章](./09-security#_2-架构级防御) 的架构级防御在工作流里的形状，与 Meta 的 Rule of Two（[SC10](/sources/security#sc10)）、CaMeL 的控制流与数据流分离（[SC11](/sources/security#sc11)）、提示注入设计模式（[SC02](/sources/security#sc02)）同属一类做法。文章只写了原则；下面三条是手册给出的**落地方式**，示例都有对应测试：

1. **读取者只读。** 读 issue、评论、网页、邮件的智能体不持有写、发消息、联网、删除这类能力；配置上就拒绝（`Quarantine` 构造时检查，`Workflow.agent` 运行时再查一次）。即使它被正文里的指令劫持，越权动作也会被拒绝并记录。
2. **输出先过校验再往下走。** 读取者的输出必须符合固定模式：枚举、有范围的整数、固定格式的 ID，**没有自由文本**，多余字段直接拒绝。校验由代码做，不是让另一个模型「看一眼」。没通过的条目交给人，不重试到通过为止。
3. **行动者只看得到校验后的数据。** 行动者（有写权限）只接受 `Clean` 对象，看不到原始正文；传入未经校验的数据会直接抛错。

示例 `triage_demo.py` 用两个夹具演示：正常 issue 全部走完；带注入的 issue 里，一条因为读取者试图越权删除而失败，一条因为输出里多了未声明的字段而被校验拒绝，两条都进入 `escalated`，没有一条流到行动者。它不能证明真实模型会怎样被注入，「被劫持」是桩代码模拟的；它证明的是边界本身：**权限和不可信输入没有出现在同一个智能体身上**。

### 10.5 什么时候不要用

文章自己的提醒是：动态工作流常常消耗更多 token，要想清楚什么时候用；对常规编码任务，要问自己真的需要更多算力吗，例如大多数传统编码任务不需要五人评审小组。手册的建议与 [§6](#_6-子智能体与多智能体) 一致：默认单智能体加子智能体；任务天然可并行、需要对抗验证或长时间运行时再上工作流。文章说可以给工作流设显式的 token 预算（例如提示「use 10k tokens」来设上限），并建议配合 `/goal`（硬性完成条件）和 `/loop`（定期重复）；手册示例里的 `budget` 参数表达同样的意思，单位是桩调用的成本，不是真实 token。预算用完后，条目交给人，而不是悄悄降低标准。

### 10.6 保存与分享

文章建议把常用的工作流保存起来（放进 `~/.claude/workflows`，或放进 skill 目录并在 `SKILL.md` 里引用），并把 skill 里的工作流当作**模板而不是必须逐字执行的脚本**。共享出去的工作流文件本质上是会调度智能体的代码，要像 skill 一样先审再用：先看它给了每个智能体哪些能力，有没有读不可信内容又带写权限的智能体，再决定要不要放进团队仓库（[第 13 章](./13-skills-catalog)）。

> **证据强度**：三种失败模式与六种模式是 Anthropic 员工的**自述（作者自报）**，没有对照实验；「分层、扇出、对抗验证」与 Cursor 的规划者/工作者/评判者结论（[VD03](/sources/vendors#vd03)）和 Hanako 的循环与图（[XR-015](/sources/x/review#xr-015)）方向一致，但这是同类观点的相互印证，不是独立评测。隔离（quarantine）原则与第 09 章的安全文献一致；文章没有给出具体的校验方式，§10.4 的三条落地方式是手册自己的做法。

## 2026-11 新证据：工具越多越好？大量异议 {#new-evidence}

P13「Skills 等可复用指令按需加载」的独立支持数在全库最高（355）。异议合计 20（关键词自动检出的疑似异议 15，人工读过后确认的异议 5）；人工确认的 5 条与 P08 并列全库最多。下方对比表「355／20」中的 20 就是这两类之和。这说明它很热门，不等于它已被证明有效。

- **确定性机制优先**：掘金作者团队用 Skill 做提交前检查时「时灵时不灵」，换成 PreToolUse Hook 后才稳定。他们的规矩是能用 Hook 表达就别退回提示词约束（[CN41](/sources/chinese#cn41)）。官方中文文档也把机制按「非确定性 vs 确定性」两列对照（[CN29](/sources/chinese#cn29)）。这**加强**了 P12（164 位独立支持）。
- **skills/MCP 的异议**：Burke Holland 认为 99% 的 MCP、功能和 skill 都是噪声（[XT-019](/sources/x/tools#xt-019)）。Thorsten Ball 说 Amp 聚会的共识是，由人按序手动调用的 skill「金字塔」是反模式（[XT-042](/sources/x/tools#xt-042)）。Vercel 的评测里 skill 常常未被调用（[HN15](/sources/hackernews#hn15)）。Boris Cherny 也发布了清理未用 skills/MCP 的命令（[XC-018](/sources/x/context#xc-018)）。
- **子智能体被滥用**：dex 认为子智能体自 2025 年中以来被过度使用，并行不能替代深思熟虑的上下文管理（[XT-030](/sources/x/tools#xt-030)）。另一位作者列出多智能体的问题：没有共享状态、Git 冲突、上下文污染（[XA-006](/sources/x/parallel#xa-006)）。
- **harness 比模型更重要**：HN 高热讨论「只改 harness 就提升了 15 个模型的编码表现」（[HN07](/sources/hackernews#hn07)），与腾讯、美团把评测与门禁放进 harness 的做法一致（[CN20](/sources/chinese#cn20)、[CN24](/sources/chinese#cn24)）。

**结论调整**：本章原本建议「按需加载 skills」。现在补充两条前提：先确认它真的会被调用；数量宁少勿多，并在换模型时重新评估。

同一 Prompt 下，功能正确并不等于可交付。字节洪定坤的对照实验（团队自报、尚未独立验证）：功能正确率约 80%，但“可交付性”只有 40–60 分，接入 Harness 基建后升到约 80 分（[BD01](/sources/chinese#bd01)）。腾讯云 ADP 把这个关系写成 Agent = Model + Harness（[TX06](/sources/chinese#tx06)）。从单次 Harness 再往上，蚂蚁阿福的做法是“先可靠修好单个 badcase，再持续修复”（议题摘要，未见全文，[AL28](/sources/chinese#al28)）；Qoder 的“专家团”把调研、编码、验证、自动评审拆给多个 Agent（议题摘要，未见全文，[AL23](/sources/chinese#al23)）。沙箱也正在变成基建：阿里 OpenSandbox 内部周创建量超千万（团队自报，[AL07](/sources/chinese#al07)），腾讯则开源了 CubeSandbox（议题摘要，未见全文，[TX19](/sources/open-source#tx19)）。

## 与传统软件工程认知的对比

| 维度 | 传统认知 | 智能体时代 | 判断 | 佐证（支持／异议） |
| --- | --- | --- | --- | --- |
| 开发环境 | IDE 配置是个人偏好 | harness 是团队资产，应入库、评审、版本化（[X04](/sources/x-posts#x04)） | **修正** | [P13 · 355／20](/compare/evidence#p13) |
| 工具选择 | 选功能最强的框架 | 选「无聊」、稳定、在训练数据中常见、可在仓库内完全推理的技术（[OA01](/sources/openai#oa01)） | **延续**「选择无聊技术」，**待验证**：独立佐证只有 5 位 | [P20 · 5／0](/compare/evidence#p20) |
| Unix 哲学 | 小工具、可组合、文本接口 | 对智能体同样最友好（[X11](/sources/x-posts#x11)、[PR17](/sources/practitioners#pr17)） | **延续并加强** | [P14 · 304／7](/compare/evidence#p14) |
| 抽象层 | 高层框架提效 | 智能体框架的高层抽象常常破裂，需要拥有控制流（[PR19](/sources/practitioners#pr19)、[OS02](/sources/open-source#os02)） | **谨慎** | — |
| 并发 | 多线程写共享状态需要锁与协调 | 多智能体写同一代码库面临同样问题：读并行、写串行（[VD06](/sources/vendors#vd06)） | **延续**：经典并发智慧直接适用 | [P11 · 209／17](/compare/evidence#p11) |
| 自动化脚本 | 一次性脚本可以随便写 | 脚本成为智能体的工具，要有清晰接口与报错 | **修正** | [P14 · 304／7](/compare/evidence#p14) |
| 编排 | 工作流引擎里的静态流水线，事先画好 | 智能体可以按任务现场写编排脚本（agent / parallel / pipeline），但读不可信内容与做高权限动作要拆开（[XT-043](/sources/x/tools#xt-043)） | **待验证**：厂商员工自述，没有独立评测 | — |

> 「佐证」列：原则编号 · 独立支持作者数／异议数（疑似 + 人工确认），关键词自动归类，口径见 [共识度/佐证](/compare/evidence)。

**选择理由**：Harness 本质上是**开发者平台工程**在智能体上的投影——过去平台团队为人提供脚手架、CI 模板、内部 CLI，现在同样的东西要对智能体可读、可调用。经典的 Unix 哲学、选择无聊技术、并发控制原则都直接适用。最大的新变化是「过期速度」：传统工具链几年才变一次，harness 的最佳实践每个模型代际都会变，所以要像对待代码一样对待它——有测试、有评审、能删除。

**证据强度**：成本的机制（缓存、压缩、模型选择）来自**厂商文档**，平均成本数字为**厂商自报**；「从简开始、按需增加」是**共识**；多智能体的价值是**分歧且在演化**；CLI vs MCP 是**分歧**；具体数字为**厂商自报**，例如 AN15 的「token 最多降低 98.7%」未见独立复测；新证据中标为「议题摘要」的条目只有会议摘要，未见全文，只作线索。
