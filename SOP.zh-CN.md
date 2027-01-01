# SOP：安装、复现、更新与修复（中文）

本 SOP 面向第一次接触 `github-oss-dd` 的用户与代理：按步骤即可从 Release 源码包安装、跑通自测、完成一个仓库的尽调与报告，并在出错时定位修复。命令默认使用 **Python 3.10+**（`python3` 或 `python`），**无需 pip 安装第三方包**；只有采集远端仓库时需要 `gh`（已登录，或 `GH_TOKEN` 环境变量）或可用的 `curl`。

## 1. 安装（二选一）

### 1.1 从 GitHub Release 源码包安装（推荐）

1. 打开 [Releases](https://github.com/lachowkinman-bot/github-oss-dd/releases)，下载 `github-oss-dd-v1.8.1.zip`。
2. 解压并进入解压目录（顶层目录名带版本号）：

```powershell
# Windows PowerShell
Expand-Archive .\github-oss-dd-v1.8.1.zip -DestinationPath .
cd .\github-oss-dd-v1.8.1
python .\install.py --full
```

```bash
# macOS / Linux
unzip github-oss-dd-v1.8.1.zip
cd github-oss-dd-v1.8.1
python3 install.py --full
```

- 默认安装到 `~/.agents/skills/github-oss-dd`；自定义位置：`python install.py --target <技能目录> --full`。
- `--full` 会在安装后运行全部自测与 112 个 evals；不加则跑 5 项离线 selftest。任何校验失败时安装器会自动恢复旧版本并非零退出。
- 安装器会跳过 `.git`、缓存、测试输出与 zip 文件；不需要先 `pip install`。
- 只查看计划：`python install.py --dry-run`。

### 1.2 从 Git 克隆安装

```bash
git clone --branch v1.8.1 --depth 1 https://github.com/lachowkinman-bot/github-oss-dd.git
cd github-oss-dd
python install.py --full
```

手动复制也可以：把仓库目录复制/重命名为 `~/.agents/skills/github-oss-dd`，但推荐用 `install.py` 以获得原子替换、失败回滚与安装后校验。

### 1.3 验证安装

```bash
python -I ~/.agents/skills/github-oss-dd/scripts/report_compile.py --selftest
python -I ~/.agents/skills/github-oss-dd/scripts/selection_scan.py --selftest
python -I ~/.agents/skills/github-oss-dd/evals/run_evals.py
```

Windows 把 `~` 换成 `%USERPROFILE%`。期望结果：`SELFTEST: PASS (12/12)`、`SELFTEST: PASS (16/16)`、`EVALS: 112/112 PASS`。

## 2. 复现一次完整尽调与报告

以下命令以一个公开仓库 `owner/repo` 为例；把技能目录记为 `$DD`，工作目录记为 `$WORK`。脚本都支持 `-I` 隔离模式，不依赖当前目录。

```bash
# bash / macOS / Linux
export DD="$HOME/.agents/skills/github-oss-dd"
export WORK="$HOME/dd-work"
mkdir -p "$WORK"
python -I "$DD/scripts/probe.py" --json
```

```powershell
# Windows PowerShell
$DD = Join-Path $HOME ".agents\skills\github-oss-dd"
$WORK = Join-Path $HOME "dd-work"
New-Item -ItemType Directory -Force $WORK | Out-Null
python -I "$DD\scripts\probe.py" --json
```

依次执行（bash 示例；PowerShell 把 `$DD/scripts/...` 换成 `$DD\scripts\...` 即可）：

```bash
# 1) 元数据快照（默认分支）
python -I "$DD/scripts/collect_meta.py" owner/repo --out "$WORK" --as-of 2027-01-01
SNAP="$WORK/owner__repo"

# 2) 只读采集冻结证据（自动选最新非 prerelease tag；也可 --ref v1.2.0 或 --ref <commit>）
python -I "$DD/scripts/collect_selection.py" "$SNAP" --ref auto

# 3) 离线五维分析（零网络/零 LLM/不执行目标代码）
python -I "$DD/scripts/selection_scan.py" "$SNAP"

# 4) 查看紧凑摘要（可选）
python -I "$DD/scripts/present.py" "$SNAP"

# 5) 生成报告卡 + 九章详报（默认中文；可加 --lang zh,en）
python -I "$DD/scripts/report_compile.py" "$SNAP" --reports-root "$WORK/reports" --lang zh

# 6) 报告自检（可选，对人工撰写的 Markdown 报告）
# python -I "$DD/scripts/eval_dd.py" my-report.md --selection "$SNAP/selection.json"
```

产物位置：

- `$SNAP/selection.json`：五维证据（`license_evidence` / `claim_evidence` / `eval_evidence_presence` / `readiness_signals` / `fit_inputs`）与 `findings/gaps/dd_summary`。
- `$WORK/reports/<repo_id>/v1.0/REPORT.md`（默认语言）、`REPORT.en.md`（若指定 en）、`report.json`、`narratives.<lang>.json`。
- `$WORK/reports/<repo_id>/LATEST.json`、`state.json`、`events.jsonl`。
- 查看报告卡：打开 `REPORT.md` 里的 `S2 Report card` 章节；机器读取用 `report.json` 的 `report_card`。

> 关键边界：`full` 快照之外的 `partial` 快照不会输出“无公开评估/未找到实现”等缺失结论；证据不足只写待补证。报告卡不含“适合/不适合、总分、生产就绪结论”。

## 3. 增量更新到 1.1 / 1.2（只重算变化部分）

当项目出现新 tag/release 或你想重新尽调时，**不要覆盖旧快照**，重新采集到一个新目录，再对同一个 reports 根编译：

```bash
# 用新快照目录（示例：owner__repo_v2），重新采集 + 分析
python -I "$DD/scripts/collect_meta.py" owner/repo --out "$WORK/new" --as-of 2027-02-01
NEW="$WORK/new/owner__repo"
python -I "$DD/scripts/collect_selection.py" "$NEW" --ref auto
python -I "$DD/scripts/selection_scan.py" "$NEW"

# 对同一个 reports 根编译 -> 自动生成 v1.1 与 DIFF.md；未变章节 facts_reused=true
python -I "$DD/scripts/report_compile.py" "$NEW" --reports-root "$WORK/reports" --lang zh,en
```

- 同证据/同规则/无新签核重复编译同一快照：幂等返回已有版本（`status=unchanged`），不新增目录。
- 无实质变化但想留一轮记录：加 `--new-round`，得到下一 minor 版本与 `change_types=["no_material_change"]`。
- 旧快照被删或改动导致无法做文件级比较：`diff_scope=summary_only`，这不是“无变化”；请保留历史快照目录。
- 旧版本目录字节不可变；不要手改 `v1.x/` 内文件。

### 3.1 提供双语叙述（可选）

无叙事文件时编译器输出确定性 fallback。要补充叙述，创建 `narrative.zh.json` / `narrative.en.json`：

```json
{
  "lang": "en",
  "writer": {"id": "my-agent", "version": "1"},
  "sections": {
    "S1_identity": {
      "content": "My curated English summary grounded in the frozen evidence.",
      "evidence_refs": ["EV-0001"]
    }
  }
}
```

`evidence_refs` 必须引用 `report.json` / `selection.json` 中存在的证据 ID；无效引用会 fallback 并记入 `narrative_validation_errors`。对已有语言再次提交不同叙事会生成新的 `report_revision` 版本；给同一版本新增语言（例如先 zh 后补 en）只新增语言文件，不改 `report.json`、不升版本号。

### 3.2 人工画像与试点签核

1. 首次编译后，在 `v1.0/report.json` 的 `sections.S8_profile_signoff.facts.signoff_targets` 读取 `profile_evidence_hash` 与 `reproduction_basis_hash`。
2. 由**真实复核人**创建 review JSON（不要把测试夹具签核当真实签核）：

```json
{
  "review_type": "profile",
  "reviewer": "<real-reviewer>",
  "reviewed_at": "2027-02-02T10:00:00Z",
  "review_notes": "人工复核说明",
  "bound_hash": "<profile_evidence_hash from latest report>",
  "payload": {
    "completion_marker": "partial",
    "unfinished_demo_flag": "no",
    "maturity_marker": {"overall": "中规中矩", "axes": {"authenticity_reliability": "中规中矩"}}
  }
}
```

```bash
python -I "$DD/scripts/report_compile.py" "$SNAP" --reports-root "$WORK/reports" \
  --lang zh,en --review review-profile.json
```

- 试点签核把 `review_type` 改为 `pilot`，`bound_hash` 用 `reproduction_basis_hash`，并给 `value`: `pilot_verified` 或 `pilot_failed`。
- `bound_hash` 不匹配、取值非法或不是真实复核人 → fail-closed 拒绝，不会写新版本；证据变化后原签核自动失效回 `pending`，需重新复核。
- 只有 `pilot_verified` 后，报告才允许“已验证/可复现同等效果”措辞；未签核时画像标记保持 `pending`。

## 4. 故障排查与修复

| 现象 | 原因 | 修复 |
|---|---|---|
| `python` 不存在 | 未安装 Python 3.10+ | 安装 Python 3.10+ 并用 `python3` 或完整路径运行 |
| `probe.py` 的 `blocking` 非空 | 缺 `python3` 或 `gh`/`curl` | 安装缺失 bin；或 `gh auth login`（推荐）；凭证只放环境变量或 keyring，绝不写入文件/聊天 |
| 采集返回 `partial` / `whitelist` | tarball 超 200MB/20,000 blob、网络失败、issues/releases 截断或部分 API 失败 | 属正常降级：只能看已见证据，不得作缺失结论；补 `gh auth login` 后重试，或接受 partial |
| `selection.json missing` / `NOT_COLLECTED` | 未运行 `selection_scan.py` 或快照无 `selection_snapshot` | 先运行 `collect_selection.py` 再 `selection_scan.py`；旧快照重新采集 |
| `REPORT_ERROR: NOT_COLLECTED(repo_id_missing)` | `meta.json.id` 缺失或非数字 | 用 `collect_meta.py` 重采；不要手编 repo_id |
| `bound_hash mismatch` / `stale review rejected` | 用了旧版本或旧证据的哈希 | 从最新版 `report.json` 的 `signoff_targets` 复制哈希；证据变了重新复核 |
| `REPORT_ERROR: version directory already exists` | 目录被手工占用/非原子中断 | 不要覆盖旧版；检查 `v1.x` 是否已有内容，必要时换 reports 根或重新走正常编译 |
| `diff_scope=summary_only` | 上一版原始快照目录被删/改写 | 保留每轮快照；summary_only 不能解读为无变化 |
| `evals/run_evals.py` 有 FAIL | 改动破坏契约或环境缺依赖 | 读 `[FAIL] <id> ...`；先跑 `probe.py --json`；用 `--keep-tmp` 保留临时夹具定位；修复后重跑至 `112/112` |
| `workflow_review.py` 有 W FAIL | manifest/必需文件/evals 阈值不同步 | 按报错补齐 `references/script-manifests.md`、v1.x 产物或阈值；再跑 `--base .` |
| `install.py` 报 `not a complete package` | 在 zip 顶层之外或缺文件 | 进入解压后的 `github-oss-dd-vX.Y.Z/` 目录再运行 `install.py`；不要只复制 `scripts/` |
| 安装后所有脚本报模块不存在 | 直接运行了 zip 目录而不是安装副本 | 按第 1 节用 `install.py` 安装并用 `~/.agents/skills/github-oss-dd` 运行 |
| 中文输出乱码 | 终端编码 | 用 PowerShell 7/UTF-8 终端，或 `python -X utf8` |

## 5. 参与修复 bug（TDD 流程）

1. 在 issue 或本地记录：失败命令、期望 vs 实际、输入快照/fixture、版本号。
2. 在 `evals/` 增加/修改合成夹具或契约断言（不提交真实仓库正文/密钥）；先运行看到 **RED**。
3. 最小修复脚本/规则/文档；运行对应 `--selftest` 与 `python -I evals/run_evals.py` 至 **GREEN（112/112 或更高）**；`workflow_review.py --base .` 通过。
4. 更新 `assets/CHANGELOG.md`、相关契约文档与（必要时）版本号；打 tag、生成 `git archive` zip 与 `.sha256`、在 GitHub Release 上传并验证干净安装。
5. 不要伪造签核、不要删旧用例或降低 fail-closed 门控来让测试变绿。

## 6. 发布者清单

```bash
python -I evals/run_evals.py
python -I scripts/report_compile.py --selftest
python -I scripts/workflow_review.py --base .
git archive --format=zip --prefix=github-oss-dd-v1.8.1/ -o ../github-oss-dd-v1.8.1.zip v1.8.1
# 生成 .sha256，gh release create v1.8.1 ... --latest
```
