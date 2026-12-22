# -*- coding: utf-8 -*-
"""Build compact third-party audit packs from full audit packs (portable, stdlib-only).

Reads under --base:
  audit/final_audit_pack.md
  data/final_semantic_sample.json
Writes under --base:
  audit/final_assertions_compact.md  (FA-01..FA-20 only; strip appended semantic section)
  audit/semantic_compact.md          (SV-01..SV-08 sample summaries)

Usage:
  python -I scripts/build_compact_audit_packs.py --base <project>
  python -I scripts/build_compact_audit_packs.py --base <project> --selftest
"""
import argparse
import json
import os
import sys


def build(base):
    audit = os.path.join(base, "audit")
    data = os.path.join(base, "data")
    os.makedirs(audit, exist_ok=True)
    full = open(os.path.join(audit, "final_audit_pack.md"), encoding="utf-8").read()
    marker = "## 补充语义抽检：逐项目四问（对应根本目标）"
    head = (full.split(marker)[0] if marker in full else full).rstrip() + "\n"
    open(os.path.join(audit, "final_assertions_compact.md"), "w", encoding="utf-8").write(head)

    samples = json.load(open(os.path.join(data, "final_semantic_sample.json"), encoding="utf-8"))
    lines = [
        "# 独立语义审计：逐项目四问（SV-01..SV-08）",
        "",
        "你是独立审计员。仅依据下面 8 个项目的四问摘要判断：是否同时回答：①功能 ②可复用资产（可商用/参考设计与义务）③复用边界 ④互补组合；若某项目组合候选为 0，只要明确写“无候选/未进入配方”即算回答了④，不要因 0 候选判错。",
        "输出 `SV-01: CORRECT 或 WRONG — ≤40字` 至 SV-08，最后 `SEMANTIC_VERDICT: PASS（≥7/8）或 FAIL` 与 `SEMANTIC_NOTES: ≤120字`。",
        "",
    ]
    for s in samples:
        q1, q2, q3, q4 = s["q1"], s["q2"], s["q3"], s["q4"]
        lines += [
            f"## {s['id']} · `{s['full_name']}` ({s['tag']})",
            f"- Q1 功能: {str(q1.get('one_liner') or q1.get('summary'))[:180]}",
            f"- Q2 资产: count={q2.get('asset_count')}; no_asset={q2.get('no_asset_evidence')}; summary={str(q2.get('summary'))[:260]}",
            f"- Q3 边界: decision={q3.get('code_reuse_decision')} rule={q3.get('rule_code')} license_class={q3.get('license_class')} spdx={q3.get('license_spdx')} obligations={q3.get('license_obligations')} commercial={q3.get('commercial_use_allowed')} summary={str(q3.get('summary'))[:220]}",
            f"- Q4 组合: complements_total={q4.get('complement_candidates_total')} recipe_ids={q4.get('recipe_ids')} summary={str(q4.get('summary'))[:240]}",
            "",
        ]
    open(os.path.join(audit, "semantic_compact.md"), "w", encoding="utf-8").write("\n".join(lines))
    return head, lines


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=os.getcwd(), help="target project root (default: current directory)")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        import tempfile, shutil
        tmp = tempfile.mkdtemp(prefix="compact-selftest-")
        try:
            os.makedirs(os.path.join(tmp, "audit"), exist_ok=True)
            os.makedirs(os.path.join(tmp, "data"), exist_ok=True)
            open(os.path.join(tmp, "audit", "final_audit_pack.md"), "w", encoding="utf-8").write(
                "# pack\n\n## FA-01\n- x\n\n## 补充语义抽检：逐项目四问（对应根本目标）\n- y\n")
            json.dump([{"id": "SV-01", "tag": "t", "full_name": "a/b", "q1": {"summary": "f"},
                        "q2": {"summary": "a", "asset_count": 1, "no_asset_evidence": False},
                        "q3": {"summary": "b", "code_reuse_decision": "direct_commercial", "rule_code": "RB-R11",
                               "license_class": "permissive", "license_spdx": "MIT", "license_obligations": [],
                               "commercial_use_allowed": True},
                        "q4": {"summary": "c", "complement_candidates_total": 0, "recipe_ids": []}}],
                      open(os.path.join(tmp, "data", "final_semantic_sample.json"), "w", encoding="utf-8"),
                      ensure_ascii=False)
            build(tmp)
            fa = open(os.path.join(tmp, "audit", "final_assertions_compact.md"), encoding="utf-8").read()
            sv = open(os.path.join(tmp, "audit", "semantic_compact.md"), encoding="utf-8").read()
            ok = "## FA-01" in fa and "补充语义抽检" not in fa and "## SV-01" in sv and "a/b" in sv
            print("SELFTEST: PASS" if ok else "SELFTEST: FAIL")
            return 0 if ok else 1
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    base = os.path.abspath(args.base)
    build(base)
    print("compact packs", os.path.getsize(os.path.join(base, "audit", "final_assertions_compact.md")),
          os.path.getsize(os.path.join(base, "audit", "semantic_compact.md")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
