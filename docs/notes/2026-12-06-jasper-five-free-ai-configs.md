---
title: "Jasper 转发的「五套免费 AI 配置」：逐项核查与共同原则"
date: 2026-12-06
source:
  - https://x.com/JasperDai999/status/2129514987857281113
  - https://x.com/yurshevv/status/2126805072713601118
  - https://github.com/mattpocock/skills
  - https://github.com/addyosmani/agent-skills
  - https://github.com/cloudflare/security-audit-skill
  - https://blog.cloudflare.com/build-your-own-vulnerability-harness
  - https://github.com/obsidianmd/obsidian-skills
  - https://github.com/google/elephant-goldfish-model
---

[[toc]]

@JasperDai999 的帖子是对 @yurshevv 英文帖的中文转述，列了五个高星 GitHub 仓库。这一页把五个仓库和 Cloudflare 博客逐一读过，核对帖子的说法，并抽出它们真正共有的设计原则。文中 Cloudflare 的数字为厂商自报，Matt Pocock 的订阅数为作者自报，凡我自己算的会注明。

## 来源

- **作者：** Jasper（@JasperDai999），自述大二在读，每天分享 AI 信息
- **形式：** X 长帖，带一个视频；视频与内容出自 @yurshevv 的英文帖
- **发布：** 2026 年 12 月 6 日 17:55（北京时间）
- **公开数据：** 点赞 243，书签 383，转发 72，回复 11，引用 2，曝光 18573（抓取时）
- **原帖：** @yurshevv，2026 年 11 月 29 日 06:26（北京时间），点赞 3709，书签 11300，曝光 375283（抓取时）
- **我读过的材料：** 两条帖子全文，五个 GitHub 仓库的元数据与 README，skills.sh 上 Matt Pocock 的包页面，Cloudflare 博客《Build your own vulnerability harness》（2026-06-18）
- **没读到的：** Google 仓库 README 引用的 Dave Rensin 的 Medium 原文，访问返回 403

文章形式是榜单帖，本身没有方法或数据，真正的内容在它指向的五个仓库里。所以这一页分两层：先核对帖子对仓库的描述，再看仓库本身值得学什么。

## 它主张什么

- 资深工程师和大公司已经把自己的 AI 工作流免费开源，五个仓库合计 54 万星。
- 所以没必要再买只有几千粉丝的创作者的 AI 课程，直接克隆这些配置就行。
- 五个仓库分别是：Matt Pocock 的 skills，Addy Osmani 的 agent-skills，Cloudflare 的安全审计 skill，Obsidian CEO 的 obsidian-skills，Google 的 elephant-goldfish-model。

## 五个仓库各是什么

机制描述来自各仓库 README，星数为 2026 年 12 月 6 日晚通过 GitHub 接口读到的当前值。

| 仓库 | 做什么 | 许可 |
| --- | --- | --- |
| mattpocock/skills | 小而可组合的一组技能。先用 grill-me 与 grill-with-docs 对智能体访谈，把共同术语写进 GLOSSARY.md 与 ADR；tdd 做红绿重构；to-spec、to-tickets 把计划切成票；code-review 以固定起点之后的 diff 为对象，Standards 与 Spec 两条轴交给并行子智能体。README 明说不想像 GSD、BMAD、Spec-Kit 那样接管整个流程。 | MIT |
| addyosmani/agent-skills | 按 DEFINE、PLAN、BUILD、VERIFY、REVIEW、SHIP 排列的生命周期技能，10 个斜杠命令，README 称共 26 个技能；包含五个维度的合并前评审。我只读了 README 的前半部分。 | MIT |
| cloudflare/security-audit-skill | 多阶段安全审计：侦察、按覆盖账本分配猎手、对每个候选交给全新的验证者去反驳、写结构化 findings、再由新智能体独立复核、最后生成报告。README 说明它是 Cloudflare 舰队级系统的单仓库起点。 | MIT |
| obsidianmd/obsidian-skills | 遵循 Agent Skills 规范，教智能体使用 Obsidian 及 Markdown、Bases、JSON Canvas 等开放格式。帖子给的 kepano/ 路径现在解析到 obsidianmd/ 组织名下。 | MIT |
| google/elephant-goldfish-model | Elephant 持有项目上下文并起草规格；Goldfish 评审者看不到之前的对话，只看文档与引用的源码；人决定取舍并批准。需要能创建全新子智能体的会话，否则评审直接停止。每个阶段把发现写进报告文件。 | Apache-2.0 |

## 逐条核查

| 帖子说法 | 核查结果 | 结论 |
| --- | --- | --- |
| Matt Pocock 刚刚开源，31.8 万星 | 仓库创建于 2026-02-03，至今持续更新；「刚刚」不准。当前星数约 34.1 万 | 星数属实，时间不准 |
| 他日常用的指令，原封不动 | README 自称「Straight from my .agents directory」；我没有逐文件核对它是不是私有配置的原样 | 作者自述，未核实 |
| 1800 万次以上安装 | 我无法独立核实。skills.sh 上该包页面现显示 57 个技能、合计 35.9M 次安装，按单个技能分别计数，装多个技能会重复计入（我的推断） | 平台自报，口径不可比 |
| 先测试、明确规格、规范评审 | 对应 tdd、to-spec、code-review 三个技能 | 属实 |
| Addy Osmani 是前 Chrome 工程师，9.2 万星，是生产级工作流 | 仓库存在，README 自称 Production-grade；「前 Chrome 工程师」README 里没有，我没核实 | 仓库属实，身份未核实 |
| Cloudflare：一组找漏洞，另一组证明其错，现在扫描 128 个自家仓库 | 机制与 README 一致，设计原则写明「检查发现的智能体绝不是发现它的智能体」。但 128 是博客里的另一口径：许愿清单被写入 25,472 次，横跨 128 个仓库；漏洞验证系统共存有 13,841 条发现，横跨 145 个仓库。开源的只是单仓库起点，不是那套舰队系统 | 机制属实，规模混用了口径；厂商自报 |
| Obsidian CEO 的 skills，5.1 万星，教 AI 写规范笔记 | 仓库存在，当前约 5.67 万星；README 描述比「写规范笔记」宽，覆盖多种开放格式；CEO 身份 README 里没有，我没核实 | 仓库属实，描述偏窄，身份未核实 |
| Google 的 elephant-goldfish，1.48 万星，Google 就是这样发现自家 AI 成果的错误 | 仓库在 google 组织下，机制描述准确。但 README 写明「This is not an officially supported Google product」，也没有说 Google 内部这样使用 | 机制属实，「Google 就是这样」无依据 |
| 合计 54 万星，5 位工程师 | 我的计算：31.8 + 9.2 + 6.39 + 5.1 + 1.48 = 53.97 万，算术没错。但 Cloudflare 与 Google 是公司组织下的仓库，不是个人 | 总和对，「5 位工程师」不准 |

## 星数：帖子所报与现在

| 仓库 | 帖子所报（11 月 29 日，已四舍五入） | 12 月 6 日晚读到的当前值 | 涨幅（我的计算，量级） |
| --- | --- | --- | --- |
| Matt Pocock | 318K | 340,999 | 约 7% |
| Addy Osmani | 92K | 122,990 | 约 34% |
| Cloudflare | 63.9K | 82,694 | 约 29% |
| Obsidian | 51K | 56,662 | 约 11% |
| Google EGM | 14.8K | 25,430 | 约 72% |

当前五个仓库合计 628,775 星（我的计算）。Jasper 12 月 6 日发的帖子沿用了原帖的旧数字，没有更新。

## 转述与原帖的差异

- 文末只附了 @yurshevv 帖子的视频链接，正文没有写明「译自」。
- 原帖开头的「让所有付费 AI 课程过时」没有保留，结尾「你就是这些工具要取代的那种人」被软化成「白白错过了实实在在的价值」。
- 所有数字原样照搬，包括已经过时的星数；Cloudflare 的 128 和 Google 的「就是这样」看起来也是沿用原帖的说法，没有看到逐个核对的痕迹。

## 五个仓库的共同原则

下面是我的归纳，不是任何一个来源的原话。

1. **生成和验证分开，而且验证者看不到生成者的上下文。** Cloudflare 的验证者不能提交自己的发现；Google 的 Goldfish 看不到之前的对话；Matt Pocock 的评审把两条轴交给并行子智能体，各自互不污染；Addy 的流程把 VERIFY 与 REVIEW 作为独立阶段。
2. **阶段产物落成文件。** Cloudflare 的 findings.json 有 schema 并用脚本校验；Google 每个阶段写一份报告并等人确认；Matt Pocock 把术语写进 GLOSSARY.md 和 ADR。
3. **人留在取舍与批准的位置。** Google 的 README 把人定义为解决取舍、批准设计的一方；Matt Pocock 的 grilling 是让智能体盘问人，直到决策树的每个分支都落定。
4. **不接管整个流程。** Matt Pocock 明说小而可组合；Google 说每个技能可以单独用，不必走完整序列。
5. **对不确定的东西保持不确定。** Cloudflare 把有来源但无法确认的线索标为 needs_validation，不给严重度；Google 在不能创建全新子智能体时直接停止评审。

> **这才是值得带走的东西**
>
> 五个仓库真正在教的，不是某个具体提示词，而是同一个工程判断：让产出者与检验者隔开上下文、让阶段结果落盘、让人来批准。帖子里的「免费」只是它们被传播的原因，不是它们有用的原因。

## 证据强度

| 数字或说法 | 来源 | 标注 |
| --- | --- | --- |
| 五个仓库的星数、许可、创建时间 | GitHub 接口，我今晚读到 | 可核实 |
| Matt Pocock 的 18M 与 skills.sh 的 35.9M 安装数 | 帖子与平台页面，口径不一 | 平台自报，我无法核实 |
| README 说约 6 万人订阅他的邮件 | Matt Pocock 的 README | 作者自报 |
| Cloudflare：验证拒绝率从 40% 降到 11%，高完整性发现占比从 35% 升到 58% | Cloudflare 博客 | 厂商自报 |
| Cloudflare：每个智能体上下文用量低于窗口 25%；标准仓库约 3 万行，一次完整运行 3 至 4 小时、初始 100 条发现 | Cloudflare 博客 | 厂商自报 |
| Cloudflare：单次运行只找到多次运行总漏洞的大约一半 | README，称来自它们自己的测试运行 | 厂商自报 |
| Cloudflare 不声称假阴性率，用「重跑是否仍有新发现、覆盖是否仍在增长」做代理指标 | Cloudflare 博客原话意思 | 厂商自述的方法限制 |

> **强度判断**
>
> 在我读到的 README 范围内（Addy 的只读了前半部分），没有看到任何一个仓库给出「用了这些技能结果提升多少」的对照评测。帖子的论点是「值得克隆」，证据只有星数，这只能说明关注度，不能说明效果。Cloudflare 的博客是五个来源里最诚实的一份：它主动说明了自己没有召回率。

## 批评与局限

帖子有价值的地方：

- 五个仓库都真实存在，都是 MIT 或 Apache-2.0，多数仍在更新（Cloudflare 的最近一次推送是 9 月 14 日）
- 挑选的样本确实覆盖了 skill 的几种用法：通用工程流程、评审、安全审计、领域知识、设计评审
- 把「读别人的工作流」作为学习来源，比只看教程更接近真实工程

问题：

- 用星数论证价值，是关注度而不是质量或效果，也不能说明有多少人真的在用
- 「免费配置对比付费课程」是一个不干净的二分：Matt Pocock 的 README 本身带邮件订阅入口（作者自报约 6 万订阅者），他自己也在经营内容品牌
- 把 Cloudflare 开源的单仓库起点和博客里的舰队系统混为一谈，会让读者以为克隆一下就能得到 128 仓库的扫描能力；按 README 的说明，博客里的舰队编排不在这个仓库里
- 「Google 就是这样发现自己 AI 成果的错误」没有依据，而且和 README 里的免责声明相反
- 「今晚不克隆一个就是白白错过」是推广语，不是工程建议；技能多了还会有选择与上下文成本，Matt Pocock 的包页面现在列了 57 个技能

与供应链相关的一点：把别人的技能装进自己的智能体，等于把别人写的指令放进自己的可执行路径。Matt Pocock 的 README 写明 Claude Code 插件默认自动更新、Codex 在启动时更新、Copilot 的示例配置里 autoUpdate 为 true。便利与可审计是反着的，这个帖子完全没提。

## 与已有分析的关系

| 已有分析 | 呼应点 |
| --- | --- |
| [Addy Osmani：Claude Code 团队如何做代码评审](./2026-12-05-addy-osmani-claude-code-review.md) | 同一作者，agent-skills 里有五维合并前评审；分层评审与风险分级的思路一致。 |
| [Versun：个人版评审九条](./2026-12-06-versun-code-review-tips.md) | Matt Pocock 的 code-review 以固定起点之后的 diff 为对象，与 Versun 的 checkpoint 基线是同一做法；Cloudflare 的 findings.json 与覆盖账本是 Versun 的评审 artifact 的放大版；验证者与猎手分离近似 reviewer 与 fixer 分离，但验证者的职责是反驳，不是修复。 |
| [Hanako：Loops and Graphs](./2026-12-05-hanako-loops-and-graphs.md) | Matt Pocock 的 implement-spec 把票当任务图，在就绪前沿并行派发实现子智能体；Cloudflare 也把审计拆成可分配给隔离猎手的覆盖单元。 |
| [trq212：动态工作流](./2026-12-05-trq212-dynamic-workflows.md) | Cloudflare 要求目标仓库自带的构建、测试和进程必须在 OS 级沙箱中跑，没有沙箱就不执行，只把线索保持为 needs_validation，与 trq212 的 quarantine 同向。 |
| [Edison 译 Erwin：多 Agent 编排](./2026-12-05-edison-erwin-multi-agent-orchestration.md) | Cloudflare 的「持久化先于并行」，每个阶段写入同一个以运行、仓库、阶段为键的数据库，与交接要增量、状态要事务性的主张同类。 |
| [Grootendorst：Agent Harness 图解](./2026-12-05-grootendorst-agent-harness-visual-guide.md) | Cloudflare 博客的主张是「持久的是 harness，不是模型」，并刻意让发现与验证用不同模型。 |
| [HarnessTax：Harness 值多少钱](./2026-12-05-harnesstax-how-much-harness-matters.md) | Cloudflare 披露成本绝大部分在猎手阶段，补漏每多跑一遍约为首轮的一半（厂商自报），是 harness 成本形状的一个实例。 |
| [LangChain：用线上轨迹做评测集](./2026-12-05-langchain-trace-finetune.md) | 同样关心没有全量标注时如何评估：Cloudflare 明说没有全量标注集，只看重跑是否还有新发现。 |
| [onevcat：工程治理](./2026-12-05-onevcat-surviving-large-codebases.md) | Matt Pocock 的 grill-with-docs 加 ADR，对应「先讨论、再委托」与决策锚点。 |
| [Yarchi：设计 Harness 的六个决定](./2026-12-06-yarchi-agent-harness-six-decisions.md) | 五个仓库都在回答其中的验证这一个决定，只是各自把验证放在不同的位置。 |

## 手册落点建议

1. 第 06 章评审与协作：新增一小节「生成与验证分离的四个实例」，用 Matt Pocock 的并行评审、Cloudflare 的验证者、Google 的 Goldfish、Addy 的分阶段评审做对照表，并交叉链接 Addy 与 Versun 两篇笔记。
2. examples/review-gates：加一个小检查，要求验证者的输出不能新增发现，只能确认或驳回。这是我的建议，不是任何来源给的做法。
3. 讲权限与不可信内容的那一章（trq212 笔记已交叉链接的章节，我没有重新核对章号）：新增一小节「第三方 skill 当作依赖」，写固定版本、先读再装、关闭自动更新、需要执行目标代码时用沙箱。
4. 阅读笔记栏目：新增这一篇，放在 Versun 之后。

## 可以带走的做法

1. 装第三方 skill 之前，把 SKILL.md 与随附脚本当可执行依赖读一遍，再固定到具体提交；对默认自动更新的安装方式，改成手动更新或固定版本。
2. 让验证者没有写权限，不能提交自己的发现。Cloudflare 的原因写得直白：让猎手给自己的作业打分，它会放行自己的全部输出。
3. 验证分两层：先用确定性代码检查被引用的文件与路径是否存在、结构是否合法，再交给独立上下文的智能体去反驳。
4. 每个阶段落一个有 schema 的文件，并用脚本校验，而不是只靠提示词要求「格式要对」。
5. 评估代码智能工具时，不报召回率，除非有全量标注集；退而求其次，追踪重跑是否还有新发现、覆盖是否还在增长，并说明这是代理指标。
6. 任何要执行目标仓库代码的步骤，放进禁外网、环境变量白名单、限资源、只写指定目录的沙箱；做不到就保持为待验证。
7. 把星数当发现渠道，不当质量证据。挑一两个与自己场景对得上的技能，用自己的小样本跑一轮再决定留不留。

## 判断

> **结论**
>
> 帖子是一条推广味很重的榜单转述：五个仓库真实、开源、热度高，但「合计 54 万」「5 位工程师」「Google 就是这样」「扫描 128 个仓库」都有口径或依据问题，星数还是 11 月 28 日的旧值。值得读的是仓库本身，尤其是 Cloudflare 的验证者设计和 Google 的新上下文评审，它们共同指向同一个原则：产出者与检验者隔离，阶段结果落盘，人来批准。引用事实时请回到各仓库与 Cloudflare 博客。

## 相关链接

- [Jasper 的中文转述帖](https://x.com/JasperDai999/status/2129514987857281113)（X · @JasperDai999，2026-12-06）
- [yurshevv 的英文原帖](https://x.com/yurshevv/status/2126805072713601118)（X · @yurshevv，2026-11-29）
- [mattpocock/skills](https://github.com/mattpocock/skills)（GitHub）
- [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills)（GitHub）
- [cloudflare/security-audit-skill](https://github.com/cloudflare/security-audit-skill)（GitHub）
- [Build your own vulnerability harness](https://blog.cloudflare.com/build-your-own-vulnerability-harness)（Cloudflare Blog，2026-06-18）
- [obsidianmd/obsidian-skills](https://github.com/obsidianmd/obsidian-skills)（GitHub）
- [google/elephant-goldfish-model](https://github.com/google/elephant-goldfish-model)（GitHub）
- [mattpocock/skills 的安装统计](https://skills.sh/mattpocock/skills)（skills.sh）
