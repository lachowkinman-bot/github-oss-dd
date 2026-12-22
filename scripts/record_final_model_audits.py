# -*- coding: utf-8 -*-
"""Parse raw independent-model audit outputs and write result JSONs (portable, stdlib-only).

Expected raw outputs under --base:
  data/v2_model_reviews/final/edge_subq.txt, edge_nemotron.txt
  data/v2_model_reviews/final/recipe_subq.txt, recipe_nemotron.txt
  data/v2_model_reviews/final/token_subq.txt, token_nemotron.txt
  data/v2_model_reviews/final/phase5_subq.txt, phase5_nemotron.txt
  data/model_audits/final_v2/final_subq.txt, final_nemotron.txt
  data/model_audits/final_v2/semantic_subq.txt, semantic_nemotron.txt
  data/model_audits/resolution_v2/resolution_subq.txt, resolution_nemotron.txt
  data/model_audits/final_v2/goal_plan_subq.txt, goal_plan_nemotron.txt

Writes:
  data/v2_edge_precision_results.json
  data/v2_recipe_review_results.json
  data/v2_token_governance_review_results.json
  data/v2_final_review_results.json
  data/final_audit_verdict.json
  data/resolution_audit_results.json
  data/goal_plan_audit_results.json

Usage:
  python -I scripts/record_final_model_audits.py --base <project>
  python -I scripts/record_final_model_audits.py --selftest
"""
import argparse
import datetime
import json
import os
import re
import sys

MODELS = ["subq-savant-1.4-free", "nemotron-3.5-lightning-free"]
RAW_KEYS = ["subq", "nemotron"]


def read(base, rel):
    p = os.path.join(base, rel)
    return open(p, encoding="utf-8", errors="replace").read() if os.path.exists(p) else ""


def verdict_pass(txt, prefix="VERDICT"):
    return bool(re.search(prefix + r"\s*[:：]\s*PASS", txt))


def extract_verdicts(txt, prefix, n):
    """Extract per-item CORRECT/WRONG from `XX-01: CORRECT` (possibly merged on
    one line), bullet lines containing `**XX-01** ... CORRECT`, or markdown
    table rows `| XX-01 | CORRECT |`."""
    got = {}
    colon = re.compile(prefix + r"-?(\d+)\s*[:：]\s*(CORRECT|WRONG)")
    for m in colon.finditer(txt):
        idx = int(m.group(1))
        if 1 <= idx <= n:
            got[idx] = m.group(2)
    for line in txt.splitlines():
        ids = [int(x) for x in re.findall(re.escape(prefix) + r"-?(\d+)\b", line)]
        if len(set(ids)) != 1:
            continue
        idx = ids[0]
        if not (1 <= idx <= n) or idx in got:
            continue
        if re.search(r"\bWRONG\b", line):
            got[idx] = "WRONG"
        elif re.search(r"\bCORRECT\b", line):
            got[idx] = "CORRECT"
    return got


def read_models(base, rel_tpl):
    out = {}
    for m, key in zip(MODELS, RAW_KEYS):
        out[m] = read(base, rel_tpl % key)
    return out


def evaluate(base):
    data_dir = os.path.join(base, "data")
    os.makedirs(data_dir, exist_ok=True)
    life_path = os.path.join(data_dir, "lifecycle_state.json")
    snap = json.load(open(life_path, encoding="utf-8")).get("snapshot_id", "") if os.path.exists(life_path) else ""
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    # edge
    per, cons = {}, {i: True for i in range(1, 31)}
    for m, t in read_models(base, "data/v2_model_reviews/final/edge_%s.txt").items():
        got = extract_verdicts(t, "ES", 30)
        cc = sum(1 for i in range(1, 31) if got.get(i) == "CORRECT")
        for i in range(1, 31):
            if got.get(i) != "CORRECT":
                cons[i] = False
        per[m] = {"verdict": "PASS" if cc >= 27 and verdict_pass(t) else "FAIL",
                  "correct_count": cc, "total": 30,
                  "raw_file": "data/v2_model_reviews/final/edge_%s.txt" % RAW_KEYS[MODELS.index(m)]}
    ccons = sum(1 for i in range(1, 31) if cons[i])
    edge_ok = ccons / 30.0 >= 0.9 and all(v["verdict"] == "PASS" for v in per.values())
    edge = {"gate": "phase3_edges", "snapshot_id": snap, "generated_at": now, "threshold": 0.9,
            "sample_size": 30, "consensus_correct": ccons, "precision": round(ccons / 30.0, 4),
            "passed": edge_ok, "status": "passed" if edge_ok else "failed",
            "models": MODELS, "unavailable": [], "per_model": per,
            "sample_pack": "audit/pack_edge.md", "sample_csv": "workflow_v2/edge_sample_30.csv"}
    json.dump(edge, open(os.path.join(data_dir, "v2_edge_precision_results.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    # recipe
    per, all_ok = {}, True
    for m, t in read_models(base, "data/v2_model_reviews/final/recipe_%s.txt").items():
        got = {int(a): v for a, v in re.findall(r"RG-(\d+)\s*[:：]\s*(PASS|FAIL)", t)}
        cc = sum(1 for i in range(1, 14) if got.get(i) == "PASS")
        good = cc == 13 and bool(re.search(r"RECIPES_VERDICT\s*[:：]\s*PASS", t))
        all_ok = all_ok and good
        per[m] = {"recipes_verdict": "PASS" if good else "FAIL", "overall_verdict": "PASS" if good else "FAIL",
                  "correct_recipes": cc, "total": 13,
                  "raw_file": "data/v2_model_reviews/final/recipe_%s.txt" % RAW_KEYS[MODELS.index(m)]}
    rec = {"gate": "phase3_recipes", "snapshot_id": snap, "generated_at": now, "recipes_reviewed": 13,
           "passed": all_ok, "status": "passed" if all_ok else "failed",
           "models": MODELS, "unavailable": [], "per_model": per, "pack": "audit/pack_recipe.md"}
    json.dump(rec, open(os.path.join(data_dir, "v2_recipe_review_results.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    # token
    per, all_ok = {}, True
    for m, t in read_models(base, "data/v2_model_reviews/final/token_%s.txt").items():
        got = extract_verdicts(t, "TQ", 10)
        cc = sum(1 for i in range(1, 11) if got.get(i) == "CORRECT")
        good = cc >= 9 and verdict_pass(t)
        all_ok = all_ok and good
        per[m] = {"verdict": "PASS" if good else "FAIL", "correct_count": cc, "total": 10,
                  "raw_file": "data/v2_model_reviews/final/token_%s.txt" % RAW_KEYS[MODELS.index(m)]}
    tok = {"gate": "phase4_token_governance", "snapshot_id": snap, "generated_at": now,
           "assertions": "TQ-01..TQ-10", "passed": all_ok, "status": "passed" if all_ok else "failed",
           "models": MODELS, "unavailable": [], "per_model": per, "pack": "audit/pack_token.md"}
    json.dump(tok, open(os.path.join(data_dir, "v2_token_governance_review_results.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    # phase5
    per, all_ok = {}, True
    for m, t in read_models(base, "data/v2_model_reviews/final/phase5_%s.txt").items():
        got = extract_verdicts(t, "FR", 12)
        cc = sum(1 for i in range(1, 13) if got.get(i) == "CORRECT")
        good = cc == 12 and verdict_pass(t)
        all_ok = all_ok and good
        per[m] = {"verdict": "PASS" if good else "FAIL", "correct_count": cc, "total": 12,
                  "raw_file": "data/v2_model_reviews/final/phase5_%s.txt" % RAW_KEYS[MODELS.index(m)]}
    final = {"gate": "phase5_final_delivery", "snapshot_id": snap, "generated_at": now,
             "assertions": "FR-01..FR-12", "passed": all_ok and len(per) >= 2,
             "status": "passed" if all_ok and len(per) >= 2 else "failed",
             "consensus_all_correct": all(v["correct_count"] == 12 for v in per.values()),
             "models": MODELS, "unavailable": [], "per_model": per, "pack": "audit/pack_phase5.md"}
    json.dump(final, open(os.path.join(data_dir, "v2_final_review_results.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    # final audit FA
    per, fin_ok = {}, True
    for m, t in read_models(base, "data/model_audits/final_v2/final_%s.txt").items():
        got = extract_verdicts(t, "FA", 20)
        cc = sum(1 for i in range(1, 21) if got.get(i) == "CORRECT")
        good = cc >= 19 and verdict_pass(t)
        fin_ok = fin_ok and good
        per[m] = {"verdict": "PASS" if good else "FAIL", "correct_count": cc, "total": 20,
                  "raw_file": "data/model_audits/final_v2/final_%s.txt" % RAW_KEYS[MODELS.index(m)]}
    fin_per = per

    # semantic SV
    per, sem_ok = {}, True
    for m, t in read_models(base, "data/model_audits/final_v2/semantic_%s.txt").items():
        got = extract_verdicts(t, "SV", 8)
        cc = sum(1 for i in range(1, 9) if got.get(i) == "CORRECT")
        good = cc >= 7 and bool(re.search(r"SEMANTIC_VERDICT\s*[:：]\s*PASS", t))
        sem_ok = sem_ok and good
        per[m] = {"verdict": "PASS" if good else "FAIL", "correct_count": cc, "total": 8,
                  "raw_file": "data/model_audits/final_v2/semantic_%s.txt" % RAW_KEYS[MODELS.index(m)]}
    sem_per = per

    # resolution RA
    per, res_ok = {}, True
    for m, t in read_models(base, "data/model_audits/resolution_v2/resolution_%s.txt").items():
        got = extract_verdicts(t, "RA", 50)
        cc = sum(1 for i in range(1, 51) if got.get(i) == "CORRECT")
        good = cc >= 47 and verdict_pass(t)
        res_ok = res_ok and good
        per[m] = {"verdict": "PASS" if good else "FAIL", "correct_count": cc, "total": 50,
                  "raw_file": "data/model_audits/resolution_v2/resolution_%s.txt" % RAW_KEYS[MODELS.index(m)]}
    res_per = per

    # goal plan audit GF
    per, goal_ok = {}, True
    for m, t in read_models(base, "data/model_audits/final_v2/goal_plan_%s.txt").items():
        rf = "data/model_audits/final_v2/goal_plan_%s.txt" % RAW_KEYS[MODELS.index(m)]
        if not t.strip():
            goal_ok = False
            per[m] = {"verdict": "UNAVAILABLE", "correct_count": 0, "total": 8, "raw_file": rf}
            continue
        got = extract_verdicts(t, "GF", 8)
        cc = sum(1 for i in range(1, 9) if got.get(i) == "CORRECT")
        good = cc >= 7 and verdict_pass(t)
        goal_ok = goal_ok and good
        per[m] = {"verdict": "PASS" if good else "FAIL", "correct_count": cc, "total": 8, "raw_file": rf}
    goal_result = {"gate": "goal_plan_final_and_scripts", "snapshot_id": snap, "generated_at": now,
                   "assertions": "GF-01..GF-08", "passed": goal_ok,
                   "status": "passed" if goal_ok else "failed",
                   "models": MODELS, "unavailable": [], "per_model": per, "pack": "audit/pack_goal_final.md"}
    json.dump(goal_result, open(os.path.join(data_dir, "goal_plan_audit_results.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    verdict = {
        "snapshot_id": snap, "generated_at": now,
        "final_audit": {"models": MODELS, "per_model": fin_per, "verdict": "PASS" if fin_ok else "FAIL",
                        "consensus_min_correct": min(v["correct_count"] for v in fin_per.values())},
        "semantic_audit": {"models": MODELS, "per_model": sem_per, "verdict": "PASS" if sem_ok else "FAIL",
                           "consensus_min_correct": min(v["correct_count"] for v in sem_per.values())},
        "resolution_audit": {"models": MODELS, "per_model": res_per, "verdict": "PASS" if res_ok else "FAIL",
                             "consensus_min_correct": min(v["correct_count"] for v in res_per.values())},
        "goal_plan_audit": {"models": MODELS, "per_model": per, "verdict": "PASS" if goal_ok else "FAIL",
                            "consensus_min_correct": min(v["correct_count"] for v in per.values())},
        "overall_verdict": "PASS" if (fin_ok and sem_ok and res_ok and goal_ok) else "FAIL",
    }
    json.dump(verdict, open(os.path.join(data_dir, "final_audit_verdict.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump({"snapshot_id": snap, "generated_at": now, "passed": res_ok,
               "models": MODELS, "per_model": res_per},
              open(os.path.join(data_dir, "resolution_audit_results.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("recorded audits:", "edge", edge_ok, ccons, "recipe", rec["passed"], "token", tok["passed"],
          "phase5", final["passed"], "final", fin_ok, "semantic", sem_ok, "resolution", res_ok,
          "goal_plan", goal_ok, "overall", verdict["overall_verdict"])
    return 0 if verdict["overall_verdict"] == "PASS" else 1


def selftest():
    checks = []
    def chk(name, cond):
        checks.append(bool(cond))
        print("  [%s] %s" % ("PASS" if cond else "FAIL", name))
    g = extract_verdicts("FA-01: CORRECT — x FA-02: CORRECT — y\nFA-03: WRONG — z\n", "FA", 3)
    chk("merged_colon_lines", g == {1: "CORRECT", 2: "CORRECT", 3: "WRONG"})
    g = extract_verdicts("- **SV-01**: all good → **CORRECT**\n- **SV-02**: missing → **WRONG**\n", "SV", 2)
    chk("bullet_lines", g == {1: "CORRECT", 2: "WRONG"})
    g = extract_verdicts("| SV-01 | CORRECT | ok |\n| SV-02 | WRONG | no |\n", "SV", 2)
    chk("table_rows", g == {1: "CORRECT", 2: "WRONG"})
    chk("verdict_pass", verdict_pass("VERDICT: PASS") and not verdict_pass("VERDICT: FAIL"))
    failed = len(checks) - sum(checks)
    print("SELFTEST: %s (%d/%d pass)" % ("PASS" if not failed else "FAIL", len(checks) - failed, len(checks)))
    return 0 if not failed else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=os.getcwd(), help="target project root (default: current directory)")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    return evaluate(os.path.abspath(args.base))


if __name__ == "__main__":
    sys.exit(main())
