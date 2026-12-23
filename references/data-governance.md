# 工作区数据治理策略（data governance）

本契约定义 `github-oss-dd` 在目标项目工作区内的数据分层、缓存、索引、增量、快照、迁移、清理、血缘与回滚规则。目标：**原始证据只读，派生数据可重建，不污染工作区；布局变化不破坏 `--base` 契约；旧产物只读兼容**。

## 1. 数据分层与所有权

| 层 | 内容示例 | 读写属性 | 可重建 | 说明 |
|---|---|---|---|---|
| 原始证据层 | `data/dossier_*`、`data/raw/`、GitHub 快照、下载 tarball 结果、`data/full_collect/full_tarball/*.json`、审计原始模型输出 | **只读**；采集只追加/新快照 | 否（需重新采集；不可覆盖历史） | 不得用派生结果回写原始证据；工具/模型不得伪造 |
| 派生数据层 | `data/reuse_units.csv`、`data/asset_index.jsonl`、`data/composition_graph.json`、`data/token_*`、`deliverables/v2/` | 可重建；带来源与指纹 | 是 | 确定性脚本重建；旧版只读保留 |
| 索引层 | `data/project_catalog.csv`、`data/reuse_mechanical.csv`、证据引用索引、`evals/cases.json` | 由脚本生成/校验 | 是 | 主键明确（如 `repo_id` / `full_name`），与源数据可核对 |
| 缓存层 | `__pycache__`、probe 缓存、token response/cache、临时分片 | 可清理 | 是 | 永不作为结论证据；清理不影响原始证据与交付 |
| 发布/审计层 | `audit/`、`assets/CHANGELOG.md`、`HANDOFF.md`、review packet、release notes、checksum | 追加/版本化 | 否（审计留痕） | 禁止覆盖旧版本；回滚以 tag/快照恢复 |

## 2. 缓存与索引

- **缓存**：probe 缓存按“技能目录 + PATH 摘要”隔离，TTL 600s；token cache 键包含 prompt/schema/packet hash；`cache_hit` 0 token；缓存只用于加速/复现，不替代 `evidence_refs`。可随时清理（`清理` 仅清缓存/临时/`__pycache__`，不得清原始证据）。
- **索引**：所有索引必须可由原始证据 + 确定性脚本重建，并记录 `snapshot_id` / 输入哈希 / 生成版本；禁止仅存在于手工维护的索引。
- **血缘**：每条结论/资产/边/配方/视图都带 `evidence_refs`；派生文件记录输入文件或输入哈希（`*_stats.json`、`state.input_fingerprint`、`mech_row_hash`）；审计包仅引用带证据断言。

## 3. 增量更新

- 以内容分片哈希（如 `repo_input_hashes`）判断变更，只重算变化仓；无变化复跑必须 **`actions=0`**、不重写展示文件、不改变产物哈希。
- 增量只处理变化项，不重算全量 LLM；确定性字段 LLM=0；新增/删除/改名走生命周期事件并留痕。
- 每层通过 validator、determinism、baseline 三段门禁；旧产物只读兼容，不覆盖。

## 4. 快照与时间一致性

- 快照以 `snapshot_id` 固定（如 `S20261222122656`），仓库级绑定 `snapshot_sha` / `as_of`；结论只对快照时点负责。
- 生命周期状态/事件与派生层必须绑定同一 `snapshot_id`；重锁时先更新 lifecycle，再重建依赖 `lifecycle_state.generated_at` 的 L1（boundary）及下游，否则 metadata_consistency 会失败。
- 历史快照只读保留；不得用旧快照报告冒充当前快照结果。

## 5. `schema_version` 与迁移

- 字段新增/说明修补且向后兼容 → 走补丁版（`v1.x.y`），不改变既有语义。
- 破坏性字段/语义变更 → **必须**附：`schema_version` 递增、迁移脚本（可 dry-run）、旧版只读消费路径、回滚步骤、回归用例，并在 `README.md` / `assets/CHANGELOG.md` 明示。
- 任务脚本与策略均版本化；变更一次只改一个判定字段/矩阵行；默认值变更必须走 evals 前后对比。
- 布局变化不得破坏 **`--base`** 契约：所有新脚本支持 `--base <project>`（默认当前目录），只读写 base 内相对路径，不写 base 之外、不依赖本机绝对路径；旧布局保持只读可消费。

## 6. 清理与保留

- 可清理：`__pycache__`、临时下载分片、过期 probe 缓存、重试临时文件；保留最近一次运行日志用于审计。
- 不可清理/不可覆盖：原始证据、旧快照、已发布 tag 对应代码、审计原始输出、旧版策略、`assets/CHANGELOG.md` 历史记录。
- 清理脚本必须先 dry-run 列出清单并排除只读层；清理前后不改变产物哈希与证据链。

## 7. 回滚

- 代码/技能回滚：以不可变 git tag（如 `v1.4.0`）恢复到上一版，旧版只读保留；CHANGELOG 记录回滚原因、影响指标与差异。
- 数据回滚：以 snapshot 备份/确定性重建从原始证据重放派生层；不得手工改报告文字。
- 触发回滚：命中率下降、误报率/漏报率上升、eval 通过率 <100%、证据链断裂、token 超预算或审计 verdict 非 PASS。
- 回滚后重跑：`evals/run_evals.py`、`scripts/eval_dd.py`、`scripts/workflow_review.py`、`scripts/check_relock_deliverables.py` 全 PASS 才可重新发布。
