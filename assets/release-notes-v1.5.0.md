# github-oss-dd v1.5.0 Release Notes（2026-12-23）

## 主题
任务分级路由与 Token 治理、工作区数据治理、可复用脚本 manifests、无第三方审计的 review-revision 自审阶梯与 `workflow_review.py`，以及主机绑定残留清理（T4/T6 迭代评审 v3）。

## 新增与变更

### 1. 主机绑定清理（P0）
- `references/iteration-rules.md` §5 Owner 改为中性表述：「尽调工作流负责人（当前：尽调项目 Owner，即尽调产出目录维护者）」；全库扫描清理盘符/绝对路径/本机目录名残留。

### 2. 运行时环境适配（T6）
- `SKILL.md` metadata `optional.bins` 新增 `opencode`，compatibility 声明同步；
- `scripts/probe.py` 探测 `opencode`（缺失时 `degraded_paths` 提示「独立模型审计不可用 → 降级为确定性自审，不得伪造独立模型 PASS」）；
- `references/portability.md` 新增 opencode 降级行；`evals` 新增 V-02 用例。

### 3. 任务分级路由与 Token 治理
- 新增 `references/task-routing-token-policy.md`：单仓快速（`probe+collect_meta+static_scan+present`）、单仓完整（八阶段 + `scan_deps`/`crosscheck`/`eval_dd`）、批量（断点续跑 + `--no-net` + `NOT_COLLECTED`）、千仓全量（v1.4 流水线 + 审计降级阶梯 + `check_relock_deliverables`）；档位升降 finding 记录；预算阈值、台账指标与失败回退。
- 基准（工作区快照 S20261222122656）：50 仓黄金集 199,678 → 4,420 tokens（-97.79%）；每仓平均 3,993.56 → 88.40 tokens；确定性字段 LLM=0。

### 4. 工作区数据治理
- 新增 `references/data-governance.md`：原始证据只读/派生可重建/缓存可清理/索引/增量 `actions=0`/快照/`schema_version` 迁移/血缘/回滚/`--base` 契约/旧产物只读兼容。

### 5. 可复用脚本准入与 manifest
- 新增 `references/script-manifests.md`：13 个脚本的输入输出 schema、适用任务、版本、测试用例、benchmark、失败回退、任务路由；v1.4+ 审计脚本均支持 `--base` 与 `--selftest`（`run_model_audit.py` 本版新增 `--selftest`）。
- 新增 `scripts/workflow_review.py`：七项闭环确定性检查 W01–W07，`--selftest` 有效 fixture 通过/缺 opencode 被检出。

### 6. 无第三方审计的 review-revision
- 新增 `references/review-revision.md` 与 `assets/review-packet-template.md`（证据索引/复现命令/环境锁/自动检查结果/交叉评审记录/抽样人工复核点/已知风险/修订记录）。
- 审计阶梯 L1/L2/L3：仅确定性自审时必须显式标注 **「自审（确定性）·未达独立审计强度」** 并降低置信度；独立模型审计（≥2 可用模型，隔离上下文）为加分强度，非唯一通道；模型不可用/限额/拒绝调用如实记录，不伪造 PASS。
- 确定性自审四门：`scripts/eval_dd.py`、`evals/run_evals.py`、`scripts/workflow_review.py`、`scripts/check_relock_deliverables.py --selftest`。

### 7. Evals 与文档
- `evals/cases.json` schema_version 1.5：用例 55 → **67**、触发词 66 → **73**；新增 T-POS-21..24、L-04、V-01..V-07。
- 新增 `assets/iteration-review-v3-baseline.md`、`assets/iteration-review-v3-report.md`、`assets/release-notes-v1.5.0.md`；同步 `README.md`、`SKILL.md`、`evals/README.md`、GitHub description/topics。

## 验证摘要
- TDD：RED **58/67**（V-01..V-07、D-01、L-04 等失败）→ GREEN **67/67 PASS**。
- `eval_dd.py` 8/8 PASS；`workflow_review.py` 7/7 PASS；`check_relock_deliverables.py --selftest` 2/2 PASS；`probe.py --json` blocking=[] 且探测 `bin:opencode(opt)`。
- 干净目标机复制安装/全新 clone 后 evals 与 selftest 全 PASS、不依赖本机数据或绝对路径；发布包 checksum 见 Release 附件与报告。
- 本版本采用 **L1 自审（确定性）·未达独立审计强度**：未对本次文档/工具增量单独调用第三方模型审计；置信度按阶梯降低，不宣称“第三方已审计”。（工作区 v1.4.0 全量交付另已有 SubQ + Nemotron 双模型审计记录，不混用于本次增量。）
