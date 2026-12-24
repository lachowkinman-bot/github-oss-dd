# 无第三方审计的 review-revision（确定性自审与审计降级阶梯）

每次交付生成 **review packet**；`scripts/workflow_review.py` 执行七项工作流闭环与交付材料确定性检查。**独立模型审计是加分强度，并非唯一通道**；没有第三方审计时仍必须完成确定性自审，并显式标注置信度，禁止伪造“第三方已审计”。

## 1. Review packet（每次交付必填）

模板见 [`assets/review-packet-template.md`](../assets/review-packet-template.md)，必须包含（缺一不可）：

1. **证据索引**：关键结论 → 文件/行/哈希/命令；`evidence_refs` 非空。
2. **复现命令**：从目标机干净目录可执行的完整命令序列（probe / 采集 / 校验 / 审计）。
3. **环境锁**：OS/架构、Python、gh、可选工具（opencode 等）、网络档位、依赖版本、`probe.py --json` 输出。
4. **自动检查结果**：每条门禁的命令、退出码、PASS/FAIL、报告路径与哈希。
5. **交叉评审记录**：双人/双模型/独立模型复核记录；不可用模型如实写 unavailable。
6. **抽样人工复核点**：随机样本、抽样方法/种子、人工结论；未签核写 pending，禁止伪造签名/时间。
7. **已知风险**：残余限制、未覆盖生态/许可/攻击模式、降级项与置信度。
8. **修订记录**：问题 → 变更 → before/after → 版本与 tag。

## 2. 必须通过的确定性自审（全部 PASS 才可宣称交付）

| 层 | 命令 | 通过条件 |
|---|---|---|
| 报告质量自检 | `python -I scripts/eval_dd.py <report.md>`（或样例 fixture） | E1–E8 全 PASS（8/8） |
| 技能回归 | `python -I evals/run_evals.py` | `EVALS: N/N PASS`（当前 67/67） |
| 工作流 review | `python -I scripts/workflow_review.py` | `WORKFLOW_REVIEW: PASS (7/7)` |
| 重锁交付完整性 | `python -I scripts/check_relock_deliverables.py --selftest`（项目交付再加 `--base <project>`） | `SELFTEST: PASS`；真实项目 `RELOCK_DELIVERABLES: PASS` |
| 能力探测 | `python -I scripts/probe.py --json` | 无未处理 `blocking`；缺失可选依赖写明降级 |
| 本地确定性审计（无第三方模型） | `python -I scripts/local_audit.py --selftest`、`--benchmark`、`--base <project-dir> --out-dir <out-dir>` | `SELFTEST: PASS`、`LOCAL_AUDIT_BENCHMARK: PASS`、项目审计无 FAIL（WARN 可解释）；报告与 review packet 生成；`local-audit-no-third-party.md` |

> 上述四项确定性自审（eval_dd / evals.run_evals / workflow_review / check_relock_deliverables）全部 PASS 才可宣称交付；`probe.py --json` 是每次执行前的前置探测。自动化/定时任务只能收集证据与触发检查，不能替代人工真实签核。

## 3. 审计降级阶梯与置信度

| 等级 | 条件 | 可使用的表述 | 置信度/限制 |
|---|---|---|---|
| **L0 脚本冒烟** | 仅 probe/单脚本执行成功 | 仅内部探查，不得宣称交付 | 最低；未过交付门 |
| **L1 确定性自审** | 四项确定性自审全 PASS + review packet 完整；无第三方模型时可追加本地确定性审计 `local_audit.py --selftest/--benchmark`（离线/脱敏/路径约束/合成基准） | 必须显式标注 **「自审（确定性）·未达独立审计强度」**（本地通道可写「本地确定性审计（L1）· 未达独立审计强度」） | 中低置信度；不得写“第三方已审计/独立模型审计 PASS”；可作为无模型/离线交付通道 |
| **L2 交叉复核** | L1 + 双人交叉 review 或 golden samples 回归 + 抽样人工复核点（签名真实） | 可写“交叉复核 + 自审（确定性）”；若仅为 AI/模型交叉，仍不得冒充第三方独立审计 | 中置信度；记录双方身份与证据 |
| **L3 独立模型审计** | L1 + ≥2 个实际可用独立模型分别读取审计包（不传主任务上下文）且达到阈值，原始输出留存、结果 JSON `overall_verdict=PASS` | 可写“独立模型审计（≥2 模型）PASS”，同时保留自审结果 | 高置信度；模型不可用/限额/拒绝工具必须如实记录 unavailable，**不得伪造 PASS** |

- 模型不可用/限额/拒绝调用 → 不重试成假 PASS；降级到 L1 或 L2，在 review packet「已知风险」与交付结论标注「自审（确定性）·未达独立审计强度」，并降低置信度。
- 独立模型审计（≥2 个可用模型）是加分强度而非唯一通道；任何等级都必须保留证据索引与复现命令。
- 阈值：edge ≥0.90；recipe 13/13 PASS；token ≥9/10；phase5 ≥11/12；final FA ≥19/20；semantic ≥7/8；resolution ≥47/50；goal-plan GF ≥7/8。

## 4. review-revision 流程

1. 收集证据（evals、eval_dd、workflow_review、check_relock、环境探测、模型原始输出、历史 Handoff）。
2. 对七项工作流闭环逐项给出 `PASS` / `ATTENTION` 并附文件/命令证据；脚本存在不等于已运行。
3. 记录 findings（缺口、风险、过时文档、待办；按 T1–T6 归类）。
4. 一次只改一个机制/判定字段；先新增/更新 evals 用例 → 看到 RED → 最小实现 → GREEN → before/after 对比。
5. 更新 review packet 修订记录与 `assets/CHANGELOG.md`，升版打 tag；旧版只读保留。
6. 发布前复跑四项确定性自审；有独立模型审计时同步记录原始输出与 verdict，不可用项显式记录。
