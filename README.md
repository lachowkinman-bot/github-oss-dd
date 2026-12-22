# github-oss-dd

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
- 关键词：`github-oss-dd`、`supply-chain due diligence`、`dependency risk`、`license compliance`、`复用边界`、`资产索引`、`组合图谱`、`组合本体`、`Token 治理`、`全量 tarball 补采`、`四层重锁`、`独立模型审计`、`独立审计上下文隔离`、`可复用脚本沉淀`、`full-tarball recollect`、`full-tarball relock`、`four-layer relock`、`independent model audit`、`cap exception`、`raw_sparse_cap_exception`、`Apache-2.0`、`lachowkinman-bot`。

## 安装（ZCode）

```bash
# 复制到用户技能目录（任一发现路径均可）
cp -r . ~/.agents/skills/github-oss-dd/
```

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

规则与分级标准见 [`SKILL.md`](SKILL.md) 与 [`references/validation-rules.md`](references/validation-rules.md)；迭代机制见 [`references/iteration-rules.md`](references/iteration-rules.md)；持续运营、交接与工作流 review-revision 见 [`references/workflow-governance.md`](references/workflow-governance.md)；复用/组合本体契约与 Token 治理（v1.3，四层 `reuse_boundary` / `asset_index` / `composition_graph` / `token_governance`、单页四问、月度四层指标）见 [`references/reuse-graph-contract.md`](references/reuse-graph-contract.md)；可移植性与凭证边界见 [`references/portability.md`](references/portability.md)。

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
LICENSE                        Apache License 2.0 全文
NOTICE                         版权/作者/出处与署名要求（非作者分发或商用须注明出处与作者署名）
scripts/                       probe / collect_meta / static_scan / scan_deps
                               / crosscheck / present / eval_dd（stdlib-only）
                               + run_model_audit / build_compact_audit_packs / record_final_model_audits / check_relock_deliverables（v1.4 跨项目可复用）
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

## 版本

- v1.4.0（2026-12-23）——全量 tarball 补采 / 四层重锁 / 独立模型审计可复用脚本与契约（55/55 PASS）。
- v1.3.1（2026-12-18）——Apache-2.0 许可证、署名强调与 GitHub 检索元数据同步（47/47 PASS）。

见 `assets/CHANGELOG.md`。

许可：未随附开源许可前，仓库内容默认保留所有权利；引用规则与模板请标注来源。
