# -*- coding: utf-8 -*-
"""Dimension 4: deterministic production-readiness signals (facts only, no verdict)."""
import datetime
import json
import re
from pathlib import PurePosixPath

from .common import sorted_unique

SEMVER_RE = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)(?:-([0-9A-Za-z.-]+))?(?:\+[0-9A-Za-z.-]+)?$")


def _parse_semver(tag):
    m = SEMVER_RE.match((tag or "").strip())
    if not m:
        return None
    return {"major": int(m.group(1)), "minor": int(m.group(2)), "patch": int(m.group(3)),
            "prerelease": bool(m.group(4)), "raw": tag}


def _contains_clause_negation(clause, negations):
    for pat in negations:
        try:
            if re.search(pat, clause, re.I):
                return True
        except re.error:
            if pat.lower() in clause.lower():
                return True
    return False


def _keyword_hit(text, pat, negations):
    """Return matched terms in text, skipping matches preceded by a negation in the same clause."""
    terms = []
    for line in (text or "").splitlines():
        for m in re.finditer(pat, line, re.I):
            start = m.start()
            clause_start = 0
            for sep in (".", ";", "!", "?", "\n", "。", "；", "！", "？", ","):
                idx = line.rfind(sep, 0, start)
                if idx + 1 > clause_start:
                    clause_start = idx + 1
            clause = line[clause_start:start]
            if _contains_clause_negation(clause, negations):
                continue
            terms.append(m.group(0))
    return terms


def _security_policy(ctx, rules):
    paths = []
    for p in ctx.file_paths():
        low = p.lower()
        if any(re.search(pat, low) for pat in (rules.get("security_policy_paths") or [r"(^|/)security\.md$"])):
            paths.append(p)
    paths = sorted(set(paths))
    channels = []
    if paths:
        for p in paths:
            ev = ctx.add_evidence(p, 1, excerpt="security policy: " + p)
            paths_sig = {"path": p, "evidence_ref": ev["ref"]}
            for i, line in enumerate(ctx.lines(p), 1):
                found = False
                for m in re.finditer(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", line):
                    cev = ctx.add_evidence(p, i, excerpt=line)
                    channels.append({"type": "email", "value": m.group(0), "path": p, "line": i,
                                     "evidence_ref": cev["ref"], "policy_path": p})
                    found = True
                    break
                if found:
                    continue
                if re.search(r"(?i)https?://\S*(?:security|advis|vulnerab|report|hackerone|bugcrowd|huntr)\S*", line):
                    m = re.search(r"(?i)https?://\S*(?:security|advis|vulnerab|report|hackerone|bugcrowd|huntr)\S*", line)
                    cev = ctx.add_evidence(p, i, excerpt=line)
                    channels.append({"type": "url", "value": m.group(0).rstrip(").,;"), "path": p, "line": i,
                                     "evidence_ref": cev["ref"], "policy_path": p})
                    continue
                if re.search(r"(?i)github(?:\.com)?[^\n]{0,40}(?:security\s+advis|private\s+vulnerab|advisories)", line):
                    cev = ctx.add_evidence(p, i, excerpt=line)
                    channels.append({"type": "url", "value": "GitHub Security Advisories", "path": p,
                                     "line": i, "evidence_ref": cev["ref"], "policy_path": p})
                    continue
                mh = re.search(r"(?<![\w.])@[A-Za-z0-9_-]{2,}", line)
                if mh:
                    cev = ctx.add_evidence(p, i, excerpt=line)
                    channels.append({"type": "handle", "value": mh.group(0), "path": p, "line": i,
                                     "evidence_ref": cev["ref"], "policy_path": p})
    # dedupe channels by (type,value)
    uniq = []
    seen = set()
    for c in channels:
        k = (c["type"], c["value"].lower())
        if k not in seen:
            seen.add(k)
            uniq.append(c)
    if paths:
        status = "present"
    else:
        status = "not_found" if ctx.is_full else "not_collected"
    named = bool(uniq)
    if status == "present" and not named:
        ev0 = ctx.add_evidence(paths[0], 1, excerpt="security policy has no dedicated contact channel")
        ctx.add_finding("DD-PROD-001", "WARN", [ev0],
                        "存在 SECURITY 政策但未发现专门安全联系渠道，需人工确认", "readiness",
                        subtype="no_dedicated_security_channel")
    elif status == "not_found":
        evm = ctx.manifest_evidence("\"completeness\"")
        ctx.add_finding("DD-PROD-001", "WARN", [evm],
                        "完整快照未发现 SECURITY.md 或专门安全联系渠道，需人工确认", "readiness",
                        subtype="security_policy_missing")
    elif status == "not_collected":
        ctx.add_gap("SECURITY_POLICY_NOT_COLLECTED", "readiness",
                    "快照不完整，无法判断 SECURITY.md 是否存在")
    return {
        "status": status,
        "present": bool(paths),
        "paths": paths,
        "contact_channels": uniq,
        "named_channel": named,
    }


def _codeowners(ctx, rules):
    pats = rules.get("codeowners_paths") or [r"(^|/)codeowners$"]
    found = []
    for p in ctx.file_paths():
        if any(re.search(pat, p.lower()) for pat in pats):
            ev = ctx.add_evidence(p, 1, excerpt="ownership signal: " + p)
            found.append({"path": p, "evidence_ref": ev["ref"]})
    status = "present" if found else ("not_found" if ctx.is_full else "not_collected")
    return {"status": status, "present": bool(found), "paths": [x["path"] for x in found],
            "evidence_refs": [x["evidence_ref"] for x in found],
            "note": "ownership signal only; not a security contact channel"}


def _releases(ctx):
    api = ctx.api_meta("releases")
    path = api.get("path") or "selection_snapshot/api/releases_window.json"
    raw = ctx.read_path(path)
    if raw is None:
        return {"status": "not_collected", "window_count": None, "truncated": None,
                "valid_semver_count": None, "valid_semver_ratio": None, "prerelease_count": None,
                "prerelease_ratio": None, "latest_stable_tag": None, "latest_is_pre_1_0": None,
                "latest_stable_age_days": None, "major_bump_count": None, "non_semver_tags": [],
                "api_status": api.get("status", "unavailable")}
    try:
        rels = json.loads(raw)
    except Exception:
        rels = []
    if not isinstance(rels, list):
        rels = []
    parsed = []
    non_semver = []
    stable = []
    for r in rels:
        if not isinstance(r, dict):
            continue
        tag = r.get("tag_name") or r.get("name") or ""
        sv = _parse_semver(tag)
        if not sv:
            non_semver.append(tag)
            continue
        sv["draft"] = bool(r.get("draft"))
        sv["release_prerelease"] = bool(r.get("prerelease"))
        sv["prerelease"] = bool(sv["prerelease"] or sv["release_prerelease"])
        sv["published_at"] = r.get("published_at") or r.get("created_at") or ""
        parsed.append(sv)
        if not sv["prerelease"] and not sv["draft"]:
            stable.append(sv)
    n = len(parsed)
    valid = n
    pre = sum(1 for x in parsed if x["prerelease"])
    stable = sorted(stable, key=lambda z: z.get("published_at") or "", reverse=True)
    latest = stable[0] if stable else None
    age = None
    if latest and latest.get("published_at"):
        try:
            d1 = datetime.date.fromisoformat(str(latest["published_at"])[:10])
            d0 = datetime.date.fromisoformat(str(ctx.manifest.get("as_of", ""))[:10])
            age = (d0 - d1).days
        except Exception:
            age = None
    majors = []
    for x in sorted(stable, key=lambda z: z.get("published_at") or ""):
        majors.append(x["major"])
    major_bumps = sum(1 for i in range(1, len(majors)) if majors[i] != majors[i - 1])
    return {
        "status": "present" if rels else "empty",
        "window_count": len(rels),
        "truncated": bool(api.get("truncated", False)),
        "valid_semver_count": valid,
        "valid_semver_ratio": round(valid / float(len(rels)), 4) if rels else 0.0,
        "prerelease_count": pre,
        "prerelease_ratio": round(pre / float(valid), 4) if valid else 0.0,
        "latest_stable_tag": latest["raw"] if latest else None,
        "latest_is_pre_1_0": (latest["major"] == 0) if latest else None,
        "latest_stable_age_days": age,
        "major_bump_count": major_bumps,
        "non_semver_tags": sorted(set(non_semver))[:20],
        "api_status": api.get("status", "ok"),
    }


def _issues(ctx, rules):
    api = ctx.api_meta("issues")
    path = api.get("path") or "selection_snapshot/api/issues_open.json"
    raw = ctx.read_path(path)
    buckets_cfg = rules.get("issue_buckets") or {}
    negations = rules.get("issue_negations") or []
    empty_buckets = {k: {"count": 0, "issue_numbers": [], "evidence_refs": []} for k in buckets_cfg}
    if raw is None:
        return {"status": "not_collected", "scanned_count": None, "total_count": None,
                "truncated": None, "excluded_pull_requests": None, "buckets": empty_buckets,
                "api_status": api.get("status", "unavailable")}
    try:
        raw_items = json.loads(raw)
    except Exception:
        raw_items = []
    if not isinstance(raw_items, list):
        raw_items = []
    excluded_prs = 0
    items = []
    for x in raw_items:
        if not isinstance(x, dict):
            continue
        if "pull_request" in x or "merged_at" in x:
            excluded_prs += 1
            continue
        items.append(x)
    raw_lines = raw.splitlines()
    buckets = {k: {"count": 0, "issue_numbers": [], "evidence_refs": [], "matched_terms": []}
               for k in buckets_cfg}
    for idx, it in enumerate(items):
        num = it.get("number")
        if num is None:
            num = idx + 1
        title = str(it.get("title") or "")
        body = str(it.get("body") or "")
        labels = " ".join(str((lb or {}).get("name") or "") for lb in (it.get("labels") or []))
        text = title + "\n" + body + "\n" + labels
        for bname, pats in buckets_cfg.items():
            matched = []
            for pat in pats:
                matched.extend(_keyword_hit(text, pat, negations))
            matched = sorted_unique([m.lower() for m in matched])
            if not matched:
                continue
            b = buckets[bname]
            b["count"] += 1
            b["issue_numbers"].append(num)
            b["matched_terms"] = sorted_unique(b["matched_terms"] + matched)
            if len(b["evidence_refs"]) < 3:
                needle = '"number": %s' % num
                line = next((i for i, l in enumerate(raw_lines, 1) if needle in l.replace("  ", " ")), 1)
                ev = ctx.add_evidence(path, line, excerpt="#%s %s [%s]" % (num, title[:90], ", ".join(matched)))
                b["evidence_refs"].append(ev["ref"])
        # end buckets
    # finding per bucket
    for bname in sorted(buckets):
        b = buckets[bname]
        if b["count"] <= 0:
            continue
        ev_refs = b.get("evidence_refs") or []
        evs = []
        for r in ev_refs:
            e = next((x for x in ctx.evidence if x["ref"] == r), None)
            if e:
                evs.append({"path": e["path"], "line": e["line"], "ref": e["ref"]})
        ctx.add_finding("DD-PROD-002", "WARN", evs,
                        "open issue 关键词候选命中（%s：%d 条；关键词候选，不是已确认漏洞/缺陷）" % (bname, b["count"]),
                        "readiness", subtype=bname, bucket=bname, count=b["count"],
                        issue_numbers=b["issue_numbers"], matched_terms=b["matched_terms"],
                        truncated=bool(api.get("truncated", False)))
    total = api.get("total_count")
    if total is None:
        total = len(items)
    return {
        "status": "present",
        "scanned_count": len(items),
        "total_count": total,
        "truncated": bool(api.get("truncated", False)),
        "excluded_pull_requests": max(int(api.get("excluded_pulls", 0) or 0), excluded_prs),
        "buckets": buckets,
        "api_status": api.get("status", "ok"),
    }


def run(ctx):
    rules = ctx.rules
    security = _security_policy(ctx, rules)
    codeowners = _codeowners(ctx, rules)
    releases = _releases(ctx)
    issues = _issues(ctx, rules)
    module = {
        "security_policy": security,
        "codeowners": codeowners,
        "releases": releases,
        "issues": issues,
        "note": "production-readiness signals are facts for review only; no readiness verdict is produced",
    }
    return module
