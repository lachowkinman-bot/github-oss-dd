# github-oss-dd

**简体中文** | [English](README.md)

**中文一句话** — 离线确定性的 GitHub 开源项目尽调技能：供应链审计 + 五维选型证据 + 一页报告卡 / 九章详细报告 / 版本化增量报告。**English TL;DR** — Offline deterministic due-diligence skill for GitHub projects: supply-chain audit, five-dimension selection evidence, one-page report card, nine-chapter report and versioned incremental reports.

- **从 Release 源码包安装**：下载 [`github-oss-dd-v1.8.1.zip`](https://github.com/lachowkinman-bot/github-oss-dd/releases)，解压后运行 `python install.py --full`。
- **逐步 SOP（安装 → 复现报告 → 增量更新 1.1 → 修复 bug）**：[`SOP.zh-CN.md`](SOP.zh-CN.md) · [`SOP.md`](SOP.md)（English）。
- **当前版本**：[v1.8.1](https://github.com/lachowkinman-bot/github-oss-dd/releases/tag/v1.8.1) · **上一版**：[v1.8.0](https://github.com/lachowkinman-bot/github-oss-dd/releases/tag/v1.8.0)

**GitHub 开源项目供应链尽调技能（github-oss-dd · OSS supply-chain due diligence / dependency risk assessment / license compliance）**——代码与依赖风险、间接依赖与构建脚本投毒检查、维护者集中度与活跃度真实性（star/fork 与 commit 交叉验证）、许可证合规与传染性判定，输出带证据引用的风险清单、红旗分级（红/黄/绿）与待补证清单；并只读消费工作流 v2 四层结果（复用边界、资产索引、组合图谱 / 组合本体、Token 治理），以单页四问回答任意仓的复用与组合问题。

> 作者/维护者：**lachowkinman-bot** · 来源：https://github.com/lachowkinman-bot/github-oss-dd · 许可证：**Apache-2.0**（`LICENSE` + `NOTICE`）

## 许可证与署名（Apache-2.0）

- 许可证：**Apache License 2.0** —— 全文见 [`LICENSE`](LICENSE)，版权、作者与署名声明见 [`NOTICE`](NOTICE)。
- 作者 / 维护者：**lachowkinman-bot**（https://github.com/lachowkinman-bot）。
- 来源仓库：https://github.com/lachowkinman-bot/github-oss-dd
- **非作者本人用于分发或商用，必须明显注明出处与作者署名**；请保留 `LICENSE` 与 `NOTICE`，并在显著位置标注：

  ```text
  Based on github-oss-dd by lachowkinman-bot — https://github.com/lachowkinman-bot/github-oss-dd (Apache-2.0)
  ```

- 任何再分发、衍生作品或商用集成不得删除、隐匿或改写作者署名、来源链接与许可证声明。

## GitHub API/CLI 检索元数据（description / topics / README 同步）

本仓库的 GitHub description、topics 与 README / SKILL.md description 保持同一组检索关键词，确保可通过 GitHub API / CLI 检索：

- `gh repo view lachowkinman-bot/github-oss-dd`
- `gh api repos/lachowkinman-bot/github-oss-dd`
- `gh search repos github-oss-dd supply-chain due diligence`
- 关键词：`github-oss-dd`、`supply-chain due diligence`、`dependency risk`、`license compliance`、`复用边界`、`资产索引`、`组合图谱`、`组合本体`、`Token 治理`、`全量 tarball 补采`、`四层重锁`、`独立模型审计`、`独立审计上下文隔离`、`可复用脚本沉淀`、`full-tarball recollect`、`full-tarball relock`、`four-layer relock`、`independent model audit`、`cap exception`、`raw_sparse_cap_exception`、`任务分级路由`、`token 治理策略`、`review packet`、`数据治理`、`脚本 manifest`、`环境兼容矩阵`、`workflow_review`、`自审（确定性）`、`选型证据包`、`五维尽调`、`报告卡`、`详细尽调报告`、`版本化增量报告`、`零代码复现指南`、`SOP`、`installer`、`Apache-2.0`、`lachowkinman-bot`。

## 安装（推荐用安装器）

**从 Release 源码包安装（目标机全新环境可用）：**

```bash
# 1) 从 GitHub Releases 下载并解压 github-oss-dd-v1.8.1.zip，进入解压目录
cd github-oss-dd-v1.8.1
python install.py --full          # 复制到 ~/.agents/skills/github-oss-dd，并运行自测 + 112 evals
```

```bash
# 2) 或从 Git 克隆安装
git clone --branch v1.8.1 --depth 1 https://github.com/lachowkinman-bot/github-oss-dd.git
cd github-oss-dd
python install.py --full --target ~/.agents/skills/github-oss-dd
```

无需 `pip install`；`install.py` 先写入临时目录再原子替换，安装后校验，校验失败自动恢复旧版本；支持 `--dry-run`。手动复制（`cp -r . ~/.agents/skills/github-oss-dd/`）仍可用。完整“安装 → 复现报告 → 增量更新 → 故障修复”步骤见 [`SOP.zh-CN.md`](SOP.zh-CN.md)。

## 快速开始

```bash
# 0. 能力探测（档位判定 + 凭证检查，只读、不回显密钥）
python scripts/probe.py

# 1. 快照采集（5 端点，断点续跑）
python scripts/collect_meta.py <owner>/<repo> --out <快照根> --as-of 2026-11-29

# 2. 机械扫描（180 天非 bot 提交 / top1 占比 / lockfile / 构建脚本命中 / api SPDX vs README 徽章交叉）
python scripts/static_scan.py <快照目录>

# 3. 依赖树与许可分区（--no-net 为离线降级；deps.dev 富化默认开启）
python scripts/scan_deps.py <快照目录> --use-context commercial_closed

# 4. 交叉验证矩阵
python scripts/crosscheck.py <快照目录>

# 5. 紧凑摘要（给 LLM 解读，省 token）
python scripts/present.py <快照目录>

# 6. 报告自检（E1-E8：证据引用密度/词汇纪律/反例边界/交叉验证≥2组）
python scripts/eval_dd.py <报告.md>
```

## 全量 tarball 补采 / 四层重锁 / 独立模型审计（v1.4）

用于千仓级全量目录的代码级 T0/P2 补采、V2 四层重锁与独立第三方模型审计，确保下载安装到目标机后可按同一契约**复现**同等质量的尽调交付：

- **全量补采**：优先下载完整 tarball；GitHub source tree 超过 200MB / 20,000 blob 或 404 不可用进入显式例外清单（保留选文件静态采集时标 `raw_sparse_cap_exception`，不得冒充完整 tarball），写 `data/t0_p2_scope.json`。
- **四层重锁**：`lifecycle_run --update` 后先重建 `reuse_boundary`（时间戳取 `lifecycle_state.generated_at`），再依次重建 `asset_index` → `composition_graph` → `token_governance` → 四问展示层；每层过校验与确定性，增量幂等 `actions=0`。
- **Token 治理**：pilot fixture 明确标 `pilot-fixture`（非 live LLM）；预算/缓存/台账/fail-closed 与 before/after 降幅 ≥60% 必须可复现。
- **独立模型审计**：每个“模型 × 审计包”独立调用、不传主任务上下文；至少两个实际可用模型，不可用模型如实记录；原始输出保留并由脚本解析为结果 JSON。
- **交付完整性校验**：`check_relock_deliverables.py` 校验 P2 范围闭合、零隔离、V2 Phase 1–5、四问展示/离线 query、Token before/after、最终验收、GOAL、复用图门禁、独立审计 verdict、报告与交接快照。

### 可复用脚本（`scripts/`，stdlib-only，`--base` 指向目标项目根）

```bash
# 独立模型审计（隔离上下文；先 --dry-run 核对命令）
python -I scripts/run_model_audit.py --base <项目根>   --model opencode/subq-savant-1.4-free --pack audit/pack_edge.md   --out data/v2_model_reviews/final/edge_subq.txt --dry-run

# 生成紧凑 FA/SV 审计包
python -I scripts/build_compact_audit_packs.py --base <项目根>

# 解析所有原始模型输出 → 结果 JSON（含 FA/SV/resolution/GF 规划审计）
python -I scripts/record_final_model_audits.py --base <项目根>
python -I scripts/record_final_model_audits.py --selftest

# 校验重锁交付完整性（fail-closed）
python -I scripts/check_relock_deliverables.py --base <项目根>
python -I scripts/check_relock_deliverables.py --selftest
```

### 目标机复现最短路径

```bash
cp -r github-oss-dd ~/.agents/skills/github-oss-dd
python -I ~/.agents/skills/github-oss-dd/scripts/probe.py --json
python -I ~/.agents/skills/github-oss-dd/evals/run_evals.py     # 期望全 PASS
# 在已有 data/ deliverables/ audit/ 布局的目标项目根：
python -I ~/.agents/skills/github-oss-dd/scripts/check_relock_deliverables.py --base .
```

完整契约、审计包/阈值、GOAL 最终版规划与残余限制处理见 [`references/full-catalog-relock-audit.md`](references/full-catalog-relock-audit.md)。

## 任务分级路由、数据治理与无第三方审计的 review-revision（v1.5）

### 任务分级路由与 token 治理
- 策略流水线：轻量探测 → 任务分级 → 脚本路由 → 缓存/摘要/输出裁剪 → 预算阈值 → 失败回退。
- 路由表：单仓快速=`probe+collect_meta+static_scan+present`；单仓完整=八阶段全套（含 `scan_deps`/`crosscheck`/`eval_dd`）；批量=断点续跑+`--no-net`（缺失写 `NOT_COLLECTED`）；千仓全量=v1.4 流水线（全量 tarball、四层重锁、审计降级阶梯、`check_relock_deliverables`）。档位与实际工作量不匹配须记录 finding 与升降档理由。
- Token 治理：确定性字段 LLM=0；单次 ≤32,000 / 单阶段 ≤500 次 & 8,000,000 tokens / 工作流 ≤2,000 次 & 24,000,000 tokens；超限显式 `deferred` 或回退，不静默继续；台账记录每仓平均 token、耗时、LLM 调用次数、缓存命中、成功率与 before/after 降幅。完整策略见 [`references/task-routing-token-policy.md`](references/task-routing-token-policy.md)。

### 环境兼容矩阵与脚本 manifest
- 环境指纹（本机实测）：Windows 10 X64 / PowerShell 7.7 / Python 3.11 / gh 2.97 keyring 登录 / opencode 1.19.6 / 裸机 / 网络完整档；`probe.py --json` 的 `blocking=[]`，可选依赖 `browser-use` 缺失时显式降级，`opencode` 为可选 bin（缺失时独立模型审计降级为自审）。
- 所有可复用脚本的输入输出 schema、适用任务、版本号、测试用例、benchmark、失败回退、任务路由见 [`references/script-manifests.md`](references/script-manifests.md)；准入要求 stdlib-only、跨项目 `--base`、带 `--selftest`、输出契约字段不变。
- 工作区数据治理（缓存/索引/增量/快照/迁移/清理/血缘/回滚/`schema_version`/`--base` 契约）见 [`references/data-governance.md`](references/data-governance.md)；原始证据只读、派生数据可重建、增量无变化 `actions=0`、旧产物只读兼容。

### 无第三方审计的 review-revision（确定性自审 + 审计降级阶梯）
- 每次交付生成 **review packet**（模板 [`assets/review-packet-template.md`](assets/review-packet-template.md)）：证据索引、复现命令、环境锁、自动检查结果、交叉评审记录、抽样人工复核点、已知风险、修订记录（缺一不可）。
- 必须通过的确定性自审（人人可运行，全部 PASS 才可宣称交付）：
  ```bash
  python -I scripts/eval_dd.py <report.md>
  python -I evals/run_evals.py
  python -I scripts/workflow_review.py
  python -I scripts/check_relock_deliverables.py --selftest
  python -I scripts/probe.py --json
  ```
- 审计阶梯：L1 仅做确定性自审时，必须显式标注 **「自审（确定性）·未达独立审计强度」** 并降低置信度，不得写“第三方已审计”；L3 独立模型审计（≥2 个实际可用模型，隔离上下文，不传主任务上下文）是加分强度而非唯一通道；模型不可用/限额/拒绝调用如实记录，不伪造 PASS。完整阶梯见 [`references/review-revision.md`](references/review-revision.md)。
- 本机 v1.5.1 实测：`evals/run_evals.py` **69/69 PASS**；`eval_dd` 8/8；`workflow_review.py` 7/7（校验实际 review packet）；`check_relock_deliverables.py --selftest` PASS；干净 clone v1.5.1 / 安装副本 smoke test 与阶段级复盘/benchmark 见 `assets/iteration-review-v3-report.md`；实际 packet 见 `assets/review-packet-v1.5.0.md` / `review-packet-v1.5.1.md`。

规则与分级标准见 [`SKILL.md`](SKILL.md) 与 [`references/validation-rules.md`](references/validation-rules.md)；迭代机制见 [`references/iteration-rules.md`](references/iteration-rules.md)；持续运营、交接与工作流 review-revision 见 [`references/workflow-governance.md`](references/workflow-governance.md)；复用/组合本体契约与 Token 治理（v1.3，四层 `reuse_boundary` / `asset_index` / `composition_graph` / `token_governance`、单页四问、月度四层指标）见 [`references/reuse-graph-contract.md`](references/reuse-graph-contract.md)；可移植性与凭证边界见 [`references/portability.md`](references/portability.md)。

## 本地确定性审计（无第三方模型，v1.6）

目标机**没有第三方模型**、离线或限额时，使用本地确定性审计（脚本 + 规则 + hooks + 合成基准 + evals），不依赖外部模型服务，不上传数据：

```bash
python -I scripts/local_audit.py --selftest                 # 自测：脱敏/路径约束/确定性/基准
python -I scripts/local_audit.py --benchmark                # 合成基准：precision/recall/F1/FPR 阈值
python -I scripts/local_audit.py --base <project-dir> --out-dir <out-dir> --json
python -I scripts/local_audit.py --base <project-dir> --out-dir <out-dir> --expect-digest <sha256>
```

- **本地数据安全**：默认离线（`network_used=false`）、只读目标、不执行目标代码、路径限制在 `--base`、越界符号链接打 `LA-PATH-001`、密钥只存 `match_sha256[:16]` 并 `redacted=true`，不落原始匹配值。
- **审计质量/信度/效度**：每条 finding 带 `rule_id` + `path#line` 证据引用；规则文件 sha256；`deterministic_sha256` 重复一致；`--benchmark` 标注合成夹具 precision/recall/F1/accuracy/FPR（阈值默认 ≥0.95 / FPR≤0.05）；抽样人工复核点保持 `pending`，不伪造签核。
- **规则/钩子**：`rules/local_audit_rules.json`、`hooks/pre-commit`、`hooks/README.md`；支持 `--strict`（WARN 也阻断）与 `--expect-digest`（防漂移/篡改）。
- **标注**：无第三方模型时只能写 **「本地确定性审计（L1）· 未达独立审计强度」**；有真实双人交叉复核+抽样签核可到 L2；L3 独立模型审计为可选加分项，不可用/限额/拒绝调用如实记录，不伪造 PASS。
- 契约全文：[`references/local-audit-no-third-party.md`](references/local-audit-no-third-party.md)；问题与修复经验：[`references/dd-issue-ledger.md`](references/dd-issue-ledger.md)。

## 组合 / 全盘模式

当用户要“全盘复盘、所有项目、同类对比、哪些能直接用、哪些是营销噱头、新增/重复/重大更新”时，走组合模式：

```text
references/portfolio-mode.md
```

组合模式接入四层验收：

- 交付：`EVALS_ACCEPTANCE.md`
- 复盘：`EVALS_RETROSPECTIVE_REPORT.md`（R01–R20）
- 真实性/营销：`EVALS_TRUST_HYPE_LANDING.md`（M01–M20）
- 生命周期：`EVALS_LIFECYCLE.md`（L01–L20）

组合模式不替代单仓八阶段；单仓证据仍由 `collect_meta / static_scan / scan_deps / crosscheck / eval_dd` 产生。

## 结构

```
SKILL.md                      工作流 + 降级矩阵 + 组合模式（<500 行）
references/validation-rules.md 验证规则（维护文档：确定性阈值已脚本化）
references/iteration-rules.md  迭代规则（触发/指标/变更/版本/Owner 五组）
references/portability.md      可移植性分级 + 凭证边界
references/portfolio-mode.md   组合/全盘模式 + 四层 Evals
references/workflow-governance.md 持续运营：七项闭环 + 周/月/季节奏 + 交接/复盘模板
references/reuse-graph-contract.md 复用/组合本体契约（v1.3）：四层 + fail-closed + 许可传播 + Token 治理 + 单页四问
references/full-catalog-relock-audit.md 全量目录重锁与独立模型审计契约（v1.4）：全量 tarball 补采 / 四层重锁 / 独立模型审计隔离 / GF 规划校验
references/task-routing-token-policy.md 任务分级路由与 token 治理策略（v1.5）：轻量探测/路由/预算/回退
references/script-manifests.md 可复用脚本 manifest：输入输出/适用任务/版本/测试/benchmark/回退/路由
references/data-governance.md 工作区数据治理：缓存/索引/增量/快照/迁移/清理/血缘/回滚
references/review-revision.md 无第三方审计 review-revision：review packet/确定性自审/审计阶梯
references/local-audit-no-third-party.md 本地确定性审计（v1.6）：离线/脱敏/路径约束/合成基准/hook/规则
references/dd-issue-ledger.md 尽调问题与解决方法经验沉淀（INC-01..INC-13）
assets/review-packet-template.md review packet 模板（八项必填）
assets/iteration-review-v3-baseline.md v1.4.0 升级前基线记录
assets/iteration-review-v3-report.md v3 迭代评审报告（验收输出）
LICENSE                        Apache License 2.0 全文
NOTICE                         版权/作者/出处与署名要求（非作者分发或商用须注明出处与作者署名）
scripts/                       probe / collect_meta / static_scan / scan_deps
                               / crosscheck / present / eval_dd（stdlib-only）
                               + run_model_audit / build_compact_audit_packs / record_final_model_audits / check_relock_deliverables（v1.4 跨项目可复用）
                               + workflow_review（v1.5 七项闭环确定性 review）
                               + local_audit（v1.6 离线本地确定性审计：selftest/benchmark/digest）
rules/                        本地审计规则 local_audit_rules.json
hooks/                        本地审计 pre-commit 钩子示例与说明
assets/                        模板 + CHANGELOG
examples/                      失败案例 / 成功案例 / 测试走查 / 降级演练
tests/                         可移植性与脚本化回归记录
evals/                         触发/输出质量/组合模式契约用例
data-test/                     pika 真实缓存夹具
```

## 持续运营与工作流 review-revision

当用户要求“定期复盘、定期交接、工作流复盘、review-revision、技能迭代”时，按
[`references/workflow-governance.md`](references/workflow-governance.md) 执行：

- 七项闭环：新增内容、去重、定期复盘、技能迭代、定期交接、溯源评估与 Evals、工作流 review-revision。
- 节奏：每周增量扫描与交接；每月全盘复盘与工作流审计；每季度技能迭代评审；事件触发立即处理。
- 交接必须包含 `snapshot_id`、Evals、人工签核、未决项、待办与下一动作；不得伪造签核。

## 版权、合规与风险控制

- 本仓库仅包含原创脚本、原创文档、Apache-2.0 `LICENSE` 与 `NOTICE` 署名；不打包第三方源码、README 全文、图片/字体等未授权素材。`data-test/` 仅保留回归所需的最小公开元数据片段（依赖清单/摘要），不含目标项目源码或创作性正文。
- `local_audit.py` 只读扫描、默认离线、不上传、不回显匹配到的密钥/原文；审计输出目录已在 `.gitignore` 排除，避免把目标数据或凭据误提交。
- `LA-05` 版权提示仅作人工复核线索，不构成法律意见；发现疑似第三方版权内容时按流程移除/替换。
- 如权利人认为仓库内容侵权，请通过 GitHub 仓库 issue 或 GitHub 官方通知渠道联系我们，我们会核实并尽快下架/替换相关内容；不提供任何绕过 DRM 或侵犯版权的方法。
- 引用/再分发请保留 `LICENSE`、`NOTICE` 与署名（见上）。

## 五维选型证据包（v1.7）

- 采集（唯一联网、只读 GitHub）：`python -I scripts/collect_selection.py <快照目录> [--ref auto|tag|commit]` → `selection_snapshot/`（manifest + 冻结文本 + issues/releases API 快照）；在 200MB / 20,000 blob 内优先 tarball，超限/失败退回白名单 API 并标 `partial`。
- 离线分析（零网络、零执行、零 LLM）：`python -I scripts/selection_scan.py <快照目录>` → `selection.json`（`selection.v1`），含 `license_evidence`、`claim_evidence`、`eval_evidence_presence`、`readiness_signals`、`fit_inputs`、`findings`、`gaps`、`dd_summary`、`deterministic_sha256`。
- 规则：`DD-LIC-001..004`、`DD-CLAIM-001`、`DD-EVAL-001..002`、`DD-PROD-001..002`、`DD-FIT-001`；新增 DD 规则仅 INFO/WARN，不自动 RED。`fit_inputs.fit_conclusion` 永远为 `not_provided`；不输出 `assessment_maturity`。
- 完整性门控：`full / partial / not_collected`；`partial` 快照不输出缺失固定句、`not_found`、`not_evidenced` 或缺失类 finding。
- 自检/基准：`python -I scripts/selection_scan.py --selftest`、`python -I scripts/selection_scan.py --benchmark`；`local_audit.py --benchmark` 保持原安全/注入/版权基准不变。
- 报告门禁：`python -I scripts/eval_dd.py <report.md> --selection <selection.json>` 追加 S1–S7 检查；不带 `--selection` 时 E1–E8 行为不变。
- 契约见 [`references/selection-evidence.md`](references/selection-evidence.md)。

## 报告卡 + 详细报告 + 版本化增量报告（v1.8）

- 离线编译（零网络、零 LLM、不执行目标代码）：`python -I scripts/report_compile.py <快照目录> --reports-root <报告根> [--new-round] [--lang zh,en] [--narrative-dir <目录>] [--review <json>]`。
- 每个唯一 `repo_id` 形成不可变版本链 `1.0 → 1.1 → 1.2 …`：`report.json`（`report.v1`）、`narratives.<lang>.json`、`REPORT.md`/`REPORT.en.md`、`DIFF.md`（1.1 起）、`state.json`、`events.jsonl`、`LATEST.json`。
- 一页报告卡（固定五块、最多 5 条高优先级人工复核信号、无总分/适配结论）+ 九章详细报告：身份与许可、报告卡、五维供应链证据、零代码复现指南、已知负面证据 vs 待验证风险、关联项目与工具箱、七类可复用资产候选、画像标记与签核、版本差异。
- 事实/叙述双层哈希复用；缺上一版原始快照时 `diff_scope=summary_only`；`resolved` 只表示“本版未再触发”。人工签核（`profile`/`pilot`）与修订生成新的不可变版本，旧版不覆盖；绑定哈希不符 fail-closed；未签核画像保持 `pending`。
- 无叙事文件时输出完整确定性 fallback；无效叙述证据引用会 fallback 并记录错误。只有真实 `pilot_verified` 签核后才允许“已验证/可复现同等效果”措辞；复用资产候选不会自动升级为 `human_verified`。
- 批量：`--batch-root` 为每个唯一 `repo_id` 输出报告；fork/upstream 别名挂靠既有档案；同名不同 owner 分开。`--selftest` 验证离线 import、幂等、同版加语言、增量复用/diff、签核与状态重建。
- 契约见 [`references/report-contract.md`](references/report-contract.md)。

## 版本

- v1.7.0（2027-01-01）——五维选型证据包：`collect_selection.py`、`selection_scan.py`、DD-* 规则、S1–S7 报告门禁、95 个 evals、合成选择基准；新增 DD 规则仅 INFO/WARN，L1 确定性自审。

- v1.6.0（2026-12-24）——本地确定性审计（无第三方模型）：`local_audit.py` + 规则 + hooks + 合成基准（precision/recall/F1/FPR）+ 双语 README + 尽调问题经验沉淀（INC-01..INC-13）；无第三方模型亦可离线交付 L1/L2。
- v1.5.1（2026-12-23）——评审 v3 补丁：实际 review packet（v1.5.0/v1.5.1）、workflow_review 实际校验、阶段级工作流复盘、成功率对比与 benchmark 实测证据（69/69 PASS）。
- v1.5.0（2026-12-23）——任务分级路由/token 策略、数据治理、脚本 manifest、无第三方审计 review-revision 自审阶梯与 workflow_review（67/67 PASS）。
- v1.4.0（2026-12-23）——全量 tarball 补采 / 四层重锁 / 独立模型审计可复用脚本与契约（55/55 PASS）。
- v1.3.1（2026-12-18）——Apache-2.0 许可证、署名强调与 GitHub 检索元数据同步（47/47 PASS）。

见 `assets/CHANGELOG.md`。

许可：Apache License 2.0（`LICENSE`）；版权、作者/来源署名与再分发要求见 `NOTICE`。
- v1.8.0（2027-01-01）——报告卡 + 九章详细报告 + 版本化增量报告：`report_compile.py`、`report_rules.json`、`report.v1`、章节复用/失效、diff、人工签核、多语言、17 个新 evals（112/112）；L1 确定性自审。
- v1.8.1（2027-01-01）——补丁：一键 `install.py`（原子替换/校验/失败回滚）、双语 SOP（安装/复现/增量更新/排障/TDD 修复）、双语简述、GitHub description/topics/labels 同步；采集 selftest 离线化 13/13。
