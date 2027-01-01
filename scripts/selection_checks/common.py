# -*- coding: utf-8 -*-
"""Shared helpers for selection_scan and its stdlib-only check modules."""
import hashlib
import json
import os
import re
from pathlib import Path

SECRET_RE = re.compile(
    r"(gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|"
    r"AKIA[0-9A-Z]{16}|sk-[A-Za-z0-9_-]{20,}|xox[baprs]-[A-Za-z0-9-]{10,}|"
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----)"
)
DEFAULT_EXCERPT = 160


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_text(text: str) -> str:
    return sha256_bytes((text or "").encode("utf-8"))


def canonical_json(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def canonical_sha256(obj) -> str:
    return sha256_text(canonical_json(obj))


def redact(text: str) -> str:
    return SECRET_RE.sub("[REDACTED]", text or "")


def redact_obj(obj):
    """Recursively redact secret-like strings before they can reach any report artifact."""
    if isinstance(obj, str):
        return redact(obj)
    if isinstance(obj, list):
        return [redact_obj(x) for x in obj]
    if isinstance(obj, dict):
        return {k: redact_obj(v) for k, v in obj.items()}
    return obj


def clip_excerpt(text: str, limit: int = DEFAULT_EXCERPT) -> str:
    t = redact(" ".join((text or "").strip().split()))
    if len(t) > limit:
        t = t[: max(0, limit - 1)] + "…"
    return t


def load_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return default


def posix(path: str) -> str:
    p = (path or "").replace("\\", "/")
    while p.startswith("./"):
        p = p[2:]
    return p.lstrip("/")


def line_excerpt(text: str, line: int, limit: int = DEFAULT_EXCERPT) -> str:
    lines = (text or "").splitlines()
    if 1 <= line <= len(lines):
        return clip_excerpt(lines[line - 1], limit)
    return ""


class Context:
    """Frozen-snapshot context. All reads stay inside the snapshot directory."""

    def __init__(self, snapshot_dir, rules):
        self.snap = Path(snapshot_dir)
        self.rules = rules or {}
        self.limits = self.rules.get("limits") or {}
        self.excerpt_limit = int(self.limits.get("max_excerpt_chars", DEFAULT_EXCERPT))
        self.manifest_rel = "selection_snapshot/manifest.json"
        self.manifest_path = self.snap / self.manifest_rel
        self.manifest = load_json(self.manifest_path)
        self.manifest_ok = isinstance(self.manifest, dict)
        self.manifest = self.manifest if self.manifest_ok else {}
        self.completeness = self.manifest.get("completeness") if self.manifest_ok else "not_collected"
        if self.completeness not in ("full", "partial", "not_collected"):
            self.completeness = "not_collected"
        self.files = {}
        for item in self.manifest.get("files") or []:
            if isinstance(item, dict) and item.get("path"):
                self.files[posix(item["path"])] = item
        self.evidence = []
        self.findings = []
        self.gaps = []
        self._text_cache = {}
        self._manifest_text = ""
        try:
            self._manifest_text = self.manifest_path.read_text(encoding="utf-8")
        except Exception:
            self._manifest_text = ""

    @property
    def is_full(self):
        return self.completeness == "full"

    @property
    def is_partial(self):
        return self.completeness == "partial"

    def file_paths(self):
        return sorted(self.files)

    def read_path(self, rel):
        rel = posix(rel)
        if rel in self._text_cache:
            return self._text_cache[rel]
        text = None
        try:
            if rel == self.manifest_rel:
                text = self._manifest_text
            elif rel.startswith("selection_snapshot/"):
                p = (self.snap / rel).resolve()
                base = self.snap.resolve()
                if str(p).startswith(str(base)) and p.is_file() and p.stat().st_size <= 20 * 1024 * 1024:
                    text = p.read_text(encoding="utf-8", errors="replace")
            elif rel in self.files:
                p = (self.snap / "selection_snapshot" / "files" / rel).resolve()
                base = (self.snap / "selection_snapshot" / "files").resolve()
                if str(p).startswith(str(base)) and p.is_file() and p.stat().st_size <= 20 * 1024 * 1024:
                    text = p.read_text(encoding="utf-8", errors="replace")
        except Exception:
            text = None
        self._text_cache[rel] = text
        return text

    def lines(self, rel):
        text = self.read_path(rel)
        return text.splitlines() if text is not None else []

    def find_line(self, rel, needle, regex=False, start=1):
        try:
            pat = re.compile(needle) if regex else None
        except re.error:
            return 1
        for i, line in enumerate(self.lines(rel), 1):
            if i < start:
                continue
            if (pat.search(line) if pat else (needle in line)):
                return i
        return 1

    def manifest_line(self, needle):
        for i, line in enumerate(self._manifest_text.splitlines(), 1):
            if needle in line:
                return i
        return 1

    def excerpt(self, rel, line, excerpt=None):
        if excerpt is not None:
            return clip_excerpt(excerpt, self.excerpt_limit)
        text = self.read_path(rel)
        if text is not None:
            return line_excerpt(text, line, self.excerpt_limit)
        return ""

    def add_evidence(self, rel, line, excerpt=None):
        rel = posix(rel)
        try:
            line = int(line) if int(line) > 0 else 1
        except Exception:
            line = 1
        ref = "EV-%04d" % (len(self.evidence) + 1)
        rec = {
            "ref": ref,
            "path": rel,
            "line": line,
            "excerpt": self.excerpt(rel, line, excerpt),
        }
        self.evidence.append(rec)
        return {"path": rel, "line": line, "ref": ref, "excerpt": rec["excerpt"]}

    def manifest_evidence(self, needle="\"completeness\"", excerpt=None):
        return self.add_evidence(self.manifest_rel, self.manifest_line(needle), excerpt=excerpt)

    def add_finding(self, rule_id, severity, evidence, reason, dimension, subtype=None, **extra):
        sev = severity if severity in ("RED", "WARN", "INFO") else "INFO"
        if rule_id.startswith("DD-") and sev == "RED":
            sev = "WARN"  # v1.7 guard: new DD rules never auto-RED
        ev = []
        for e in evidence or []:
            if isinstance(e, dict) and e.get("ref"):
                ev.append({"path": e["path"], "line": int(e["line"]), "ref": e["ref"]})
        if not ev:
            ev = [self.manifest_evidence()]
        f = {
            "rule_id": rule_id,
            "severity": sev,
            "evidence": ev,
            "reason": redact(reason),
            "human_review_required": True,
            "dimension": dimension,
        }
        if subtype:
            f["subtype"] = subtype
        for k, v in extra.items():
            if v is not None:
                f[k] = v
        self.findings.append(f)
        return f

    def add_gap(self, code, dimension, reason, evidence=None):
        g = {"code": code, "dimension": dimension, "reason": reason}
        if evidence:
            g["evidence_refs"] = [e.get("ref") for e in evidence if isinstance(e, dict) and e.get("ref")]
        self.gaps.append(g)
        return g

    def api_meta(self, name):
        api = ((self.manifest.get("api") or {}).get(name) or {})
        return api if isinstance(api, dict) else {}


def sorted_unique(items):
    out = []
    seen = set()
    for x in items:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out
