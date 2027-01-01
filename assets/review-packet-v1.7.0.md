# Review Packet — github-oss-dd v1.7.0（2027-01-01）

## 1. 证据索引

- 采集：`scripts/collect_selection.py`（`--ref`、tarball/白名单、manifest、issues/releases、`--selftest`）。
- 离线分析：`scripts/selection_scan.py`、`scripts/selection_checks/{common,license_checks,claim_checks,eval_checks,readiness_checks,fit_checks,synthetic}.py`。
- 规则：`rules/selection_rules.json`（规则版本、别名、阈值、许可证模板排除、issue 分桶）。
- 集成：`scripts/static_scan.py`、`scripts/present.py`、`scripts/eval_dd.py`、`scripts/workflow_review.py`。
- 测试：`evals/cases.json`（schema 1.8，95 用例）、`evals/run_evals.py`、`evals/selection_contract.py`。
- 文档/发布：`references/selection-evidence.md`、`assets/selection-pilot-review-template.md`、`assets/iteration-review-v5-baseline.md`、`assets/iteration-review-v5-report.md`、`assets/release-notes-v1.7.0.md`、`README.md`、`README.zh-CN.md`、`references/script-manifests.md`、`assets/CHANGELOG.md`。

## 2. 复现命令

```bash
python -I evals/run_evals.py
python -I scripts/collect_selection.py --selftest
python -I scripts/selection_scan.py --selftest
python -I scripts/selection_scan.py --benchmark
python -I scripts/local_audit.py --selftest
python -I scripts/local_audit.py --benchmark
python -I scripts/eval_dd.py evals/fixtures/good_report.md
python -I scripts/workflow_review.py --selftest
python -I scripts/workflow_review.py --base .
python -I scripts/check_relock_deliverables.py --selftest
python -I scripts/probe.py --json
```

## 3. 环境锁

- Windows / PowerShell 7 / Python 3.11 / gh keyring 已登录；`probe.py --json` blocking=[]。
- 分析器 `selection_scan.py` 及其 import 图无网络/子进程模块；schema `selection.v1`、`selection_rules.v1`、evals schema 1.8。
- 基准：`local_audit.py --benchmark` 原 12 正例 + 5 清洁文件不变；`selection_scan.py --benchmark` 合成夹具（clean、issues、license、partial）。

## 4. 自动检查结果

- `evals/run_evals.py`：**95/95 PASS**（基线 77 + 新增 18）。
- `collect_selection.py --selftest`：12/12 PASS；`selection_scan.py --selftest`：16/16 PASS；`selection_scan.py --benchmark`：PASS（precision/recall/F1=1.0000，FPR=0.0000，claim F1=1.0000）。
- `local_audit.py --selftest` 15/15、`--benchmark` PASS（与基线一致）；`eval_dd.py` 8/8；`eval_dd.py --selection` 15/15；`workflow_review.py` 7/7；`check_relock_deliverables.py --selftest` PASS。

## 5. 交叉评审记录

- 本轮为 **L1 确定性自审 / 本地确定性审计（无第三方模型复核）**；未调用独立模型，不写“第三方已审计”。
- 合成夹具自审发现并修复：隐藏文件路径 `.env.example`/`.github/CODEOWNERS` 被误裁前导点、标准 Apache 文本 meta 许可源不一致导致误报、最新稳定 release 需按发布时间排序；均补入 `selection_contract.py` 回归断言。
- 真实仓库试点未在发布包内执行，模板 `assets/selection-pilot-review-template.md` 保持 `pending`。

## 6. 抽样人工复核点

- 方法：按 `selection_scan.py --benchmark` 合成夹具与 `Q-S01..S12` 契约用例逐项复核；真实仓库抽样待用户外部试点。
- 状态：`pending`（真实仓库）；合成夹具复核已完成，仅代表夹具通过。
- 复核人：待填（真实试点）；不得伪造签名或时间。

## 7. 已知风险

- 词法宣称匹配存在同义改写漏配/同名误配，低匹配仅为待人工确认项。
- 许可证/CLA/附加条款信号不是法律意见，需法务确认；标准模板排除仍可能误报/漏报。
- issue 关键词桶为候选线索，否定排除为紧邻子句级启发式；截断窗口不是总体。
- 合成 benchmark 不代表真实世界准确率；真实仓库、真实许可证与真实复现效果需用户/法务/试点复核。
- 单仓模式不评估同名多仓许可证变体；全链离线依赖旧 `scan_deps.py --no-net` 约定。

## 8. 修订记录

- v1.6.0 → v1.7.0：新增 `collect_selection.py`、`selection_scan.py` 及五维 checks、`selection_rules.json`、`selection.v1` 输出、DD-* 规则 10 条、S1–S7 报告门禁、95 evals、合成基准；旧 77 用例、local_audit 基准与旧命令兼容；静态扫描改快照优先。审计等级 L1。
