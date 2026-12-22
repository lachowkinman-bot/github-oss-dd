# -*- coding: utf-8 -*-
"""Verify a relocked full-catalog due-diligence deliverable (portable, stdlib-only).

Checks the fail-closed invariants that made the workflow v2 full-tarball relock
review-ready: P2 scope closure, validation zero quarantine, V2 Phase 1-5 reports,
2,061-style four-question views + offline query, token reduction, final acceptance,
GOAL_ACHIEVED, reuse-graph evals, workflow review, independent multi-model audit
verdicts, final audit report/handoff snapshot consistency and phase state.

Usage:
  python -I scripts/check_relock_deliverables.py --base <project>
  python -I scripts/check_relock_deliverables.py --selftest
"""
import argparse
import json
import os
import sys


def lj(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def lj_rows(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def audit_ok(a):
    if not isinstance(a, dict) or a.get("verdict") != "PASS":
        return False
    pm = a.get("per_model") or {}
    good = [k for k, v in pm.items() if isinstance(v, dict) and v.get("verdict") == "PASS"]
    return len(good) >= 2


def run_checks(base):
    checks = []

    def add(name, fn):
        try:
            ok, detail = fn()
        except Exception as e:
            ok, detail = False, "%s: %s" % (type(e).__name__, e)
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    def c_scope():
        d = lj(os.path.join(base, "data", "t0_p2_scope.json"))
        ok = (d.get("status") in ("complete", "baseline_complete")
              and bool(d.get("scope")) and int(d.get("units") or 0) > 0
              and int(d.get("repo_decisions") or 0) > 0
              and (d.get("p2_unit_decisions") in (None, d.get("units"))))
        return ok, {k: d.get(k) for k in ("scope", "status", "units", "p2_unit_decisions", "repo_decisions")}

    def c_validate():
        d = lj(os.path.join(base, "data", "reuse_validation_stats.json"))
        out = d.get("outputs") or {}
        ok = (int(d.get("unit_q") or 0) == 0 and int(d.get("repo_q") or 0) == 0
              and int(d.get("downgraded_unit") or 0) == 0 and int(d.get("downgraded_repo") or 0) == 0
              and int(d.get("unit_ok") or 0) > 0 and int(d.get("repo_ok") or 0) > 0
              and (not out or (out.get("unit") == d.get("unit_ok") and out.get("repo") == d.get("repo_ok"))))
        return ok, {k: d.get(k) for k in ("unit_ok", "repo_ok", "unit_q", "repo_q", "downgraded_unit", "downgraded_repo")}

    def c_phases():
        res = {}
        ok = True
        for n in range(1, 6):
            p = os.path.join(base, "data", "v2_phase%d_eval_report.json" % n)
            if not os.path.exists(p):
                res[str(n)] = "MISSING"; ok = False; continue
            d = lj(p)
            res[str(n)] = d.get("result")
            ok = ok and d.get("result") == "PASS"
        return ok, res

    def c_views():
        scope = lj(os.path.join(base, "data", "t0_p2_scope.json"))
        rows = lj_rows(os.path.join(base, "deliverables", "v2", "repo_views.jsonl"))
        want = int(scope.get("repo_decisions") or 0)
        complete = 0
        for r in rows:
            if all((r.get(q) or {}).get("summary") for q in ("q1_function", "q2_reusable_assets", "q3_reuse_boundary", "q4_composition")):
                complete += 1
        html_p = os.path.join(base, "deliverables", "v2", "query.html")
        html = open(html_p, encoding="utf-8").read() if os.path.exists(html_p) else ""
        low = html.lower()
        offline = bool(html) and "http://" not in low and "https://" not in low and "fetch(" not in html and "repo_views.js" in html
        ok = len(rows) == want and complete == len(rows) and len(rows) > 0 and offline
        return ok, {"views": len(rows), "expected": want, "four_questions_complete": complete, "query_offline": offline}

    def c_final_acceptance():
        d = lj(os.path.join(base, "data", "final_acceptance_report.json"))
        ok = d.get("failed") == 0 and d.get("passed") == d.get("total") and int(d.get("total") or 0) > 0
        return ok, {k: d.get(k) for k in ("passed", "total", "failed")}

    def c_goal():
        d = lj(os.path.join(base, "data", "goal_eval_report.json"))
        ok = d.get("status") == "GOAL_ACHIEVED" and d.get("failed") == 0 and d.get("passed") == d.get("total") and int(d.get("total") or 0) > 0
        return ok, {k: d.get(k) for k in ("status", "passed", "total", "failed")}

    def c_reuse_graph():
        d = lj(os.path.join(base, "data", "reuse_graph_evals_report.json"))
        ok = d.get("status") == "PASS" and int(d.get("groups_total", 0)) >= 7 and d.get("groups_passed") == d.get("groups_total")
        return ok, {k: d.get(k) for k in ("status", "groups_total", "groups_passed")}

    def c_workflow_review():
        d = lj(os.path.join(base, "data", "workflow_review_report.json"))
        st = d.get("status") or d.get("overall_status")
        ok = st == "PASS"
        return ok, {"status": st}

    def c_token():
        d = lj(os.path.join(base, "data", "token_before_after_report.json"))
        ok = d.get("passed") is True and d.get("quality_ok") is True and float(d.get("token_reduction") or 0) >= float(d.get("target_reduction") or 0.6)
        return ok, {k: d.get(k) for k in ("passed", "quality_ok", "token_reduction", "target_reduction")}

    def c_audit():
        d = lj(os.path.join(base, "data", "final_audit_verdict.json"))
        parts = ["final_audit", "semantic_audit", "resolution_audit"]
        ok = d.get("overall_verdict") == "PASS" and all(audit_ok(d.get(k)) for k in parts)
        if "goal_plan_audit" in d:
            ok = ok and audit_ok(d.get("goal_plan_audit"))
        return ok, {"overall": d.get("overall_verdict"),
                    **{k: (d.get(k) or {}).get("verdict") for k in parts + (["goal_plan_audit"] if "goal_plan_audit" in d else [])}}

    def c_docs_snapshot():
        life = lj(os.path.join(base, "data", "lifecycle_state.json"))
        snap = life.get("snapshot_id", "")
        hp = os.path.join(base, "HANDOFF.md")
        htxt = open(hp, encoding="utf-8").read() if os.path.exists(hp) else ""
        report = os.path.join(base, "audit", "FINAL_AUDIT_REPORT.md")
        state_p = os.path.join(base, "workflow_v2", "PHASE_STATE.json")
        state = lj(state_p) if os.path.exists(state_p) else {}
        ok = (bool(snap) and snap in htxt and os.path.exists(report)
              and bool(state.get("plan_version")) and state.get("goal_state") in ("COMPLETED", "ACHIEVED_ALL_PHASES_PASS"))
        return ok, {"snapshot": snap, "handoff_has_snapshot": bool(snap) and snap in htxt,
                    "final_audit_report": os.path.exists(report),
                    "plan_version": state.get("plan_version"), "goal_state": state.get("goal_state")}

    add("t0_p2_scope", c_scope)
    add("validate_p2_zero_quarantine", c_validate)
    add("v2_phases_1_to_5", c_phases)
    add("views_four_questions_offline", c_views)
    add("final_acceptance", c_final_acceptance)
    add("goal_eval", c_goal)
    add("reuse_graph_evals", c_reuse_graph)
    add("workflow_review", c_workflow_review)
    add("token_before_after", c_token)
    add("independent_model_audit", c_audit)
    add("final_report_handoff_state", c_docs_snapshot)
    return checks


def print_report(checks):
    for c in checks:
        print("[%s] %-32s %s" % ("PASS" if c["ok"] else "FAIL", c["name"], c["detail"]))
    passed = sum(1 for c in checks if c["ok"])
    ok = passed == len(checks)
    print("RELOCK_DELIVERABLES: %s (%d/%d)" % ("PASS" if ok else "FAIL", passed, len(checks)))
    return 0 if ok else 1


def _write_valid_fixture(tmp):
    os.makedirs(os.path.join(tmp, "data"), exist_ok=True)
    os.makedirs(os.path.join(tmp, "deliverables", "v2"), exist_ok=True)
    os.makedirs(os.path.join(tmp, "audit"), exist_ok=True)
    os.makedirs(os.path.join(tmp, "workflow_v2"), exist_ok=True)
    def wj(rel, obj):
        json.dump(obj, open(os.path.join(tmp, rel), "w", encoding="utf-8"), ensure_ascii=False)
    wj("data/lifecycle_state.json", {"snapshot_id": "S-TEST"})
    wj("data/t0_p2_scope.json", {"status": "complete", "scope": "full_catalog_all_triggered",
                                 "units": 2, "p2_unit_decisions": 2, "repo_decisions": 2})
    wj("data/reuse_validation_stats.json", {"unit_ok": 2, "repo_ok": 2, "unit_q": 0, "repo_q": 0,
                                            "downgraded_unit": 0, "downgraded_repo": 0,
                                            "outputs": {"unit": 2, "repo": 2}})
    for n in range(1, 6):
        wj("data/v2_phase%d_eval_report.json" % n, {"result": "PASS"})
    rows = []
    for i in range(2):
        rows.append({"full_name": "x/y%d" % i, "q1_function": {"summary": "f"},
                     "q2_reusable_assets": {"summary": "a"}, "q3_reuse_boundary": {"summary": "b"},
                     "q4_composition": {"summary": "c"}, "four_questions_complete": True})
    with open(os.path.join(tmp, "deliverables", "v2", "repo_views.jsonl"), "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    open(os.path.join(tmp, "deliverables", "v2", "query.html"), "w", encoding="utf-8").write(
        "<script src='repo_views.js'></script>")
    wj("data/final_acceptance_report.json", {"passed": 36, "total": 36, "failed": 0})
    wj("data/goal_eval_report.json", {"status": "GOAL_ACHIEVED", "passed": 8, "total": 8, "failed": 0})
    wj("data/reuse_graph_evals_report.json", {"status": "PASS", "groups_total": 7, "groups_passed": 7})
    wj("data/workflow_review_report.json", {"status": "PASS", "overall_status": "PASS"})
    wj("data/token_before_after_report.json", {"passed": True, "quality_ok": True,
                                               "token_reduction": 0.9, "target_reduction": 0.6})
    def audit():
        return {"verdict": "PASS", "per_model": {"m1": {"verdict": "PASS"}, "m2": {"verdict": "PASS"}}}
    wj("data/final_audit_verdict.json", {"overall_verdict": "PASS", "final_audit": audit(),
                                         "semantic_audit": audit(), "resolution_audit": audit(),
                                         "goal_plan_audit": audit()})
    open(os.path.join(tmp, "HANDOFF.md"), "w", encoding="utf-8").write("# handoff\nsnapshot S-TEST\n")
    open(os.path.join(tmp, "audit", "FINAL_AUDIT_REPORT.md"), "w", encoding="utf-8").write("# report\n")
    wj("workflow_v2/PHASE_STATE.json", {"plan_version": "v-test", "goal_state": "COMPLETED"})


def selftest():
    import shutil, tempfile
    tmp = tempfile.mkdtemp(prefix="relock-checker-selftest-")
    results = []
    try:
        _write_valid_fixture(tmp)
        ok1 = all(c["ok"] for c in run_checks(tmp))
        results.append(("valid_fixture_passes", ok1))
        p = os.path.join(tmp, "data", "reuse_validation_stats.json")
        d = lj(p)
        d["unit_q"] = 1
        json.dump(d, open(p, "w", encoding="utf-8"))
        ok2 = not all(c["ok"] for c in run_checks(tmp))
        results.append(("quarantine_detected", ok2))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    passed = sum(1 for _, ok in results if ok)
    for name, ok in results:
        print("  [%s] %s" % ("PASS" if ok else "FAIL", name))
    print("SELFTEST: %s (%d/%d pass)" % ("PASS" if passed == len(results) else "FAIL", passed, len(results)))
    return 0 if passed == len(results) else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=os.getcwd(), help="target project root (default: current directory)")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    return print_report(run_checks(os.path.abspath(args.base)))


if __name__ == "__main__":
    sys.exit(main())
