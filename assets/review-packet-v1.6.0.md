# Review Packet — github-oss-dd v1.6.0（2026-12-24）

## 1. 证据索引
- 变更文件：`scripts/local_audit.py`、`rules/local_audit_rules.json`、`hooks/pre-commit`、`hooks/README.md`、`references/local-audit-no-third-party.md`、`references/dd-issue-ledger.md`、`README.md`、`README.zh-CN.md`、`SKILL.md`、`references/review-revision.md`、`references/script-manifests.md`、`evals/cases.json`、`evals/run_evals.py`、`assets/CHANGELOG.md`、`assets/release-notes-v1.6.0.md`、`assets/iteration-review-v4-baseline.md`、`assets/iteration-review-v4-report.md`、`assets/review-packet-v1.6.0.md`。
- 主要证据引用：`evals/cases.json`（X-01..X-06 / T-POS-25..26）、`scripts/local_audit.py`（`LA-01`..`LA-08`、`--selftest`、`--benchmark`）、`references/local-audit-no-third-party.md`、`references/dd-issue-ledger.md`（INC-01..INC-13）。
- 文档/脚本哈希与逐项检查结果：`local_audit_report.json`（`deterministic_sha256`、`rules_sha256`、`inventory_digest`）。

## 2. 复现命令
```bash
python -I scripts/local_audit.py --selftest
python -I scripts/local_audit.py --benchmark
python -I scripts/local_audit.py --base . --out-dir local_audit_out --json
python -I evals/run_evals.py
python -I scripts/eval_dd.py evals/fixtures/good_report.md
python -I scripts/workflow_review.py --selftest
python -I scripts/check_relock_deliverables.py --selftest
```

## 3. 环境锁
- 本机实测：Windows 10 X64 / Python 3.11 / PowerShell 7；`probe.py --json` 显示 `blocking=[]`。
- 规则版本：`local_audit_rules.v1`（`rules_sha256` 见报告）；工具版本 `local_audit.py v1.6.0`。
- 离线约束：`local_audit.py` 无网络模块导入（selftest AST 检查）；不依赖第三方模型。

## 4. 自动检查结果
- `evals/run_evals.py`：**77/77 PASS**。
- `local_audit.py --selftest`：**15/15 PASS**；`--benchmark`：precision=1.0、recall=1.0、F1=1.0、accuracy=1.0、FPR=0.0（12 正例 / 5 清洁文件，redaction/determinism/tamper 均 True）。
- `local_audit.py --base .`（技能仓库自审）：PASS，0 findings。
- `eval_dd.py`：8/8；`workflow_review.py --selftest`：PASS；`check_relock_deliverables.py --selftest`：PASS。

## 5. 交叉评审记录
- 本轮为本地确定性审计 L1（无第三方模型）；未调用独立模型，不写“第三方已审计/独立模型审计 PASS”。
- 独立模型审计通道仍为可选 L3；本地通道的交叉复核需真实双人复核后升级到 L2。

## 6. 抽样人工复核点
- 抽样方法：`local_audit.py` 按 `seed=github-oss-dd-local-audit-v1` 对文件路径哈希排序取前 `sample_size` 个。
- 本轮状态：`pending`；复核人：待填；未伪造签名或时间。
- 复跑命令：`python -I scripts/local_audit.py --base . --out-dir local_audit_out --json`。

## 7. 已知风险
- `local_audit.py` 是确定性规则/正则检测，不是法律意见，也不证明“不存在”风险；「未检出」≠「不存在」。
- 合成基准 100% 仅表示标注夹具上达标，真实世界仍需人工/独立复核。
- 未重新调用第三方模型审计；如需要 L3，须按 `references/full-catalog-relock-audit.md` 独立调用并记录原始输出。
- 旧发布 v1.5.1 及更早文档只读保留；升级安装副本需同步新文件。

## 8. 修订记录
- v1.5.1 → v1.6.0：新增本地确定性审计（`local_audit.py`/规则/hooks/基准/自测）、经验台账 `dd-issue-ledger.md`（INC-01..13）、双语 README、X-01..X-06 回归用例、版权/合规边界与 `.gitignore` 更新；RED 65/77 → GREEN 77/77。
