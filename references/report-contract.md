# 项目报告卡 + 详细报告 + 版本化增量报告契约（v1.8.0）

> 只读消费 v1.7.0 的 `selection.json` 与既有 `scan.json/deps.json/cross.json`；不重写五维规则。
> `report_compile.py` 零网络、零 LLM、不执行目标代码；叙事可由执行代理/人工基于冻结证据包另行提供（`narrative.<lang>.json`），没有叙事时输出完整确定性 fallback。

## 1. 入口与存储

```bash
python -I scripts/report_compile.py <快照目录> --reports-root <报告根> \
  [--new-round] [--lang zh,en] [--narrative-dir <叙事目录>] [--review <签核/修订.json>]
python -I scripts/report_compile.py --batch-root <快照根> --reports-root <报告根>
python -I scripts/report_compile.py --selftest
python -I scripts/report_compile.py --rebuild-state <报告档案目录>
```

```text
<reports_root>/<repo_id>/
  state.json                 # 派生索引，可由版本目录 + events 重建
  events.jsonl               # append-only：版本创建、语言添加、签核等
  v1.0/
    report.json              # 唯一机器可读事实源（report.v1）
    narratives.zh.json       # 语言叙述（逐段含 evidence_refs / fact_hash / writer）
    narratives.en.json       # 可选
    REPORT.md                # 默认语言 zh
    REPORT.en.md             # 可选
    DIFF.md                  # 1.1 起
  v1.1/...
  LATEST.json                # {"zh":"1.1","en":"1.1"}，不使用符号链接
```

- 版本目录落盘后字节不可变；新版本写临时目录后原子重命名，最后更新 `LATEST.json`。
- 同版本新增语言（如后补 en）只新增 `narratives.en.json` 与 `REPORT.en.md`，不改 `report.json`、旧语言文件，不新增报告版本号，只更新 `LATEST.json` 与状态。
- `repo_id` 为 GitHub 数字 id（`meta.json.id`）；缺失 fail-closed `NOT_COLLECTED(repo_id_missing)`。一个 `repo_id` 一个档案；改名写 alias；fork/mirror 通过 upstream/alias 挂靠；同名不同 owner 分开。
- 采集阶段 `collect_selection.py --ref auto|tag|commit`；`auto` 选最新非 prerelease tag，否则默认分支 head；报告只能标注实际审查的 ref/commit。

## 2. 版本、基线与幂等

- `report_version` 从 `1.0` 起，数值排序（1.10 > 1.9）；与项目 release 独立。`project_baseline` 记录 `ref_type/ref_name/commit_sha/snapshot_id/as_of`。
- 同一快照、同一证据/规则/模板、无新签核/修订重复编译 → 幂等返回已有版本（`status=unchanged`），不新增目录/事件。
- 递增 minor 的触发：新 ref/快照或证据变化；report_rules/template/writer 版本变化；人工签核/修订；显式 `--new-round`；现有语言叙事内容变化（`report_revision`）。
- 同证据下新增语言不递增版本；若同一次编译还因证据变化产生新版本，则新版本包含全部活动语言（原语言 ∪ 新语言）。
- `change_types`：`initial`、`evidence_update`、`no_material_change`、`human_signoff`、`report_revision`、`methodology_change`、`translation_added`。`no_material_change` 仅在显式 `--new-round` 且证据/规则/模板均未变时使用，只写“与上一版相比未发现证据变化”，不写无风险。
- 单纯发现新 tag 不自动生成报告；必须显式发起尽调/更新轮次。单仓完整档接入报告编译；批量/组合按 `repo_id` 归并；单仓快速档 `report_status=not_run`。

## 3. report.json（report.v1）与九章

顶层：`report_schema_version=report.v1`、`report_version`、`change_types`、`evidence_key`、`repo{repo_id,full_name,aliases}`、`project_baseline`、`prev_report_version`、`report_card`、`sections`（S1–S9）、`profile_markers`、`signoffs`、`gaps`、`limits`、`evidence_index`、`findings`、`inputs_digest`、`rules{version,sha256,template_version}`、`narrative_validation_errors`、`generated_at`、`deterministic_sha256`（不含 `generated_at`/自身）。

| 章节 | 内容 |
|---|---|
| `S1_identity` | 项目名、`repo_id`、别名、一句话功能/用途、许可证事实与引用（非法律意见）、项目自述认证（`self_reported_unverified`）、基线 |
| `S2_report_card` | 报告卡；由详报事实确定性派生，不独立撰写 |
| `S3_supply_chain` | 五维证据摘要（许可证/CLA/附加条款、claim 四态、评估证据存在性、readiness、fit_inputs 引用）、既有 scan/deps/cross 摘要、全部 findings/gaps |
| `S4_reproduction` | 零代码复现指南：前置条件、术语词典、documented 步骤、inferred_unverified 候选分区、检查点/失败排查/停止条件、安全 flags、试点状态 |
| `S5_risks` | 已证实负面证据/既有机械红区 vs 待验证复现/使用风险；不把待验证写成已证实 |
| `S6_related_toolchain` | 关联项目（依赖/模型或 API/复现工具/替代等）+ 工具箱（observed_in_project / required_for_reproduction / recommended_unverified）与证据 |
| `S7_reusable_assets` | 七类资产候选：代码设计、脚本、方法论、架构与机制、规则、校验与独立审查、隔离与防污染；每项含证据、复用边界、`candidate/pending/human_verified`（本版只自动产生 candidate） |
| `S8_profile_signoff` | 评估证据引用、画像标记、签核记录与 `signoff_targets`（profile_evidence_hash / reproduction_basis_hash） |
| `S9_version_changes` | 版本/基线、快照 diff（`full` 或 `summary_only`）、finding added/resolved/persisting、模块变化、章节复用/重算、签核变化 |

## 4. 报告卡

- 固定五块：①项目身份/一句话用途/许可证/基线；②版本与较上版变化（1.1 起）；③五维覆盖度 + finding 计数 + gaps 数（无总分）；④高优先级人工复核信号最多 5 条；⑤复现状态与画像标记。
- 优先序：既有供应链 RED（如可机器读取）→ `DD-LIC-002/004` → `DD-EVAL-002`/`DD-PROD-002` → `DD-CLAIM-001` → `DD-FIT-001`；同组按 `RED>WARN>INFO`、`rule_id`、证据路径。每条带 `anchor`（如 `S3_supply_chain`）与 `evidence_refs`。
- 零信号固定句：“未触发高优先级人工复核信号（不等于无风险）”；超过 5 条显示剩余数量（`signals_remaining`）。不出现适合/不适合、总分、成熟度自动等级、生产就绪结论；`fit_conclusion` 恒为 `not_provided`。

## 5. 画像字段与签核

- `activity_fact` 自动：归档或距 `as_of` >365 天无真实提交 → `frozen`；≤180 天 → `active`；181–365 天 → `maintenance`；缺日期 → `unknown`；人工 override 保留 `auto_label`。
- `completion_marker`（`complete/partial/demo/unknown`）、`maturity_marker`（沿用 portfolio 四轴与五档语义：完美/夯实/中规中矩/NPC/拉完了）、`unfinished_demo_flag`（`yes/no/unknown`）默认 `pending`，仅真实人工签核后 `signed`。
- 签核输入 `--review <json>`：`review_type` 为 `profile` / `pilot` / `revision`；`profile` 必须带 `bound_hash=profile_evidence_hash` 与合法 payload；`pilot` 必须带 `bound_hash=reproduction_basis_hash`、`value=pilot_verified|pilot_failed`、reviewer/reviewed_at/review_notes；`bound_hash` 不匹配或取值非法 → fail-closed，拒绝编译。`revision` 需 reviewer/reviewed_at/review_notes。
- 签核/修订生成新的不可变 minor 版本（`human_signoff` / `report_revision`），不改旧版；证据/基线变化使绑定哈希变化 → 签核失效回 `pending` 并记入 S9 `signoff_changes.invalidated`；同一有效签核在证据未变时随版本携带。

## 6. 复现指南措辞门控

- `verification_status`：默认 `unverified_pending_user_pilot`；无文档步骤 → `insufficient_documentation`；仅真实 `pilot_verified` 签核才允许 `pilot_verified`；试点失败 → `pilot_failed`。`verification_claim_allowed` 仅在 `pilot_verified` 为 true。
- `documented` 命令逐字引用 README/文档代码块并带 `source_path:source_line` 与 `evidence_ref`；`inferred_unverified` 仅由 `pyproject.toml`/`package.json`/Dockerfile/compose 推导，单独分区，不得称官方步骤。
- 危险命令（`curl|bash`、sudo/全局安装、删除、外传数据、明文密钥等）标 `safety_flags` 并要求人工复核；密钥只写变量名。
- 未试点前报告显示“未验证，照做不保证同等效果”；只有 `pilot_verified` 后才可写“已有真实试点签核/可复现同等效果”。

## 7. 章节复用、失效与 Diff

- 双层：事实层 `facts_hash = sha256(canonical(facts))`；叙述层 `narrative_hash = sha256(fact_hash + lang + narrative_template_version + writer + text + evidence_refs)`。同事实/同模板/同 writer 才复用叙述；事实变化绝不复用旧叙述。
- 失效：基线/ref/快照变 → S1/S2/S3/S4/S5/S6/S7/S8(activity+签核失效)/S9；许可证变 → S1/S3/S5/S7/S8；claims/eval/readiness 变 → S3/S5/S8；fit/外部依赖变 → S3/S6/S4/S8；README/文档/源码/复用图变 → S4/S5/S6/S7/S8；规则/模板/编写器变 → 对应事实/叙述层 + S2/S9；`--new-round` 无变化 → 仅 S2/S9，其余复用有效签核；同版新增语言只新增该语言文件。S2/S9 每个新版本重新派生（`facts_reused=false`）。
- 实质判定以章节 `facts_hash` 与证据切片为准；报告同时输出每章 `facts_reused/facts_reused_from`。
- `DIFF.md`（1.1 起）包含基线变化、快照文件/新增 release、模块变化、finding `added/resolved/persisting/severity_changed`、章节复用、签核变化与报告卡变化。`resolved` 固定措辞：“上版存在、本版未再触发（可能已解决，也可能因证据或范围变化）”。
- 上一版原始快照不可用/已被改写 → `diff_scope=summary_only`、`prior_raw_snapshot_available=false`，不做文件级对比，不写“无变化”；`snapshot_diff.available=false`。

## 8. 证据、语言与审计边界

- 报告 `evidence_index` 合并 `selection.json` 的 `EV-*` 与报告层 `REV-*`；所有 finding/事实引用必须可解析；摘录脱敏并限长。
- 叙述输入 `narrative.<lang>.json`：`{lang, writer:{id,version}, sections:{Sx:{content, evidence_refs:[...]}}}`；引用不存在/为空/内容缺失 → 该块 fallback、`narrative_validation_errors` 记录错误，不静默采信；fallback 文本非空且标 `source=fallback`。
- 中英文共享同一 `fact_hash` 与 facts；同版本语言变体只改叙述/呈现，不改变事实与版本号。
- 报告为讨论输入，不是法律意见、生产就绪结论或适配性结论；**L1 确定性自审**为默认交付等级，未获独立审计不得写 L3；合成夹具不代表真实效果，真实试点保持 `pending` 直到用户签核。
