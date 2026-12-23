# Review Packet — github-oss-dd v1.5.0（实际填写交付物）

- 交付/技能版本：v1.5.0（commit `5c43c8d`，annotated tag `v1.5.0`）
- 快照：`S20261222122656` · 生成时间（UTC）：2026-12-23T10:55:00Z
- 交付结论等级：**L1 自审（确定性）·未达独立审计强度**（本次文档/工具/用例增量未调用第三方独立模型审计；置信度按阶梯降低，不宣称“第三方已审计”）
- 本 packet 在 v1.5.1 补丁中按评审要求补填为实际交付物（见 `assets/review-packet-v1.5.1.md` 修订记录）；内容对应 v1.5.0 交付事实。

## 1. 证据索引

| 结论/产物 | 证据引用（文件/行/哈希/命令） | 可回查 |
|---|---|---|
| 基线 v1.4.0：55/55 evals、13.55s、66 触发词 | `assets/iteration-review-v3-baseline.md`；`workflow_v2/skill_v1.4_evals.txt` | 是 |
| v1.5.0 evals 67/67 PASS、73 触发词 | `evals/run_evals.py`；`workflow_v2/skill_v1.5_evals.txt` | 是 |
| 主机绑定 Owner 清理 | `references/iteration-rules.md` §5；`evals/run_evals.py` V-01 PASS；全库扫描 0 残留 | 是 |
| T6 opencode 环境声明 | `SKILL.md` metadata `optional.bins`；`scripts/probe.py`；`references/portability.md`；V-02 PASS | 是 |
| 任务分级路由与 token 策略 | `references/task-routing-token-policy.md`；V-03 PASS | 是 |
| 脚本 manifest / 13 个脚本 | `references/script-manifests.md`；V-04 PASS；AST_OK 13 | 是 |
| 数据治理契约 | `references/data-governance.md`；V-05 PASS | 是 |
| review-revision 自审阶梯 + `workflow_review.py` | `references/review-revision.md`；`assets/review-packet-template.md`；`scripts/workflow_review.py`；V-06 PASS | 是 |
| 验收报告/发布说明/基线 | `assets/iteration-review-v3-report.md`；`assets/release-notes-v1.5.0.md`；`assets/iteration-review-v3-baseline.md` | 是 |
| Release / 源码包 sha256 | `deliverables/skill-release/github-oss-dd-v1.5.0.zip`；sha256 `78e97960e0931ff2d319bee5c318ec336c4467be8ed987ca987569355adb4c66`；Release https://github.com/lachowkinman-bot/github-oss-dd/releases/tag/v1.5.0 | 是 |

## 2. 复现命令

```bash
# 环境准备（PowerShell / bash 均可；本机 Windows 10 + Python 3.11）
git clone --branch v1.5.0 https://github.com/lachowkinman-bot/github-oss-dd.git
cd github-oss-dd
python -I scripts/probe.py --json
python -I scripts/eval_dd.py evals/fixtures/good_report.md
python -I evals/run_evals.py
python -I scripts/workflow_review.py
python -I scripts/check_relock_deliverables.py --selftest
# 目标项目已具备 data/ deliverables/ audit/ 布局时（可选真实验收）
python -I scripts/check_relock_deliverables.py --base <项目根>
```

## 3. 环境锁

- OS/架构/Shell：Windows 10.0.26300 / X64 / PowerShell 7.7.0；容器/裸机：裸机；首次运行：否
- Python：3.11.0rc2（`python`，`-I` 隔离模式）；依赖：stdlib-only，无 pip 第三方依赖
- gh：2.97.0，`Logged in to github.com account lachowkinman-bot (keyring)`，protocol https；凭证只经 keyring/env，不落盘
- git：2.56.0.windows.2；7z：可用；browser-use：缺失（可选降级 `NOT_COLLECTED`）；opencode：1.19.6（可选，`bin:opencode(opt)=true`）
- 网络档位：完整（api.github.com / codeload.github.com / star-history.com 均可达）；无代理（HTTPS_PROXY 未设置）
- `probe.py --force --json` 摘要：`blocking=[]`；missing_optional=`bin:browser-use`、`env:GH_TOKEN`、`env:GITHUB_TOKEN`、`env:HTTPS_PROXY`；credential.gh=available；`bin:opencode(opt)=true`

## 4. 自动检查结果

| 门禁 | 命令 | 退出码 | 结果 | 报告/哈希 |
|---|---|---:|---|---|
| eval_dd | `python -I scripts/eval_dd.py evals/fixtures/good_report.md` | 0 | `eval: 8/8` | fixture `evals/fixtures/good_report.md` |
| run_evals | `python -I evals/run_evals.py` | 0 | `EVALS: 67/67 PASS`（v1.5.0） | `workflow_v2/skill_v1.5_evals.txt` |
| workflow_review | `python -I scripts/workflow_review.py` | 0 | `WORKFLOW_REVIEW: PASS (7/7)` | v1.5.0 时 W01–W07 全 PASS |
| check_relock | `python -I scripts/check_relock_deliverables.py --selftest` | 0 | `SELFTEST: PASS (2/2 pass)` | 真实工作区 `--base` 另为 11/11 PASS |
| probe | `python -I scripts/probe.py --json` | 0 | blocking=[]；opencode 可选已探测 | 本 packet §3 |
| 安装/克隆 smoke | 安装副本与全新 clone v1.5.0 | 0 | evals 67/67、eval_dd 8/8、workflow_review 7/7、check_relock selftest PASS | `workflow_v2/skill_v1.5_release.json` |

## 5. 交叉评审记录

- 独立模型审计：**无（本次增量与 v1.5.0 发布未进行第三方独立模型审计）**；不宣称“独立模型审计 PASS / 第三方已审计”。
- 按 `references/review-revision.md` 采用 **L1 自审（确定性）**：四项确定性自审 + probe 全通过，置信度中低。
- 工作区 v1.4.0 全量数据交付历史审计（SubQ Savant 1.4 + Nemotron 3.5 Lightning：FA 20/20+20/20、SV 7/8+7/8、resolution 49/50+50/50，overall PASS）**不混用于**本次技能文档/工具增量；其原始证据保留在工作区 `data/model_audits/final_v2/`。
- 交叉复核人：未安排第二人或第二模型交叉复核（L1）；该缺口写入 §7 已知风险。

## 6. 抽样人工复核点

| 样本 | 种子/方法 | reviewer | reviewed_at | 结论 | 备注 |
|---|---|---|---|---|---|
| `data-test/pika-monitor__pika`（样例尽调夹具） | 固定夹具，evals Q-系列实跑 probe/static_scan/crosscheck/scan_deps/present/eval_dd | 自动检查（非人工） | 2026-12-23 | PASS（Q 系列全 PASS） | 不代表人工签核 |
| 全量目录抽样 10 仓（工作区 `workflow_v2/phase5_random10_sample.csv`） | seed 20260118 可复算；工作历史样本 | 人工/模型签核见工作区记录 | 2026-12-23 | 仅历史引用 | 本次 v1.5.0 增量未重新人工抽样；人工逐条复核 **pending（未签核，不冒充）** |

## 7. 已知风险

1. 本次为 L1 确定性自审，**无第三方独立模型审计**；置信度已按契约降低，不得对外表述为“第三方已审计”。降级方案：需要 L3 时用 `scripts/run_model_audit.py` 由 ≥2 个实际可用模型读审计包复核，不可用/限额如实记录。
2. 线上真实请求命中率/误报率/漏报率 `NOT_MEASURED(无线上标注样本)`；当前为 evals 评测口径与工作区历史样本。
3. 旧脚本未逐一单独 benchmark；v1.4+ 审计脚本及部分核心脚本有实测，其余标注 `NOT_MEASURED(随 evals Q 系列回测)`；不虚构耗时。
4. macOS/Linux 未实测；脚本 stdlib-only、路径用 os.path，需在目标机按 §2 复跑 smoke。
5. 人工抽样复核 pending；自动化/定时任务不能替代真实人工签核。
6. 工作区历史文件中的本机路径只读保留不改写；技能源码已全库扫描 0 主机绑定残留。

## 8. 修订记录

| 问题 | 变更 | before/after | 版本/tag |
|---|---|---|---|
| 主机绑定残留（Owner 含盘符+本机目录） | Owner 改中性表述；全库扫描清理；新增 V-01 | 1 处残留 → 0 残留 | v1.5.0 / `5c43c8d` |
| opencode 可选依赖未声明（T6） | metadata/probe/portability 补声明 + 缺失降级；新增 V-02 | 未声明 → 已声明探测 | v1.5.0 |
| 缺任务路由/token 策略/数据治理/脚本 manifest | 新增参考契约 + V-03..05；evals 55→67 | 无 → 契约与用例齐备 | v1.5.0 |
| 缺无第三方审计 review-revision 层 | 新增 review-revision/模板/`workflow_review.py` + V-06；基线/报告/release notes | 仅外部流程 → 内置 L1/L2/L3 阶梯 | v1.5.0 |
| v1.5.0 缺实际 review packet、阶段级复盘/成功率/benchmark 证据 | v1.5.1 补实际 packet、workflow_review 校验、报告补齐、benchmark 实测 | 见 `assets/review-packet-v1.5.1.md` | v1.5.1 |
