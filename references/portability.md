# 可移植性与环境 — github-oss-dd

本技能设计为跨主机可移植：规则与模板是纯文本（无主机绑定），脚本只用 Python stdlib + `gh` 认证。主机差异集中在**网络与凭证**，本文件定义探测、降级、凭证边界与可移植性分级。

## 1. 主机要求与能力探测

启动时先跑 `python -I scripts/check_env.py`（只读探测，不打印密钥值）。探测逻辑：

| 探测项 | 方法 | 缺失后果 |
|---|---|---|
| Python ≥3.10 | `sys.version` | 脚本全部无法运行 |
| gh CLI | `shutil.which("gh")` + `gh auth token` | 匿名 60/h；批量尽调会被限流 |
| GH_TOKEN / GITHUB_TOKEN | `os.environ` 只查存在性 | 凭证来源回退 gh keyring |
| git / curl | `shutil.which` | tarball 备选/降级 HTTP 客户端 |
| browser-use | `which` + 技能目录痕迹 | star-history 渲染与 UI 页面核查不可 |
| api.github.com / codeload.github.com | socket 连接探测（5s 超时） | 离线模式 |
| star-history.com | socket 探测 | 时间序列核查降级为 commit 交叉 |

## 2. 降级矩阵（三档）

| 档 | 条件 | 能完成 | 不能完成 | 输出标注 |
|---|---|---|---|---|
| **档1 完整** | browser-use 可用 + 凭证就绪（env 或 gh keyring） | 全部八阶段：API 采集（5,000/h）、tarball、star-history 时间序列渲染、GitHub UI 页面（issue 全文/PR 讨论树） | — | 覆盖度=完整（快照 sha + as_of） |
| **档2 仅 curl / 匿名 API** | 无 browser-use；有网络（凭证可有可无） | 阶段 0-5 的 API 部分：元数据、commits、tree、releases、issues、tarball（匿名 60/h——单仓尽调可行，批量会限流）；静态扫描全量 | star-history 时间序列（标注 NOT_COLLECTED，用 commit 交叉替代）；需 JS 渲染的 UI 页面（issue 全文长文、PR 讨论树；标注 NOT_COLLECTED，用 issues API 摘要替代） | 覆盖度=API-only（逐项列 NOT_COLLECTED，fail-closed） |
| **档3 离线** | api.github.com 不可达 或 无任何网络 | 只能基于**已有快照目录**继续：static_scan 与 eval 可重跑；结论只对快照时点负责 | 一切采集；无法核验快照后新发生的变更 | 覆盖度=离线模式：仅基于已有快照（as_of 封顶） |

降级不是静默跳过：每个因降级缺失的字段在输出中写 `NOT_COLLECTED(原因)`，并在待补证清单写明"缺什么、去哪补"。

## 3. 凭证边界规则（硬约束）

1. 登录态与 API key 只能通过**环境变量**（`GH_TOKEN`/`GITHUB_TOKEN`）或**主机秘密管理器**（gh keyring）提供。
2. 技能正文、references、assets、脚本中**只出现 `$VAR_NAME` 或"gh keyring"引用**，绝不出现实际值；`check_env.py` 只报告存在性，不回显值。
3. 凭证缺失时：不崩溃、不静默——`check_env.py` 给出降级提示；`collect_meta.py` 打印 WARN（匿名 60/h）；涉及登录态的步骤（如组织私有仓）**拒绝执行**并在待补证清单写"需提供 GitHub PAT（repo:read）后重跑"。
4. 凭证泄露处置：若发现任何文件中出现真实 token 值，立即撤销该 token 并把该文件从快照/报告中剔除（本体例来自被尽调仓不可信输入原则的对称应用）。

## 4. 可移植性分级

| 分级 | 内容 | 跨主机复用注意事项 |
|---|---|---|
| **完全可移植** | SKILL.md、references/、assets/、scripts/（纯 stdlib） | 直接拷贝目录即可；无路径假设、无平台 API |
| **需环境适配的执行路径** | gh 认证方式（keyring vs env）、代理（HTTPS_PROXY）、网络可达性、browser-use 归属路径 | 先跑 check_env.py；Windows 下注意路径分隔符（脚本已用 os.path）；企业代理需设 HTTPS_PROXY |
| **主机绑定的认证状态** | gh keyring 中的登录态、主机浏览器内的 GitHub 会话（browser-use 依赖） | **不可拷贝、不随技能迁移**；新主机必须重新 `gh auth login` 或配置 GH_TOKEN；浏览器会话-cookie 属于主机秘密，禁止导出进快照或报告 |

## 5. 与降级测试的关系

`examples/test-degradation.md` 记录一次真实的降级演练（屏蔽 gh/token 后运行），验证三件事：不崩溃、给出明确降级说明、输出正确标注 NOT_COLLECTED。任何对 check_env.py 或采集脚本的修改都必须重跑该演练。
