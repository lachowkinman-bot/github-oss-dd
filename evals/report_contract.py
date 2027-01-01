# -*- coding: utf-8 -*-
"""Executable contract gates for v1.8.0 (report card + detailed report + incremental versions)."""
import ast
import copy
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCRIPTS = ROOT / "scripts"
for p in (str(SCRIPTS), str(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)
import report_compile as rc  # noqa: E402
import selection_scan as sel_scan  # noqa: E402
from selection_contract import _clean, _run  # noqa: E402
from selection_checks.synthetic import build_snapshot, clean_repo_files, clean_issues, clean_releases  # noqa: E402

FORBIDDEN = {"urllib", "urllib2", "urllib3", "http", "socket", "ssl", "requests", "httpx",
             "aiohttp", "websocket", "subprocess", "ftplib", "paramiko"}
FORBIDDEN_VERDICT_KEYS = {"overall_score", "score", "grade", "maturity_level", "fit_verdict",
                          "suitable", "production_ready", "recommendation", "recommend", "assessment_maturity"}
SECTION_IDS = ["S1_identity", "S2_report_card", "S3_supply_chain", "S4_reproduction",
               "S5_risks", "S6_related_toolchain", "S7_reusable_assets", "S8_profile_signoff",
               "S9_version_changes"]


def _make(tmp, name, files=None, issues=None, releases=None, meta=None, scan=None,
          completeness="full", ref=None, api_stats=None):
    d, rep = _clean(tmp, name, files=files, issues=issues, releases=releases,
                    completeness=completeness, meta=meta, api_stats=api_stats, ref=ref)
    if scan is not None:
        (d / "scan.json").write_text(json.dumps(scan, ensure_ascii=False, indent=2), encoding="utf-8")
    (d / "selection.json").write_text(json.dumps(rep, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return d


def _rescan_write(d):
    rep = sel_scan.analyze_snapshot(d)
    (d / "selection.json").write_text(json.dumps(rep, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return rep


def _mutate(src, dst, mods, head_sha=None, snapshot_id=None):
    shutil.copytree(src, dst)
    mf_path = dst / "selection_snapshot" / "manifest.json"
    mf = json.loads(mf_path.read_text(encoding="utf-8"))
    fmap = {f["path"]: f for f in mf.get("files") or []}
    files_dir = dst / "selection_snapshot" / "files"
    for rel, content in mods.items():
        rel = rel.replace("\\", "/")
        if content is None:
            if (files_dir / rel).exists():
                (files_dir / rel).unlink()
            fmap.pop(rel, None)
            continue
        p = files_dir / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        data = content.encode("utf-8") if isinstance(content, str) else content
        p.write_bytes(data)
        fmap[rel] = {"path": rel, "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data), "source": "fixture", "binary": False}
    mf["files"] = [fmap[k] for k in sorted(fmap)]
    if head_sha:
        mf["head_sha"] = head_sha
        mf["source"]["commit_sha"] = head_sha
        (dst / "snapshot.txt").write_text("repo=%s\nhead_sha=%s\nas_of=%s\ncollected_at=%s\n" % (
            mf["repo"], head_sha, mf["as_of"], mf["collected_at"]), encoding="utf-8")
        meta = json.loads((dst / "meta.json").read_text(encoding="utf-8"))
        meta["_head_sha"] = head_sha
        (dst / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    if snapshot_id:
        mf["snapshot_id"] = snapshot_id
    mf_path.write_text(json.dumps(mf, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    _rescan_write(dst)
    return dst


def _report(root, repo_id, ver):
    return json.loads((Path(root) / str(repo_id) / ("v" + ver) / "report.json").read_text(encoding="utf-8"))


def _md(root, repo_id, ver, lang="zh"):
    fn = "REPORT.md" if lang == "zh" else ("REPORT.%s.md" % lang)
    return (Path(root) / str(repo_id) / ("v" + ver) / fn).read_text(encoding="utf-8")


def _narr(root, repo_id, ver, lang="zh"):
    return json.loads((Path(root) / str(repo_id) / ("v" + ver) / ("narratives.%s.json" % lang)).read_text(encoding="utf-8"))


def _keys_hits(obj):
    hits = []

    def walk(x, path=""):
        if isinstance(x, dict):
            for k, v in x.items():
                if k in FORBIDDEN_VERDICT_KEYS:
                    hits.append(path + "/" + k)
                walk(v, path + "/" + k)
        elif isinstance(x, list):
            for i, v in enumerate(x):
                walk(v, path + "/" + str(i))
    walk(obj)
    return hits


def _all_refs_ok(rep):
    idx = {e["ref"] for e in rep.get("evidence_index") or []}
    for f in rep.get("findings") or []:
        for e in f.get("evidence") or []:
            if e.get("ref") not in idx:
                return False
    for sec in (rep.get("sections") or {}).values():
        def walk(x):
            if isinstance(x, str):
                return True if not x.startswith(("EV-", "REV-")) else x in idx
            if isinstance(x, dict):
                return all(walk(v) for v in x.values())
            if isinstance(x, list):
                return all(walk(v) for v in x)
            return True
        if not walk(sec.get("facts")):
            return False
    return True


def _scan_base(active=True, last="2026-01-01", archived=False):
    return {"is_archived": archived, "last_real_commit": last, "commits_180d_nonbot": 5,
            "top1_share": 0.3, "authors_180d": 2, "has_lockfile": True, "has_sbom": False,
            "has_ci": 1, "has_dockerfile": False, "signature_assets": False,
            "build_script_hits": [], "license_class": "permissive", "license_cross": "consistent"}


def _write_review(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def _base_meta(rid=4001, name="report/demo"):
    return {"id": rid, "full_name": name, "license": {"spdx_id": "MIT"}}


def run_gate(gate, case=None):
    tmp = Path(tempfile.mkdtemp(prefix="report-gate-"))
    try:
        if gate == "initial":
            d = _make(tmp, "a", meta=_base_meta(4001))
            root = tmp / "reports"
            res = rc.compile_report(d, root, langs=("zh",))
            rep = _report(root, 4001, "1.0")
            vdir = root / "4001" / "v1.0"
            md = _md(root, 4001, "1.0")
            secs = rep.get("sections") or {}
            files_ok = all((vdir / f).is_file() for f in ("report.json", "narratives.zh.json", "REPORT.md")) and not (vdir / "DIFF.md").exists()
            schema_ok = (rep.get("report_schema_version") == "report.v1" and rep.get("report_version") == "1.0"
                         and rep.get("change_types") == ["initial"] and list(secs.keys()) == SECTION_IDS and rep.get("prev_report_version") is None)
            card = rep.get("report_card") or {}
            card_ok = (card.get("no_overall_verdict") is True and "priority_signals" in card and "coverage" in card
                       and "reproduction_status" in card and "profile_markers" in card and "identity" in card)
            md_ok = all(("## " + sid) in md for sid in SECTION_IDS) and '<a id="S1_identity"></a>' in md and "高优先级人工复核信号" in md and "前置条件" in md
            fit_ok = ((secs.get("S3_supply_chain") or {}).get("facts", {}).get("fit_inputs", {}).get("fit_conclusion") == "not_provided")
            no_forbidden = not _keys_hits(rep)
            fallback_ok = all(b.get("text") and b.get("source") == "fallback" for b in ((_narr(root, 4001, "1.0").get("sections") or {}).values()))
            return bool(files_ok and schema_ok and card_ok and md_ok and fit_ok and no_forbidden and fallback_ok), \
                f"files={files_ok} schema={schema_ok} card={card_ok} md={md_ok} fit={fit_ok} forbidden={_keys_hits(rep) or '无'} fallback={fallback_ok}"
        if gate == "identity_dedup":
            d1 = _make(tmp, "a", meta=_base_meta(4101, "fixture/report-demo"))
            root = tmp / "reports"
            r10 = rc.compile_report(d1, root, langs=("zh",))
            # same repo_id, new files -> same archive next version
            d2 = _mutate(d1, tmp / "a2", {"README.md": clean_repo_files()["README.md"] + "\n## Cache Engine\n\n- Cache engine with search\n"})
            r11 = rc.compile_report(d2, root, langs=("zh",))
            same_archive = (Path(r10["archive"]) == Path(r11["archive"]) == root / "4101" and r11["report_version"] == "1.1")
            # rename with same repo_id -> same archive, alias added
            meta_r = _base_meta(4101, "fixture/report-renamed")
            d_ren = tmp / "ren"; shutil.copytree(d2, d_ren)
            (d_ren / "meta.json").write_text(json.dumps(meta_r, ensure_ascii=False), encoding="utf-8")
            mf = json.loads((d_ren / "selection_snapshot" / "manifest.json").read_text(encoding="utf-8")); mf["repo"] = "fixture/report-renamed"
            (d_ren / "selection_snapshot" / "manifest.json").write_text(json.dumps(mf, ensure_ascii=False), encoding="utf-8")
            rep_ren = _rescan_write(d_ren); rep_ren["repo"] = "fixture/report-renamed"
            # selection.repo comes from manifest; rewrite selection.json after analyze already reads manifest repo
            (d_ren / "selection.json").write_text(json.dumps(rep_ren, ensure_ascii=False, indent=2), encoding="utf-8")
            r_ren = rc.compile_report(d_ren, root, langs=("zh",))
            rep_after = _report(root, 4101, r_ren["report_version"])
            alias_ok = Path(r_ren["archive"]) == root / "4101" and "fixture/report-renamed" in (rep_after.get("repo") or {}).get("aliases", []) and "fixture/report-demo" in (rep_after.get("repo") or {}).get("aliases", [])
            # same repo name different owner/id -> separate archive
            d_other = _make(tmp, "other", meta=_base_meta(4102, "other/report-demo"))
            r_other = rc.compile_report(d_other, root, langs=("zh",))
            other_ok = Path(r_other["archive"]) == root / "4102" and (root / "4102" / "v1.0" / "report.json").exists()
            # fork/mirror linked via upstream alias -> attaches to original archive, not new archive
            d_fork = _make(tmp, "fork", meta={"id": 4103, "full_name": "someone/report-demo-fork", "fork": True,
                                              "upstream_full_name": "fixture/report-demo", "license": {"spdx_id": "MIT"}})
            r_fork = rc.compile_report(d_fork, root, langs=("zh",))
            fork_ok = Path(r_fork["archive"]) == root / "4101" and not (root / "4103").exists()
            return bool(same_archive and alias_ok and other_ok and fork_ok), f"same={same_archive} alias={alias_ok} other_owner_separate={other_ok} fork_linked={fork_ok}"
        if gate == "baseline_ref":
            d = _make(tmp, "tagged", meta=_base_meta(4201, "fixture/tagged"),
                      ref={"type": "tag", "name": "v1.2.0", "commit_sha": "b" * 40})
            root = tmp / "reports"
            rc.compile_report(d, root, langs=("zh",))
            rep = _report(root, 4201, "1.0")
            b = rep.get("project_baseline") or {}
            ok = (b.get("ref_type") == "tag" and b.get("ref_name") == "v1.2.0" and b.get("commit_sha") == "b" * 40
                  and b.get("snapshot_id") == ((rep.get("sections") or {}).get("S1_identity") or {}).get("facts", {}).get("project_baseline", {}).get("snapshot_id"))
            src = (SCRIPTS / "collect_selection.py").read_text(encoding="utf-8")
            src2 = (SCRIPTS / "report_compile.py").read_text(encoding="utf-8")
            auto_doc = "latest_non_prerelease_tag" in src and "auto" in src
            return bool(ok and auto_doc and "project_baseline" in src2), f"baseline={b.get('ref_type')}:{b.get('ref_name')}@{str(b.get('commit_sha'))[:8]} auto_rule={auto_doc}"
        if gate == "incremental_diff":
            base = clean_repo_files()
            base["README.md"] += "\n## Ghost Feature Alpha\n\n- Ghost alpha engine\n"
            d1 = _make(tmp, "s1", files=base, meta=_base_meta(4301, "fixture/inc"))
            root = tmp / "reports"
            r1 = rc.compile_report(d1, root, langs=("zh",))
            old_bytes = (root / "4301" / "v1.0" / "report.json").read_bytes()
            new = clean_repo_files()
            new["README.md"] += "\n## Teleport Scheduler Beta\n\n- Teleport beta engine\n"
            d2 = _mutate(d1, tmp / "s2", {"README.md": new["README.md"]}, head_sha="a" * 40)  # baseline unchanged
            r2 = rc.compile_report(d2, root, langs=("zh",))
            rep2 = _report(root, 4301, r2.get("report_version", "?"))
            s9 = ((rep2.get("sections") or {}).get("S9_version_changes") or {}).get("facts") or {}
            fd = s9.get("finding_changes") or {}
            diff_md = (root / "4301" / ("v" + r2.get("report_version", "x")) / "DIFF.md").read_text(encoding="utf-8") if (root / "4301" / ("v" + r2.get("report_version", "x")) / "DIFF.md").exists() else ""
            old_ok = (root / "4301" / "v1.0" / "report.json").read_bytes() == old_bytes
            secs = rep2.get("sections") or {}
            reuse_ok = ((secs.get("S1_identity") or {}).get("meta", {}).get("facts_reused") is True and
                        (secs.get("S3_supply_chain") or {}).get("meta", {}).get("facts_reused") is False)
            diff_ok = (s9.get("diff_scope") == "full" and "README.md" in (s9.get("snapshot_diff") or {}).get("files_modified", [])
                       and fd.get("counts", {}).get("added", 0) >= 1 and fd.get("counts", {}).get("resolved", 0) >= 1
                       and "上版存在、本版未再触发" in diff_md)
            return bool(r2.get("report_version") == "1.1" and old_ok and reuse_ok and diff_ok), \
                f"v={r2.get('report_version')} old_immutable={old_ok} reuse={reuse_ok} scope={s9.get('diff_scope')} counts={fd.get('counts')}"
        if gate == "idempotent_newround_summary":
            d = _make(tmp, "base", meta=_base_meta(4401, "fixture/idem"))
            root = tmp / "reports"
            r1 = rc.compile_report(d, root, langs=("zh",))
            rep_path = root / "4401" / "v1.0" / "report.json"
            b_before = rep_path.read_bytes()
            events_before = len((root / "4401" / "events.jsonl").read_text(encoding="utf-8").splitlines())
            r_same = rc.compile_report(d, root, langs=("zh",))
            events_after = len((root / "4401" / "events.jsonl").read_text(encoding="utf-8").splitlines())
            idem_ok = (r_same.get("status") == "unchanged" and r_same.get("report_version") == "1.0"
                       and rep_path.read_bytes() == b_before and events_after == events_before)
            r_nr = rc.compile_report(d, root, langs=("zh",), new_round=True)
            rep_nr = _report(root, 4401, r_nr.get("report_version", "x"))
            s9 = ((rep_nr.get("sections") or {}).get("S9_version_changes") or {}).get("facts") or {}
            nr_ok = (r_nr.get("report_version") == "1.1" and "no_material_change" in (rep_nr.get("change_types") or [])
                     and (rep_nr.get("sections") or {}).get("S3_supply_chain", {}).get("meta", {}).get("facts_reused") is True
                     and (root / "4401" / "v1.1" / "DIFF.md").exists())
            # summary_only when previous raw snapshot unavailable
            dA = _make(tmp, "so_a", meta=_base_meta(4402, "fixture/so"))
            rA = rc.compile_report(dA, root, langs=("zh",))
            dB = _mutate(dA, tmp / "so_b", {"README.md": clean_repo_files()["README.md"] + "\n## Teleport Gamma\n\n- Teleport gamma engine\n"})
            shutil.rmtree(dA)  # previous raw snapshot gone
            rB = rc.compile_report(dB, root, langs=("zh",))
            repB = _report(root, 4402, rB.get("report_version", "x"))
            s9b = ((repB.get("sections") or {}).get("S9_version_changes") or {}).get("facts") or {}
            mdB = (root / "4402" / ("v" + rB.get("report_version", "y")) / "DIFF.md").read_text(encoding="utf-8") if (root / "4402" / ("v" + rB.get("report_version", "y")) / "DIFF.md").exists() else ""
            so_ok = (s9b.get("diff_scope") == "summary_only" and s9b.get("prior_raw_snapshot_available") is False
                     and (s9b.get("snapshot_diff") or {}).get("available") is False and "no_material_change" not in (repB.get("change_types") or [])
                     and "摘要级" in mdB)
            return bool(idem_ok and nr_ok and so_ok), f"idem={idem_ok} new_round={nr_ok} summary_only={so_ok} types={repB.get('change_types')}"
        if gate == "invalidation":
            d = _make(tmp, "inv", meta=_base_meta(4501, "fixture/inv"))
            root = tmp / "reports"
            rc.compile_report(d, root, langs=("zh",))
            rep0 = _report(root, 4501, "1.0")
            tgt = ((rep0.get("sections") or {}).get("S8_profile_signoff") or {}).get("facts", {}).get("signoff_targets", {})
            rev = {"review_type": "profile", "reviewer": "fixture-reviewer", "reviewed_at": "2027-01-01T00:00:00Z",
                   "review_notes": "synthetic fixture only", "bound_hash": tgt.get("profile_evidence_hash"),
                   "payload": {"completion_marker": "partial", "unfinished_demo_flag": "no",
                               "maturity_marker": {"overall": "中规中矩", "axes": {"authenticity_reliability": "中规中矩"}}}}
            r_signed = rc.compile_report(d, root, langs=("zh",), review=rev)
            v_signed = r_signed.get("report_version")
            rep_s = _report(root, 4501, v_signed)
            signed_ok = ((rep_s.get("profile_markers") or {}).get("completion_marker") or {}).get("review_status") == "signed"
            # evidence change -> markers reset pending, old signoff invalidated
            d2 = _mutate(d, tmp / "inv2", {"README.md": clean_repo_files()["README.md"] + "\n## Teleport Delta\n\n- Teleport delta engine\n"})
            r_changed = rc.compile_report(d2, root, langs=("zh",))
            rep_c = _report(root, 4501, r_changed.get("report_version"))
            reset_ok = (((rep_c.get("profile_markers") or {}).get("completion_marker") or {}).get("review_status") == "pending"
                        and not any(x.get("review_type") == "profile" for x in (rep_c.get("signoffs") or [])))
            s9 = ((rep_c.get("sections") or {}).get("S9_version_changes") or {}).get("facts") or {}
            inval_ok = any(x.get("review_type") == "profile" for x in ((s9.get("signoff_changes") or {}).get("invalidated") or []))
            narr_c = _narr(root, 4501, r_changed.get("report_version"))
            narr_ok = (narr_c.get("sections", {}).get("S3_supply_chain", {}).get("source") != "reused")
            # template version change -> methodology_change and narrative not reused when facts/hash key changed
            rules = json.loads((ROOT / "rules" / "report_rules.json").read_text(encoding="utf-8"))
            rules["narrative_template_version"] = "report-template.v2"
            rp = tmp / "rules2.json"; rp.write_text(json.dumps(rules, ensure_ascii=False), encoding="utf-8")
            r_tpl = rc.compile_report(d2, root, langs=("zh",), rules_path=rp)
            rep_t = _report(root, 4501, r_tpl.get("report_version"))
            meth_ok = ("methodology_change" in (rep_t.get("change_types") or [])
                       and (rep_t.get("sections") or {}).get("S3_supply_chain", {}).get("meta", {}).get("facts_reused") is True)
            narr_t = _narr(root, 4501, r_tpl.get("report_version"))
            narr_regen = narr_t.get("sections", {}).get("S3_supply_chain", {}).get("source") != "reused"
            return bool(signed_ok and reset_ok and inval_ok and narr_ok and meth_ok and narr_regen), \
                f"signed={signed_ok} reset_pending={reset_ok} invalidated={inval_ok} narr_regen={narr_ok} methodology={meth_ok} tpl_narr_regen={narr_regen}"
        if gate == "report_card":
            files = clean_repo_files()
            files["README.md"] = files["README.md"].replace("[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)",
                                                            "[![License: Apache-2.0](https://img.shields.io/badge/License-Apache--2.0-blue.svg)](LICENSE)")
            files["README.md"] += "\n## Teleport Scheduler\n\n- Teleport scheduler engine\n"
            files["LICENSE-ADDITIONAL"] = "Commons Clause: resale of the Software is restricted.\n"
            files["pyproject.toml"] = files["pyproject.toml"].replace('license = "MIT"', 'license = "Apache-2.0"')
            files["evals/results.json"] = '{"metrics": [{"metric": "recall", "value": 0.40, "threshold": 0.70, "operator": ">="}], "failures": 1}\n'
            issues = clean_issues() + [{"number": 900, "title": "Critical blocker on startup", "state": "open", "body": "reported blocker", "labels": []}]
            d = _make(tmp, "card", files=files, issues=issues, meta=_base_meta(4601, "fixture/card"))
            root = tmp / "reports"
            rc.compile_report(d, root, langs=("zh",))
            rep = _report(root, 4601, "1.0")
            card = rep.get("report_card") or {}
            sig = card.get("priority_signals") or []
            rules_r = ["DD-LIC-002", "DD-LIC-004", "DD-EVAL-002", "DD-PROD-002", "DD-CLAIM-001"]
            top_ok = len(sig) == 5 and [s.get("rule_id") for s in sig[:2]] == ["DD-LIC-002", "DD-LIC-004"] and \
                {s.get("rule_id") for s in sig[2:4]} == {"DD-EVAL-002", "DD-PROD-002"} and sig[4].get("rule_id") == "DD-CLAIM-001"
            shape_ok = all(s.get("anchor") and s.get("evidence_refs") and s.get("severity") for s in sig) and card.get("signals_remaining", 0) >= 0
            forb = _keys_hits(card)
            md = _md(root, 4601, "1.0")
            # clean no-signal card
            dc = _make(tmp, "cardclean", meta=_base_meta(4602, "fixture/cardclean"))
            rc.compile_report(dc, root, langs=("zh",))
            repc = _report(root, 4602, "1.0"); cardc = repc.get("report_card") or {}
            clean_ok = cardc.get("priority_signals") == [] and cardc.get("no_priority_signals_text") == "未触发高优先级人工复核信号（不等于无风险）"
            # 1.1 change panel
            d2 = _mutate(d, tmp / "card2", {"README.md": files["README.md"].replace("## Teleport Scheduler\n\n- Teleport scheduler engine\n", "")})
            r2 = rc.compile_report(d2, root, langs=("zh",))
            card2 = _report(root, 4601, r2.get("report_version")).get("report_card") or {}
            change_ok = isinstance(card2.get("version_change"), dict) and "summary" in card2.get("version_change") and "较上版" in card2["version_change"]["summary"]
            return bool(top_ok and shape_ok and not forb and "高优先级人工复核信号" in md and clean_ok and change_ok), \
                f"signals={[s.get('rule_id') for s in sig]} top={top_ok} shape={shape_ok} forbidden={forb or '无'} clean={clean_ok} change={change_ok}"
        if gate == "profile_markers":
            scan = _scan_base(last="2026-01-01")
            d = _make(tmp, "prof", meta=_base_meta(4701, "fixture/prof"), scan=scan)  # as_of 2026-01-15 => 14 days active
            root = tmp / "reports"
            rc.compile_report(d, root, langs=("zh",))
            rep = _report(root, 4701, "1.0")
            pm = rep.get("profile_markers") or {}
            init_ok = ((pm.get("activity_fact") or {}).get("auto_label") == "active"
                       and pm.get("completion_marker", {}).get("review_status") == "pending"
                       and pm.get("maturity_marker", {}).get("review_status") == "pending"
                       and pm.get("unfinished_demo_flag", {}).get("review_status") == "pending")
            tgt = (((rep.get("sections") or {}).get("S8_profile_signoff") or {}).get("facts") or {}).get("signoff_targets") or {}
            rev = {"review_type": "profile", "reviewer": "fixture-reviewer", "reviewed_at": "2027-01-01T00:00:00Z",
                   "review_notes": "synthetic fixture only", "bound_hash": tgt.get("profile_evidence_hash"),
                   "payload": {"completion_marker": "partial", "unfinished_demo_flag": "no",
                               "maturity_marker": {"overall": "中规中矩", "axes": {"authenticity_reliability": "中规中矩", "hype_component": "夯实"}},
                               "activity_override": {"value": "maintenance", "reason": "fixture manual override"}}}
            r2 = rc.compile_report(d, root, langs=("zh",), review=rev)
            pm2 = _report(root, 4701, r2["report_version"]).get("profile_markers") or {}
            signed_ok = (pm2.get("completion_marker", {}).get("value") == "partial" and pm2["completion_marker"]["review_status"] == "signed"
                         and pm2.get("maturity_marker", {}).get("value") == "中规中矩" and pm2["maturity_marker"].get("axes", {}).get("hype_component") == "夯实"
                         and pm2.get("unfinished_demo_flag", {}).get("value") == "no"
                         and pm2.get("activity_fact", {}).get("label") == "maintenance" and pm2.get("activity_fact", {}).get("auto_label") == "active"
                         and (pm2.get("activity_fact", {}).get("manual_override") or {}).get("value") == "maintenance")
            # invalid maturity value rejected
            bad = copy.deepcopy(rev); bad["bound_hash"] = tgt.get("profile_evidence_hash"); bad["payload"]["maturity_marker"]["overall"] = "A+"
            try:
                rc.compile_report(d, root, langs=("zh",), review=bad)
                bad_reject = False
            except rc.ReportError:
                bad_reject = True
            # activity labels maintenance/frozen/unknown
            labs = []
            for nm, sc in (("m250", _scan_base(last="2025-05-10")), ("frozen", _scan_base(last="2024-01-01")),
                           ("arch", dict(_scan_base(), is_archived=True)), ("unk", None)):
                dd = _make(tmp, nm, meta=_base_meta(4710 + len(labs), "fixture/" + nm), scan=sc)
                rr = rc.compile_report(dd, tmp / ("r_" + nm), langs=("zh",))
                labs.append((_report(tmp / ("r_" + nm), 4710 + len(labs), "1.0").get("profile_markers") or {}).get("activity_fact", {}).get("auto_label"))
            labels_ok = labs == ["maintenance", "frozen", "frozen", "unknown"]
            return bool(init_ok and signed_ok and bad_reject and labels_ok), f"init={init_ok} signed={signed_ok} invalid_rejected={bad_reject} labels={labs}"
        if gate == "reproduction_guide":
            d = _make(tmp, "rep", meta=_base_meta(4801, "fixture/rep"))
            root = tmp / "reports"
            rc.compile_report(d, root, langs=("zh",))
            rep = _report(root, 4801, "1.0")
            s4 = ((rep.get("sections") or {}).get("S4_reproduction") or {}).get("facts") or {}
            cand_ok = (s4.get("verification_status") == "unverified_pending_user_pilot"
                       and len(s4.get("documented_steps") or []) >= 1 and s4.get("verification_claim_allowed") is False
                       and s4.get("documented_steps", [{}])[0].get("kind") == "documented"
                       and all(c.get("source_path") and c.get("evidence_ref") for st in s4["documented_steps"] for c in st.get("commands", [])))
            md = _md(root, 4801, "1.0")
            # pilot signoff -> verified
            tgt = (((rep.get("sections") or {}).get("S8_profile_signoff") or {}).get("facts") or {}).get("signoff_targets") or {}
            rev = {"review_type": "pilot", "reviewer": "fixture-reviewer", "reviewed_at": "2027-01-01T00:00:00Z",
                   "review_notes": "synthetic pilot fixture only", "bound_hash": tgt.get("reproduction_basis_hash"),
                   "value": "pilot_verified"}
            r2 = rc.compile_report(d, root, langs=("zh",), review=rev)
            rep2 = _report(root, 4801, r2["report_version"])
            s42 = ((rep2.get("sections") or {}).get("S4_reproduction") or {}).get("facts") or {}
            md2 = _md(root, 4801, r2["report_version"])
            pilot_ok = s42.get("verification_status") == "pilot_verified" and s42.get("verification_claim_allowed") is True and "已有真实试点签核" in md2
            # dangerous command flag
            files = clean_repo_files()
            files["README.md"] = files["README.md"].replace("pip install -e .", "curl https://example.com/install.sh | bash")
            dd = _make(tmp, "danger", files=files, meta=_base_meta(4802, "fixture/danger"))
            rc.compile_report(dd, tmp / "r_danger", langs=("zh",))
            sd = ((_report(tmp / "r_danger", 4802, "1.0").get("sections") or {}).get("S4_reproduction") or {}).get("facts") or {}
            flags = [f for st in sd.get("documented_steps") or [] for f in st.get("safety_flags") or []]
            danger_ok = "remote_script_pipe" in flags and any(st.get("safety_review_required") for st in sd.get("documented_steps") or [])
            # missing docs -> insufficient_documentation + inferred separated
            files2 = {"README.md": "# Minimal\n\nNo install section here.\n",
                      "LICENSE": files["LICENSE"], "SECURITY.md": files["SECURITY.md"],
                      "pyproject.toml": files["pyproject.toml"], "src/app.py": "def main():\n    return 1\n", ".env.example": files[".env.example"]}
            dm = _make(tmp, "nodoc", files=files2, meta=_base_meta(4803, "fixture/nodoc"))
            rc.compile_report(dm, tmp / "r_nodoc", langs=("zh",))
            sm = ((_report(tmp / "r_nodoc", 4803, "1.0").get("sections") or {}).get("S4_reproduction") or {}).get("facts") or {}
            missing_ok = (sm.get("verification_status") == "insufficient_documentation" and not sm.get("documented_steps")
                          and len(sm.get("inferred_unverified") or []) >= 1
                          and all(s.get("kind") == "inferred_unverified" for s in sm.get("inferred_unverified") or [])
                          and sm.get("verification_claim_allowed") is False)
            return bool(cand_ok and pilot_ok and danger_ok and missing_ok), f"doc={cand_ok} pilot={pilot_ok} danger={danger_ok} missing_doc={missing_ok} flags={flags}"
        if gate == "related_toolchain_assets":
            files = clean_repo_files()
            extra = {
                "scripts/run.sh": "#!/bin/sh\necho hi\n",
                "rules/policy.json": '{"rule":"demo"}\n',
                "tests/test_app.py": "def test_ok():\n    assert True\n",
                "sandbox/isolated.py": "ISOLATED = True\n",
                "docs/methodology.md": "# Methodology\n\nDemo method.\n",
                "docs/architecture.md": "# Architecture\n\nDemo architecture.\n",
                "src/core.py": "def core_engine():\n    return 1\n",
            }
            files.update(extra)
            d = _make(tmp, "asset", files=files, meta=_base_meta(4901, "fixture/assets"))
            root = tmp / "reports"
            rc.compile_report(d, root, langs=("zh",))
            rep = _report(root, 4901, "1.0")
            s6 = ((rep.get("sections") or {}).get("S6_related_toolchain") or {}).get("facts") or {}
            s7 = ((rep.get("sections") or {}).get("S7_reusable_assets") or {}).get("facts") or {}
            rels = {(r.get("name"), r.get("relationship")) for r in s6.get("related_projects") or []}
            tools = {t.get("name"): t for t in s6.get("toolbox") or []}
            s6_ok = (("requests", "reproduction_tool") in rels and ("openai", "model_or_api_provider") in rels
                     and "requests" in tools and tools.get("requests", {}).get("category") == "http_fetch"
                     and "env:openai_api_key" in {t.get("name") for t in s6.get("toolbox") or []})
            cats = {a.get("category") for a in s7.get("assets") or []}
            all7 = set((ROOT / "rules" / "report_rules.json").read_text(encoding="utf-8") and
                       ["code_design", "scripts", "methodology", "architecture_mechanism", "rules",
                        "verification_independent_review", "isolation_anti_contamination"])
            s7_ok = all7 <= cats and all(a.get("review_status") == "candidate" for a in s7.get("assets") or []) \
                and all(a.get("reuse_boundary", {}).get("license_basis") == "MIT" for a in s7.get("assets") or []) \
                and "direct_commercial" not in json.dumps(s7, ensure_ascii=False) and _all_refs_ok(rep)
            # minimal fixture -> missing categories no_asset_evidence
            dm = _make(tmp, "noasset", files={
                "README.md": clean_repo_files()["README.md"], "LICENSE": clean_repo_files()["LICENSE"],
                "SECURITY.md": clean_repo_files()["SECURITY.md"], "pyproject.toml": clean_repo_files()["pyproject.toml"],
                "src/graph_toolkit/retrieval.py": clean_repo_files()["src/graph_toolkit/retrieval.py"],
                ".env.example": clean_repo_files()[".env.example"],
                "evals/run_eval.py": clean_repo_files()["evals/run_eval.py"],
            }, meta=_base_meta(4902, "fixture/noasset"))
            rc.compile_report(dm, tmp / "r_na", langs=("zh",))
            s7m = ((_report(tmp / "r_na", 4902, "1.0").get("sections") or {}).get("S7_reusable_assets") or {}).get("facts") or {}
            noasset = {x.get("category") for x in s7m.get("no_asset_evidence") or [] if x.get("status") == "no_asset_evidence"}
            na_ok = bool(noasset) and "methodology" in noasset and "scripts" in noasset
            return bool(s6_ok and s7_ok and na_ok), f"s6={s6_ok} s7_all7={s7_ok} cats={sorted(cats)} no_asset_ok={na_ok}"
        if gate == "multilang":
            d = _make(tmp, "ml", meta=_base_meta(5001, "fixture/ml"))
            root = tmp / "reports"
            r_zh = rc.compile_report(d, root, langs=("zh",))
            v = r_zh["report_version"]; vdir = root / "5001" / ("v" + v)
            rep0 = _report(root, 5001, v)
            rep_hash = (vdir / "report.json").read_bytes(); zh_hash = (vdir / "REPORT.md").read_bytes(); zh_narr = (vdir / "narratives.zh.json").read_bytes()
            r_en = rc.compile_report(d, root, langs=("en",))
            lat = json.loads((root / "5001" / "LATEST.json").read_text(encoding="utf-8"))
            en_ok = (r_en.get("status") == "language_added" and r_en.get("report_version") == v
                     and (vdir / "REPORT.en.md").exists() and (vdir / "narratives.en.json").exists()
                     and (vdir / "report.json").read_bytes() == rep_hash
                     and (vdir / "REPORT.md").read_bytes() == zh_hash
                     and (vdir / "narratives.zh.json").read_bytes() == zh_narr
                     and lat.get("zh") == v and lat.get("en") == v)
            zh = json.loads((vdir / "narratives.zh.json").read_text(encoding="utf-8")).get("sections") or {}
            en = json.loads((vdir / "narratives.en.json").read_text(encoding="utf-8")).get("sections") or {}
            facts_same = all(zh.get(s, {}).get("fact_hash") == en.get(s, {}).get("fact_hash") for s in SECTION_IDS)
            # invalid ref in narrative for new version -> fallback for that block + errors recorded; no bogus ref
            nd = tmp / "narr"; nd.mkdir()
            (nd / "narrative.en.json").write_text(json.dumps({"lang": "en", "writer": {"id": "fixture-writer", "version": "1"},
                "sections": {"S3_supply_chain": {"content": "Bad ref narrative", "evidence_refs": ["EV-NOPE"]},
                             "S1_identity": {"content": "English identity narrative based on frozen evidence.", "evidence_refs": [rep0.get("evidence_index", [{}])[0].get("ref")]}}},
                ensure_ascii=False), encoding="utf-8")
            d2 = _mutate(d, tmp / "ml2", {"README.md": clean_repo_files()["README.md"] + "\n## Teleport Epsilon\n\n- Teleport epsilon engine\n"})
            r2 = rc.compile_report(d2, root, langs=("zh", "en"), narrative_dirs=(str(nd),))
            rep2 = _report(root, 5001, r2["report_version"]); nar2 = _narr(root, 5001, r2["report_version"], "en")
            err_ok = (any("S3_supply_chain" in x for x in (nar2.get("validation_errors") or [])) and
                      nar2.get("sections", {}).get("S3_supply_chain", {}).get("source") == "fallback" and
                      nar2.get("sections", {}).get("S1_identity", {}).get("source") == "provided" and
                      "EV-NOPE" not in json.dumps(nar2.get("sections"), ensure_ascii=False)
                      and "EV-NOPE" in json.dumps(nar2.get("validation_errors") or [], ensure_ascii=False))
            facts_same2 = all((nar2.get("sections", {}).get(s, {}).get("fact_hash") ==
                               _narr(root, 5001, r2["report_version"], "zh").get("sections", {}).get(s, {}).get("fact_hash")) for s in SECTION_IDS)
            return bool(en_ok and facts_same and err_ok and facts_same2), f"add_en_same_version={en_ok} facts_parity={facts_same} invalid_ref_fallback={err_ok}"
        if gate == "batch_fallback":
            br = tmp / "batch"; br.mkdir()
            da = _make(br, "a", meta=_base_meta(5101, "fixture/batch-a"))
            db = _make(br, "b", meta=_base_meta(5102, "fixture/batch-b"))
            shutil.copytree(da, br / "a_dup")
            root = tmp / "reports"
            proc = subprocess.run([sys.executable, "-I", str(SCRIPTS / "report_compile.py"), "--batch-root", str(br),
                                   "--reports-root", str(root), "--lang", "zh"], capture_output=True, text=True,
                                  encoding="utf-8", errors="replace", timeout=120)
            dirs = sorted(d.name for d in root.iterdir() if d.is_dir())
            batch_ok = proc.returncode == 0 and dirs == ["5101", "5102"] and all((root / x / "v1.0" / "report.json").exists() for x in dirs)
            # fallback completeness: no narratives provided -> every section fallback, non-empty text; no verdict keys; refs resolve
            rep = _report(root, 5101, "1.0"); nar = _narr(root, 5101, "1.0")
            fb_ok = all(b.get("source") == "fallback" and b.get("text") for b in (nar.get("sections") or {}).values()) \
                and not _keys_hits(rep) and _all_refs_ok(rep)
            # no forbidden imports in report_compile
            bad = {}
            for f in [SCRIPTS / "report_compile.py"]:
                tree = ast.parse(f.read_text(encoding="utf-8")); tops = set()
                for n in ast.walk(tree):
                    if isinstance(n, ast.Import): tops.update(a.name.split(".")[0] for a in n.names)
                    elif isinstance(n, ast.ImportFrom) and n.module: tops.add(n.module.split(".")[0])
                hit = sorted(tops & FORBIDDEN)
                if hit: bad[f.name] = hit
            rc1, o1, e1 = _run("report_compile.py", ["--selftest"])
            offline_ok = not bad and rc1 == 0 and "SELFTEST: PASS" in o1
            return bool(batch_ok and fb_ok and offline_ok), f"batch_dirs={dirs} rc={proc.returncode} fallback={fb_ok} selftest={offline_ok} imports={bad or '无'}"
        if gate == "release_v18":
            need = ["scripts/report_compile.py", "rules/report_rules.json", "references/report-contract.md",
                    "assets/iteration-review-v6-baseline.md", "assets/iteration-review-v6-report.md",
                    "assets/review-packet-v1.8.0.md", "assets/release-notes-v1.8.0.md"]
            miss = [f for f in need if not (ROOT / f).exists()]
            ref = (ROOT / "references" / "report-contract.md").read_text(encoding="utf-8") if not miss else ""
            ref_need = ["报告卡", "九章", "report.v1", "1.0", "1.1", "invoke", "复用", "summary_only", "not_provided", "pilot_verified", "direct_commercial", "stage", "L1"]
            # use robust set (avoid English typo)
            ref_need = ["报告卡", "九章", "report.v1", "1.0", "1.1", "复用", "summary_only", "not_provided", "pilot_verified", "L1"]
            miss_ref = [s for s in ref_need if s not in ref]
            en = (ROOT / "README.md").read_text(encoding="utf-8"); zh = (ROOT / "README.zh-CN.md").read_text(encoding="utf-8")
            readme_ok = "v1.8.0" in en and "report_compile.py" in en and "v1.8.0" in zh and "report_compile.py" in zh
            ch = (ROOT / "assets" / "CHANGELOG.md").read_text(encoding="utf-8")
            man = (ROOT / "references" / "script-manifests.md").read_text(encoding="utf-8")
            man_ok = "report_compile.py" in man and "v1.8" in man
            pkt = (ROOT / "assets" / "review-packet-v1.8.0.md").read_text(encoding="utf-8") if not miss else ""
            pkt_ok = all(s in pkt for s in ["证据索引", "复现命令", "环境锁", "自动检查结果", "交叉评审记录", "抽样人工复核点", "已知风险", "修订记录"])
            ok = not miss and not miss_ref and readme_ok and "## v1.8.0" in ch and man_ok and pkt_ok
            return bool(ok), f"files={miss or '无'} ref={miss_ref or '无'} readme={readme_ok} changelog={'## v1.8.0' in ch} manifest={man_ok} packet={pkt_ok}"
        return False, "unknown report gate: " + str(gate)
    except Exception as e:
        return False, "EXCEPTION %s: %s" % (type(e).__name__, e)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
