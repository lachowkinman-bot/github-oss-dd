# Local audit hooks (offline, deterministic)

`hooks/pre-commit` runs `scripts/local_audit.py` against the target repository
before each commit. It is offline, read-only on the target files, and writes
reports only under `local_audit_out/` (override with `LOCAL_AUDIT_OUT_DIR`).
It never calls a network service or a third-party model.

## Install

### Per repository (recommended)

```bash
# from the target repository root
cp <skill-dir>/hooks/pre-commit .git/hooks/pre-commit
chmod +x .git/hooks/pre-commit
export GITHUB_OSS_DD_HOME="<skill-dir>"   # or install to ~/.agents/skills/github-oss-dd
```

Alternatively point Git at the skill hooks directory (the hook resolves the
target repository from `git rev-parse --show-toplevel`):

```bash
git config core.hooksPath "<skill-dir>/hooks"
```

### Global skill directory

If the skill is installed at `~/.agents/skills/github-oss-dd`, the hook finds it
automatically without `GITHUB_OSS_DD_HOME`.

### Windows

Run commits from Git Bash / WSL, or invoke the same deterministic check
manually before committing:

```bat
python -I <skill-dir>/scripts/local_audit.py --base . --out-dir local_audit_out
```

## Behavior

- Exit `0`: `PASS` or `WARN` (unless `LOCAL_AUDIT_STRICT=1`, which treats WARN as blocking).
- Exit `1`: `FAIL` (high-severity secret, path escape, sensitive key file, or invalid rules).
- Set `LOCAL_AUDIT_STRICT=1` to block on warnings too (for example third-party
  copyright notice lines that need manual provenance review).
- Set `LOCAL_AUDIT_OUT_DIR=<dir>` to choose where `local_audit_report.json` and
  `local_audit_review_packet.md` are written.
- Add `local_audit_out/` to `.gitignore` so generated evidence is not committed.

## What it does not do

- It does not execute target code, install dependencies, or upload data.
- It does not replace human legal review or independent third-party model audit.
- It reports `L1` deterministic self-audit strength only; do not label it
  "third-party audited".
