#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""install.py — install the github-oss-dd skill from a release zip/clone to a target skill dir.

Usage:
  python install.py [--source <dir>] [--target <dir>] [--full] [--no-verify] [--dry-run]

Default target: ~/.agents/skills/github-oss-dd
Default quick verification: report_compile, selection_scan, collect_selection, local_audit,
workflow_review selftests (all offline). --full additionally runs evals/run_evals.py.
The installer stages to a sibling temp directory, keeps a backup until verification passes,
and restores the old installation if verification fails. No third-party Python packages needed.
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REQUIRED = [
    "SKILL.md", "README.md", "LICENSE", "NOTICE", "install.py",
    "scripts/probe.py", "scripts/selection_scan.py", "scripts/report_compile.py",
    "scripts/local_audit.py", "scripts/workflow_review.py",
    "rules/selection_rules.json", "rules/report_rules.json", "evals/run_evals.py",
]
IGNORE = shutil.ignore_patterns(
    ".git", ".probe-cache", "__pycache__", "*.pyc", "*.pyo", ".pytest_cache",
    "local_audit_out", "*.tmp", "evals.out", "*.zip", "*.zip.sha256",
)
QUICK_CHECKS = [
    ("report_compile --selftest", ["scripts/report_compile.py", "--selftest"]),
    ("selection_scan --selftest", ["scripts/selection_scan.py", "--selftest"]),
    ("collect_selection --selftest", ["scripts/collect_selection.py", "--selftest"]),
    ("local_audit --selftest", ["scripts/local_audit.py", "--selftest"]),
    ("workflow_review --selftest", ["scripts/workflow_review.py", "--selftest"]),
]
FULL_CHECKS = [("evals/run_evals.py", ["evals/run_evals.py"])]


def _run_check(target, name, args):
    cmd = [sys.executable, "-I", str(target / args[0])] + args[1:]
    try:
        p = subprocess.run(cmd, cwd=str(target), capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=240)
        out = (p.stdout or "").strip().splitlines()
        tail = out[-1] if out else ((p.stderr or "").strip().splitlines()[-1] if (p.stderr or "").strip() else "")
        return p.returncode == 0, p.returncode, tail[:200]
    except Exception as e:
        return False, 1, "%s: %s" % (type(e).__name__, e)


def verify_target(target, full=False):
    checks = list(QUICK_CHECKS) + (list(FULL_CHECKS) if full else [])
    results = []
    for name, args in checks:
        ok, rc, tail = _run_check(target, name, args)
        results.append({"name": name, "ok": ok, "rc": rc, "tail": tail})
    return results


def install(source, target, full=False, dry_run=False, verify=True):
    source = Path(source).resolve()
    target = Path(target).expanduser().resolve()
    if source == target:
        raise RuntimeError("source and target are the same directory; extract the zip or clone elsewhere first")
    missing = [rel for rel in REQUIRED if not (source / rel).is_file()]
    if missing:
        raise RuntimeError("source is not a complete github-oss-dd package; missing: " + ", ".join(missing))
    if dry_run:
        plan = {"source": str(source), "target": str(target), "full": bool(full), "verify": bool(verify),
                "checks": [n for n, _ in (QUICK_CHECKS + (FULL_CHECKS if full else []))] if verify else []}
        print("INSTALL_DRY_RUN " + __import__("json").dumps(plan, ensure_ascii=False))
        return 0, plan
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp_root = Path(tempfile.mkdtemp(prefix=".github-oss-dd-install-", dir=str(target.parent)))
    staging = tmp_root / target.name
    shutil.copytree(source, staging, ignore=IGNORE)
    backup = None
    swapped = False
    try:
        if target.exists():
            backup = target.parent / (target.name + ".bak-" + time.strftime("%Y%m%d%H%M%S"))
            if backup.exists():
                shutil.rmtree(backup)
            os.replace(str(target), str(backup))
        os.replace(str(staging), str(target))
        swapped = True
        results = verify_target(target, full=full) if verify else []
        all_ok = all(r["ok"] for r in results) if verify else True
        if verify:
            for r in results:
                print("INSTALL_VERIFY [%s] %s rc=%s | %s" % ("PASS" if r["ok"] else "FAIL", r["name"], r["rc"], r["tail"]))
        if not all_ok:
            # restore the previous installation on failed verification
            if target.exists():
                shutil.rmtree(target, ignore_errors=True)
            if backup and backup.exists():
                os.replace(str(backup), str(target))
                backup = None
            swapped = False
            print("INSTALL: FAIL (verification failed; previous installation restored if present)")
            return 2, {"results": results, "target": str(target), "restored": True}
        if backup and backup.exists():
            shutil.rmtree(backup, ignore_errors=True)
            backup = None
        passed = sum(1 for r in results if r["ok"])
        print("INSTALL: PASS target=%s checks=%d/%d full=%s" % (target, passed, len(results), bool(full)))
        return 0, {"target": str(target), "results": results, "checks_passed": passed, "checks_total": len(results)}
    except Exception:
        if swapped and target.exists():
            shutil.rmtree(target, ignore_errors=True)
        if backup and backup.exists() and not target.exists():
            os.replace(str(backup), str(target))
            backup = None
        raise
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="Install github-oss-dd skill from a release zip/clone.")
    ap.add_argument("--source", default=str(HERE), help="extracted release / clone directory (default: this script's directory)")
    ap.add_argument("--target", default=str(Path.home() / ".agents" / "skills" / "github-oss-dd"),
                    help="target skill directory (default: ~/.agents/skills/github-oss-dd)")
    ap.add_argument("--full", action="store_true", help="also run evals/run_evals.py during verification")
    ap.add_argument("--no-verify", action="store_true", help="skip post-install verification")
    ap.add_argument("--dry-run", action="store_true", help="only print the install plan")
    args = ap.parse_args()
    try:
        rc, _ = install(args.source, args.target, full=args.full, dry_run=args.dry_run, verify=not args.no_verify)
        return rc
    except Exception as e:
        print("INSTALL: ERROR " + str(e))
        return 1


if __name__ == "__main__":
    sys.exit(main())
