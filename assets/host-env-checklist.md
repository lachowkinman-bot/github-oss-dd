# 主机环境自检清单模板（运行 github-oss-dd 前填写）
> 快捷方式：`python -I scripts/probe.py --json` 可自动探测本清单大部分条目（bin/env/端点/凭证状态）。

## A. 最低必需工具（缺任一 → 无法开始新仓尽调，只能用已有快照走档3）

| 项 | 状态 (✓/✗) | 备注 |
|---|---|---|
| Python ≥3.10 | | 脚本运行时 |
| 网络可达 api.github.com | | 阶段 1 采集 |
| 凭证（GH_TOKEN/GITHUB_TOKEN 环境变量 或 gh auth login） | | 匿名 60/h 仅够单仓；批量必须凭证 |

## B. 增强工具（有则降级矩阵升档1）

| 项 | 状态 | 用途 |
|---|---|---|
| gh CLI | | 认证采集+keyring 凭证 |
| browser-use（ZCode 技能） | | star-history 渲染、GitHub UI 页面（issue 全文/PR 树） |
| git | | tarball 备选方案 |
| curl | | 降级 HTTP 客户端 |
| 7-Zip | | 非 zip 归档 |

## C. 凭证（只勾状态，绝不写值）

| 凭证 | 类型 | 提供方式 | 覆盖端点 |
|---|---|---|---|
| GitHub PAT | classic / fine-grained（repo:read 足够） | ☐ 环境变量 ☐ gh keyring | api.github.com（5,000/h） |
| HTTPS 代理 | — | ☐ HTTPS_PROXY 环境变量 | 受限网络场景 |

## D. 判定

- A 全 ✓ 且 B 有 browser-use → **档1 完整**
- A 全 ✓、无 browser-use → **档2 仅 curl/匿名 API**（输出逐项标 NOT_COLLECTED）
- A 有缺失 → **档3 离线**（仅基于已有快照，输出标注 as_of 封顶）
