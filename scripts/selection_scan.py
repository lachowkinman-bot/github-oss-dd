# -*- coding: utf-8 -*-
"""selection_scan.py — offline deterministic five-dimension selection evidence scan (v1.7).

Usage:
  python -I scripts/selection_scan.py <snapshot_dir> [--rules rules/selection_rules.json] [--json]
  python -I scripts/selection_scan.py --selftest
  python -I scripts/selection_scan.py --benchmark

Reads only <snapshot_dir>/selection_snapshot/ (manifest + frozen text files + frozen API
datasets) and writes <snapshot_dir>/selection.json. Zero network, zero LLM, zero target
code execution. Missing/corrupt manifests fail closed with snapshot_completeness
"not_collected" and exit code 2.
"""
import argparse
import ast
import hashlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from selection_checks import common, license_checks, claim_checks, eval_checks, readiness_checks, fit_checks  # noqa: E402
from selection_checks.synthetic import build_snapshot, clean_repo_files, clean_issues, clean_releases  # noqa: E402

ROOT = HERE.parent
DEFAULT_RULES = ROOT / "rules" / "selection_rules.json"
TOOL_VERSION = "selection_scan.v1"
DIMENSIONS = ("license", "claims", "evaluation", "readiness", "fit")
DIMENSION_TO_MODULE = {
    "license": "license_evidence",
    "claims": "claim_evidence",
    "evaluation": "eval_evidence_presence",
    "readiness": "readiness_signals",
    "fit": "fit_inputs",
}
ALL_DD_RULES = [
    "DD-LIC-001", "DD-LIC-002", "DD-LIC-003", "DD-LIC-004", "DD-CLAIM-001",
    "DD-EVAL-001", "DD-EVAL-002", "DD-PROD-001", "DD-PROD-002", "DD-FIT-001",
]
FORBIDDEN_IMPORTS = {
    "urllib", "urllib2", "urllib3", "http", "https", "socket", "ssl", "ftplib",
    "requests", "httpx", "aiohttp", "websocket", "paramiko", "subprocess",
}


def load_rules(path=None):
    p = Path(path or DEFAULT_RULES)
    raw = p.read_bytes()
    rules = json.loads(raw.decode("utf-8"))
    return rules, hashlib.sha256(raw).hexdigest()


def _base_report(rules, rules_sha):
    return {
        "schema_version": "selection.v1",
        "tool_version": TOOL_VERSION,
        "repo": None,
        "head_sha": None,
        "as_of": None,
        "snapshot_id": None,
        "snapshot_completeness": "not_collected",
        "network_used": False,
        "executed_target_code": False,
        "rules": {"version": rules.get("version", "unknown"), "sha256": rules_sha},
        "modules": {},
        "evidence_index": [],
        "findings": [],
        "gaps": [{"code": "SELECTION_SNAPSHOT_MISSING", "dimension": "meta",
                  "reason": "selection_snapshot/manifest.json 缺失或损坏，不能运行选型证据扫描"}],
        "dd_summary": {
            "dimensions": {d: {"coverage": "not_collected", "finding_counts": {"RED": 0, "WARN": 0, "INFO": 0}, "gap_codes": []}
                           for d in DIMENSIONS},
            "human_review_required": True,
            "gaps": [{"code": "SELECTION_SNAPSHOT_MISSING", "dimension": "meta",
                      "reason": "selection_snapshot/manifest.json 缺失或损坏，不能运行选型证据扫描"}],
        },
        "limits": ["snapshot evidence missing or corrupt; no absence claims are allowed"],
    }


def _not_collected_modules():
    mods = {}
    mods["license_evidence"] = {"status": "not_collected", "cross_snapshot_variant_check": "not_collected",
                                "sources": [], "conflicts": [], "cla_dco_signals": [], "additional_terms": [],
                                "license_zone": {"use_context": "commercial_closed", "license_id": "UNKNOWN",
                                                 "zone": "UNKNOWN", "basis": "not_collected"}}
    mods["claim_evidence"] = {"status": "not_collected", "claims": [], "status_counts": {}}
    mods["eval_evidence_presence"] = {
        "status": "not_collected",
        "assets": {"state": "not_collected", "count": 0, "items": []},
        "results": {"state": "not_collected", "count": 0, "paths": []},
        "reproduction_materials": {"state": "not_collected", "present_fields": [], "items": []},
        "failure_cases": {"state": "not_collected", "paths": []},
        "explicit_negative_evidence": {"state": "not_collected", "count": 0, "items": []},
        "negative_evidence": [], "uninterpretable_metrics": [], "reproducibility_gaps": [],
        "scale_facts": [], "absence_statement": None,
    }
    mods["readiness_signals"] = {
        "status": "not_collected",
        "security_policy": {"status": "not_collected", "present": False, "paths": [], "contact_channels": [], "named_channel": False},
        "codeowners": {"status": "not_collected", "present": False, "paths": []},
        "releases": {"status": "not_collected", "window_count": None, "valid_semver_count": None},
        "issues": {"status": "not_collected", "scanned_count": None, "buckets": {}},
    }
    mods["fit_inputs"] = {
        "data_scale_evidence": [], "external_dependencies": [], "runtime_requirements": {},
        "license_commercial_constraints": {"use_context": "commercial_closed", "license_id": "UNKNOWN", "zone": "UNKNOWN"},
        "documentation_claims_evidence": {"status_counts": {}, "claim_ids": []},
        "eval_evidence_presence_ref": "selection.json#/modules/eval_evidence_presence",
        "missing_inputs": ["all"], "fit_conclusion": "not_provided",
    }
    return mods


def analyze_snapshot(snapshot_dir, rules=None, rules_sha=None):
    snap = Path(snapshot_dir)
    if rules is None:
        rules, rules_sha = load_rules()
    ctx = common.Context(snap, rules)
    if not ctx.manifest_ok or ctx.completeness == "not_collected":
        rep = _base_report(rules, rules_sha or "")
        rep["modules"] = _not_collected_modules()
        rep["deterministic_sha256"] = common.canonical_sha256({k: v for k, v in rep.items() if k != "deterministic_sha256"})
        return rep
    license_mod, license_facts = license_checks.run(ctx)
    claim_mod = claim_checks.run(ctx)
    eval_mod = eval_checks.run(ctx)
    readiness_mod = readiness_checks.run(ctx)
    fit_mod = fit_checks.run(ctx, license_mod, license_facts, claim_mod, eval_mod)
    findings = sorted(ctx.findings, key=lambda f: (
        f.get("rule_id", ""), (f.get("evidence") or [{}])[0].get("path", ""),
        (f.get("evidence") or [{}])[0].get("line", 0), f.get("reason", ""),
        json.dumps(f.get("claim_id", ""), ensure_ascii=False)))
    gaps = sorted(ctx.gaps, key=lambda g: (g.get("dimension", ""), g.get("code", ""), g.get("reason", "")))
    modules = {
        "license_evidence": license_mod,
        "claim_evidence": claim_mod,
        "eval_evidence_presence": eval_mod,
        "readiness_signals": readiness_mod,
        "fit_inputs": fit_mod,
    }
    coverage = "complete" if ctx.is_full else "limited"
    dims = {}
    for d in DIMENSIONS:
        dim_find = [f for f in findings if f.get("dimension") == d]
        counts = {"RED": 0, "WARN": 0, "INFO": 0}
        for f in dim_find:
            counts[f.get("severity", "INFO")] = counts.get(f.get("severity", "INFO"), 0) + 1
        dims[d] = {
            "coverage": coverage,
            "finding_counts": counts,
            "gap_codes": sorted({g["code"] for g in gaps if g.get("dimension") == d}),
        }
    hr = bool(any(f.get("human_review_required") for f in findings) or gaps)
    summary = {"dimensions": dims, "human_review_required": hr, "gaps": gaps}
    limits = []
    if ctx.is_partial:
        limits.append("snapshot_completeness=partial: only seen evidence is reported; absence and not_evidenced conclusions are forbidden")
    for r in (ctx.manifest.get("truncation_reasons") or []):
        limits.append("truncation: " + str(r))
    api = ctx.api_meta("issues")
    if api.get("truncated"):
        limits.append("issues dataset truncated: DD-PROD-002 counts apply to the scanned window only")
    api_r = ctx.api_meta("releases")
    if api_r.get("truncated"):
        limits.append("releases window truncated: SemVer facts apply to the fetched window only")
    limits.append("heuristic claim matching is lexical and can miss paraphrases; low match is an open item, never proof of absence")
    limits.append("license/CLA/additional-term outputs are factual signals requiring legal confirmation, not legal advice")
    limits.append("issue keyword hits are candidate signals, not confirmed defects or vulnerabilities")
    limits.append("fit_inputs are discussion inputs only; fit_conclusion is always not_provided")
    report = {
        "schema_version": "selection.v1",
        "tool_version": TOOL_VERSION,
        "repo": ctx.manifest.get("repo"),
        "head_sha": ctx.manifest.get("head_sha"),
        "as_of": ctx.manifest.get("as_of"),
        "snapshot_id": ctx.manifest.get("snapshot_id"),
        "snapshot_completeness": ctx.completeness,
        "network_used": False,
        "executed_target_code": False,
        "rules": {"version": rules.get("version", "unknown"), "sha256": rules_sha},
        "modules": modules,
        "evidence_index": ctx.evidence,
        "findings": findings,
        "gaps": gaps,
        "dd_summary": summary,
        "limits": limits,
    }
    report = common.redact_obj(report)
    report["deterministic_sha256"] = common.canonical_sha256(report)
    return report


def _write_report(snapshot_dir, report):
    p = Path(snapshot_dir) / "selection.json"
    p.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return p


def _iter_imports(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    tops = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                tops.add(a.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.module:
            tops.add((node.module or "").split(".")[0])
    return tops


def selftest():
    checks = []

    def ck(name, ok, detail=""):
        checks.append((name, bool(ok), detail))

    rules, rsha = load_rules()
    # static no-network / no-exec import graph check
    files = [Path(__file__)] + sorted((HERE / "selection_checks").glob("*.py"))
    bad_imports = {}
    for f in files:
        try:
            got = sorted(_iter_imports(f) & FORBIDDEN_IMPORTS)
            if got:
                bad_imports[f.name] = got
        except Exception as e:
            bad_imports[f.name] = ["AST_ERROR:" + type(e).__name__]
    ck("no network/exec imports in analyzer import graph", not bad_imports, str(bad_imports))
    ck("rules sha256 64 hex", len(rsha) == 64)
    tmp = Path(tempfile.mkdtemp(prefix="selection-selftest-"))
    try:
        clean = tmp / "clean"
        build_snapshot(clean, clean_repo_files(), clean_issues(), clean_releases(),
                       meta={"id": 1001, "full_name": "fixture/clean", "license": {"spdx_id": "MIT"}})
        r1 = analyze_snapshot(clean, rules, rsha)
        r2 = analyze_snapshot(clean, rules, rsha)
        ck("clean schema and modules", r1.get("schema_version") == "selection.v1" and
           set(r1.get("modules", {})) == {"license_evidence", "claim_evidence", "eval_evidence_presence", "readiness_signals", "fit_inputs"})
        ck("offline flags false", r1.get("network_used") is False and r1.get("executed_target_code") is False)
        ck("deterministic digest repeatable", r1.get("deterministic_sha256") == r2.get("deterministic_sha256"))
        ck("fit_conclusion fixed", r1["modules"]["fit_inputs"].get("fit_conclusion") == "not_provided")
        ck("finding shape", all(set(("rule_id", "severity", "evidence", "reason", "human_review_required")) <= set(f) and
                                f["evidence"] and f["human_review_required"] is True and f["severity"] in ("INFO", "WARN")
                                for f in r1.get("findings", [])))
        ck("no DD finding auto RED", not any(f.get("severity") == "RED" for f in r1.get("findings", []) if str(f.get("rule_id", "")).startswith("DD-")))
        ck("evidence refs resolve", all(e["ref"] in {x["ref"] for x in r1["evidence_index"]} for f in r1["findings"] for e in f["evidence"]))
        # clean fixture should not trigger negative absence/license/security/eval findings
        rules_found = {f["rule_id"] for f in r1.get("findings", [])}
        ck("clean fixture no DD-LIC/EVAL/PROD findings", not (rules_found & {"DD-LIC-001", "DD-LIC-002", "DD-LIC-003", "DD-LIC-004", "DD-EVAL-001", "DD-EVAL-002", "DD-PROD-001", "DD-PROD-002"}),
           str(sorted(rules_found)))
        # partial snapshot: no absence statement, no not_evidenced, no absent findings
        partial = tmp / "partial"
        build_snapshot(partial, {"README.md": "# Minimal\n\n## Overview\n\nNo eval files were fetched.\n"},
                       [], [], completeness="partial", meta={"id": 1002, "full_name": "fixture/partial"})
        rp = analyze_snapshot(partial, rules, rsha)
        evp = rp["modules"]["eval_evidence_presence"]
        ck("partial snapshot has no absence statement", evp.get("absence_statement") is None and
           evp["assets"]["state"] == "not_collected")
        ck("partial snapshot produces no DD-EVAL-001/not_evidenced",
           not any(f["rule_id"] == "DD-EVAL-001" for f in rp["findings"]) and
           all(c["status"] != "not_evidenced" for c in rp["modules"]["claim_evidence"]["claims"]))
        ck("partial findings avoid DD-LIC/PROD absence findings",
           not any(f["rule_id"] in ("DD-LIC-001", "DD-PROD-001") for f in rp["findings"]))
        # full snapshot with no eval assets -> exact phrase + DD-EVAL-001
        noeval = tmp / "noeval"
        build_snapshot(noeval, {
            "README.md": "# Tool\n\n## Workflow Engine\n\n- Build distributed workflow scheduler\n",
            "LICENSE": "MIT License\n\nPermission is hereby granted, free of charge, to any person obtaining a copy\n",
            "SECURITY.md": "Report issues to security@example.org\n",
            "pyproject.toml": '[project]\nname="x"\nrequires-python=">=3.10"\ndependencies=["requests"]\n',
            "src/workflow.py": "def build_workflow():\n    return scheduler()\n",
            ".env.example": "API_KEY=replace\n",
        }, [], [], meta={"id": 1003, "full_name": "fixture/noeval", "license": {"spdx_id": "MIT"}})
        rn = analyze_snapshot(noeval, rules, rsha)
        evn = rn["modules"]["eval_evidence_presence"]
        ck("full snapshot without eval emits exact phrase", evn.get("absence_statement") == eval_checks.NO_EVAL_PHRASE and
           any(f["rule_id"] == "DD-EVAL-001" for f in rn["findings"]))
        # missing manifest -> not_collected
        empty = tmp / "empty"
        empty.mkdir()
        re_ = analyze_snapshot(empty, rules, rsha)
        ck("missing manifest not_collected", re_["snapshot_completeness"] == "not_collected" and
           re_["dd_summary"]["dimensions"]["license"]["coverage"] == "not_collected")
        # license additional terms / CLA / conflict quick check
        badlic = tmp / "badlic"
        build_snapshot(badlic, {
            "LICENSE": "MIT License\n\nPermission is hereby granted, free of charge, to any person obtaining a copy\n",
            "LICENSE-ADDITIONAL": "Commons Clause: the license does not grant commercial resale rights.\n",
            "CONTRIBUTING.md": "Contributors must sign the Contributor License Agreement (CLA).\n",
            "README.md": "# X\n\n[![License: Apache-2.0](https://img.shields.io/badge/License-Apache--2.0-blue.svg)](LICENSE)\n",
            "pyproject.toml": '[project]\nname="x"\nlicense="Apache-2.0"\nrequires-python=">=3.10"\ndependencies=["requests"]\n',
            "SECURITY.md": "Report to security@example.org\n",
        }, [], [], meta={"id": 1004, "full_name": "fixture/badlic", "license": {"spdx_id": "MIT"}})
        rb = analyze_snapshot(badlic, rules, rsha)
        rids = {f["rule_id"] for f in rb["findings"]}
        ck("license conflict/cla/additional terms rules fire", {"DD-LIC-002", "DD-LIC-003", "DD-LIC-004"} <= rids, str(sorted(rids)))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    passed = sum(1 for _, ok, _ in checks if ok)
    for name, ok, detail in checks:
        print("[%s] %s%s" % ("PASS" if ok else "FAIL", name, (" | " + detail) if detail and not ok else ""))
    print("SELFTEST: %s (%d/%d)" % ("PASS" if passed == len(checks) else "FAIL", passed, len(checks)))
    return 0 if passed == len(checks) else 1


def benchmark():
    rules, rsha = load_rules()
    tmp = Path(tempfile.mkdtemp(prefix="selection-benchmark-"))
    try:
        fixtures = []
        # 1) clean control, expected no DD rules
        d1 = tmp / "clean"
        build_snapshot(d1, clean_repo_files(), clean_issues(), clean_releases(),
                       meta={"id": 2001, "full_name": "fixture/clean", "license": {"spdx_id": "MIT"}})
        fixtures.append(("clean", d1, set(), []))
        # 2) multi-issue fixture
        d2 = tmp / "issues"
        bad_files = {
            "README.md": "# Toolkit\n\n## Teleport Scheduler\n\n- Teleport scheduler for exotic workloads\n",
            "LICENSE": "MIT License\n\nPermission is hereby granted, free of charge, to any person obtaining a copy\n",
            "evals/run_eval.py": "# model: example-model-v1\n# no config, no dataset scale and no failure docs here\nprint('eval')\n",
            "evals/results.json": '{"metric": "accuracy", "value": 0.4, "threshold": 0.8, "operator": ">=", "model": "example-model-v1"}\n',
            "pyproject.toml": '[project]\nname="quantum-toolkit"\nrequires-python=">=3.10"\ndependencies=["requests"]\n',
            "src/quantum.py": "def index_documents():\n    return []\n",
            ".env.example": "API_KEY=replace-me\n",
        }
        build_snapshot(d2, bad_files, [
            {"number": 101, "title": "Race condition causes crash in parser", "state": "open", "body": "Data loss observed.", "labels": [{"name": "bug"}]},
            {"number": 102, "title": "No race condition after fix", "state": "open", "body": "Normal note.", "labels": []},
            {"number": 103, "title": "PR-like item should be excluded", "state": "open", "body": "blocker", "pull_request": {"url": "x"}},
        ], [
            {"tag_name": "v0.2.0-beta.1", "prerelease": True, "published_at": "2026-01-10T00:00:00Z"},
            {"tag_name": "v0.1.0", "prerelease": False, "published_at": "2025-12-01T00:00:00Z"},
        ], meta={"id": 2002, "full_name": "fixture/issues", "license": {"spdx_id": "MIT"}},
            api_stats={"issues": {"status": "ok", "scanned": 2, "total_count": 3, "truncated": False,
                                  "excluded_pulls": 1, "path": "selection_snapshot/api/issues_open.json"},
                       "releases": {"status": "ok", "scanned": 2, "total_count": 2, "truncated": False,
                                    "path": "selection_snapshot/api/releases_window.json"}})
        expected2 = {"DD-CLAIM-001", "DD-EVAL-001", "DD-EVAL-002", "DD-PROD-001", "DD-PROD-002", "DD-FIT-001"}
        fixtures.append(("issues", d2, expected2, ["teleport scheduler"]))
        # 3) license/CLA/additional terms + partial snapshot should not emit absence rules
        d3 = tmp / "license"
        build_snapshot(d3, {
            "LICENSE": "MIT License\n\nPermission is hereby granted, free of charge, to any person obtaining a copy\n",
            "LICENSE-ADDITIONAL": "Commons Clause: resale of the Software is restricted.\n",
            "CONTRIBUTING.md": "Sign the Contributor License Agreement (CLA) before contributing.\n",
            "README.md": "# Demo\n\n[![License: Apache-2.0](https://img.shields.io/badge/License-Apache--2.0-blue.svg)](LICENSE)\n\n## Search Engine\n\n- Hybrid search engine with cache\n",
            "pyproject.toml": '[project]\nname="demo"\nlicense="Apache-2.0"\nrequires-python=">=3.10"\ndependencies=["requests"]\n',
            "SECURITY.md": "Report to security@example.org\n",
            "src/search.py": "def hybrid_search():\n    return []\n",
            ".env.example": "API_KEY=replace\n",
        }, clean_issues(), clean_releases(), meta={"id": 2003, "full_name": "fixture/license",
                                                     "license": {"spdx_id": "MIT"}})
        expected3 = {"DD-LIC-002", "DD-LIC-003", "DD-LIC-004", "DD-EVAL-001", "DD-FIT-001"}
        fixtures.append(("license", d3, expected3, []))
        # 4) partial snapshot with missing evidence: never emit absence/not_evidenced
        d4 = tmp / "partial"
        build_snapshot(d4, {"README.md": "# Partial\n\n## Ghost Feature\n\n- Quantum teleport engine\n"},
                       [], [], completeness="partial", meta={"id": 2004, "full_name": "fixture/partial"})
        fixtures.append(("partial", d4, {"DD-FIT-001"}, ["quantum teleport"]))
        universe = set(ALL_DD_RULES)
        tp = fp = fn = tn = 0
        details = []
        claim_tp = claim_fp = claim_fn = 0
        for name, d, expected, pos_substrs in fixtures:
            rep = analyze_snapshot(d, rules, rsha)
            pred = {f["rule_id"] for f in rep["findings"] if str(f.get("rule_id", "")).startswith("DD-")}
            tp += len(pred & expected)
            fp += len(pred - expected)
            fn += len(expected - pred)
            tn += len(universe - expected - pred)
            # claim not_evidenced detector metrics
            cpred = {c["claim_text"] for c in rep["modules"]["claim_evidence"]["claims"] if c["status"] == "not_evidenced"}
            cact = set()
            for c in rep["modules"]["claim_evidence"]["claims"]:
                if any(s.lower() in c["claim_text"].lower() for s in pos_substrs):
                    cact.add(c["claim_text"])
            claim_tp += len(cpred & cact)
            claim_fp += len(cpred - cact)
            claim_fn += len(cact - cpred)
            details.append({"fixture": name, "expected": sorted(expected), "predicted": sorted(pred),
                            "extra": sorted(pred - expected), "missing": sorted(expected - pred)})
        precision = tp / float(tp + fp) if (tp + fp) else 0.0
        recall = tp / float(tp + fn) if (tp + fn) else 0.0
        f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
        fpr = fp / float(fp + tn) if (fp + tn) else 0.0
        cprec = claim_tp / float(claim_tp + claim_fp) if (claim_tp + claim_fp) else 0.0
        crec = claim_tp / float(claim_tp + claim_fn) if (claim_tp + claim_fn) else 0.0
        cf1 = (2 * cprec * crec / (cprec + crec)) if (cprec + crec) else 0.0
        passed = (precision >= 0.95 and recall >= 0.95 and f1 >= 0.95 and fpr <= 0.05 and cf1 >= 0.95)
        result = {
            "schema_version": "selection_benchmark.v1", "fixture_count": len(fixtures),
            "rule_tp": tp, "rule_fp": fp, "rule_fn": fn, "rule_tn": tn,
            "precision": round(precision, 4), "recall": round(recall, 4), "f1": round(f1, 4),
            "fpr": round(fpr, 4), "claim_not_evidenced_precision": round(cprec, 4),
            "claim_not_evidenced_recall": round(crec, 4), "claim_not_evidenced_f1": round(cf1, 4),
            "claim_tp": claim_tp, "claim_fp": claim_fp, "claim_fn": claim_fn,
            "passed": bool(passed), "details": details,
            "note": "synthetic labeled fixtures only; not a claim of real-world accuracy",
        }
        print("SELECTION_BENCHMARK: %s precision=%.4f recall=%.4f f1=%.4f fpr=%.4f claim_f1=%.4f" % (
            "PASS" if passed else "FAIL", precision, recall, f1, fpr, cf1))
        if not passed:
            print(json.dumps(details, ensure_ascii=False, indent=2))
        return (0 if passed else 1), result
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="Offline deterministic five-dimension selection evidence scan.")
    ap.add_argument("snapshot_dir", nargs="?")
    ap.add_argument("--rules", default=str(DEFAULT_RULES))
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--benchmark", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    if args.benchmark:
        rc, result = benchmark()
        if args.json:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        return rc
    if not args.snapshot_dir:
        ap.print_help()
        return 2
    rules, rules_sha = load_rules(args.rules)
    report = analyze_snapshot(args.snapshot_dir, rules, rules_sha)
    out = _write_report(args.snapshot_dir, report)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print("SELECTION_SCAN: completeness=%s findings=%d gaps=%d digest=%s out=%s" % (
            report.get("snapshot_completeness"), len(report.get("findings", [])),
            len(report.get("gaps", [])), str(report.get("deterministic_sha256", ""))[:16],
            str(out)))
    return 0 if report.get("snapshot_completeness") != "not_collected" else 2


if __name__ == "__main__":
    sys.exit(main())
