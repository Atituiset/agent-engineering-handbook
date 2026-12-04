# 07 · 工具与 Harness：hooks、skills、子智能体、MCP

[[toc]]

## 要点

- **从「朴素」开始。** Claude Code 的创建者本人的配置「出奇地朴素」；先用默认配置，遇到具体问题再加机制。
- **每种机制解决一类问题**：规则文件 → 常驻知识；skills → 按需知识与流程；hooks → 必须执行的确定性动作；子智能体 → 上下文隔离；MCP/CLI → 外部能力。
- **优先 CLI 与脚本**，它们可组合、可复用、对人和智能体都友好；MCP 用于真正需要的集成。
- **多智能体：读可以并行，写保持单线程**，并设计好编排者与评判者。循环里的检查必须可程序判定；图上的边必须是真实数据依赖，确定性合并不要走模型。见 [循环与图](#loops-graphs)。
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

**注意**：skill 可能不被调用（[VD11](/sources/vendors#vd11) 中 56% 的用例没调用）。必须执行的流程不要只靠 skill，要用 hook 或明确的命令触发。

> **现成的 skills 去哪找**：各大厂官方仓库、GitHub 高星技能集、各工具的加载路径对照，以及引入第三方 skill 的安全审查清单，见 [第 13 章 · Skills 生态](./13-skills-catalog)。

## 5. 工具设计：接口比示例重要

- 工具是确定性系统与非确定性智能体之间的契约；少而精，命名空间清晰，返回有意义的信息，用真实任务评测（[AN11](/sources/anthropic#an11)）。
- 最有价值的工具是「让模型自己找上下文」的工具（[AN20](/sources/anthropic#an20)）。
- 新一代模型下，与其给使用示例，不如设计更有表达力的参数——示例会把模型限制在特定探索空间（[X07](/sources/x-posts#x07)）。
- 自定义 lint 的报错信息写入修复说明（[OA01](/sources/openai#oa01)）。

### CLI vs MCP

Armin Ronacher 质疑 MCP 的可组合性与 token 成本，主张让模型写代码/脚本完成任务（[PR18](/sources/practitioners#pr18)）；Anthropic 自己也推出了「用代码执行调用 MCP」的方案，称 token 最多降低 98.7%（[AN15](/sources/anthropic#an15)，厂商自报）；Guillermo Rauch 提倡回归 Unix、CLI 与 Markdown（[X11](/sources/x-posts#x11)）。另一方面，MCP 已成为跨厂商的连接标准（[OS12](/sources/open-source#os12)），Greg Brockman 也建议通过 CLI **或** MCP 让内部工具对智能体可用（[X04](/sources/x-posts#x04)）。

**取舍**：内部工具优先做成好用的 CLI（人和智能体都能用、可脚本化、可测试）；需要认证、跨应用或供应商已提供的集成用 MCP；注意每个 MCP 服务器都扩大攻击面。远程 MCP 服务器按规范要走 OAuth 2.1 授权，并且不得透传令牌；第三方服务器的工具描述本身可能藏着指令。接入前的审查清单见 [第 09 章 §3](./09-security#_3-供应链-新的攻击面)。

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

**取舍**：默认单智能体 + 子智能体；只有当任务天然可并行（批量迁移、调研、多视角评审）且有清晰的编排者与评判者时才上多智能体；**写同一份代码的并行写手**仍然风险很高。Gas Town 这类大规模编排工具是激进实验（[OS10](/sources/open-source#os10)）。

## 循环与图：先写检查，边必须是真实数据依赖 {#loops-graphs}

下面这套拆法来自 Hanako 的文章《Loops and Graphs》（[XR-015](/sources/x/review#xr-015)）。它是**作者观点**，文中没有评测数据，不能当成已验证的效果声明。和本章已引用的动态工作流（[AN23](/sources/anthropic#an23)）可以对照着看：后者是产品化的编排手段（扇出、对抗验证、循环直到结束），前者把「循环」和「图」分开讲，强调检查必须可程序判定。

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

> 「佐证」列：原则编号 · 独立支持作者数／异议数（疑似 + 人工确认），关键词自动归类，口径见 [共识度/佐证](/compare/evidence)。

**选择理由**：Harness 本质上是**开发者平台工程**在智能体上的投影——过去平台团队为人提供脚手架、CI 模板、内部 CLI，现在同样的东西要对智能体可读、可调用。经典的 Unix 哲学、选择无聊技术、并发控制原则都直接适用。最大的新变化是「过期速度」：传统工具链几年才变一次，harness 的最佳实践每个模型代际都会变，所以要像对待代码一样对待它——有测试、有评审、能删除。

**证据强度**：成本的机制（缓存、压缩、模型选择）来自**厂商文档**，平均成本数字为**厂商自报**；「从简开始、按需增加」是**共识**；多智能体的价值是**分歧且在演化**；CLI vs MCP 是**分歧**；具体数字为**厂商自报**，例如 AN15 的「token 最多降低 98.7%」未见独立复测；新证据中标为「议题摘要」的条目只有会议摘要，未见全文，只作线索。
