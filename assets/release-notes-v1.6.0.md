# github-oss-dd v1.6.0 Release Notes（2026-12-24）

## 摘要
v1.6.0 新增**无第三方模型的本地确定性审计**能力，并把真实增量尽调中识别的问题与解决方法沉淀为可执行经验台账；同步发布中英文双 README（主页英文 `README.md`，中文版 `README.zh-CN.md`）。

## 新增/修改
- **本地确定性审计（无第三方模型）**：新增 `scripts/local_audit.py`（stdlib-only，`--base`/`--out-dir`/`--json`/`--strict`/`--expect-digest`/`--selftest`/`--benchmark`）、`rules/local_audit_rules.json`、`hooks/pre-commit`、`hooks/README.md`、`references/local-audit-no-third-party.md`。
  - 本地数据安全：默认离线（`network_used=false`）、只读、不执行目标代码、路径限制 `--base`、越界符号链接 `LA-PATH-001`、敏感值仅存 `match_sha256[:16]` 且 `redacted=true`。
  - 质量/信度/效度：findings 带 `rule_id` + `path#line` 证据引用；规则 sha256；`deterministic_sha256` 可复现；合成基准测 precision/recall/F1/accuracy/FPR（阈值 ≥0.95 / FPR≤0.05）；抽样人工复核点 `pending`，不伪造签核。
  - 审计等级：无第三方模型只标「本地确定性审计（L1）· 未达独立审计强度」，不冒充第三方审计。
- **尽调问题经验沉淀**：新增 `references/dd-issue-ledger.md`（INC-01..INC-13，覆盖快照重锁、计数漂移、P1 账本同步、机械层追加、未触发仓 P2 保留、候选覆盖、文件移动去重、签核快照、阶段报告依赖、Token 质量门、缺失模型降级、脱敏/注入、版权合规）。
- **双语 README**：`README.md` 为英文主页并链接 [`README.zh-CN.md`](README.zh-CN.md)；中文版同步 v1.6 本地审计、经验台账、版权合规与版本记录。
- **文档/契约更新**：`SKILL.md` 增加本地审计触发词/导航/契约；`references/review-revision.md` 纳入本地审计 L1/L2；`references/script-manifests.md` 登记 `local_audit.py` 与 v1.6 测试 runner；`evals/cases.json` schema 1.7 扩至 **77 用例 / 80 触发词**（新增 `T-POS-25..26`、`X-01..X-06`、双语 README 校验）。
- **版权/风险控制**：`LICENSE` + `NOTICE` 保留；仓库仅含原创脚本/文档与最小公开元数据夹具；`.gitignore` 排除 `local_audit_out/`、`.local-audit/`、缓存；不提供绕过 DRM/侵权方法；README 增加权利人通知与下架替换渠道。
- **发布产物**：`assets/iteration-review-v4-baseline.md`、`assets/iteration-review-v4-report.md`、`assets/review-packet-v1.6.0.md`、本 release notes、`assets/CHANGELOG.md` v1.6.0 条目。

## 验证摘要
- `evals/run_evals.py`：**77/77 PASS**（schema 1.7；RED 65/77 → GREEN 77/77）。
- `local_audit.py --selftest`：**15/15 PASS**；`--benchmark`：`precision=1.0 recall=1.0 f1=1.0 accuracy=1.0 fpr=0.0 redaction=True determinism=True tamper=True`（12 正例 + 5 清洁文件）。
- `eval_dd.py`：8/8；`workflow_review.py`：7/7（实际 review packet）；`check_relock_deliverables.py --selftest`：PASS；`probe.py --json`：`blocking=[]`。
- 本机耗时实测：`--selftest` median 223.6 ms（221.6/223.6/234.3）；`--benchmark` median 207.9 ms（220.4/207.9/203.5）。
- 审计等级：**L1 本地确定性审计（无第三方模型复核）**；未调用第三方模型，未伪造 PASS。
- 源码归档：`github-oss-dd-v1.6.0.zip` + `.sha256`（GitHub Release v1.6.0 资产）。

## 升级说明
- v1.5.1 → v1.6.0：向后兼容，新增文件与契约；旧 `v1.5.x` 文档与 review packet 只读保留。
- 若从 v1.5.1 升级安装副本，请同步 `scripts/local_audit.py`、`rules/`、`hooks/`、`references/local-audit-no-third-party.md`、`references/dd-issue-ledger.md`、双语 README 与 `evals/`。
