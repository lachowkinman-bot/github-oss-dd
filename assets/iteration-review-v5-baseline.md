# Iteration Review v5 Baseline — github-oss-dd v1.6.0 → v1.7.0

> 升级前基线（P0 实测）；旧 `v1.6.0` 发布产物只读保留，不覆盖。

## 1. 基线与环境

- 版本：v1.6.0（tag `v1.6.0`，commit `9ae98d16d9ad5c187c3467a43510a832bf27fd61`）
- 工作分支：`feat/v1.7.0-selection-evidence`
- 环境：Windows / PowerShell 7 / Python 3.11 / gh keyring 已登录
- 依赖声明：`probe.py --json` → `blocking=[]`；`bin:opencode(opt)=true`

## 2. 基线门禁实测

| 门禁 | 实测结果 |
|---|---|
| `python -I evals/run_evals.py` | `EVALS: 77/77 PASS`（schema 1.7，触发词 80） |
| `python -I scripts/local_audit.py --selftest` | `SELFTEST: PASS (15/15)` |
| `python -I scripts/local_audit.py --benchmark` | `LOCAL_AUDIT_BENCHMARK: PASS precision=1.0000 recall=1.0000 f1=1.0000 accuracy=1.0000 fpr=0.0000`（12 正例 + 5 清洁文件） |
| `python -I scripts/eval_dd.py evals/fixtures/good_report.md` | `eval: 8/8` |
| `python -I scripts/workflow_review.py --selftest` | `SELFTEST: PASS (2/2 pass)` |
| `python -I scripts/workflow_review.py --base .` | `WORKFLOW_REVIEW: PASS (7/7)` |
| `python -I scripts/check_relock_deliverables.py --selftest` | `SELFTEST: PASS (2/2 pass)` |
| `python -I scripts/probe.py --json` | `blocking=[]`，可选依赖缺失见 `degraded_paths` |

## 3. 规则编号与兼容性风险

- v1.6.0 源码中不存在 `DD-*` 规则前缀；现有本地审计使用 `LA-*`（如 `LA-SEC-001`、`LA-NAME-001`），不冲突。
- 新规则 ID：`DD-LIC-001..004`、`DD-CLAIM-001`、`DD-EVAL-001..002`、`DD-PROD-001..002`、`DD-FIT-001`。
- 兼容性风险：旧 `static_scan.py` 现场联网读取 README/package.json；v1.7 改为 `selection_snapshot` 优先，旧快照保留回退并标记 `network_used`。
- 旧 `local_audit.py --benchmark` 不纳入 DD 夹具；新增 DD 夹具进入 `selection_scan.py --benchmark`，两套基准都需通过。

## 4. v1.7.0 实现计划

1. P1：`collect_selection.py`（只读 GitHub、`--ref` 固定、tarball 优先/白名单回退、API issues/releases）、`selection_scan.py` 与 `rules/selection_rules.json`、公共骨架与维度 1 许可证模块。
2. P2：维度 2 宣称匹配（双语别名、主证据语料、弱线索不升级、四态）。
3. P3：维度 3 评估证据存在性（完整/部分门控、复现缺口、负面证据范围与阈值比较）。
4. P4：维度 4 生产就绪信号（SECURITY 渠道、SemVer 窗口、issue 分桶与否定排除）及维护者健康度分离。
5. P5：维度 5 适配性输入、`dd_summary`、`present.py` 摘要、`eval_dd.py --selection` S1–S7。
6. P6：18 个新 evals（95/95）、合成夹具/基准、契约文档、双语 README、review packet、v1.7.0 发布准备。

## 5. 状态

- 基线实测通过，未修改任何 v1.6.0 产物；`v1.7.0` 仅标 L1 确定性自审，不伪造独立审计。
