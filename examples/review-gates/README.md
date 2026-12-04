# 分层评审门禁示例

配合手册第 05、06、07、12、16 章。把「完成要有证据」「审查必须收敛」「按路径风险批准」「用事故 PR 评评审系统」写成可运行的脚本和模板。

全部使用本地夹具，不调用模型，不需要 API key。夹具里的「事故案例」是演示数据，不是真实事故。

## 里面有什么

| 路径 | 作用 |
| --- | --- |
| `evidence_gate.py` | 完成证据门禁：命令退出码必须为 0，主张必须带文件和行号，diff 不能超出计划范围；「看起来不错」不算证据 |
| `review_cycle.py` | 审查轮次上限：默认 3 轮完整审查，之后要求重新评估方案，只审新 diff |
| `risk_approve.py` | 按路径风险分级批准：机器人批准不算人工；一次批准只覆盖一个 commit；智能体开的 PR 里操作者必须批准 |
| `score_review.py` | 事故回归评测集打分：召回看已确认缺陷，误报看已知干净的 PR |
| `templates/REVIEW.md` | 评审规则模板 |
| `templates/CODEOWNERS` | 高风险路径的 CODEOWNERS 示例 |
| `templates/risk-rules.json` | 与上一行配套的批准人数规则 |
| `templates/review-cycle.json` | 轮次上限配置 |
| `templates/incident-case.schema.json` | 评测案例字段 |
| `templates/correction-return.txt` | 短纠正边回传字段（UNIT / VERDICT / REASON / EVIDENCE / SCOPE） |
| `fixtures/` | 通过与拦截用的演示数据 |
| `tests/test_review_gates.py` | 脚本自身的单元测试 |

## 跑起来

在本目录下：

```bash
python -m unittest discover -s tests -v
```

单个门禁：

```bash
python evidence_gate.py \
  --repo fixtures/evidence/pass \
  --plan fixtures/evidence/pass/plan.json \
  --evidence fixtures/evidence/pass/evidence.json \
  --changed-files fixtures/evidence/pass/changed.txt

python evidence_gate.py \
  --repo fixtures/evidence/fail_soft \
  --plan fixtures/evidence/fail_soft/plan.json \
  --evidence fixtures/evidence/fail_soft/evidence.json \
  --changed-files fixtures/evidence/fail_soft/changed.txt

python review_cycle.py \
  --config templates/review-cycle.json \
  --state fixtures/cycle/state_round3.json

python risk_approve.py \
  --rules templates/risk-rules.json \
  --pr fixtures/risk/pr_medium_bot_only.json

python score_review.py \
  --cases fixtures/evals/cases.jsonl \
  --findings fixtures/evals/findings_good.jsonl
```

`python` 与 `python3` 都可以；脚本会把证据包里的 `python` / `python3` 解析成当前解释器。

## 实测输出（2026-12-04，Debian，Python 3.13.5）

自测：`Ran 18 tests in 0.578s`，全部通过。

完成证据门禁，合法证据包退出码为 0：

```text
{"ok": true, "errors": [], "changed_files": ["src/app.py", "tests/test_app.py"], ...}
```

只有「看起来不错，模型很有把握，没有报错」时退出码为 1，并写明这不算完成证据。

审查已满 3 轮时：`action` 为 `reevaluate_approach`，`review_scope` 为 `new_diff_only`。

常规业务文件只有机器人批准时：`required_humans` 为 1，该批准被忽略，理由是「机器人批准不能代替人工」。

演示评测集上，一组「找得到缺陷、干净案例保持安静」的 findings 得到 `recall=1.0`、`false_positive_rate=0.0`；漏掉一个缺陷并在干净案例上报一条，得到 `recall=0.5`、`false_positive_rate=0.5`。这些数字只说明脚本算法，不是任何真实评审系统的成绩。

## 验证范围

- 已验证：四个脚本的通过与拦截路径、glob 匹配（含 `.github` 目录名）、行号窗口。
- 未验证：没有接过真实的 GitHub 分支保护、CODEOWNERS 强制或托管代码评审产品；评测夹具不是真实事故。
