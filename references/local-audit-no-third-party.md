# 本地确定性审计（无第三方模型）契约 · Local Audit without Third-Party Models

当目标机器**没有第三方模型**（离线/限额/隐私/合规/网络隔离）时，使用本契约完成可审计、
可复现的本地确定性审计。核心原则：**不上传数据、不执行目标代码、不伪造独立审计强度**。
本地审计输出明确标注 **「本地确定性审计（L1/L2）· 未达独立审计强度」**；第三方模型审计
（L3）仍是可选加分项，不是本地交付的前置条件。

## 1. 四个目标

| 目标 | 本地控制措施 | 可验证证据 |
|---|---|---|
| **本地数据安全** | 默认离线、只读扫描、不执行目标代码、不安装依赖；路径限制在 `--base` 内；不跟随越界符号链接；单文件/文件数/扫描字节上限；敏感值只存 `match_sha256[:16]` 与 `[REDACTED]`，绝不回显原文 | `local_audit_report.json` 中 `offline=true`、`network_used=false`、`redacted=true`；`--selftest` 检查脚本无网络模块导入 |
| **审计质量** | 每条发现带 `rule_id` + `path#line` 证据引用 + 严重级别 + `match_sha256`；规则文件带 sha256；fail-closed：高危命中或格式非法即非零退出 | `LA-01`..`LA-08` 检查表、findings schema、`evidence_ref` 非空 |
| **信度（reliability）** | 确定性排序与 `deterministic_sha256` 摘要；重复运行摘要一致；`--expect-digest` 可锁定基线；`--selftest` 自测；规则/脚本版本写入报告 | 两次运行 `deterministic_sha256` 相等；`--expect-digest` 不匹配即 FAIL |
| **效度（validity）** | 标注合成基准（含正例/负例/清洁文件）测 `precision` / `recall` / `F1` / `accuracy` / `FPR`，阈值默认 precision≥0.95、recall≥0.95、F1≥0.95、FPR≤0.05；敏感文件名/注入/版权提示有独立规则；抽样人工复核点保持 `pending`，不伪造签核 | `python -I scripts/local_audit.py --benchmark` 输出 `LOCAL_AUDIT_BENCHMARK: PASS ...`（合成夹具，无真实秘钥/第三方文本） |

## 2. 工具与文件

- `scripts/local_audit.py`：stdlib-only、跨项目 `--base`、支持 `--selftest` / `--benchmark` / `--json` / `--strict` / `--expect-digest`。
- `rules/local_audit_rules.json`：可审计规则文件（密钥正则、注入短语、敏感文件名、版权提示、阈值、跳过目录/后缀）。规则文件本身在扫描时跳过，避免自命中。
- `hooks/pre-commit` + `hooks/README.md`：本地 Git 提交钩子示例（shell/bash + Python 调用）；可配合 `scripts/`、`rules/`、`benchmark`、`evals` 组成无模型审计闭环。
- `evals/local_audit_contract`（`evals/cases.json` 的 `X-01`..`X-06`）：技能级回归契约，实际执行自测、基准与构造夹具。
- 既有确定性自审仍然必须：`eval_dd.py`、`evals/run_evals.py`、`scripts/workflow_review.py`、`scripts/check_relock_deliverables.py --selftest`。

## 3. 运行

```bash
# 1) 环境自测（不联网；验证脱敏、路径限制、确定性、基准）
python -I scripts/local_audit.py --selftest

# 2) 合成基准校准（precision/recall/F1/FPR 阈值）
python -I scripts/local_audit.py --benchmark

# 3) 审计目标项目根目录（只读目标；报告写到 out-dir）
python -I scripts/local_audit.py --base <project-dir> --out-dir <out-dir> --json

# 4) 基线锁定复跑（防漂移/篡改）
python -I scripts/local_audit.py --base <project-dir> --out-dir <out-dir> \
  --expect-digest <deterministic_sha256>

# 5) 严格模式：WARN 也阻断（可选）
python -I scripts/local_audit.py --base <project-dir> --out-dir <out-dir> --strict
```

输出：

- `local_audit_report.json`：`schema_version=local_audit.v1`，包含 `summary`、`checks`、`findings`、`manual_review_sample`、`deterministic_sha256`、`rules_sha256`、`offline`、`network_used`。
- `local_audit_review_packet.md`：八项 review packet（证据索引 / 复现命令 / 环境锁 / 自动检查结果 / 交叉评审记录 / 抽样人工复核点 / 已知风险 / 修订记录）。

## 4. 检查项与状态语义

| 检查 | 说明 | FAIL 条件 |
|---|---|---|
| `LA-01` inventory_path_safety | 只读盘点、哈希清单、路径约束 | 越界符号链接/路径逃逸；超限截断会 WARN |
| `LA-02` secret_leak_scan | 密钥/凭据模式扫描（只存脱敏哈希） | 高危密钥命中（GitHub token / AWS key / 私钥块 / Slack token 等） |
| `LA-03` untrusted_instruction_scan | 不可信文本中的指令覆盖/判定覆盖短语，标记隔离 | 默认 WARN（需人工隔离复核，不当指令执行） |
| `LA-04` sensitive_file_names | `.env`、私钥文件名、`*.pem/*.key`、credentials 类文件 | 高危敏感文件命中 |
| `LA-05` legal_notice_manual_review | 第三方版权声明提示（启发式，非法律意见） | 仅 WARN；需人工做版权/归属复核 |
| `LA-06` evidence_schema | finding 必填字段与 `evidence_ref` 完整性 | 任一 finding 字段缺失 |
| `LA-07` deterministic_digest | 规范化 JSON 的 sha256 摘要；可 `--expect-digest` | 摘要不匹配 |
| `LA-08` manual_review_sample | 按 seed 确定性抽样，状态保持 `pending` | 不伪造签核；仅记录 |

状态聚合：任一 `FAIL` → `FAIL`（退出码 1）；否则任一 `WARN` → `WARN`（默认退出码 0，`--strict` 时退出码 1）；否则 `PASS`。

## 5. 审计降级阶梯（与 `review-revision.md` 对齐）

- **L1 本地确定性审计**：本契约 `local_audit.py` 全 PASS/WARN 可解释 + `eval_dd.py` + `evals/run_evals.py` + `workflow_review.py` + review packet 完整；只能写 **「本地确定性审计（L1）· 未达独立审计强度」**（self-audit, deterministic; below independent-audit strength）。
- **L2 交叉复核**：L1 + 双人交叉复核或 golden samples 回归 + 真实签名的人工抽样点；可写「交叉复核 + 本地确定性审计」。
- **L3 独立模型审计**：L1 + ≥2 个实际可用独立模型分别读取审计包且达阈值；模型不可用/限额/拒绝调用必须记录 unavailable 并降级到 L1/L2，不得伪造 PASS。
- **fail-closed**：规则文件缺失/损坏、`--base` 非目录、超限截断、摘要不匹配、schema 错误都不得静默降级为通过。

## 6. 本地数据安全边界

1. **默认离线**：`local_audit.py` 不导入网络模块（`--selftest` 用 AST 检查），不调用外网；不读取凭证环境变量。
2. **不上传**：报告只写本地 `--out-dir`；`base_name` 只写目录名，不写绝对路径；敏感命中只写脱敏值/哈希。
3. **不执行**：只做静态读取/正则/哈希；不执行目标脚本、构建、安装或测试。
4. **路径与大小防护**：跳过 `.git`/`__pycache__`/虚拟环境/输出目录；越界符号链接记为 `LA-PATH-001`；大文件只登记不扫描内容；文件数/字节上限可配。
5. **版权风险控制**：不要把第三方源码、README 全文、图片/字体等未授权素材打包进技能仓库或审计产物；仅保留原始脚本/文档/最小公开元数据；本地报告不保存匹配原文；`LA-05` 只做人工复核提示，不构成法律意见。

## 7. 局限（必须显式声明）

- 正则/规则检测无法证明"不存在"风险；「未检出」≠「不存在」。
- 本地规则不是法律意见；许可/版权/出口管制问题需专业法务确认。
- 合成基准的 100% 仅说明检测器在标注夹具上 precision/recall/F1 达标，不代表真实世界零漏报；仍需 L2/L3 或人工抽样。
