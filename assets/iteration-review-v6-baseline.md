# Iteration Review v6 Baseline — github-oss-dd v1.7.0 → v1.8.0

> 升级前基线（P0 实测）；`v1.7.0` 产物只读保留，不覆盖。

## 1. 基线版本与环境

- 版本：v1.7.0（五维选型证据包）；分支 `feat/v1.8.0-report-lifecycle`。
- 环境：Windows / PowerShell 7 / Python 3.11 / gh keyring。
- 基线门禁：`evals/run_evals.py` 95/95 PASS（schema 1.8，触发词 84）；`collect_selection.py --selftest` 12/12；`selection_scan.py --selftest` 16/16、`--benchmark` precision/recall/F1=1.0000 FPR=0.0000；`local_audit.py --selftest` 15/15、`--benchmark` 1.0000/0.0000 不退化；`eval_dd.py` 8/8；`workflow_review.py` 7/7；`check_relock_deliverables.py --selftest` PASS；`probe.py --json` blocking=[]。

## 2. 目标与计划

- 目标：v1.8.0 项目报告卡 + 九章详细报告 + 版本化增量报告（1.0/1.1/…、章节复用/失效、diff、多语言、批量按 repo_id）。
- 新增：`scripts/report_compile.py`、`rules/report_rules.json`、`references/report-contract.md`。
- 修改：`scripts/collect_selection.py`（`--ref` 已具备）、`workflow_review.py`（112/88 与 v1.8 产物）、evals（schema 1.9，新增 17 用例共 112；触发词 88）、README/SKILL/manifests。
- 约束：`report_compile.py` 零网络/零 LLM/不执行目标代码；旧版本不可变；无事实就不写叙述；未真实签核的画像/试点保持 `pending`；不设总分/适配结论；L1 自审。
- 回滚点：v1.7.0。
