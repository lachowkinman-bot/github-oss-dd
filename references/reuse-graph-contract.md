# 复用 / 组合本体契约（reuse-graph contract，v1.3）

本契约定义 `github-oss-dd` 如何在不重复全量尽调的前提下，消费上游尽调产出的**四层**结构化结果，
并以“一眼看懂”的展示层回答单仓四问。契约由确定性脚本与 Evals 守护；技能只读取产出、不重建阈值、不伪造结论。

## 1. 四层模型（每层独立策略 + 独立校验 + 独立门禁）

| 层 | 标识 | 策略版本 | 产物（只读输入） | 用途 |
|---|---|---|---|---|
| L1 复用边界 | `reuse_boundary` | `reuse_boundary_policy v1.1` | `data/reuse_boundary.jsonl` / `data/reuse_boundary_stats.json` | 许可 → 复用决策的确定性矩阵（不调用 LLM 替代法律边界） |
| L2 资产索引 | `asset_index` | `asset_index_policy v1.1` | `data/asset_index.jsonl` / `data/asset_repo_summary.csv` / `data/no_asset_evidence.jsonl` | 脚本可验证资产（类型/路径/入口/证据等级/复用决策） |
| L3 能力本体与组合图 | `composition_graph` | `ontology_edge_policy v1.1` | `data/composition_graph.json` / `data/composition_recipes.json` / `data/ontology_stats.json` | 节点、边、13 个生产交付配方（槽位/候选/许可约束） |
| L4 Token 治理 | `token_governance` | `token_governance_policy v1.0` | `data/token_queue.jsonl` / `data/token_ledger.jsonl` / `data/token_before_after_report.json` | 低置信队列路由、预算、缓存、台账与 before/after 门 |

四层的共同红线：**脚本做确定性工作；LLM 只处理白名单低置信语义且必须过 Token 台账**。
**不得全量重跑 LLM 生成目录/卡片**（也不得全量重跑 1,600 仓文案）；旧产物只读不覆盖，策略升版保留旧版本。

## 2. 证据与 fail-closed

- 每条结论必须带 `evidence_refs`（可回查字符串数组），引用格式：`catalog:<full_name>#<字段>=<值>`、
  `boundary:<full_name>#code_reuse_decision=<值>`、`taxonomy:...`、`policy:...`、`edge:<edge_id>`、
  `recipe:<recipe_id>`、`no_asset:<full_name>#asset_status=no_asset_evidence` 或源数据文件切片引用。
- 规则所需字段缺失或不可判定：**fail-closed** —— 写 `NOT_COLLECTED(原因)` / `needs_review` /
  `UNKNOWN`，不猜测、不降级为“安全/可商用”。空 `evidence_refs` 视为无效结论。
- 无脚本可验证资产信号的仓：显式 `no_asset_evidence`（不编造资产）；85 仓示例规则 `AI-NA01`。
- 展示层/问答不引入新事实：所有回答只能来自四层字段与证据；无互补候选写「未检出」，不得补造。

## 3. 复用边界（L1）语义

- 复用决策枚举：`direct_commercial` / `derivative_with_obligations` / `reference_only` / `blocked` / `needs_review`。
- 禁止路径：非 permissive / 非整仓 / 存在上限风险等不得输出 `direct_commercial`（违规数必须为 0）。
- `use_context` 默认 `commercial_closed`；变更口径需策略新版本评审，不静默放宽。
- 每仓必须有 `decision_basis`（规则码 + 证据引用）、`license_obligations`、`commercial_use_allowed`、
  `confidence`、`review_required`。deep 单元可按单元级许可/上限输出更严格决策（在枚举内）。

## 4. 资产索引（L2）语义

- `asset_type` 枚举：`whole_repo`、`code_module`、`api_service`、`cli_tool`、`script_tool`、
  `agent_skill_prompt`、`architecture_pattern`、`runtime_flow`、`design_pattern`、`ui_template`、
  `dataset_model`、`deployment_unit`。
- `evidence_grade` 仅 `scripted_verified` / `deep_verified`；`semantic_inferred` 不得冒充已验证。
- 脚本资产（`scripted_verified`）的 `reuse_decision` 继承仓级复用边界；`deep_verified` 单元按其单元级
  许可/上限判定（允许更严格），但不得越出枚举。
- 无资产仓写 `no_asset_evidence`，不得用 LLM 补造路径/入口。

## 5. 组合图与配方（L3）语义

- 节点类型：Project / Capability / ReusableAsset / DeliverableRole / ProductionGraph；
  边类型：`PROVIDES` / `CONTAINS_ASSET` / `COMPLEMENTS` / `PART_OF_GRAPH`。
- 低置信互补边标 `COMPLEMENTS` + `review_status=pending`，**不得直接进入生产配方**；
  配方候选池仅 `direct_commercial` 与 `derivative_with_obligations`。
- 许可传播：`license_effect` 取值 `none` / `blocks_direct_delivery` / `reference_only` /
  `obligation_transfer`；配方候选 `blocked` / `reference_only` / `needs_review` 进入数必须为 0；
  `PART_OF_GRAPH` 边记录配方候选来源，`derivative_with_obligations` 必须履行义务传递（obligation_transfer）。
- 10–20 个生产交付配方，全部 `validated`，槽位 10–20 内、每槽候选 ≤3，可追溯到节点、角色、接口与证据。

## 6. Token 治理（L4）契约

- 确定性字段 LLM 调用数 = 0（计数/路径/入口/去重/目录/Schema 校验、许可判定、模板渲染一律脚本）。
- 白名单任务 `TG-ALLOW-01`..`TG-ALLOW-06`（asset_semantics / architecture_naming /
  runtime_flow_naming / edge_review / recipe_explanation / manual_deep_dive）；
  `TG-FORBID-04` 等禁止全量重跑 1,600 仓文案/目录/卡片。
- 预算：单次输入 ≤ 32,000 tokens；阶段调用 ≤ **500** 次；阶段总 tokens ≤ **8,000,000**；超限
  `deferred_budget` / `stop_and_report`，不得静默继续。
- 紧凑证据包：canonical JSON + sha256；缓存键 `p1.0|v1.0|<packet_hash>`；`cache` 命中记
  `cache_hit=true`、`model=cache`、0 tokens，不重复调用。
- 响应必须过 Schema / 枚举 / 证据校验：`reject_schema` / `reject_enum` / `reject_evidence` /
  `reject_budget` → 回退 `needs_review`，**不写缓存**；所有调用逐行写入 Token 台账。
- before/after 门：50 仓黄金集 token 降幅 ≥ 60%（实测 199,388 → 13,295 tokens，降幅 93.33%），
  质量指标不得下降；before/after 与账本必须可复现。

## 7. 展示层：单页四问

单页查询入口 `deliverables/v2/query.html` + `repo_views.jsonl` / `repo_views.js` 对任意仓提供四问：

1. **功能**：一句话定位 + 核心功能 + 领域/能力ID（`catalog:` 证据）。
2. **可复用资产**：资产清单（类型/路径/入口/证据等级/复用决策）或显式 `no_asset_evidence`。
3. **复用边界**：复用决策 + 规则码 + confidence + 可商用 + 许可与义务 + 证据引用。
4. **组合接口 / 互补推荐**：输入/输出接口 + `COMPLEMENTS` 互补候选（pending 复核）+ 进入的配方槽位。

展示层不打开 README 即可回答；旧产物（一页纸/矩阵/卡片/选型索引/旧 HTML）只读不覆盖。

## 8. 校验、Loop 与月度四层指标

- 每阶段门禁 PASS 才进入下一阶段，并追加 Loop Card（before/after、失败样本、规则变更、decision）。
- 七组门禁 `EVALS_REUSE_GRAPH.md`：覆盖、fail-closed、证据、图边、许可传播、token、展示 —— 全 PASS。
- **月度**复盘固定审四层指标：资产覆盖率、边界误判与 `needs_review` 积压、边 precision 与 pending、
  **token/仓** 与预算用量、人工复核积压；人工签核不得伪造，禁止用 LLM 自动替代签核。
- 增量任务只处理变化的 repo/asset/edge；幂等复跑 `actions=0`，增量不重算全量。

## 9. 与单仓八阶段的衔接

- 单仓八阶段仍由 `probe → collect_meta → static_scan → scan_deps → crosscheck → present → eval_dd` 完成，
  单仓结论只对快照时点负责；本契约不改变任何既有阈值。
- 当用户问复用边界、资产索引、组合图/组合本体/本体图谱、互补推荐、token 治理，或要求全盘/组合问答时，
  先读取本契约与上游四层产物，按 §7 四问输出；不得用 README 重算替代结构化证据。
- 技能迭代走 `evals/` 闭环（用例 → RED → 最小修改 → GREEN → CHANGELOG → 升版打 tag 推送）。
