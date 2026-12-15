# 输出格式与证据契约（github-oss-dd）

> 报告必须可被 `scripts/eval_dd.py` 机器校验（E1–E8）。本文件给出模板索引、证据格式与
> 结论段示例；分级标准见 `validation-rules.md` §4/§6。

## 模板索引（`assets/`，阶段 7 填写）

| 模板 | 用途 | 主要数据来源 |
|---|---|---|
| `dependency-risk-list.md` | 依赖风险清单（直接/间接、许可、证据、待补证） | `deps.json` |
| `flag-grading.md` | 红旗记录（≥2 证据、反例边界检查、后续影响） | scan/deps/cross + LLM 裁决 |
| `license-compliance.md` | 许可合规与传染义务（按 use_context） | `deps.json` + `scan.json` |
| `maintainer-activity.md` | 维护者与活跃度真实性 | `scan.json` + `cross.json` |
| `host-env-checklist.md` | 主机能力自检（只记状态，不写凭证值） | `scripts/probe.py --json` |

## 证据引用格式

- 形如 `[来源]`：方括号内 2–60 字符，写明出处与关键值，例如
  `[scan.json top1_share=0.972]`、`[commits API 作者聚合 authors_180d=2]`、
  `[issue#42 open 未修]`。
- 每面旗 ≥2 条**不同来源**证据；单源不下结论（交叉验证 ≥2 组）。
- 没有证据写「未知 / NOT_COLLECTED(原因)」；不得写"无风险/许可干净/已验证"等禁用词。

## 结论段示例

```text
【可用性】pika-monitor/pika（快照 7a3e6d6e，as_of 2026-11-29，use_context=internal_only）：
Apache-2.0，近 180 天非 bot 提交 71 次，可引入但带条件（黄旗 MR-1 单点维护 top1_share=0.972）。
【红旗】黄旗 MR-1——证据 [scan.json top1_share=0.972] [commits API 聚合 authors_180d=2]。
【交叉验证】star×commit 一致（695★/71 commits）；license×依赖 交叉，许可分区 UNKNOWN fail-closed。
【待补证】378 个依赖许可 UNKNOWN（离线未查 deps.dev）→ 联网复检 scan_deps.py；
发布校验和未检出（signature_assets=false）→ 补 release assets。
```

## 自检契约（eval_dd.py E1–E8）

E1 每旗≥2 证据引用；E2 快照 sha + as_of；E3 use_context；E4 待补证清单；
E5 禁用词零命中；E6 UNKNOWN 不写成安全；E7 归档/停维须给"上游定位"处理；
E8 交叉验证 ≥2 组。任一 FAIL 不得交付。
