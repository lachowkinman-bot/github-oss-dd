# evals — github-oss-dd 实测评估套件

> 本目录是技能的回归集与变更留痕；`evals/` 与 `assets/CHANGELOG.md` 共同留痕，`assets/backtest-log.md` 仅存档历史。
> 迭代规则见 `references/iteration-rules.md`。任何规则/脚本变更都必须跑本套件至全 PASS。

## 运行

```bash
python -I evals/run_evals.py            # 全部用例，临时副本执行，结束自动清理
python -I evals/run_evals.py --keep-tmp # 保留临时副本便于排错
```

退出码：0 = 全 PASS；1 = 有 FAIL。输出逐条 `[PASS|FAIL] <id> <name> | <detail>` 与
`EVALS: <n>/<total> PASS`。

## 用例分类（`cases.json`）

| 前缀 | 类型 | 覆盖 |
|---|---|---|
| `D-` | description_coverage | SKILL.md frontmatter description 覆盖全部中英触发词 |
| `T-POS-` | trigger（正例） | 中文/英文/混合的代表性请求应触发 |
| `T-NEG-` / `T-AMB-` | trigger（负例/歧义） | 泛编程问答、版本咨询、仅问 star 数等不应触发 |
| `Q-` | output_quality | 对 `data-test/pika-monitor__pika` 临时副本**实际执行** probe / static_scan / crosscheck / scan_deps / present / eval_dd，并校验输出；含凭证边界静态守卫 |
| `P-` | portfolio_contract | 组合模式四层验收、生命周期、真实性评级契约 |
| `G-` | governance_contract | 持续运营七项闭环、周/月/季节奏、交接/复盘留痕契约 |
| `R-` | reuse_graph_contract | 复用/组合本体契约（v1.3）：四层 `reuse_boundary`/`asset_index`/`composition_graph`/`token_governance`、fail-closed、许可传播、Token 治理禁止全量重跑 LLM、单页四问与月度四层指标 |
| `L-` | license_contract | 许可证/署名/GitHub 检索契约（v1.3.1）：Apache-2.0 `LICENSE` + `NOTICE`、非作者分发或商用注明出处与作者署名、README 与 SKILL description 检索关键词同步 |
| `A-` | relock_audit_contract | 全量目录重锁与独立模型审计契约（v1.4）：全量 tarball 补采与 cap exception、四层重锁时序、独立模型审计隔离与工具跨项目可运行（dry-run / 紧凑包 / 解析 selftest / 交付校验 selftest） |
| `V-` | iteration_review_contract | 迭代评审 v3 契约（v1.5）：主机绑定清理、T6 opencode 环境声明、任务分级路由与 token 策略、脚本 manifest、数据治理、review packet/自审阶梯、验收产物 |
| `X-` | local_audit_contract | 本地确定性审计契约（v1.6）：无第三方模型/离线/脱敏/路径约束/合成基准 precision-recall-F1-FPR/hooks/规则/双语 README/经验沉淀/发布证据 |

输出质量用例逐项验证：机械字段与阈值、交叉矩阵机械行、离线许可分区 fail-closed、
快照 pinning、紧凑摘要、报告 E1–E8 自检（合格报告全 PASS / 劣质报告被拒）。

## 契约保护

套件验证但不削弱：0 幻觉、不可信输入、凭证边界（env 或 gh keyring）、快照 pinning、
三层分工、`use_context` 默认 commercial_closed、证据引用与 fail-closed。

## Owner

当前 Owner：尽调工作流负责人（当前：尽调项目 Owner，即尽调产出目录维护者）；接手团队在此登记自己的名字与接手日期（中性表述，不含本机路径）。
破坏性变更在本文件顶部标注。
