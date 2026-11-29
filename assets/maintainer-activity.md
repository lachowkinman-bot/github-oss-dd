# 维护者与活跃度评估表模板
> 快照: <commit sha> | as_of: <UTC 日期>

| 指标 | 数值 | 来源 | 判读 |
|---|---|---|---|
| 最近实质提交日期 | <date> | [commits API] | 距 as_of <N> 天 |
| 近 180 天非 bot 提交数 | <n>（样本 100 条） | [commits API] | bot 依赖名: dependabot/renovate/actions |
| top1 维护者提交占比 | <pct>% | [commits 聚合] | >80% → 单点风险（黄旗候选） |
| 维护者数量（180 天内） | <n> | [commits 聚合] | |
| issue 中位响应间隔 | <n> 天（抽样最近 10 个） | [issues API] | >30 天 → 黄旗候选 |
| star / fork | <s> / <f> | [repos API] | 比例异常只作甄别候选，需时间序列 |
| star 时间序列形态 | 脉冲/爬坡/阶梯/平稳 | [star-history] | 异常增速需佐证 |
