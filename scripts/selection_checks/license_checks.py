# -*- coding: utf-8 -*-
"""Dimension 1: offline license facts, CLA/DCO signals and additional-term clues."""
import hashlib
import json
import re
from pathlib import PurePosixPath

from .common import posix, sha256_text, sorted_unique

PERMISSIVE = {"MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "ISC", "0BSD", "Unlicense", "CC0-1.0"}
WEAK = {"MPL-2.0", "LGPL-2.1", "LGPL-3.0"}
RESTRICTIVE = {"Commons-Clause", "BUSL-1.1", "Elastic-2.0", "SSPL-1.0", "NOASSERTION-NC"}
ALIASES = {
    "mit": "MIT", "mit license": "MIT", "apache-2.0": "Apache-2.0", "apache 2.0": "Apache-2.0",
    "apache license 2.0": "Apache-2.0", "apache-2": "Apache-2.0", "bsd-2-clause": "BSD-2-Clause",
    "bsd-3-clause": "BSD-3-Clause", "bsd": "BSD-3-Clause", "isc": "ISC", "mpl-2.0": "MPL-2.0",
    "gpl-2.0": "GPL-2.0", "gpl-3.0": "GPL-3.0", "gpl-2.0-only": "GPL-2.0", "gpl-3.0-only": "GPL-3.0",
    "lgpl-2.1": "LGPL-2.1", "lgpl-3.0": "LGPL-3.0", "agpl-3.0": "AGPL-3.0", "agpl-3.0-only": "AGPL-3.0",
    "unlicense": "Unlicense", "cc0-1.0": "CC0-1.0", "sspl-1.0": "SSPL-1.0", "busl-1.1": "BUSL-1.1",
    "elastic-2.0": "Elastic-2.0", "commons-clause": "Commons-Clause",
}


def normalize_license_value(value):
    v = (value or "").strip().strip('"\'')
    if not v:
        return ""
    low = v.lower()
    if low in ("noassertion", "unknown", "other", "none", "n/a"):
        return ""
    if low in ALIASES:
        return ALIASES[low]
    for k, mapped in ALIASES.items():
        if k in low and len(low) <= len(k) + 18:
            return mapped
    return normalize_license_text(v)


def normalize_license_text(text, rules=None):
    t = (text or "").lower()
    if not t.strip():
        return ""
    pats = (rules or {}).get("license_patterns") or []
    if not pats:
        pats = [
            {"id": "AGPL-3.0", "markers": ["gnu affero general public license"]},
            {"id": "Apache-2.0", "markers": ["apache license", "version 2.0"]},
            {"id": "MIT", "markers": ["mit license"]},
            {"id": "MIT", "markers": ["permission is hereby granted", "free of charge"]},
        ]
    for it in pats:
        marks = [m.lower() for m in it.get("markers", [])]
        if marks and all(m in t for m in marks):
            return it.get("id", "")
    nc = (rules or {}).get("license_nc_markers") or [
        "non-commercial", "noncommercial", "non commercial", "cc-by-nc", "非商业", "禁止商用"]
    if any(m.lower() in t for m in nc):
        return "NOASSERTION-NC"
    return ""


def zone_for(lic, use_context="commercial_closed"):
    if not lic or lic.upper() in ("NOASSERTION", "UNKNOWN"):
        return "UNKNOWN"
    if lic in RESTRICTIVE or lic.startswith("NOASSERTION-NC"):
        return "RED"
    if lic in PERMISSIVE:
        return "GREEN"
    if lic in WEAK:
        return "YELLOW"
    if lic in ("GPL-2.0", "GPL-3.0"):
        return "RED" if use_context == "commercial_closed" else "YELLOW"
    if lic.startswith("AGPL"):
        return "RED" if use_context in ("commercial_closed", "commercial_saas") else "YELLOW"
    return "UNKNOWN"


def _root_license_files(paths):
    out = []
    for p in paths:
        low = p.lower()
        if "/" not in p and re.match(r"^(licen[cs]e|copying)(\.|$)", low):
            out.append(p)
    return sorted(out, key=lambda x: (x.lower() != "license", x.lower()))


def _is_readme_root(path):
    low = path.lower()
    return "/" not in low and low.startswith("readme")


def _is_contributing(path):
    return bool(re.search(r"(^|/)contributing[^/]*$", path.lower()))


def _is_cla_file(path):
    base = PurePosixPath(path).name.lower()
    return bool(re.match(r"^(cla|icla|ccla)(\.|$)", base))


def _is_additional_license_file(path):
    low = path.lower()
    base = PurePosixPath(low).name
    if base.startswith("license") or base.startswith("licence") or base.startswith("copying"):
        return True
    return bool(re.search(r"(additional.*terms|commercial.*(license|terms)|licen[cs]e[-_.].*)", low))


def _package_license_sources(ctx):
    out = []
    for path in ctx.file_paths():
        low = path.lower()
        base = PurePosixPath(low).name
        text = ctx.read_path(path)
        if text is None:
            continue
        if base == "package.json" and "/" not in path:
            data = None
            try:
                data = json.loads(text)
            except Exception:
                data = None
            val = data.get("license") if isinstance(data, dict) else None
            if isinstance(val, dict):
                val = val.get("type") or val.get("name")
            if isinstance(val, str) and val.strip():
                line = ctx.find_line(path, '"license"', regex=False)
                out.append({"source": "package_metadata", "path": path, "line": line,
                            "raw": val.strip(), "normalized": normalize_license_value(val),
                            "ev": ctx.add_evidence(path, line)})
        elif base == "pyproject.toml" and "/" not in path:
            val = ""
            try:
                import tomllib
                d = tomllib.loads(text)
                proj = d.get("project") or {}
                lic = proj.get("license")
                if isinstance(lic, str):
                    val = lic
                elif isinstance(lic, dict):
                    val = lic.get("text") or lic.get("file") or ""
                if not val:
                    val = ((d.get("tool") or {}).get("poetry") or {}).get("license") or ""
            except Exception:
                m = re.search(r"(?im)^\s*license\s*=\s*[\"']([^\"']+)", text)
                val = m.group(1) if m else ""
            if isinstance(val, str) and val.strip():
                line = ctx.find_line(path, "license", regex=True)
                out.append({"source": "package_metadata", "path": path, "line": line,
                            "raw": val.strip(), "normalized": normalize_license_value(val),
                            "ev": ctx.add_evidence(path, line)})
        elif base == "setup.cfg" and "/" not in path:
            m = re.search(r"(?im)^\s*license\s*=\s*(.+)$", text)
            if m:
                line = ctx.find_line(path, m.group(0), regex=False)
                out.append({"source": "package_metadata", "path": path, "line": line,
                            "raw": m.group(1).strip(), "normalized": normalize_license_value(m.group(1)),
                            "ev": ctx.add_evidence(path, line)})
        elif base == "setup.py" and "/" not in path:
            m = re.search(r"license\s*=\s*[\"']([^\"']+)[\"']", text)
            if m:
                line = ctx.find_line(path, m.group(0), regex=False)
                out.append({"source": "package_metadata", "path": path, "line": line,
                            "raw": m.group(1).strip(), "normalized": normalize_license_value(m.group(1)),
                            "ev": ctx.add_evidence(path, line)})
    return out


def _readme_license_sources(ctx):
    out = []
    for path in ctx.file_paths():
        if not _is_readme_root(path):
            continue
        lines = ctx.lines(path)
        for i, line in enumerate(lines, 1):
            low = line.lower()
            if ("shields.io" in low or "badge" in low) and ("license" in low or "licence" in low):
                # extract a licence token from badge URL/text, e.g. License-MIT-green.svg
                m = re.search(r"(agpl-?3(?:\.0)?|gpl-?[23](?:\.0)?|lgpl-?[23](?:\.1|\.0)?|"
                              r"apache-?2(?:\.0)?|bsd-[23]-clause|mpl-?2(?:\.0)?|cc-by-nc[^)\"'\s]*|mit|isc)",
                              line, re.I)
                cand = normalize_license_value(m.group(1)) if m else ""
                if not cand and "by-nc" in low:
                    cand = "NOASSERTION-NC"
                if cand:
                    out.append({"source": "readme_badge", "path": path, "line": i,
                                "raw": line.strip()[:160], "normalized": cand,
                                "ev": ctx.add_evidence(path, i)})
                    break
        for i, line in enumerate(lines, 1):
            if re.match(r"^\s*#{1,6}\s*(license|licence|许可证|许可)\b", line, re.I):
                for j in range(i + 1, min(len(lines), i + 8) + 1):
                    cand = normalize_license_value(lines[j - 1])
                    if cand and len(lines[j - 1].strip()) <= 120:
                        out.append({"source": "readme_section", "path": path, "line": j,
                                    "raw": lines[j - 1].strip(), "normalized": cand,
                                    "ev": ctx.add_evidence(path, j)})
                        break
                break
    # dedupe by source+path+normalized
    seen = set()
    res = []
    for x in out:
        k = (x["source"], x["path"], x["normalized"])
        if k not in seen:
            seen.add(k)
            res.append(x)
    return res


def run(ctx):
    rules = ctx.rules
    paths = ctx.file_paths()
    findings_before = len(ctx.findings)
    gaps_before = len(ctx.gaps)
    use_context = ctx.manifest.get("use_context") or "commercial_closed"
    sources = []
    root = None
    roots = _root_license_files(paths)
    if roots:
        rp = roots[0]
        text = ctx.read_path(rp) or ""
        norm = normalize_license_text(text, rules)
        ev = ctx.add_evidence(rp, 1)
        root = {"path": rp, "normalized": norm, "sha256": sha256_text(text), "evidence": ev}
        sources.append({"source": "root_license", "path": rp, "line": 1,
                        "raw": (text.splitlines()[0] if text.splitlines() else "")[:160],
                        "normalized": norm, "ev": ev})
    sources.extend(_readme_license_sources(ctx))
    sources.extend(_package_license_sources(ctx))
    # GitHub API license field (evidence points at snapshot meta.json)
    meta = None
    try:
        meta = json.loads((ctx.snap / "meta.json").read_text(encoding="utf-8"))
    except Exception:
        meta = None
    if isinstance(meta, dict):
        spdx = ((meta.get("license") or {}).get("spdx_id") or "").strip()
        norm = normalize_license_value(spdx)
        if norm:
            ev = ctx.add_evidence("meta.json", 1, excerpt="license.spdx_id: " + spdx)
            sources.append({"source": "github_api_license", "path": "meta.json", "line": 1,
                            "raw": spdx, "normalized": norm, "ev": ev})
    # subdirectory LICENSE files
    for p in paths:
        if root and p == root["path"]:
            continue
        if "/" in p and re.search(r"(^|/)licen[cs]e(\.|$)", p.lower()):
            text = ctx.read_path(p) or ""
            norm = normalize_license_text(text, rules)
            if norm:
                ev = ctx.add_evidence(p, 1)
                sources.append({"source": "subdir_license", "path": p, "line": 1,
                                "raw": (text.splitlines()[0] if text.splitlines() else "")[:160],
                                "normalized": norm, "ev": ev})
    # conflicts
    by_norm = {}
    for s in sources:
        if s.get("normalized"):
            by_norm.setdefault(s["normalized"], []).append(s)
    conflicts = []
    if len(by_norm) > 1:
        conflict_sources = []
        for norm, items in sorted(by_norm.items()):
            conflict_sources.extend(items[:1])
        conflicts = [{"normalized": n, "sources": [{"source": x["source"], "path": x["path"], "line": x["line"]} for x in its]}
                     for n, its in sorted(by_norm.items())]
        ctx.add_finding("DD-LIC-002", "WARN", [x["ev"] for x in conflict_sources[:6]],
                        "许可证来源不一致（" + ", ".join(sorted(by_norm)) + "），需法务确认（非法律意见）",
                        "license", subtype="license_source_conflict")
    # DD-LIC-001 root license missing / unrecognised
    if root is None:
        if ctx.is_full:
            ctx.add_finding("DD-LIC-001", "INFO", [ctx.manifest_evidence("\"completeness\"")],
                            "完整快照未发现根 LICENSE 文件，许可证状态待人工确认", "license",
                            subtype="root_license_missing")
        else:
            ctx.add_gap("LICENSE_NOT_COLLECTED", "license", "快照不完整，无法判断根 LICENSE 是否存在")
    elif not root.get("normalized"):
        ctx.add_finding("DD-LIC-001", "INFO", [root["evidence"]],
                        "根 LICENSE 文本无法识别为已知许可，许可证状态待人工确认", "license",
                        subtype="root_license_unrecognized")
    # CLA / DCO signals
    cla_hits = []
    for p in paths:
        low = p.lower()
        if _is_cla_file(p):
            ev = ctx.add_evidence(p, 1)
            cla_hits.append({"kind": "cla", "path": p, "line": 1, "excerpt": ctx.excerpt(p, 1), "ev": ev})
        elif _is_contributing(p):
            for i, line in enumerate(ctx.lines(p), 1):
                ll = line.lower()
                kind = None
                if ("contributor license agreement" in ll or re.search(r"\bcla\b", ll) or "cla.md" in ll
                        or "cla link" in ll or "贡献者许可协议" in line):
                    kind = "cla"
                elif ("developer certificate of origin" in ll or re.search(r"\bdco\b", ll)
                      or "signed-off-by" in ll or "sign-off" in ll):
                    kind = "dco"
                if kind:
                    ev = ctx.add_evidence(p, i)
                    cla_hits.append({"kind": kind, "path": p, "line": i,
                                     "excerpt": ctx.excerpt(p, i), "ev": ev})
    # dedupe by kind+path (keep first)
    uniq = []
    seen = set()
    for h in cla_hits:
        k = (h["kind"], h["path"])
        if k not in seen:
            seen.add(k)
            uniq.append(h)
    if uniq:
        kinds = sorted({h["kind"].upper() for h in uniq})
        ctx.add_finding("DD-LIC-003", "INFO", [h["ev"] for h in uniq[:6]],
                        "检测到 " + "/".join(kinds) + " 信号，需法务确认（非法律意见）",
                        "license", subtype="cla_or_dco_signal")
    # Additional terms (strict always; conditional only for non-standard texts)
    standard = set(rules.get("standard_known_licenses") or [])
    strict = [(x["term"], re.compile(x["pattern"], re.I)) for x in (rules.get("additional_terms_strict") or [])]
    conditional = [(x["term"], re.compile(x["pattern"], re.I)) for x in (rules.get("additional_terms_conditional") or [])]
    additional = []
    seen_terms = set()
    for p in paths:
        if not _is_additional_license_file(p):
            continue
        text = ctx.read_path(p)
        if text is None:
            continue
        file_norm = normalize_license_text(text, rules)
        is_standard = file_norm in standard
        pats = list(strict) + ([] if is_standard else list(conditional))
        if not pats:
            continue
        for i, line in enumerate(text.splitlines(), 1):
            for term, rx in pats:
                m = rx.search(line)
                if not m:
                    continue
                k = (term, p)
                if k in seen_terms:
                    continue
                seen_terms.add(k)
                ev = ctx.add_evidence(p, i)
                additional.append({"term": term, "path": p, "line": i,
                                   "excerpt": ctx.excerpt(p, i), "standard_known_license": is_standard,
                                   "evidence_ref": ev["ref"]})
    if additional:
        terms = sorted_unique([a["term"] for a in additional])
        evs = []
        for a in additional[:6]:
            ev = next((e for e in ctx.evidence if e["ref"] == a["evidence_ref"]), None)
            if ev:
                evs.append({"path": ev["path"], "line": ev["line"], "ref": ev["ref"]})
        ctx.add_finding("DD-LIC-004", "WARN", evs,
                        "检测到附加条款/限制性许可关键词（" + ", ".join(terms) + "），需法务确认（非法律意见）",
                        "license", subtype="additional_terms")
    primary = root.get("normalized") if root else ""
    if not primary:
        for s in sources:
            if s.get("normalized"):
                primary = s["normalized"]
                break
    module = {
        "root_license": root,
        "sources": [{k: v for k, v in s.items() if k != "ev"} for s in sources],
        "conflicts": conflicts,
        "cla_dco_signals": [{k: v for k, v in h.items() if k != "ev"} for h in uniq],
        "additional_terms": additional,
        "use_context": use_context,
        "license_zone": {
            "use_context": use_context,
            "license_id": primary or "UNKNOWN",
            "zone": zone_for(primary, use_context),
            "basis": "derived from frozen license facts; not a legal opinion",
        },
        "cross_snapshot_variant_check": "not_assessed(single_snapshot_scope)",
    }
    facts = {
        "primary_license": primary or "UNKNOWN",
        "conflict_count": len(conflicts),
        "cla_dco_count": len(uniq),
        "additional_term_count": len(additional),
        "use_context": use_context,
        "license_zone": module["license_zone"]["zone"],
        "additional_terms": [a["term"] for a in additional],
    }
    return module, facts
