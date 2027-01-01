# github-oss-dd

**English** | [简体中文](README.zh-CN.md)

**English TL;DR** — Offline deterministic due-diligence skill for GitHub projects: supply-chain audit + five-dimension selection evidence + one-page report card, nine-chapter detailed report and versioned incremental reports. **中文一句话** — 离线确定性的 GitHub 开源项目尽调技能：供应链审计 + 五维选型证据 + 报告卡 / 九章详尽报告 / 版本化增量报告。

- **Install from Release**: download [`github-oss-dd-v1.8.1.zip`](https://github.com/lachowkinman-bot/github-oss-dd/releases), extract, then `python install.py --full`.
- **Step-by-step SOP (install → reproduce a report → update 1.1 → fix bugs)**: [`SOP.md`](SOP.md) (English) · [`SOP.zh-CN.md`](SOP.zh-CN.md) (中文).
- **Release**: [v1.8.1](https://github.com/lachowkinman-bot/github-oss-dd/releases/tag/v1.8.1) · **Previous**: [v1.8.0](https://github.com/lachowkinman-bot/github-oss-dd/releases/tag/v1.8.0)

**GitHub open-source supply-chain due diligence skill** (`github-oss-dd`) — evidence-backed risk assessment for repositories and dependencies: dependency & build-script poisoning checks, transitive dependency and license zoning, maintainer concentration / activity authenticity (stars/forks vs commits), license compliance and copyleft obligations, red/yellow/green flags, and a verification checklist. It also reads the four-layer workflow v2 outputs (`reuse boundary`, `asset index`, `composition graph` / ontology, `Token governance`) to answer reuse and composition questions from a single offline page.

> Author / maintainer: **lachowkinman-bot** · Source: https://github.com/lachowkinman-bot/github-oss-dd · License: **Apache-2.0** (`LICENSE` + `NOTICE`)

## License and attribution (Apache-2.0)

- License: **Apache License 2.0** — full text in [`LICENSE`](LICENSE), copyright/author/attribution notice in [`NOTICE`](NOTICE).
- Author / maintainer: **lachowkinman-bot** (https://github.com/lachowkinman-bot).
- Source repository: https://github.com/lachowkinman-bot/github-oss-dd
- **Anyone other than the original author redistributing or using this project commercially must clearly credit the source and author**, keep `LICENSE` and `NOTICE`, and display:

  ```text
  Based on github-oss-dd by lachowkinman-bot — https://github.com/lachowkinman-bot/github-oss-dd (Apache-2.0)
  ```

- Redistributions, derivative works, and commercial integrations must not remove, hide, or alter the author attribution, source URL, or license statements.

## GitHub API / CLI metadata (description / topics / README synced)

Repository description, topics, and README / SKILL.md descriptions share the same keyword set so the skill is discoverable via GitHub API/CLI:

- `gh repo view lachowkinman-bot/github-oss-dd`
- `gh api repos/lachowkinman-bot/github-oss-dd`
- `gh search repos github-oss-dd supply-chain due diligence`
- Keywords: `github-oss-dd`, `supply-chain due diligence`, `dependency risk`, `license compliance`, `reuse boundary`, `asset index`, `composition graph`, `Token governance`, `full-tarball recollect`, `four-layer relock`, `independent model audit`, `isolated audit context`, reusable script sediment, `full-tarball relock`, `raw_sparse_cap_exception`, `task routing`, `token policy`, `review packet`, `data governance`, `script manifest`, `environment compatibility matrix`, `workflow_review`, `local audit`, `offline audit`, `no third-party model`, `self-audit`, `selection evidence pack`, `five-dimension due diligence`, `report card`, `detailed report`, `versioned incremental reports`, `zero-code reproduction guide`, `project report`, `SOP`, `installer`, `Apache-2.0`, `lachowkinman-bot`.

## Install

**From the Release source package (recommended; works on a fresh target machine):**

```bash
# 1) download and extract github-oss-dd-v1.8.1.zip from GitHub Releases
cd github-oss-dd-v1.8.1
python install.py --full          # copies to ~/.agents/skills/github-oss-dd and runs self-tests + 112 evals
```

```bash
# 2) or from a git clone
git clone --branch v1.8.1 --depth 1 https://github.com/lachowkinman-bot/github-oss-dd.git
cd github-oss-dd
python install.py --full --target ~/.agents/skills/github-oss-dd
```

No `pip install` is needed. `install.py` stages atomically, verifies the installed copy, restores the previous installation if verification fails, and supports `--dry-run`. Manual copy (`cp -r . ~/.agents/skills/github-oss-dd/`) still works. See [`SOP.md`](SOP.md) for the full install → reproduce → update → repair walkthrough.

## Quick start (single repository, 8 stages)

```bash
# 0. Capability probe (tier selection + credential check; read-only, never echoes secrets)
python scripts/probe.py

# 1. Snapshot collection (5 endpoints, resumable)
python scripts/collect_meta.py <owner>/<repo> --out <snapshot-dir> --as-of 2026-11-29

# 2. Mechanical scan (180-day non-bot commits / top1 share / lockfile / build-script hits / api SPDX vs README badge)
python scripts/static_scan.py <snapshot-dir>

# 3. Dependency tree and license zoning (--no-net is offline fallback; deps.dev enrichment on by default)
python scripts/scan_deps.py <snapshot-dir> --use-context commercial_closed

# 4. Cross-check matrix
python scripts/crosscheck.py <snapshot-dir>

# 5. Compact summary (for LLM reading, saves tokens)
python scripts/present.py <snapshot-dir>

# 6. Report self-check (E1-E8: evidence density / vocabulary discipline / counter-example boundaries / cross-check groups)
python scripts/eval_dd.py <report.md>
```

## Local deterministic audit when no third-party model is available (v1.6)

When the target machine has **no third-party model**, is offline, rate-limited, or privacy-constrained, run this offline deterministic audit (scripts + rules + hooks + synthetic benchmark + evals). It uploads nothing and never executes target code:

```bash
python -I scripts/local_audit.py --selftest                 # self-test: redaction / path confinement / determinism / benchmark
python -I scripts/local_audit.py --benchmark                # synthetic benchmark: precision / recall / F1 / FPR thresholds
python -I scripts/local_audit.py --base <project-dir> --out-dir <out-dir> --json
python -I scripts/local_audit.py --base <project-dir> --out-dir <out-dir> --expect-digest <sha256>
```

- **Local data safety**: offline by default (`network_used=false`), read-only on target, never executes target code, path confinement inside `--base` (out-of-base symlinks flagged as `LA-PATH-001`), secret matches stored only as `match_sha256[:16]` with `redacted=true`, no raw secret/third-party text copied into reports.
- **Audit quality, reliability, validity**: every finding carries `rule_id` + `path#line` evidence refs; rules file sha256; stable `deterministic_sha256` digest across runs; `--benchmark` measures precision/recall/F1/accuracy/FPR on labeled synthetic fixtures (default thresholds ≥0.95, FPR≤0.05); seeded manual-review points stay `pending` and are never auto-signed; fail-closed exit code on high-severity findings or digest mismatch.
- **Rules, hooks, evals**: `rules/local_audit_rules.json`, `hooks/pre-commit` + `hooks/README.md`, `X-01`..`X-06` contract cases in evals; `--strict` also blocks on warnings.
- **Audit label**: without third-party models you may only claim **「本地确定性审计（L1）· 未达独立审计强度」** (deterministic local self-audit, L1; below independent-audit strength). L2 requires real two-person cross-review + signed sampling; L3 independent model audit is an optional bonus — unavailable/rate-limited/refused models must be recorded as unavailable, never faked.
- Full contract: [`references/local-audit-no-third-party.md`](references/local-audit-no-third-party.md). Issue ledger with root causes and fixes: [`references/dd-issue-ledger.md`](references/dd-issue-ledger.md).

## Full-tarball recollect / four-layer relock / independent model audit (v1.4)

For thousand-repository catalogs: code-level T0/P2 full collection, V2 four-layer relock, and independent third-party model audit that can be reproduced on a target machine:

- **Full tarball recollect**: prefer the complete tarball; GitHub source trees > 200MB / 20,000 blobs or 404/unavailable must go into an explicit exception list (selected-file results kept as `raw_sparse_cap_exception`, never presented as a full tarball), written to `data/t0_p2_scope.json`.
- **Four-layer relock**: after `lifecycle_run --update`, rebuild `reuse_boundary` first (`created_at` = `lifecycle_state.generated_at`), then `asset_index` → `composition_graph` → `token_governance` → four-question views; every layer must pass validator / determinism / baseline; no-change incremental `actions=0`.
- **Token governance**: deterministic pilot fixture must be labeled `pilot-fixture`, never claimed as live LLM calls; deterministic fields LLM=0, before/after reduction ≥60% and reproducible.
- **Independent model audit**: each “model × audit pack” runs in an isolated call without the main task context; start with `run_model_audit.py --dry-run`; at least two actually available models, unavailable/limited models recorded honestly; `build_compact_audit_packs.py` builds compact FA/SV packs, `record_final_model_audits.py` parses raw output into result JSON (including GF-01..GF-08).
- **Closure checks**: pass `check_relock_deliverables.py`, V2 Phase 1–5, `EVALS_REUSE_GRAPH` 7/7, `final_acceptance --with-selftests` 36/36, `goal_eval` 8/8, `workflow_review` 7/7; keep explicit exceptions/open items, never fabricate.

### Reusable scripts (`scripts/`, stdlib-only, `--base` points to target project root)

```bash
python -I scripts/run_model_audit.py --base <project-root> --model opencode/subq-savant-1.4-free --pack audit/pack_edge.md --out data/v2_model_reviews/final/edge_subq.txt --dry-run
python -I scripts/build_compact_audit_packs.py --base <project-root>
python -I scripts/record_final_model_audits.py --base <project-root>
python -I scripts/record_final_model_audits.py --selftest
python -I scripts/check_relock_deliverables.py --base <project-root>
python -I scripts/check_relock_deliverables.py --selftest
python -I scripts/local_audit.py --base <project-root> --out-dir local_audit_out --json
```

### Shortest target-machine reproduction

```bash
cp -r github-oss-dd ~/.agents/skills/github-oss-dd
python -I ~/.agents/skills/github-oss-dd/scripts/probe.py --json
python -I ~/.agents/skills/github-oss-dd/evals/run_evals.py     # expect all PASS
python -I ~/.agents/skills/github-oss-dd/scripts/local_audit.py --base . --out-dir local_audit_out --json
python -I ~/.agents/skills/github-oss-dd/scripts/check_relock_deliverables.py --base .
```

Full contracts, thresholds, final GOAL plan, and residual limits: [`references/full-catalog-relock-audit.md`](references/full-catalog-relock-audit.md).

## Task routing, data governance and review-revision without third-party audit (v1.5)

- **Task routing & token policy**: lightweight probe → task tier → script routing → cache/summary/output pruning → budget threshold → failure fallback. Tiers: single-repo quick=`probe+collect_meta+static_scan+present`; single-repo full=8 stages (including `scan_deps`/`crosscheck`/`eval_dd`); batch=resumable + `--no-net` (missing = `NOT_COLLECTED`); thousand-repo full=v1.4 pipeline. Token governance: deterministic fields LLM=0; per call ≤32,000 / per phase ≤500 calls & 8,000,000 tokens / workflow ≤2,000 calls & 24,000,000 tokens; over-limit `deferred` or fallback, never silently continue; ledger tracks tokens/repo, latency, LLM calls, cache hits, success rate.
- **Environment compatibility matrix & script manifest**: `probe.py --json` has `blocking=[]`; optional `browser-use` missing yields explicit degradation, `opencode` is optional and degrades to self-audit. All reusable scripts are listed with input/output schema, applicable tasks, version, test cases, benchmark, fallback, and routing in [`references/script-manifests.md`](references/script-manifests.md); admission requires stdlib-only, cross-project `--base`, `--selftest`, stable output contract.
- **Data governance**: read-only raw evidence, rebuildable derived data, cleanable caches, snapshot-bound `snapshot_id`, incremental no-change `actions=0`, read-only compatibility with old artifacts, `schema_version` migrations with rollback; see [`references/data-governance.md`](references/data-governance.md).
- **Review-revision without third-party audit**: each delivery produces a **review packet** (evidence index, reproduction commands, environment lock, automated check results, cross-review record, sampled manual review points, known risks, revision history; template [`assets/review-packet-template.md`](assets/review-packet-template.md)). Required deterministic self-audit (all PASS to claim delivery): `scripts/eval_dd.py`, `evals/run_evals.py`, `scripts/workflow_review.py`, `scripts/check_relock_deliverables.py --selftest`, plus `scripts/local_audit.py --selftest/--benchmark` for L1/L2 local audit. Independent model audit (≥2 available models, isolated context) is extra strength, not the only channel. Without third-party audit, label **「自审（确定性）·未达独立审计强度」** (self-audit deterministic; below independent-audit strength) and lower confidence; never claim “third-party audited”.
- Tested on this host: `evals/run_evals.py` **69/69 PASS** at v1.5.1 (77 cases after v1.6); `eval_dd` 8/8; `workflow_review.py` 7/7; `check_relock_deliverables.py --selftest` PASS; see [`assets/iteration-review-v3-report.md`](assets/iteration-review-v3-report.md) and review packets v1.5.0 / v1.5.1 / v1.6.0.

## Issue ledger: due-diligence problems and fixes

The [`references/dd-issue-ledger.md`](references/dd-issue-ledger.md) documents 13 concrete issues found during incremental due diligence and their root causes, deterministic fixes, script/rule locations, and regression cases — including snapshot re-lock order, hard-coded count drift, P1 ledger sync, mechanical table append-only merge, non-trigger P2 preservation, candidate overwrite, file-move dedup, sign-off snapshot refresh, phase-report dependency order, token quality gate, missing-model fallback, untrusted-text/secret redaction, and copyright/compliance packaging boundaries.

## Portfolio mode

When users ask for a full portfolio review, all projects, cross-project comparison, which projects are directly usable, or which are marketing hype, follow [`references/portfolio-mode.md`](references/portfolio-mode.md) and do not substitute single-repo READMEs for portfolio evidence. Four-layer acceptance: `EVALS_ACCEPTANCE.md`, `EVALS_RETROSPECTIVE_REPORT.md` (R01–R20), `EVALS_TRUST_HYPE_LANDING.md` (M01–M20), `EVALS_LIFECYCLE.md` (L01–L20). Lifecycle primary key is `repo_id`; new repos are dilligenced, duplicates marked `DUPLICATE_OF`, and only major updates (SemVer major, license change, archive, entry/dependency major, ≥30% files changed, positioning change) are re-judged.

## Copyright, compliance and risk controls

- This repository contains only original scripts, original documentation, the Apache-2.0 `LICENSE`, and the `NOTICE` attribution. It does not bundle third-party source code, full README texts, images, fonts, or other unauthorized copyrighted material. `data-test/` keeps only minimal public metadata fragments needed for regression (dependency manifests/summaries), not target project source code or creative text.
- `local_audit.py` is read-only, offline by default, uploads nothing, and never echoes matched secrets or original text; generated audit outputs and caches are excluded by `.gitignore` to prevent leaking target data or credentials into commits.
- `LA-05` copyright-notice hits are manual-review leads only, not legal advice; remove or replace any suspected third-party copyrighted content promptly.
- If a rights holder believes content in this repository is infringing, please contact the maintainer via GitHub repository issues or GitHub's official notice channels; we will verify and remove/replace the content promptly. The skill provides no instructions to bypass DRM or infringe copyright.
- For redistribution or commercial use, keep `LICENSE`, `NOTICE`, and the attribution shown above.

## Structure

```text
SKILL.md                                     workflow + degradation matrix + portfolio mode
references/validation-rules.md              validation rules (deterministic thresholds scripted)
references/iteration-rules.md               iteration rules (triggers/metrics/change/version/Owner)
references/portability.md                   portability tiers + credential boundaries
references/portfolio-mode.md                portfolio mode + four-layer evals
references/workflow-governance.md           continuous operations: seven closed loops + cadence
references/reuse-graph-contract.md          reuse/composition ontology contract (v1.3)
references/full-catalog-relock-audit.md     full-catalog relock & independent model audit (v1.4)
references/task-routing-token-policy.md     task routing & token policy (v1.5)
references/script-manifests.md              reusable scripts manifest (input/output/tests/benchmark/fallback)
references/data-governance.md               workspace data governance (cache/index/incremental/snapshot/rollback)
references/review-revision.md               review-revision without third-party audit
references/local-audit-no-third-party.md    local deterministic audit (v1.6): offline/redaction/benchmark/hook
references/dd-issue-ledger.md               issue ledger INC-01..INC-13 (root cause -> fix -> regression)
assets/review-packet-template.md            review packet template (8 required sections)
assets/iteration-review-v3-baseline.md      v1.4.0 baseline record
assets/iteration-review-v3-report.md        v3 iteration report
assets/iteration-review-v4-baseline.md      v1.5.1 baseline record
assets/iteration-review-v4-report.md        v4 iteration report (local audit + issue ledger)
LICENSE                                     Apache License 2.0
NOTICE                                      copyright/author/source/attribution notice
scripts/                                    probe / collect_meta / static_scan / scan_deps / crosscheck
                                             / present / eval_dd (stdlib-only)
                                             + run_model_audit / build_compact_audit_packs
                                             / record_final_model_audits / check_relock_deliverables
                                             + workflow_review (v1.5)
                                             + local_audit (v1.6 offline deterministic audit)
rules/                                       local_audit_rules.json
hooks/                                       pre-commit hook example + install README
assets/                                      templates + CHANGELOG + release notes + review packets
examples/                                    failure / success / test walkthrough / degradation drills
tests/                                       portability and scripted regression records
evals/                                       trigger / output quality / portfolio / governance / local-audit contract cases
data-test/                                   minimal pika public metadata fixture
```

## Continuous operations and workflow review-revision

For periodic retrospective, handoff, workflow review, or skill iteration, follow [`references/workflow-governance.md`](references/workflow-governance.md): weekly incremental scan + handoff, monthly portfolio retrospective + workflow review-revision, quarterly skill iteration review, event triggers (eval FAIL, missing source, new risk pattern, user restart). Handoffs must record `snapshot_id`, Evals, human sign-off, open items, and next actions; never fabricate sign-off. All seven loops must PASS before claiming a healthy workflow.

## Five-dimension selection evidence pack (v1.7)

- Collect (read-only GitHub; the only network step): `python -I scripts/collect_selection.py <snapshot-dir> [--ref auto|tag|commit]` → `selection_snapshot/` (manifest + frozen text files + issues/releases API snapshots). Full tarball first within 200MB / 20,000 blobs; fallback to whitelist API text marked `partial`.
- Analyze offline (no network, no execution, no LLM): `python -I scripts/selection_scan.py <snapshot-dir>` → `selection.json` (`selection.v1`) with `license_evidence`, `claim_evidence`, `eval_evidence_presence`, `readiness_signals`, `fit_inputs`, `findings`, `gaps`, `dd_summary` and `deterministic_sha256`.
- Rules: `DD-LIC-001..004`, `DD-CLAIM-001`, `DD-EVAL-001..002`, `DD-PROD-001..002`, `DD-FIT-001`; new DD rules are INFO/WARN only (never auto RED). `fit_inputs.fit_conclusion` is always `not_provided`; `assessment_maturity` is never emitted.
- Completeness gate: `full` / `partial` / `not_collected`; partial snapshots never emit absence phrases, `not_found`, `not_evidenced` or absence findings.
- Self-check / benchmark: `python -I scripts/selection_scan.py --selftest`, `python -I scripts/selection_scan.py --benchmark`; `local_audit.py --benchmark` keeps its existing security/injection/copyright benchmark unchanged.
- Report gate: `python -I scripts/eval_dd.py <report.md> --selection <selection.json>` appends S1–S7 checks; without `--selection` old E1–E8 behavior is unchanged.
- Contract: [`references/selection-evidence.md`](references/selection-evidence.md).

## Report card, detailed report and versioned incremental reports (v1.8)

- Compile offline (zero network, zero LLM, no target execution): `python -I scripts/report_compile.py <snapshot-dir> --reports-root <reports-root> [--new-round] [--lang zh,en] [--narrative-dir <dir>] [--review <json>]`.
- Each unique `repo_id` gets an immutable version chain `1.0 → 1.1 → 1.2 …` with `report.json` (`report.v1`), `narratives.<lang>.json`, `REPORT.md`/`REPORT.en.md`, `DIFF.md` (1.1+), `state.json`, `events.jsonl` and `LATEST.json`.
- One-page report card (fixed five blocks, max 5 priority human-review signals, no overall score/fit verdict) + nine detailed chapters: identity/license, card, supply-chain evidence, zero-code reproduction guide, known negative evidence vs pending risks, related projects/toolbox, seven candidate reusable-asset categories, profile markers/sign-off, version diff.
- Reuse/invalidation by fact/narrative hashes; `summary_only` when the previous raw snapshot is unavailable; `resolved` only means “not re-triggered in this version”. Human sign-off (`profile`/`pilot`) and revisions create new immutable versions; stale bound hashes fail closed; unsigned markers stay `pending`.
- Without narrative files, the compiler emits deterministic fallback summaries; invalid narrative evidence refs fall back and are logged. `pilot_verified` is required before any “verified/equivalent” wording; reuse-asset candidates are never auto-promoted to `human_verified`.
- Batch: `--batch-root` compiles one report per unique `repo_id`; fork/upstream aliases attach to the existing archive; same name with a different owner is separate. `--selftest` verifies offline imports, idempotence, language addition, incremental reuse/diff, sign-off and state rebuild.
- Contract: [`references/report-contract.md`](references/report-contract.md).

## Version

- v1.7.0 (2027-01-01) — five-dimension selection evidence pack: `collect_selection.py`, `selection_scan.py`, DD-* rules, S1–S7 report gates, 95 evals, synthetic selection benchmark; only INFO/WARN for new DD rules and L1 deterministic self-audit.

- v1.6.0 (2026-12-24) — offline local deterministic audit (no third-party model): `local_audit.py` + rules + hooks + synthetic benchmark (precision/recall/F1/FPR) + deterministic digest + bilingual README (English home, Chinese `README.zh-CN.md`) + issue ledger INC-01..INC-13.
- v1.5.1 (2026-12-23) — review v3 patch: actual review packets, real `workflow_review` checks, stage-level retrospective, success-rate comparison, measured benchmarks (69/69 PASS).
- v1.5.0 (2026-12-23) — task routing / token policy, data governance, script manifest, review-revision without third-party audit, `workflow_review` (67/67 PASS).
- v1.4.0 (2026-12-23) — full-tarball recollect / four-layer relock / independent model audit reusable scripts and contracts (55/55 PASS).
- v1.3.1 (2026-12-18) — Apache-2.0 license, attribution emphasis, GitHub search metadata sync (47/47 PASS).

See [`assets/CHANGELOG.md`](assets/CHANGELOG.md) for the full history.

License: Apache License 2.0 (`LICENSE`); see `NOTICE` for copyright, author/source attribution, and redistribution requirements.
- v1.8.0（2027-01-01）——报告卡 + 九章详细报告 + 版本化增量报告：`report_compile.py`、`report_rules.json`、`report.v1`、章节复用/失效、diff、人工签核、多语言、17 个新 evals（112/112）；L1 确定性自审。
- v1.8.1 (2027-01-01) — patch: one-command `install.py` with rollback/verification, bilingual SOP (install/reproduce/incremental update/troubleshooting/TDD bug-fix), bilingual quick summaries, updated GitHub description/topics/labels; offline collector selftest 13/13.
