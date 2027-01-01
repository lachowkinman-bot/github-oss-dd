# -*- coding: utf-8 -*-
"""
present.py — github-oss-dd 上游脚本输出的紧凑摘要（B4：压缩进上下文的 token 量）。

用法: python -I present.py <快照目录>
读取 scan.json / deps.json / cross.json / meta.json，输出 ≤60 行的结论字段摘要
（不含原始数据），供 LLM 直接解读；缺哪个 JSON 就在该段标注 NOT_COLLECTED(原因)。
"""
import os
import sys
import json
import argparse

sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def load(d, name):
    p = os.path.join(d, name)
    if os.path.exists(p):
        try:
            return json.load(open(p, encoding="utf-8"))
        except json.JSONDecodeError:
            return None
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("snapshot_dir")
    args = ap.parse_args()
    d = args.snapshot_dir
    meta = load(d, "meta.json") or {}
    scan = load(d, "scan.json") or {}
    deps = load(d, "deps.json") or {}
    cross = load(d, "cross.json") or {}
    snap = dict(l.strip().split("=", 1)
                for l in open(os.path.join(d, "snapshot.txt"), encoding="utf-8")
                if "=" in l)
    print(f"REPO {meta.get('full_name')} | head={snap.get('head_sha','')[:12]} "
          f"| as_of={snap.get('as_of')}")
    print(f"META stars={meta.get('stargazers_count')} forks={meta.get('forks_count')} "
          f"archived={meta.get('archived')} fork={meta.get('fork')} "
          f"license_spdx={(meta.get('license') or {}).get('spdx_id')}")
    if scan:
        print(f"ACTIVITY 180d_nonbot={scan.get('commits_180d_nonbot')} "
              f"top1_share={scan.get('top1_share')} authors={scan.get('authors_180d')} "
              f"last_real_commit={scan.get('last_real_commit')}")
        print(f"LIC class={scan.get('license_class')} cross={scan.get('license_cross')} "
              f"badge={scan.get('license_readme_badge')}")
        print(f"BUILD hits={scan.get('build_script_hits') or 'not_detected_in_scanned_signals'} "
              f"lockfile={scan.get('has_lockfile')} sbom={scan.get('has_sbom')} "
              f"ci={scan.get('has_ci')} docker={scan.get('has_dockerfile')} "
              f"sig_assets={scan.get('signature_assets')}")
    else:
        print("SCAN NOT_COLLECTED(未运行 static_scan.py)")
    if cross:
        for x in cross.get("cross", []):
            print(f"CROSS {x['rule']}: {x.get('verdict')} "
                  f"(阈值: {x.get('threshold', '')[:60]})")
    else:
        print("CROSS NOT_COLLECTED(未运行 crosscheck.py)")
    if deps:
        c = deps.get("counts", {})
        print(f"DEPS total={c.get('total')} direct={c.get('direct')} "
              f"indirect={c.get('indirect_or_unknown')} zones={c.get('zones')} "
              f"lockfiles={deps.get('lockfiles')}")
        for x in deps.get("red_deps", [])[:8]:
            print(f"  RED-DEP {x['name']}@{x['version']} lic={x['license']} "
                  f"zone={x['zone']}")
        unk = deps.get("unknown_license_deps") or []
        if unk:
            print(f"  UNKNOWN-LIC {len(unk)}: {', '.join(unk[:6])}…")
    else:
        print("DEPS NOT_COLLECTED(未运行 scan_deps.py)")
    sel = load(d, "selection.json")
    if sel:
        ds = sel.get("dd_summary") or {}
        print(f"SELECTION completeness={sel.get('snapshot_completeness')} "
              f"findings={len(sel.get('findings') or [])} gaps={len(sel.get('gaps') or [])} "
              f"human_review_required={ds.get('human_review_required')}")
        dims = ds.get("dimensions") or {}
        if dims:
            print("  DIMS " + " ".join(f"{k}={v.get('coverage')}" for k, v in dims.items()))
        for f in (sel.get("findings") or [])[:8]:
            ev = (f.get("evidence") or [{}])[0]
            print(f"  {f.get('rule_id')} {f.get('severity')} {ev.get('path')}:{ev.get('line')} — {str(f.get('reason',''))[:100]}")
        fit = (sel.get("modules") or {}).get("fit_inputs") or {}
        if fit:
            print(f"  FIT fit_conclusion={fit.get('fit_conclusion')} missing_inputs={(fit.get('missing_inputs') or [])}")
    print("NOTE 以上为机械层结论字段；红旗分级语义裁决由 LLM 按 validation-rules 完成。")


if __name__ == "__main__":
    main()
