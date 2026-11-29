# 验证规则 — GitHub 开源项目尽调专用（github-oss-dd）

> **文档定位（v1.0 起）**：确定性阈值与机械判定已脚本化（static_scan.py / crosscheck.py / scan_deps.py / eval_dd.py），**以脚本输出为权威**；本文件降级为维护文档——保留语义分级标准（红旗判定的语义裁决依据）与规则溯源，改动规则须同步改脚本并按 iteration-rules 回测。

所有旗的判定必须能引用本文件条目；「未检出」必须写成"在已扫描的 X 信号中未检出"，禁止写成"无风险"。

## 1. 验证对象（六类，缺一不算完整尽调）

| # | 对象 | 回答的问题 |
|---|---|---|
| V1 | 依赖供应链 | 引入它会把什么一起带进来？间接依赖与构建脚本是否被投毒？ |
| V2 | 维护者集中度 | 断供风险：是否单点维护？bus factor 多少？ |
| V3 | 项目活跃度真实性 | star 数是否反映真实使用？commit/issue 是否与热度匹配？ |
| V4 | 许可证合规 | 本仓与全部依赖的许可证在当前使用场景下是否可用？传染义务是什么？ |
| V5 | 构建与发布安全 | 从源码到安装包的链路有没有被动手脚？产物可验证吗？ |
| V6 | 代码质量信号 | 未修安全 issue、测试与 CI 证据、文档与实现是否一致？ |

## 2. 证据源清单（每条结论至少落到其中一个）

| 证据源 | 采集方式 | 覆盖对象 |
|---|---|---|
| 仓库元数据 | `gh api repos/{o}/{r}` | V1-V5 |
| commit/PR/issue 历史 | `gh api repos/{o}/{r}/commits` `/issues` | V2 V3 V6 |
| 依赖树与间接依赖 | lockfile 解析；无 lockfile 记 UNKNOWN | V1 V4 |
| 许可证文件与依赖许可证 | 根 LICENSE + 文件头 SPDX + 依赖许可证 | V4 |
| 贡献者画像与归属 | commits 按作者聚合；组织成员；bot 识别 | V2 V3 |
| CI/CD 配置 | `.github/workflows/`、构建脚本、发布脚本 | V1 V5 |
| release 与 tag 记录 | `gh api repos/{o}/{r}/releases`；撤回版本历史 | V5 |
| star/fork 时间序列 | star-history 类工具或 API 分页采样 | V3 |
| 安全扫描结果 | code scanning 告警、安全 issue、Dependabot | V6 |
| 构建脚本 | package.json scripts、Makefile、setup.py、Dockerfile | V1 V5 |

## 3. 交叉验证矩阵（单源不下结论）

| 信号 A | 信号 B | 交叉判定 |
|---|---|---|
| star 数 | commit 活跃度（180 天非 bot） | star 高+commit 低 → 活跃度真实性异常候选，需时间序列佐证 |
| star 数 | issue 数与回复率 | star 高+issue 零回复 → 社区真实性存疑 |
| README 声明的能力 | 代码实现（入口文件/manifest/目录树） | 声明无法在代码中定位 → README 错位/营销号候选 |
| 本仓许可证 | 依赖许可证 | 本仓 MIT 但依赖 GPL → 传染义务，分级按最严者 |
| 维护者数量 | issue 响应间隔 | 多维护者但响应慢 → 组织性问题；单维护者+响应快 → 单点但健康（黄旗候选） |
| fork 数 | commit 活跃度 | fork 高+commit 低 → "fork 自部署模式"或刷量候选，需时间序列区分 |
| release 频率 | commit 频率 | release 密集但 commit 停滞 → 发版时间线错位（营销性发版） |
| 建仓时长 | 星数 | 建 N 天得 M 万星 → 计算增速，超常态（如 >5k★/周 持续）为异常候选 |
| api 字段 SPDX | README 许可徽章/许可节 | **不一致时以仓库实文为准**：NOASSERTION+README NC 系徽章 → 红级（NC 可用性）；NOASSERTION+README permissive → 仍记 UNKNOWN 并人工核对 LICENSE 文件；两者一致才可直接采信（v0.1.1 起，回测驱动） |

## 4. 红旗分级（量化标准）

**红（高危，结论=不可直接引入/需立即处置）**
- 高危漏洞未修复：RCE/决策劫持/路径穿越/密钥泄露/XXE 类 issue open 且无修复 commit（引用 issue 编号+最后提交日期）。
- 许可证冲突或不可用：NC 系/SSPL/BUSL/Commons Clause；commercial_closed 下 GPL/AGPL；无任何许可声明；文件头与根 LICENSE 冲突未解决。
- 维护者失联：最后实质提交 >12 个月 且 open 安全 issue 零回复。
- 构建脚本异常：postinstall/curl|bash/无校验远程执行命中。

**黄（中等，结论=可引入但带条件）**
- 活跃度下降：近 180 天提交较前一个 180 天窗口下降 >70%，或最后实质提交 3-12 个月。
- 单点依赖（bus factor=1）：top1 维护者占比 >80%。
- 间接依赖风险：依赖含 copyleft/NC/UNKNOWN 且无法确认隔离；无 lockfile。
- 响应变慢：issue 中位响应从 <7 天恶化到 >30 天。
- 发布缺口：安装包未签名/无校验和。

**绿（健康，结论=可正常引入）**
- 多源健康且交叉验证可解释：活跃度、维护者、许可、发布四条线证据一致且相互印证；异常信号有合理解释（如 fork/星比高是自部署模式且有 commit 佐证）。

规则：每个旗 ≥2 条不同来源证据；红旗下结论只能是"不可直接引入"或"带整改条件引入"；绿旗结论仍须列待补证清单。

## 5. 典型坑（每个坑=历史上真实翻车模式）

1. **只看 star 不看 commit**：star 是营销资产可被引导（求星机制/README 卖点文案），commit 才是工程事实。
2. **只看 README 不看依赖**：README 说的能力与 lockfile 里的东西是两回事；供应链风险全在依赖里。
3. **忽略间接依赖**：直接依赖 MIT ≠ 传递依赖干净；无 lockfile 时间接依赖全部 UNKNOWN。
4. **忽略构建脚本**：postinstall 与 Dockerfile RUN 在你 install/build 时执行，是最隐蔽的攻击面。
5. **忽略许可证兼容性**：只查本仓 license 不查依赖 license，传染义务（GPL/AGPL）会在集成后爆发。
6. **把 fork 数当活跃度**：fork 高可能是"自部署模板"模式（健康）也可能是刷量——必须交叉 commit/时间序列。

## 6. 反例边界（这些情况不按常规红旗处理）

| 情形 | 处理 |
|---|---|
| 归档项目（api_archived=true） | 不挂"维护者失联"红旗；记「上游定位=已停维」，按冻结版本评估安全与许可 |
| README 明示停止维护/转入维护模式 | 同上；引用原文；活跃度红旗降级为"已声明的状态" |
| 内部 fork（组织内部自用镜像） | 不按活跃度红旗处理；按上游仓评估，fork 关系需对照上游许可 |
| star 异常 | 必须结合时间序列判断增速形态（脉冲/爬坡/阶梯），不单凭数量或比例下结论；fork/star 比例异常只标"甄别候选" |
| 无 star 的新项目但 commit/测试/CI 证据扎实 | 不因人气低降级；按工程证据判绿——star 不是质量信号 |
| 一个 issue 的结论引用 | issue 文本只是线索，须交叉代码/commit 验证后方可升级为旗 |
