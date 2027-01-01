# CHANGELOG — github-oss-dd
> 版本语义：v0.x 案例版 / v1.x 验证版 / v1.x.y 修补版。禁止无回测变更、禁止覆盖旧版。

## v1.8.1 — 2027-01-01（可安装性 + 双语 SOP + 检索元数据补丁）

**问题**：v1.8.0 已提供 Release zip，但解压目录名带版本号、无安装器与回滚校验；README 以功能清单为主，缺少从安装到复现报告、增量更新、排障与修 bug 的端到端 SOP；GitHub description/topics 未同步 v1.7/v1.8 关键词，仓库缺少可按领域检索的 labels。

**修改**：
- 新增 `install.py`（stdlib-only）：从 Release zip/clone 原子安装到 `~/.agents/skills/github-oss-dd`（可 `--target`），安装后运行 5 项离线 selftest；`--full` 追加 112 evals；校验失败恢复旧版本；支持 `--dry-run`/`--no-verify`。
- 新增 `SOP.md`（English）与 `SOP.zh-CN.md`（中文）：Release 源码包安装、验证、单仓复现、1.0→1.1 增量更新、双语叙事、profile/pilot 签核、故障排查表、TDD 修 bug 与发布清单。
- README 顶部新增中英双语一句话简述、Release/SOP 入口与安装器快速路径；同步检索关键词；`scripts/collect_selection.py --selftest` 移除网络依赖（12/12→13/13，输出“ref resolver fails closed offline”）。
- GitHub 仓库 description/topics 与 labels 同步 v1.7/v1.8 关键词（selection evidence、report card、versioned/incremental reports、zero-code guide、SOP、installer 等）；新增 issue templates 引导 `bug`/`enhancement`/`documentation` 标签。
- 发布 v1.8.1 patch；v1.8.0 tag/Release 保持不可变。

**验证**：evals 112/112 PASS；report_compile selftest 12/12；selection_scan selftest 16/16 与 benchmark 1.0/0.0；collect_selection selftest 13/13（离线）；local_audit 15/15 与 benchmark 1.0/0.0；eval_dd 8/8；workflow_review 7/7；从 v1.8.1 Release zip 在全新目录 `python install.py --full` 后 112/112 PASS（目标机安装复现证据）。

## v1.8.0 — 2027-01-01（报告卡 + 九章详细尽调报告 + 版本化增量报告）

**问题**：v1.7.0 只有证据内核与摘要，缺少可交付的报告卡、九章详报、零代码复现指南、关联项目/工具箱/可复用资产，以及按用户尽调轮次演进的不可变版本链与只重算受影响章节的增量机制。

**修改**：
- 新增 `scripts/report_compile.py`（stdlib-only、零网络、零 LLM、不执行目标代码）：`report.v1` 九章（S1–S9）、报告卡五块/最多 5 条优先信号、画像字段与哈希绑定签核、零代码复现指南（documented vs inferred_unverified、安全 flags、`pilot_verified` 门控）、关联项目/工具箱、七类可复用资产候选、多语言同版本、`--batch-root` 按 `repo_id` 归并、`--new-round`、`--review`、`--rebuild-state`、`--selftest`。
- 新增 `rules/report_rules.json`（活动性 180/365 天、卡片优先序、允许画像值、复现安全模式、inferred 命令、资产模式、工具类别）；`references/report-contract.md`。
- 版本：`v1.0 → v1.1 …` 数值排序；旧版不可变；幂等重跑不升版；`DIFF.md` 含 added/resolved/persisting，`resolved` 固定谨慎措辞；缺上一版原始快照 `diff_scope=summary_only`；事实/叙述双层哈希复用与失效矩阵；同版后补语言不改 `report.json` 不升版。
- 签核：`profile`/`pilot` 需匹配 `bound_hash`，非法/过期拒绝；签核/修订生成新版本，证据变化自动失效回 `pending`；`activity_fact` 自动 + override 保留 auto_label。
- evals schema 1.9：新增 17 用例（`T-POS-31..34`、`RP-01..RP-12`、`V-11`），总数 95→**112**，触发词 84→**88**；`workflow_review.py` 阈值/必需文件更新至 112/88 与 v1.8 产物。
- 文档/发布：双语 README、`SKILL.md`、`references/script-manifests.md`、`assets/iteration-review-v6-baseline.md`、`assets/iteration-review-v6-report.md`、`assets/review-packet-v1.8.0.md`、`assets/release-notes-v1.8.0.md`。

**验证**：evals **112/112 PASS**；`report_compile.py --selftest` **12/12 PASS**；v1.7 门禁不退化（evals 旧 95、selection_scan 16/16 与 benchmark、collect_selection 12/12、local_audit 15/15 与 benchmark、eval_dd 8/8、workflow_review 7/7、check_relock selftest）；L1 确定性自审，未伪造独立审计/真实试点/真人签核。

## v1.7.0 — 2027-01-01（五维尽调选型证据包：采集/离线分析/DD-* 规则/S1–S7 门禁）

**问题**：v1.6.0 缺少许可证附加条款/CLA/多源一致性、README 功能宣称与源码一致性、评估证据存在性（含负面证据）、生产就绪信号与适配性输入字段；不能把五维框架落成离线确定性证据。

**修改**：
- 新增 `scripts/collect_selection.py`（只读 GitHub；`--ref auto|tag|commit`；tarball 优先/白名单回退；manifest/sha256/截断原因；issues 排除 PR 分页；release 窗口；`--selftest` 12/12）。
- 新增 `scripts/selection_scan.py` + `scripts/selection_checks/*`（stdlib-only、零网络、零执行、零 LLM；`selection.v1` 五维模块、`evidence_index`、`findings`、`gaps`、`dd_summary`、`deterministic_sha256`；`--selftest` 16/16；`--benchmark` 合成夹具）。
- 新增 `rules/selection_rules.json` 与 `references/selection-evidence.md`；新增 10 条 `DD-*` 规则（最高 WARN）：`DD-LIC-001..004`、`DD-CLAIM-001`、`DD-EVAL-001..002`、`DD-PROD-001..002`、`DD-FIT-001`。
- `static_scan.py` 快照优先并记录 `network_used`；`present.py` 追加 SELECTION 摘要；`eval_dd.py --selection` 追加 S1–S7；`workflow_review.py` 阈值更新至 95/84 与 v1.7 产物。
- `evals` schema 1.8：77→95 用例（`T-POS-27..30`、`Q-S01..S12`、`S-01`、`V-10`），触发词 80→84；`local_audit.py --benchmark` 保持原基准，DD 夹具进入 `selection_scan.py --benchmark`。
- 文档/发布：双语 README、脚本 manifest、`assets/selection-pilot-review-template.md`、`assets/iteration-review-v5-baseline.md`、`assets/iteration-review-v5-report.md`、`assets/review-packet-v1.7.0.md`、`assets/release-notes-v1.7.0.md`。

**验证**：evals 95/95 PASS；collect_selection selftest 12/12；selection_scan selftest 16/16、benchmark precision/recall/F1=1.0000 FPR=0.0000 claim_f1=1.0000（合成）；local_audit selftest 15/15 与 benchmark 1.0000/0.0000 不退化；eval_dd 8/8；eval_dd --selection 15/15；workflow_review 7/7；check_relock selftest PASS；L1 确定性自审。

## v1.6.0 — 2026-12-24（本地确定性审计（无第三方模型）+ 问题经验沉淀 + 双语 README + 版权/风险控制）

**问题**：目标机没有第三方模型或模型限额/离线/隐私受限时，缺少统一的本地确定性审计通道（离线、脱敏、路径约束、合成基准校准、确定性摘要、hook）；真实增量尽调中识别的问题（快照重锁、计数基线漂移、P1 账本同步、机械层追加、未触发仓 P2 保留、候选覆盖、文件移动去重、签核快照、阶段报告依赖、Token 质量门、缺失模型降级、脱敏/注入、版权合规）未沉淀到技能；README 仅中文且缺少版权/合规风险控制说明。

**修改**：
- 新增 `scripts/local_audit.py`（stdlib-only，离线，`--base`/`--out-dir`/`--json`/`--strict`/`--expect-digest`/`--selftest`/`--benchmark`）：`LA-01` 路径/盘点、`LA-02` 密钥扫描（仅存 `match_sha256[:16]` 且 `redacted=true`）、`LA-03` 不可信指令扫描、`LA-04` 敏感文件名、`LA-05` 版权提示人工复核、`LA-06` 证据 schema、`LA-07` 确定性摘要、`LA-08` 抽样人工复核点（`pending`，不伪造签核）；输出 `local_audit_report.json` + `local_audit_review_packet.md`。
- 新增 `rules/local_audit_rules.json`（`local_audit_rules.v1`）、`hooks/pre-commit`、`hooks/README.md`（离线本地审计钩子，支持 `GITHUB_OSS_DD_HOME`/`core.hooksPath`/`LOCAL_AUDIT_STRICT`）。
- 新增 `references/local-audit-no-third-party.md`（本地数据安全 / 审计质量 / 信度 / 效度四目标，L1/L2/L3 降级阶梯，fail-closed 与版权边界）与 `references/dd-issue-ledger.md`（INC-01..INC-13 根因→处理→落点→回归用例）。
- `SKILL.md`：description 增加本地审计/无第三方模型/没有第三方模型/本地确定性审计/local audit/offline audit/no third-party model 触发词；导航与新章节；`references/review-revision.md` 纳入 L1 本地通道与 `local_audit.py`；`references/script-manifests.md` 登记新脚本与 v1.6 测试 runner。
- 双语 README：`README.md` 英文主页（顶部链接 `README.zh-CN.md`），`README.zh-CN.md` 中文版（链接 English），同步 v1.6 本地审计、经验台账、版权合规与版本记录；`LICENSE`/`NOTICE` 署名保留。
- 版权/风险控制：技能仓库仅含原创脚本/文档与最小公开元数据夹具，不打包第三方源码/README 全文/图片/字体；`.gitignore` 排除 `local_audit_out/`、`.local-audit/`、缓存；README 增加版权合规章节、权利人通知/下架替换渠道与不提供绕过 DRM 方法。
- `evals/cases.json` schema 1.7：69 → **77 用例**、73 → **80 触发词**（新增 `T-POS-25..26`、`X-01..X-06`，更新 `L-01..L-04`/`A-02` 双语 README 契约）；`evals/run_evals.py` 增加 `local_audit_contract` 真实执行 selftest/benchmark/构造夹具/脱敏/确定性/双语/发布证据。
- 新增 `assets/release-notes-v1.6.0.md`、`assets/review-packet-v1.6.0.md`、`assets/iteration-review-v4-baseline.md`、`assets/iteration-review-v4-report.md`。

**验证**：RED **65/77 PASS** → GREEN **77/77 PASS**（schema 1.7，80 触发词）；`local_audit.py --selftest` **15/15 PASS**；`--benchmark` `precision=1.0 recall=1.0 f1=1.0 accuracy=1.0 fpr=0.0`（12 正例 + 5 清洁文件，redaction/determinism/tamper 均 True）；技能仓库自审 PASS（0 findings）；`eval_dd.py` 8/8；`workflow_review.py` 7/7；`check_relock_deliverables.py --selftest` PASS；`probe.py --json` blocking=[]；实测中位耗时：selftest 223.6 ms、benchmark 207.9 ms。审计等级 **L1 本地确定性审计（无第三方模型复核）**，未伪造第三方 PASS。

**兼容性**：v1.5.1 → v1.6.0，向后兼容；旧 `v1.5.x` 文档与 review packet 只读保留。发布 tag `v1.6.0` + GitHub Release 资产 `github-oss-dd-v1.6.0.zip`（含 `.sha256`）。

## v1.5.1 — 2026-12-23（评审 v3 补丁：实际 review packet、阶段级复盘、成功率对比、benchmark 证据）

**问题**：v1.5.0 只有 review packet 模板与综合报告，缺实际填写的交付 packet，且 `workflow_review.py` 未校验实际 packet；工作流复盘未逐项记录单仓八阶段/组合全盘的成功路径、失败路径、人工介入、重试与降级；升级前后对比缺“成功率”；manifest 中 `run_model_audit` / `build_compact_audit_packs` / `record_final_model_audits` 的“<1s 本机实测”缺原始计时证据。

**修改**：
- 新增实际交付 packet：`assets/review-packet-v1.5.0.md`、`assets/review-packet-v1.5.1.md`（证据索引/复现命令/环境锁/自动检查结果/交叉评审记录/抽样人工复核点/已知风险/修订记录，八项完整且无模板占位符）；`scripts/workflow_review.py` W06 校验实际 packet、W07 同步 v1.5.1 留痕；`--selftest` fixture 同步。
- `assets/iteration-review-v3-report.md` §1.1 新增单仓八阶段（0/0.5→7）与组合/全盘逐项复盘表（成功路径/失败路径/人工介入/重试与降级/耗时与 token/证据）；§10 新增成功率对比（evals 55/55=100% → 67/67=100% → 69/69=100%；安装/clone smoke 2/2；样例阶段 5/5）；§10.1 新增本机 3 次 benchmark 实测与样例阶段耗时。
- `references/script-manifests.md` 将 benchmark 更新为实测 3 次中位数：`run_model_audit --selftest` 57.1ms、`build_compact_audit_packs --selftest` 76.1ms、`record_final_model_audits --selftest` 63.8ms、`check_relock --selftest` 125.6ms、`eval_dd` 57.4ms、`probe --force` 1531.0ms、`workflow_review --selftest` 见报告；原始 JSON `workflow_v2/skill_v1.5.1_benchmarks.json`。
- `evals/cases.json` schema_version 1.6：新增 V-08（实际 review packet 与 workflow_review 校验）、V-09（阶段复盘/成功率/benchmark 证据），用例 67→**69**；`evals/run_evals.py` 更新 V-07 要求 v1.5.1 产物。
- 新增 `assets/release-notes-v1.5.1.md`；README/CHANGELOG 版本更新为 v1.5.1；旧版 v1.5.0 / v1.4.0 只读保留。

**验证**：RED 67/69 PASS（V-08/V-09 失败）→ GREEN **69/69 PASS**；`eval_dd` 8/8；`workflow_review.py` 7/7（含实际 packet）；`check_relock_deliverables.py --selftest` 2/2；`probe.py --json` blocking=[] 且 `bin:opencode(opt)=true`；干净 clone tag v1.5.1 与安装副本 smoke 全 PASS；`gh search repos` 可检索。

**升版依据**：仅补证据/校验/文档与 benchmark，不改变单仓八阶段阈值、输出契约或脚本语义 → v1.x.y 修补版 **v1.5.1**（tag `v1.5.1` + gh release + 源码 checksum）。

## v1.5.0 — 2026-12-23（迭代评审 v3：路由/Token 策略、数据治理、脚本 manifest、review-revision 自审阶梯、主机绑定清理）

**问题**：v1.4.0 存在主机绑定残留（Owner 段写本机盘目录）；v1.4 新增 `opencode` 可选依赖未声明（T6）；缺少任务分级路由表与 token 台账/回退规则；可复用脚本缺 manifest；工作区数据治理未入契约；缺无第三方审计时的 review-revision 确定性自审层与 review packet 模板；发布流程缺 release notes/checksum 与干净 clone 证据。

**修改**：
- 主机绑定清理：`references/iteration-rules.md` §5 Owner 改为「尽调工作流负责人（当前：尽调项目 Owner，即尽调产出目录维护者）」；全库扫描清理盘符/绝对路径/本机目录名；技能源码与 baseline 保持中性表述。
- T6 环境声明：`SKILL.md` metadata `optional.bins` 增 `opencode` 并同步 compatibility；`scripts/probe.py` 增 opencode 缺失降级提示；`references/portability.md` 增 opencode 行；evals 新增 V-02。
- 新增 `references/task-routing-token-policy.md`（路由表/档位升降/token 预算与台账/before-after/回退）与 `references/data-governance.md`（缓存/索引/增量 actions=0/快照/schema_version 迁移/清理/血缘/回滚/--base/只读）。
- 新增 `references/script-manifests.md`（全部脚本输入输出 schema/适用任务/版本/测试/benchmark/失败回退/路由）；`scripts/run_model_audit.py` 增 `--selftest`，v1.4+ 审计脚本均具 `--base` + `--selftest`。
- 新增 `scripts/workflow_review.py`（W01–W07 七项闭环确定性检查 + `--selftest`）、`references/review-revision.md`、`assets/review-packet-template.md`；明确「自审（确定性）·未达独立审计强度」标注与 L1/L2/L3 审计阶梯。
- `SKILL.md` description 增加任务分级路由/token 治理策略/review packet/数据治理/脚本 manifest/环境兼容矩阵/workflow_review/自审触发词（73 项）；`README.md` 同步 v1.5 策略、环境矩阵、review-revision 与复现命令；`evals/README.md` 同步说明。
- `evals/cases.json` schema_version 1.5：55 → **67** 用例、66 → **73** 触发词（新增 T-POS-21..24、L-04、V-01..V-07）；`evals/run_evals.py` 支持 `iteration_review_contract`（主机清理/环境 probe/路由/manifest/数据治理/review 阶梯/验收产物）。
- 新增 `assets/iteration-review-v3-baseline.md`（升级前基线：v1.4.0 / 55/55 / 13.55s / 66 触发词 / 50 仓 token 等）、`assets/iteration-review-v3-report.md`（九项验收输出 + 七项闭环 + T1–T6 归类 + 升级前后对比）、`assets/release-notes-v1.5.0.md`。
- 发布：`gh release create v1.5.0` + 发布说明 + 源码包 checksum；GitHub description/topics 同步新增任务路由/review packet/数据治理/自审关键词；安装副本与干净 clone smoke test。

**验证**：RED（仅新增用例/检查后）**58/67 PASS**（D-01/L-04/V-01..V-07 失败）→ GREEN（实现契约/脚本/文档后）**67/67 PASS**；`eval_dd` 8/8；`workflow_review.py` 7/7；`check_relock_deliverables.py --selftest` 2/2；`probe.py --json` blocking=[] 且含 `bin:opencode(opt)`；干净克隆/安装 smoke test 通过。

**升版依据**：新增路由/数据治理/review-revision 契约面、`workflow_review.py` 与批量 eval 用例，按 iteration-rules 从 v1.4.0 升 **v1.5.0**（v1.x 验证版）；单仓八阶段阈值与既有脚本输出契约不变；旧版 `v1.4.0` 保留可回滚。

## v1.4.0 — 2026-12-23（全量 tarball 补采 / 四层重锁 / 独立模型审计可复用工具）

**问题**：v1.3.1 已覆盖单仓八阶段、组合模式与四层只读契约，但缺少千仓级全量目录的完整 tarball 补采与超限/404 例外标注、四层重锁时序（lifecycle 时间戳耦合）、Token pilot fixture 非 live 标注、独立模型审计上下文隔离及跨项目可复用审计工具；其他用户下载安装后无法按统一契约复现同等质量交付。

**修改**：
- 新增 `references/full-catalog-relock-audit.md`（v1.4）：全量 tarball 补采与 200MB / 20,000 blob 上限、`raw_sparse_cap_exception` 显式例外、四层重锁顺序与 `lifecycle_state.generated_at` 时序、`pilot-fixture` 标注、独立模型审计（不传主任务上下文）包清单/阈值/原始输出留存、GF-01..GF-08 最终版 GOAL 规划校验、`check_relock_deliverables.py` 闭环与残余限制。
- 新增可移植脚本（stdlib-only，`--base` 指向任意目标项目）：`scripts/run_model_audit.py`（隔离模型调用，`--dry-run`，Windows `opencode.cmd` 兼容）、`scripts/build_compact_audit_packs.py`（紧凑 FA/SV 审计包，`--selftest`）、`scripts/record_final_model_audits.py`（解析行式/合并行/列表/表格输出并写结果 JSON，含 GF 规划审计，`--selftest`）、`scripts/check_relock_deliverables.py`（P2 范围/零隔离/V2 Phase/展示/Token/门禁/审计 verdict/报告快照完整性校验，`--selftest`）。
- `SKILL.md`：description 增加全量 tarball 补采、四层重锁、独立模型审计、审计上下文隔离、GOAL 最终版规划、可复用脚本沉淀及英文 full-tarball recollect / full-tarball relock / four-layer relock / independent model audit / cap exception 触发词；导航与正文新增「全量目录重锁与独立模型审计（v1.4）」节。
- `README.md`：新增 v1.4 能力与目标机复现最短路径、可复用脚本命令、GitHub 元数据关键词、结构清单、版本更新；`evals/README.md` 新增 `A-` 契约分类。
- `evals/cases.json`（schema_version 1.4）：新增触发词 10 项（共 66）、T-POS-17..20 触发用例、L-03 元数据契约、A-01..A-03 重锁与审计工具契约（共 55 用例）；`evals/run_evals.py` 新增 `relock_audit_contract` 执行器（含临时项目 fixture 的 dry-run / 紧凑包 / 解析自测 / 校验自测）。
- GitHub 仓库 description 与 topics 更新为包含全量 tarball 补采、四层重锁、独立模型审计等关键词，push main + tag `v1.4`，并同步 `~/.agents/skills/github-oss-dd` 安装副本。

**验证**：RED（仅新增用例后 D-01/L-03/A-01..A-03 失败）**50/55 PASS** → GREEN（实现参考/脚本/文档/description 后）**55/55 PASS**（仓库与安装副本一致）；`record_final_model_audits.py --selftest`、`check_relock_deliverables.py --selftest` 通过；A-03 在临时项目 fixture 验证 dry-run、紧凑包重建、结果解析自测与交付校验自测全通过。

**升版依据**：新增全量重锁/独立模型审计契约面与四个可移植脚本，按 iteration-rules 从 v1.3.1 升 **v1.4.0**；单仓八阶段与既有阈值行为不变。

## v1.3.1 — 2026-12-18（许可证 Apache-2.0 + 署名强调 + README/description 检索同步）

**问题**：v1.3 发布仓库缺少 `LICENSE` / `NOTICE` 与明确作者署名；README 与 `SKILL.md` description 未声明协议与“非作者本人分发或商用须注明出处/作者署名”；GitHub API/CLI 检索元数据（description / topics / README 关键词）未与技能能力同步。

**修改**：
- 新增 `LICENSE`（Apache License 2.0 全文）与 `NOTICE`（Copyright 2026 lachowkinman-bot、来源仓库、署名要求）。
- `README.md`：补充作者/来源/协议头部、**许可证与署名（Apache-2.0）** 节（非作者本人分发或商用必须明显注明出处与作者署名、保留 LICENSE/NOTICE）、GitHub API/CLI 检索元数据节与检索关键词，结构清单加入 LICENSE/NOTICE。
- `SKILL.md`：frontmatter 新增 `license: Apache-2.0`；description 前置 `github-oss-dd —`、补充「组合图谱 / Token 治理」与协议/署名/检索关键词（GitHub API/CLI 可检索）；正文新增「许可证与署名（Apache-2.0）」节。
- `evals/cases.json`（schema_version 1.3）：新增 `license_contract` 用例 L-01（许可证与署名契约）与 L-02（GitHub API/CLI 检索元数据同步）；`evals/run_evals.py` 支持 `license_contract`；`evals/README.md` 同步分类表。
- GitHub 仓库元数据：`gh repo edit` 更新 description 与 topics（与 README/description 关键词一致），`gh api` 可检索；GitHub 识别许可证为 Apache-2.0。

**验证**：RED（仅新增 L-01/L-02）45/47 PASS → GREEN **47/47 PASS**（仓库与 `~/.agents/skills/github-oss-dd` 安装副本）；`gh repo view` / `gh api` 返回 description、topics 与 Apache-2.0 许可证。

**升版依据**：仅许可证、署名、文档、GitHub 检索元数据与契约用例修补，不改变任何判定阈值/脚本语义 → v1.3 升修补版 **v1.3.1**。

## v1.3 — 2026-12-18（复用 / 组合本体契约 + Token 治理 + 单页四问）

**问题**：工作流 v2 已产出四层结构化产物（复用边界 `reuse_boundary`、资产索引 `asset_index`、组合图 `composition_graph`、Token 治理 `token_governance`），但技能正文与参考文档未声明如何只读消费这些契约；组合模式问答仍可能回退到 README 重算，且缺少“不得全量重跑 LLM 生成目录/卡片”的硬约束与对应回归用例。

**修改**：
- 新增 `references/reuse-graph-contract.md`：四层模型与只读输入、证据引用与 fail-closed、复用边界/资产索引语义、组合图与配方许可传播、Token 治理（白名单 `TG-ALLOW-01`..06、`TG-FORBID-04`、500 次 / 8,000,000 tokens 预算、cache、`reject_enum` 回退、before/after ≥60%）、单页四问、月度四层指标与增量幂等。
- `SKILL.md`：description 增加复用边界、资产索引、组合图、组合本体、本体图谱、token 治理、互补推荐及英文 reuse boundary / asset index / composition graph / reuse graph / token governance 触发词；导航与正文新增「复用 / 组合本体契约（v1.3）」节。
- `evals/cases.json`（schema_version 1.2）：新增契约用例 R-01–R-05 与触发用例 T-POS-13–T-POS-16，触发词 44 → 56；`evals/run_evals.py` 新增 `reuse_graph_contract` 契约类型；`evals/README.md` 同步分类说明。
- `references/workflow-governance.md` 月度复盘接入四层指标（资产覆盖率、边界误判、边 precision、token/仓、人工复核积压）；`README.md` 同步新参考文档与结构清单。

**验证**：RED（仅新增用例后）39/45 PASS（D-01 + R-01..R-05 失败）→ GREEN（实现契约后 `python -I evals/run_evals.py` **45/45 PASS**，触发词 56 项全覆盖）。

**升版依据**：新增复用/组合本体契约面与 Token 治理硬约束，按 iteration-rules 从 v1.2 升 **v1.3**；单仓八阶段与既有脚本行为不变。

## v1.2 — 2026-12-15（持续运营治理 + 工作流 review-revision）

**问题**：全盘模式能完成一次尽调，但运营层缺少固定节奏、定期复盘/交接契约、工作流级 review-revision 审计和对应 Evals；存在“脚本存在但不知道何时运行、交接后无法独立接手”的风险。

**修改**：
- 新增 `references/workflow-governance.md`：七项闭环（新增内容、去重、定期复盘、技能迭代、定期交接、溯源评估与 Evals、工作流 review-revision）、周/月/季与事件触发节奏、交接快照模板、人工签核边界、逾期与失败处理。
- `SKILL.md` 新增「持续运营、交接与工作流 review-revision」节与导航；description 增加定期复盘、工作流复盘、定期交接、技能迭代、review-revision 等中英触发词。
- `evals/` 新增治理契约用例 G-01–G-03 与触发用例 T-POS-10–T-POS-12；`run_evals.py` 支持 `governance_contract`。
- README/evals README 同步运营节奏与契约说明。

**验证**：RED（新增用例后 32/36 PASS）→ GREEN（实现契约后 `python -I evals/run_evals.py` 36/36 PASS，触发词覆盖全量）。

**升版依据**：新增持续运营治理面与工作流 review-revision 契约，按 iteration-rules 从 v1.1 升 **v1.2**；单仓八阶段与既有脚本行为不变。

## v1.1 — 2026-12-15（组合/全盘模式 + 四层 Evals）

**问题**：单仓尽调已闭环，但用户需要全盘复盘、真实性/营销评级、新增/重复/重大更新生命周期；原技能没有组合模式入口与跨仓验收。

**修改**：
- 新增 `references/portfolio-mode.md`：四层验收（交付/复盘/真实性/生命周期）、真实性四轴、五档评级、成果三方交叉、生命周期状态机。
- `SKILL.md` 新增「组合 / 全盘模式」节与 `portfolio-mode.md` 导航；description 增加全盘复盘、营销噱头、真实性评级、新增/重复/重大更新、生命周期等中英触发词。
- 新增 `evals/` 组合模式契约用例 P-01–P-03 与触发用例 T-POS-07–T-POS-09、T-NEG-07；`run_evals.py` 支持 `portfolio_contract`。
- 同步技能目录的 `evals/` 与 `data-test/`，保留仓库原有 `examples/`、`tests/`、`README.md`、`assets/CHANGELOG.md`。

**验证**：`python -I evals/run_evals.py` → 30/30 PASS；触发词 34 项全覆盖；组合模式参考文档与正文契约检查全 PASS。

**升版依据**：新增组合模式与跨仓验收面，按 iteration-rules 从 v1.0 升 **v1.1**；单仓八阶段与原有脚本行为不变。

## v1.0 — 2026-11-29（结构升级：可移植性加固 + 脚本化重构）

**阶段 A 可移植性加固**
- SKILL.md frontmatter 新增 `compatibility`（≤500 字符运行环境声明，明确"声明≠保障，探测靠脚本"）与 `metadata`（requires.bins=[python3] / requires.anyBins=[gh,curl] / requires.env=[] / optional.bins=[git,browser-use,7z] / optional.env=[GH_TOKEN,GITHUB_TOKEN,HTTPS_PROXY]——只写变量名不写值）。
- 新增 `scripts/probe.py`：metadata 驱动探测→结构化 JSON（available/missing_required/missing_optional/degraded_paths/blocking）+ 10 分钟会话缓存（键含 PATH 摘要，环境隔离）+ blocking 补装指引。
- SKILL.md 降级矩阵（5 行缺失项→可完成/不可完成/输出标注）+ references/portability.md（自 portability-and-environment.md 合并更名：探测逻辑/三档矩阵/凭证边界/可移植性三级）。
- 凭证边界：probe 只报存在性不回显；缺失拒步骤给指引。
- 降级测试 3 场景全过（tests/portability-test.md A-1/A-2/A-3）+ 修复 3 处 probe 缺陷（语法残留/hashlib 缺失/gh 输出 GBK 解码）+ 1 处缓存污染缺陷（键未含 PATH 摘要）。

**阶段 B 脚本化重构**
- 步骤审查：采集/解析/阈值/查表/交叉验证/时间线比对 → 脚本；语义裁决（红旗分级措辞/许可传染法律边界/结论）→ LLM。
- 新增脚本：`scan_deps.py`（lockfile 解析→378 依赖直接/间接+许可分区，UNKNOWN fail-closed；deps.dev 可选富化）、`crosscheck.py`（交叉验证矩阵 5 行机械判定+阈值引用）、`present.py`（紧凑摘要，压缩进上下文 token）。
- SKILL.md 措辞全面改为"运行 scripts/xxx.py，读取其 JSON 输出"（禁止重建脚本逻辑）；validation-rules.md 降级为维护文档（确定性规则以脚本为权威）；新增 allowed-tools 最小声明。

**阶段 C 回归与升版**
- pika 全链回归：结论与 v0.1.3 一致（黄旗 MR-3 单点维护）且机械证据更完整（378 依赖全量 vs 手工 manifests 目测）；eval 8/8 PASS。
- 降级场景重跑：A-1/A-2/A-3 全过；probe 3 处缺陷由测试暴露并修复。
- token 对照：阶段 1-5 输入 ~9k → ~1.5k tokens（降 ~80%），结论无意外变化（详见 tests/portability-test.md）。
- 已知局限：deps.dev 许可富化串行慢（--no-net 为降级路径）；browser-use 自动标注列入 v0.1.4 候选；VR-17~20 报告渲染器属复用层范畴。

**升版依据**：可移植性与脚本化为结构性变更（B2/B3 全量改写 SKILL.md 工作流），按 iteration-rules 版本语义从 v0.x 案例版升 **v1.0**。

## v0.1.3 — 2026-11-29
**问题（追加要求：可移植性设计 + 降级测试）**：技能缺少主机要求声明、能力探测、降级矩阵与凭证边界规则；降级测试暴露 2 个真 bug（gh_token 无异常保护、匿名 HTTPError 裸崩）。
**修改**：① SKILL.md 新增「主机要求与可移植性声明」节（二进制/环境变量/网络端点/凭证类型四表）；② references/portability-and-environment.md（探测逻辑/三档降级矩阵/凭证边界规则/可移植性分级）；③ assets/host-env-checklist.md 自检清单模板；④ scripts/check_env.py（只读探测，档位判定，不回显密钥）；⑤ collect_meta.py 两处降级修复（gh 缺失 try 包裹；HTTPError 403/429→RATE_LIMIT_ANONYMOUS 明确提示、URLError→NETWORK_UNREACHABLE，退出码 3）。
**验证（降级演练，env -i 剥离 gh/git/curl/凭证）**：check_env 如实输出 NOT_FOUND 清单+档位 2-curl-anonymous+降级提示；collect_meta WARN→匿名 5/5 端点采集成功（head 与正式快照一致）、退出 0——不崩溃、不静默、覆盖度可标注。
**before/after**：无凭证环境行为：裸崩 2 处 → 明确降级提示+正常完成；可移植性声明：无 → 四表+三档矩阵+凭证边界成文。
**遗留**：browser-use 缺失时的 star-history 自动标注（档2 已定义，脚本探测未实现）→ v0.1.4 候选。

## v0.1.2 — 2026-11-29
**问题（用户指出缺可复用 scripts/eval 脚本 + 官方 skill-creator "重复劳动打包"原则）**：八阶段走查中 gh api 调用与正则检查每次手写；v0.1 测试走查将"维护者集中度"留为待补证（证据包无作者字段）。
**修改**：① 新增 scripts/collect_meta.py（快照采集，5 端点断点续跑）；② scripts/static_scan.py（180 天非 bot 提交/top1 占比/lockfile/SBOM/vendor/CI/Docker/签名资产/api SPDX vs README 徽章交叉——全部对应 validation-rules 条目）；③ scripts/eval_dd.py（E1-E8 报告自检，FAIL 退出码 1，可批量回测）；④ SKILL.md 加"可复用脚本"路由节。
**验证**：真实仓 pika-monitor/pika 全链实测——collect_meta 5/5 端点（head=7a3e6d6e 与缓存一致）；static_scan 实测 top1_share=97.2%（v0.1 的待补证当场闭合 → 新增黄旗 MR-3，绿旗结论降为"可引入带条件"）；eval_dd 首跑 6/8 抓到报告 2 处问题（E1 引用格式、E7 校准）→ 校准后对修订版报告 8/8 PASS。
**before/after 指标**：维护者集中度（V2）覆盖：待补证 → 已判定黄旗；新人执行阶段 0-1 用时：手工 ~15 分钟 → 脚本 <1 分钟；报告自检：无 → 8 项自动化校验。

## v0.1.1 — 2026-11-29
**问题（T3 触发，误报率 50% > 15% 阈值）**：10 仓回测（真实缓存证据）发现 5 个 NC 真值仓（hai-stack/rea-toon/dyz-med-paper-skills/lemo-wake/xyskill，均为 api_license_spdx=NOASSERTION 而 README 徽章为 CC BY-NC/PolyForm NC）在 v0.1 阶段 4 只看 api 字段 → UNKNOWN → 执行者按黄旗"可带条件引入"，构成许可红级漏判。
**修改（最小改动，单字段）**：① validation-rules.md 交叉验证矩阵新增行"api SPDX vs README 许可徽章/许可节"（不一致以仓库实文为准；NOASSERTION+NC 徽章→红；NOASSERTION+permissive→仍 UNKNOWN+人工核 LICENSE 实文）；② SKILL.md 阶段 4 补交叉验证句与升级规则。
**验证**：同一 10 仓回测集重跑 → 误报 0/10（4 个 NC 仓全部正确升级红级；2 个 NOASSERTION+permissive 仓保持 UNKNOWN 待人工，不过判）。
**before/after 指标**：误报率 50% → 0%；漏报率（NC 系）33%（按 10 仓集 NC 占 4/12 口径）→ 0%；其余指标不变。
**其余**：官方 ZCode 版 skill-creator 不含 init_skill.py，骨架按其文档规范手工初始化（已在回测记录留痕）。

## v0.1 — 2026-11-29
- 初版：SKILL.md 八阶段工作流 + validation-rules.md（六对象/证据源/交叉矩阵/分级/典型坑/反例边界）+ iteration-rules.md（五组）+ assets 六模板 + examples 三件（失败/成功/v0.1 测试走查）。
- 指标基线设定：命中率 80% / 误报率 ≤10% / 漏报率 ≤10% / 依赖完整率 100% 直接 ≥80% 间接 / 新人 ≤45 分钟。
