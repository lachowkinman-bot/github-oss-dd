# 可移植性与环境 — github-oss-dd

本技能设计为跨主机可移植：规则与模板是纯文本（无主机绑定），脚本只用 Python stdlib + `gh` 认证。主机差异集中在**网络与凭证**，本文件定义探测、降级、凭证边界与可移植性分级。

## 1. 主机要求与能力探测

启动时先跑 `python -I scripts/probe.py --json`（只读探测，不打印密钥值）。探测逻辑
（bin/env 清单来自 SKILL.md frontmatter 的 `metadata`；端点清单在 probe.py）：

| 探测项 | 方法 | 缺失后果 |
|---|---|---|
| Python ≥3.10 / 必需 bin | `shutil.which` + `sys.version` | `blocking` 非空 → 停止 |
| anyBins: gh / curl | `shutil.which` | 无采集通道 → `blocking` 非空 |
| GitHub 凭证 | 环境变量只查存在性 + `gh auth status` 只判成败 | 匿名 60/h；回退 gh keyring |
| git / browser-use / 7z / opencode（可选） | `shutil.which` | 对应能力标注 `NOT_COLLECTED(缺失)`；opencode 缺失时独立模型审计降级为确定性自审（自审·未达独立审计强度），不得伪造独立模型 PASS |
| api.github.com / codeload.github.com / star-history.com | socket 连接探测（3s 超时） | 离线模式 / 时间序列降级为 commit 交叉 |

## 2. 降级矩阵（三档）

| 档 | 条件 | 能完成 | 不能完成 | 输出标注 |
|---|---|---|---|---|
| **档1 完整** | browser-use 可用 + 凭证就绪（env 或 gh keyring） | 全部八阶段：API 采集（5,000/h）、tarball、star-history 时间序列渲染、GitHub UI 页面（issue 全文/PR 讨论树） | — | 覆盖度=完整（快照 sha + as_of） |
| **档2 仅 curl / 匿名 API** | 无 browser-use；有网络（凭证可有可无） | 阶段 0-5 的 API 部分：元数据、commits、tree、releases、issues、tarball（匿名 60/h——单仓尽调可行，批量会限流）；静态扫描全量 | star-history 时间序列（标注 NOT_COLLECTED，用 commit 交叉替代）；需 JS 渲染的 UI 页面（issue 全文长文、PR 讨论树；标注 NOT_COLLECTED，用 issues API 摘要替代） | 覆盖度=API-only（逐项列 NOT_COLLECTED，fail-closed） |
| **档3 离线** | api.github.com 不可达 或 无任何网络 | 只能基于**已有快照目录**继续：static_scan 与 eval 可重跑；结论只对快照时点负责 | 一切采集；无法核验快照后新发生的变更 | 覆盖度=离线模式：仅基于已有快照（as_of 封顶） |

降级不是静默跳过：每个因降级缺失的字段在输出中写 `NOT_COLLECTED(原因)`，并在待补证清单写明"缺什么、去哪补"。

### 逐项降级速查（原 SKILL.md 降级矩阵，规则不变）

| 缺失项 | 可完成 | 不可完成 | 输出标注 |
|---|---|---|---|
| browser-use | API 采集、tarball、静态扫描、commit 交叉验证 | star-history 时间序列渲染、需 JS 的 GitHub UI 页面（issue 全文树/PR 讨论） | `NOT_COLLECTED(browser-use缺失)`，改用 commit/issue API 交叉 |
| opencode（可选） | 全部确定性单仓八阶段、批量采集、V2 确定性校验、自审（确定性） | 独立第三方模型审计（`run_model_audit.py`） | `NOT_COLLECTED(opencode缺失)`；显式标注「自审（确定性）·未达独立审计强度」，降置信度，不伪造第三方 PASS |
| GITHUB_TOKEN（且 gh 未登录） | 公开仓 API 匿名查询（60/h，单仓可行） | 批量尽调、私有仓、高限额 | `API 限额受限（匿名 60/h），批量数据未获取` |
| gh CLI（curl 在） | curl 匿名采集公开数据 | 认证高限额采集、keyring 凭证 | `未启用认证采集，结论置信度降低` |
| api.github.com 不可达 | 已有快照目录上的 static_scan/crosscheck/eval 重跑 | 一切新采集 | `离线模式：仅基于已有快照（as_of 封顶）` |
| go.sum/Cargo.lock/lockfile 缺失 | 直接依赖识别 | 间接依赖许可判定 | `间接依赖许可 UNKNOWN（无 lockfile），人工核查` |

## 3. 凭证边界规则（硬约束）

1. 登录态与 API key 只能通过**环境变量**（`GH_TOKEN`/`GITHUB_TOKEN`）或**主机秘密管理器**（gh keyring）提供。
2. 技能正文、references、assets、脚本中**只出现 `$VAR_NAME` 或"gh keyring"引用**，绝不出现实际值；`probe.py` 只报告存在性，不回显值。
3. 凭证缺失时：不崩溃、不静默——`probe.py` 的 `degraded_paths` 给出降级提示；`collect_meta.py` 打印 WARN（匿名 60/h）；涉及登录态的步骤（如组织私有仓）**拒绝执行**并在待补证清单写"需提供 GitHub PAT（repo:read）后重跑"。
4. 凭证泄露处置：若发现任何文件中出现真实 token 值，立即撤销该 token 并把该文件从快照/报告中剔除（本体例来自被尽调仓不可信输入原则的对称应用）。

## 4. 可移植性分级

| 分级 | 内容 | 跨主机复用注意事项 |
|---|---|---|
| **完全可移植** | SKILL.md、references/、assets/、scripts/（纯 stdlib） | 直接拷贝目录即可；无路径假设、无平台 API |
| **需环境适配的执行路径** | gh 认证方式（keyring vs env）、代理（HTTPS_PROXY）、网络可达性、browser-use 归属路径 | 先跑 `probe.py`；Windows 下注意路径分隔符（脚本已用 os.path）；企业代理需设 HTTPS_PROXY |
| **主机绑定的认证状态** | gh keyring 中的登录态、主机浏览器内的 GitHub 会话（browser-use 依赖） | **不可拷贝、不随技能迁移**；新主机必须重新 `gh auth login` 或配置 GH_TOKEN；浏览器会话-cookie 属于主机秘密，禁止导出进快照或报告 |

## 5. 与降级实测的关系

降级演练已迁入 `evals/`：触发负例/歧义例验证"不应误触发"，`run_evals.py` 对 fixture
执行机械层脚本并校验输出，验证三件事：不崩溃、给出明确降级说明、缺失字段标注
`NOT_COLLECTED`。任何对 `probe.py` 或采集脚本的修改都必须重跑
`python -I evals/run_evals.py`。
