# 06 · 代码评审与人机协作

[[toc]]

## 要点

- **瓶颈已经从「写」转移到「审」。** 不改评审方式，AI 的提效红利会被下游吃掉。
- **「有没有人读过代码」是不精确的代理指标**；真正的问题是「这次变更可能出什么错，哪道检查最适合抓住它」。
- **按风险分级评审**：高风险、难回滚的留给人；中风险自动检查 + 一名人工；低风险自动化。分级看路径，不看作者；机器人批准不能代替人工。
- **审查必须收敛**：完整审查设轮次上限，超过后重新评估方案，此后只审新 diff。
- **作者先自证**：不要把未经自己审查的 AI 代码甩给同事。
- **每段合并代码都必须有一个人负责**，且这个人理解它。
- **警惕认知债**：代码增长快于团队理解，长期会削弱你驾驭智能体的能力。

## 1. 瓶颈转移

Anthropic monorepo 每日落地变更从 2026 年 5 月约 2,500 增至 9 月 30,000 以上，团队不得不迁移到自研版本控制系统（[AN25](/sources/anthropic#an25)，厂商自报）。美团在 31 万行重构中遇到「木桶效应」：AI 极大压缩了编码时间，压力系统性地向下游 Code Review 集中（[CN01](/sources/chinese#cn01)）。Simon Willison 起初怀疑并行跑多个智能体，正是因为评审速度才是天然瓶颈（[PR03](/sources/practitioners#pr03)）。

## 2. 从「人读每一行」到「多层检查」

Claude Code 团队的做法是**多层而非单一闸门**（[AN19](/sources/anthropic#an19)，厂商自报）：

1. 作者先自证（运行、测试、附证据）。
2. 每个 PR 先过 AI 评审：多个智能体找 bug，另一组投票确认后才发布评论。
3. 可阻断的安全评审。
4. lint / 类型 / 测试 / 构建。
5. 按风险分级的人工审批。
6. 一键回滚。

> "We think 'did a human read the code?' is an imprecise proxy for 'what could go wrong with this change, and which check—automated or human—is the right one to catch it?'"

2026-10-15 的官方博文（[AN19](/sources/anthropic#an19)）和 2026-10-26 Addy Osmani 改写的 [X 长文](https://x.com/addyosmani/status/2114604912520921136)把这六层写得更具体。对这篇改写的逐段阅读笔记见 [Addy Osmani：Claude Code 团队如何做代码评审](/notes/2026-12-05-addy-osmani-claude-code-review)。Versun 把同一篇团队长文收成个人可用的九条，并标出转述与他自己加的部分，见 [Versun：把 Anthropic 的代码评审方法压缩成个人可用的九条](/notes/2026-12-06-versun-code-review-tips)。落地时注意三条界限：

1. **托管产品和团队内部流程不是一回事。** 官方产品文档写明：托管 Code Review 默认只读 diff 与周围代码，不构建、不运行代码；评审本身不批准、不阻断 PR；`REVIEW.md` 从基础分支或默认分支读取，绝不采用本次 PR 自己的改写（[AN41](/sources/anthropic#an41)）。PR 前的可运行证据、可阻断的 CI 和批准规则，要另外部署。
2. **团队自报的结果没有对照实验。** 文中称 Claude 写了 Claude Code 约 90% 的代码；2026 年 6–9 月，合并到 Claude Code 仓库的 PR 数翻倍以上，回滚占比下降 40% 以上；研究预览上线后，内部 PR 中出现实质性评审意见的比例从 16% 升到 54%。这些都是团队自报，没有对照实验，也没有给出绝对值，不能当成「换一套流程就会得到同样涨幅」的证据。
3. **每层只拦一类故障。** 目标不是「有没有人逐行读过」，而是「哪层检查最适合拦住这类问题」。

可复制的模板和脚本在 [`examples/review-gates/`](https://github.com/Atituiset/agent-engineering-handbook/tree/main/examples/review-gates)：`REVIEW.md` 模板、完成证据门禁、审查轮次上限、按路径风险分级的批准规则，以及事故回归评测集的字段和打分脚本。2026-12-04 在 Debian、Python 3.13.5 上跑通 18 项自测。

### 六层的可操作细则 {#six-layers}

1. **PR 前验证。** 要求智能体交出可运行证据（测试、构建、截图对比），而不是只说「做完了」；再用**没有写代码历史的新上下文**子代理审 diff（[AN19](/sources/anthropic#an19)、[AN01](/sources/anthropic#an01)）。证据门禁脚本见 [第 05 章 §9](./05-verification#evidence-gate)。复核只读、在副本里造反例再打回的个人做法见 [servasyy：用 Orca 把多个编码智能体编成「9 人团队」——逐项核查与取舍](/notes/2026-12-09-servasyy-orca-nine-bot-team)；这里不引用文中的耗时与发现数字。
2. **每个 PR 的多代理 AI 审查。** 多个智能体并行找问题，另一次投票过滤误报；意见按 `Important` / `Nit` / `Pre-existing` 分级；`Important` 必须修，或关闭线程并写明理由。托管产品提供 Quick / Standard / Deep 三档，在「漏掉一个缺陷的代价」更高的仓库用 Deep（[AN41](/sources/anthropic#an41)）。
3. **可阻断合并的安全审查。** 未关闭的安全发现会挡住合并；误报同样要写理由关闭。
4. **阻断性 CI。** lint、类型检查、测试、构建在独立 runner 上跑，智能体改不了、也批不准。PR 模板应包含「如何测试」「风险」「如何回滚」。流水线示例见 [第 12 章](./12-quality-cicd#examples)。
5. **按风险分级的人工批准。** 分级看的是这次变更碰到了哪些路径，而不是谁提交的。低风险可在自动检查通过后免人工；中风险至少一人；高风险或指定路径（权限、计费、CI 工作流、发布、安装器）两人。机器人批准不能代替人工；一次批准只覆盖一个 commit，新的不可信提交要作废旧批准；智能体开的 PR 里，操作者始终算必需审查者之一（[AN19](/sources/anthropic#an19)）。规则示例与检查脚本见 [§3](#risk-paths)。
6. **合并队列、特性开关、分通道发布和快速回滚。** 合并队列保证检查跑在「已纳入本次变更的 main」上；先对内开放，再从 latest 到 stable。漏过的问题要能在几分钟内关掉开关或回滚。事故复盘时问「本该由哪一层拦住」。

### 审查必须收敛 {#review-cycles}

作者智能体和评审智能体可能一夜之间来回几十轮。Claude Code 团队记录过一个 CLI PR 隔夜循环了五十多次，最后是人停下的；用 git blame 看评审系统反复标出的代码，约 59% 在第一轮就已经存在——后面几轮很少找到新缺陷，只是多翻出一些旧问题（[AN19](/sources/anthropic#an19)，团队自报）。噪声对智能体作者尤其贵：人可以几秒忽略一条 nit，智能体往往会再提交一次，从而触发新一轮审查。

可操作的上限：

- 完整审查最多三轮；超过后要求作者重新评估方案，而不是继续打补丁。
- 此后只审相对上一轮的**新 diff**。
- 指出缺陷类别，让作者一次改完同一类问题，而不是只改被点名的那一行。
- 不要重复报告已经指出过的问题。

配置示例与判定脚本：[`review-cycle.json`](https://github.com/Atituiset/agent-engineering-handbook/blob/main/examples/review-gates/templates/review-cycle.json) 和 [`review_cycle.py`](https://github.com/Atituiset/agent-engineering-handbook/blob/main/examples/review-gates/review_cycle.py)。实测：已完成 2 轮时动作为 `continue`、范围为 `full`；已完成 3 轮时动作为 `reevaluate_approach`、范围为 `new_diff_only`。

OpenAI 走得更远：人可以评审 PR 但不是必须的，几乎所有评审都已转为智能体之间进行（[OA01](/sources/openai#oa01)，厂商自报）。**注意**：这是在拥有非常严格的机械化架构约束（第 04 章）前提下的选择，不能脱离前提照搬。

## 3. 风险分级

Thoughtworks 雷达把「风险分级的人工监督」列为 Trial（[TW26](/sources/thoughtworks#tw26)），把「人在环中的表演」列为 Caution（[TW27](/sources/thoughtworks#tw27)）：以同样强度评审一切，最终会变成人批准自己实际上无法判断的东西，没人真正负责。

Böckeler 给出了三个评估维度（[TW16](/sources/thoughtworks#tw16)、[CN05](/sources/chinese#cn05)）：

- **概率**：出错的可能性多大？（新领域、复杂逻辑、模型不熟悉的 API → 高）
- **影响**：出错后果多严重？（支付、权限、数据迁移 → 高）
- **可检测性**：出错了能不能被发现？（有完善测试和监控 → 高可检测）

一个可操作的分级示例：

| 等级 | 典型变更 | 评审方式 |
| --- | --- | --- |
| 低 | 文档、测试补充、内部工具、样式 | 自动检查通过即可合并 |
| 中 | 常规业务功能、有测试覆盖的重构 | 自动检查 + AI 评审 + 一名人工批准 |
| 高 | 认证授权、支付、数据迁移、公共 API、架构边界、安全敏感代码、CI 与发布工作流 | 前置方案评审 + 两名人工批准 + 可回滚发布 |

GitHub 的建议与此一致：复杂、跨仓库、需要深厚领域知识或涉及生产关键/安全敏感逻辑的任务更适合人自己做（[BT14](/sources/bigtech#bt14)）。

### 按路径落地的批准规则 {#risk-paths}

把上表写成仓库规则时，建议同时用 [CODEOWNERS](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners)（谁必须看）和一份风险规则（需要几名**人工**、机器人算不算）。示例见 [`templates/CODEOWNERS`](https://github.com/Atituiset/agent-engineering-handbook/blob/main/examples/review-gates/templates/CODEOWNERS) 与 [`risk-rules.json`](https://github.com/Atituiset/agent-engineering-handbook/blob/main/examples/review-gates/templates/risk-rules.json)。检查脚本 [`risk_approve.py`](https://github.com/Atituiset/agent-engineering-handbook/blob/main/examples/review-gates/risk_approve.py) 会：

- 按变更文件取最高风险档，而不是按作者身份放宽或收紧；
- 忽略机器人批准；
- 忽略覆盖其他 commit 的旧批准；
- 在 `author_type` 为智能体时，要求 `operator` 出现在有效人工批准名单里。

2026-12-04 实测：`docs/**` 无需人工即可通过；`src/app.py` 只有机器人批准时失败；同时改 `.github/workflows/ci.yml` 需要两名人工。要把「新提交作废旧批准」接到 GitHub，还需在分支保护或规则集里打开 dismiss stale approvals，单靠示例脚本不够。

## 4. 作者的责任

Simon Willison 把「把未经审查的代码强加给协作者」列为头号反模式（[PR12](/sources/practitioners#pr12)）：如果你提交了智能体产出的成百上千行代码却没确认它能工作，你就是把真正的工作转嫁给了评审者。好的 PR：

- 作者已确认能工作；
- 足够小，便于高效评审（几个小 PR 胜过一个大 PR）；
- 附带上下文与验证证据（手工测试记录、截图、视频）；
- PR 描述作者自己读过——智能体写的描述也要审。

美团的 **Pre-PR 机制**把这一点制度化：提交前开发者必须先用 AI 多轮自查，修复所有 AI 能发现的问题，再提交标准 PR 文档；人则重点把关前置的技术方案评审与业务逻辑（[CN01](/sources/chinese#cn01)）。

Greg Brockman 给 OpenAI 团队的要求：**确保每段合并的代码都有一个人负责**；评审标准不低于人写的代码；确保作者理解自己提交的内容（[X04](/sources/x-posts#x04)）。Addy Osmani 的个人原则是只合并自己理解了的代码（[PR27](/sources/practitioners#pr27)）。InfoQ 对谈中的一句话很直白：「Agent 只会道歉，没办法背锅。」（[CN07](/sources/chinese#cn07)）

## 5. 评审的焦点前移

美团的经验：评审的问题应该从「你写得对吗？」转变为「我们是否在正确的约束下解决正确的问题？」——AI 审查规范类问题并做业务逻辑初筛，人重点在前置技术方案评审环节把关（[CN01](/sources/chinese#cn01)）。HumanLayer 的观点相同：评审研究与计划的杠杆远高于评审代码（[VD20](/sources/vendors#vd20)）。

## 6. AI 代码评审：怎么用好

> AI 评审的度量（采纳率、精确率）与 CI 门禁做法见 [第 12 章 Q06](./12-quality-cicd#q06)。

- **用仓库内文件定制**：REVIEW.md / CLAUDE.md 调整评审重点、减少吹毛求疵、忽略生成文件（[AN06](/sources/anthropic#an06)）。一份可复制的 [`REVIEW.md` 模板](https://github.com/Atituiset/agent-engineering-handbook/blob/main/examples/review-gates/templates/REVIEW.md)写清了：什么算失败、禁止空泛的风格意见、忽略路径、每条意见必须带文件和行号、顶层摘要要给出条数或明确写「无问题」。
- **规则从基础分支读取**，变更不能修改评判它的规则（[AN18](/sources/anthropic#an18)）。
- **多智能体投票降低误报**（[AN19](/sources/anthropic#an19)）。
- **按计划与准则检查**：Google Conductor 的 verify 步骤检查代码是否符合计划与准则（[BT04](/sources/bigtech#bt04)）。
- **不要神化**：Boris Cherny 的维护例程开了 388 个 PR，经 AI 评审 + 人工评审后合并 180 个（[X09](/sources/x-posts#x09)）——过半被拒，说明人工把关仍然必要。

五套公开技能仓库核对后的共同做法（产出者与检验者隔离上下文、阶段结果落盘、人来批准）见 [Jasper 转发的「五套免费 AI 配置」：逐项核查与共同原则](/notes/2026-12-06-jasper-five-free-ai-configs)，其中 Cloudflare 的数字为厂商自报。

## 7. 认知债与团队理解

> 新人用 AI 学习时的技能形成，有一项对照实验可参考，见 [第 08 章 §7](./08-team-process#_7-人才与经验)。

Thoughtworks 把**代码库认知债**列为 Caution：系统实现与团队对「它如何、为何这样工作」的共同理解之间的差距在 AI 加速下扩大，而理解变弱又反过来削弱引导 AI、预判边界、避免架构漂移的能力（[TW30](/sources/thoughtworks#tw30)）。Kent Beck 警告：人人都会被推向「单人 AI 开发」，这是巨大的错误（[PR16](/sources/practitioners#pr16)）。Böckeler 等人指出，结对编程的价值包括知识传播与集体代码所有权，AI 助手不能替代这些社会功能（[TW13](/sources/thoughtworks#tw13)）；她也坚持「我依然在乎代码」——只要人仍对线上系统负责（[TW10](/sources/thoughtworks#tw10)）。

对策：

- 关键模块定期做「讲解式评审」：让智能体生成代码走读，人来提问（Simon Willison 的系列里有「线性走读」「交互式讲解」等章节，见 [PR07](/sources/practitioners#pr07)）。
- 保留人与人的结对/轮换，尤其是在架构边界与核心领域。
- 用 ADR 记录「为什么」（[TW35](/sources/thoughtworks#tw35)）。

## 2026-11 新证据：瓶颈已转到评审，人工评审单独不够 {#new-evidence}

P08「人工评审不可省」有 254 位独立作者支持，也有最多的人工确认异议（5 条）。新证据指向同一个**修正**：评审仍不可省，但「人逐行看」不能独自承担。

- **瓶颈转移有数据**：GitLab 调研中 85% 的受访者认同瓶颈已从写代码转到审查和验证（[CN42](/sources/chinese#cn42)）。Faros AI 的数据是 PR 合并数增加 98%，审查时间增加 91%（[CN43](/sources/chinese#cn43)）。HN 上关于哈佛研究的讨论里，有专职评审者说 AI 让合并请求更大、更过度设计（[HN26](/sources/hackernews#hn26)）。
- **人工评审的盲区**：Anthropic 的实验把危险命令藏进真实会话，让 1053 名开发者评审，人工只发现 13.6%（厂商自报，[XS-006](/sources/x/security#xs-006)）。快手指出人工 CR 容易漏掉看似简单的低级错误（[CN37](/sources/chinese#cn37)）。
- **分层与隔离**：Anthropic 按风险分级评审，低风险变更在自动评审和安全检查通过后无需人工评审，评论区争议很大（[HN16](/sources/hackernews#hn16)）。腾讯 LoopForge 让实现、评审、测试使用独立的上下文和模型，避免「自己评审自己」（[CN21](/sources/chinese#cn21)）。美团用不同厂商的模型互审、Pre-PR 自查（[CN01](/sources/chinese#cn01)）。
- **更激进的预测**：Bun 作者预计几个月内会变成「自动评审给出 LGTM、全新上下文的另一个模型判定、自动合并」（[XR-004](/sources/x/review#xr-004)）。Uncle Bob 在找人工评审之外的监督方式（[XR-008](/sources/x/review#xr-008)）。本手册的立场不变：**每段合并的代码都要有人负责**，但负责的方式可以从逐行阅读，转向审计划、审风险、审证据。
- **异构 / 对抗评审的国内案例**（数字均为团队自报、尚未独立验证）：腾讯 CDN 用 3 个模型并行辩论式 CR（[TX03](/sources/chinese#tx03)）；CodeBuddy 负责人称“不能让同一个 AI 自己检查自己”（[TX11](/sources/chinese#tx11)）；腾讯音乐把 AI 评审与 SonarQube、单测联动降噪（议题摘要，未见全文，[TX18](/sources/quality/chinese#tx18)）。
- **规模数字不要读成“AI 替代评审”**：腾讯自报 AI 参与 94% 的代码评审、28% 的缺陷由 AI 发现并被采纳（[TX08](/sources/quality/chinese#tx08)），但这与 [Q06 AI 评审是补充](/handbook/12-quality-cicd#q06) 并不矛盾——同一家公司的一线工程师强调 AI 审查意见“每一条都要过脑子”（[TX04](/sources/chinese#tx04)）。阿里 Open Code Review 自报精度优先（[AL08](/sources/quality/oss#al08)），社区在第三方基准上复测精度只有约 12%，作者回应已修复（[AL09](/sources/quality/hn#al09)）；样本只有 10 个 PR，但足以说明团队自报 benchmark 需要独立复测（Q13）。

## 与传统软件工程认知的对比

| 维度 | 传统认知 | 智能体时代 | 判断 | 佐证（支持／异议） |
| --- | --- | --- | --- | --- |
| 代码评审 | 每个变更至少一人逐行评审 | 多层检查，按风险分配人的注意力（[AN19](/sources/anthropic#an19)、[TW26](/sources/thoughtworks#tw26)） | **修正**：评审从「必经关卡」变成「风险控制手段之一」 | [P08 · 254／21](/compare/evidence#p08) |
| 评审对象 | 代码 diff | 计划与方案的评审杠杆更高（[VD20](/sources/vendors#vd20)、[CN01](/sources/chinese#cn01)） | **前移** | [P01 · 260／14](/compare/evidence#p01) |
| 责任归属 | 作者 + 评审者共同负责 | 智能体不能负责；必须有一个人对合并代码负责（[X04](/sources/x-posts#x04)） | **延续并强化** | [P16 · 190／10](/compare/evidence#p16) |
| 小 PR 原则 | 小 PR 更易评审 | 更重要：AI 倾向大批量（[PR16](/sources/practitioners#pr16)、[PR12](/sources/practitioners#pr12)） | **延续并加强** | [P09 · 49／3](/compare/evidence#p09) |
| 结对编程 | 知识共享、质量 | 「与 AI 结对」不能替代人与人结对的社会功能（[TW13](/sources/thoughtworks#tw13)） | **延续**：两者互补 | [P08 · 254／21](/compare/evidence#p08) |
| 集体代码所有权 | 团队共同理解代码 | 认知债威胁这一点（[TW30](/sources/thoughtworks#tw30)） | **新风险** | [P16 · 190／10](/compare/evidence#p16) |

> 「佐证」列：原则编号 · 独立支持作者数／异议数（疑似 + 人工确认），关键词自动归类，口径见 [共识度/佐证](/compare/evidence)。

**选择理由**：逐行人工评审在传统团队里同时承担了「找 bug」「传播知识」「维护标准」「分担责任」四个职能。智能体时代，「找 bug」和「维护标准」可以大部分交给机械检查和 AI 评审；但「传播知识」和「承担责任」不能外包。因此新的评审体系应当：机械能做的全部自动化，把人的注意力集中在高风险变更、计划评审与团队理解上，而不是平均分配到每一行代码。

**证据强度**：「瓶颈转移到评审」是**共识**；风险分级是**雷达 Trial**；「人可以不评审」（OpenAI）是**厂商自报且有强前提**，属于**分歧**。

> **延伸阅读**：交付流水线层面的测试、CI 门禁、AI 评审、Evals 与防作弊做法，见 [第 12 章 · 质量保障](./12-quality-cicd)（含 GitHub Actions 示例与 Q01–Q13 共识度）。
