# 持续运营、交接与工作流 review-revision

本文件补齐 `github-oss-dd` 的长期运营契约，防止出现“只做一次、不会迭代”的断点。组合模式负责一次全盘尽调，本文件负责让尽调工作流持续识别变化、去重、复盘、迭代、交接和留痕。

## 1. 七项闭环（逐项验收）

| # | 能力 | 必须机制 | 最小证据 |
|---|---|---|---|
| 1 | 新增内容识别 | 增量扫描 → diff → owner/repo 绑定 → GitHub 核验 → 新仓候选 → dossier/机械层/P1 → 生命周期 `NEW` | `scan_history.jsonl`、`new_candidates.json`、`verify_state`、生命周期事件 |
| 2 | 去重 | 主键 `repo_id`；同 `repo_id` 多版本合并；fork/mirror 按 copy fingerprint 判重；alias map 保留改名/转移 | 单元唯一性、`lifecycle_core.dedupe_rows` 测试、`lifecycle_duplicates.csv`、`lifecycle_aliases.json` |
| 3 | 定期复盘 | 按月重建复盘报告/claims/index/人工抽样；输入变化时重跑四层 Evals | `07_全盘尽调复盘报告.md`、R01–R20、`retrospective_review_sample.csv` |
| 4 | 技能迭代 | 事件触发 + 季度评审；新增用例 → 回测 before/after → CHANGELOG → 升版打 tag → 推送 | `evals/cases.json`、`run_evals.py`、`assets/CHANGELOG.md`、git tag |
| 5 | 定期交接 | 每周生成交接快照；状态、Evals、签核、待办和下一动作可交接 | `HANDOFF.md`、`deliverables/10_交接快照.md`、`data/handoff_log.jsonl` |
| 6 | 溯源评估与 Evals | claim 有 evidence refs；P1 引用真值与语义审计；四层 Evals + GOAL 聚合 + 工作流 Evals | `project_claims.csv`、`audit_p1_citations.py`、`audit_p1_semantics.py`、各 eval report |
| 7 | 工作流 review-revision | 固定节奏逐项审计七闭环，记录 findings、actions、before/after；FAIL 阻断下一次交付 | `workflow_review.py`、`workflow_review_history.jsonl`、工作流 Eval |

## 2. 运营节奏

| 周期 | 动作 | 执行入口 | 逾期规则 |
|---|---|---|---|
| 每周 | 增量扫描、新增候选核验；生成本周交接快照 | 增量脚本 + `handoff_snapshot.py` | 交接超过 7 天视为逾期，写入待办 |
| 每月 | 全量复盘报告 + 工作流 review-revision + 四层 Evals；**月度复盘审四层指标**：资产覆盖率、边界误判与 needs_review 积压、边 precision 与 pending、token/仓 与预算用量、人工复核积压（契约见 `reuse-graph-contract.md`） | `build_retrospective_report.py`、`workflow_review.py`、四层 Evals、`run_reuse_graph_evals.py` | 复盘/工作流审计超过 31 天视为逾期 |
| 每季度 | 技能迭代评审：规则保留/修订/废弃、用例回归、升版 | `evals/run_evals.py`、`assets/CHANGELOG.md` | 超过 92 天视为逾期 |
| 事件触发 | 新增未覆盖风险、Eval FAIL、人工签核被推翻、新本机依赖、来源缺失、用户要求重启 | 立即开 review，不受周期限制 | 阻断交付，直到修复并重跑 Evals |

节奏配置写入项目 `data/workflow_governance_policy.json`；自动任务不可替代人工真实签核，只负责提醒、扫描、留痕和门禁。

## 3. 工作流 review-revision 流程

1. **收集证据**：读取最近扫描、生命周期事件、复盘报告、Evals、人工签核、handoff log 与技能版本。
2. **逐项审计**：对七项闭环分别给出 `PASS` / `ATTENTION`，每项必须带文件路径或命令输出作为 evidence。
3. **形成发现**：区分缺口、风险、过时文档、待办；不要把“脚本存在”等同于“已运行通过”。
4. **修订**：一次只改一个机制；涉及签核时必须保留真实 reviewer/timestamp，不得自动伪装人工批准。
5. **回测**：重跑相关 Evals 与审计；before/after 写入历史记录。
6. **交接**：更新 `HANDOFF.md` 与交接快照，标明 `snapshot_id`、Evals、人工签核、未决项、下一动作。
7. **技能迭代**：若工作流修订改变了技能契约，新增/更新 `evals/` 用例 → 全 PASS → 更新 CHANGELOG → 升版并打 tag 推送。

## 4. 交接快照模板（必须包含）

```text
时间 / Owner / snapshot_id
数据规模与状态：机械层、五问、P1、目录、claim、评级、生命周期
本轮变更：新增、去重、重大更新、删除
Evals：final / lifecycle / trust_hype / retrospective / domain / workflow / skill
人工签核：真实 reviewer、时间、approved/rejected/pending（禁止伪造）
风险与未决项
待办：负责人 + 截止时间 + 触发条件
下一动作
```

交接文件落盘到 `HANDOFF.md` 与 `deliverables/10_交接快照.md`；追加式日志写入 `data/handoff_log.jsonl`。交接快照要能让接手者在没有对话上下文时独立运行门禁。

## 5. 人工签核与溯源边界

- `perfect/完美`、真实性和人工抽样必须保留 `manual_review_status`、`reviewer`、`reviewed_at`、`review_notes`。
- 复盘/评级重建时，只有内容指纹一致且原签核仍有效才可保留签核；输入或 `snapshot_id` 变化必须重新抽样签核或明确记录失效。
- 每条 claim 必须有 `evidence_refs` 或 `source_refs`；没有证据的内容写 `未核验/待补证`，不得写成结论。
- 工作流审计、交接和复盘都要写 `变更记录`；禁止只改报告文字而不改机制或证据。

## 6. 触发与失败处理

- `workflow_review.py` 输出 `PASS` 才能标记工作流健康；任何一项 `ATTENTION` 都进入待办并阻断“已完成”声明。
- Eval 任一 FAIL 时先修复、再跑全量门禁；不得用“跑过一轮”“自动化到期”“报告写完”替代验收。
- 连续两次复盘出现同一待办，升级为 Owner 阻断项；连续两个季度无证据支撑的规则进入废弃候选。
- 逾期交付必须在交接快照中标红并写明原因、补救动作与截止时间。
