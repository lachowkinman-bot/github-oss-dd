# 全量目录重锁与独立模型审计契约（full-catalog relock & independent model audit，v1.4）

本契约补充 `reuse-graph-contract.md`，用于**全量目录仓（千仓级）**的代码级 T0/P2 补采、V2 四层重锁、Token 治理和独立第三方模型审计，确保其他用户下载安装 `github-oss-dd` 后，在目标机按同一流程可复现同等质量的尽调交付。所有步骤 fail-closed（缺证据/缺字段/超限/模型不可用一律显式记录，不猜测、不伪造）。

## 1. 适用范围与不变量

- 适用于全量目录/组合模式；单仓八阶段阈值不变。
- `use_context` 默认 `commercial_closed`（变更需策略评审）。
- 不执行不可信仓库代码；只下载 tarball / GitHub tree / raw 文件做静态抽取；解包拒绝绝对路径、`..`、多根，并跳过 symlink / hardlink / device 条目（显式记录）。
- 每条结论带 `evidence_refs`；证据中没有的写 `NOT_COLLECTED(原因)` / `needs_review` / `UNKNOWN`。
- 任何“完整 tarball 成功”“live LLM 调用”“独立模型 PASS”必须来自真实产物；不可用模型、受限仓、deterministic fixture 必须显式标注。
- 旧产物只读兼容；策略/快照升级保留旧版本与版本记录。

## 2. 全量 tarball 补采（full tarball recollection）

1. **分类**：对尚未完整采集的仓库按 T0 合约上限分类：GitHub source tree ≤ **200MB** 且 blob 文件数 ≤ **20,000** 视为可完整采集；超过上限或 404/不可用进入显式例外清单。
2. **下载与静态抽取**：对可采仓下载完整 tarball 并安全解包抽取；单个结果记录 `full_ok` / `err` / `full_name`。失败可低并发重试；重命名仓用 default branch fallback；404 保留真实错误。
3. **合并**：`full_ok` 结果替换旧 `raw_sparse` 选文件采集；与原有 `tarball_static` 仓合并；原先因 `collect_status` 或 forms 未触发的目录仓一并纳入 P2。
4. **例外标注（不得冒充完整 tarball）**：
   - 超过 200MB / 20,000 文件上限的仓保留已选文件静态采集时，单元 `unit_scan_mode = raw_sparse_cap_exception`，并在 `*_over_cap_exceptions.json` 写 `tree_bytes` / `blob_files` / 原因；
   - 404/不可用或超限且 0 单元仓写入例外清单（0 单元）；
   - 零代码仓即使 tarball 成功也允许 0 单元，单独计入仓数核算；
   - 例：`2,061 = 1,889 个 tarball_static 单元覆盖仓 + 171 个显式例外仓 + 1 个零代码 tarball 成功仓`；不得把 147 个 `raw_sparse_cap_exception` 仓描述为完整 tarball。
5. **P2 确定性判断**：按政策生成单元级/仓级决策（无 LLM 调用），写 `reuse_units.csv` / `reuse_unit_decisions.csv` / `reusability_matrix.csv` 与批次隔离文件；`validate_reuse.py` 必须达 `quarantine=0 / downgraded=0`。
6. **范围标记**：写 `data/t0_p2_scope.json`：`scope=full_catalog_all_triggered`、`status=complete`、`units`、`p2_unit_decisions`、`repo_decisions`、采集组成与例外数量。
7. 参考基准（2026-12-23 快照 `S20261222122656`，非其他目录硬门槛）：2,061 仓 / 15,822 单元 / 2,061 仓决策 / 全量 tarball 成功 1,890（原 701 + 本轮 1,189）/ 147 个 `raw_sparse_cap_exception` 仓 976 单元 + 24 个超限/404 0 单元仓。

## 3. V2 四层重锁（four-layer relock）

标准顺序（严格按序，每层有 validator + determinism + baseline 回归）：

```text
lifecycle_run --update --snapshot-id <SNAP>
  → build_reuse_boundary (L1 reuse_boundary)
  → build_asset_index (L2 asset_index)
  → build_composition_graph (L3 composition_graph / recipes)
  → token_router → build_token_pilot_fixture → record_token_ledger --ingest → build_token_before_after (L4 token_governance)
  → render_v2_views → 展示层单页四问 + query.html
  → prepare_phase5_review → EVALS_REUSE_GRAPH 七组门禁
```

**关键时序（易错点）**：L1 的 `created_at` 取 `lifecycle_state.generated_at`。若刚运行 `lifecycle_run.py --update`，必须先重建 boundary，再重建下游；否则 Phase 1 metadata 校验会全量报 `metadata_consistency` 不一致、determinism 失败。重建后 `lifecycle_run --update --dry-run` 必须 `actions=0`。

- L1：`reuse_boundary_policy`（v1.2 当前）+ `rule_code_dictionary.md`；决策枚举 `direct_commercial` / `derivative_with_obligations` / `reference_only` / `blocked` / `needs_review`，禁止路径违规=0。
- L2：`asset_index_policy`（v1.2 当前）；资产证据等级仅 `scripted_verified` / `deep_verified`；无资产仓显式 `no_asset_evidence`；示例基准：21,213 资产 / 2,053 indexed + 8 no_asset / scripted 5,391 + deep 15,822。
- L3：`ontology_edge_policy`（v1.2 当前）；节点 Project/Capability/ReusableAsset/DeliverableRole/ProductionGraph；边 PROVIDES/CONTAINS_ASSET/COMPLEMENTS(pending)/PART_OF_GRAPH；13 个生产配方 validated，候选仅 direct_commercial + derivative_with_obligations（示例 156 + 4），blocked/reference_only/needs_review=0；示例基准 23,348 节点 / 37,610 边。
- L4：`token_governance_policy`（v1.1 当前：单次 ≤32,000 tokens / 单阶段 ≤500 次 / ≤8,000,000 tokens；工作流总额 2,000 次 / 24,000,000 tokens）；超限 `deferred_budget` 不得静默继续；确定性字段 LLM 调用=0；台账缓存键 + `reject_enum` 未入缓存；before/after 降幅 ≥60% 且可复现（报告逐字节一致）。
- 展示层：`deliverables/v2/repo_views.jsonl` 覆盖全部目录仓四问（功能 / 可复用资产 / 复用边界 / 组合接口与互补推荐），`query.html` 离线无 `http(s)`/`fetch(` 依赖；全量构建后执行 `--incremental` 留 `last_run.actions=0` 且不重写展示文件。
- 示例基准：队列 1,212（routed 500 / deferred 712；估算 169,560 tokens = 预算 2.12%）；before/after 199,678→4,420（97.79%）；台账 4 行（live 3 / 1,235 tokens，cache 1 行 0 tokens，reject_enum 1）。

## 4. Token pilot fixture（确定性、非 live LLM）

- `build_token_pilot_fixture.py` 从当前 routed 队列生成 4 条 `pilot-fixture` 调用（1 条 `reject_enum`、2 条 pass、1 条 cache_hit），`record_token_ledger.py --ingest` 写入台账。
- 必须明确标注 `pilot-fixture`；不得把台账“live 3”理解为真实 LLM 调用；before/after 的 `deterministic_fields_llm_calls=0` 与质量门为硬要求。
- 如确需真实 LLM pilot，须按策略路由、预算与 schema 校验调用并保存响应；不得将 fixture 冒充 live。

## 5. 独立模型审计（independent model audit，上下文隔离）

**隔离原则**：每个“模型 × 审计包”独立调用，不传主任务上下文；模型只读取 `audit/` 下的审计包文件（`opencode run -m <model> ... -f <pack>`）。审计包内只放断言、`computed_check` 与可回查证据；审计后不得修改已审计 pack 而不重跑模型审计。

### 审计包清单（参考基准）

| 包 | 断言 | 通过阈值 |
|---|---|---:|
| `audit/pack_edge.md` | ES-01..ES-30 边精度 | ≥27/30 且 VERDICT PASS（共识≥0.90） |
| `audit/pack_recipe.md` | RG-001..RG-013 配方 | 13/13 PASS |
| `audit/pack_token.md` | TQ-01..TQ-10 Token 治理 | ≥9/10 且 VERDICT PASS |
| `audit/pack_phase5.md` | FR-01..FR-12 最终交付 | ≥11/12 且 VERDICT PASS |
| `audit/final_assertions_compact.md` | FA-01..FA-20 最终审计 | ≥19/20 且 VERDICT PASS |
| `audit/semantic_compact.md` | SV-01..SV-08 四问语义 | ≥7/8 且 SEMANTIC_VERDICT PASS |
| `audit/resolution_audit_pack.md` | RA-01..RA-50 未解析处置 | ≥47/50 且 VERDICT PASS |
| `audit/pack_goal_final.md` | GF-01..GF-08 最终版 GOAL 规划 + 可复用脚本沉淀 | ≥7/8 且 VERDICT PASS |

### 执行步骤

1. 生成审计包：`build_current_review_packs.py`（edge/recipe/token/phase5）、`build_final_audit_pack.py` + `build_semantic_audit_section.py`（FA/SV 全量）、`build_compact_audit_packs.py --base .`（紧凑 FA/SV 包）、`build_audit_packs.py`（resolution）、`build_goal_plan_audit_pack.py`（GF）。
2. 至少选两个**实际可用**的独立模型（如 `opencode/subq-savant-1.4-free`、`opencode/nemotron-3.5-lightning-free`；其他如 Mimo/Hy4/DeepSeek free 可能触发 free usage limit，Flint 可能强制调用工具被拒）。先 `--dry-run` 检查隔离命令：
   ```bash
   python -I scripts/run_model_audit.py --base . --model opencode/subq-savant-1.4-free \
     --pack audit/pack_edge.md --out data/v2_model_reviews/final/edge_subq.txt --dry-run
   ```
3. 逐包逐模型调用并保存原始输出；不可用模型记录 unavailable，不得伪造 PASS。
4. 用 `record_final_model_audits.py --base .` 解析原始输出（兼容行式/合并行/列表/表格格式），写 `v2_*_results.json`、`goal_plan_audit_results.json` 与 `final_audit_verdict.json`；`overall_verdict` 必须 `PASS`。
5. 语义包更新后必须重跑语义模型审计；如本次出现 `7/8 PASS` 等差异，如实记录模型、缺口与阈值结论。
6. 参考基准（2026-12-23）：SubQ + Nemotron 完成 edge 30/30+30/30、recipe 13/13+13/13、token 10/10+10/10、phase5 12/12+12/12、FA 20/20+20/20、SV 7/8+7/8 PASS、resolution 49/50+50/50 PASS、GF 8/8+8/8 PASS；overall PASS。

## 6. 最终门禁、GOAL 最终版规划与交接

```bash
# 全量门禁（Phase 1/2/3/4/5 可先 no-baseline 迭代，最终全量带 baseline）
python -I evals/v2/run_v2_eval.py --phase 1 --no-baseline   # …依次 2..5
python -I scripts/run_reuse_graph_evals.py                  # 7/7 PASS (35/35 检查)
python -I evals/final_acceptance/run_acceptance.py --with-selftests   # 期望 36/36 PASS
python -I evals/goal/run_goal_eval.py                       # 期望 8/8 GOAL_ACHIEVED
python -I evals/workflow/run_workflow_eval.py               # 期望 14/14 PASS
python -I scripts/handoff_snapshot.py                       # 交接快照 + 交接日志追加
python -I scripts/workflow_review.py                        # 期望 7/7 PASS gaps=0
# 交付完整性自检（本技能分发脚本）
python -I scripts/check_relock_deliverables.py --base .
```

- **GOAL 最终版规划**：`WORKFLOW_V2_PLAN.md` 头部明确 `最终版（v3.0-final）`、当前范围（如 2,061 仓 / 快照）、`§11 最终版 GOAL 规划`（最终数据口径、验收闭环、独立审计、可复用脚本、残余限制、复评条件）与版本记录；`workflow_v2/PHASE_STATE.json` 标记 `plan_version`、`goal_state=COMPLETED`（或等价机制）与 `goal_status`。
- **历史口径不得冒充**：旧 1,600/2,028/13,890/raw_sparse 等数字必须标为历史，最终验收以当前快照和当前报告为准。
- **残余限制**：171 类受限仓/404/零代码、pilot-fixture、模型不可用、22 个无法核验项目待补等必须显式保留在报告/HANDOFF/`open_items`。
- 交付验证：`check_relock_deliverables.py` 检查 P2 范围闭合、校验零隔离、V2 Phase 1–5、四问展示与离线 query、Token before/after、final acceptance、GOAL_ACHIEVED、EVALS_REUSE_GRAPH、workflow review、独立模型审计 verdict、报告/交接快照一致性；全 PASS 才可宣称完成。

## 7. 本技能分发的可复用脚本与配套脚本

本技能 `scripts/` 内可直接跨项目运行（stdlib-only，`--base` 指向目标项目根）：

| 脚本 | 作用 |
|---|---|
| `scripts/run_model_audit.py` | 隔离调用独立模型（不传主任务上下文）；`--dry-run` 输出命令；Windows 自动解析 `opencode.cmd` |
| `scripts/build_compact_audit_packs.py` | 从全量 FA/SV pack 与 semantic sample 生成紧凑审计包 |
| `scripts/record_final_model_audits.py` | 解析所有原始模型输出并写结果 JSON；`--selftest` 验证行式/合并行/列表/表格解析；包含 GF 规划审计 |
| `scripts/check_relock_deliverables.py` | 校验重锁交付完整性与 fail-closed 不变量；`--selftest` 验证有效情况通过、隔离情况被检测 |

全量采集/重锁流水线配套脚本（若目标项目已有同名脚本可直接复用；否则按参考流程实现等价脚本并保持相同的输出契约）：`full_tarball_worker.py`、`full_tarball_shard_worker.py`、`classify_tarball_cap_exceptions.py`、`merge_full_tarball.py`、`fill_p2_deterministic.py`、`validate_reuse.py`、`build_reuse_boundary.py`、`build_asset_index.py`、`build_composition_graph.py`、`token_router.py`、`build_token_pilot_fixture.py`、`record_token_ledger.py`、`build_token_before_after.py`、`render_v2_views.py`、`build_current_review_packs.py`、`build_final_audit_pack.py`、`build_semantic_audit_section.py`、`build_goal_plan_audit_pack.py`、`handoff_snapshot.py`、`workflow_review.py`。

安装/复现最短路径：

```bash
cp -r github-oss-dd ~/.agents/skills/github-oss-dd
python ~/.agents/skills/github-oss-dd/scripts/probe.py --json
# 在目标项目根（已有 data/ + deliverables/ + audit/ 布局）：
python -I ~/.agents/skills/github-oss-dd/scripts/check_relock_deliverables.py --base .
python -I ~/.agents/skills/github-oss-dd/scripts/build_compact_audit_packs.py --base .
python -I ~/.agents/skills/github-oss-dd/scripts/record_final_model_audits.py --base .
```
