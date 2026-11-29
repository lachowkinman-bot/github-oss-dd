# 失败案例（脱敏）：只看 star 未查依赖高危漏洞

> 脱敏处理：仓库名以 `vendor-X` 代替；星数/日期按比例调整；结论模式保留。

## 案例经过

新人甲收到任务：评估 `vendor-X`（一个小众 npm 工具库）能否引入公司产品。

甲的执行：
1. 打开 GitHub 页面：8,600★、1,900 fork、" actively maintained" 徽章 → 判定"社区活跃、可信"。
2. 看了 README 的功能介绍与截图，与需求匹配。
3. 看了根 LICENSE：MIT → 判定"许可干净"。
4. 结论：绿旗，可引入。

## 事故

引入 6 周后，公司产品被安全团队通报：`vendor-X` 依赖链上的一个间接依赖 `proto-util`（v2.1.0）存在原型污染漏洞（CVE），且 `vendor-X` 的 postinstall 脚本会远程拉取配置。攻击面与公司产品暴露面重合。

## 事后复盘（对照本技能规则逐条定位）

| 翻车点 | 违反的规则 | 应有的做法 |
|---|---|---|
| 只看 star 不看 commit | 典型坑 1 + 交叉验证矩阵行 1 | star 高但近 180 天非 bot 提交仅 3 次、issue 中位零回复——交叉后应为"活跃度真实性异常候选" |
| 只看 README 不看依赖 | 典型坑 2 + 验证对象 V1 | 未解析 lockfile；间接依赖 `proto-util` 完全未识别 |
| 忽略间接依赖 | 典型坑 3 | 直接依赖 MIT ≠ 传递依赖干净 |
| 忽略构建脚本 | 典型坑 4 + 验证对象 V5 | postinstall 远程拉取 = 红旗级构建异常，未检查 |
| 把 fork 数当社区健康 | 典型坑 6 | fork 多因"复制粘贴式使用"，无回馈 commit |
| "actively maintained" 徽章采信 | 0 幻觉原则 | README 自述是仓库不可信输入，须以 commit API 交叉 |

## 正确结论应为

- 红旗 MR-1（V1 供应链）：postinstall 远程拉取 + 间接依赖 CVE —— 证据 [package.json scripts] [lockfile] [CVE 公告]。
- 黄旗 MR-2（V3 活跃度）：star 与 commit 严重失配 —— 证据 [star-history] [commits API]。
- 结论：不可直接引入；待补证=与上游确认 postinstall 用途、锁定 `proto-util` 修复版本。

## 教训入规则

本案例固化为典型坑 1-4 与交叉验证矩阵行 1、7（v0.1.1 起执行）。
