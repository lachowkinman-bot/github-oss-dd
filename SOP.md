# SOP: Install, Reproduce, Update and Fix (English)

For first-time users and agents: follow these steps to install from the Release source package, run verification, produce a due-diligence report, update versions incrementally, and troubleshoot failures. Requires **Python 3.10+** (`python3` or `python`); **no pip packages** are needed. Remote collection additionally needs `gh` (logged in) or `GH_TOKEN`, or a working `curl`.

## 1. Install

### 1.1 From the GitHub Release source package (recommended)

1. Open [Releases](https://github.com/lachowkinman-bot/github-oss-dd/releases) and download `github-oss-dd-v1.8.1.zip`.
2. Extract it and enter the versioned top-level directory:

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

- Default target is `~/.agents/skills/github-oss-dd`; override with `--target <skill-dir>`.
- `--full` runs all self-tests plus the 112-case eval suite after copying; without it, five offline self-tests run. Verification failure restores any previous installation and exits non-zero.
- `--dry-run` prints the plan only. The installer never runs `pip` and skips `.git`, caches, outputs and zip files.

### 1.2 From git

```bash
git clone --branch v1.8.1 --depth 1 https://github.com/lachowkinman-bot/github-oss-dd.git
cd github-oss-dd
python install.py --full
```

Manual alternative: copy/rename this directory to `~/.agents/skills/github-oss-dd`. Prefer `install.py` for atomic replacement, rollback and post-install verification.

### 1.3 Verify

```bash
python -I ~/.agents/skills/github-oss-dd/scripts/report_compile.py --selftest
python -I ~/.agents/skills/github-oss-dd/scripts/selection_scan.py --selftest
python -I ~/.agents/skills/github-oss-dd/evals/run_evals.py
```

Expected: `SELFTEST: PASS (12/12)`, `SELFTEST: PASS (16/16)`, `EVALS: 112/112 PASS`.

## 2. Reproduce a complete due-diligence report

Let `$DD` be the installed skill directory and `$WORK` the workspace. Example repository: `owner/repo`.

```bash
export DD="$HOME/.agents/skills/github-oss-dd"
export WORK="$HOME/dd-work"
mkdir -p "$WORK"
python -I "$DD/scripts/probe.py" --json

# 1) metadata snapshot (default branch)
python -I "$DD/scripts/collect_meta.py" owner/repo --out "$WORK" --as-of 2027-01-01
export SNAP="$WORK/owner__repo"

# 2) frozen evidence collection (auto = latest non-prerelease tag, else default head; or --ref v1.2.0 / commit)
python -I "$DD/scripts/collect_selection.py" "$SNAP" --ref auto

# 3) offline five-dimension evidence (no network, no LLM, no target execution)
python -I "$DD/scripts/selection_scan.py" "$SNAP"

# 4) compact mechanical summary (optional)
python -I "$DD/scripts/present.py" "$SNAP"

# 5) project report card + nine-chapter report (zh default; add --lang zh,en for English)
python -I "$DD/scripts/report_compile.py" "$SNAP" --reports-root "$WORK/reports" --lang zh
```

Windows PowerShell: replace `$HOME` with `%USERPROFILE%` if needed and use backslashes, e.g. `$DD = Join-Path $HOME ".agents\skills\github-oss-dd"`.

Outputs:

- `$SNAP/selection.json`: five-dimension evidence (`license_evidence`, `claim_evidence`, `eval_evidence_presence`, `readiness_signals`, `fit_inputs`), `findings`, `gaps`, `dd_summary`.
- `$WORK/reports/<repo_id>/v1.0/{REPORT.md, REPORT.en.md?, report.json, narratives.<lang>.json}`; `LATEST.json`, `state.json`, `events.jsonl` beside versions.
- The report card is section `S2 Report card` in `REPORT.md` and `report_card` in `report.json`.

Boundaries: `partial` snapshots never emit absence statements; the report card has no overall score/fit verdict; license/CLA signals need legal confirmation; unverified reproduction steps do not guarantee equivalent results.

## 3. Incremental update (1.1, 1.2, ...)

Keep the old snapshot directory intact; collect the new state into a new directory and compile against the same reports root:

```bash
python -I "$DD/scripts/collect_meta.py" owner/repo --out "$WORK/new" --as-of 2027-02-01
export NEW="$WORK/new/owner__repo"
python -I "$DD/scripts/collect_selection.py" "$NEW" --ref auto
python -I "$DD/scripts/selection_scan.py" "$NEW"
python -I "$DD/scripts/report_compile.py" "$NEW" --reports-root "$WORK/reports" --lang zh,en
```

- Identical evidence/rules/sign-off and no `--new-round`: idempotent `status=unchanged`, no new version.
- `--new-round` with unchanged evidence creates the next minor with `change_types=["no_material_change"]`.
- Missing/modified previous raw snapshot -> `diff_scope=summary_only` (not "no change"); never edit files inside old `v1.x/` directories.

### 3.1 Optional narratives

Without narrative files, the compiler emits deterministic fallback summaries. Supply `narrative.zh.json` / `narrative.en.json`:

```json
{"lang": "en", "writer": {"id": "my-agent", "version": "1"},
 "sections": {"S1_identity": {"content": "Curated English summary grounded in frozen evidence.",
                               "evidence_refs": ["EV-0001"]}}}
```

Every `evidence_refs` ID must exist; invalid refs fall back and are logged. Changing prose for an existing language creates a new `report_revision`; adding a new language to the same version only adds that language's files (no version bump, `report.json` unchanged).

### 3.2 Human profile / pilot sign-off

Read `sections.S8_profile_signoff.facts.signoff_targets` from the latest `report.json`: `profile_evidence_hash` and `reproduction_basis_hash`. A **real reviewer** submits `--review <json>`:

```json
{"review_type": "profile", "reviewer": "<real-reviewer>", "reviewed_at": "2027-02-02T10:00:00Z",
 "review_notes": "real human review",
 "bound_hash": "<profile_evidence_hash from latest report>",
 "payload": {"completion_marker": "partial", "unfinished_demo_flag": "no",
             "maturity_marker": {"overall": "中规中矩", "axes": {"authenticity_reliability": "中规中矩"}}}}
```

For pilot sign-off use `"review_type": "pilot"`, `bound_hash = reproduction_basis_hash`, and `"value": "pilot_verified" | "pilot_failed"`. Stale/mismatched hashes or invalid values fail closed. Sign-off/revision creates a new immutable minor version; evidence changes invalidate sign-off back to `pending`. Only `pilot_verified` permits "verified / equivalent result" wording. Synthetic `fixture-reviewer` data is test-only.

## 4. Troubleshooting and repair

| Symptom | Cause | Fix |
|---|---|---|
| `python` not found | Python missing | Install Python 3.10+ and use `python3` or full path |
| `probe.py` `blocking` non-empty | Missing `gh`/`curl` | Install or `gh auth login`; use env vars or keyring only, never paste secrets into files/chat |
| `partial` / `whitelist` collection | Tarball over 200MB / 20,000 blobs, network/API failure, pagination truncation | Expected fail-closed degradation: only seen evidence allowed, no absence claims; re-auth/retry if full needed |
| `selection.json missing` / `NOT_COLLECTED` | `selection_scan.py` not run or old snapshot lacks `selection_snapshot` | Run `collect_selection.py` then `selection_scan.py`; recollect old snapshots |
| `NOT_COLLECTED(repo_id_missing)` | `meta.json.id` missing/non-numeric | Re-collect with `collect_meta.py`; do not invent an id |
| `bound_hash mismatch` | Review used stale evidence/version | Copy hash from latest `report.json` `signoff_targets`; re-review if evidence changed |
| `version directory already exists` | Manual directory or interrupted non-atomic write | Never overwrite old versions; inspect `v1.x` or use a fresh reports root |
| `diff_scope=summary_only` | Previous raw snapshot removed/modified | Keep each round's snapshot; summary-only is not "no change" |
| `evals/run_evals.py` FAIL | Contract regression or environment issue | Read `[FAIL] <id>`; run `probe.py`; use `--keep-tmp` to inspect fixture; fix until 112/112 |
| `workflow_review.py` FAIL | Manifest/required file/threshold drift | Sync `references/script-manifests.md`, required release artifacts, counts; rerun `--base .` |
| `install.py` incomplete package | Ran outside extracted top-level directory | `cd` into `github-oss-dd-vX.Y.Z/` and run `install.py`; do not copy only `scripts/` |
| Import/module missing after install | Ran scripts from the zip directory instead of installed copy | Use `install.py` and run from `~/.agents/skills/github-oss-dd` |
| Garbled Chinese output | Console encoding | Use PowerShell 7 / UTF-8 terminal or `python -X utf8` |

## 5. Fixing a bug (TDD)

1. Record the failing command, expected vs actual, input snapshot/fixture and version.
2. Add/update a synthetic fixture or contract assertion under `evals/` (never commit real repo text or secrets); watch it fail (RED).
3. Make the minimal fix in scripts/rules/docs; run relevant `--selftest` and `python -I evals/run_evals.py` until GREEN (112/112 or higher); `workflow_review.py --base .` must pass.
4. Update `assets/CHANGELOG.md`, contracts and version; tag, create `git archive` zip + `.sha256`, upload GitHub Release, verify clean install.
5. Never fabricate sign-off, delete old cases, or weaken fail-closed gates to make tests pass.

## 6. Release checklist

```bash
python -I evals/run_evals.py
python -I scripts/report_compile.py --selftest
python -I scripts/workflow_review.py --base .
git archive --format=zip --prefix=github-oss-dd-v1.8.1/ -o ../github-oss-dd-v1.8.1.zip v1.8.1
# create .sha256, gh release create v1.8.1 ... --latest, then install-test the zip in a fresh directory
```
