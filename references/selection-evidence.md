# 五维选型证据包（selection evidence pack，v1.7）

> 适用任务：单仓完整档的选型证据采集与离线分析；单仓快速档只做初筛并标 `not_run`。
> 分析阶段零网络、零 LLM、不执行目标代码。旧八阶段、旧字段、旧退出码保持兼容。

## 1. 流程与脚本

```text
collect_meta → collect_selection（唯一联网、只读 GitHub）
             → selection_snapshot/（manifest + files + api）
             → selection_scan（离线、stdlib-only）→ selection.json
             → present（追加摘要）+ eval_dd --selection（S1–S7）
```

- `scripts/collect_selection.py <快照目录> [--ref auto|tag|commit]`
  - `--ref auto`：最新非 prerelease tag，否则默认分支 head；不指定 `--ref` 时保持旧行为（使用快照 head）。
  - 在 200MB / 20,000 blob 上限内优先下载完整 tarball；安全解包（拒绝绝对路径/越界/符号链接）；超限或失败退回 Contents API 白名单文本并标 `partial`。
  - 同时冻结 open issues（排除 PR，分页至多 10 页，超出标 `truncated`）与 release 窗口（至多 100 条）。
  - 凭证仅来自 `$GH_TOKEN` / `$GITHUB_TOKEN` / gh keyring，不落盘。
- `scripts/selection_scan.py <快照目录>`
  - 只读 `selection_snapshot/`，无网络、无执行；产出 `selection.json`（`selection.v1`）。
  - `--selftest` 验证离线 import 图/确定性/门控；`--benchmark` 在标注合成夹具上输出规则与 claim 指标。
  - 清单缺失/损坏 → `snapshot_completeness=not_collected` 且退出码 2；有效报告退出码 0。

## 2. 完整性与 fail-closed

| completeness | 触发 | 允许 | 禁止 |
|---|---|---|---|
| `full` | 固定 SHA 的 tarball 成功；未发生会漏证据的截断；issues/releases API 成功且未截断 | 五维结果、缺失固定句、`not_evidenced` | 未检出写成“不存在/虚假” |
| `partial` | tarball 超限/失败后白名单回退；任何截断/API 失败 | 已见证据（matched/partial、已发现负面证据、已找到 SECURITY 等）并标范围 | 不写“无公开可复现评估数据”、不写 `not_evidenced`、不写 `not_found`/缺失类 finding |
| `not_collected` | 旧快照无 `selection_snapshot`、清单损坏 | 仅 `NOT_COLLECTED` 与限制 | 任何缺失结论 |

缺失类 finding 的证据指向 `selection_snapshot/manifest.json` 的具体行；`partial` 不产出此类 finding。

## 3. 五维模块

### 3.1 许可证事实 `license_evidence`

- 来源：根 LICENSE 实文、README 徽章/许可节、包元数据（`pyproject.toml`/`package.json`/`setup.py`/`setup.cfg`）、GitHub API SPDX、子目录 LICENSE；记录路径/行/摘要/规范化 ID。
- 规范化结果不一致 → `DD-LIC-002`（需法务确认，不裁定谁对）。
- 根 LICENSE 缺失/不可识别 → `DD-LIC-001`（INFO；缺失结论仅完整快照）。
- CLA/DCO 信号 → `DD-LIC-003`（INFO，需法务确认）。
- 附加条款关键词（Commons Clause、BUSL、Elastic License、SSPL、non-commercial、multi-tenant、SaaS 限制等）→ `DD-LIC-004`（WARN，需法务确认）；标准许可证模板排除通用词（如 Apache-2.0 自带 trademark/patent 不触发）。
- 输出 `cross_snapshot_variant_check=not_assessed(single_snapshot_scope)`；批量/组合模式可比较同名候选仓（`scope=cross_snapshot`）。
- 复用现有 `use_context`（默认 `commercial_closed`）许可分区事实；不输出友好度评分或法律意见。

### 3.2 功能宣称证据 `claim_evidence`

- 从根 README 抽取 H2/H3 功能标题、功能列表与强动词短语，跳过安装/许可/评估/FAQ 等非功能章节与代码块。
- 主证据语料：非文档源码路径/目录、函数/类/配置键等标识符（正则提取）与配置模板；测试/依赖仅作 `weak_hints`，不参与分数升级。
- 中文通过 `rules/selection_rules.json` 的双语别名表映射；无可用 token/仅泛词 → `not_assessable`（不进入待补证清单）；有 token 但匹配低于阈值且完整快照 → `not_evidenced`。
- 四态：`supported` / `partial` / `not_evidenced` / `not_assessable`；输出 `match_score`、命中证据、弱线索；不使用 `confidence`，不设 `contradicted`。
- `not_evidenced` → `DD-CLAIM-001`（WARN），固定措辞：“宣称存在但未找到明显实现路径，需人工确认”。
- `partial` 快照不产生 `not_evidenced`，低匹配转 `not_assessable(incomplete_snapshot)`。

### 3.3 评估证据存在性 `eval_evidence_presence`

- 只检查 `evals/`、`benchmarks/`、`eval*.py`、`*_eval*`、结果/评估文档/失败案例等路径，不运行评估。
- 状态字段：`assets` / `results` / `reproduction_materials` / `failure_cases` / `explicit_negative_evidence`；每个用 `state: present | not_found | not_collected` + 计数/证据；**不设 `none`、不使用 `assessment_maturity` 枚举或等级**。
- `not_found` 仅完整快照允许；`partial` 为 `not_collected`。
- 完整快照且无评估资产 → `DD-EVAL-001`（WARN）与固定句“无公开可复现评估数据，准确率不可验证”；有资产但缺数据规模/模型/配置/失败案例 → `DD-EVAL-001`（WARN，“准确率不可验证，需补证”）。
- 负面证据范围仅限评估相关文件、README 评估章节、CHANGELOG 评估相关行；只认显式失败标记词或可解析的 JSON/CSV/表格阈值比较，裸指标记 `not_interpretable`；命中 → `DD-EVAL-002`（WARN，需人工复核）。

### 3.4 生产就绪信号 `readiness_signals`

- 与现有维护者健康度（`scan.json`/`cross.json`）独立，不合并成总分。
- `security_policy`：根/`.github/`/`docs/` 的 SECURITY.md；安全邮箱、团队别名、`@handle`、Advisories 链接算专门渠道（不要求个人法定姓名）；缺政策或无渠道（仅完整快照）→ `DD-PROD-001`（WARN）。
- `codeowners`：`.github/CODEOWNERS`、根/`docs/` 仅所有权弱信号，不替代安全渠道。
- `releases`：最多 100 条窗口，SemVer 解析（允许 `v` 前缀）输出有效率、prerelease 比例、最新稳定 tag、0.x、age、major 变更、截断；仅事实，无稳定性结论。
- `issues`：冻结 open issues（排除 PR）；关键词桶 `critical_blocker` / `race_concurrency` / `data_loss_corruption` / `crash_availability`；紧邻否定词排除；按 issue 去重；有命中 → `DD-PROD-002`（WARN，每桶一条，附 issue 编号与冻结 JSON `path#line`）。关键词候选不等于已确认缺陷。
- `CODEOWNERS` 缺失不生成安全类 finding。

### 3.5 适配性输入 `fit_inputs`

- 仅声明型文件抽取：`data_scale_evidence`、`external_dependencies`、`runtime_requirements`、`license_commercial_constraints`、`documentation_claims_evidence`、`eval_evidence_presence_ref`、`fit_conclusion`。
- 每项带 `evidence_ref` / `detection_method`；缺项写 `not_detected_in_scanned_sources` / `not_collected`。
- `fit_conclusion` 永远为 `"not_provided"`；缺任一组输入 → `DD-FIT-001`（INFO，“适配性输入不完整，仅供讨论，不构成适配性结论”）。
- 不使用 `assessment_maturity` 字段；许可证事实只在维度 1 生成，其他模块引用不复制。

## 4. 规则矩阵（DEFAULT severity）

| rule_id | 维度 | 默认 | 含义 |
|---|---|---|---|
| `DD-LIC-001` | license | INFO | 根 LICENSE 缺失/无法识别 |
| `DD-LIC-002` | license | WARN | 许可证来源不一致（含批量同名候选） |
| `DD-LIC-003` | license | INFO | CLA/DCO 信号 |
| `DD-LIC-004` | license | WARN | 附加条款/限制性许可关键词 |
| `DD-CLAIM-001` | claims | WARN | 宣称低匹配，待人工确认 |
| `DD-EVAL-001` | evaluation | WARN | 无公开评估资产或复现信息不足 |
| `DD-EVAL-002` | evaluation | WARN | 显式负面评估证据/未达自报阈值 |
| `DD-PROD-001` | readiness | WARN | 安全政策/联系渠道缺失 |
| `DD-PROD-002` | readiness | WARN | issue 关键词桶候选命中 |
| `DD-FIT-001` | fit | INFO | 适配性输入不完整 |

- `DD-*` 在 v1.7.0 最高 WARN，不自动产生 RED。
- 所有 finding：`rule_id / severity / evidence[{path,line,ref}] / reason / human_review_required=true`（+ `dimension`、`subtype` 等）。
- 证据摘录 ≤160 字符并脱敏；真实 `.env` 不解析，仅登记文件名。

## 5. selection.json 与门禁

顶层：`schema_version=selection.v1`、`repo`、`head_sha`、`as_of`、`snapshot_id`、`snapshot_completeness`、`network_used=false`、`executed_target_code=false`、`rules{version,sha256}`、`modules{license_evidence,claim_evidence,eval_evidence_presence,readiness_signals,fit_inputs}`、`evidence_index`、`findings`、`gaps`、`dd_summary`、`limits`、`deterministic_sha256`。

- `dd_summary.dimensions` 固定五键 `license/claims/evaluation/readiness/fit`；每项 `{coverage: complete|limited|not_collected, finding_counts{RED,WARN,INFO}, gap_codes[]}`；`human_review_required` 与 `gaps`。
- `eval_dd.py <report.md> --selection <selection.json>` 追加 S1–S7：schema/模块、证据引用解析、完整性与缺失门控、禁止总评/适配结论词、离线标志/规则哈希、finding 形状、`dd_summary` 一致性。不带 `--selection` 时行为不变。
- 旧快照缺 `selection_snapshot`：`selection_scan.py` 输出 `not_collected`、退出码 2；旧流程不受影响。

## 6. 测试与基准

- `evals/run_evals.py`：v1.7.0 新增 18 用例（`T-POS-27..30`、`Q-S01..Q-S12`、`S-01`、`V-10`），目标 95/95。
- `selection_scan.py --selftest`：离线 import 图、摘要确定性、完整/部分/未采集门控、finding 形状、许可证规则。
- `selection_scan.py --benchmark`：合成夹具上输出 precision/recall/F1/FPR 与 claim 匹配指标；合成 100% 不代表真实世界准确率。
- `local_audit.py --benchmark` 保持既有安全/注入/版权规则基准，不加入 DD 夹具。
