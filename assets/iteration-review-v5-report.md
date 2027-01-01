# Iteration Review v5 Report — github-oss-dd v1.7.0（五维选型证据包）

## 1. 基线与范围

- 基线：v1.6.0（commit `9ae98d16d9ad5c187c3467a43510a832bf27fd61`），实测见 `assets/iteration-review-v5-baseline.md`：evals 77/77、local_audit selftest 15/15、benchmark 1.0/1.0/1.0/1.0/FPR 0.0、eval_dd 8/8、workflow_review 7/7。
- 目标：新增五维尽调选型证据包；保持旧八阶段、旧 CLI/字段/退出码与 local_audit 基准不变。

## 2. 测试与 benchmark（基线 vs 迭代后）

| 项目 | v1.6.0 基线 | v1.7.0 迭代后 |
|---|---|---|
| evals | 77/77（schema 1.7，触发词 80） | **95/95 PASS**（schema 1.8，触发词 84） |
| selection_scan selftest | 无脚本 | **16/16 PASS** |
| selection_scan benchmark | 无脚本 | **PASS** precision=1.0000 recall=1.0000 f1=1.0000 fpr=0.0000 claim_f1=1.0000（合成夹具） |
| collect_selection selftest | 无脚本 | **12/12 PASS** |
| local_audit selftest | 15/15 PASS | **15/15 PASS**（不退化） |
| local_audit benchmark | precision/recall/f1/accuracy=1.0000 fpr=0.0000 | **同基线**（不退化；未加入 DD 夹具） |
| eval_dd | E1–E8 8/8 | E1–E8 8/8；`--selection` 追加 S1–S7（15/15） |
| workflow_review | 7/7 pass | **7/7 PASS**（阈值升至 95/84，含 v1.7 产物） |
| check_relock selftest | PASS | **PASS** |

新增 18 个 evals：`T-POS-27..30`（4 触发）、`Q-S01..S12`（12 契约/机械）、`S-01`（eval_dd --selection 门禁正反例）、`V-10`（发布证据）。夹具为原创合成仓库（clean、许可证/CLA/附加条款、负面评估证据、partial 快照、中文别名、issue 否定/PR、脱敏）。

## 3. 五维落地

- 维度 1：`license_evidence` + `DD-LIC-001..004`；根 LICENSE/README/包元数据/API/子目录多源比较；CLA/DCO；附加条款；标准许可证防误报；单仓 `cross_snapshot_variant_check=not_assessed(single_snapshot_scope)`。
- 维度 2：`claim_evidence` 四态 `supported/partial/not_evidenced/not_assessable`，`match_score` + 命中证据 + 弱线索；无 `confidence`；`not_evidenced` 固定待人工确认措辞。
- 维度 3：`eval_evidence_presence`（无 `assessment_maturity`/`none` 枚举）；完整/部分门控；显式负面标记与阈值比较 → `DD-EVAL-002`；裸指标 `not_interpretable`。
- 维度 4：`readiness_signals`（SECURITY 渠道、CODEOWNERS 弱信号、SemVer 窗口事实、issue 分桶/否定/PR 排除/截断）与维护者健康度分离；无“就绪/稳定”结论。
- 维度 5：`fit_inputs` 六组字段 + `fit_conclusion=not_provided`；缺项 `DD-FIT-001`（INFO）；`eval_evidence_presence_ref` 引用维度 3。

## 4. 关键安全/契约检查

- 分析器 import 图无网络/子进程模块；`network_used=false`、`executed_target_code=false`；同快照重复运行 `deterministic_sha256` 一致。
- 新增 `DD-*` 规则无自动 RED；finding 统一 `rule_id/severity/evidence[{path,line,ref}]/reason/human_review_required=true`。
- `partial` 快照不产生缺失固定句、`not_found`、`not_evidenced` 或 `DD-EVAL-001/DD-LIC-001/DD-PROD-001` 缺失类 finding。
- 摘录 ≤160 字符并脱敏；真实 `.env` 不解析。
- 旧快照无 `selection_snapshot`：`selection_scan.py` 输出 `not_collected` 并退出 2；`present.py`/`eval_dd.py` 旧行为不变；`static_scan.py` 对新快照 `network_used=false`。

## 5. 兼容性与回滚

- 旧 `scan.json/cross.json` 字段、`eval_dd.py` 无 `--selection` 行为、`local_audit.py` 基准均不变；`static_scan.py` 增加 `network_used` 布尔字段与快照优先读取。
- 回滚点为 `v1.6.0` tag/commit；旧版发布产物只读保留。

## 6. 未解决风险

1. 宣称匹配是低成本词法启发式，存在同义改写漏配与偶发同名误配；低匹配只作待人工确认。
2. 许可证/CLA/附加条款输出不是法律意见，标准模板排除仍可能误报/漏报，需法务确认。
3. issue 关键词桶与否定句排除是候选线索，不等于已确认缺陷；截断窗口不是总体。
4. 合成 benchmark 1.0 不代表真实世界准确率；真实仓库效果需用户按 `assets/selection-pilot-review-template.md` 在外部试点（当前 `pending`）。
5. 本地完整档若需全链离线，`scan_deps.py` 仍需显式 `--no-net`（既有契约未改）。
6. 单仓模式不评估同名多仓许可证变体；跨快照比较仅在批量/组合快照可用。

## 7. 审计等级

L1 确定性自审 / 本地确定性审计（无第三方模型复核）；未伪造 L2 人工签核、L3 独立模型审计或真实试点结果。
