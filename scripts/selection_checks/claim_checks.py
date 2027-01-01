# -*- coding: utf-8 -*-
"""Dimension 2: deterministic heuristic claim -> source-evidence matching.

This is a low-cost lexical/fuzzy match. A low match is only an open item for
human review; it never asserts that a feature is absent or false.
"""
import os
import re
from pathlib import PurePosixPath

from .common import posix, sorted_unique

GENERIC_HEADINGS = {
    "features", "feature", "highlights", "overview", "why", "why us", "what", "what is it",
    "key features", "core features", "capabilities", "benefits", "introduction", "about",
    "usage", "examples", "example", "demo", "screenshots", "architecture", "how it works",
    "project structure", "requirements", "documentation", "roadmap", "changelog",
    "特性", "功能", "核心特性", "功能特性", "亮点", "简介", "概览", "为什么", "架构",
    "如何使用", "示例", "示例演示", "截图", "项目结构", "要求", "文档", "路线图",
}
EXCLUDED_HEADINGS_EXTRA = {
    "evaluation", "evaluations", "eval", "benchmark", "benchmarks", "results",
    "performance", "评测", "评估", "基准", "结果", "性能",
}
SOURCE_SYMBOL_PATTERNS = [
    re.compile(r"^\s*(?:async\s+)?def\s+([A-Za-z_][A-Za-z0-9_]*)\s*\("),
    re.compile(r"^\s*class\s+([A-Za-z_][A-Za-z0-9_]*)\b"),
    re.compile(r"^\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?function\s+([A-Za-z_][A-Za-z0-9_]*)\b"),
    re.compile(r"^\s*(?:export\s+)?(?:const|let|var|interface|type|enum)\s+([A-Za-z_][A-Za-z0-9_]*)\b"),
    re.compile(r"^\s*func\s+(?:\([^)]*\)\s*)?([A-Za-z_][A-Za-z0-9_]*)\b"),
    re.compile(r"^\s*(?:pub\s+)?fn\s+([A-Za-z_][A-Za-z0-9_]*)\b"),
    re.compile(r"^\s*(?:public|private|protected|static|final|abstract|\s)+[\w<>\[\], ?]+\s+([A-Za-z_][A-Za-z0-9_]*)\s*\("),
]
CONFIG_KEY_PATTERNS = [
    re.compile(r"^\s*[\"']?([A-Za-z_][A-Za-z0-9_.-]{1,60})[\"']?\s*[:=]"),
    re.compile(r"^\s*\[\[?([A-Za-z_][A-Za-z0-9_.-]{1,60})\]?\]?\s*$"),
]


def stem(tok):
    t = (tok or "").lower().replace("-", "_")
    if len(t) > 4 and t.endswith("ies"):
        t = t[:-3] + "y"
    elif len(t) > 4 and t.endswith("ing"):
        t = t[:-3]
    elif len(t) > 4 and t.endswith("ed"):
        t = t[:-2]
    elif len(t) > 3 and t.endswith("es") and not t.endswith("ses"):
        t = t[:-2]
    elif len(t) > 3 and t.endswith("s") and not t.endswith("ss"):
        t = t[:-1]
    return t


def split_identifier(name):
    """Split snake_case / camelCase / kebab-case identifiers into lowercase tokens."""
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", name or "")
    return [x.lower() for x in re.split(r"[^A-Za-z0-9]+", s) if x]


def _is_excluded(path, excluded_dirs):
    parts = [p.lower() for p in PurePosixPath(path).parts]
    for part in parts[:-1]:
        if part in excluded_dirs:
            return True
    return False


def _is_test_path(path):
    low = path.lower()
    parts = low.split("/")
    base = parts[-1]
    return any(p in ("test", "tests", "__tests__", "spec", "specs") for p in parts[:-1]) or \
        base.startswith("test_") or base.endswith("_test.py") or ".test." in base or ".spec." in base


def _is_config(path, rules):
    low = path.lower()
    base = PurePosixPath(low).name
    ext = os.path.splitext(base)[1]
    if ext in set(rules.get("config_extensions") or []):
        return not low.endswith(".md")
    if base in set(x.lower() for x in (rules.get("config_basenames") or [])):
        return True
    return bool(re.search(r"(^|/)(dockerfile|makefile|containerfile)($|\.)", low))


def _is_source(path, rules):
    ext = os.path.splitext(path.lower())[1]
    return ext in set(rules.get("source_extensions") or [])


def _claim_tokens(text, rules):
    aliases = rules.get("bilingual_aliases") or {}
    stop = set(x.lower() for x in (rules.get("claim_stopwords") or []))
    out = []
    used_aliases = []
    lower = (text or "").lower()
    for key in sorted(aliases.keys(), key=lambda x: (-len(x), x)):
        if key and key.lower() in lower:
            vals = aliases.get(key) or []
            added = False
            for v in vals:
                v = str(v).lower().strip()
                if v and v not in stop and v not in out:
                    out.append(v)
                    added = True
            if added:
                used_aliases.append(key)
    for m in re.finditer(r"[A-Za-z][A-Za-z0-9_]*(?:-[A-Za-z0-9_]+)*", text or ""):
        for part in split_identifier(m.group(0)):
            part = part.lower()
            if len(part) >= 2 and part not in stop and not part.isdigit() and part not in out:
                out.append(part)
    cap = int((rules.get("limits") or {}).get("max_claim_tokens", 24))
    return out[:cap], sorted_unique(used_aliases)


def extract_claims(ctx):
    rules = ctx.rules
    max_claims = int((rules.get("limits") or {}).get("max_claims", 40))
    readmes = []
    for p in ctx.file_paths():
        low = p.lower()
        if "/" not in low and low.startswith("readme") and low.endswith((".md", ".markdown", ".rst", ".txt")):
            readmes.append(p)
    readmes.sort(key=lambda p: (p.lower() != "readme.md", p.lower()))
    excludes = [x.lower() for x in (rules.get("claim_headings_exclude") or [])]
    verbs = [x.lower() for x in (rules.get("claim_feature_verbs") or [])]
    claims = []
    seen = set()

    def add_claim(text, path, line, kind):
        key = re.sub(r"\s+", " ", (text or "").strip().lower())
        if not key or key in seen or len(claims) >= max_claims:
            return
        # skip markdown images/badges/pure links
        if kind == "bullet" and (text.strip().startswith(("![", "[![", "<img", "[!["))):
            return
        seen.add(key)
        toks, aliases = _claim_tokens(text, rules)
        cid = "C-%03d" % (len(claims) + 1)
        claims.append({
            "claim_id": cid, "source_path": path, "line": line, "section": kind,
            "claim_text": re.sub(r"\s+", " ", text.strip())[:240],
            "tokens": toks, "aliases": aliases,
        })

    for rp in readmes:
        lines = ctx.lines(rp)
        section_active = False
        in_code = False
        for i, raw in enumerate(lines, 1):
            line = raw.rstrip("\n")
            if re.match(r"^\s*(```|~~~)", line):
                in_code = not in_code
                continue
            if in_code:
                continue
            hm = re.match(r"^\s*(#{1,3})\s+(.+?)\s*#*\s*$", line)
            if hm:
                level = len(hm.group(1))
                title = re.sub(r"[`*]+", "", hm.group(2)).strip("_ ")
                low = title.lower()
                is_excl = any(ex in low for ex in excludes) or low in EXCLUDED_HEADINGS_EXTRA
                if is_excl:
                    section_active = False
                else:
                    section_active = True
                    if level in (2, 3) and low not in GENERIC_HEADINGS:
                        add_claim(title, rp, i, "heading")
                continue
            bm = re.match(r"^\s*(?:[-*+]|\d+[.)])\s+(.+?)\s*$", line)
            if bm and section_active:
                txt = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", bm.group(1)).strip()
                low = txt.lower()
                if any(re.search(r"(?<![A-Za-z])" + re.escape(v) + r"(?![A-Za-z])", low) for v in verbs if v.isascii()) \
                        or any(v in low for v in verbs if not v.isascii()):
                    add_claim(txt, rp, i, "bullet")
    return readmes, claims


def build_vocab(ctx):
    rules = ctx.rules
    excluded = set(x.lower() for x in (rules.get("excluded_dirs") or []))
    max_bytes = int((rules.get("limits") or {}).get("max_source_file_bytes", 524288))
    max_files = int((rules.get("limits") or {}).get("max_source_files", 4000))
    vocab = {}
    weak = {}

    def put(store, tok, kind, path, line, excerpt=None):
        tok = (tok or "").lower().replace("-", "_")
        if len(tok) < 2 or tok.isdigit():
            return
        st = stem(tok)
        bucket = store.setdefault(st, [])
        if len(bucket) >= 3:
            return
        for e in bucket:
            if e["path"] == path and e["line"] == line:
                return
        bucket.append({"token": tok, "kind": kind, "path": path, "line": line,
                       "excerpt": excerpt})

    def add_ident(store, name, kind, path, line):
        for part in split_identifier(name):
            put(store, part, kind, path, line)
        # also keep the unsplit lower identifier (hyphen -> underscore)
        full = re.sub(r"[^A-Za-z0-9_]+", "_", name).strip("_").lower()
        if "_" in full:
            put(store, full, kind, path, line)

    scanned = 0
    for path in ctx.file_paths():
        low = path.lower()
        base = PurePosixPath(low).name
        if base.startswith("readme"):
            # README paths are not implementation evidence
            continue
        is_src = _is_source(path, rules)
        is_cfg = _is_config(path, rules)
        is_test = _is_test_path(path)
        if not (is_src or is_cfg or is_test):
            continue
        if _is_excluded(path, excluded):
            continue
        text = ctx.read_path(path)
        if text is None or len(text.encode("utf-8", "ignore")) > max_bytes:
            continue
        scanned += 1
        if scanned > max_files:
            break
        if is_test:
            # weak hints only: path tokens and test function names
            for comp in PurePosixPath(path).parts:
                add_ident(weak, os.path.splitext(comp)[0], "weak_test_path", path, 1)
            for i, line in enumerate(text.splitlines(), 1):
                for pat in SOURCE_SYMBOL_PATTERNS[:2]:
                    m = pat.search(line)
                    if m:
                        add_ident(weak, m.group(1), "weak_test_symbol", path, i)
            continue
        if is_src:
            for comp in PurePosixPath(path).parts:
                add_ident(vocab, os.path.splitext(comp)[0], "path", path, 1)
            for i, line in enumerate(text.splitlines(), 1):
                for pat in SOURCE_SYMBOL_PATTERNS:
                    m = pat.search(line)
                    if m:
                        add_ident(vocab, m.group(1), "symbol", path, i)
                        break
        if is_cfg:
            for comp in PurePosixPath(path).parts:
                add_ident(vocab, os.path.splitext(comp)[0], "path", path, 1)
            for i, line in enumerate(text.splitlines(), 1):
                for pat in CONFIG_KEY_PATTERNS:
                    m = pat.search(line)
                    if m:
                        add_ident(vocab, m.group(1), "config", path, i)
                        break
    # weak hints from dependency manifests (package names)
    for path in ctx.file_paths():
        low = path.lower()
        base = PurePosixPath(low).name
        if _is_excluded(path, excluded):
            continue
        if base in ("requirements.txt", "package.json", "pyproject.toml") or base.startswith("requirements"):
            text = ctx.read_path(path) or ""
            for nm in re.findall(r'(?m)^\s*["\']?([@A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+|[A-Za-z][A-Za-z0-9_.-]{1,50})\s*(?:==|>=|~=|<=|["\']?\s*[:=])', text):
                add_ident(weak, nm.split("/")[-1], "weak_dependency", path, 1)
    return vocab, weak


def run(ctx):
    rules = ctx.rules
    readmes, claims = extract_claims(ctx)
    vocab, weak = build_vocab(ctx)
    thresholds = rules.get("claim_thresholds") or {"supported": 0.6, "partial": 0.25, "min_supported_tokens": 1}
    sup = float(thresholds.get("supported", 0.6))
    part = float(thresholds.get("partial", 0.25))
    min_sup = int(thresholds.get("min_supported_tokens", 1))
    result_claims = []
    not_ev_count = 0
    for c in claims:
        tokens = c.get("tokens") or []
        matched = []
        matched_ev = []
        for tok in tokens:
            bucket = vocab.get(stem(tok)) or []
            if not bucket:
                continue
            matched.append(tok)
            for e in bucket[:2]:
                excerpt = e.get("excerpt")
                if excerpt is None:
                    if e["kind"] == "path":
                        excerpt = "path: " + e["path"]
                    elif e["kind"] == "config":
                        excerpt = ctx.excerpt(e["path"], e["line"])
                    else:
                        excerpt = ctx.excerpt(e["path"], e["line"])
                ev = ctx.add_evidence(e["path"], e["line"], excerpt=excerpt)
                matched_ev.append({"token": tok, "kind": e["kind"], "path": e["path"],
                                   "line": e["line"], "ref": ev["ref"]})
        weak_hits = []
        for tok in tokens:
            bucket = weak.get(stem(tok)) or []
            if bucket:
                e = bucket[0]
                uv = ctx.add_evidence(e["path"], e["line"],
                                      excerpt="weak hint: " + e["path"])
                weak_hits.append({"token": tok, "kind": e["kind"], "path": e["path"],
                                  "line": e["line"], "ref": uv["ref"]})
        if not tokens:
            score = 0.0
            status = "not_assessable"
            reason_code = "no_usable_tokens"
        else:
            score = round(min(1.0, len(matched) / float(len(tokens))), 4)
            if len(matched) >= 1 and score >= sup and len(matched) >= min_sup:
                status = "supported"
                reason_code = ""
            elif score >= part and len(matched) >= 1:
                status = "partial"
                reason_code = ""
            elif ctx.is_full:
                status = "not_evidenced"
                reason_code = "low_match"
            else:
                status = "not_assessable"
                reason_code = "incomplete_snapshot"
        claim = {
            "claim_id": c["claim_id"], "source_path": c["source_path"], "line": c["line"],
            "section": c["section"], "claim_text": c["claim_text"],
            "tokens": tokens, "aliases": c["aliases"], "match_score": score,
            "matched_evidence": matched_ev, "weak_hints": weak_hits,
            "status": status, "reason_code": reason_code,
        }
        result_claims.append(claim)
        if status == "not_evidenced":
            cev = ctx.add_evidence(c["source_path"], c["line"], excerpt=c["claim_text"])
            if not_ev_count < 20:
                ctx.add_finding(
                    "DD-CLAIM-001", "WARN", [cev],
                    "宣称存在但未找到明显实现路径，需人工确认：" + c["claim_text"],
                    "claims", subtype="low_match_claim", claim_id=c["claim_id"],
                    match_score=score, matched_tokens=matched,
                )
            not_ev_count += 1
        elif status == "not_assessable":
            ctx.add_gap("CLAIM_NOT_ASSESSABLE", "claims",
                        f"{c['claim_id']}: {reason_code}",
                        [ctx.add_evidence(c["source_path"], c["line"], excerpt=c["claim_text"])])
    status_counts = {}
    for c in result_claims:
        status_counts[c["status"]] = status_counts.get(c["status"], 0) + 1
    module = {
        "readme_files": readmes,
        "claims": result_claims,
        "status_counts": status_counts,
        "thresholds": {"supported": sup, "partial": part, "min_supported_tokens": min_sup},
        "matching_notes": "low-cost lexical heuristic on non-doc source names/symbols/config keys; doc/test/dependency tokens are weak hints only and never raise status",
    }
    return module
