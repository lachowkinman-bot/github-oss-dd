# github-oss-dd v1.7.0 Release Notes（2027-01-01）

## 摘要

v1.7.0 在 v1.6.0 离线本地审计之上新增 **五维尽调选型证据包**：采集阶段只读固化 GitHub 证据，分析阶段离线、无 LLM、不执行目标代码地输出许可证/CLA/附加条款事实、README 宣称匹配、评估证据存在性、生产就绪信号与适配性输入。保持单仓八阶段、旧 CLI/字段/退出码与既有 77 用例兼容。

## 新增/修改

- **采集**：`scripts/collect_selection.py`（`--ref auto|tag|commit`、tarball 优先/白名单回退、200MB/20,000 blob 上限、issues 排除 PR 分页、release 窗口、manifest sha256/截断原因；只读 GitHub，凭证不落盘）。
- **离线分析**：`scripts/selection_scan.py` + `scripts/selection_checks/*`（stdlib-only、零网络、零执行、零 LLM）；输出 `selection.json`（`selection.v1`）五维模块、`evidence_index`、`findings`、`gaps`、`dd_summary`、`deterministic_sha256`。
- **规则**：`rules/selection_rules.json` 集中规则版本、双语别名、匹配阈值、标准许可证排除、评估负面标记、issue 分桶与否定词。新增 `DD-LIC-001..004`、`DD-CLAIM-001`、`DD-EVAL-001..002`、`DD-PROD-001..002`、`DD-FIT-001`；新增 DD 规则在 v1.7.0 仅 INFO/WARN，不自动 RED。
- **完整性与安全**：`full / partial / not_collected` 三态门控；`partial` 禁止缺失固定句、`not_found`、`not_evidenced` 与缺失类 finding；证据摘录 ≤160 字符并脱敏，真实 `.env` 不解析；安全解包拒绝绝对路径/越界/符号链接。
- **集成**：`static_scan.py` 改为 `selection_snapshot` 优先读取并记录 `network_used`；`present.py` 在存在 `selection.json` 时追加摘要；`eval_dd.py --selection` 追加 S1–S7 报告完整性检查（不带时保持 E1–E8）；`workflow_review.py` 阈值更新至 95/84 与 v1.7 产物。
- **测试与基准**：`evals/cases.json` schema 1.8，新增 18 用例（`T-POS-27..30`、`Q-S01..Q-S12`、`S-01`、`V-10`），总计 95；`selection_scan.py --selftest` 16/16；`--benchmark` 合成夹具 precision/recall/F1=1.0、FPR=0.0、claim F1=1.0；`local_audit.py --benchmark` 原基准不变。
- **文档**：`references/selection-evidence.md`、`assets/selection-pilot-review-template.md`、`assets/iteration-review-v5-baseline.md`、`assets/iteration-review-v5-report.md`、`assets/review-packet-v1.7.0.md`、中英文 README、脚本 manifest、CHANGELOG。

## 验证摘要

- `python -I evals/run_evals.py`：**95/95 PASS**（schema 1.8，触发词 84）。
- `selection_scan.py --selftest`：**16/16 PASS**；`--benchmark`：`PASS precision=1.0000 recall=1.0000 f1=1.0000 fpr=0.0000 claim_f1=1.0000`（合成夹具，不代表真实世界准确率）。
- `collect_selection.py --selftest`：12/12 PASS。
- `local_audit.py --selftest` 15/15、`--benchmark` 1.0/1.0/1.0/1.0/FPR 0.0（不退化）。
- `eval_dd.py` E1–E8 8/8；`eval_dd.py --selection` 15/15（S1–S7）；`workflow_review.py --selftest` 与 `--base .` 通过；`check_relock_deliverables.py --selftest` 通过；`probe.py --json` blocking=[]。
- 审计等级：**L1 确定性自审 / 本地确定性审计**；未调用第三方模型，未伪造人工签核或真实仓库试点。

## 升级说明

- v1.6.0 → v1.7.0：向后兼容；旧八阶段可用。执行单仓完整档选型时先 `collect_selection.py`，再 `selection_scan.py`。
- 合成基准只证明标注夹具通过，真实仓库效果仍需用户按 `assets/selection-pilot-review-template.md` 在外部试点复核。
