# github-oss-dd v1.8.1 Release Notes（2027-01-01）

## 摘要

v1.8.1 是 **可安装性、SOP 与检索元数据补丁**：在 v1.8.0（累计包含 v1.7.0 五维选型证据包 + v1.8.0 报告卡/九章详细报告/版本化增量报告）基础上，新增 `install.py`；补齐中文/英文 SOP、双语简述、故障排查/TDD 修复流程；更新 GitHub description/topics 与仓库 labels；`collect_selection.py --selftest` 完全离线化。

## 新增/修改

- **`install.py`（根目录，stdlib-only）**：从 Release zip 或 clone 安装到默认 `~/.agents/skills/github-oss-dd`（可 `--target`）；临时目录复制后原子替换，旧版本保留到校验通过；默认运行 5 项离线 selftest（report_compile / selection_scan / collect_selection / local_audit / workflow_review），`--full` 追加 `evals/run_evals.py`（112/112）；验证失败自动恢复旧安装；支持 `--dry-run`、`--no-verify`。
- **SOP**：`SOP.zh-CN.md` 与 `SOP.md`，覆盖 Release zip 安装、验证、单仓完整复现（collect_meta → collect_selection → selection_scan → report_compile）、1.0→1.1 增量更新、双语叙事、profile/pilot 签核、故障排查表、TDD 修 bug 与发布清单。README 顶部加入双语一句话简述与 SOP/Release 入口。
- **检索元数据**：GitHub description 更新为含五维选型证据/报告卡/版本化报告的中英双语简介；topics 更新覆盖 selection-evidence、report-card、versioned-reports、incremental-reports、zero-code-guide、SOP、installer 等；仓库 labels 增加对应领域标签与 issue 模板（bug / enhancement / documentation 等）。
- **离线 selftest**：`collect_selection.py --selftest` 不再访问网络（monkeypatch `_api_json`），12/12 → **13/13**。
- README metadata 与 CHANGELOG 同步；v1.8.0 tag/Release 保持只读不变。

## 验证摘要

- `evals/run_evals.py`：**112/112 PASS**（schema 1.9，触发词 88）。
- `report_compile.py --selftest` 12/12；`selection_scan.py --selftest` 16/16、`--benchmark` P/R/F1=1.0000 FPR=0.0000 claim F1=1.0000；`collect_selection.py --selftest` 13/13；`local_audit.py --selftest` 15/15、`--benchmark` 1.0000/0.0000；`eval_dd.py` 8/8；`workflow_review.py --base .` 7/7；`check_relock_deliverables.py --selftest` PASS。
- **目标机安装复现**：从 Release 资产 `github-oss-dd-v1.8.1.zip` 解压到全新临时目录，`python install.py --full` 安装到独立技能目录后 `EVALS: 112/112 PASS`；安装后 `report_compile`/`selection_scan` selftest 通过。
- 审计等级仍为 **L1 确定性自审**；未伪造独立模型审计或真实仓库试点签核。
