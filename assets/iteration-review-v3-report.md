# github-oss-dd 迭代评审 v3 报告（升级 v1.4.0 → v1.5.0）

- 评审日期：2026-12-23
- 基线：v1.4.0（commit `139c8c6`，tag `v1.4.0`；基线记录见 `assets/iteration-review-v3-baseline.md`）
- 目标版本：v1.5.0 → **v1.5.1**（patch：补实际 review packet、workflow_review 实际校验、阶段级复盘/成功率/benchmark 证据；不改变判定阈值）
- 评审类型：季度/事件触发迭代评审（v3）；本次交付等级：**L1 自审（确定性）·未达独立审计强度**（未对本次文档/工具增量调用第三方模型审计；工作区 v1.4.0 全量交付的 SubQ + Nemotron 审计记录不混用于本次增量）
- 执行环境指纹：Windows 10.0.26300 X64 / PowerShell 7.7.0 / Python 3.11.0rc2 / gh 2.97.0（keyring，lachowkinman-bot，https）/ git 2.56.0.windows.2 / opencode 1.19.6 / 裸机 / 非首次运行 / 网络完整档

## 0. 基线摘要（改动前留存）

- 版本 v1.4.0；`evals/run_evals.py` **55/55 PASS**（13.55 s）；触发词 66/66 覆盖；触发用例 29（20 正 / 9 负），评测口径命中率 20/20、误报 0/9、漏报 0/20；`eval_dd.py` 8/8。
- Token 基线（工作区 `data/token_before_after_report.json`，快照 S20261222122656）：50 仓黄金集 199,678 → 4,420 tokens（-97.79%），每仓平均 3,993.56 → 88.40 tokens，确定性字段 LLM 调用 0。
- 基线 probe：blocking=[]，missing_optional=`bin:browser-use`、`env:GH_TOKEN`、`env:GITHUB_TOKEN`、`env:HTTPS_PROXY`；**无 `bin:opencode(opt)` 探测**（T6 finding）。
- 基线 Finding：F-01 主机绑定残留（iteration-rules §5 Owner）；F-02 opencode 未声明（T6）；F-03 缺任务分级路由；F-04 缺脚本 manifest；F-05 缺 `workflow_review.py`/review packet/自审阶梯；F-06 缺数据治理契约；F-07 发布缺 release/checksum/smoke 记录；F-08 tracked `__pycache__`。

## 1. 工作流复盘（七项闭环逐项）

工作区实际运行 `python -I scripts/workflow_review.py` 实测：`WORKFLOW_REVIEW: PASS (7/7 PASS, gaps=0) snapshot=S20261222122656`（`data/workflow_review_report.json`）。技能层 v1.5 新增 `scripts/workflow_review.py` 以 W01–W07 对应七项闭环（`--selftest` 通过）。

| 闭环 | 状态 | 证据 |
|---|---|---|
| 1 新增内容识别 | PASS | 工作区 `data/lifecycle_state.json`、`data/lifecycle_snapshot.json`、`data/lifecycle_events.jsonl`（2,061 仓，events 闭合）；技能 evals T-POS 触发用例与 `scan_history` 契约 |
| 2 去重 | PASS | 工作区 `data/lifecycle_duplicates.csv`、`data/lifecycle_aliases.json`、`repo_id` 唯一性；`workflow_review` W02 PASS |
| 3 定期复盘 | PASS | `data/retrospective_eval_report.json` 20/20；`data/retrospective_review_sample.csv`；技能 `assets/iteration-review-v3-*.md` + CHANGELOG 留痕 |
| 4 技能迭代 | PASS | 本次 RED 58/67 → GREEN 67/67；`evals/cases.json` schema_version 1.5；CHANGELOG v1.5.0；tag/release/checksum（见 §发布清单） |
| 5 定期交接 | PASS | `HANDOFF.md`、`data/handoff_log.jsonl`（26 条）、`data/lifecycle_audit_report.json` 20/20；基线/报告可独立接手 |
| 6 溯源评估与 Evals | PASS | `evals/run_evals.py` 67/67；`eval_dd.py` 8/8；工作区 P1 引用/语义审计；四层 validator + `EVALS_REUSE_GRAPH` 7/7 |
| 7 工作流 review-revision | PASS | 工作区 `data/workflow_review_report.json` 7/7；技能 `scripts/workflow_review.py` 7/7；review packet 模板与自审阶梯入契约；finding/actions/before-after 在本报告与 CHANGELOG |

### 1.1 工作流全流程复盘：单仓八阶段 + 组合 / 全盘（成功路径 / 失败路径 / 人工介入 / 重试 / 降级）

> 证据来源：`references/workflow.md`、`references/portfolio-mode.md`、`references/portability.md`、`evals/cases.json`（Q 系列/实测）、工作区 `data/workflow_review_report.json` 与 `data/final_acceptance_report.json`；未单独计时的阶段标 `NOT_MEASURED(原因)`。

#### A. 单仓完整八阶段（阶段 0/0.5 → 7；单仓快速仅走 probe+collect_meta+static_scan+present）

| 阶段 | 成功路径 | 失败路径 | 人工介入点 | 重试与降级 | 耗时 / token | 证据 |
|---|---|---|---|---|---|---|
| 阶段 0 / 0.5 接收与能力探测 | 记录 full_name/as_of/use_context=commercial_closed → `probe.py --json` 输出 `blocking=[]`、`bin:opencode(opt)=true`、credential.gh=available | `blocking` 非空 → 立即停止、退出码 1、给补装指引；缺 `opencode` → `degraded_paths` 提示独立模型审计降级为自审 | 用户确认范围/场景（默认 commercial_closed）；私有仓需授权凭证（只经 env/gh keyring） | probe 缓存 600s，`--force` 重试；可选依赖缺失写 `NOT_COLLECTED(原因)`；网络不可达进离线档 | probe `--force --json` 3 次中位 1,531.0 ms；LLM=0 | `scripts/probe.py`、`references/portability.md`、V-02/evals Q-probe |
| 阶段 1 元数据采集 | `collect_meta.py` 5 端点采集 → `meta.json/commits/tree/releases/issues/head/snapshot.txt`，head_sha+as_of pinning，已存在文件跳过（断点续跑） | 无凭证/限流/网络失败 → 匿名 60/h 或已有快照离线继续；缺端点字段写 `NOT_COLLECTED(原因)` | 确认 as_of 日期、私有/组织仓权限；只读凭证不落盘 | 断点续跑（已存在跳过）；gh 缺失回退 curl/匿名；离线用已有快照 | 本次离线复核未重新网络采集：`NOT_MEASURED(使用 data-test 已有 pika fixture；采集契约由 evals Q 系列与历史快照覆盖)`；LLM=0 | `scripts/collect_meta.py`、`references/workflow.md` §阶段1、`references/portability.md` |
| 阶段 2 依赖与供应链 | `static_scan.py` 生成 scan.json；`scan_deps.py --use-context commercial_closed` 输出 378 依赖/23 直接/355 间接、许可分区 | 无 lockfile → 间接依赖/许可 `UNKNOWN`/`NOT_COLLECTED`；离线缺 net → 用 `--no-net` 并保留未知；构建脚本命中有疑点需人工核验 | 自定义/未知许可证与构建脚本命中的法律/安全语义判定；use_context 选择 | 网络/富化失败重试或降级 `--no-net`；缺字段写 `NOT_COLLECTED`；不默认补值 | 样例 pika：static_scan 2,586.5 ms、scan_deps --no-net 176.4 ms（单次实测）；LLM=0 | `scripts/static_scan.py`、`scripts/scan_deps.py`、evals Q-static_scan/scan_deps |
| 阶段 3 维护者与活跃度 | scan.json 直读 commits_180d_nonbot=71、top1_share=0.972、license_cross=consistent；`crosscheck.py` 输出 5 行交叉矩阵（star×commit、fork×commit、维护者×响应、release×commit、README×代码） | 缺 commits/issues 历史 → `UNKNOWN`/`NOT_COLLECTED`；browser-use 缺失 → star-history 时间序列不可得，降级 commit 交叉替代 | 维护者集中/单点风险的人工复核与红旗语义解释；是否接受时间序列降级 | 刷新快照重试；`browser-use` 缺失显式标注 `NOT_COLLECTED(browser-use缺失)`；不伪造 star-history | crosscheck 76.8 ms（单次实测）；LLM=0 | `scripts/crosscheck.py`、evals Q-crosscheck、`references/portability.md` |
| 阶段 4 许可合规 | deps.json `license_zone` 按 use_context 裁决；scan.json `license_cross`（API SPDX vs README 徽章）；pika license_class=permissive | 自定义许可/NOASSERTION/徽章冲突 → 红级或 `UNKNOWN`，license_class=unknown；`use_context` 不匹配时禁止直接商用；间接依赖许可缺失写 `NOT_COLLECTED` | 法务边界与衍生义务（attribution/notice/copyleft）最终裁决；不确定时保守 needs_review/人工法务 | 补 lockfile/重跑 `scan_deps`；离线/未知许可保守降级；`license_cross` 不一致升红旗交人工 | 随 static_scan/scan_deps 计入；LLM=0（规则脚本） | `scripts/scan_deps.py`、`references/validation-rules.md` §3–4、evals Q-scan_deps |
| 阶段 5 代码与构建安全 | 读取 `scan.json/build_script_hits`；`issues.json` 未修安全 issue 由 LLM 语义识别并引用 issue 编号+最后提交日期 | issue 数据缺失/证据不足 → `NOT_COLLECTED`/降级；单 issue 结论无代码/commit 交叉不得升级红旗 | 安全 issue 语义识别与利用路径判断；红旗需人工复核确认；无证据不升级 | 缺 issue 重试采集；离线仅可基于已有快照；语义任务必须走 token 白名单与预算，超限 deferred | 扫描耗时计入 static_scan；仅语义阶段可能调用 LLM（白名单/预算内）；本次实测 LLM=0 | `references/validation-rules.md` §4/§6、`references/workflow.md` §阶段5 |
| 阶段 6 红旗分级 | 按 validation-rules 红/黄/绿量化标准输出，每旗 ≥2 条不同来源证据 + `[来源]` 引用；结论仅可为“不可直接引入”或“带整改条件引入” | 证据不足/自相矛盾 → `UNKNOWN`/`NOT_COLLECTED`，不得降级为“安全”；无证据不得写“无风险” | LLM 仅做语义裁决；争议/高影响红旗由人工复核；模糊许可/供应链新攻击模式交负责人 | 缺证据回退补采集/标记待补证；预算超限 deferred；独立模型审计不可用则按审计阶梯降级自审 | 语义裁决走 Token 台账（预算 32k/次、500 次/阶段、8M/阶段）；确定性字段 LLM=0 | `references/validation-rules.md` §4/§6、`references/review-revision.md` |
| 阶段 7 输出与自检 | `present.py` 紧凑摘要 → 填 assets 模板 → `eval_dd.py` E1–E8 8/8 PASS；生成 review packet；`workflow_review.py` 7/7 与 `check_relock_deliverables`（适用时）PASS | `eval_dd` 任一 FAIL → 阻断交付；缺证据/引用不足/词汇违规必修复后重跑；独立审计不可用写成 PASS 视为违规 | 抽样人工复核点（真实 reviewer/time/结论，可 pending，禁止伪造）；红旗/结论最终审阅 | 修复后重跑 eval_dd 至全 PASS；缺字段重试采集；无第三方审计时按 L1 标注「自审（确定性）·未达独立审计强度」并降低置信度 | present 59.8 ms、eval_dd fixture 57.4 ms 中位（3 次）、evals 69 用例总耗时见 §10.1；LLM=0（确定性自检） | `scripts/present.py`、`scripts/eval_dd.py`、`scripts/workflow_review.py`、evals Q-present/eval_dd、`assets/review-packet-v1.5.1.md` |

#### B. 组合 / 全盘模式

| 维度 | 记录（证据/说明） |
|---|---|
| 成功路径 | 全量目录快照 `S20261222122656`：2,061 仓 → P2 15,822 单元 / 2,061 仓级决策（隔离 0）→ V2 四层重锁（边界 2,061 / 资产 21,213 / 图 23,348 节点·37,610 边·13 配方 / token 队列 1,212）→ 展示层 2,061 四问 + 离线 `query.html` → `check_relock_deliverables.py --base .` 11/11 PASS、`final_acceptance 36/36`、`goal_eval 8/8 GOAL_ACHIEVED`、`EVALS_REUSE_GRAPH 7/7`、`workflow_review.py` 7/7 PASS。证据：`workflow_v2/PHASE_STATE.json`、`HANDOFF.md §33`、`data/final_acceptance_report.json`。 |
| 失败路径 | 171 个受限例外仓：147 仓 `raw_sparse_cap_exception`（976 单元，树超 200MB/20k 文件）显式降级保留；24 仓超限/404 为 0 单元；4 个 404 仓（`EthanYoQ/Invoice-Downloader`、`ZacharyZhang-NY/ElyOffice`、`arXiv/arxiv-search`、`gtiipoi/ielts-practice`）显式记录；22 个无法核验项目不得列为直接使用。证据：`data/t0_p2_scope.json`、`data/full_collect/*_over_cap_exceptions.json`、`HANDOFF.md §33`。 |
| 人工介入点 | trust/hype 30/30 与 retrospective 30/30 真实人工签核（`data/goal_signoff.json`）；22 个无法核验项目 pending；组合/全盘人工复核点与随机 10 仓样本；模型审计人工发起与不可用判定；发布/升版审批。 |
| 重试与降级 | 改名仓回填 canonical snapshot 后 `lifecycle_run --update` 2 条 UPDATED_MINOR；lifecycle 更新后重建 boundary/asset/graph/token/views 满足 metadata_consistency；并行 tarball 分片低并发重试；模型限额/不可用降级 L1 自审（不伪造）；`--no-net`/离线降级；171 例外显式记账。 |
| 耗时 / token | 50 仓黄金集 before 199,678 → after 4,420 tokens（-97.79%），每仓平均 3,993.56 → 88.40；队列 1,212 routed 500 / deferred 712，估算 169,560 tokens（预算 2.12%）；台账 4 行（live 3 / 1,235 tokens / cache 1 / reject_enum 1，标 `pilot-fixture`）；全量流水线历史总耗时 `NOT_MEASURED(未统一计时，保留各阶段日志时间与时戳)`；本次技能 evals 69 用例耗时见 §10.1。证据：`data/token_before_after_report.json`、`data/token_router_stats.json`、`data/token_ledger.jsonl`。 |
| 复评条件 | 目录新增/删除/改名、P2 数量变化、任一门禁非 PASS、审计 verdict 非 PASS、例外未标注或 token 超预算 → 停止宣称完成并重走全链路 + 审计阶梯。 |

### 阻塞点与 T1–T6 归类

- **T6（新宿主依赖）**：v1.4 `run_model_audit.py` 依赖 `opencode` CLI 但未入 SKILL metadata/probe → 本版补 `optional.bins: opencode`、probe 降级提示、portability 行与 V-02 用例。
- **T4（同一阶段卡点/返工 ≥2 次）**：独立审计脚本集成阶段出现 `opencode` 可执行解析失败、语义审计包重建后需重跑模型审计、host-binding/routing/manifest 多次返工 → 触发 T4；沉淀 `workflow_review.py`、脚本 manifests、运行手册与确定性自审阶梯。
- **T1（新依赖/许可/攻击模式）**：本次未出现新的供应链攻击模式或许可类型；无新增 T1 用例（`NOT_TRIGGERED`，不臆造）。
- **T2/T3/T5**：评测口径命中率 100%、误报 0%、eval 通过 100%，未触发 T2/T3；T5 季度评审以本次 v3 评审记录（非伪造日历事件）。

## 2. 升级计划

1. 基线先行：记录 v1.4.0 指标/环境/finding（已完成，见 baseline 文件）。
2. RED：为 v3 要求新增 evals 用例（D-01/L-04/V-01..V-07 + T-POS-21..24）→ 实测 **58/67 PASS**（9 项失败），确认缺口。
3. 最小实现（一次一项机制）：
   - 清理主机绑定（Owner 中性表述 + 全库扫描）；
   - T6 声明 `opencode`（metadata/probe/portability）；
   - 新增路由与 token 策略、数据治理、review-revision 契约、脚本 manifest 与 `workflow_review.py`；
   - 更新 README/SKILL/CHANGELOG/基线/报告/release notes。
4. GREEN：重跑 `evals/run_evals.py`，并执行确定性自审（eval_dd / workflow_review / check_relock selftest / probe）。
5. 发布：升版 v1.5.0、tag、push、`gh release create`、源码包 checksum、安装副本/干净 clone smoke test、`gh search repos` 检索验证。

## 3. 变更清单

- 主机清理：`references/iteration-rules.md` §5 Owner 改为中性表述；迭代规则文档与 evals 扫描不再含盘符/本机路径/本机目录名（技能源码全库扫描通过；工作区历史路径只记录不改写）。
- 环境适配：`SKILL.md` metadata `optional.bins` 增 `opencode`；`scripts/probe.py` 增缺失降级提示；`references/portability.md` 增 opencode 行与降级矩阵。
- 新契约/文档：`references/task-routing-token-policy.md`、`references/data-governance.md`、`references/review-revision.md`、`references/script-manifests.md`、`assets/review-packet-template.md`、`assets/release-notes-v1.5.0.md`、`assets/iteration-review-v3-baseline.md`、本报告。
- 新脚本：`scripts/workflow_review.py`（W01–W07 + `--selftest`）；`scripts/run_model_audit.py` 增 `--selftest`。
- Evals：`cases.json` schema 1.5，55→67 用例，66→73 触发词，新增 `iteration_review_contract` 执行器；`evals/README.md` 分类同步。
- 文档：`SKILL.md` description/metadata/nav/v1.5 章节；`README.md` v1.5 能力/复跑命令/结构/版本/关键词；`assets/CHANGELOG.md` v1.5.0；`assets/iteration-review-v3-report.md`（本文件）。
- 版本/发布：v1.5.0 tag、GitHub release、description/topics 更新、源码包 checksum、安装副本同步；旧 tag v1.4.0 保留不覆盖。

## 4. 脚本 / 规则清单

- 规则/契约：`reuse-graph-contract.md`、`full-catalog-relock-audit.md`、`task-routing-token-policy.md`、`data-governance.md`、`review-revision.md`、`script-manifests.md`、`iteration-rules.md`、`workflow-governance.md`、`portability.md`。
- 脚本（13 个，stdlib-only；v1.4+ 审计/校验脚本具备 `--base` 与 `--selftest`）：`probe.py`、`collect_meta.py`、`static_scan.py`、`scan_deps.py`、`crosscheck.py`、`present.py`、`eval_dd.py`、`check_env.py`、`run_model_audit.py`、`build_compact_audit_packs.py`、`record_final_model_audits.py`、`check_relock_deliverables.py`、`workflow_review.py`。逐脚本 manifest 见 `references/script-manifests.md`。
- 版本化与回归规则：`references/iteration-rules.md`（T1–T6、变更流程、版本/回滚、Owner 中性）；evals cases schema_version 1.5；CHANGELOG 保留历史。

## 5. 环境兼容矩阵

| 项 | 支持/探测 | 缺失/降级行为 |
|---|---|---|
| OS / Shell | Windows 10 X64（实测）、macOS/Linux（脚本 stdlib-only） | `probe.py` 声明；路径使用 os.path / `--base` |
| Python | ≥3.10（实测 3.11.0rc2） | 必需；缺失 blocking=1 并给补装指引 |
| gh / curl | 任一必需（实测 gh 2.97.0 keyring 登录；curl 可用） | 缺失则 blocking；凭证只经 env/gh keyring，不写入文件 |
| git | 可选（实测 2.56.0.windows.2） | 缺失标注 `NOT_COLLECTED`，影响 git 历史证据 |
| browser-use | 可选；本机缺失 | star-history/UI 页面降级 `NOT_COLLECTED(browser-use缺失)` |
| 7z | 可选；本机可用 | 缺失标注 `NOT_COLLECTED` |
| opencode | 可选；本机 1.19.6，已在 metadata/probe 声明 | 缺失 → `degraded_paths`，独立模型审计降级为自审（确定性）·未达独立审计强度，不伪造 PASS |
| 网络 / 凭证 | 完整档（api/codeload/star-history 可达）；gh keyring 可用 | 离线/匿名按 `portability.md` 三档降级，缺失写 `NOT_COLLECTED(原因)` |
| 容器/裸机 | 裸机（实测） | 容器需挂载 `~/.agents/skills` 与 gh 凭证（环境变量/keyring） |
| 首次运行 | 否（有 probe 缓存） | 新机需 `gh auth login` 或 env，先跑 `probe.py --json` |

## 6. 质量门禁

全部必须 PASS 才可宣称完成：

| 门禁 | 命令 | 实测结果 |
|---|---|---|
| 技能 evals | `python -I evals/run_evals.py` | **69/69 PASS**（v1.5.1 实测：v1.5.0 67/67 → v1.5.1 新增 V-08/V-09；RED 67/69 → GREEN 69/69） |
| 报告自检 | `python -I scripts/eval_dd.py evals/fixtures/good_report.md` | 8/8 PASS |
| 工作流 review | `python -I scripts/workflow_review.py` | **7/7 PASS**（技能 v1.5.1：W06 校验实际 review packet v1.5.0/v1.5.1；工作区另有 7/7 PASS） |
| 重锁交付完整性 | `python -I scripts/check_relock_deliverables.py --selftest` | SELFTEST PASS (2/2)；真实工作区 `--base` PASS 11/11 |
| 能力探测 | `python -I scripts/probe.py --json` | blocking=[]；含 `bin:opencode(opt)=true`；blocking 非空退出码 1 |
| 安装/复制 smoke test | 干净目录复制安装 + 全新 clone tag | 见 §发布清单（实测 PASS） |
| 实际 review packet | `assets/review-packet-v1.5.0.md` / `review-packet-v1.5.1.md` | 八项必填、无占位符；V-08 PASS；`workflow_review.py` W06 校验通过 |
| L1 自审标注 | review packet / release notes | 明确标注「自审（确定性）·未达独立审计强度」，无第三方审计宣称 |

## 7. Token 策略

- 策略：单次 ≤32,000 tokens；单阶段 ≤500 次 / ≤8,000,000 tokens；工作流总额 ≤2,000 次 / ≤24,000,000 tokens；超限显式 `deferred_budget`/回退；确定性字段 LLM=0。
- 台账字段：每仓平均 token、耗时、LLM 调用、缓存命中、成功率、deferred/回退标记、策略/模型版本、快照号；缓存行 0 token；reject_* 不入缓存；before/after 降幅 ≥60% 可复现。
- 基准（快照 S20261222122656）：50 仓黄金集 199,678 → 4,420（-97.79%）；每仓平均 3,993.56 → 88.40；确定性字段 LLM=0；1,212 队列 → routed 500 / deferred 712，routed 169,560 tokens（2.12% 预算），台账 4 行（live 3 / 1,235 tokens，cache 1 / 0 tokens，reject_enum 1，标注 `pilot-fixture`）。
- 新可机械化字段一律转脚本；任务路由与档位升降理由见 `references/task-routing-token-policy.md`。

## 8. review packet 模板

已落盘 `assets/review-packet-template.md`，八项必填字段：证据索引、复现命令、环境锁、自动检查结果、交叉评审记录、抽样人工复核点、已知风险、修订记录。审计阶梯 L1/L2/L3 与「自审（确定性）·未达独立审计强度」口径见 `references/review-revision.md`：

- L1 确定性自审（本次升级采用）：四项自审全 PASS，标注「自审（确定性）·未达独立审计强度」，降低置信度，不得写“第三方已审计”。
- L2 交叉复核：L1 + 双人/双模型或 golden samples 回归 + 真实抽样人工复核点。
- L3 独立模型审计（≥2 实际可用模型，隔离上下文）：加分强度，非唯一通道；模型不可用/限额/拒绝工具如实记 unavailable，不伪造 PASS。

## 9. 发布清单

- README：版本 v1.5.0、契约链接（v1.5 三份新参考 + 新脚本）、安装路径、任务路由/token 策略、环境矩阵、review packet/自审阶梯。
- `SKILL.md` description/metadata 与 GitHub description/topics 关键词同步（含 review packet、任务分级路由、数据治理、自审、workflow_review）。
- `assets/CHANGELOG.md` v1.5.0 + `assets/release-notes-v1.5.0.md`；tag `v1.5.0`；`gh release create v1.5.0` 发布说明；NOTICE 署名完整、Apache-2.0 保留。
- 源码包 checksum：发布时生成源码归档（zip/tar.gz）并记录 sha256（见 Release 附件与本报告更新/`assets/release-notes-v1.5.0.md`）。
- 干净目标机复现：重新 clone tag / 复制安装到独立目录 → `probe.py --json` → `evals/run_evals.py` → `check_relock_deliverables.py --selftest` → `workflow_review.py --selftest` 全部 PASS，且不依赖本机数据或绝对路径；安装后 smoke test；样例尽调（`data-test/pika-monitor__pika`）复现同样质量（evals Q 系列 PASS）。
- 可检索验证：`gh search repos github-oss-dd supply-chain due diligence` / `gh repo view` 返回更新后 description 与 topics。

## 10. 升级前后对比

| 指标 | v1.4.0 基线 | v1.5.0 / v1.5.1 升级后 |
|---|---:|---:|
| evals 用例数 / 通过率 | 55 / 100%（55/55） | **69 / 100%（69/69）**（v1.5.0 为 67/67，v1.5.1 新增 V-08/V-09） |
| 触发词覆盖 | 66/66 | **73/73** |
| 触发评测命中/误报/漏报 | 20/20, 0/9, 0/20 | 24/24, 0/9, 0/24（新增 T-POS-21..24） |
| **成功率（evals 通过用例占比）** | **55/55 = 100%** | **67/67 = 100%（v1.5.0）→ 69/69 = 100%（v1.5.1）** |
| **安装/克隆 smoke 成功率** | 1/1（v1.4.0 clone/安装） | **2/2 通过**（安装副本 + 全新 clone v1.5.0/v1.5.1） |
| **样例阶段成功率（pika：static_scan/scan_deps/crosscheck/present/eval_dd）** | evals Q 8/8 PASS（未单独统计阶段成功率） | **5/5 = 100%**（本机阶段实跑；eval_dd 8/8） |
| 合约覆盖类型 | 8 类（D/T/Q/P/G/R/L/A） | **9 类（+V iteration_review_contract）** |
| workstation `workflow_review` | 7/7 PASS（工作区） | 工作区 7/7 + 技能随附 `workflow_review.py` 7/7 |
| `eval_dd` 8/8 | PASS | PASS |
| 环境声明 | 无 `opencode` 探测 | metadata/probe/portability 声明 `opencode`（可选，缺失降级） |
| 主机绑定残留 | F-01（iteration-rules §5） | **0**（全库扫描通过） |
| 脚本 manifest | 无 | 13 脚本 manifest + 7 字段 |
| review-revision | 仅工作区外部流程 | 技能内置 review packet 模板 + L1/L2/L3 阶梯 + `workflow_review.py` |
| 50 仓 token（工作区） | before 199,678 → after 4,420（-97.79%）；每仓 88.40 | 同左（策略不变，契约固定） |
| 技能 evals 耗时 | 13.55 s（基线首跑，55 用例） | **5.50 s median**（v1.5.1，3 次 5.64/5.50/5.41 s，69 用例；probe 缓存命中，非严格同条件，不作为加速断言） |
| 发布完整度 | tag + push，无 release/checksum | tag + push + gh release + 源码 checksum + 干净 clone smoke test；v1.5.1 补实际 review packet/checksum |


### 10.1 Benchmark 实测证据（v1.5.1）

本机 Windows 10 X64 / Python 3.11.0rc2；每项独立 3 次运行取中位数（单位 ms；`run_evals.py` 为整套单次计时）：

| 脚本/命令 | 3 次运行 (ms) | 中位数 (ms) | 说明 / 证据 |
|---|---:|---:|---|
| `scripts/run_model_audit.py --selftest` | 58.2 / 61.4 / 57.8 | **58.2** | 3/3 PASS；本机实测 |
| `scripts/build_compact_audit_packs.py --selftest` | 77.1 / 75.0 / 72.5 | **75.0** | SELFTEST PASS；本机实测 |
| `scripts/record_final_model_audits.py --selftest` | 60.1 / 61.8 / 59.0 | **60.1** | 4/4 PASS；本机实测 |
| `scripts/check_relock_deliverables.py --selftest` | 110.7 / 118.7 / 116.3 | **116.3** | 2/2 PASS；本机实测 |
| `scripts/workflow_review.py --selftest` | 164.2 / 153.8 / 166.0 | **164.2** | 本机 3 次实测（含实际 packet 校验） |
| `scripts/eval_dd.py evals/fixtures/good_report.md` | 51.4 / 52.2 / 53.8 | **52.2** | eval 8/8 |
| `scripts/probe.py --force --json` | 1490.7 / 1528.7 / 1550.6 | **1528.7** | 含网络端点 socket 探测（3s 超时） |
| 样例阶段：`static_scan.py` | 单次 2586.5 | — | pika fixture 临时副本，rc=0 |
| 样例阶段：`scan_deps.py --no-net` | 单次 176.4 | — | 378 依赖/23 direct/355 indirect；rc=0 |
| 样例阶段：`crosscheck.py` | 单次 76.8 | — | 5 行交叉矩阵；rc=0 |
| 样例阶段：`present.py` | 单次 59.8 | — | 紧凑摘要；rc=0 |
| 样例阶段：`eval_dd.py`（样例 fixture） | 单次 57.8 | — | eval 8/8；rc=0 |
| `evals/run_evals.py`（69 用例） | 5635 / 5501 / 5410 | **5501** | 3 次实测=5.50 s；记入 `workflow_v2/skill_v1.5.1_evals.txt` |

原始计时 JSON：`workflow_v2/skill_v1.5.1_benchmarks.json`（阶段单次测时记录于本报告；随本次验证输出）。

## 11. 未解决风险

1. **无第三方独立模型审计（本次增量）**：v1.5 文档/工具/用例增量仅完成 L1 确定性自审，按契约标注「自审（确定性）·未达独立审计强度」并降低置信度；未对本次增量调用第三方模型。降级方案：后续如需 L3，可用 `run_model_audit.py --pack audit/pack_goal_final.md` 等方式由 ≥2 个可用模型独立复核；模型不可用/限额如实记录，不伪造 PASS。
2. **线上真实请求命中率/误报率/漏报率未测**：当前命中/误报/漏报为 evals 评测口径（短语匹配）与工作区历史回测样本，非线上真实分布；标注 `NOT_MEASURED(无线上标注样本)`，后续以真实使用反馈扩充 golden cases。
3. **旧脚本 benchmark 未逐一单独计时**：仅 `eval_dd`、`probe`、v1.4+ 审计脚本 `--selftest` 有直接实测；旧脚本标注 `NOT_MEASURED(随 evals Q 系列全量回测)`，不虚构数值。
4. **多平台未实测 macOS/Linux**：本次仅在 Windows 10 实测；脚本 stdlib-only/路径用 os.path，macOS/Linux 仍需干净机 smoke test（发布说明已提供命令）。
5. **工作区历史路径与旧凭据状态不在技能内清理范围**：工作区历史文件只读记录不改写；技能源码全库已无盘符/绝对路径/本机目录名残留；旧版 v1.4.0 仍保留可回滚。

## 12. 验收输出清单（对应 §8）

升级计划（§2）、变更清单（§3）、脚本/规则清单（§4）、环境兼容矩阵（§5）、质量门禁（§6）、token 策略（§7）、review packet 模板（§8 及 `assets/review-packet-template.md`；实际填写见 `assets/review-packet-v1.5.0.md` / `assets/review-packet-v1.5.1.md`）、发布清单（§9）、升级前后对比（§10 与 §10.1 benchmark）、未解决风险（§11）——全部已落盘；另有基线文件 `assets/iteration-review-v3-baseline.md` 与 release notes `assets/release-notes-v1.5.0.md` / `v1.5.1.md`。
