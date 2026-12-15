# 组合 / 全盘模式（portfolio mode）

本文件把 `github-oss-dd` 从“单仓尽调”扩展到“全盘组合尽调”。单仓阶段仍按 `SKILL.md` 的八阶段执行；组合模式只负责跨仓汇总、评级和生命周期，不替代单仓证据。

## 1. 什么时候进入组合模式

- 用户要“全盘复盘”“所有项目”“同类对比”“哪些能直接用”“哪些是营销噱头”。
- 输入是多个 repo，或已有 `project_catalog.csv` / `deliverables/`。
- 单仓输出已经具备：证据引用、机械层、五问、P1/P2、项目卡。

单仓问答仍走八阶段，不要用组合模式替代 `collect_meta.py` / `static_scan.py` / `scan_deps.py` / `crosscheck.py` / `eval_dd.py`。

## 2. 四层验收

组合模式必须同时引用以下四层，不得只做交付层：

| 层 | 文档 | 验收 |
|---|---|---|
| 交付层 | `EVALS_ACCEPTANCE.md` | 计数、唯一性、引用真值、目录完整 |
| 复盘报告层 | `EVALS_RETROSPECTIVE_REPORT.md` | R01–R20：覆盖、数字闭合、证据、分析增量 |
| 真实性/营销层 | `EVALS_TRUST_HYPE_LANDING.md` | M01–M20：四轴评级、三方交叉、人工抽样 |
| 生命周期层 | `EVALS_LIFECYCLE.md` | L01–L20：新增、重复、重大更新 |

任何一层 FAIL，都不能宣称“全盘尽调完成”。

## 3. 组合模式的最小产物

```text
data/project_catalog.csv
data/project_claims.csv
data/project_assessment.csv
data/outcome_triangulation.csv
data/lifecycle_state.json
data/lifecycle_events.jsonl
deliverables/00_README.md
deliverables/01_项目能力卡/
deliverables/02_领域能力矩阵.csv
deliverables/03_同类项目横向对比/
deliverables/04_业务需求选型索引.md
deliverables/07_全盘尽调复盘报告.md
```

## 4. 真实性 / 营销评级

四轴独立：

1. 真实性/可靠性
2. 营销成分比例（未被独立证据支持的 claim 占比）
3. 落地成熟度
4. 成果指导质量

五档：`完美` / `夯实` / `中规中矩` / `NPC` / `拉完了`。

成果质量必须三方交叉：

- 宣称结果（README / release / 官网）
- 过程推理（代码、测试、依赖、成本、限制）
- 外部成果数据（独立评测、下游采用、复现记录）

证据层级 E0–E4：

- E0 README 宣称
- E1 代码/测试/发布
- E2 本地复现
- E3 独立使用/评测
- E4 生产案例/审计

规则：

- 只有宣称 → 最高 `中规中矩`。
- 宣称 + 过程推理 → 最高 `夯实`。
- 三方一致 → 可给 `完美`。
- 宣称被证伪 → `拉完了`。
- 禁止只凭 star 做结论。

## 5. 生命周期

主键是 `repo_id`，`full_name` 只是别名。

状态：

```text
NEW → DILIGENCED → UPDATED_MINOR / UPDATED_MAJOR / DUPLICATE / ARCHIVED / DELETED
```

规则：

- 新 `repo_id`：新建 dossier、机械层、五问、P1、目录。
- 同一 `repo_id` 多版本/多包：合并，标记 `DUPLICATE_OF`，不重复尽调。
- 改名/转移：写 alias map，合并到新名。
- fork/mirror：只有内容/许可有实质差异才重判。
- 重大更新：SemVer major、license 变化、archived 变化、入口变化、依赖 major、文件变更≥30%、定位变化。
- 小更新：只更新元数据，不重跑五问/P1。
- 所有动作写 `lifecycle_events.jsonl`，append-only。

## 6. 操作顺序

```text
1. 单仓八阶段（按需）
2. scripts/build_project_catalog.py
3. scripts/build_claims.py
4. scripts/assess_projects.py
5. scripts/lifecycle_run.py --update
6. evals/lifecycle/run_lifecycle_eval.py
7. evals/trust_hype/run_trust_hype_eval.py
8. evals/retrospective/run_retrospective_eval.py
9. evals/final_acceptance/run_acceptance.py --with-selftests
```

## 7. 人工边界

- `完美` 必须有 E3/E4 证据；自动基线不得直接授予。
- `拉完了` 必须有负证据（无法运行、停更、证伪、归档/空壳）。
- 真实性/营销评级要有 30 个项目的人工复核包；未签前只能标 `conditional`。
- 报告中的比较性结论必须两边都有证据，不能只凭 star 或单一 README。

## 8. Evals 关联

- 交付：`EVALS_ACCEPTANCE.md`
- 复盘：`EVALS_RETROSPECTIVE_REPORT.md` R01–R20
- 真实性：`EVALS_TRUST_HYPE_LANDING.md` M01–M20
- 生命周期：`EVALS_LIFECYCLE.md` L01–L20

组合模式的完成判定不是“报告写完”，而是四层 Evals 全部 PASS（人工项可标 pending，但不得伪装成已签）。
