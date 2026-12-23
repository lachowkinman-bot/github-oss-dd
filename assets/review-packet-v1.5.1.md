# Review Packet — github-oss-dd v1.5.1（实际填写交付物）

- 交付/技能版本：v1.5.1（patch：补实际 review packet、workflow_review 实际校验、阶段级复盘/成功率/benchmark 证据）
- 快照：`S20261222122656` · 生成时间（UTC）：2026-12-23T11:30:00Z
- 交付结论等级：**L1 自审（确定性）·未达独立审计强度**（本次 patch 未调用第三方独立模型审计；置信度按阶梯降低，不伪造“第三方已审计”）

## 1. 证据索引

| 结论/产物 | 证据引用（文件/行/哈希/命令） | 可回查 |
|---|---|---|
| 基线 v1.4.0 | `assets/iteration-review-v3-baseline.md`（55/55、13.55s、66 触发词、token 基准） | 是 |
| v1.5.1 evals 69/69 PASS（新增 V-08/V-09） | `evals/cases.json` schema_version 1.6；`evals/run_evals.py`；`workflow_v2/skill_v1.5.1_evals.txt` | 是 |
| v1.5.0 实际 packet（补填交付物） | `assets/review-packet-v1.5.0.md`（八项齐备，对应 v1.5.0 交付事实） | 是 |
| workflow_review 校验实际 packet | `scripts/workflow_review.py` W06 检查 `assets/review-packet-v1.5.0.md` 与 `v1.5.1.md` 八项且无模板占位符；W01–W07 PASS | 是 |
| 工作流阶段级复盘（单仓八阶段 + 组合/全盘） | `assets/iteration-review-v3-report.md` §1.1（成功/失败/人工介入/重试/降级/耗时/token/证据） | 是 |
| 成功率/升级前后对比 | 报告 §10：evals 100%（55/55 → 67/67 → 69/69）；样例阶段 5/5 PASS；安装 smoke 通过 | 是 |
| benchmark 实测（3 次运行，min/median） | 报告 §10.1；`workflow_v2/skill_v1.5.1_benchmarks.json`；`references/script-manifests.md` | 是 |
| 发布证据 | `assets/release-notes-v1.5.1.md`；Release v1.5.1 与源码包 `.sha256` 资产；tag `v1.5.1` | 是 |

## 2. 复现命令

```bash
git clone --branch v1.5.1 https://github.com/lachowkinman-bot/github-oss-dd.git
cd github-oss-dd
python -I scripts/probe.py --json
python -I scripts/eval_dd.py evals/fixtures/good_report.md
python -I evals/run_evals.py
python -I scripts/workflow_review.py
python -I scripts/check_relock_deliverables.py --selftest
python -I scripts/run_model_audit.py --selftest
python -I scripts/build_compact_audit_packs.py --selftest
python -I scripts/record_final_model_audits.py --selftest
```

## 3. 环境锁

- OS/架构/Shell：Windows 10.0.26300 / X64 / PowerShell 7.7.0；裸机；非首次运行
- Python：3.11.0rc2（stdlib-only）；gh：2.97.0（keyring，lachowkinman-bot，https）；git：2.56.0.windows.2；opencode：1.19.6（可选）；7z：可用；browser-use：缺失（可选降级）
- 网络档位：完整；proxy 未设置；`probe.py --force --json`：`blocking=[]`，`bin:opencode(opt)=true`
- 依赖/工具：全部脚本仅 Python stdlib；模型审计为可选能力，缺失时按审计阶梯降级自审

## 4. 自动检查结果

| 门禁 | 命令 | 退出码 | 结果 | 证据 |
|---|---|---:|---|---|
| eval_dd | `python -I scripts/eval_dd.py evals/fixtures/good_report.md` | 0 | `eval: 8/8` | 本机实测 |
| run_evals | `python -I evals/run_evals.py` | 0 | `EVALS: 69/69 PASS` | `workflow_v2/skill_v1.5.1_evals.txt` |
| workflow_review | `python -I scripts/workflow_review.py` | 0 | `WORKFLOW_REVIEW: PASS (7/7)` | 本机实测（W06 含实际 packet） |
| check_relock | `python -I scripts/check_relock_deliverables.py --selftest` | 0 | `SELFTEST: PASS (2/2 pass)` | 本机实测；真实工作区 `--base` 11/11 |
| probe | `python -I scripts/probe.py --json` | 0 | blocking=[]；opencode 探测 true | 本机实测 |
| 脚本 selftest | `run_model_audit` / `build_compact_audit_packs` / `record_final_model_audits` | 0 | 3/3、PASS、4/4 | 报告 §10.1 |
| 干净 clone/安装 smoke | clone tag v1.5.1 + 安装副本 | 0 | evals 69/69、eval_dd 8/8、workflow_review 7/7、check_relock selftest PASS | v1.5.1 发布验证 |

## 5. 交叉评审记录

- 本次交付采用 **L1 自审（确定性）**：未聘请/未调用第三方独立模型审计本次文档、packet 与工具 patch；不伪造第三方 PASS。
- 替代交叉复核：evals 全部自动回归（69 用例，含 V-08 实际 packet 校验、V-09 报告证据校验）、干净 clone 与安装副本双环境 smoke test、golden fixture pika 回归、样例脚本实测 benchmark。
- 工作区 v1.4.0 全量交付的历史双模型审计（SubQ + Nemotron）不混用于本 patch。
- 独立复核人：未安排第二人（L1）；已知风险见 §7。

## 6. 抽样人工复核点

| 样本 | 种子/方法 | reviewer | reviewed_at | 结论 | 备注 |
|---|---|---|---|---|---|
| `data-test/pika-monitor__pika` 夹具 | 固定夹具，evals Q 系列实跑 5 个阶段脚本 | 自动检查（非人工） | 2026-12-23 | PASS（Q 系列全 PASS） | 自动检查不等于人工签核 |
| 报告/审计报文抽样（v1.5.0/v1.5.1 packet 八项字段） | V-08 自动核验 + 人工填写 | 本次评审补填（文档编辑） | 2026-12-23 | 八项齐备、无占位符 | 人工逐仓签核 pending（未冒充） |

## 7. 已知风险

1. **无第三方独立模型审计**（本增量及 patch）：等级 L1，已降置信度；需 L3 时使用 `run_model_audit.py` 与 ≥2 个实际可用模型独立复核；模型限额/不可用须如实记录 unavailable。
2. **线上请求统计未测**：命中率/误报率/漏报率无线上标注样本，当前仅为 evals 评测口径与工作区历史样本；已标 `NOT_MEASURED`。
3. **旧脚本缺单独 benchmark**：核心 7 脚本已实测 3 次（报告 §10.1），旧脚本仍标 `NOT_MEASURED(随 evals Q 系列)`；不编造。
4. **跨平台**：macOS/Linux 未实测；仅 Windows 10 本机版实测，需按 §2 在目标平台 smoke。
5. **人工抽样 pending**：自动化不能替代人工真实签核；不冒充签名/时间。
6. **工作区历史路径**：只读记录不改写；技能源码全库扫描 0 主机绑定残留。

## 8. 修订记录

| 问题 | 变更 | before/after | 版本/tag |
|---|---|---|---|
| v1.5.0 缺实际 review packet 交付物 | 新增 `assets/review-packet-v1.5.0.md`、`v1.5.1.md`；`workflow_review.py` W06 与实际 packet 检查；新增 V-08 | 仅模板 → 实际 packet 二份 + 自动校验 | v1.5.1 |
| 工作流复盘未逐项覆盖单仓八阶段/组合全盘 | 报告 §1.1 补齐成功/失败/人工/重试/降级/耗时/token/证据；样例阶段实测 5 脚本耗时 | 缺阶段级 → 逐项表 + 实测 | v1.5.1 |
| 缺成功率前后对比 | 报告 §10 增加成功率行（evals 55/55=100% → 67/67=100% → 69/69=100%；样例阶段 5/5 PASS） | 无成功率 → 明确口径与数值 | v1.5.1 |
| audit 脚本 benchmark 无计时证据 | 三脚本 selftest 与核心脚本 3 次实测写报告 §10.1 与 manifest（run_model_audit 58.2ms / build_compact 75.0ms / record 60.1ms median（最终 3 次实测）） | “<1s 本机实测” → 实测 min/median/三次值 | v1.5.1 |
| 上一版 v1.5.0 发布记录 | v1.5.0 commit `5c43c8d` 保留；v1.5.1 仅补证据/校验，不改判定阈值与单仓八阶段语义 | 向后兼容，旧版只读保留 | v1.5.0 → v1.5.1 |
