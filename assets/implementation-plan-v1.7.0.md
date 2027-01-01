# v1.7.0 Implementation Plan (P0)

- 目标：在 `github-oss-dd` 内新增五维尽调选型证据包，保留 v1.6.0 的八阶段、旧 CLI/字段/退出码与 77 用例。
- 新增脚本：`scripts/collect_selection.py`（采集，只读 GitHub）、`scripts/selection_scan.py`（离线分析，stdlib-only）、`scripts/selection_checks/*`（纯函数模块）。
- 新增规则：`rules/selection_rules.json`（版本、别名、阈值、词典、标准许可证排除、issue 分桶）。
- 修改脚本：`static_scan.py`（快照优先）、`present.py`（存在 `selection.json` 时追加摘要）、`eval_dd.py`（仅 `--selection` 时追加 S1–S7）、`workflow_review.py`（阈值/必需文件）。
- 输出：`selection.json`（`selection.v1`）：`license_evidence` / `claim_evidence` / `eval_evidence_presence` / `readiness_signals` / `fit_inputs` + `evidence_index` + `findings` + `gaps` + `dd_summary` + `deterministic_sha256`。
- 约束：分析零网络零执行零 LLM；新增 DD 规则最高 WARN；缺失/未找到严格按 full/partial/not_collected 门控；许可证只输出事实与“需法务确认”。
- 夹具/基准：`selection_scan.py --benchmark` 合成夹具（清洁、问题聚合、许可证/CLA/附加条款、partial 快照）；`local_audit.py --benchmark` 保持不变。
- 兼容性：旧快照缺 `selection_snapshot` 时 `selection_scan.py` 输出 `not_collected` 并非零退出；旧 `eval_dd.py` 无 `--selection` 仍只跑 E1–E8。
- 提交：P0 基线/计划；P1 采集骨架+维度1；P2 维度2；P3 维度3；P4 维度4；P5 维度5/摘要/S 门禁；P6 evals/文档/发布。
