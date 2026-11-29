# 回测记录模板（iteration-rules 三-变更流程的强制留痕）
> 每次规则变更前后各登记一行；历史案例池=全部已尽调仓库。

| 日期 | 案例 (repo) | 规则版本 | 期望结果 | 实际结果 | 命中/误报/漏报 | 涉及规则字段 | 备注 |
|---|---|---|---|---|---|---|---|
| 2026-11-29 | hylarucoder/hai-stack | v0.1 | 红 (CC BY-NC) | UNKNOWN→黄 | 误报 | validation-rules §4 许可分级 | api NOASSERTION 未交叉 README 徽章 |
| 2026-11-29 | JuneYaooo/rea-toon | v0.1 | 红 (PolyForm NC) | UNKNOWN→黄 | 误报 | 同上 | 同上 |
| 2026-11-29 | duyunzhoudyz/dyz-med-paper-skills | v0.1 | 红 (PolyForm NC) | UNKNOWN→黄 | 误报 | 同上 | 同上 |
| 2026-11-29 | lemo-wake | v0.1 | 红 (CC BY-NC) | UNKNOWN→黄 | 误报 | 同上 | 同上 |
| 2026-11-29 | xyskill | v0.1 | 红 (CC BY-NC) | UNKNOWN→黄 | 误报 | 同上 | 同上 |
| 2026-11-29 | chengyi-ai/cy-carousel-skill | v0.1 | UNKNOWN+人工 (MIT 徽章待核) | UNKNOWN | 命中 | — | permissive 徽章仍需核实文 |
| 2026-11-29 | pika-monitor/pika | v0.1 | 绿 | 绿 | 命中 | — | 测试走查案例 |
| 2026-11-29 | langflow-ai/langflow | v0.1 | 绿 | 绿 | 命中 | — | — |
| 2026-11-29 | storytold/filmcraft | v0.1 | 绿 | 绿 | 命中 | — | 双许可徽章见五问层标注 |
| 2026-11-29 | getzep/graphiti | v0.1 | 绿 | 绿 | 命中 | — | — |
| 2026-11-29 | （v0.1.1 全集重跑） | v0.1.1 | 5 红 5 非红 | 5 红 5 非红/待人工 | 误报 0/10 | 交叉验证矩阵新增行 | before 50% → after 0% |
