# github-oss-dd v1.8.0 Release Notes（2027-01-01）

## 摘要

v1.8.0 在 v1.7.0 五维选型证据包之上新增 **项目报告卡 + 九章详细尽调报告 + 版本化增量报告（1.0、1.1、1.2…）**。报告编译器离线、stdlib-only、零 LLM、不执行目标代码；每个唯一 `repo_id` 一个档案，旧版本不可变，未变章节按事实/叙述双层哈希复用，只对比/重算受影响部分。

## 新增/修改

- **`scripts/report_compile.py`**：`--reports-root`、`--new-round`、`--lang zh[,en]`、`--narrative-dir`、`--review`、`--batch-root`、`--rebuild-state`、`--selftest`。
  - 报告卡（固定五块、最多 5 条人工复核信号、无总分/适配结论）；九章详报 S1–S9；`report.json`（`report.v1`）+ `narratives.<lang>.json` + `REPORT.md/REPORT.en.md` + `DIFF.md` + `state.json/events.jsonl/LATEST.json`。
  - 版本规则：幂等重跑不升版；证据/规则/模板/签核/修订/`--new-round` 才递增 minor；旧版字节不可变；缺上一版原始快照 `diff_scope=summary_only`。
  - 签核：`profile`（completion/maturity/unfinished-demo + activity override）与 `pilot`（pilot_verified/pilot_failed）需匹配绑定哈希；不匹配 fail-closed；证据变化自动回 `pending`；签核/修订生成新版本。
  - 零代码复现指南：documented 文档代码块 vs inferred_unverified 推导候选分区；危险命令安全 flags；缺文档 `insufficient_documentation`；仅真实 `pilot_verified` 才允许“已验证/可复现同等效果”措辞。
  - 关联项目/工具箱/七类可复用资产候选（`candidate`，未签核不称 human_verified）；无证据 `no_asset_evidence`；中文默认、英文可选，同版后补语言不升版不改 `report.json`。
- **`rules/report_rules.json`**：活动性阈值（180/365 天）、报告卡优先序与 5 条上限、五档/四轴允许值、安全命令模式、inferred 命令、七类资产模式、工具类别。
- **`references/report-contract.md`**：报告 schema、章节模板、报告卡、画像、复现、资产、复用/失效、diff、签核、语言与 L1 边界契约。
- **`assets/selection-pilot-review-template.md`**：沿用；真实试点由用户在外部完成，repo 内保持 pending。
- **evals**：schema 1.9，新增 17 用例（`T-POS-31..34`、`RP-01..RP-12`、`V-11`），95 → **112**，触发词 84 → **88**；`workflow_review.py` 阈值/必需文件同步更新。
- **文档**：双语 README、`SKILL.md`、`references/script-manifests.md`、`assets/CHANGELOG.md`、`assets/iteration-review-v6-baseline.md`、`assets/iteration-review-v6-report.md`、`assets/review-packet-v1.8.0.md`。

## 验证摘要

- `python -I evals/run_evals.py`：**112/112 PASS**（schema 1.9，触发词 88）。
- `python -I scripts/report_compile.py --selftest`：**12/12 PASS**（离线 import、1.0 九章/卡、幂等、同版加语言、1.1 复用/diff、no-change 新轮次、bound_hash 拒绝、profile 签核、state 重建）。
- 旧 v1.7 门禁不退化：`collect_selection.py --selftest` 12/12；`selection_scan.py --selftest` 16/16、`--benchmark` 1.0000/0.0000；`local_audit.py --selftest` 15/15、`--benchmark` 1.0000/0.0000；`eval_dd.py` 8/8；`workflow_review.py` 7/7；`check_relock_deliverables.py --selftest` PASS。
- 发布等级：**L1 确定性自审**；未调用第三方模型，未伪造独立审计、真实试点或真人签核（`fixture-reviewer` 仅存在于合成测试夹具）。

## 升级说明

- v1.7.0 → v1.8.0：向后兼容；新增 `report_compile.py` 与 `report_rules.json`；旧 `selection.json` 不被修改。
- 真实仓库报告试点与人工签核由用户在外部完成；完成前画像/试点保持 `pending`，不得对外称已验证效果。
