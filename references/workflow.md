# 工作流细则 — 八阶段命令与产物（github-oss-dd）

> SKILL.md「工作流」是摘要；本文件是逐步命令与字段清单。所有判定阈值在脚本中，
> 本文件只列命令、文件、字段与交叉规则归属，不重建阈值。按阶段顺序执行。

## 阶段 0 / 0.5 接收与探测

- 记录：`full_name`、`as_of`、`use_context`（默认 commercial_closed）；依赖清单拆 owner/repo。
- 运行 `python3 scripts/probe.py --json`（Windows 用 python）。读 `blocking` /
  `degraded_paths` / `credential`；`blocking` 非空即停，缺失项按降级矩阵标注覆盖度。

## 阶段 1 采集

- 运行 `scripts/collect_meta.py <owner/repo> --out <快照根> --as-of <日期>`。
- 产物：`<快照根>/<owner>__<repo>/` 下 `meta.json`、`commits.json`、`tree.json`、
  `releases.json`、`issues.json`、`head.json`、`snapshot.txt`。已存在文件跳过。

## 阶段 2 依赖与供应链（脚本化）

- 运行 `scripts/static_scan.py <快照目录>` → `scan.json` + `scan_summary.csv`。
  字段：`has_lockfile`/`has_sbom`/`has_vendor`/`has_generated`/`has_ci`/`has_dockerfile`/
  `signature_assets`、`build_script_hits`、`license_spdx_api`、`license_readme_badge`、
  `license_cross`、`license_class`。
- 运行 `scripts/scan_deps.py <快照目录> --use-context <场景> [--no-net]` → `deps.json`。
  字段：`counts`（total/direct/indirect_or_unknown/zones）、`direct`、`indirect`、
  `red_deps`、`unknown_license_deps`、`unresolved_lockfiles`；离线须用 `--no-net`。

## 阶段 3 维护者与活跃度（脚本化）

- `scan.json` 直读：`commits_180d_nonbot`、`top1_share`、`authors_180d`、
  `last_real_commit`、`issues_sampled`、`issues_open`、`releases_n`、`fork_star_ratio`。
- 运行 `scripts/crosscheck.py <快照目录>` → `cross.json`（5 行：star×commit、fork×commit、
  维护者×响应、release×commit、README×代码；每行含 verdict 与 threshold 引用）。

## 阶段 4 许可合规

- `deps.json` 的 `license_zone` 按 use_context 裁决；本仓 `license_cross`（api SPDX vs README
  徽章）交叉：`NOASSERTION + NC 系徽章 → 红级`；其余见 validation-rules.md §3 与 §4。

## 阶段 5 代码与构建安全

- `scan.json` 的 `build_script_hits`；`issues.json` 中未修安全 issue 由 LLM 语义识别，
  必须引用 issue 编号与最后提交日期（单 issue 结论须交叉代码/commit 升级为旗）。

## 阶段 6 红旗分级（LLM 语义裁决）

- 依据 `validation-rules.md` §4（红/黄/绿量化标准）、§6（反例边界）。
- 每旗 ≥2 条不同来源证据 + `[来源]` 引用；红旗结论只能是"不可直接引入"或"带整改条件引入"。

## 阶段 7 输出与自检

- 填 `assets/` 模板：dependency-risk-list / flag-grading / license-compliance /
  maintainer-activity / host-env-checklist。格式与示例见 `output-format.md`。
- 运行 `scripts/present.py <快照目录>` → ≤60 行紧凑摘要（结论字段，不含原始数据）。
- 运行 `scripts/eval_dd.py <报告.md>` → E1–E8 逐项 PASS/FAIL；任一 FAIL 修复后重跑至全 PASS。

## 降级执行

能力探测发现缺失时不要静默跳过：按 `portability.md` §2 的三档矩阵执行，
每个缺失字段写 `NOT_COLLECTED(原因)`，并在待补证清单写明"缺什么、去哪补"。
