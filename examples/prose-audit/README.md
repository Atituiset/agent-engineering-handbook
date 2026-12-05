# 第 02 章 §8「审计写给智能体的散文」的可运行示例

对应 lauren（@poteto）2026-12-03 的两条帖子（手册条目 `docs/sources/x/context.md` 的 XC-046）。这是**作者观点**。帖子没有给出评测分数，「中位数至少高出 2 分」只是删减规则的例子。

本目录**不调用任何模型，不需要 API key**，只用 Python 标准库。它不做盲法实验，只做两件能在本地算完的事：

| 文件 | 作用 |
| --- | --- |
| `prose_audit.py` | 盘点写给智能体的文本（字节数）并挂上人标好的主张分类；按事先登记的中位数分差决定较大的文字集留下还是丢掉 |
| `inventory.py` | 打印盘点 |
| `prune.py` | 打印删减决定。分数文件里没有 `margin` 就退出 |
| `fixtures/sample-repo/` | 一份小仓库：根说明、skill、cursor 规则、架构文档，外加不该被盘点的源码和 README |
| `fixtures/claims.json` | 分类桩。脚本不会自己把一条主张归类 |
| `fixtures/scores.json` | 编造的三组重复分数，用来演示「差不够 2 分就丢掉较大的那组」 |
| `templates/prose-audit-prompt.zh.md` | 原帖提示词的中译，可以抄去用 |
| `tests/` | 单元测试 |

## 跑起来

在本目录下：

```bash
python -m unittest discover -s tests -v
python inventory.py
python prune.py
```

## 它证明了什么，没证明什么

证明了：

- 盘点会给出字节数，并且不把源码和给人看的 README 算进去。没人标注的文件保持未分类。
- 较大的一组除非中位数比更小的一组至少高出登记的分差，否则记为丢掉。分差必须写在分数文件里。
- 每一层只和下一层更小的文字集比。最小的那组是基线，这条规则不删除它。

没证明：哪份 AGENTS.md 或 skill 该删。夹具里的 10、11、12 是编的，不能拿去和任何真实模型的分数比。
