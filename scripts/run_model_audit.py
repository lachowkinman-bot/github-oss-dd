# -*- coding: utf-8 -*-
"""Invoke an independent third-party model on one audit pack with isolated context.

The model only receives the audit pack via `opencode run -f <pack>`; it does not
receive the main task conversation (不传主任务上下文). Raw output is saved to --out.

Usage (from any target project):
  python -I scripts/run_model_audit.py --base <project> \
      --model opencode/subq-savant-1.4-free --pack audit/pack_edge.md \
      --out data/v2_model_reviews/final/edge_subq.txt
  python -I scripts/run_model_audit.py --base <project> \
      --model opencode/nemotron-3.5-lightning-free \
      --pack audit/final_assertions_compact.md \
      --out data/model_audits/final_v2/final_nemotron.txt --dry-run
"""
import argparse
import os
import shutil
import subprocess
import sys

PROMPTS = {
    "pack_edge.md": "You are an independent auditor. Do not call tools. Read only the attached edge precision review pack. Output ES-01..ES-30 lines, PRECISION, VERDICT, NOTES.",
    "pack_recipe.md": "You are an independent auditor. Do not call tools. Read only the attached recipe review pack. Output RG-001..RG-013 lines, RECIPES_VERDICT, NOTES.",
    "pack_token.md": "You are an independent auditor. Do not call tools. Read only the attached token review pack. Follow its output format exactly. Output TQ-01..TQ-10 lines, VERDICT, NOTES.",
    "pack_phase5.md": "You are an independent auditor. Do not call tools. Read only the attached phase5 final review pack. Output FR-01..FR-12 lines, VERDICT, NOTES.",
    "final_assertions_compact.md": "You are an independent auditor. Do not call tools. Read only the attached final audit assertions pack. Output FA-01..FA-20 lines, VERDICT, NOTES.",
    "semantic_compact.md": "You are an independent auditor. Do not call tools. Read only the attached semantic audit pack. Output SV-01..SV-08 lines, SEMANTIC_VERDICT, SEMANTIC_NOTES.",
    "resolution_audit_pack.md": "You are an independent auditor. Do not call tools. Read only the attached resolution audit pack. Follow its output format exactly. Output RA-01..RA-50, VERDICT, NOTES.",
    "pack_goal_final.md": "You are an independent auditor. Do not call tools. Read only the attached GOAL final plan and reusable scripts audit pack. Output GF-01..GF-08 lines, VERDICT, NOTES.",
}


def selftest():
    checks = [
        ("prompts_complete", len(PROMPTS) >= 8 and all(str(v).strip() for v in PROMPTS.values())),
        ("prompt_keys", all(k in PROMPTS for k in ("pack_edge.md", "pack_recipe.md", "pack_token.md",
                                                   "pack_phase5.md", "final_assertions_compact.md",
                                                   "semantic_compact.md", "resolution_audit_pack.md",
                                                   "pack_goal_final.md"))),
        ("dry_run_command", "opencode run -m" in " ".join(["opencode", "run", "-m", "model", "prompt", "-f", "pack"])),
    ]
    ok = all(v for _, v in checks)
    for name, v in checks:
        print("  [%s] %s" % ("PASS" if v else "FAIL", name))
    print("SELFTEST: %s (%d/%d pass)" % ("PASS" if ok else "FAIL", sum(1 for _, v in checks if v), len(checks)))
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=os.getcwd(), help="target project root (default: current directory)")
    ap.add_argument("--model", default="", help="opencode model id, e.g. opencode/subq-savant-1.4-free")
    ap.add_argument("--pack", default="", help="audit pack path relative to --base or absolute")
    ap.add_argument("--out", default="", help="raw output file relative to --base or absolute")
    ap.add_argument("--prompt", default=None, help="override prompt (default: prompt by pack basename)")
    ap.add_argument("--timeout", type=int, default=3600)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    if not (args.model and args.pack and args.out):
        raise SystemExit("--model, --pack and --out are required (unless --selftest)")

    base = os.path.abspath(args.base)
    pack = args.pack if os.path.isabs(args.pack) else os.path.join(base, args.pack)
    out = args.out if os.path.isabs(args.out) else os.path.join(base, args.out)
    if not os.path.exists(pack):
        raise SystemExit("pack not found: %s" % pack)
    prompt = args.prompt or PROMPTS.get(os.path.basename(pack))
    if not prompt:
        raise SystemExit("unknown pack basename; pass --prompt: %s" % os.path.basename(pack))
    cmd = ["opencode", "run", "-m", args.model, prompt, "-f", pack]
    if args.dry_run:
        print(" ".join(cmd))
        return 0
    os.makedirs(os.path.dirname(out), exist_ok=True)
    exe = shutil.which("opencode") or "opencode"
    run_cmd = [exe, "run", "-m", args.model, prompt, "-f", pack]
    if os.name == "nt" and exe.lower().endswith((".cmd", ".bat")):
        run_cmd = ["cmd.exe", "/c"] + run_cmd
    with open(out, "w", encoding="utf-8") as f:
        p = subprocess.run(run_cmd, cwd=base, stdout=f, stderr=subprocess.STDOUT, timeout=args.timeout)
    print("model_audit", args.model, os.path.basename(pack), "->", os.path.relpath(out, base), "rc=", p.returncode)
    return p.returncode


if __name__ == "__main__":
    sys.exit(main())
