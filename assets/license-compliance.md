# 许可证合规检查表模板
> 快照: <commit sha> | as_of: <UTC 日期> | use_context: <四选一>

| 对象 | SPDX | 来源层级 (文件头/目录/根继承/无) | 分区 (当前 use_context) | 传染义务 | 冲突 | 证据引用 |
|---|---|---|---|---|---|---|
| 本仓 | Apache-2.0 | 根继承 | 绿 | 无 | 未检出（在已扫描信号中） | [LICENSE] |
| dep-a | MIT | 文件头 | 绿 | 无 | 未检出 | [node_modulesdep-a/LICENSE] |
| dep-b | GPL-3.0 | 根继承 | commercial_closed=红 | 衍生须开源 | — | [dep-b LICENSE] |
| dep-c | 无声明 | 无 | 红（NONE，只可参考不抄码） | — | — | [缺失] |
