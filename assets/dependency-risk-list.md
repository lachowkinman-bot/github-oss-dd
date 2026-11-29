# 依赖风险清单模板
> 快照: <commit sha> | as_of: <UTC 日期> | use_context: <四选一>

| # | 依赖 (owner/repo 或包名) | 版本 | 直接/间接 | 许可证 (SPDX) | 许可分区 | 风险 | 证据引用 | 待补证 |
|---|---|---|---|---|---|---|---|---|
| 1 | example/dep-a | 1.2.3 | 直接 | Apache-2.0 | 绿 | 无在已扫描信号中未检出 | [manifest] [deps.dev] | 无 |
| 2 | example/dep-b | 0.9.0 | 间接 | UNKNOWN | UNKNOWN | 无 lockfile 无法解析间接依赖 | [manifest 缺 lockfile] | 生成 lockfile 复检 |

词汇纪律：未检出≠不存在；UNKNOWN 不得写成"无风险"。
