# Iteration Review v6 Report — github-oss-dd v1.8.0（报告卡 + 详细报告 + 版本化增量报告）

## 1. 基线

v1.7.0 实测见 `assets/iteration-review-v6-baseline.md`：evals 95/95、selection_scan 16/16、collect_selection 12/12、local_audit 15/15 与 benchmark 1.0000/0.0000、eval_dd 8/8、workflow_review 7/7。v1.8.0 只读消费 `selection.json` 与既有 `scan/deps/cross`，不重写五维规则。

## 2. 测试与结果

| 项目 | v1.7.0 基线 | v1.8.0 迭代后 |
|---|---|---|
| evals | 95/95（schema 1.8，触发词 84） | **112/112 PASS**（schema 1.9，触发词 88） |
| report_compile selftest | 无 | **12/12 PASS** |
| collect_selection selftest | 12/12 | **12/12**（`--ref auto|tag|commit` 不变） |
| selection_scan selftest/benchmark | 16/16；1.0/0.0 | **同基线不退化** |
| local_audit selftest/benchmark | 15/15；1.0/0.0 | **同基线不退化** |
| eval_dd | E1–E8 8/8；--selection S1–S7 | **不变** |
| workflow_review | 7/7（95/84） | **7/7**（阈值 112/88，含 v1.8 产物） |
| check_relock selftest | PASS | **PASS** |

新增 17 个 evals：`T-POS-31..34`（4 触发：项目报告卡、版本化增量报告、零代码复现指南、每个不重复项目附报告）；`RP-01..RP-12`（12 报告/版本契约）；`V-11`（v1.8.0 发布证据）。

## 3. 交付能力

- `collect_selection.py --ref auto|tag|commit`：报告基线必须是实际审查的 ref；默认最新非 prerelease tag，否则默认分支 head。
- `report_compile.py`：
  - 报告卡五块（身份/用途/许可/基线；较上版变化；五维覆盖与计数；最多 5 条优先复核信号；复现与画像状态）+ 九章详报（S1–S8 + S9 版本变化）；
  - 事实/叙述双层哈希复用，未变章节 `facts_reused=true`；旧版本字节不可变；`DIFF.md` 含 added/resolved/persisting 与谨慎措辞；
  - 幂等重复编译；`--new-round` 无变化生成 `no_material_change`；缺上一版原始快照 → `diff_scope=summary_only`；
  - 签核/修订 `--review`：profile/pilot 绑定哈希；非法或过期哈希 fail-closed 拒绝；签核生成新版本，证据变化自动回 `pending`；`activity_fact` 四态与 override；
  - 零代码复现指南：documented 代码块逐字引用 + inferred_unverified 候选分离；危险命令安全 flags；缺文档 `insufficient_documentation`；仅真实 `pilot_verified` 才允许“同等效果”措辞；
  - 关联项目/工具箱/七类可复用资产候选；候选不得称 human_verified；无证据 `no_asset_evidence`；复用边界继承许可证事实且不写“可直接商用”；
  - zh 默认 `REPORT.md`，en `REPORT.en.md`；同版本后补语言只新增文件，不修改 `report.json`、不升版本；无效叙事引用 fallback 并记录 `validation_errors`；
  - 批量 `--batch-root` 按 `repo_id` 归并；同名不同 owner 分开；fork/upstream alias 挂靠。
- 文档：`references/report-contract.md`、`assets/selection-pilot-review-template.md`（沿用）、双语 README、脚本 manifest、CHANGELOG。

## 4. 安全与边界

- `report_compile.py` 零网络、零 LLM、不执行目标代码；import 图静态检查无 urllib/http/socket/subprocess 等；`--selftest` 验证离线与确定性。
- 报告无总分/生产就绪结论/适配性结论；`fit_conclusion` 保持 `not_provided`；画像三字段未签核 `pending`。
- 未执行真实仓库试点、未获得独立模型审计；发布等级为 **L1 确定性自审**；合成夹具中的 `fixture-reviewer` 仅为测试数据，不构成真实签核。

## 5. 未解决风险（需人工/试点）

1. 叙事可由外部代理/人工提供，可能含证据未覆盖的推断；编译器校验 evidence_refs，但仍需人工审阅叙述语义。
2. 叙事 fallback 为确定性摘要，可读性不如人工写作；真实仓库报告建议由执行代理按证据包补叙事后再发布。
3. 活动性/成熟度/未完成 demo 是人工判断，未签核保持 pending；不要将 pending 解读为通过。
4. 复现指南只引用/推导命令，不执行验证；真实效果必须由用户按 `assets/selection-pilot-review-template.md` 试点签核。
5. 候选可复用资产仅是路径级候选，未经 human_verified，不构成可直接商用结论。
6. `summary_only` 报告无法给出文件级变化，不能解读为“无变化”。
