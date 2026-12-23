# github-oss-dd 迭代评审 v3 — 升级前基线记录（Baseline）

- 记录时间：2026-12-23（UTC+8）
- 基线版本：**v1.4.0**（commit `139c8c6`，annotated tag `v1.4.0`）
- 基线对象：`skills/github-oss-dd`（`SKILL.md`、`references/`、`scripts/`、`assets/`、`evals/`、`tests/`、`examples/`、`README.md`、`LICENSE`、`NOTICE`）
- 原则：本节为改动前留存记录；所有数值来自本机实际命令/产物，未测量项明确标注 `NOT_MEASURED(原因)`，不臆造。

## 1. 基线版本与仓库状态

| 项 | 实测值 | 证据 |
|---|---|---|
| 版本 | v1.4.0 | `git log -1` = `139c8c6 v1.4.0: add full-tarball relock and isolated independent model audit toolkit` |
| 标签 | `v1.4.0` | `git tag --points-at HEAD` → `v1.4.0` |
| 远程 | main=`139c8c60…` / tag=`6f8cb720…` | `git ls-remote origin refs/heads/main refs/tags/v1.4.0` |
| 工作区 | 仅 `scripts/__pycache__/collect_meta.cpython-311.pyc` 编译缓存被改（非源码语义） | `git status --short`；评审收尾恢复 |

## 2. 基线 Evals 指标

| 指标 | 基线值 | 计算方式/证据 |
|---|---:|---|
| eval 用例总数 | 55 | `evals/cases.json`（schema_version 1.4） |
| eval 通过数 / 通过率 | **55/55 = 100%** | `python -I evals/run_evals.py` → `EVALS: 55/55 PASS` |
| 触发词覆盖 | 66/66 = 100% | D-01 PASS；`trigger_phrases` 66 项 |
| 触发用例（总/正/负） | 29 / 20 / 9 | cases.json `type=trigger` |
| 触发命中率（评测口径） | 20/20 = 100% | 20 条正例全部通过，0 漏触发（评测为短语匹配模型，不代表线上真实请求分布） |
| 误报率（评测口径） | 0/9 = 0% | 9 条负例/歧义例均未误触发 |
| 漏报率（评测口径） | 0/20 = 0% | 20 条正例均命中 |
| 输出质量自检 | 8/8 PASS | `python -I scripts/eval_dd.py evals/fixtures/good_report.md` → `eval: 8/8` |
| 样例回归 | 8 output_quality 用例全 PASS | `run_evals.py`（临时副本实跑 probe/static_scan/crosscheck/scan_deps/present/eval_dd） |
| eval 全套耗时 | **≈13.55 s** | PowerShell Stopwatch（`elapsed_ms=13552`，本机） |
| 交付完整性自检（v1.4 工具） | PASS 11/11 | `python -I scripts/check_relock_deliverables.py --base <workspace>` |

## 3. 基线 Token / 耗时（工作区实测）

- `data/token_before_after_report.json`（快照 `S20261222122656`）：
  - 50 仓黄金集 before 199,678 tokens → after 4,420 tokens（降幅 **97.79%**；目标 ≥60%）
  - 每仓平均：before **3,993.56** tokens → after **88.40** tokens（按 50 仓平均）
  - 确定性字段 LLM 调用 `0`；after 走 token-governed 证据包（routed 12 条 / deferred 16 条）
  - 台账：4 行（live 3 / 1,235 tokens，cache_hit 1 行 0 tokens，reject_enum 1 行未入缓存）；明确标注 `pilot-fixture`
- 技能 evals 55 用例耗时约 13.55 s（本机；含临时 fixture 复制与多次脚本执行）。
- 线上真实请求命中率/误报率/漏报率：`NOT_MEASURED(无线上标注样本；当前以 evals 用例口径与历史回测记录为准)`。

## 4. 基线环境指纹

| 项 | 值 |
|---|---|
| OS / 架构 | Windows 10.0.26300 / X64 |
| Shell | PowerShell 7.7.0 |
| Python | Python 3.11.0rc2（`python`，`-I` 模式） |
| gh | 2.97.0，`Logged in to github.com account lachowkinman-bot (keyring)`，protocol https |
| git | 2.56.0.windows.2 |
| opencode | 1.19.6 |
| 容器/裸机 | 裸机（Windows 本机） |
| 首次运行 | 否（已有 probe 缓存与历史安装副本） |
| probe 输出 | `blocking=[]`；missing_optional=`bin:browser-use`、`env:GH_TOKEN`、`env:GITHUB_TOKEN`、`env:HTTPS_PROXY`；net api/codeload/star-history 均可达；gh credential available |
| 依赖声明（基线） | SKILL.md metadata requires `python3`，anyBins `gh|curl`，optional bins `git,browser-use,7z`，optional env `GH_TOKEN,GITHUB_TOKEN,HTTPS_PROXY` |

## 5. 基线 Finding 清单（评审输入）

| # | 级别 | Finding | 证据 |
|---|---|---|---|
| F-01 | P0 | 主机绑定残留：`references/iteration-rules.md` §5 Owner 仍含盘符 + 本机目录维护者描述（按评审要求改为中性 Owner 表述并全库清理盘符/绝对路径/本机目录名；原文不再复述） | 基线 `references/iteration-rules.md` 第 57 行；清理后见 V-01 PASS |
| F-02 | P1（T6） | 新本机依赖未声明：v1.4 的 `run_model_audit.py` 使用 `opencode` CLI，但 SKILL.md metadata optional bins 与 `probe.py --json` 均未声明/探测 `opencode` | `scripts/run_model_audit.py`；probe 输出无 `bin:opencode(opt)` |
| F-03 | P1 | 缺少任务分级路由表（单仓快速/单仓完整/批量/千仓全量）与档位升降说明 | `SKILL.md`、`references/full-catalog-relock-audit.md` 无完整路由表 |
| F-04 | P1 | 可复用脚本缺 manifest（输入输出 schema、适用任务、版本、测试用例、benchmark、失败回退、任务路由） | `scripts/` 11 个脚本均无统一 manifest 文档 |
| F-05 | P1 | 缺少无第三方审计时的 review-revision 确定性自审层：技能未随附 `scripts/workflow_review.py`，无 review packet 模板与自审/独立审计降级阶梯（自审须显式降置信度） | `scripts/` 无 `workflow_review.py`；README/SKILL 无自审阶梯 |
| F-06 | P1 | 工作区数据治理未写入技能契约（缓存/索引/增量/快照/迁移/清理/血缘/回滚、schema_version 规则） | `references/full-catalog-relock-audit.md` 未覆盖数据治理策略 |
| F-07 | P2 | 发布清单不完整：无 `gh release create` 发布说明、无源码包 checksum、无干净目标机 smoke test 的入库记录 | v1.4.0 只有 tag/push，无 release/checksum |
| F-08 | P2 | 仓库残留编译缓存 `scripts/__pycache__/collect_meta.cpython-311.pyc` 被跟踪，存在跨 Python 版本脏工作区风险 | `git status --short` |

## 6. 基线历史运行记录（工作区只读）

- `HANDOFF.md` §33 与 `workflow_v2/PHASE_STATE.json`：快照 `S20261222122656`，2,061 仓 / 15,822 单元，V2 四层重锁，双独立模型审计（SubQ + Nemotron）与全部最终门禁 PASS；本技能更新不得破坏该工作区历史证据（历史路径仅记录不改写）。
- 基线 v1.4.0 的 skill evals 日志：`workflow_v2/skill_v1.4_evals.txt`（55/55 PASS）。

> 本文件先于 v3 迭代任何语义修改写入；后续变更均需与本基线做 before/after 对比，并保留旧版可回滚（tag v1.4.0）。
