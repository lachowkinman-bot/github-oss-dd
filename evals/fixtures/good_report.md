# 尽调报告 — pika-monitor/pika

【可用性】pika-monitor/pika（快照 7a3e6d6e，as_of 2026-11-29，use_context=internal_only）：
Apache-2.0，近 180 天非 bot 提交 71 次，可引入但带条件（单点维护 top1_share=0.972，
详见下方黄旗记录）。

## 红旗记录

| 旗 ID | 等级 | 对象 (V1-V6) | 判据 | 证据 1 | 证据 2 | 反例边界检查 | 后续影响 |
|---|---|---|---|---|---|---|---|
| MR-1 | 黄 | V2 维护者集中度 | 单点维护 bus factor=1，top1_share=0.972>0.8 | [scan.json top1_share=0.972] | [commits API 作者聚合 authors_180d=2] | 反例边界已过（非归档、无停维声明、非内部 fork） | 带条件引入，需备份维护方案 |

## 交叉验证

- star×commit：695★ vs 近 180 天 71 次非 bot 提交，形态一致（[meta.json] [scan.json]）。
- license×依赖：本仓 Apache-2.0 与依赖许可分区交叉；许可分区 UNKNOWN（离线未解析），
  fail-closed 记 UNKNOWN，不写为安全（[deps.json]）。

## 待补证

- 378 个依赖许可 UNKNOWN（离线未查 deps.dev）→ 联网后复检 scan_deps.py。
- 发布校验和未检出（signature_assets=false）→ 补 release assets 核查。
- use_context 仍为默认 commercial_closed 的未决场景之一，本例按 internal_only 评估。
