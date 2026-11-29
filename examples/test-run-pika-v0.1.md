# 测试走查记录 — pika-monitor/pika（v0.1，2026-11-29）

> 目的：按 SKILL.md 八阶段完整走一遍，检验触发、证据链、分级与反例边界。证据全部来自尽调管线缓存（dossier 7a3e6d6e + evidence_raw），零新增 API 消耗。

## 阶段走查

| 阶段 | 结果 | 证据 |
|---|---|---|
| 0 快照冻结 | as_of=2026-11-29，HEAD=7a3e6d6e，use_context=internal_only（示例场景） | [dossier 7a3e6d6e] |
| 1 元数据 | 686★/87 fork、非归档、非 fork；releases v0.2.6→v0.2.8（8-31/9-6/10-3 月度节奏） | [repos API 缓存] [releases 缓存] |
| 2 依赖供应链 | manifests=Dockerfile+go.mod；无 go.sum → **间接依赖许可 UNKNOWN（fail-closed）**；构建脚本无 postinstall/curl\|bash 命中（在已扫描信号中未检出） | [manifests] [README Quick Start] |
| 3 维护者/活跃度 | 最后提交 2026-10-03（距 as_of 57 天，<3 个月 → 未达黄旗阈值）；issue 抽样 10 个全部 closed 且有回复（含 #92 千探针报错已闭合） | [commits 缓存] [issues 缓存] |
| 4 许可合规 | README 徽章 Apache-2.0 + 根 LICENSE；**依赖许可证 UNKNOWN**（无完整 lockfile） | [README License badge] [manifests] |
| 5 代码与构建安全 | 未修安全 issue：在已扫描 top_issues 中未检出；无签名/校验和信号 → 待补证 | [issues 缓存] [releases 缓存] |
| 6 红旗分级 | 绿旗 ×1（多源健康交叉可解释）+ 2 条待补证 | 见下表 |
| 7 输出 | 结论三段式（见下） | assets 模板填写 |

## 红旗分级记录（按 assets/flag-grading.md 填写）

| 旗 ID | 级别 | 类别 | 描述 | 证据 1 | 证据 2 | 反例边界检查 | 结论影响 |
|---|---|---|---|---|---|---|---|
| MR-1 | 绿 | V3 活跃度 | 月度发版+issue 全闭合+57 天内有提交，多源一致 | [releases 缓存 3 条] [issues 缓存 10/10 closed] | [commits 缓存 10-03] | 停维声明？无 | — |
| MR-2 | 绿 | V4 许可 | Apache-2.0（internal_only=绿），传染义务无；api SPDX 与 README 徽章交叉一致 | [README License badge] [LICENSE] | [repos API] | — | — |
| MR-3 | 黄 | V2 维护者 | 单点维护：近 180 天 71 次非 bot 提交中 top1 作者占 97.2%（bus factor=1） | [scan.json top1_share=0.972] [commits API 聚合] | [issues 抽样回复者集中] | 内部 fork？否 | 可引入带条件（关注断供风险） |

> v0.1.2 修订说明：v0.1 走查时"维护者集中度"为待补证（证据包无作者字段）；v0.1.2 新增 scripts/collect_meta.py + static_scan.py 后当场闭合，实测 top1_share=97.2% → 按验证规则 §4（top1>80% → 黄旗候选）升黄旗。原绿旗 MR-1 的"可正常引入"结论随之改为"可引入带条件"。

## 结论（三段式）

【可用性】pika-monitor/pika（快照 7a3e6d6e，as_of 2026-11-29）：Apache-2.0，Docker Compose 双数据库形态一键部署，近 180 天 71 次非 bot 提交。可用性判断：**可引入，带条件**（黄旗 MR-3 单点维护——建议：固定版本+监控上游，或与维护者建立联系）。
【红旗】黄旗 MR-3 如上；无红旗。
【待补证】① 间接依赖许可：已确认 go.sum 存在 [scan.json has_lockfile=true]，解析结果待复检阶段 2/4；② 发布签名：releases 未检出到校验和 → 补 release assets 检查。

## 测试暴露的问题（→ v0.1.1 迭代输入）

**P-1（规则缺口）**：阶段 4 在 v0.1 文本中只写"仓库 license（SPDX）"，机械执行会直接采信 `api_license_spdx`。但管线真实案例中反复出现 **api 字段 NOASSERTION 而 README 徽章为 NC 许可** 的情况（如 hai-stack=CC BY-NC 4.0、rea-toon=PolyForm NC）——只看 api 字段会把 NC 仓判成 UNKNOWN（宽松），漏掉红级许可。**修复：阶段 4 增加交叉验证行"api SPDX vs README 许可徽章/许可节"，NOASSERTION+NC 徽章 → RED。**（进入误报率触发测试）
