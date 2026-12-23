# github-oss-dd v1.5.1 Release Notes（2026-12-23）

## 主题
迭代评审 v3 补丁（v1.5.0 → v1.5.1）：补 v1.5.0 实际填写的 review packet、workflow_review 校验实际 packet、工作流逐阶段复盘与成功率对比、脚本 benchmark 实测证据；不改变单仓八阶段阈值与既有输出契约。

## 修复/补充
- 实际 review packet：新增 `assets/review-packet-v1.5.0.md`（v1.5.0 实际交付）与 `assets/review-packet-v1.5.1.md`（本补丁），八项必填字段完整、无模板占位符；`scripts/workflow_review.py` W06 校验实际 packet。
- 工作流阶段级复盘：报告 §1.1 逐项覆盖单仓八阶段（0/0.5→7）与组合/全盘的成功路径、失败路径、人工介入点、重试与降级、耗时/token 证据；样例阶段实跑 pika 夹具 5/5 脚本 PASS。
- 成功率对比：报告 §10 增加 evals 成功率（55/55=100% → 67/67=100% → 69/69=100%）、安装/clone smoke 成功率（2/2）、样例阶段成功率（5/5）。
- Benchmark 证据：报告 §10.1 与 `references/script-manifests.md` 记录 3 次运行中位数与原始 ms（`run_model_audit --selftest` 58.2ms、`build_compact_audit_packs --selftest` 75.0ms、`record_final_model_audits --selftest` 60.1ms、`check_relock --selftest` 116.3ms、`eval_dd` 52.2ms、`probe --force` 1528.7ms、`workflow_review --selftest` 164.2ms、`evals/run_evals.py` 69 用例 5.50s median）；原始 JSON `workflow_v2/skill_v1.5.1_benchmarks.json`。
- Evals：schema_version 1.6，用例 67→**69**，新增 V-08（实际 review packet 与 workflow_review 校验）、V-09（阶段复盘/成功率/benchmark 证据）。RED 67/69 → GREEN **69/69 PASS**。
- 旧版 v1.5.0（commit `5c43c8d`、tag `v1.5.0`）只读保留；v1.5.1 为 v1.x.y 修补版。

## 验证摘要
- `evals/run_evals.py`：**69/69 PASS**；`eval_dd.py`：8/8；`workflow_review.py`：7/7（含实际 packet）；`check_relock_deliverables.py --selftest`：2/2；`probe.py --json`：blocking=[]、`bin:opencode(opt)=true`。
- 干净目标机复制安装与全新 clone tag v1.5.1 smoke test 全 PASS；`gh search repos github-oss-dd supply-chain due diligence` 可检索。
- 交付等级：**L1 自审（确定性）·未达独立审计强度**（本补丁未调用第三方模型审计；不伪造第三方 PASS）。
- 源码归档与 sha256 作为 GitHub Release v1.5.1 附件提供（`github-oss-dd-v1.5.1.zip` + `.sha256`）。
