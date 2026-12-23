# Review Packet 模板（复制后填写，缺一不可）

- 交付/技能版本：`<vX.Y.Z>` · 快照：`<snapshot_id>` · 生成时间（UTC）：`<YYYY-MM-DDTHH:MM:SSZ>`
- 交付结论等级：`<L1 自审（确定性）·未达独立审计强度 / L2 交叉复核 / L3 独立模型审计（≥2 模型）>`

## 1. 证据索引

| 结论/产物 | 证据引用（文件/行/哈希/命令） | 可回查 |
|---|---|---|
| `<模板填写>` | `<evidence_refs>` | 是/否 |

## 2. 复现命令

```bash
# 从目标机干净目录开始，逐条可复制执行；列出环境准备、probe、采集/重锁、校验、审计命令
python -I scripts/probe.py --json
python -I evals/run_evals.py
python -I scripts/eval_dd.py <report.md>
python -I scripts/workflow_review.py
python -I scripts/check_relock_deliverables.py --selftest
```

## 3. 环境锁

- OS/架构/Shell：`<填写>`；Python：`<填写>`；gh：`<版本与登录方式/仅存在性>`；opencode：`<版本或缺失>`
- 依赖版本：`<git/7z 等>`；网络档位：`<完整 / API-only / 离线 / 代理>`；容器/裸机：`<填写>`；首次运行：`<是/否>`
- `probe.py --json` 输出摘要：`<blocking / missing_optional / degraded_paths / credential 类型（不写密钥值）>`

## 4. 自动检查结果

| 门禁 | 命令 | 退出码 | 结果 | 报告/哈希 |
|---|---|---:|---|---|
| eval_dd | `python -I scripts/eval_dd.py ...` | 0 | PASS/FAIL | `<path>` |
| run_evals | `python -I evals/run_evals.py` | 0 | `EVALS: N/N PASS` | `<log>` |
| workflow_review | `python -I scripts/workflow_review.py` | 0 | `WORKFLOW_REVIEW: PASS (7/7)` | `<log>` |
| check_relock | `python -I scripts/check_relock_deliverables.py --selftest` | 0 | `SELFTEST: PASS` | `<log>` |
| probe | `python -I scripts/probe.py --json` | 0/1 | blocking/降级说明 | `<json>` |

## 5. 交叉评审记录

- 独立模型审计（如有）：模型名、原始输出路径、正确数/总数、verdict、不可用模型及原因（unavailable）。
- 若无独立模型审计：显式写「无第三方独立模型审计；执行 L1 确定性自审」并说明原因（模型限额/离线/用户未要求），禁止写“第三方已审计”。
- 双人/双模型交叉复核（如有）：reviewer、时间、范围、结论。

## 6. 抽样人工复核点

| 样本 | 种子/方法 | reviewer | reviewed_at | 结论 | 备注 |
|---|---|---|---|---|---|
| `<样本>` | `<可复算种子>` | `<真实 reviewer>` | `<时间>` | approved/rejected/pending | 不得伪造 |

## 7. 已知风险

- 残余受限项 / 未覆盖生态或许可 / 未验证字段（`NOT_COLLECTED(原因)`）
- 置信度与降级标记：`<自审（确定性）·未达独立审计强度 / L2 / L3>`
- 未决项与截止时间：`<负责人 + 日期>`

## 8. 修订记录

| 问题 | 变更 | before/after | 版本/tag |
|---|---|---|---|
| `<finding>` | `<最小修改>` | `<指标对比>` | `<vX.Y.Z>` |
