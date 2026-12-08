---
title: "Whitemon：Harness、Loop、Graph 三层——逐项核查与取舍"
date: 2026-12-06
source:
  - https://x.com/0xWhitemon/status/2119430401701621865
  - https://openai.com/index/harness-engineering/
  - https://www.anthropic.com/research/managed-agents
  - https://x.com/karpathy/status/2004607146781278521
  - https://x.com/mitchellh/status/2077788454860316915
  - https://x.com/bcherny/status/2030193932404150413
  - https://x.com/bcherny/status/2063792263067754658
  - https://x.com/steipete/status/2078277297791189132
---

[[toc]]

@0xWhitemon 用三层框架解释「agent 为什么不靠谱」：harness 给环境，loop 给能失败的检查，graph 给工作排形状。这一页核对它引用的来源，指出和已有分析的重叠与矛盾，并判断哪些能直接落进工程规则。文中 OpenAI 的数字为团队自报，Anthropic 的描述为厂商自述，凡我自己算的会注明。

## 来源

- **作者：** Whitemon（@0xWhitemon），粉丝约 7200，简介只写「things worth your scroll」，没有写明所属机构或职业
- **文章：** Harness, Loop, Graph: The 3 Layers That Decide If Your AI Agent Works，X Article，帖子本身只有一句话加文章链接
- **发布：** 2026 年 11 月 8 日 22:02（北京时间）
- **公开数据：** 曝光 7,077,696，点赞 1,793，书签 7,156，转发 237，回复 82，引用 52（抓取时）。书签约为点赞的 4 倍（我的计算），大家主要是当清单存下来
- **文章内嵌引用：** 9 条 X 帖子（Karpathy、Mitchell Hashimoto、Claude 官号、Boris Cherny 两条、Peter Steinberger、Santiago、Rohit 两条），6 张配图；全文没有外部链接，也没有代码仓库
- **我读过的材料：** 文章全文含内嵌的代码块，9 条被引用的帖子，OpenAI 的《Harness engineering: leveraging Codex in an agent-first world》（2026-02-11）全文，Anthropic 的《Scaling Managed Agents with stable interfaces》
- **没做到的：** 6 张配图我没有逐张查看；文中图片的内容多半与旁边的文字块重复，但这一点未核实

这是一篇综述加清单，不是研究：没有实验、没有自己的数据、没有可运行的代码，全部论据是对 OpenAI、Anthropic 与几位从业者言论的转述和重新组织。价值在于组织方式，所以这一页重点看框架本身是否站得住，以及转述是否忠实。

## 它主张什么

- agent 不靠谱，问题几乎总是模型外面的系统，而不是提示词，多数时候也不是模型本身。
- 这个系统有三层，各治一种故障：harness 给模型手、记忆和墙；loop 给一个真的会失败的检查；graph 给工作一个形状，让对的步骤在对的时间拿到对的输入。
- 排障顺序是：环境，然后反馈，然后流程。修错了层，可以白白调试一周。
- 每次失败都应当升级系统，并归档到拥有这类失败的那一层，而不是改提示词。

标题下的一句话是「同一个模型、同一个提示词，结果完全不同」。文章没有给出任何对比实验来支撑这句话，下面会回到这一点。

## 三层各说了什么

| 层 | 文章的具体做法 | 文章说它之后会坏在哪 |
| --- | --- | --- |
| Harness | 六个部件：契约（goal、inputs、output、constraints、done_when）；地图（根文件只放指针，细节按需加载）；工具（少而窄，每个有输入、输出、失败状态和权限等级）；记忆（决定、死路和未决风险写进文件和 git，不留在对话里）；墙（权限由模型之外的策略决定，同一个系统不得既编计划、又批风险、又执行副作用）；轨迹（加载了什么、调用了什么、改了什么、重试几次、花了多少）。另有「写两遍」：每条重要规则同时写成给智能体读的说明和它绕不过去的检查。 | 智能体能独立干一小时，然后说「应该都过了」。注意「应该」这个词：系统里没有任何东西保证它对。 |
| Loop | 触发、目标、状态、动作、证据、反馈、停止七个要素。核心规则是「别按自信循环，按证据循环」。证据强弱：确定性检查最强，其次是可观察的轨迹，再其次是独立上下文里的审查者，自述最弱。先写检查再写代码，且检查要在现有代码上先失败一次。反馈要写「期望什么、看到什么、在哪、范围、已试过的死路」。退出条件：重试上限、预算、同一结果出现两次就升级给人。 | 真实的工单不是一步：修 bug、查别处是否用同一个辅助函数、更新文档。一个智能体在一个上下文里串行做完，还给自己打分。问题不在任何一步里，而在步骤之间。 |
| Graph | 节点是有边界的任务，边是真实依赖，状态是节点之间留存的东西。「提前开始测试」：对每条箭头问，B 提前开始会坏什么，答案是没有就删掉这条箭头并行跑。四刀：按独立失败处切；每个 worker 独立上下文；答案不该变的就写成代码；通过的节点冻结，只重跑失败的。按撤回成本放行：一键撤回的随绿灯放行，要清理才能撤回的需要绿灯加轨迹加第二意见，无法撤回的由人签字，且不设分数阈值。 | 文章主动说明：大多数任务不需要图；能把五个节点折回一个 loop 而不损失什么，就折回去。 |

文末还有一份 16 项清单（harness 6 项，loop 5 项，graph 5 项），一张「症状对应哪一层」的表，一张「失败、教训、所属层」的表，和五个常见错误：太早画图、同一个模型写又评、「继续试」当 loop、harness 当杂物抽屉、怪模型。

## 引用逐条核查

| 文章说法 | 核查结果 | 结论 |
| --- | --- | --- |
| OpenAI 用 Codex 做出一个零行手写代码的产品；早期慢不是模型弱，而是环境没写清；修法不是「更努力」，而是问缺哪项能力，再让它对智能体可见、可执行 | 与 OpenAI 2026-02-11 原文一致，原文还写：团队自述约 100 行的根 AGENTS.md 只当目录，细节放在 docs 目录里。文章转述准确 | 属实 |
| Mitchell Hashimoto 说通用 agent harness 胜过他试过的每个自定义聊天框 | 原帖（2026-07-16）说的是：通用 harness 加 CLI 或 MCP，比他试过的每个产品内置的「随便问我」聊天框都好，理由是能用最新前沿模型、能混入更多上下文。文章的「custom chat box」范围略窄于原话的「产品内置聊天框」 | 基本属实，措辞略有放大 |
| Anthropic 基本把这一层当产品卖：模型推理、沙箱执行、会话日志在任一方崩溃后仍保留 | Claude 官号 2026-04-08 发布 Managed Agents，公测。「推理、执行、日志」三分对应 Anthropic 研究文章里的 harness、sandbox、session 三个可替换组件，会话日志是追加式记录，harness 崩溃后用 session id 取回日志从最后一个事件恢复。这个三分不在帖子里，而在那篇研究文章里 | 属实，但出处是另一篇文章 |
| Claude Code 把 loop 做成了命令 | Boris Cherny 2026-03-07 发帖：/loop 用来定时重复任务，一次最长 3 天 | 属实 |
| 造 Claude Code 的人的第 5 条建议就是 loop engineering | Boris Cherny 2026-06-08 的第 5 条是：确保 Claude 有端到端自我验证自己工作的办法，如浏览器扩展、手机模拟器 MCP、能启动完整服务。与「循环要有证据」同向 | 属实 |
| 7 月 Peter Steinberger 的一句问话得到 310 万次浏览 | 原帖 2026-07-18，「Are we still talking loops or did we shift to graphs yet?」，浏览 3,136,710 | 属实 |
| 时间线几小时内给出了回答 | Santiago 的回复在约 15 小时 51 分钟后（我的计算），Rohit 的帖子在约 33 小时后（我的计算），都不算「几小时」 | 略夸张 |
| Karpathy 去年年底的那句话，列的是三层混在一起 | Karpathy 2025-12-26 的原帖列了更长一串：agents、subagents、prompts、contexts、memory、modes、permissions、tools、plugins、skills、hooks、MCP、LSP、斜杠命令、workflows、IDE 集成。文章删掉了后几项；「这是三层搅在一句话里」是 Whitemon 自己的解读，Karpathy 没有这么说 | 引用属实，解读是作者的 |
| 2026 年这套系统终于有了名字：harness、loop、graph | 「harness engineering」至少在 OpenAI 2 月文章里已是标题；loop 与 graph 的说法在 7 月前后以话题标签形式流行，文章自己也承认 LangGraph 和 Google ADK 早就做节点、边、共享状态。名字是新的，结构不是 | 半对，文章已自我限定 |

## 和 Hanako 的重叠

[Hanako 的《Loops and Graphs》](./2026-12-05-hanako-loops-and-graphs.md)发表于 2026 年 8 月 23 日，早于这篇两个半月。对照两篇的结构，重合度很高，但 Whitemon 全文没有提到 Hanako，所以我无法判断是独立得出、同源于同一批讨论，还是受其影响。

| 概念 | Hanako（已分析） | Whitemon |
| --- | --- | --- |
| 检查要能失败 | 没有能在你不在场时判它失败的检查就只是调度器 | 检查要在现有代码上先失败一次；按证据循环，不按自信循环 |
| 假依赖 | 把「然后」当成边；删假依赖是单项最大提速 | 提前开始测试：B 提前开始什么都不坏，就删这条箭头 |
| 独立上下文 | 四个审计员共享窗口只买到一个观点加回声 | 四个智能体共享上下文是一个智能体戴四顶帽子 |
| 能用代码就不用模型 | 合并、排序、去重、对比写成代码节点 | 答案不该变的就写成代码：合并、排序、去重、计数 |
| 只重跑失败的 | 只退回出错单元并带 scope，同一单元最多修三次 | 通过的节点冻结，只带反馈重跑失败的；重试上限示例为 3 |
| 按撤回成本放行 | 三条通道，难以撤回的通道不开 | 三档，无法撤回的人签字，不给分数阈值 |

> **取舍**
>
> 对已经读过 Hanako 的人，Whitemon 的 loop 与 graph 两部分基本是同一套思路的另一种写法。真正新增的是 harness 部分（契约、地图、记忆文件、墙、轨迹、写两遍）、证据强弱的四级排序、反馈的 EXPECTED 与 SAW 格式，以及「症状对应哪一层」的诊断表。

## 证据强度

| 数字或说法 | 来源 | 标注 |
| --- | --- | --- |
| 曝光 7,077,696、点赞 1,793、书签 7,156 等 | X 公开数据，抓取时 | 平台数据 |
| Steinberger 帖子 3,136,710 次浏览 | X 公开数据，抓取时 | 平台数据，已核实 |
| OpenAI：约 100 行的 AGENTS.md 当目录；约一百万行代码；约 1,500 个 PR；3 名工程师起步后扩到 7 名；人均每天 3.5 个 PR；估计用时约为手写的十分之一 | OpenAI 原文 | 团队自报 |
| Anthropic：session、harness、sandbox 三个组件可独立替换；令牌不应能从沙箱里读到 | Anthropic 研究文章 | 厂商自述 |
| 文章自己的论断：「十个窄工具胜过四十个重叠工具」「通用 harness 好于自定义」 | 文章 | 作者断言，没有数据 |
| 「同一个模型、同一个提示词，结果完全不同」 | 文章标题下一句 | 作者断言，没有数据；见下方 HarnessTax 的相反证据 |

> **强度判断**
>
> 框架来自已发布的一手材料，转述大体准确；文章自己的增量判断没有任何经验证据。它是一个有用的组织方式和检查清单，不是被验证过的结论。

## 批评与局限

站得住的地方：

- 把一堆术语压成「环境、反馈、流程」三个问题，对排障有用，症状对应层的那张表可以直接当分诊单
- 「写两遍」把规则变成基础设施，与 OpenAI 用自定义 lint 和结构测试强制架构的做法一致
- 证据四级排序和 EXPECTED 与 SAW 的反馈格式简单可落地
- 「同一个系统不得既编计划、又批风险、又执行副作用」是一条正确的职责分离原则
- 主动说明大多数任务不需要 graph，并承认名字是新的

问题：

- 标题的核心断言「同一模型同一提示词结果完全不同」没有对比数据；[HarnessTax](./2026-12-05-harnesstax-how-much-harness-matters.md) 在 4 个基准上的结果恰恰是成功率几乎不变（作者自报），差别主要在成本
- 三层并不正交：文章自己说 loop 是单节点的 graph，loop 里又有 state 与 evidence，harness 里又有 memory 与 traces。三层是沟通工具，不是自然分类
- 「从上往下找第一个症状先修」的排障顺序没有验证
- 「同一结果出现两次就升级」假定检查是确定的。遇到不稳定的测试或带随机性的验证，会把噪声当成死路；比较的也是 saw 的文本，语义相同但文字不同的失败会漏判。这是我的批评
- 重试上限 3 次没有给理由，与 Hanako 的数字相同，也没有说为什么不是 2 或 5
- 全文几乎没有一个自己的案例或测量，「搭建三层」的承诺只兑现为几段示意代码与文本图
- 结尾是典型的互动引导：收藏、关注、转发给朋友

安全相关的一点：「墙」一节只说权限，没有谈凭证放在哪里。Anthropic 的研究文章明确指出，当不可信代码和令牌放在同一个容器里时，提示注入只需说服模型去读自己的环境，结构性的修法是让令牌根本无法从沙箱里触及。这正是「墙由模型之外的策略决定」应有的下一步，文章没有展开。

## 与已有分析的关系

| 已有分析 | 关系 |
| --- | --- |
| [Hanako：Loops and Graphs](./2026-12-05-hanako-loops-and-graphs.md) | 重叠最大，见上表。Whitemon 的 graph 部分可视为同一思路的再叙述。 |
| [HarnessTax](./2026-12-05-harnesstax-how-much-harness-matters.md) | 有张力：HarnessTax 的结果是固定模型换 harness 成功率几乎不变、成本中位数差 1.33 倍，Codex 开子智能体成本约 3 倍而成功率无可检测提升（均为作者自报）。这对「graph 一定更好」是一个提醒，也说明「结果完全不同」要具体指成本还是成功率。 |
| [Yarchi：设计 Harness 的六个决定](./2026-12-06-yarchi-agent-harness-six-decisions.md) | Yarchi 的六个决定（循环、工具、记忆、状态、权限、验证）与 Whitemon 的六个部件（契约、地图、工具、记忆、墙、轨迹）大面积重合，对应关系是：工具对工具，记忆对记忆与状态，墙对权限，契约里的 done_when 对验证。差别是 Whitemon 多了地图和轨迹，Yarchi 多了循环与状态的单列。这是我的对应。 |
| [Grootendorst：Agent Harness 图解](./2026-12-05-grootendorst-agent-harness-visual-guide.md) | 同一立场：模型之外的软件决定行为。Grootendorst 是读源码得出的横向对比，Whitemon 只是论断。 |
| [Addy：Claude Code 团队评审](./2026-12-05-addy-osmani-claude-code-review.md) | 「按撤回成本放行」与按路径风险分级、机器人批准不占名额是同一种思路的两种说法。 |
| [Versun：个人版评审](./2026-12-06-versun-code-review-tips.md) | PROGRESS.md 的「已试、已知、下一步、禁区」与 Versun 的评审 artifact、checkpoint 是同类的落盘做法；两人都要求审查者与产出者分离、轮次有上限。 |
| [Jasper：五套免费配置](./2026-12-06-jasper-five-free-ai-configs.md) | Cloudflare 的验证者与猎手各自独立上下文，对应证据排序里的「独立审查者」一级。 |
| [trq212：动态工作流](./2026-12-05-trq212-dynamic-workflows.md) | 「墙」与 quarantine 同向：高权限动作与读不可信内容的智能体拆开。 |
| [Edison 译 Erwin](./2026-12-05-edison-erwin-multi-agent-orchestration.md) | 状态落文件、交接靠增量上下文，与记忆一节同类。 |
| [LangChain：线上轨迹做评测集](./2026-12-05-langchain-trace-finetune.md) | 「每次失败升级系统」与从真实失败里挖评测样本是同一个循环，不同之处是 Whitemon 把教训存成规则与检查，LangChain 把它们存成评测样本。 |
| [onevcat：工程治理](./2026-12-05-onevcat-surviving-large-codebases.md) | 契约里的 done_when 与「先讨论、再委托」的决策锚点对应。 |
| [pstack：先深入再提速](./2026-12-06-pstack-guide-go-deep-first.md) | 「先把检查写好、先试跑一个 loop、再画图」与 pstack 的先证明再并行同向。 |

## 手册落点建议

1. 第 11 章检查清单：加入「哪一层坏了」的症状分诊表，以及 16 项清单中不与现有条目重复的部分。这是这篇最直接可复用的东西。
2. 第 16 章评测：加入「失败、教训、所属层」这张表，作为从失败到规则或评测样本的路由；与已收录的 LangChain 一节交叉链接。
3. 第 06 章评审与协作：在 Hanako 一节后加一段「证据四级」，并指出 Whitemon 与 Hanako 重叠，避免重复写；要引用时以 Hanako 为先。
4. examples：如果要加脚本，我建议加一个检查，要求每份任务契约必须含 done_when，且其中至少一条在现有代码上失败。这是我的建议，不是文章给的。
5. 阅读笔记栏目：新增这一篇，放在 pstack 之后。

## 可以带走的做法

下面的契约字段取自文章，最后一行 undo 是我的扩展，用来把 Hanako 与 Whitemon 都提到的撤回成本放进同一个文件。

```
goal:        <要达成的一件事>
inputs:      <issue、仓库、日志>
output:      <可评审的 PR>
constraints: <不许改的范围>
done_when:   <在现有代码上会失败的新测试>
             <同一测试在改动后通过>
             <完整套件为绿>
undo:        <一键撤回 | 需要清理 | 无法撤回>   # 我的扩展
```

1. 每条重要规则写两遍：一份给智能体读的理由，一份它绕不过的 CI 检查。OpenAI 的文章里也有同样做法：用自定义 lint 与结构测试强制架构边界。
2. 完成条件必须有一条在现有代码上先失败；做不到，说明还没把任务想清楚。
3. 反馈写成「期望、看到、位置、范围、已试过的死路」，不要只回一个红灯。
4. 「同一结果出现两次就升级」之前，先让检查可重复；对不稳定的检查，先去噪或多跑几次再比较。
5. 按撤回成本给放行方式分三档，最后一档不设分数阈值；这与 Hanako、Addy 的分级合并成一张表即可，不必三份。
6. 每次失败，把教训存进拥有它的那一层：缺的能力给 harness，缺的检查给 loop，切错的步骤给 graph；不要加一句提示词。
7. 先用一个 harness 加一个 loop 跑起来，收集轨迹，再决定是否需要图；用 HarnessTax 提醒自己并行子智能体可能只增加成本。

## 判断

> **结论**
>
> 这是一篇组织得很好的综述加清单：来源引用基本准确，三层加症状分诊表对排障有实际用处；但它没有自己的数据，标题的核心断言没有证据，loop 与 graph 部分和 Hanako 几乎是同一套思路的再叙述且未署名。值得带走的是 harness 一节、证据四级、EXPECTED 与 SAW 反馈、症状对应层的分诊表，以及「每次失败归档到拥有它的层」；graph 的取舍请以 Hanako 与 HarnessTax 的成本证据为准。

## 相关链接

- [Harness, Loop, Graph: The 3 Layers That Decide If Your AI Agent Works](https://x.com/0xWhitemon/status/2119430401701621865)（X · @0xWhitemon，2026-11-08）
- [Harness engineering: leveraging Codex in an agent-first world](https://openai.com/index/harness-engineering/)（OpenAI，2026-02-11）
- [Scaling Managed Agents with stable interfaces](https://www.anthropic.com/research/managed-agents)（Anthropic）
- [Karpathy：被引用的原帖](https://x.com/karpathy/status/2004607146781278521)（X · @karpathy，2025-12-26）
- [Mitchell Hashimoto：被引用的原帖](https://x.com/mitchellh/status/2077788454860316915)（X · @mitchellh，2026-07-16）
- [Boris Cherny：/loop 发布](https://x.com/bcherny/status/2030193932404150413)（X · @bcherny，2026-03-07）
- [Boris Cherny：长时间自主运行的五条建议](https://x.com/bcherny/status/2063792263067754658)（X · @bcherny，2026-06-08）
- [Peter Steinberger：loops 还是 graphs](https://x.com/steipete/status/2078277297791189132)（X · @steipete，2026-07-18）
