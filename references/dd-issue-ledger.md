# 尽调过程问题与解决方法经验沉淀（Issue Ledger）

本文件把真实增量尽调与技能迭代中识别的问题固化为可执行规则，供 `github-oss-dd` 后续
复用。每条包含：症状 → 根因 → 处理 → 落点脚本/规则 → 回归用例。版本：v1.6.0。

| ID | 症状 | 根因 | 处理 | 落点 | 回归用例 |
|---|---|---|---|---|---|
| INC-01 | 生命周期更新到新快照后，V2 四层构建报 `snapshot mismatch`，schema 校验报旧 snapshot 常量 | 策略/schema 中的 `snapshot_id` 常量仍锁定上一快照，未随生命周期更新重锁 | 按顺序 `lifecycle_run --update` → 重锁策略 snapshot（保留旧策略归档）→ 同步 schema const → 按 L1→L4 重建；确认 `--dry-run` 幂等 `actions=0` | `scripts/relock_v2_snapshot.py`；`workflow_v2/schemas/*.json`；`references/full-catalog-relock-audit.md` | V2 Phase 1 metadata/determinism；`X-01` |
| INC-02 | 新增仓库后最终验收/阶段门禁因计数不一致失败 | 评测/校验脚本硬编码旧目录计数（如 2,061 / 15,822 / 21,213 等），全量口径变化后基线漂移 | 每次增量后统一重算计数并更新脚本/校验器常量；用实际输出与基线逐项对齐；禁止只改报告不改门禁 | `evals/v2/run_v2_eval.py`、`scripts/validate_v2_*.py`、`scripts/run_reuse_graph_evals.py`、`evals/final_acceptance/run_acceptance.py` | 全部阶段门禁 + `run_evals.py` |
| INC-03 | 新追加 P1 批次输出 CSV 存在，但最终验收 E07 报 `not valid_complete` | 追加批次只生成批次与输出，未同步派发账本状态 | 每次新增 P1 批次后运行账本同步，检查 `valid_complete` 比例=100%，并把 `valid_rows/p1_ok` 写回 | `scripts/sync_p1_ledger.py`；`data/p1_dispatch_ledger.json`；`evals/final_acceptance/run_acceptance.py` E07 | 最终验收 E07；工作流 W01 |
| INC-04 | 重跑机械层后既有仓库 `collected_at_utc`/`mech_row_hash` 漂移，导致 P2 判断校验失败 | `enrich_dossiers.py` 全量重写 CSV 并刷新采集时间戳 | 先备份旧机械表；采集后只把新仓行追加到旧表尾部，逐字保持既有前缀；校验哈希与旧 P2 判断一致 | `scripts/merge_new_mechanical.py`；`scripts/enrich_dossiers.py`；`references/data-governance.md` | `validate_reuse.py`；`P2` 确定性复算 |
| INC-05 | 全量重跑 T0 采集会丢失“未触发”目录仓的 P2 仓级决策 | `collect_reuse_units.py` 只为触发仓重建 P2 批次；历史 `extra33` 仓不在触发集合 | 增量场景只采集新增仓的 full tarball，并以“保留既有 P2 批次 + 追加新仓”方式合并；同时保留非触发仓 P2 条目 | `scripts/merge_new_t0_repos.py`；`scripts/full_tarball_worker.py` | `validate_reuse.py` 单元/仓库计数闭包；`t0_p2_scope.json` |
| INC-06 | 下轮增量扫描后旧的新仓候选清单丢失 | `incremental_diligence.py` 每次覆盖 `new_candidates.json`；历史候选仅在 `verify_state.jsonl` 中 | 运行前归档旧候选文件；`verify_repos.py` 从状态文件重试未定案项；候选核验后写回状态并提升单元 | `scripts/incremental_diligence.py`；`scripts/verify_repos.py`；`scripts/promote_new_candidates.py` | 工作流 W01；`new_candidates` 归档 |
| INC-07 | 文件移动（图片换目录、压缩包改名）被 diff 计成大量新增/删除，疑似新仓 | 增量 diff 按路径/mtime；未区分内容资产与仓库单元 | 内容哈希去重 + 文件名解析；只对解析出的 owner/repo 新建单元；移动不产生重复尽调 | `scripts/incremental_diligence.py`；`data/incremental/bindings.csv` | 增量扫描 `content_dups` 与 `new_candidates` 计数 |
| INC-08 | 交接/签核快照滞后导致工作流 review 与 GOAL 聚合失败 | 报告、HANDOFF、签核仍绑定旧 snapshot，样本未重校验 | 逐行校验 30+30 样本字段与当前 assessment/claims 一致后由授权复核程序刷新签核快照（不得伪造人工签核）；同步 HANDOFF 最新 section 并刷新交接快照 | `scripts/signoff_review.py`；`scripts/handoff_snapshot.py`；`references/workflow-governance.md` | W05/W06；`goal_eval` G03/G04 |
| INC-09 | V2 Phase 2/3/4/5 级联失败，报 `old_artifacts_integrity` | 派生报告（复盘索引、阶段 eval 报告）未随新目录重建，产生旧计数引用 | 按依赖顺序重建：目录/claims/assess/复盘索引 → token before/after 质量标记 → Phase 1–5 报告；再跑七组门禁 | `scripts/build_project_catalog.py`、`scripts/assess_projects.py`、`scripts/build_retrospective_report.py`、`scripts/build_token_before_after.py` | V2 Phase 2–5；`EVALS_REUSE_GRAPH` |
| INC-10 | Token before/after `quality_ok=false`，但降幅仍为 97.79% | 质量门引用 Phase 1–3 报告旧结果（含 FAIL）；只重算降幅未重算质量检查 | 先确保 Phase 1–3 PASS，再重建 token before/after 报告；确定性复跑两次检查逐字节一致 | `scripts/build_token_before_after.py`；`scripts/validate_v2_token.py` | `E-P4-04`；`E-P5-03` |
| INC-11 | 目标机无第三方模型或免费模型限额/工具策略拒绝，独立审计不可用 | 依赖外部模型服务，存在隐私/网络/额度/不可用风险 | 降级为本地确定性审计 L1/L2：`local_audit.py --selftest/--benchmark` + 规则/ hooks + 合成基准（precision/recall/F1/FPR）+ review packet；明确标注「本地确定性审计（L1/L2）· 未达独立审计强度」，不伪造第三方 PASS | `scripts/local_audit.py`；`rules/local_audit_rules.json`；`hooks/pre-commit`；`references/local-audit-no-third-party.md` | `X-01`..`X-06`；`local_audit.py --selftest/--benchmark` |
| INC-12 | 不可信仓库文本可能含指令覆盖短语或误把密钥写入报告 | 尽调材料来自不可信仓库；若把原文/匹配值写入产物会泄密或被注入影响 | 本地审计对注入短语/密钥/敏感文件名做规则扫描；匹配值仅存 `match_sha256[:16]` 并标 `redacted=true`；详情只写脱敏值与路径行号；默认只读不执行目标代码 | `scripts/local_audit.py`（`LA-02`/`LA-03`/`LA-04`）；`rules/local_audit_rules.json` | `X-03` 脱敏/注入/敏感文件断言；`--selftest` |
| INC-13 | 版权/合规风险：大段第三方源码、README 全文、图片素材或密钥被误提交到技能仓库/发布包 | 缺少发布边界与版权提示扫描；本地审计报告可能回显原文；打包未排除输出目录 | 技能仓库仅保留原创脚本/文档与最小公开元数据夹具；不打包第三方全文/图片；`.gitignore` 排除审计输出/缓存；发布前跑本地审计 + 版权提示人工复核（`LA-05`）；保留 `LICENSE`/`NOTICE` 与署名；收到权利通知立即下架替换 | `LICENSE`、`NOTICE`、`.gitignore`、`scripts/local_audit.py`（`LA-05`）；README 合规声明 | `X-05` 双语 README；发布前本地自审 PASS/WARN 可解释 |

## 回归映射（必须保持）

- 修复 INC-01/02/05/08/09/10 后，重跑 `final_acceptance --with-selftests`、V2 Phase 1–5、`EVALS_REUSE_GRAPH`、`goal_eval`、`workflow_review`、`workflow_eval` 全部 PASS。
- 修复 INC-11/12 后，`python -I scripts/local_audit.py --selftest` 与 `--benchmark` 全 PASS；`evals/run_evals.py` 含 `X-01`..`X-06` 全 PASS。
- 任何新问题必须追加一条 `INC-NN`，附根因、处理、落点与回归用例；无回测不得合入（见 `iteration-rules.md`）。
