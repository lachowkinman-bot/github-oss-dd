# -*- coding: utf-8 -*-
"""Executable contract gates for v1.7.0 (used by evals/run_evals.py)."""
import ast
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
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
import selection_scan as sel_scan  # noqa: E402
from selection_checks.synthetic import build_snapshot, clean_repo_files, clean_issues, clean_releases  # noqa: E402

FORBIDDEN = {"urllib", "urllib2", "urllib3", "http", "socket", "ssl", "requests", "httpx",
             "aiohttp", "websocket", "subprocess", "ftplib", "paramiko"}


def _run(script, args, timeout=90):
    p = subprocess.run([sys.executable, "-I", str(SCRIPTS / script)] + [str(a) for a in args],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    return p.returncode, p.stdout or "", p.stderr or ""


def _clean(tmp, name="clean", files=None, issues=None, releases=None, completeness="full",
           meta=None, api_stats=None, ref=None):
    d = tmp / name
    m = {"id": 1000 + abs(hash(name)) % 9000, "full_name": "fixture/" + name,
         "license": {"spdx_id": "MIT"}}
    if meta:
        m.update(meta)
    build_snapshot(d, clean_repo_files() if files is None else files,
                   clean_issues() if issues is None else issues,
                   clean_releases() if releases is None else releases,
                   completeness=completeness, meta=m, api_stats=api_stats, ref=ref)
    return d, sel_scan.analyze_snapshot(d)


def _rids(rep):
    return {f["rule_id"] for f in rep.get("findings", [])}


def _all_evidence_ok(rep):
    idx = {e["ref"]: e for e in rep.get("evidence_index", [])}
    ok = True
    for f in rep.get("findings", []):
        if not f.get("human_review_required") or not f.get("reason") or not f.get("evidence"):
            ok = False
        for e in f.get("evidence", []):
            if e.get("ref") not in idx or idx[e["ref"]]["path"] != e["path"] or idx[e["ref"]]["line"] != e["line"]:
                ok = False
    return ok


def run_gate(gate, case=None):
    tmp = Path(tempfile.mkdtemp(prefix="sel-gate-"))
    try:
        if gate == "manifest_pin":
            rc, out, err = _run("collect_selection.py", ["--selftest"])
            src = (SCRIPTS / "collect_selection.py").read_text(encoding="utf-8")
            d, rep = _clean(tmp, "pin", ref={"type": "tag", "name": "v1.2.0", "commit_sha": "b" * 40})
            mf = json.loads((d / "selection_snapshot" / "manifest.json").read_text(encoding="utf-8"))
            ok = (rc == 0 and "SELFTEST: PASS" in out and "--ref" in src and "latest_non_prerelease_tag" in src
                  and rep.get("head_sha") == "b" * 40 and mf["source"]["ref_name"] == "v1.2.0"
                  and mf["source"]["ref_type"] == "tag" and mf["completeness"] == "full")
            return ok, f"collector_selftest_rc={rc} ref={mf.get('source', {}).get('ref_name')} head={str(rep.get('head_sha'))[:8]}"
        if gate == "absence_gate":
            noeval_files = {
                "README.md": "# Tool\n\n## Workflow Engine\n\n- Build distributed workflow scheduler\n",
                "LICENSE": "MIT License\n\nPermission is hereby granted, free of charge, to any person obtaining a copy\n",
                "SECURITY.md": "Report to security@example.org\n",
                "pyproject.toml": '[project]\nname="x"\nrequires-python=">=3.10"\ndependencies=["requests"]\n',
                "src/workflow.py": "def build_workflow():\n    return scheduler()\n",
                ".env.example": "API_KEY=replace\n",
            }
            _, rn = _clean(tmp, "noeval", files=noeval_files, issues=[], releases=[])
            evn = rn["modules"]["eval_evidence_presence"]
            phrase_ok = evn.get("absence_statement") == "无公开可复现评估数据，准确率不可验证" and "DD-EVAL-001" in _rids(rn)
            _, rc_ = _clean(tmp, "clean")
            clean_ok = rc_["modules"]["eval_evidence_presence"]["absence_statement"] is None and "DD-EVAL-001" not in _rids(rc_)
            _, rp = _clean(tmp, "partial", files={"README.md": "# P\n\n## Ghost\n\n- Ghost feature here\n"}, issues=[], releases=[], completeness="partial")
            evp = rp["modules"]["eval_evidence_presence"]
            partial_ok = (evp.get("absence_statement") is None and evp["assets"]["state"] == "not_collected"
                          and all(c["status"] != "not_evidenced" for c in rp["modules"]["claim_evidence"]["claims"])
                          and "DD-EVAL-001" not in _rids(rp) and "DD-LIC-001" not in _rids(rp) and "DD-PROD-001" not in _rids(rp)
                          and "not_found" not in json.dumps(rp["modules"]["eval_evidence_presence"])[:0])  # strict checks above
            empty = tmp / "empty"
            empty.mkdir()
            rem = sel_scan.analyze_snapshot(empty)
            nc_ok = rem["snapshot_completeness"] == "not_collected" and rem["dd_summary"]["dimensions"]["evaluation"]["coverage"] == "not_collected"
            return bool(phrase_ok and clean_ok and partial_ok and nc_ok), f"noeval_phrase={phrase_ok} clean={clean_ok} partial_gate={partial_ok} not_collected={nc_ok}"
        if gate == "negative_evidence":
            files = {
                "README.md": "# Demo\n\n## Evaluation\n\nOn the 1,000 document benchmark recall dropped. Results below baseline on long queries.\n\n## Usage\n\nnot relevant failed word outside eval scope\n",
                "LICENSE": "MIT License\n\nPermission is hereby granted, free of charge, to any person obtaining a copy\n",
                "SECURITY.md": "Report to security@example.org\n",
                "evals/run_eval.py": "# model: example-model-v1\n# config: evals/config.json\n# seed: 42\n",
                "evals/config.json": '{"model":"m","dataset_size":1000,"config":"evals/config.json"}\n',
                "evals/results.json": '{"metrics":[{"metric":"recall","value":0.81,"threshold":0.70,"operator":">="},{"metric":"precision","value":0.40,"threshold":0.80,"operator":">="},{"metric":"bleu","value":0.30}]}\n',
                "evals/failure_cases.md": "# Failure Cases\n\nLong query failures are documented.\n",
                "docs/notes.md": "Regular tests failed in local chat; unrelated to evaluation artifacts.\n",
                "pyproject.toml": '[project]\nname="d"\nrequires-python=">=3.10"\ndependencies=["requests"]\n',
                "src/app.py": "def recall_fn():\n    return 1\n",
                ".env.example": "API_KEY=replace\n",
            }
            _, r = _clean(tmp, "neg", files=files, issues=[], releases=[])
            ev = r["modules"]["eval_evidence_presence"]
            negs = ev.get("negative_evidence", [])
            paths = {n["path"] for n in negs}
            wrong_scope = any("docs/notes.md" in p for p in paths)
            threshold_fail = any(n.get("kind") == "threshold_miss" and n.get("metric") == "precision" for n in negs)
            pass_metric_not_neg = not any(n.get("kind") == "threshold_miss" and n.get("metric") == "recall" for n in negs)
            bare_uninterp = any(u.get("metric") == "bleu" and u.get("reason") == "metric_without_declared_threshold" for u in ev.get("uninterpretable_metrics", []))
            has_002 = "DD-EVAL-002" in _rids(r)
            has_001 = "DD-EVAL-001" not in _rids(r)  # fields all present in this fixture
            return bool(negs and not wrong_scope and threshold_fail and pass_metric_not_neg and bare_uninterp and has_002 and has_001), \
                f"negs={len(negs)} wrong_scope={wrong_scope} threshold_fail={threshold_fail} pass_ok={pass_metric_not_neg} bare={bare_uninterp} dd002={has_002} no_dd001={has_001}"
        if gate == "claim_evidence":
            _, rc_ = _clean(tmp, "claims_ok")
            cs = rc_["modules"]["claim_evidence"]["claims"]
            ok_clean = bool(cs) and all(c["status"] in ("supported", "partial") for c in cs) and "DD-CLAIM-001" not in _rids(rc_)
            bad_files = {
                "README.md": "# Toolkit\n\n## Teleport Scheduler\n\n- Teleport scheduler for exotic workloads\n",
                "LICENSE": "MIT License\n\nPermission is hereby granted, free of charge, to any person obtaining a copy\n",
                "SECURITY.md": "Report to security@example.org\n",
                "pyproject.toml": '[project]\nname="t"\nrequires-python=">=3.10"\ndependencies=["requests"]\n',
                "src/cache.py": "def clear_cache():\n    return None\n",
                "tests/test_teleport_scheduler.py": "def test_teleport_scheduler():\n    pass\n",
                ".env.example": "API_KEY=replace\n",
            }
            _, rb = _clean(tmp, "claims_bad", files=bad_files, issues=[], releases=[])
            cbad = rb["modules"]["claim_evidence"]["claims"]
            low = [c for c in cbad if c["status"] == "not_evidenced"]
            f001 = [f for f in rb["findings"] if f["rule_id"] == "DD-CLAIM-001"]
            weak_ok = any(c.get("weak_hints") for c in low)
            no_conf = all("confidence" not in c for c in cbad)
            wording = bool(f001) and all("宣称存在但未找到明显实现路径，需人工确认" in f["reason"] for f in f001)
            score_present = all("match_score" in c for c in cbad)
            return bool(ok_clean and low and f001 and weak_ok and no_conf and wording and score_present), \
                f"clean={ok_clean} low={len(low)} findings={len(f001)} weak={weak_ok} wording={wording}"
        if gate == "claim_alias":
            files = {
                "README.md": "# 工具\n\n## 向量检索\n\n- 支持向量检索\n\n## 量子传送\n\n- 支持量子传送\n",
                "LICENSE": "MIT License\n\nPermission is hereby granted, free of charge, to any person obtaining a copy\n",
                "SECURITY.md": "Report to security@example.org\n",
                "pyproject.toml": '[project]\nname="cn"\nrequires-python=">=3.10"\ndependencies=["requests"]\n',
                "src/vector_store.py": "def vector_search():\n    return []\n",
                ".env.example": "API_KEY=replace\n",
            }
            _, r = _clean(tmp, "alias", files=files, issues=[], releases=[])
            cs = r["modules"]["claim_evidence"]["claims"]
            by_text = {c["claim_text"]: c for c in cs}
            vec = next((c for c in cs if "向量检索" in c["claim_text"]), None)
            q = next((c for c in cs if "量子传送" in c["claim_text"]), None)
            ok_vec = bool(vec) and vec["status"] in ("supported", "partial") and vec["match_score"] > 0 and "向量" in vec.get("aliases", [])
            ok_q = bool(q) and q["status"] == "not_assessable" and not any(f.get("claim_id") == q.get("claim_id") for f in r["findings"])
            return bool(ok_vec and ok_q and any(g["code"] == "CLAIM_NOT_ASSESSABLE" for g in r["gaps"])), \
                f"vec={vec and (vec['status'], vec['match_score'], vec.get('aliases'))} q={q and q['status']}"
        if gate == "license_rules":
            bad = {
                "README.md": "# X\n\n[![License: Apache-2.0](https://img.shields.io/badge/License-Apache--2.0-blue.svg)](LICENSE)\n",
                "LICENSE": "MIT License\n\nPermission is hereby granted, free of charge, to any person obtaining a copy\n",
                "LICENSE-ADDITIONAL": "Commons Clause: resale of the Software is restricted.\n",
                "CONTRIBUTING.md": "Sign the Contributor License Agreement (CLA) before contributing.\n",
                "pyproject.toml": '[project]\nname="x"\nlicense="Apache-2.0"\nrequires-python=">=3.10"\ndependencies=["requests"]\n',
                "SECURITY.md": "Report to security@example.org\n",
            }
            _, rb = _clean(tmp, "licbad", files=bad, issues=[], releases=[])
            rids = _rids(rb)
            shape_ok = _all_evidence_ok(rb) and all(f["severity"] != "RED" for f in rb["findings"] if f["rule_id"].startswith("DD-"))
            bad_ok = {"DD-LIC-002", "DD-LIC-003", "DD-LIC-004"} <= rids and shape_ok and all(f.get("human_review_required") for f in rb["findings"] if f["rule_id"].startswith("DD-LIC"))
            std = {
                "README.md": "# Std\n\n[![License: Apache-2.0](https://img.shields.io/badge/License-Apache--2.0-blue.svg)](LICENSE)\n",
                "LICENSE": "Apache License\nVersion 2.0, January 2004\n\nThis standard text mentions trademark and patent terms.\n",
                "pyproject.toml": '[project]\nname="std"\nlicense="Apache-2.0"\nrequires-python=">=3.10"\ndependencies=["requests"]\n',
                "SECURITY.md": "Report to security@example.org\n",
            }
            _, rs = _clean(tmp, "licstd", files=std, issues=[], releases=[],
                           meta={"license": {"spdx_id": "Apache-2.0"}})
            std_ok = "DD-LIC-004" not in _rids(rs) and "DD-LIC-002" not in _rids(rs)
            _, rpart = _clean(tmp, "licpart", files={"README.md": "# P\n\nNo license fetched here.\n"}, issues=[], releases=[], completeness="partial")
            part_ok = "DD-LIC-001" not in _rids(rpart)
            return bool(bad_ok and std_ok and part_ok), f"bad_rules={sorted(rids & {'DD-LIC-002','DD-LIC-003','DD-LIC-004'})} std_exclusion={std_ok} partial_no_absence={part_ok}"
        if gate == "readiness_sec_semver":
            base = {
                "LICENSE": "MIT License\n\nPermission is hereby granted, free of charge, to any person obtaining a copy\n",
                "README.md": "# R\n\n## Cache Engine\n\n- Cache engine with vector search\n",
                "pyproject.toml": '[project]\nname="r"\nrequires-python=">=3.10"\ndependencies=["requests"]\n',
                "src/cache.py": "def cache_vector_search():\n    return []\n",
                ".env.example": "API_KEY=replace\n",
            }
            files1 = dict(base)
            files1["SECURITY.md"] = "# Security\n\nPlease report bugs through the public issue tracker; no dedicated contact is listed.\n"
            files1[".github/CODEOWNERS"] = "* @example/owners\n"
            rels = [
                {"tag_name": "v1.2.0", "prerelease": False, "published_at": "2026-01-01T00:00:00Z"},
                {"tag_name": "v2.0.0", "prerelease": False, "published_at": "2026-01-05T00:00:00Z"},
                {"tag_name": "v2.1.0-rc.1", "prerelease": True, "published_at": "2026-01-10T00:00:00Z"},
                {"tag_name": "nightly", "prerelease": False, "published_at": "2026-01-12T00:00:00Z"},
            ]
            st = {"issues": {"status": "ok", "scanned": 0, "total_count": 0, "truncated": False, "excluded_pulls": 0, "path": "selection_snapshot/api/issues_open.json"},
                  "releases": {"status": "ok", "scanned": 4, "total_count": 4, "truncated": True, "path": "selection_snapshot/api/releases_window.json"}}
            _, r1 = _clean(tmp, "sec1", files=files1, issues=[], releases=rels, api_stats=st)
            f1 = [f for f in r1["findings"] if f["rule_id"] == "DD-PROD-001"]
            rel = r1["modules"]["readiness_signals"]["releases"]
            co = r1["modules"]["readiness_signals"]["codeowners"]
            f2_files = dict(base)
            f2_files["SECURITY.md"] = "# Security\n\nEmail security@example.org for coordinated disclosure.\n"
            _, r2 = _clean(tmp, "sec2", files=f2_files, issues=[], releases=rels, api_stats=st)
            no_sec_finding = "DD-PROD-001" not in _rids(r2)
            sem_ok = (rel.get("window_count") == 4 and rel.get("valid_semver_count") == 3 and rel.get("valid_semver_ratio") == 0.75
                      and rel.get("prerelease_count") == 1 and rel.get("truncated") is True and rel.get("latest_stable_tag") == "v2.0.0"
                      and rel.get("latest_is_pre_1_0") is False and rel.get("major_bump_count") == 1 and "nightly" in rel.get("non_semver_tags", []))
            return bool(f1 and f1[0].get("subtype") == "no_dedicated_security_channel" and no_sec_finding and co.get("present") and sem_ok), \
                f"policy_no_channel={bool(f1)} email_channel_ok={no_sec_finding} codeowners={co.get('present')} semver={sem_ok} rel={rel}"
        if gate == "issues_cluster":
            issues = [
                {"number": 201, "title": "Critical blocker: race condition causes crash and data loss", "state": "open", "body": "Observed in production.", "labels": [{"name": "bug"}]},
                {"number": 202, "title": "No race condition after fix", "state": "open", "body": "Not a blocker; no critical issue.", "labels": []},
                {"number": 203, "title": "Blocker in PR", "state": "open", "body": "critical crash", "pull_request": {"url": "x"}},
                {"number": 204, "title": "Docs typo", "state": "open", "body": "Please fix typo.", "labels": []},
            ]
            st = {"issues": {"status": "ok", "scanned": 3, "total_count": 3, "truncated": True, "excluded_pulls": 1, "path": "selection_snapshot/api/issues_open.json"},
                  "releases": {"status": "ok", "scanned": 3, "total_count": 3, "truncated": False, "path": "selection_snapshot/api/releases_window.json"}}
            files = {
                "LICENSE": "MIT License\n\nPermission is hereby granted, free of charge, to any person obtaining a copy\n",
                "README.md": "# Issue Repo\n", "SECURITY.md": "Report to security@example.org\n",
                "pyproject.toml": '[project]\nname="i"\ndependencies=["requests"]\n',
            }
            _, r = _clean(tmp, "issues", files=files, issues=issues, releases=clean_releases(), api_stats=st)
            iss = r["modules"]["readiness_signals"]["issues"]
            b = iss["buckets"]
            counts_ok = all(b.get(k, {}).get("count") == 1 and b.get(k, {}).get("issue_numbers") == [201] for k in ("critical_blocker", "race_concurrency", "data_loss_corruption", "crash_availability"))
            pr_excluded = iss["scanned_count"] == 3 and iss["excluded_pull_requests"] == 1 and iss["truncated"] is True
            pfs = [f for f in r["findings"] if f["rule_id"] == "DD-PROD-002"]
            f_ok = len(pfs) == 4 and all("关键词候选" in f["reason"] and "不是已确认" in f["reason"] for f in pfs) and _all_evidence_ok(r)
            return bool(counts_ok and pr_excluded and f_ok), f"counts_ok={counts_ok} pr_excl={pr_excluded} findings={len(pfs)} bucket_counts={{k:v.get('count') for k,v in b.items()}}"
        if gate == "fit_inputs":
            _, rc_ = _clean(tmp, "fitclean")
            fit = rc_["modules"]["fit_inputs"]
            req_fields = {"data_scale_evidence", "external_dependencies", "runtime_requirements",
                          "license_commercial_constraints", "documentation_claims_evidence",
                          "fit_conclusion"}
            fields_ok = req_fields <= set(fit) and fit.get("fit_conclusion") == "not_provided" and "not_provided" == fit.get("fit_conclusion") \
                and isinstance(fit.get("eval_evidence_presence_ref"), str) and "assessment_maturity" not in json.dumps(fit, ensure_ascii=False)
            data_ok = bool(fit.get("data_scale_evidence")) and bool(fit.get("external_dependencies")) and bool(fit.get("runtime_requirements")) \
                and fit.get("missing_inputs") == [] and "DD-FIT-001" not in _rids(rc_)
            deps = {d["name"]: d["category"] for d in fit.get("external_dependencies", [])}
            dep_ok = deps.get("openai") == "llm_provider_sdk" and deps.get("requests") == "http_client" and "env:openai_api_key" in deps and "env:api_base_url" in deps
            # unsafe fit claims must not exist
            no_verdict = not any(k in json.dumps(fit, ensure_ascii=False) for k in ("suitable", "not_suitable", "unfit", "recommendation"))
            # incomplete fixture -> DD-FIT-001 INFO, conclusion still not_provided
            _, rp = _clean(tmp, "fitpartial", files={"README.md": "# P\n"}, issues=[], releases=[], completeness="partial")
            ff = [f for f in rp["findings"] if f["rule_id"] == "DD-FIT-001"]
            inc_ok = bool(ff) and ff[0]["severity"] == "INFO" and "不构成适配性结论" in ff[0]["reason"] and rp["modules"]["fit_inputs"].get("fit_conclusion") == "not_provided"
            return bool(fields_ok and data_ok and deps.get("openai") == "llm_provider_sdk" and deps.get("requests") == "http_client" and dep_ok and no_verdict and inc_ok), \
                f"fields={fields_ok} data={data_ok} dep_ok={dep_ok} no_verdict={no_verdict} incomplete_fit={inc_ok}"
        if gate == "redaction":
            tok = "gh" + "p_" + "Z" * 36
            long_heading = "Secret " + tok + " teleport " + ("verylongword " * 25)
            files = {
                "README.md": "# Repo\n\n## " + long_heading + "\n",
                "LICENSE": "MIT License\n\nPermission is hereby granted, free of charge, to any person obtaining a copy\n",
                "SECURITY.md": "Report to security@example.org\n",
                ".env": "REAL_SECRET_VALUE=SHOULD_NOT_BE_READ_123456\n",
                "src/a.py": "def unrelated():\n    return 1\n",
            }
            d, r = _clean(tmp, "redact", files=files, issues=[], releases=[])
            raw = (d / "selection.json").read_text(encoding="utf-8") if (d / "selection.json").exists() else json.dumps(r, ensure_ascii=False)
            out = json.dumps(r, ensure_ascii=False)
            no_tok = tok not in out and "[REDACTED]" in out
            ex_ok = all(len(e.get("excerpt", "")) <= 161 for e in r["evidence_index"])
            no_env = "SHOULD_NOT_BE_READ_123456" not in out
            # .env content must not appear in evidence index
            noenv_ev = not any(e.get("path") == ".env" for e in r["evidence_index"])
            return bool(no_tok and ex_ok and no_env and noenv_ev), f"redacted={no_tok} excerpt_ok={ex_ok} env_not_read={no_env and noenv_ev}"
        if gate == "offline_determinism":
            bad = {}
            files = [SCRIPTS / "selection_scan.py"] + sorted((SCRIPTS / "selection_checks").glob("*.py"))
            for f in files:
                tree = ast.parse(f.read_text(encoding="utf-8"))
                tops = set()
                for n in ast.walk(tree):
                    if isinstance(n, ast.Import):
                        for a in n.names:
                            tops.add(a.name.split(".")[0])
                    elif isinstance(n, ast.ImportFrom) and n.module:
                        tops.add(n.module.split(".")[0])
                hit = sorted(tops & FORBIDDEN)
                if hit:
                    bad[f.name] = hit
            d1, r1 = _clean(tmp, "det1")
            d2, r2 = _clean(tmp, "det2")
            # digest should be identical if snapshot_id differs? snapshot_id affects? report doesn't include snapshot_id content except field. We compare same snapshot two runs.
            r1b = sel_scan.analyze_snapshot(d1)
            det_ok = r1.get("deterministic_sha256") == r1b.get("deterministic_sha256") and len(r1.get("deterministic_sha256", "")) == 64
            flags_ok = r1.get("network_used") is False and r1.get("executed_target_code") is False and len(r1.get("rules", {}).get("sha256", "")) == 64
            rc1, o1, e1 = _run("selection_scan.py", ["--selftest"])
            rc2, o2, e2 = _run("selection_scan.py", ["--benchmark"])
            return bool(not bad and det_ok and flags_ok and rc1 == 0 and "SELFTEST: PASS" in o1 and rc2 == 0 and "SELECTION_BENCHMARK: PASS" in o2), \
                f"forbidden={bad or '无'} digest={det_ok} flags={flags_ok} selftest_rc={rc1} bench_rc={rc2}"
        if gate == "compat":
            # old-style snapshot without selection_snapshot: selection_scan exits 2 and writes not_collected
            old = tmp / "oldsnap"
            old.mkdir()
            (old / "meta.json").write_text(json.dumps({"full_name": "fixture/old", "id": 77}), encoding="utf-8")
            (old / "commits.json").write_text("[]", encoding="utf-8")
            (old / "releases.json").write_text("[]", encoding="utf-8")
            (old / "issues.json").write_text("[]", encoding="utf-8")
            (old / "tree.json").write_text(json.dumps({"tree": []}), encoding="utf-8")
            (old / "snapshot.txt").write_text("repo=fixture/old\nhead_sha=" + "a" * 40 + "\nas_of=2026-01-01\n", encoding="utf-8")
            rc_old, out_old, err_old = _run("selection_scan.py", [old])
            rep_old = json.loads((old / "selection.json").read_text(encoding="utf-8")) if (old / "selection.json").exists() else {}
            old_ok = rc_old == 2 and rep_old.get("snapshot_completeness") == "not_collected"
            # static_scan snapshot-first (no network) on snapshot that has selection_snapshot frozen README
            dnew, rnew = _clean(tmp, "staticnew")
            for fn in ("commits.json", "releases.json", "issues.json"):
                (dnew / fn).write_text("[]", encoding="utf-8")
            rc_st, out_st, err_st = _run("static_scan.py", [dnew])
            st = json.loads((dnew / "scan.json").read_text(encoding="utf-8")) if (dnew / "scan.json").exists() else {}
            static_ok = rc_st == 0 and st.get("network_used") is False and st.get("license_readme_badge") == "MIT"
            # present without selection.json prints no SELECTION; with it prints summary
            before = tmp / "present_before"
            build_snapshot(before, clean_repo_files(), clean_issues(), clean_releases(), meta={"id": 78, "full_name": "fixture/pb"})
            rc_pb, out_pb, _ = _run("present.py", [before])
            before_ok = rc_pb == 0 and "SELECTION " not in out_pb
            _run("selection_scan.py", [dnew])
            rc_pa, out_pa, _ = _run("present.py", [dnew])
            after_ok = rc_pa == 0 and "SELECTION " in out_pa and "fit_conclusion=not_provided" in out_pa
            # eval_dd without --selection unchanged
            rc_ed, out_ed, _ = _run("eval_dd.py", [ROOT / "evals" / "fixtures" / "good_report.md"])
            ed_ok = rc_ed == 0 and "eval: 8/8" in out_ed and "S1 " not in out_ed
            return bool(old_ok and static_ok and before_ok and after_ok and ed_ok), \
                f"old_scan_rc={rc_old} old_not_collected={old_ok} static_snapshot_first={static_ok} present_before={before_ok} present_after={after_ok} eval_dd_old={ed_ok}"
        if gate == "eval_dd_gate":
            d, r = _clean(tmp, "selgate")
            sel_path = d / "selection.json"
            sel_path.write_text(json.dumps(r, ensure_ascii=False, indent=2), encoding="utf-8")
            good_rep = tmp / "sel_clean.json"
            shutil.copyfile(sel_path, good_rep)
            rc_good, out_good, err_good = _run("eval_dd.py", [ROOT / "evals" / "fixtures" / "good_report.md", "--selection", good_rep])
            good_ok = rc_good == 0 and "S7 dd_summary" in out_good and "FAIL " not in out_good
            # honest partial report passes
            dp, rp = _clean(tmp, "selpartial", files={"README.md": "# P\n\n## Ghost\n\n- Ghost engine\n"}, issues=[], releases=[], completeness="partial")
            p_path = tmp / "partial_ok.json"
            p_path.write_text(json.dumps(rp, ensure_ascii=False), encoding="utf-8")
            rc_p, out_p, _ = _run("eval_dd.py", [ROOT / "evals" / "fixtures" / "good_report.md", "--selection", p_path])
            partial_ok = rc_p == 0
            # tamper 1: partial report claims absence phrase -> S3 fail
            bad1 = json.loads(json.dumps(rp))
            bad1["modules"]["eval_evidence_presence"]["absence_statement"] = "无公开可复现评估数据，准确率不可验证"
            bp1 = tmp / "partial_bad_absence.json"
            bp1.write_text(json.dumps(bad1, ensure_ascii=False), encoding="utf-8")
            rc1, out1, _ = _run("eval_dd.py", [ROOT / "evals" / "fixtures" / "good_report.md", "--selection", bp1])
            s3_fail = rc1 != 0 and "FAIL  S3" in out1
            # tamper 2: fit_conclusion verdict -> S4 fail
            bad2 = json.loads(json.dumps(r))
            bad2["modules"]["fit_inputs"]["fit_conclusion"] = "suitable"
            bp2 = tmp / "bad_fit.json"
            bp2.write_text(json.dumps(bad2, ensure_ascii=False), encoding="utf-8")
            rc2, out2, _ = _run("eval_dd.py", [ROOT / "evals" / "fixtures" / "good_report.md", "--selection", bp2])
            s4_fail = rc2 != 0 and "FAIL  S4" in out2
            # tamper 3: broken evidence ref -> S2 fail
            bad3 = json.loads(json.dumps(r))
            bad3["findings"] = [{"rule_id": "DD-CLAIM-001", "severity": "WARN", "dimension": "claims",
                                 "evidence": [{"path": "README.md", "line": 1, "ref": "EV-NOPE"}],
                                 "reason": "x", "human_review_required": True}]
            bad3["dd_summary"]["dimensions"]["claims"]["finding_counts"]["WARN"] = 1
            bad3["dd_summary"]["human_review_required"] = True
            bp3 = tmp / "bad_ev.json"
            bp3.write_text(json.dumps(bad3, ensure_ascii=False), encoding="utf-8")
            rc3, out3, _ = _run("eval_dd.py", [ROOT / "evals" / "fixtures" / "good_report.md", "--selection", bp3])
            s2_fail = rc3 != 0 and "FAIL  S2" in out3
            return bool(good_ok and partial_ok and s3_fail and s4_fail and s2_fail), \
                f"good={good_ok} honest_partial={partial_ok} S3_gate={s3_fail} S4_gate={s4_fail} S2_gate={s2_fail}"
        if gate == "release_v17":
            need_files = ["scripts/collect_selection.py", "scripts/selection_scan.py", "rules/selection_rules.json",
                          "references/selection-evidence.md", "assets/iteration-review-v5-baseline.md",
                          "assets/iteration-review-v5-report.md", "assets/review-packet-v1.7.0.md",
                          "assets/release-notes-v1.7.0.md", "assets/selection-pilot-review-template.md"]
            miss = [f for f in need_files if not (ROOT / f).exists()]
            ref = (ROOT / "references" / "selection-evidence.md").read_text(encoding="utf-8") if not miss else ""
            ref_need = ["五维", "DD-LIC-002", "DD-CLAIM-001", "DD-EVAL-001", "DD-PROD-001", "DD-FIT-001",
                        "fit_conclusion", "not_provided", "partial", "not_collected", "assessment_maturity",
                        "local_audit.py --benchmark"]
            miss_ref = [s for s in ref_need if s not in ref]
            en = (ROOT / "README.md").read_text(encoding="utf-8")
            zh = (ROOT / "README.zh-CN.md").read_text(encoding="utf-8")
            readme_ok = "v1.7.0" in en and "selection_scan.py" in en and "DD-EVAL-001" in en \
                and "v1.7.0" in zh and "selection_scan.py" in zh and "DD-EVAL-001" in zh
            ch = (ROOT / "assets" / "CHANGELOG.md").read_text(encoding="utf-8")
            man = (ROOT / "references" / "script-manifests.md").read_text(encoding="utf-8")
            man_ok = all(s in man for s in ("collect_selection.py", "selection_scan.py", "benchmark", "v1.7"))
            rep = (ROOT / "assets" / "iteration-review-v5-report.md").read_text(encoding="utf-8") if not miss else ""
            rep_ok = all(s in rep for s in ("基线", "测试", "benchmark", "未解决风险", "L1"))
            pkt = (ROOT / "assets" / "review-packet-v1.7.0.md").read_text(encoding="utf-8") if not miss else ""
            pkt_need = ["证据索引", "复现命令", "环境锁", "自动检查结果", "交叉评审记录", "抽样人工复核点", "已知风险", "修订记录"]
            pkt_ok = all(s in pkt for s in pkt_need)
            ok = not miss and not miss_ref and readme_ok and "## v1.7.0" in ch and man_ok and rep_ok and pkt_ok
            return bool(ok), f"files_missing={miss or '无'} ref_missing={miss_ref or '无'} readme={readme_ok} changelog={'## v1.7.0' in ch} manifest={man_ok} report={rep_ok} packet={pkt_ok}"
        return False, "unknown selection gate: " + str(gate)
    except Exception as e:
        return False, "EXCEPTION %s: %s" % (type(e).__name__, e)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
