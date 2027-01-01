# Review Packet — github-oss-dd v1.8.0（2027-01-01）

## 1. 证据索引

- 报告编译器：`scripts/report_compile.py`（报告卡、九章、版本/复用/失效、diff、签核、复现、资产、多语言、批量、selftest）。
- 规则：`rules/report_rules.json`（活动性阈值、卡片优先序、允许画像值、复现安全模式、资产模式、工具类别）。
- 契约：`references/report-contract.md`。
- 测试：`evals/cases.json`（schema 1.9，112 用例）、`evals/run_evals.py`、`evals/report_contract.py`（RP-01..RP-12）。
- 文档/发布：`assets/iteration-review-v6-baseline.md`、`assets/iteration-review-v6-report.md`、`assets/release-notes-v1.8.0.md`、双语 README、`SKILL.md`、`references/script-manifests.md`、`assets/CHANGELOG.md`。

## 2. 复现命令

```bash
python -I evals/run_evals.py
python -I scripts/report_compile.py --selftest
python -I scripts/selection_scan.py --selftest
python -I scripts/selection_scan.py --benchmark
python -I scripts/collect_selection.py --selftest
python -I scripts/local_audit.py --selftest
python -I scripts/local_audit.py --benchmark
python -I scripts/eval_dd.py evals/fixtures/good_report.md
python -I scripts/workflow_review.py --selftest
python -I scripts/workflow_review.py --base .
python -I scripts/check_relock_deliverables.py --selftest
python -I scripts/probe.py --json
```

## 3. 环境锁

- Windows / PowerShell 7 / Python 3.11 / gh keyring；`probe.py --json` blocking=[]。
- `report_compile.py` stdlib-only、零网络、零 LLM、不执行目标代码；schema `report.v1` + `report_state.v1` + `report_narratives.v1`；evals schema 1.9。
- 测试夹具全部为原创合成仓库/合成快照，不包含真实第三方仓库正文或真实签核。

## 4. 自动检查结果

- `evals/run_evals.py`：**112/112 PASS**（v1.7 95 基线不回归 + 新增 17）。
- `report_compile.py --selftest`：**12/12 PASS**；覆盖离线、初始 1.0、幂等、同版加语言、1.1 复用/diff、`--new-round` no-change、bound_hash 拒绝、profile 签核、state 重建。
- v1.7 门禁不退化：`collect_selection` 12/12；`selection_scan` 16/16 与 benchmark 1.0000/0.0000；`local_audit` 15/15 与 benchmark 1.0000/0.0000；`eval_dd` 8/8；`workflow_review` 7/7；`check_relock_deliverables --selftest` PASS。
- RP-01..RP-12 覆盖：初始九章/卡/锚点、repo_id 去重与 alias/fork、ref 基线、1.0→1.1 复用/DIFF/旧版不可变、幂等/新轮次/summary_only、失效矩阵、卡片优先序、画像四态/签核/非法值、复现指南/危险命令/缺文档/试点签核、关联项目/工具链/七类资产、zh/en 同版本同事实与无效引用 fallback、批量归并/无叙事 fallback/离线 selftest。

## 5. 交叉评审记录

- 本轮为 **L1 确定性自审（无第三方模型复核）**；未调用独立模型，不写“第三方已审计”。
- 合成夹具回归暴露并修复：README 路径需在 `selection_snapshot/files` 解析；DD-CLAIM 稳定键需含归一化宣称文本，避免不同 claim 被误判 persisting；env 键在工具箱保留 `env:` 前缀；`validation_errors` 中无效引用不得进入事实/证据引用。均已在 `report_contract.py` 固化断言。
- 真实仓库试点与真人签核未执行，模板保持 `pending`。

## 6. 抽样人工复核点

- 方法：合成夹具逐条断言 + `report_compile.py --selftest`；真实仓库报告试点由用户按 `assets/selection-pilot-review-template.md` 在外部开展。
- 状态：`pending`（真实仓库/真人）；`fixture-reviewer` 仅用于合成测试，不进入发布签核声明。
- 复核人：待填；时间：待填；不得伪造。

## 7. 已知风险

- 外部叙事可能产生证据之外的推断；当前只校验 `evidence_refs` 与 fact_hash，仍需人工审阅语义。
- 无叙事时 fallback 为确定性摘要，可读性有限；真实报告建议由执行代理补充叙事并复核。
- 活动性/完成度/成熟度/未完成 demo 为人工判断，pending 不代表任何结论；`summary_only` 不能解读为无变化。
- 复现指南仅编译/推导步骤，不执行验证；未 `pilot_verified` 前不保证效果；候选可复用资产未获 human_verified，不构成可直接商用结论。
- v1.8 只自动产出资产候选；`human_verified` 需后续人工签核流程；跨快照同名多仓许可证变体仍需批量输入。

## 8. 修订记录

- v1.7.0 → v1.8.0：新增 `report_compile.py`、`report_rules.json`、`report.v1` 与九章模板、报告卡、画像/签核、复现指南、关联/工具链/可复用资产、版本化增量/diff/多语言/批量、17 个新 evals、112/112、workflow_review 112/88；旧 v1.7 产物仍通过。审计等级 L1。
