# 降级测试记录（v0.1.3，2026-11-29）

> 按 SKILL.md「主机要求与可移植性声明」与 references/portability-and-environment.md 执行。
> 方法：`env -i PATH=<仅系统目录>` 剥离 gh/git/curl 与全部凭证后运行，模拟"档3/无凭证"主机。

## 测试 1 — check_env.py 能力探测

- 结果：不崩溃，如实输出 gh/git/curl/7z=NOT_FOUND、GH_TOKEN/GITHUB_TOKEN 缺失、三端点可达；
- 档位判定：`2-curl-anonymous`；凭证来源：`absent`；
- 降级提示逐条给出（匿名 60/h 限制 + 提供凭证的两种方式 + "不要把值写进任何文件"）；
- 发现并修复：控制台中文乱码=被剥离环境缺 UTF-8 代码页（外观问题，文件 UTF-8 正常，未修）。

## 测试 2 — collect_meta.py 无凭证采集

- 首跑**抓到真 bug**：gh_token() 未包异常保护，gh 缺失时 FileNotFoundError 裸崩 → 已修（try 包裹返回空串）；
- 二跑又抓到第二处：匿名 HTTPError（限流/网络）无处理裸崩 → 已修（api() 将 403/429 转译为
  `RATE_LIMIT_ANONYMOUS: 匿名配额(60/h)已耗尽——请 gh auth login 或设置 GH_TOKEN 后重跑`，
  URLError 转译为 `NETWORK_UNREACHABLE——档3 离线只能用已有快照`，main() 收到即退出码 3）；
- 修复后：`WARN: gh auth token 未取得，匿名配额 60/h` → **5/5 端点匿名采集成功**（head=7a3e6d6e 与正式快照一致）→ 正常退出 0。

## 结论

- 降级三要素全部满足：不崩溃 ✓、明确降级说明（WARN/DEGRADED 文案含补救指引）✓、输出标注覆盖度 ✓；
- 两个真 bug 由降级测试暴露并修复——印证 iteration-rules T4（执行卡住即触发迭代）。

## 遗留

- browser-use 缺失场景的 star-history NOT_COLLECTED 标注：已由降级矩阵定义（档2），尚未在脚本中实现自动探测标注（check_env 已探测存在性）——列入 v0.1.4 候选。
