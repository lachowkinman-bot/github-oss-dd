# Iteration Review v4 Report — github-oss-dd v1.6.0（本地确定性审计 + 经验沉淀 + 双语 README）

## 1. 经验沉淀（尽调过程问题 → 修复 → 回归）
- 新增 `references/dd-issue-ledger.md`，沉淀 **INC-01..INC-13**：
  - INC-01 快照重锁顺序与 schema/policy snapshot mismatch；
  - INC-02 增量后硬编码计数基线漂移；
  - INC-03 P1 追加批次账本未同步（`valid_complete`）；
  - INC-04 机械层全量重写导致既有行时间戳/哈希漂移（追加式合并）；
  - INC-05 T0 全量重跑丢失未触发仓 P2 仓级决策（合并保留）；
  - INC-06 `new_candidates.json` 被覆盖导致候选丢失；
  - INC-07 文件移动误计为新增仓库；
  - INC-08 签核/HANDOFF 快照滞后与授权复核程序；
  - INC-09 阶段报告依赖顺序导致 `old_artifacts_integrity` 级联失败；
  - INC-10 Token before/after 质量门依赖 phase1–3 PASS；
  - INC-11 无第三方模型/模型限额时本地降级；
  - INC-12 不可信文本注入与密钥脱敏；
  - INC-13 版权/合规与发布包边界。
- 每条给出根因、处理、落点脚本/规则、回归用例；与 `evals` 的 X-04 契约用例绑定。

## 2. RED 基线（写测试先失败）
- 在 `evals/cases.json` 增加 schema 1.7：`T-POS-25..26`、`X-01..X-06`，更新 `L-01..L-04`/`A-02` 为双语 README 契约；`evals/run_evals.py` 增加 `local_audit_contract`（reference/files/toolkit/issue_ledger/bilingual/release_evidence）。
- 实现前运行：**65/77 PASS**（失败：`L-04`、`A-02`、`X-01`..`X-06`；双语/本地审计/经验台账/发布产物均缺失）。

## 3. GREEN 实现（最小变更）
- 新增 `scripts/local_audit.py`：离线确定性审计（`LA-01`..`LA-08`）；`--selftest`（15/15）、`--benchmark`（12 正例 + 5 清洁文件，precision/recall/F1/accuracy/FPR、redaction、determinism、tamper）、`--expect-digest`、`--strict`、`--out-dir` 输出 JSON + review packet。
- 新增 `rules/local_audit_rules.json`（`local_audit_rules.v1`：密钥/注入/敏感文件名/版权提示/阈值）。
- 新增 `hooks/pre-commit` + `hooks/README.md`（离线本地审计钩子，可用 `GITHUB_OSS_DD_HOME`/`core.hooksPath` 安装）。
- 新增 `references/local-audit-no-third-party.md`（安全/质量/信度/效度四目标 + L1/L2/L3 降级阶梯 + 版权边界）与 `references/dd-issue-ledger.md`。
- 更新 `SKILL.md`（触发词/导航/契约）、`references/review-revision.md`（L1 本地通道）、`references/script-manifests.md`（新脚本行）、`evals/README.md`、`evals/cases.json`、`evals/run_evals.py`。
- 双语 README：`README.md` 英文主页（链接 `README.zh-CN.md`），`README.zh-CN.md` 中文版（链接 English），同步 v1.6 本地审计、经验台账、版权合规章节。
- 版权/风险控制：`.gitignore` 排除 `local_audit_out/`、`.local-audit/`、缓存；保留 `LICENSE`/`NOTICE`；仅原创脚本/文档 + 最小公开元数据夹具；README 增加权利人通知与下架替换渠道；不提供绕过 DRM 方法。

## 4. GREEN 验证
- `python -I evals/run_evals.py`：**77/77 PASS**（schema 1.7，80 触发词）。
- `python -I scripts/local_audit.py --selftest`：**15/15 PASS**。
- `python -I scripts/local_audit.py --benchmark`：`LOCAL_AUDIT_BENCHMARK: PASS precision=1.0000 recall=1.0000 f1=1.0000 accuracy=1.0000 fpr=0.0000 redaction=True determinism=True tamper=True tp=12 fp=0 fn=0 tn=5`。
- 本机基准耗时（Python 3.11 / Windows 10 X64）：`--selftest` median **223.6 ms**（221.6/223.6/234.3）；`--benchmark` median **207.9 ms**（220.4/207.9/203.5）。
- 技能仓库自审：`local_audit.py --base . --out-dir <tmp> --json` → **PASS**（0 findings，files=70+）。
- `python -I scripts/eval_dd.py evals/fixtures/good_report.md`：8/8 PASS。
- `python -I scripts/workflow_review.py --selftest`：PASS；`python -I scripts/check_relock_deliverables.py --selftest`：PASS。
- 独立模型审计：本轮未调用第三方模型；等级 **L1 本地确定性审计（无第三方模型复核）**，未伪造 PASS。

## 5. 复核（审计降级阶梯）
- 本地通道：L1（`local_audit.py` + 既有确定性自审 + review packet）；真实双人交叉复核与抽样签核可升级 L2。
- 第三方模型通道仍为可选 L3（隔离调用、≥2 模型、原始输出留存、阈值校验）；缺失/限额/拒绝调用时记录 unavailable 并降级 L1/L2，不伪造。
- 版权/合规复核：`LA-05` 只做第三方版权提示线索；发布包仅含原创内容 + 最小公开元数据；`NOTICE`/`LICENSE` 保留；风险控制措施见 `README.md` §Copyright, compliance and risk controls。

## 6. 残余风险与未解决项
- 正则/规则检测存在漏报与误报；合成基准 100% 不代表真实世界零漏报，需要 L2/L3 或人工抽样。
- 本地审计不是法律意见；版权/许可争议仍需专业法务。
- 第三方模型审计未在本轮重跑；既有 v1.5.x 审计产物只读保留。
- 跨平台 hook 在 Windows 需 Git Bash/WSL 或手动执行同一 Python 命令；hook 默认不强制 `--strict`（可由 `LOCAL_AUDIT_STRICT=1` 开启）。
- 发布前需 `git status` 检查无本机路径/临时输出/缓存；干净 clone 回归与 GitHub Release 资产校验见发布日志。

## 7. 发布清单
- commit：`v1.6.0: add offline deterministic local audit, issue ledger and bilingual README`。
- tag：`v1.6.0`；GitHub Release 资产：`github-oss-dd-v1.6.0.zip` + `.sha256`。
- 安装副本同步：`~/.agents/skills/github-oss-dd`；干净 clone tag `v1.6.0` 复测 `evals 77/77` 与 `local_audit --selftest/--benchmark`。
- GitHub description/topics 更新（本地审计/local audit/offline audit/no-third-party model/版权合规关键词）。
