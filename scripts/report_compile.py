# -*- coding: utf-8 -*-
"""report_compile.py — deterministic report card + detailed report + incremental versions (v1.8).

Usage:
  python -I scripts/report_compile.py <snapshot_dir> --reports-root <dir> [--new-round]
        [--lang zh[,en]] [--narrative-dir <dir>] [--review <json>] [--json]
  python -I scripts/report_compile.py --batch-root <snapshots_root> --reports-root <dir> [...]
  python -I scripts/report_compile.py --selftest
  python -I scripts/report_compile.py --rebuild-state <archive_dir>

Zero network, zero LLM, never executes target code. `selection.json` (v1.7) is the evidence
input; narrative prose is supplied externally as narrative.<lang>.json files or falls back
to deterministic summaries. Old report versions are immutable.
"""
import argparse
import ast
import copy
import datetime
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
from selection_checks.common import (  # noqa: E402
    canonical_json, canonical_sha256, clip_excerpt, posix, redact, redact_obj, sha256_text,
)

DEFAULT_RULES = ROOT / "rules" / "report_rules.json"
SCHEMA_VERSION = "report.v1"
STATE_SCHEMA = "report_state.v1"
NARRATIVE_SCHEMA = "report_narratives.v1"
FORBIDDEN_IMPORTS = {
    "urllib", "urllib2", "urllib3", "http", "https", "socket", "ssl", "ftplib",
    "requests", "httpx", "aiohttp", "websocket", "paramiko", "subprocess",
}
SECTION_IDS = [
    "S1_identity", "S2_report_card", "S3_supply_chain", "S4_reproduction",
    "S5_risks", "S6_related_toolchain", "S7_reusable_assets", "S8_profile_signoff",
    "S9_version_changes",
]
TITLES = {
    "S1_identity": ("项目身份、功能、用途与许可", "Project identity, function, purpose and license"),
    "S2_report_card": ("报告卡重点", "Report card highlights"),
    "S3_supply_chain": ("五维供应链证据与发现", "Five-dimension supply-chain evidence and findings"),
    "S4_reproduction": ("零代码复现指南", "Zero-code reproduction guide"),
    "S5_risks": ("已知缺陷与待验证风险", "Known negative evidence and risks pending verification"),
    "S6_related_toolchain": ("关联项目与工具箱", "Related projects and toolbox"),
    "S7_reusable_assets": ("可复用资产（候选，需人工确认）", "Reusable assets (candidates, human review required)"),
    "S8_profile_signoff": ("评估、画像标记与人工签核", "Evaluation, profile markers and human sign-off"),
    "S9_version_changes": ("版本基线与变更记录", "Version baseline and change log"),
}
PILOT_STATUSES = ("unverified_pending_user_pilot", "insufficient_documentation", "pilot_verified", "pilot_failed")
GLOSSARY = {
    "repo_id": "代码托管平台给仓库的唯一数字编号（不是仓库名）",
    "baseline / 基线": "本次报告实际审查的固定 tag/release/commit 与快照时点",
    "snapshot / 快照": "报告引用的冻结文件与 API 数据集合；分析不会回退到实时仓库",
    "license / 许可证": "项目对使用、修改、分发所附的条件；不是法律意见，需法务确认",
    "dependency / 依赖": "项目为了运行或构建而需要的外部软件包或服务",
    "evaluation / 评估": "项目自己提供的评测脚本、数据与结果；报告只检查其证据是否存在，不替项目运行",
    "API key": "访问外部服务所需的密钥；报告中只出现变量名，不会显示真实值",
    "GPU": "图形处理器，部分模型或推理任务需要",
    "claim / 宣称": "README 对功能或能力的文字描述；低匹配只代表待人工确认，不代表虚假",
    "pending": "尚未获得真实人工复核/签核；不是通过，也不是失败",
}


class ReportError(Exception):
    pass


def _now():
    return datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat()


def _today():
    return datetime.date.today().isoformat()


def _sha_file(path):
    p = Path(path)
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None


def _load_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return default


def _atomic_write(path, text):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp.%d" % os.getpid())
    tmp.write_text(text, encoding="utf-8")
    os.replace(str(tmp), str(p))


def _write_json(path, obj):
    _atomic_write(path, json.dumps(obj, ensure_ascii=False, indent=2) + "\n")


def load_rules(path=None):
    p = Path(path or DEFAULT_RULES)
    raw = p.read_bytes()
    rules = json.loads(raw.decode("utf-8"))
    return rules, hashlib.sha256(raw).hexdigest()


def _ver_tuple(v):
    try:
        parts = str(v).split(".")
        return tuple(int(x) for x in parts)
    except Exception:
        return (0, 0)


def _next_version(latest):
    if not latest:
        return "1.0"
    parts = str(latest).split(".")
    major = int(parts[0]) if parts and parts[0].isdigit() else 1
    minor = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 0
    return "%d.%d" % (major, minor + 1)


def _version_dir(archive, version):
    return archive / ("v" + version)


def _collect_refs(obj):
    refs = set()

    def walk(x):
        if isinstance(x, str):
            if re.fullmatch(r"(?:EV|REV)-\d{4}", x):
                refs.add(x)
        elif isinstance(x, dict):
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(obj)
    return sorted(refs)


class Evidence:
    """Merged evidence index: v1.7 EV-* + report-level REV-* additions."""

    def __init__(self, selection, snap):
        self.snap = Path(snap)
        self.items = copy.deepcopy(selection.get("evidence_index") or [])
        self.by_ref = {e["ref"]: e for e in self.items if isinstance(e, dict) and e.get("ref")}
        self.counter = len(self.items)

    def add(self, rel_path, line, excerpt=None):
        rel = posix(rel_path)
        line = int(line) if str(line).isdigit() and int(line) > 0 else 1
        if excerpt is None:
            try:
                p, base = _resolve_snapshot_rel(self.snap, rel)
                if p and str(p).startswith(str(base)) and p.is_file() and p.stat().st_size <= 10 * 1024 * 1024:
                    lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
                    excerpt = lines[line - 1] if 1 <= line <= len(lines) else ""
            except Exception:
                excerpt = ""
        ex = clip_excerpt(excerpt or "", 160)
        # reuse an existing identical evidence entry when possible
        for e in self.items:
            if e.get("path") == rel and e.get("line") == line and e.get("excerpt") == ex:
                return {"path": rel, "line": line, "ref": e["ref"]}
        self.counter += 1
        ref = "REV-%04d" % self.counter
        rec = {"ref": ref, "path": rel, "line": line, "excerpt": ex}
        self.items.append(rec)
        self.by_ref[ref] = rec
        return {"path": rel, "line": line, "ref": ref}

    def has(self, ref):
        return ref in self.by_ref


def _resolve_snapshot_rel(snap, rel):
    """Resolve a repo-relative frozen file, a snapshot-root file, or an API/manifest path."""
    snap = Path(snap).resolve()
    rel = posix(rel)
    candidates = [snap / rel, snap / "selection_snapshot" / "files" / rel]
    for p in candidates:
        try:
            rp = p.resolve()
            if str(rp).startswith(str(snap)) and rp.is_file():
                return rp, snap
        except Exception:
            continue
    return None, snap


def _read_lines(snap, rel):
    try:
        p, base = _resolve_snapshot_rel(snap, rel)
        if p and str(p).startswith(str(base)) and p.is_file() and p.stat().st_size <= 10 * 1024 * 1024:
            return p.read_text(encoding="utf-8", errors="replace").splitlines()
    except Exception:
        pass
    return []


def _text_files(data):
    return [posix(f["path"]) for f in (data["manifest"].get("files") or []) if isinstance(f, dict) and f.get("path")]


def _root_readmes(files):
    return sorted([p for p in files if "/" not in p.lower() and p.lower().startswith("readme")
                   and p.lower().endswith((".md", ".markdown", ".rst", ".txt"))],
                  key=lambda p: (p.lower() != "readme.md", p.lower()))


def _one_liner(snap, files):
    for rp in _root_readmes(files):
        lines = _read_lines(snap, rp)
        start = None
        for i, line in enumerate(lines):
            if re.match(r"^#\s+\S", line):
                start = i + 1
                break
        if start is None:
            start = 0
        para = []
        for line in lines[start:]:
            s = line.strip()
            if not s:
                if para:
                    break
                continue
            if s.startswith("#"):
                if para:
                    break
                continue
            if s.startswith(("[!", "![", "<img", "<p align", "[![")):
                continue
            t = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
            t = re.sub(r"[*_`>#]+", "", t).strip()
            if t:
                para.append(t)
            if len(" ".join(para)) > 180:
                break
        if para:
            return clip_excerpt(" ".join(para), 240), rp
    return "未从 README 提取到一句话描述（见来源文档）", (_root_readmes(files)[0] if _root_readmes(files) else None)


def _project_baseline(selection, manifest):
    src = manifest.get("source") or {}
    ref_type = src.get("ref_type") or "commit"
    if ref_type == "release":
        ref_type = "release"
    elif ref_type not in ("tag", "commit", "release"):
        ref_type = "commit"
    return {
        "ref_type": ref_type,
        "ref_name": src.get("ref_name") or (selection.get("head_sha") or "")[:12],
        "commit_sha": src.get("commit_sha") or selection.get("head_sha") or manifest.get("head_sha") or "",
        "snapshot_id": selection.get("snapshot_id") or manifest.get("snapshot_id") or manifest.get("snapshot_id"),
        "as_of": selection.get("as_of") or manifest.get("as_of"),
    }


def _load_inputs(snapshot_dir):
    snap = Path(snapshot_dir).resolve()
    sel = _load_json(snap / "selection.json")
    if not isinstance(sel, dict):
        raise ReportError("selection.json missing or unreadable in %s (run v1.7 selection_scan first)" % snap)
    if sel.get("schema_version") != "selection.v1":
        raise ReportError("unsupported selection schema: %r" % sel.get("schema_version"))
    if sel.get("snapshot_completeness") == "not_collected":
        raise ReportError("selection snapshot completeness=not_collected: cannot compile a report (fail-closed)")
    meta = _load_json(snap / "meta.json") or {}
    repo_id = meta.get("id")
    if repo_id is None or str(repo_id).strip() == "":
        raise ReportError("NOT_COLLECTED(repo_id_missing): meta.json has no numeric GitHub repo id")
    if not isinstance(repo_id, int) and not (isinstance(repo_id, str) and repo_id.isdigit()):
        raise ReportError("NOT_COLLECTED(repo_id_missing): repo_id must be a GitHub numeric id")
    manifest = _load_json(snap / "selection_snapshot" / "manifest.json") or {}
    data = {
        "snap": snap,
        "selection": sel,
        "manifest": manifest,
        "meta": meta,
        "scan": _load_json(snap / "scan.json") or {},
        "deps": _load_json(snap / "deps.json") or {},
        "cross": _load_json(snap / "cross.json") or {},
        "repo_id": str(repo_id),
        "full_name": meta.get("full_name") or sel.get("repo") or manifest.get("repo") or str(repo_id),
        "files": _text_files({"manifest": manifest}),
        "as_of": sel.get("as_of") or manifest.get("as_of") or _today(),
        "selection_sha256": _sha_file(snap / "selection.json"),
        "manifest_sha256": _sha_file(snap / "selection_snapshot" / "manifest.json"),
        "inputs_digest": {
            "selection_sha256": _sha_file(snap / "selection.json"),
            "scan_sha256": _sha_file(snap / "scan.json"),
            "deps_sha256": _sha_file(snap / "deps.json"),
            "cross_sha256": _sha_file(snap / "cross.json"),
            "snapshot_manifest_sha256": _sha_file(snap / "selection_snapshot" / "manifest.json"),
        },
    }
    return data


def _section_hash(facts):
    return canonical_sha256(facts)


def _commit_types(facts):
    return {"S1_identity": "基线与身份", "S2_report_card": "报告卡重点", "S3_supply_chain": "五维供应链证据",
            "S4_reproduction": "零代码复现指南", "S5_risks": "已知负面证据与待验证风险",
            "S6_related_toolchain": "关联项目与工具箱", "S7_reusable_assets": "可复用资产候选",
            "S8_profile_signoff": "画像标记与签核", "S9_version_changes": "版本差异与变化记录"}


# --------------------------------------------------------------------------- fact builders
def _findings(sel):
    return sel.get("findings") or []


def _finding_refs(f):
    return [e.get("ref") for e in (f.get("evidence") or []) if isinstance(e, dict) and e.get("ref")]


def _facts_s1(data, ev, baseline, aliases, rules):
    sel = data["selection"]
    lic = sel.get("modules", {}).get("license_evidence") or {}
    zone = lic.get("license_zone") or {}
    root = lic.get("root_license") or {}
    lic_refs = []
    if isinstance(root.get("evidence"), dict) and root["evidence"].get("ref"):
        lic_refs.append(root["evidence"]["ref"])
    for f in _findings(sel):
        if str(f.get("rule_id", "")).startswith("DD-LIC-"):
            lic_refs.extend(_finding_refs(f))
    lic_refs = sorted(set(lic_refs))
    onel, src = _one_liner(data["snap"], data["files"])
    certs = []
    pats = rules.get("self_reported_cert_patterns") or []
    seen = set()
    scan_files = _root_readmes(data["files"]) + [p for p in data["files"] if re.search(r"(?i)(security|compliance|trust|readme)", os.path.basename(p))]
    for rp in scan_files[:12]:
        for i, line in enumerate(_read_lines(data["snap"], rp), 1):
            for pat in pats:
                if pat.lower() in line.lower() and pat not in seen:
                    seen.add(pat)
                    eref = ev.add(rp, i, excerpt=line)
                    certs.append({"name": pat, "verification_status": "self_reported_unverified",
                                  "claim_excerpt": clip_excerpt(line, 160), "evidence_ref": eref["ref"]})
    facts = {
        "repo_id": data["repo_id"],
        "full_name": data["full_name"],
        "aliases": sorted(set(aliases)),
        "one_liner": onel,
        "one_liner_source": src,
        "license": {
            "license_id": zone.get("license_id") or "UNKNOWN",
            "zone": zone.get("zone") or "UNKNOWN",
            "use_context": zone.get("use_context") or "commercial_closed",
            "conflicts": len(lic.get("conflicts") or []),
            "additional_terms": [a.get("term") for a in (lic.get("additional_terms") or [])],
            "cla_dco_signals": len(lic.get("cla_dco_signals") or []),
            "evidence_refs": lic_refs,
            "note": "factual license evidence only; legal confirmation required; no legal conclusion",
        },
        "self_reported_certifications": certs,
        "project_baseline": baseline,
        "snapshot_completeness": sel.get("snapshot_completeness"),
    }
    return facts


def _module_digest(mod):
    return canonical_sha256(mod or {})


def _facts_s3(data, ev, baseline):
    sel = data["selection"]
    mods = sel.get("modules") or {}
    lic = mods.get("license_evidence") or {}
    claims = mods.get("claim_evidence") or {}
    evalp = mods.get("eval_evidence_presence") or {}
    ready = mods.get("readiness_signals") or {}
    fit = mods.get("fit_inputs") or {}
    findings = copy.deepcopy(_findings(sel))
    gaps = copy.deepcopy(sel.get("gaps") or [])
    # existing supply chain summaries (old evidence; no network)
    existing = {}
    if data["scan"]:
        s = data["scan"]
        existing["scan"] = {k: s.get(k) for k in (
            "repo", "head_sha", "as_of", "is_archived", "license_spdx_api", "license_readme_badge",
            "license_cross", "license_class", "commits_180d_nonbot", "top1_share", "authors_180d",
            "last_real_commit", "issues_sampled", "issues_open", "releases_n", "latest_release",
            "has_lockfile", "has_sbom", "has_vendor", "has_generated", "has_ci", "has_dockerfile",
            "signature_assets", "build_script_hits", "network_used",
        ) if k in s}
        existing["scan"]["evidence_ref"] = ev.add("scan.json", 1, excerpt="existing scan.json summary")["ref"]
    if data["deps"]:
        d = data["deps"]
        existing["deps"] = {
            "counts": d.get("counts"), "red_deps": d.get("red_deps") or [],
            "unknown_license_deps": d.get("unknown_license_deps") or [],
            "lockfiles": d.get("lockfiles") or [],
            "evidence_ref": ev.add("deps.json", 1, excerpt="existing deps.json summary")["ref"],
        }
    if data["cross"]:
        c = data["cross"]
        existing["cross"] = {
            "rows": [{"rule": x.get("rule"), "verdict": x.get("verdict")} for x in (c.get("cross") or [])],
            "evidence_ref": ev.add("cross.json", 1, excerpt="existing cross.json summary")["ref"],
        }
    eval_cards = {
        "assets": evalp.get("assets"), "results": evalp.get("results"),
        "reproduction_materials": evalp.get("reproduction_materials"),
        "failure_cases": evalp.get("failure_cases"),
        "explicit_negative_evidence": evalp.get("explicit_negative_evidence"),
        "reproducibility_gaps": evalp.get("reproducibility_gaps"),
        "absence_statement": evalp.get("absence_statement"),
        "scale_facts": evalp.get("scale_facts") or [],
    }
    lic_summary = {
        "root_license": lic.get("root_license"),
        "sources": [{k: s.get(k) for k in ("source", "path", "line", "normalized")} for s in (lic.get("sources") or [])],
        "conflicts": lic.get("conflicts") or [],
        "cla_dco_signals": lic.get("cla_dco_signals") or [],
        "additional_terms": [{k: a.get(k) for k in ("term", "path", "line", "excerpt")} for a in (lic.get("additional_terms") or [])],
        "use_context": (lic.get("license_zone") or {}).get("use_context"),
        "license_zone": lic.get("license_zone"),
        "cross_snapshot_variant_check": lic.get("cross_snapshot_variant_check"),
    }
    claims_summary = {
        "status_counts": claims.get("status_counts") or {},
        "thresholds": claims.get("thresholds"),
        "total": len(claims.get("claims") or []),
        "low_match_claim_ids": [c.get("claim_id") for c in (claims.get("claims") or []) if c.get("status") == "not_evidenced"],
    }
    readiness_summary = {
        "security_policy": ready.get("security_policy"),
        "codeowners": ready.get("codeowners"),
        "releases": ready.get("releases"),
        "issues": {
            "status": (ready.get("issues") or {}).get("status"),
            "scanned_count": (ready.get("issues") or {}).get("scanned_count"),
            "total_count": (ready.get("issues") or {}).get("total_count"),
            "truncated": (ready.get("issues") or {}).get("truncated"),
            "excluded_pull_requests": (ready.get("issues") or {}).get("excluded_pull_requests"),
            "buckets": {k: {"count": v.get("count"), "issue_numbers": v.get("issue_numbers")}
                        for k, v in ((ready.get("issues") or {}).get("buckets") or {}).items()},
        },
    }
    fit_summary = {
        "missing_inputs": fit.get("missing_inputs") or [],
        "fit_conclusion": fit.get("fit_conclusion"),
        "eval_evidence_presence_ref": fit.get("eval_evidence_presence_ref"),
        "note": fit.get("note"),
    }
    module_digests = {
        "license": _module_digest(mods.get("license_evidence")),
        "claims": _module_digest(mods.get("claim_evidence")),
        "evaluation": _module_digest(mods.get("eval_evidence_presence")),
        "readiness": _module_digest(mods.get("readiness_signals")),
        "fit": _module_digest(mods.get("fit_inputs")),
    }
    return {
        "project_baseline": baseline,
        "snapshot_completeness": sel.get("snapshot_completeness"),
        "dd_summary": sel.get("dd_summary"),
        "license_evidence": lic_summary,
        "claim_evidence": claims_summary,
        "eval_evidence_presence": eval_cards,
        "readiness_signals": readiness_summary,
        "fit_inputs": fit_summary,
        "existing_supply_chain": existing,
        "module_digests": module_digests,
        "findings": findings,
        "gaps": gaps,
    }


def _facts_s5(data, ev):
    sel = data["selection"]
    verified = []
    pending = []
    for f in _findings(sel):
        rule = str(f.get("rule_id", ""))
        item = {
            "source_rule": rule,
            "subtype": f.get("subtype"),
            "summary": f.get("reason"),
            "severity": f.get("severity"),
            "evidence_refs": _finding_refs(f),
            "status": "evidence_linked_signal_pending_human_review",
        }
        if rule == "DD-EVAL-002" or f.get("severity") == "RED":
            if rule == "DD-EVAL-002":
                item["status"] = "negative_evidence_recorded_needs_review"
                verified.append(item)
            else:
                pending.append(item)
        else:
            pending.append(item)
    for rd in (data["deps"].get("red_deps") or [])[:20]:
        evref = ev.add("deps.json", 1, excerpt="red zone dependency: %s@%s license=%s" % (
            rd.get("name"), rd.get("version"), rd.get("license")))
        verified.append({
            "source_rule": "existing_deps_red_zone", "subtype": rd.get("zone"),
            "summary": "dependency %s@%s is in red license zone (%s)" % (rd.get("name"), rd.get("version"), rd.get("license")),
            "severity": "RED", "evidence_refs": [evref["ref"]],
            "status": "existing_machine_signal_needs_review",
        })
    for g in (sel.get("gaps") or []):
        pending.append({
            "source_rule": None, "subtype": g.get("code"), "summary": g.get("reason"),
            "severity": "INFO", "evidence_refs": g.get("evidence_refs") or [],
            "status": "pending_verification_gap",
        })
    return {
        "verified_negative_evidence": verified,
        "pending_verification_risks": pending,
        "notes": [
            "verified_negative_evidence 仅指仓库内已有证据支持的负面信号/既有机械红区，不代替人工最终定性",
            "pending_verification_risks 是待补证/待人工确认项，不是已证实缺陷",
        ],
    }


def _readme_repro_sections(snap, files, terms):
    terms = [t.lower() for t in terms]
    out = []
    for rp in _root_readmes(files):
        lines = _read_lines(snap, rp)
        active = None
        heading = ""
        i = 0
        while i < len(lines):
            line = lines[i]
            hm = re.match(r"^\s*(#{1,6})\s+(.+?)\s*#*\s*$", line)
            if hm:
                level = len(hm.group(1))
                title = hm.group(2).strip()
                if any(t in title.lower() for t in terms):
                    active, heading = level, title
                elif active is not None and level <= active:
                    active, heading = None, ""
                i += 1
                continue
            if active is not None:
                out.append((rp, i + 1, line, heading))
            i += 1
    return out


def _scan_safety(cmd, patterns):
    flags = []
    for p in patterns:
        try:
            if re.search(p["pattern"], cmd):
                flags.append(p["flag"])
        except re.error:
            pass
    return sorted(set(flags))


def _facts_s4(data, ev, rules, baseline):
    sel = data["selection"]
    fit = sel.get("modules", {}).get("fit_inputs") or {}
    rcfg = rules.get("reproduction") or {}
    terms = rcfg.get("section_terms") or []
    patterns = rcfg.get("safety_patterns") or []
    max_steps = int(rcfg.get("max_steps", 25))
    max_cmd = int(rcfg.get("max_command_chars", 500))
    lines = _readme_repro_sections(data["snap"], data["files"], terms)
    steps = []
    cur_heading = None
    i = 0
    while i < len(lines):
        rp, ln, line, heading = lines[i]
        if re.match(r"^\s*(```|~~~)", line):
            fence = line.strip()[:3]
            start_line = ln + 1
            block = []
            i += 1
            while i < len(lines) and not re.match(r"^\s*" + re.escape(fence), lines[i][2].strip()):
                block.append(lines[i][2])
                i += 1
            cmds = [x.strip() for x in block if x.strip() and not x.strip().startswith("#")]
            # keep comment lines too? commands exclude comments; preserve non-empty commands only
            if cmds and len(steps) < max_steps:
                txt = "\n".join(cmds)
                txt = txt[:max_cmd]
                src_line = next((lines[k][1] for k in range(len(lines)) if lines[k][1] >= start_line and lines[k][2].strip()), ln)
                eref = ev.add(rp, start_line, excerpt=("code block under " + heading + ": " + " | ".join(cmds))[:160])
                flags = _scan_safety(txt, patterns)
                steps.append({
                    "step_id": "R%d" % (len(steps) + 1),
                    "kind": "documented",
                    "section": heading,
                    "action_plain": "按文档章节“%s”执行下列命令（零代码读者只需复制命令，逐行运行并查看检查点）" % heading,
                    "commands": [{"text": txt[:max_cmd], "source_path": rp, "source_line": start_line, "evidence_ref": eref["ref"]}],
                    "safety_flags": flags,
                    "safety_review_required": bool(flags),
                    "evidence_refs": [eref["ref"]],
                    "expected_result": "命令正常结束；如文档给出示例输出，则与来源章节“%s”描述一致" % heading,
                    "checkpoint": "确认终端没有报错，且出现了文档描述的产物/界面/示例结果；若没有，请不要继续下一步。",
                    "if_fails": "对照来源文档 %s 的“%s”章节检查前置条件；无法解释时停止并记录错误信息。" % (rp, heading),
                    "stop_conditions": ["出现安全标记（安全复核前停止）", "需要真实密钥/账号但尚未配置", "输出与来源文档明显不符"],
                })
            i += 1
            continue
        i += 1

    # inferred candidates only when no documented commands or no documented install command
    inferred = []
    has_install = any(re.search(r"(?i)\b(install|pip|npm|pnpm|yarn|conda|docker)\b", c["text"]) for s in steps for c in s["commands"])
    if not steps or not has_install:
        manifest_map = {os.path.basename(p): p for p in data["files"]}
        for item in (rcfg.get("inferred_commands") or []):
            basis = item.get("basis")
            if basis not in manifest_map:
                continue
            if any(item.get("command") == c.get("text") for s in steps + inferred for c in s["commands"]):
                continue
            src = manifest_map[basis]
            eref = ev.add(src, 1, excerpt="inferred command basis: " + src)
            flags = _scan_safety(item.get("command", ""), patterns)
            inferred.append({
                "step_id": "I%d" % (len(inferred) + 1),
                "kind": "inferred_unverified",
                "section": "inferred_from_manifest",
                "action_plain": "以下命令不是文档原文，仅由声明文件推导，供有经验的复核人参考；零代码读者请先请人确认。",
                "commands": [{"text": item.get("command", ""), "source_path": src, "source_line": 1,
                              "evidence_ref": eref["ref"], "basis": basis}],
                "safety_flags": flags,
                "safety_review_required": True,
                "evidence_refs": [eref["ref"]],
                "expected_result": "未验证；可能因环境、版本或依赖不同而失败",
                "checkpoint": "仅记录是否成功；不得据此声称已验证复现",
                "if_fails": "停止并把命令与错误交给复核人，不要继续尝试未经文档支持的操作。",
                "stop_conditions": ["任何安全标记", "任何需要真实账号/密钥/付费资源的步骤", "输出不明确"],
            })
    # prerequisites
    rt = copy.deepcopy(fit.get("runtime_requirements") or {})
    deps = fit.get("external_dependencies") or []
    ext = []
    secret_vars = []
    for d in deps:
        nm = d.get("name", "")
        if d.get("category") in ("credential_env_var", "http_endpoint", "container_base_image",
                                 "llm_provider_sdk", "cloud_sdk", "http_client",
                                 "browser_automation", "web_discovery_scraping", "search"):
            eref = (d.get("evidence") or {}).get("ref")
            ext.append({"name": nm, "category": d.get("category"), "evidence_ref": eref})
        if d.get("category") == "credential_env_var":
            secret_vars.append(nm)
    # optional time hint from README lines
    est_time = "not_assessed"
    for rp in _root_readmes(data["files"]):
        for i, line in enumerate(_read_lines(data["snap"], rp), 1):
            m = re.search(r"(?i)(?:takes?|within|about|约|需要|耗时)\s*(\d+(?:\.\d+)?)\s*(minutes?|mins?|hours?|seconds?|分钟|小时|秒)", line)
            if m:
                est_time = m.group(1) + " " + m.group(2) + " (source " + rp + ":" + str(i) + ")"
                break
        if est_time != "not_assessed":
            break
    prereq = {
        "runtime": rt,
        "external_services": ext,
        "secret_env_vars": sorted(set(secret_vars)),
        "estimated_time": est_time,
        "estimated_cost": "not_assessed",
        "disk": "not_assessed",
        "network": "见 runtime.network 信号；未声明时 not_assessed",
    }
    documented_gaps = []
    if not steps:
        documented_gaps.append("README/documentation has no install/run code block; only inferred candidates or none")
    if steps and not any(re.search(r"(?i)(verify|check|test|验证|检查)", s["checkpoint"] + " " + s["expected_result"]) for s in steps):
        pass
    facts = {
        "verification_status": "insufficient_documentation" if not steps else "unverified_pending_user_pilot",
        "verification_signoff": None,
        "prerequisites": prereq,
        "glossary": GLOSSARY,
        "documented_steps": steps,
        "inferred_unverified": inferred,
        "documentation_gaps": documented_gaps,
        "verification_claim_allowed": False,
        "notes": "未试点签核前显示：未验证，照做不保证同等效果；只有真实 pilot_verified 签核后才允许使用已验证/可复现同等效果措辞。",
    }
    return facts


def _s4_basis_hash(facts):
    x = copy.deepcopy(facts)
    x.pop("verification_status", None)
    x.pop("verification_signoff", None)
    x.pop("verification_claim_allowed", None)
    return canonical_sha256(x)


def _apply_pilot_signoff(facts, signoff):
    if not signoff:
        return facts
    x = copy.deepcopy(facts)
    x["verification_status"] = signoff.get("value", x["verification_status"])
    x["verification_signoff"] = {
        "reviewer": signoff.get("reviewer"), "reviewed_at": signoff.get("reviewed_at"),
        "review_notes": signoff.get("review_notes"), "bound_hash": signoff.get("bound_hash"),
        "review_id": signoff.get("review_id"),
    }
    x["verification_claim_allowed"] = (x["verification_status"] == "pilot_verified")
    return x


def _tool_category(name, rules):
    low = (name or "").lower()
    cats = rules.get("tool_categories") or {}
    for cat, pats in cats.items():
        for pat in pats:
            p = str(pat).lower()
            if p and (re.search(r"(?<![a-z0-9])" + re.escape(p) + r"(?![a-z0-9])", low) or (len(p) >= 5 and p in low)):
                return cat
    return "dependency"


def _facts_s6(data, ev, rules):
    sel = data["selection"]
    fit = sel.get("modules", {}).get("fit_inputs") or {}
    deps = fit.get("external_dependencies") or []
    related = []
    toolbox = []
    seen_rel = set()
    seen_tb = set()

    def add_tool(name, category, usage_status, role, ref, method):
        name = (name or "").strip()
        if not name or len(name) > 80:
            return
        key = (name.lower(), category, usage_status)
        if key in seen_tb:
            # merge evidence ref into existing
            for t in toolbox:
                if (t["name"].lower(), t["category"], t["usage_status"]) == key and ref and ref not in t["evidence_refs"]:
                    t["evidence_refs"].append(ref)
            return
        seen_tb.add(key)
        toolbox.append({"name": name, "category": category, "usage_status": usage_status,
                        "role": role, "evidence_refs": [ref] if ref else [], "detection_method": method})

    for d in deps:
        raw = d.get("name", "")
        cat = d.get("category", "dependency")
        eref = (d.get("evidence") or {}).get("ref") or ""
        if cat in ("credential_env_var", "http_endpoint"):
            label = raw
            rel_type = "model_or_api_provider" if cat in ("credential_env_var", "http_endpoint") else "reproduction_tool"
            key = (label.lower(), rel_type)
            if key not in seen_rel and len(related) < 60:
                seen_rel.add(key)
                related.append({"name": label, "identifier": None, "relationship": rel_type,
                                "required_for_reproduction": "unknown" if cat == "http_endpoint" else True,
                                "role": "declared external endpoint or credential variable (no network call made)",
                                "evidence_basis": "config_or_env", "evidence_refs": [eref] if eref else []})
            add_tool(label, _tool_category(label, rules), "required_for_reproduction",
                     "declared env/config input", eref, d.get("detection_method"))
            continue
        if cat == "container_base_image":
            label = raw.split(":", 1)[-1]
            key = (label.lower(), "base_library")
            if key not in seen_rel and len(related) < 60:
                seen_rel.add(key)
                related.append({"name": label, "identifier": None, "relationship": "base_library",
                                "required_for_reproduction": True, "role": "container base image",
                                "evidence_basis": "dependency_manifest", "evidence_refs": [eref] if eref else []})
            add_tool(label, "build", "required_for_reproduction", "container base image", eref, d.get("detection_method"))
            continue
        rel_type = "model_or_api_provider" if cat in ("llm_provider_sdk", "cloud_sdk") else (
            "reproduction_tool" if cat in ("browser_automation", "web_discovery_scraping", "search", "http_client", "media") else "required_dependency")
        key = (raw.lower(), rel_type)
        if key not in seen_rel and len(related) < 60:
            seen_rel.add(key)
            related.append({"name": raw, "identifier": None, "relationship": rel_type,
                            "required_for_reproduction": True, "role": cat,
                            "evidence_basis": "dependency_manifest", "evidence_refs": [eref] if eref else []})
        tcat = _tool_category(raw, rules)
        add_tool(raw, tcat, "observed_in_project", "declared dependency (%s)" % cat, eref, d.get("detection_method"))
    # README-documented tools (only specific names from tool_categories)
    cats = rules.get("tool_categories") or {}
    for rp in _root_readmes(data["files"]):
        for i, line in enumerate(_read_lines(data["snap"], rp), 1):
            low = line.lower()
            if line.startswith("#"):
                continue
            for cat, pats in cats.items():
                for pat in pats:
                    p = str(pat).lower()
                    if len(p) < 3:
                        continue
                    if re.search(r"(?<![a-z0-9])" + re.escape(p) + r"(?![a-z0-9])", low):
                        key = (p, cat, "observed_in_project")
                        if key not in seen_tb:
                            eref = ev.add(rp, i, excerpt=line)
                            add_tool(p, cat, "observed_in_project", "documented in README", eref["ref"], "readme_mention")
                            break
    # mark inferred reproduction tools as recommended_unverified where applicable
    for inf in (_facts_s4_cache.get("inferred_unverified") or []):
        for c in inf.get("commands", []):
            cmd = c.get("text", "")
            for cat, pats in cats.items():
                for pat in pats:
                    p = str(pat).lower()
                    if p and re.search(r"(?<![a-z0-9])" + re.escape(p) + r"(?![a-z0-9])", cmd.lower()):
                        add_tool(p, cat, "recommended_unverified", "inferred from manifest", c.get("evidence_ref"), "inferred_command")
    return {
        "related_projects": related,
        "toolbox": toolbox,
        "notes": "related projects/toolbox are evidence candidates only; no network lookup or runtime verification is performed",
    }


_facts_s4_cache = {}


def _facts_s7(data, ev, rules, baseline):
    sel = data["selection"]
    lic = sel.get("modules", {}).get("license_evidence") or {}
    zone = lic.get("license_zone") or {}
    license_id = zone.get("license_id") or "UNKNOWN"
    use_context = zone.get("use_context") or "commercial_closed"
    lzone = zone.get("zone") or "UNKNOWN"
    needs_review = bool(lic.get("conflicts") or lic.get("additional_terms") or license_id == "UNKNOWN" or lzone in ("RED", "UNKNOWN"))
    boundary_status = "needs_review" if needs_review else "inherit_license_evidence"
    boundary = {
        "license_basis": license_id, "use_context": use_context, "zone": lzone,
        "obligations_note": "复用前须按许可证与人工复核确认；不构成可直接商用结论",
        "status": boundary_status,
    }
    files = data["files"]
    patterns = rules.get("asset_patterns") or {}
    assets = []
    by_cat = {}
    missing = []
    asset_no = 0
    for cat, pats in patterns.items():
        cands = []
        for path in files:
            low = path.lower()
            if low.startswith("readme"):
                # README itself is not treated as a reusable asset
                continue
            for pat in pats:
                try:
                    if re.search(pat, path):
                        if path not in cands:
                            cands.append(path)
                        break
                except re.error:
                    continue
        cands = sorted(cands)[:4]
        by_cat[cat] = len(cands)
        if not cands:
            missing.append(cat)
            continue
        for path in cands:
            asset_no += 1
            eref = ev.add(path, 1, excerpt="candidate reusable asset: " + path)
            label = {
                "code_design": "代码设计候选", "scripts": "可复用脚本候选", "methodology": "方法论/流程文档候选",
                "architecture_mechanism": "架构与机制候选", "rules": "规则/政策候选",
                "verification_independent_review": "校验/独立审查机制候选",
                "isolation_anti_contamination": "隔离与防污染机制候选",
            }.get(cat, "可复用资产候选")
            assets.append({
                "asset_id": "RA-%03d" % asset_no,
                "category": cat,
                "title": path,
                "summary": "%s：%s（仅路径级候选，需人工确认其复用方式）" % (label, path),
                "evidence_refs": [eref["ref"]],
                "source_type": "observed",
                "reuse_boundary": copy.deepcopy(boundary),
                "review_status": "candidate",
                "reviewer": None,
                "reviewed_at": None,
                "notes": "候选资产，未达 human_verified；不得在报告卡或正文称为已验证可复用。",
            })
    return {
        "assets": assets,
        "by_category": by_cat,
        "no_asset_evidence": [{"category": c, "status": "no_asset_evidence"} for c in missing],
        "license_boundary_ref": "selection.json#/modules/license_evidence",
        "notes": "all assets are candidates until real human sign-off; no human_verified asset is auto-created",
    }


def _activity_auto(data, rules):
    act = rules.get("activity") or {"active_days": 180, "frozen_days": 365}
    scan = data.get("scan") or {}
    if not scan:
        return {"label": "unknown", "auto_label": "unknown", "basis": {"reason": "scan.json not present"},
                "manual_override": None, "evidence_refs": []}
    archived = bool(scan.get("is_archived"))
    last = scan.get("last_real_commit") or ""
    as_of = data.get("as_of") or ""
    days = None
    if last:
        try:
            d1 = datetime.date.fromisoformat(str(last)[:10])
            d0 = datetime.date.fromisoformat(str(as_of)[:10])
            days = (d0 - d1).days
        except Exception:
            days = None
    if archived:
        label = "frozen"
    elif days is None:
        label = "unknown"
    elif days <= int(act.get("active_days", 180)):
        label = "active"
    elif days <= int(act.get("frozen_days", 365)):
        label = "maintenance"
    else:
        label = "frozen"
    return {"label": label, "auto_label": label,
            "basis": {"is_archived": archived, "last_real_commit": last or None, "as_of": as_of, "days_since_last_real_commit": days},
            "manual_override": None, "evidence_refs": []}


def _pending_envelope():
    return {"value": None, "review_status": "pending", "reviewer": None, "reviewed_at": None,
            "review_notes": None, "evidence_refs": [], "bound_input_hash": None}


def _profile_pending(activity):
    return {
        "activity_fact": activity,
        "completion_marker": _pending_envelope(),
        "maturity_marker": dict(_pending_envelope(), axes={}),
        "unfinished_demo_flag": _pending_envelope(),
    }


def _apply_profile_signoff(profile, activity, signoff, profile_hash):
    if not signoff:
        return profile
    payload = signoff.get("payload") or {}
    p = copy.deepcopy(profile)
    base = {"review_status": "signed", "reviewer": signoff.get("reviewer"),
            "reviewed_at": signoff.get("reviewed_at"), "review_notes": signoff.get("review_notes"),
            "bound_input_hash": profile_hash}
    if payload.get("completion_marker") is not None:
        p["completion_marker"] = dict(base, value=payload["completion_marker"], evidence_refs=payload.get("completion_evidence_refs") or signoff.get("evidence_refs") or [])
    if payload.get("unfinished_demo_flag") is not None:
        p["unfinished_demo_flag"] = dict(base, value=payload["unfinished_demo_flag"], evidence_refs=payload.get("unfinished_demo_evidence_refs") or signoff.get("evidence_refs") or [])
    maturity = payload.get("maturity_marker")
    if isinstance(maturity, dict) and maturity.get("overall") is not None:
        p["maturity_marker"] = dict(base, value=maturity.get("overall"), axes=maturity.get("axes") or {},
                                    evidence_refs=maturity.get("evidence_refs") or signoff.get("evidence_refs") or [])
    ov = payload.get("activity_override")
    if isinstance(ov, dict) and ov.get("value"):
        a = copy.deepcopy(activity)
        a["manual_override"] = {"value": ov["value"], "reason": ov.get("reason", ""),
                                "reviewer": signoff.get("reviewer"), "reviewed_at": signoff.get("reviewed_at")}
        a["label"] = ov["value"]
        p["activity_fact"] = a
    return p


def _validate_review(review, profile_hash, s4_hash, rules):
    if not isinstance(review, dict):
        raise ReportError("review input must be a JSON object")
    kind = review.get("review_type") or review.get("kind")
    if kind not in ("profile", "pilot", "revision"):
        raise ReportError("review_type must be profile|pilot|revision")
    for k in ("reviewer", "reviewed_at"):
        if not isinstance(review.get(k), str) or not review.get(k).strip():
            raise ReportError("review requires non-empty %s" % k)
    if kind == "revision":
        if not isinstance(review.get("review_notes"), str):
            raise ReportError("revision review requires review_notes")
        return {"review_id": _review_id(review), "review_type": "revision",
                "reviewer": review["reviewer"], "reviewed_at": review["reviewed_at"],
                "review_notes": review.get("review_notes", ""), "bound_hash": None,
                "payload": review.get("payload") or {}, "evidence_refs": review.get("evidence_refs") or []}
    expected = profile_hash if kind == "profile" else s4_hash
    if review.get("bound_hash") != expected:
        raise ReportError("%s review bound_hash mismatch: expected %s (bound to current evidence/facts)" % (kind, expected))
    if kind == "profile":
        allowed = rules.get("allowed_markers") or {}
        payload = review.get("payload")
        if not isinstance(payload, dict):
            raise ReportError("profile review payload must be an object")
        if payload.get("completion_marker") not in (None, *allowed.get("completion_marker", [])):
            raise ReportError("invalid completion_marker")
        if payload.get("unfinished_demo_flag") not in (None, *allowed.get("unfinished_demo_flag", [])):
            raise ReportError("invalid unfinished_demo_flag")
        mm = payload.get("maturity_marker")
        if mm is not None:
            if not isinstance(mm, dict) or mm.get("overall") not in allowed.get("maturity_levels", []):
                raise ReportError("invalid maturity_marker overall (must use existing portfolio five-level labels)")
            axes = mm.get("axes") or {}
            for k, v in axes.items():
                if k not in (allowed.get("maturity_axes") or []) or v not in (None, *allowed.get("maturity_levels", [])):
                    raise ReportError("invalid maturity axis/value: %s" % k)
        ov = payload.get("activity_override")
        if ov is not None and (not isinstance(ov, dict) or ov.get("value") not in ("active", "maintenance", "frozen", "unknown")):
            raise ReportError("invalid activity_override")
        return {"review_id": _review_id(review), "review_type": "profile",
                "reviewer": review["reviewer"], "reviewed_at": review["reviewed_at"],
                "review_notes": review.get("review_notes", ""), "bound_hash": expected,
                "payload": payload, "evidence_refs": review.get("evidence_refs") or []}
    # pilot
    if review.get("value") not in ("pilot_verified", "pilot_failed"):
        raise ReportError("pilot review value must be pilot_verified or pilot_failed")
    return {"review_id": _review_id(review), "review_type": "pilot",
            "reviewer": review["reviewer"], "reviewed_at": review["reviewed_at"],
            "review_notes": review.get("review_notes", ""), "bound_hash": expected,
            "value": review["value"], "payload": {}, "evidence_refs": review.get("evidence_refs") or []}


def _review_id(review):
    x = {k: review.get(k) for k in ("review_type", "kind", "reviewer", "reviewed_at", "bound_hash", "value", "payload", "review_notes")}
    return canonical_sha256(x)[:16]


def _profile_hash(data, baseline, s1_hash, s3_hash, s5_hash, s6_hash, s7_hash):
    return canonical_sha256({
        "repo_id": data["repo_id"], "baseline": baseline, "selection_sha256": data["selection_sha256"],
        "s3": s3_hash, "s5": s5_hash, "s6": s6_hash, "s7": s7_hash,
    })


def _facts_s8(data, ev, baseline, profile_markers, signoffs, profile_hash, s4_hash):
    sel = data["selection"]
    evalp = sel.get("modules", {}).get("eval_evidence_presence") or {}
    return {
        "eval_evidence_presence_ref": "selection.json#/modules/eval_evidence_presence",
        "eval_evidence_summary": {
            "assets_state": (evalp.get("assets") or {}).get("state"),
            "negative_evidence_count": (evalp.get("explicit_negative_evidence") or {}).get("count"),
            "reproducibility_gaps": evalp.get("reproducibility_gaps") or [],
            "absence_statement": evalp.get("absence_statement"),
        },
        "profile_markers": profile_markers,
        "human_reviews": copy.deepcopy(signoffs),
        "signoff_targets": {
            "profile_evidence_hash": profile_hash,
            "reproduction_basis_hash": s4_hash,
            "note": "submit --review JSON with bound_hash equal to the relevant target for a new immutable report version",
        },
    }


def _finding_key(f):
    rule = f.get("rule_id", "")
    if rule == "DD-CLAIM-001":
        subj = str(f.get("claim_id") or "") + "|" + hashlib.sha256(str(f.get("reason", "")).encode("utf-8")).hexdigest()[:16]
    elif rule == "DD-EVAL-002":
        ni = f.get("negative_item") or {}
        subj = "|".join(str(x) for x in (ni.get("path"), ni.get("line"), ni.get("kind"), ni.get("metric") or ni.get("marker")))
    elif rule == "DD-PROD-002":
        subj = str(f.get("bucket") or f.get("subtype") or "")
    elif rule == "DD-EVAL-001":
        subj = str(f.get("reason_code") or f.get("subtype") or "eval")
    elif rule.startswith("DD-LIC-"):
        subj = str(f.get("subtype") or "") + "|" + ",".join(sorted(_finding_refs(f)))
    elif rule == "DD-PROD-001":
        subj = str(f.get("subtype") or "")
    elif rule == "DD-FIT-001":
        subj = str(f.get("subtype") or "")
    else:
        ev = (f.get("evidence") or [{}])[0]
        subj = "%s:%s:%s" % (ev.get("path"), ev.get("line"), f.get("reason", "")[:60])
    return rule + "::" + subj


def _diff_findings(prev_findings, cur_findings):
    pm = {_finding_key(f): f for f in (prev_findings or [])}
    cm = {_finding_key(f): f for f in (cur_findings or [])}
    added = [cm[k] for k in sorted(set(cm) - set(pm))]
    resolved = [pm[k] for k in sorted(set(pm) - set(cm))]
    persisting = [cm[k] for k in sorted(set(pm) & set(cm))]
    ### severity changes
    sev_changes = []
    for k in sorted(set(pm) & set(cm)):
        if pm[k].get("severity") != cm[k].get("severity"):
            sev_changes.append({"key": k, "from": pm[k].get("severity"), "to": cm[k].get("severity")})
    def slim(f):
        return {"key": _finding_key(f), "rule_id": f.get("rule_id"), "severity": f.get("severity"),
                "reason": f.get("reason"), "evidence_refs": _finding_refs(f)}
    return {
        "added": [slim(f) for f in added],
        "resolved": [slim(f) for f in resolved],
        "resolved_note": "上版存在、本版未再触发（可能已解决，也可能因证据或范围变化）",
        "persisting": [slim(f) for f in persisting],
        "severity_changed": sev_changes,
        "counts": {"added": len(added), "resolved": len(resolved), "persisting": len(persisting),
                   "severity_changed": len(sev_changes)},
    }


def _card_priority(f):
    rules_groups = _ACTIVE_RULES.get("card", {}).get("priority_groups", []) if _ACTIVE_RULES else []
    # priority group 0 = existing supply-chain RED; then configured groups; other rules last
    if f.get("severity") == "RED" and not str(f.get("rule_id", "")).startswith("DD-"):
        grp = 0
    else:
        grp = 99
        for i, ruleset in enumerate(rules_groups or [], start=1):
            if f.get("rule_id") in ruleset:
                grp = i
                break
    sev_rank = {"RED": 0, "WARN": 1, "INFO": 2}.get(f.get("severity"), 3)
    ev = (f.get("evidence") or [{}])[0]
    return (grp, sev_rank, str(f.get("rule_id", "")), str(ev.get("path", "")), int(ev.get("line", 0) or 0), str(f.get("reason", "")))


_ACTIVE_RULES = {}


def _build_card(data, baseline, sections, profile_markers, s4_facts, finding_diff, prev_version, report_version, prev_report):
    sel = data["selection"]
    rules = _ACTIVE_RULES
    ds = sel.get("dd_summary") or {}
    dims = ds.get("dimensions") or {}
    counts = {"RED": 0, "WARN": 0, "INFO": 0}
    for f in _findings(sel):
        counts[f.get("severity", "INFO")] = counts.get(f.get("severity", "INFO"), 0) + 1
    ordered = sorted(_findings(sel), key=_card_priority)
    maxn = int((rules.get("card") or {}).get("max_signals", 5))
    top = ordered[:maxn]
    signals = []
    for f in top:
        signals.append({
            "rule_id": f.get("rule_id"), "severity": f.get("severity"),
            "reason": f.get("reason"), "evidence_refs": _finding_refs(f),
            "anchor": "S3_supply_chain",
        })
    no_sig = (rules.get("card") or {}).get("no_signal_text", "未触发高优先级人工复核信号（不等于无风险）")
    change_block = None
    if prev_report is not None:
        change_block = {
            "prev_report_version": prev_version,
            "added": finding_diff["counts"]["added"],
            "resolved": finding_diff["counts"]["resolved"],
            "persisting": finding_diff["counts"]["persisting"],
            "summary": "较上版：新增 %d / 已不再触发 %d / 仍存在 %d" % (
                finding_diff["counts"]["added"], finding_diff["counts"]["resolved"], finding_diff["counts"]["persisting"]),
        }
    lic = (sections["S1_identity"]["facts"].get("license") or {})
    pm_summary = {}
    for k in ("completion_marker", "maturity_marker", "unfinished_demo_flag"):
        v = profile_markers.get(k) or {}
        pm_summary[k] = {"review_status": v.get("review_status"), "value": v.get("value")}
    af = profile_markers.get("activity_fact") or {}
    pm_summary["activity_fact"] = {"label": af.get("label"), "auto_label": af.get("auto_label")}
    return {
        "identity": {
            "repo_id": data["repo_id"], "full_name": data["full_name"],
            "one_liner": sections["S1_identity"]["facts"].get("one_liner"),
            "license_id": lic.get("license_id"), "license_zone": lic.get("zone"),
            "baseline": baseline, "report_version": report_version,
        },
        "version_change": change_block,
        "coverage": {
            "dimensions": {k: {"coverage": (v or {}).get("coverage"),
                               "finding_counts": (v or {}).get("finding_counts")}
                           for k, v in dims.items()},
            "finding_counts": counts, "gaps_count": len(sel.get("gaps") or []),
            "human_review_required": bool(ds.get("human_review_required")),
        },
        "priority_signals": signals,
        "signals_remaining": max(0, len(ordered) - len(top)),
        "no_priority_signals_text": no_sig if not signals else None,
        "reproduction_status": s4_facts.get("verification_status"),
        "reproduction_verified": s4_facts.get("verification_status") == "pilot_verified",
        "profile_markers": pm_summary,
        "no_overall_verdict": True,
    }


# --------------------------------------------------------------------------- narratives
def _fallback_text(sec, facts, lang):
    title = TITLES.get(sec, (sec, sec))[0 if lang == "zh" else 1]
    if lang == "zh":
        keys = "、".join(list(facts.keys())[:8])
        return "【%s】未提供外部叙述稿，以下为基于冻结证据的确定性摘要。结构化事实字段：%s。完整数据见本章结构化事实与 report.json；无证据的推断不在此生成。" % (title, keys)
    return "[%s] No external narrative was supplied; this is a deterministic summary from frozen evidence. Structured facts: %s. See the structured facts below and report.json; no unsupported inference is generated." % (title, ", ".join(list(facts.keys())[:8]))


def _load_narrative_inputs(dirs):
    """Return {lang: {"raw_sha":..., "writer": {...}, "sections": {...}, "errors":[...]}}."""
    out = {}
    for d in dirs or []:
        p = Path(d)
        if not p.exists():
            raise ReportError("narrative dir not found: %s" % p)
        for fp in sorted(p.glob("*.json")):
            m = re.search(r"narratives?\.([A-Za-z0-9_-]+)\.json$", fp.name)
            if not m:
                continue
            raw = fp.read_bytes()
            raw_sha = hashlib.sha256(raw).hexdigest()
            try:
                obj = json.loads(raw.decode("utf-8"))
            except Exception as e:
                lang0 = m.group(1)
                out[lang0] = {"raw_sha": raw_sha, "writer": {"id": "invalid-json", "version": "unversioned"},
                              "sections": {}, "errors": ["narrative file invalid JSON: " + type(e).__name__], "file": str(fp)}
                continue
            lang = str(obj.get("lang") or m.group(1))
            w = obj.get("writer")
            if not isinstance(w, dict) or not w.get("id"):
                w = {"id": "external", "version": str(obj.get("writer_version") or "unversioned")}
            else:
                w = {"id": str(w.get("id")), "version": str(w.get("version") or "unversioned")}
            secs = obj.get("sections") if isinstance(obj.get("sections"), dict) else {}
            out[lang] = {"raw_sha": raw_sha, "writer": w, "sections": secs, "errors": [], "file": str(fp)}
    return out


def _validate_narrative_block(block, ev):
    if not isinstance(block, dict):
        return None, ["block is not an object"]
    text = block.get("content") or block.get("text")
    refs = block.get("evidence_refs")
    errs = []
    if not isinstance(text, str) or not text.strip():
        errs.append("missing content")
    if not isinstance(refs, list) or not refs:
        errs.append("evidence_refs must be a non-empty list")
    else:
        bad = [r for r in refs if not isinstance(r, str) or not ev.has(r)]
        if bad:
            errs.append("unknown evidence_refs: " + ",".join(map(str, bad[:5])))
    if errs:
        return None, errs
    return {"text": text.strip()[:4000], "evidence_refs": sorted(set(refs))}, []


def _build_narratives_for_lang(lang, report_sections, ev, input_pack, prev_narr, template_version):
    """Return narrative file object and validation errors."""
    secs_out = {}
    errs = []
    writer = (input_pack or {}).get("writer") or {"id": "deterministic-fallback", "version": "1"}
    for sid in SECTION_IDS:
        facts = report_sections[sid]["facts"]
        fm = report_sections[sid]["meta"]
        fh = fm["facts_hash"]
        provided = ((input_pack or {}).get("sections") or {}).get(sid)
        pblock = None
        if provided is not None:
            pblock, perrs = _validate_narrative_block(provided, ev)
            if perrs:
                errs.append("%s: %s" % (sid, "; ".join(perrs)))
                pblock = None
        chosen = None
        prev_block = (prev_narr or {}).get("sections", {}).get(sid) if isinstance(prev_narr, dict) else None
        prev_ok = (isinstance(prev_block, dict) and prev_block.get("fact_hash") == fh and
                   isinstance(prev_block.get("text"), str))
        if pblock is not None:
            nw = writer
            # identical to previous valid block -> reused
            if prev_ok and prev_block.get("text") == pblock["text"] and sorted(prev_block.get("evidence_refs") or []) == pblock["evidence_refs"] and prev_block.get("writer") == nw:
                chosen = dict(prev_block, source="reused")
            else:
                chosen = {"text": pblock["text"], "evidence_refs": pblock["evidence_refs"], "writer": nw, "source": "provided"}
        elif prev_ok and provided is None:
            # reuse prior narrative (provided or fallback) only when fact hash unchanged
            oldw = prev_block.get("writer") or {"id": "deterministic-fallback", "version": "1"}
            key_old = canonical_sha256({"fact_hash": fh, "lang": lang, "template": template_version,
                                        "writer": oldw, "text": prev_block.get("text"), "refs": prev_block.get("evidence_refs") or []})
            if prev_block.get("narrative_hash") == key_old:
                chosen = {"text": prev_block["text"], "evidence_refs": sorted(prev_block.get("evidence_refs") or []),
                          "writer": oldw, "source": "reused"}
        if chosen is None:
            ftext = _fallback_text(sid, facts, lang)
            fw = {"id": "deterministic-fallback", "version": "1"}
            chosen = {"text": ftext, "evidence_refs": [], "writer": fw, "source": "fallback"}
        nh = canonical_sha256({"fact_hash": fh, "lang": lang, "template": template_version,
                               "writer": chosen["writer"], "text": chosen["text"],
                               "refs": chosen["evidence_refs"]})
        secs_out[sid] = {"text": chosen["text"], "evidence_refs": chosen["evidence_refs"],
                         "narrative_hash": nh, "fact_hash": fh, "writer": chosen["writer"],
                         "source": chosen["source"]}
    return {
        "schema_version": NARRATIVE_SCHEMA, "lang": lang, "narrative_template_version": template_version,
        "writer": writer, "input_sha256": (input_pack or {}).get("raw_sha"),
        "sections": secs_out, "validation_errors": errs,
    }, errs


# --------------------------------------------------------------------------- rendering
def _md_value(v):
    if isinstance(v, (dict, list)):
        return "```json\n" + json.dumps(v, ensure_ascii=False, indent=2) + "\n```"
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "true" if v else "false"
    return str(v)


def _facts_md(facts, level=3):
    out = []
    for k, v in facts.items():
        if isinstance(v, list) and v and all(not isinstance(x, (dict, list)) for x in v):
            out.append("- **%s**: %s" % (k, ", ".join(str(x) for x in v)))
        elif isinstance(v, (dict, list)):
            out.append("- **%s**:\n\n%s" % (k, _md_value(v)))
        else:
            out.append("- **%s**: %s" % (k, _md_value(v)))
    return "\n".join(out)


def _card_md(card, lang):
    zh = (lang == "zh")
    out = []
    ident = card.get("identity") or {}
    out.append("| 项目 | 内容 |" if zh else "| Item | Value |")
    out.append("|---|---|")
    out.append("| 项目 | %s (`repo_id=%s`) |" % (ident.get("full_name"), ident.get("repo_id")) if zh else "| Project | %s (`repo_id=%s`) |" % (ident.get("full_name"), ident.get("repo_id")))
    out.append("| 一句话用途 | %s |" % ident.get("one_liner") if zh else "| One-line purpose | %s |" % ident.get("one_liner"))
    out.append("| 许可证事实 | %s / zone=%s（非法律意见） |" % (ident.get("license_id"), ident.get("license_zone")) if zh else "| License facts | %s / zone=%s (not legal advice) |" % (ident.get("license_id"), ident.get("license_zone")))
    b = ident.get("baseline") or {}
    out.append("| 报告版本 / 基线 | %s / %s %s @ %s |" % (ident.get("report_version"), b.get("ref_type"), b.get("ref_name"), str(b.get("commit_sha", ""))[:12]) if zh else "| Report version / baseline | %s / %s %s @ %s |" % (ident.get("report_version"), b.get("ref_type"), b.get("ref_name"), str(b.get("commit_sha", ""))[:12]))
    vc = card.get("version_change")
    if vc:
        out.append("| 较上版 | %s |" % vc.get("summary") if zh else "| Since previous version | %s |" % vc.get("summary"))
    cov = card.get("coverage") or {}
    fc = cov.get("finding_counts") or {}
    out.append("| 证据覆盖 | 五维覆盖=%s；findings RED/WARN/INFO=%s/%s/%s；gaps=%s |" % (
        {k: v.get("coverage") for k, v in (cov.get("dimensions") or {}).items()}, fc.get("RED", 0), fc.get("WARN", 0), fc.get("INFO", 0), cov.get("gaps_count", 0)) if zh else "| Evidence coverage | dims=%s; findings RED/WARN/INFO=%s/%s/%s; gaps=%s |" % (
        {k: v.get("coverage") for k, v in (cov.get("dimensions") or {}).items()}, fc.get("RED", 0), fc.get("WARN", 0), fc.get("INFO", 0), cov.get("gaps_count", 0)))
    out.append("")
    out.append("### 高优先级人工复核信号（最多 5 条，不是风险评级）" if zh else "### High-priority human-review signals (max 5; not a risk score)")
    out.append("")
    sig = card.get("priority_signals") or []
    if not sig:
        out.append("- " + str(card.get("no_priority_signals_text") or "未触发高优先级人工复核信号（不等于无风险）"))
    else:
        for i, s in enumerate(sig, 1):
            out.append("%d. **%s** (%s) — %s  \n   - 证据: %s；锚点: #%s" % (
                i, s.get("rule_id"), s.get("severity"), s.get("reason"), ", ".join(s.get("evidence_refs") or []), s.get("anchor")))
        if card.get("signals_remaining"):
            out.append("- 另有 %d 条见 S3_supply_chain。" % card.get("signals_remaining") if zh else "- %d more in S3_supply_chain." % card.get("signals_remaining"))
    out.append("")
    pm = card.get("profile_markers") or {}
    out.append("**复现状态**: `%s`；**画像标记**: %s" % (card.get("reproduction_status"), json.dumps(pm, ensure_ascii=False)) if zh else "**Reproduction status**: `%s`; **Profile markers**: %s" % (card.get("reproduction_status"), json.dumps(pm, ensure_ascii=False)))
    return "\n".join(out)


def _s4_md(facts, lang):
    zh = (lang == "zh")
    out = []
    out.append("**复现验证状态**：`%s`" % facts.get("verification_status") if zh else "**Verification status**: `%s`" % facts.get("verification_status"))
    if facts.get("verification_status") != "pilot_verified":
        out.append("\n> " + ("未验证，照做不保证同等效果；只有真实 `pilot_verified` 人工签核后才允许使用“已验证/可复现同等效果”措辞。" if zh else "Unverified; following it does not guarantee equivalent results. Only a real `pilot_verified` human sign-off allows verified/equivalent wording."))
    else:
        out.append("\n> " + ("已有真实试点签核：`%s`（%s）。" % ((facts.get("verification_signoff") or {}).get("reviewer"), (facts.get("verification_signoff") or {}).get("reviewed_at")) if zh else "Real pilot sign-off recorded: `%s` (%s)." % ((facts.get("verification_signoff") or {}).get("reviewer"), (facts.get("verification_signoff") or {}).get("reviewed_at"))))
    out.append("\n### 前置条件" if zh else "\n### Prerequisites")
    out.append(_facts_md(facts.get("prerequisites") or {}))
    out.append("\n### 术语小词典" if zh else "\n### Glossary")
    for k, v in (facts.get("glossary") or {}).items():
        out.append("- **%s**：%s" % (k, v))
    out.append("\n### 文档步骤（documented）" if zh else "\n### Documented steps")
    steps = facts.get("documented_steps") or []
    if not steps:
        out.append("- 文档中未发现可引用的安装/运行命令代码块（`insufficient_documentation`）。" if zh else "- No install/run code block found in documentation (`insufficient_documentation`).")
    for s in steps:
        out.append("\n#### %s · %s" % (s.get("step_id"), s.get("action_plain")))
        out.append("- 章节: %s；安全标记: %s" % (s.get("section"), s.get("safety_flags") or "无"))
        for c in s.get("commands") or []:
            out.append("\n```bash\n%s\n```\n" % c.get("text"))
            out.append("- 来源: `%s:%s`；证据: %s" % (c.get("source_path"), c.get("source_line"), c.get("evidence_ref")))
        out.append("- 预期结果: %s" % s.get("expected_result"))
        out.append("- 检查点: %s" % s.get("checkpoint"))
        out.append("- 失败时: %s" % s.get("if_fails"))
        out.append("- 停止条件: %s" % "；".join(s.get("stop_conditions") or []))
    out.append("\n### 推导候选命令（inferred_unverified，非官方步骤）" if zh else "\n### Inferred candidate commands (inferred_unverified; not official)")
    inf = facts.get("inferred_unverified") or []
    if not inf:
        out.append("- 无。")
    for s in inf:
        out.append("\n#### %s · %s" % (s.get("step_id"), s.get("action_plain")))
        for c in s.get("commands") or []:
            out.append("\n```bash\n%s\n```\n- 推导依据: `%s`（%s）；证据: %s\n" % (c.get("text"), c.get("source_path"), c.get("basis"), c.get("evidence_ref")))
        out.append("- 预期结果: %s；停止条件: %s" % (s.get("expected_result"), "；".join(s.get("stop_conditions") or [])))
    out.append("\n### 文档缺口" if zh else "\n### Documentation gaps")
    for g in facts.get("documentation_gaps") or ["无"]:
        out.append("- " + str(g))
    return "\n".join(out)


def render_report_md(report, narrative, lang="zh"):
    zh = (lang == "zh")
    r = report
    b = r.get("project_baseline") or {}
    out = ["# " + (("项目尽调报告：" + r.get("repo", {}).get("full_name", "")) if zh else ("Project due-diligence report: " + r.get("repo", {}).get("full_name", ""))),
           "",
           "- report_version: **%s**%s" % (r.get("report_version"), ("（上一版 %s）" % r.get("prev_report_version")) if zh and r.get("prev_report_version") else ((" (previous %s)" % r.get("prev_report_version")) if r.get("prev_report_version") else "")),
           "- baseline: `%s %s @ %s`；snapshot_id: `%s`；as_of: `%s`" % (b.get("ref_type"), b.get("ref_name"), b.get("commit_sha"), b.get("snapshot_id"), b.get("as_of")),
           "- change_types: `%s`；schema: `%s`" % (", ".join(r.get("change_types") or []), r.get("report_schema_version")),
           "- " + ("本报告仅呈现证据与待人工确认项，不构成法律意见、生产就绪结论或适配性结论。" if zh else "This report presents evidence and human-review items only; it is not legal advice, a production-readiness verdict or a fit verdict."),
           ""]
    secs = r.get("sections") or {}
    narr_secs = (narrative or {}).get("sections") or {}
    for sid in SECTION_IDS:
        title = TITLES[sid][0 if zh else 1]
        out.append('<a id="%s"></a>' % sid)
        out.append("## %s %s" % (sid, title))
        out.append("")
        nb = narr_secs.get(sid) or {}
        txt = nb.get("text") or ""
        if txt:
            src = nb.get("source")
            if src == "fallback":
                out.append("> " + ("确定性摘要（未提供该章叙述稿）：" if zh else "Deterministic summary (no narrative supplied): ") + "\n" + txt)
            else:
                out.append(txt)
            out.append("")
        facts = (secs.get(sid) or {}).get("facts") or {}
        if sid == "S2_report_card":
            out.append(_card_md(facts, lang))
        elif sid == "S4_reproduction":
            out.append(_s4_md(facts, lang))
        else:
            out.append(_facts_md(facts))
        out.append("")
    out.append('<a id="A1_evidence_index"></a>')
    out.append("## 附录：证据索引与限制" if zh else "## Appendix: evidence index and limits")
    out.append("")
    for e in r.get("evidence_index") or []:
        out.append("- `%s` %s:%s — %s" % (e.get("ref"), e.get("path"), e.get("line"), e.get("excerpt")))
    out.append("")
    for l in r.get("limits") or []:
        out.append("- " + str(l))
    if (narrative or {}).get("validation_errors"):
        out.append("\n### Narrative validation errors")
        for er in narrative.get("validation_errors") or []:
            out.append("- " + er)
    return "\n".join(out) + "\n"


def render_diff_md(report, lang="zh"):
    s9 = ((report.get("sections") or {}).get("S9_version_changes") or {}).get("facts") or {}
    zh = (lang == "zh")
    out = ["# 版本差异 %s → %s" % (report.get("prev_report_version"), report.get("report_version")) if zh else "# Version diff %s -> %s" % (report.get("prev_report_version"), report.get("report_version")), ""]
    out.append("- change_types: `%s`；diff_scope: `%s`" % (", ".join(report.get("change_types") or []), s9.get("diff_scope")))
    out.append("- baseline: `%s` → `%s`" % (json.dumps(s9.get("previous_baseline"), ensure_ascii=False), json.dumps(s9.get("project_baseline"), ensure_ascii=False)))
    if s9.get("diff_scope") != "full":
        out.append("- " + ("上一版原始快照不可用：仅做摘要级对比，文件级变化未评估；不得解读为“无变化”。" if zh else "Previous raw snapshot unavailable: summary-only diff; file-level changes were not evaluated."))
    out.append("\n## 快照文件变化" if zh else "\n## Snapshot changes")
    out.append(_md_value(s9.get("snapshot_diff")))
    out.append("\n## 模块变化" if zh else "\n## Module changes")
    out.append(_facts_md(s9.get("module_changes") or {}))
    out.append("\n## Finding 变化" if zh else "\n## Finding changes")
    out.append(_facts_md(s9.get("finding_changes") or {}))
    out.append("\n## 章节复用/重算" if zh else "\n## Section reuse / recompute")
    out.append(_md_value(s9.get("section_reuse")))
    out.append("\n## 签核变化" if zh else "\n## Sign-off changes")
    out.append(_facts_md(s9.get("signoff_changes") or {}))
    return "\n".join(out) + "\n"


# --------------------------------------------------------------------------- archive / state
def _state_default(repo_id):
    return {"schema_version": STATE_SCHEMA, "repo_id": str(repo_id), "repo_ids": [str(repo_id)],
            "aliases": [], "latest": {}, "round_count": 0, "versions": {}}


def _load_state(archive):
    st = _load_json(Path(archive) / "state.json")
    if isinstance(st, dict) and st.get("schema_version") == STATE_SCHEMA:
        return st
    return None


def _find_or_create_archive(reports_root, data):
    reports_root = Path(reports_root)
    reports_root.mkdir(parents=True, exist_ok=True)
    repo_id = data["repo_id"]
    full = data["full_name"]
    direct = reports_root / repo_id
    if direct.exists():
        return direct
    # same full_name alias or linked mirror/fork already archived under another repo_id?
    for d in sorted(reports_root.iterdir()):
        if not d.is_dir():
            continue
        st = _load_state(d)
        if not st:
            continue
        aliases = set(st.get("aliases") or [])
        aliases.update(st.get("repo_ids") or [])
        upstream = None
        par = data["meta"].get("parent")
        if isinstance(par, dict):
            upstream = par.get("full_name")
        up2 = data["meta"].get("upstream_full_name")
        if full in aliases or (upstream and upstream in aliases) or (up2 and up2 in aliases) or (data["meta"].get("fork") and repo_id in aliases):
            return d
    return direct


def _update_alias_state(state, data, archive, rebuild=False):
    aliases = set(state.get("aliases") or [])
    aliases.add(data["full_name"])
    state["aliases"] = sorted(aliases)
    rids = set(state.get("repo_ids") or [state["repo_id"]])
    rids.add(data["repo_id"])
    state["repo_ids"] = sorted(rids)
    for lang, ver in (state.get("latest") or {}).items():
        pass
    return state


def _latest_report(archive, state):
    latest = state.get("latest") or {}
    if not latest:
        return None, None, None
    # latest[lang] may point to same version; choose max version pointer
    vers = sorted(set(latest.values()), key=_ver_tuple)
    if not vers:
        return None, None, None
    v = vers[-1]
    return v, _load_json(_version_dir(archive, v) / "report.json"), None


def _list_versions(archive):
    out = []
    for d in Path(archive).iterdir() if Path(archive).is_dir() else []:
        m = re.fullmatch(r"v(\d+\.\d+)", d.name)
        if m and (d / "report.json").exists():
            out.append(m.group(1))
    return sorted(out, key=_ver_tuple)


def _load_prev_narrative(archive, version, lang):
    p = _version_dir(archive, version) / ("narratives.%s.json" % lang)
    return _load_json(p)


def _snapshot_diff(data, state, prev_version):
    info = ((state.get("versions") or {}).get(prev_version) or {})
    prev_dir = info.get("snapshot_dir")
    prev_sha = info.get("manifest_sha256")
    prev_manifest_path = Path(prev_dir) / "selection_snapshot" / "manifest.json" if prev_dir else None
    full = bool(prev_dir and prev_manifest_path and prev_manifest_path.is_file()
                and _sha_file(prev_manifest_path) == prev_sha)
    cur_manifest = data["manifest"] or {}
    cur_files = {posix(f["path"]): f.get("sha256") for f in (cur_manifest.get("files") or []) if isinstance(f, dict) and f.get("path")}
    res = {"available": full, "files_added": [], "files_modified": [], "files_deleted": [], "releases_added": []}
    if full:
        pm = _load_json(prev_manifest_path) or {}
        prev_files = {posix(f["path"]): f.get("sha256") for f in (pm.get("files") or []) if isinstance(f, dict) and f.get("path")}
        res["files_added"] = sorted(set(cur_files) - set(prev_files))
        res["files_deleted"] = sorted(set(prev_files) - set(cur_files))
        res["files_modified"] = sorted(k for k in set(cur_files) & set(prev_files) if cur_files[k] != prev_files[k])
        prev_rel = _load_json(Path(prev_dir) / "selection_snapshot" / "api" / "releases_window.json") or []
        cur_rel = _load_json(data["snap"] / "selection_snapshot" / "api" / "releases_window.json") or []
        prev_tags = {r.get("tag_name") for r in prev_rel if isinstance(r, dict)}
        res["releases_added"] = [r.get("tag_name") for r in cur_rel if isinstance(r, dict) and r.get("tag_name") not in prev_tags]
        return "full", res
    return "summary_only", res


def _snapshot_info(data, snap):
    return {"snapshot_dir": str(Path(snap).resolve()), "manifest_sha256": data["manifest_sha256"]}


def _append_event(archive, obj):
    p = Path(archive) / "events.jsonl"
    obj = dict(obj)
    obj.setdefault("ts", _now())
    with p.open("a", encoding="utf-8") as f:
        f.write(json.dumps(obj, ensure_ascii=False) + "\n")


def _update_latest_file(archive, latest):
    _write_json(Path(archive) / "LATEST.json", latest)


def _write_narrative_and_md(version_dir, report, narrative, lang):
    _write_json(version_dir / ("narratives.%s.json" % lang), narrative)
    md = render_report_md(report, narrative, lang)
    fname = "REPORT.md" if lang == "zh" else ("REPORT.%s.md" % lang)
    _atomic_write(version_dir / fname, md)


def _render_filename(lang):
    return "REPORT.md" if lang == "zh" else ("REPORT.%s.md" % lang)


def _diff_previous(prev_report, cur_findings, cur_sections):
    prev_findings = (prev_report or {}).get("findings") or []
    fd = _diff_findings(prev_findings, cur_findings)
    prev_s3 = (((prev_report or {}).get("sections") or {}).get("S3_supply_chain") or {}).get("facts") or {}
    prev_dig = prev_s3.get("module_digests") or {}
    cur_dig = (cur_sections.get("S3_supply_chain") or {}).get("facts", {}).get("module_digests") or {}
    module_changes = {}
    for k in sorted(set(prev_dig) | set(cur_dig)):
        if prev_dig.get(k) != cur_dig.get(k):
            module_changes[k] = {"changed": True, "previous_digest": prev_dig.get(k), "current_digest": cur_dig.get(k)}
        else:
            module_changes[k] = {"changed": False}
    return fd, module_changes


# --------------------------------------------------------------------------- main compile
def compile_report(snapshot_dir, reports_root, new_round=False, langs=("zh",), narrative_dirs=(), review=None, rules_path=None):
    """Compile or update a report for one snapshot. Returns a dict summary."""
    rules, rules_sha = load_rules(rules_path)
    _ACTIVE_RULES.clear()
    _ACTIVE_RULES.update(rules)
    data = _load_inputs(snapshot_dir)
    archive = _find_or_create_archive(reports_root, data)
    archive.mkdir(parents=True, exist_ok=True)
    state = _load_state(archive)
    prev_version = None
    prev_report = None
    if state is None:
        state = _state_default(data["repo_id"])
    else:
        prev_version, prev_report, _ = _latest_report(archive, state)
        if prev_report is None and (state.get("latest") or {}):
            # fallback: highest version dir
            vs = _list_versions(archive)
            if vs:
                prev_version = vs[-1]
                prev_report = _load_json(_version_dir(archive, prev_version) / "report.json")
    state = _update_alias_state(state, data, archive)
    # narrative inputs
    nin = _load_narrative_inputs(narrative_dirs)
    req_langs = [x.strip() for x in (langs or ("zh",)) if x.strip()]
    if not req_langs:
        req_langs = ["zh"]
    for l in list(nin.keys()):
        if l not in req_langs:
            req_langs.append(l)  # supplied narratives are always included
    existing_langs = sorted((state.get("latest") or {}).keys())
    active_langs = list(dict.fromkeys(req_langs + existing_langs))
    baseline = _project_baseline(data["selection"], data["manifest"])
    inputs_digest = dict(data["inputs_digest"])
    inputs_digest["report_rules_sha256"] = rules_sha
    inputs_digest["report_rules_version"] = rules.get("version")
    evidence_key = canonical_sha256({
        "repo_id": data["repo_id"], "report_schema_version": rules.get("report_schema_version", SCHEMA_VERSION),
        "baseline": baseline, "inputs_digest": inputs_digest,
        "narrative_template_version": rules.get("narrative_template_version"),
    })
    # early same-version / language-add decision
    if prev_report and not new_round and not review and prev_report.get("evidence_key") == evidence_key:
        existing_versions = [f for f in os.listdir(_version_dir(archive, prev_version) / "narratives.zh.json" if False else archive)]
        # find languages available in previous version dir
        prev_dir = _version_dir(archive, prev_version)
        prev_langs = sorted(p.name.split(".")[1] for p in prev_dir.glob("narratives.*.json"))
        add_langs = [l for l in req_langs if l not in prev_langs]
        changed_existing = []
        for l in req_langs:
            if l not in prev_langs:
                continue
            cur_nin = nin.get(l)
            if cur_nin is not None:
                prev_n = _load_prev_narrative(archive, prev_version, l)
                if prev_n is None or (prev_n.get("input_sha256") != cur_nin.get("raw_sha")):
                    changed_existing.append(l)
        if not changed_existing:
            if add_langs:
                # add languages to the existing version without touching report.json / existing files
                report_for_lang = prev_report
                ev = Evidence(data["selection"], data["snap"])
                for ref, rec in (report_for_lang.get("evidence_index") or {}).items() if isinstance(report_for_lang.get("evidence_index"), dict) else []:
                    pass
                ev.items = copy.deepcopy(report_for_lang.get("evidence_index") or [])
                ev.by_ref = {e["ref"]: e for e in ev.items if isinstance(e, dict) and e.get("ref")}
                added = []
                for l in sorted(add_langs):
                    narr, errs = _build_narratives_for_lang(l, report_for_lang.get("sections") or {}, ev, nin.get(l), None,
                                                            rules.get("narrative_template_version", "report-template.v1"))
                    _write_narrative_and_md(prev_dir, report_for_lang, narr, l)
                    state.setdefault("latest", {})[l] = prev_version
                    state.setdefault("versions", {}).setdefault(prev_version, {})
                    _append_event(archive, {"action": "language_added", "report_version": prev_version, "lang": l,
                                            "narrative_errors": errs, "source_input_sha256": narr.get("input_sha256")})
                    added.append(l)
                _update_latest_file(archive, state["latest"])
                _write_json(archive / "state.json", state)
                return {"status": "language_added", "report_version": prev_version, "added_langs": added, "archive": str(archive)}
            return {"status": "unchanged", "report_version": prev_version, "archive": str(archive)}
        # existing language narrative changed -> fall through to new version (report_revision)

    # ----- build facts for new version
    tree = _version_tree(archive, state, prev_version)
    version = _next_version(prev_version) if prev_version else "1.0"
    ev = Evidence(data["selection"], data["snap"])
    sec_new = {}

    def add_fact(sec, facts, force=False):
        fh = _section_hash(facts)
        reused = False
        reused_from = None
        if prev_report and not force:
            pf = (((prev_report.get("sections") or {}).get(sec) or {}).get("meta") or {}).get("facts_hash")
            if pf == fh:
                facts = copy.deepcopy((prev_report["sections"][sec]).get("facts") or {})
                reused = True
                reused_from = prev_version
        sec_new[sec] = {"facts": facts, "meta": {
            "facts_hash": fh, "facts_reused": reused, "facts_reused_from": reused_from,
            "evidence_slice_hash": canonical_sha256({"refs": _collect_refs(facts), "facts_hash": fh}),
        }}

    add_fact("S1_identity", _facts_s1(data, ev, baseline, state.get("aliases") or [data["full_name"]], rules))
    add_fact("S3_supply_chain", _facts_s3(data, ev, baseline))
    add_fact("S5_risks", _facts_s5(data, ev))
    add_fact("S7_reusable_assets", _facts_s7(data, ev, rules, baseline))
    profile_hash = _profile_hash(data, baseline, sec_new["S1_identity"]["meta"]["facts_hash"],
                                 sec_new["S3_supply_chain"]["meta"]["facts_hash"],
                                 sec_new["S5_risks"]["meta"]["facts_hash"], "pending-s6", sec_new["S7_reusable_assets"]["meta"]["facts_hash"])
    # S4 base + s6/s7 hashes (S6 needs S4 inferred cache)
    s4_base = _facts_s4(data, ev, rules, baseline)
    _facts_s4_cache.clear(); _facts_s4_cache.update(s4_base)
    add_fact("S6_related_toolchain", _facts_s6(data, ev, rules))
    # recompute profile hash including S6
    profile_hash = _profile_hash(data, baseline, sec_new["S1_identity"]["meta"]["facts_hash"],
                                 sec_new["S3_supply_chain"]["meta"]["facts_hash"],
                                 sec_new["S5_risks"]["meta"]["facts_hash"], sec_new["S6_related_toolchain"]["meta"]["facts_hash"],
                                 sec_new["S7_reusable_assets"]["meta"]["facts_hash"])
    s4_basis = _s4_basis_hash(s4_base)
    # review validation
    new_signoff = None
    if review is not None:
        try:
            new_signoff = _validate_review(review, profile_hash, s4_basis, rules)
        except ReportError:
            raise
    # carry forward prior signoffs if bound hashes still valid
    carried = {"profile": None, "pilot": None}
    invalidated = []
    for so in (prev_report or {}).get("signoffs") or []:
        rt = so.get("review_type")
        if rt == "profile":
            if so.get("bound_hash") == profile_hash:
                carried["profile"] = so
            else:
                invalidated.append({"review_type": rt, "review_id": so.get("review_id"), "reason": "profile_evidence_hash_changed"})
        elif rt == "pilot":
            if so.get("bound_hash") == s4_basis:
                carried["pilot"] = so
            else:
                invalidated.append({"review_type": rt, "review_id": so.get("review_id"), "reason": "reproduction_basis_hash_changed"})
    active_signoffs = [x for x in (carried["profile"], carried["pilot"]) if x]
    if new_signoff and new_signoff.get("review_type") == "profile":
        carried["profile"] = new_signoff
        active_signoffs = [x for x in active_signoffs if x.get("review_type") != "profile"] + [new_signoff]
    elif new_signoff and new_signoff.get("review_type") == "pilot":
        carried["pilot"] = new_signoff
        active_signoffs = [x for x in active_signoffs if x.get("review_type") != "pilot"] + [new_signoff]
    elif new_signoff and new_signoff.get("review_type") == "revision":
        active_signoffs.append(new_signoff)
    # S4 final (apply pilot)
    s4_final = _apply_pilot_signoff(s4_base, carried["pilot"])
    add_fact("S4_reproduction", s4_final)
    # S8
    activity = _activity_auto(data, rules)
    if data["scan"]:
        src_line = 1
        for i, line in enumerate(_read_lines(data["snap"], "scan.json"), 1):
            if "last_real_commit" in line or "is_archived" in line:
                src_line = i
                break
        activity["evidence_refs"] = [ev.add("scan.json", src_line, excerpt="activity_fact basis from scan.json")["ref"]]
    profile = _profile_pending(activity)
    profile = _apply_profile_signoff(profile, activity, carried["profile"], profile_hash)
    s8_facts = _facts_s8(data, ev, baseline, profile, active_signoffs, profile_hash, s4_basis)
    add_fact("S8_profile_signoff", s8_facts)

    # S9 diff (needs S1-S8 section metas; S9 not included in self-reference)
    prev_sections = (prev_report or {}).get("sections") or {}
    cur_findings = copy.deepcopy(_findings(data["selection"]))
    finding_diff, module_changes = _diff_previous(prev_report, cur_findings, sec_new)
    diff_scope = "full" if prev_report else "not_applicable"
    snapshot_diff = {"available": False, "files_added": [], "files_modified": [], "files_deleted": [], "releases_added": []}
    if prev_report and prev_version:
        diff_scope, snapshot_diff = _snapshot_diff(data, state, prev_version)
    section_reuse = {}
    for sid in SECTION_IDS:
        if sid in sec_new:
            m = sec_new[sid]["meta"]
            section_reuse[sid] = {"facts_reused": m["facts_reused"], "facts_reused_from": m["facts_reused_from"]}
    signoff_changes = {
        "carried_forward": [x.get("review_id") for x in active_signoffs if x and x.get("review_id") in {y.get("review_id") for y in ((prev_report or {}).get("signoffs") or [])}],
        "new": [new_signoff.get("review_id")] if new_signoff else [],
        "invalidated": invalidated,
    }
    # change types
    ctypes = []
    prev_snapshot_dir_info = ((state.get("versions") or {}).get(prev_version) or {}) if prev_version else {}
    if not prev_report:
        ctypes.append("initial")
    else:
        if prev_report.get("evidence_key") != evidence_key:
            prev_inputs = prev_report.get("inputs_digest") or {}
            if (prev_inputs.get("report_rules_sha256") != rules_sha or
                    ((prev_report.get("rules") or {}).get("template_version") != rules.get("narrative_template_version"))):
                ctypes.append("methodology_change")
            if (prev_report.get("project_baseline") != baseline or
                    {k: v for k, v in prev_inputs.items() if not k.startswith("report_rules")} !=
                    {k: v for k, v in inputs_digest.items() if not k.startswith("report_rules")}):
                ctypes.append("evidence_update")
            if new_round and not ctypes:
                ctypes.append("no_material_change")
        else:
            if new_round and not review:
                ctypes.append("no_material_change")
        if review:
            if review.get("kind") == "revision" or review.get("review_type") == "revision":
                ctypes.append("report_revision")
            else:
                ctypes.append("human_signoff")
        # existing-language narrative change is a report_revision when no other trigger
        if not ctypes and (nin or []):
            # if we reached here with same evidence and no review/new_round, narrative changed -> revision
            ctypes.append("report_revision")
        if not ctypes:
            ctypes.append("report_revision")
        new_l = [l for l in active_langs if l not in {p.name.split(".")[1] for p in _version_dir(archive, prev_version).glob("narratives.*.json")}] if prev_version else []
        if new_l and "translation_added" not in ctypes:
            ctypes.append("translation_added")
    s9_facts = {
        "report_version": version,
        "prev_report_version": prev_version,
        "change_types": ctypes,
        "project_baseline": baseline,
        "previous_baseline": ((prev_report or {}).get("project_baseline") if prev_report else None),
        "diff_scope": diff_scope,
        "prior_raw_snapshot_available": diff_scope == "full",
        "snapshot_diff": snapshot_diff,
        "finding_changes": finding_diff,
        "module_changes": module_changes,
        "section_reuse": section_reuse,
        "signoff_changes": signoff_changes,
        "rules": {"report_rules_version": rules.get("version"), "report_rules_sha256": rules_sha,
                  "narrative_template_version": rules.get("narrative_template_version")},
        "narratives_provided_langs": sorted(nin.keys()),
    }
    add_fact("S9_version_changes", s9_facts, force=True)
    # S2 card
    card = _build_card(data, baseline, sec_new, profile, s4_final, finding_diff, prev_version, version, prev_report)
    add_fact("S2_report_card", card, force=True)
    # narratives
    narratives = {}
    all_narr_errors = {}
    prev_narrs = {l: _load_prev_narrative(archive, prev_version, l) for l in active_langs} if prev_version else {}
    for l in active_langs:
        narr, errs = _build_narratives_for_lang(l, sec_new, ev, nin.get(l), prev_narrs.get(l),
                                                rules.get("narrative_template_version", "report-template.v1"))
        narratives[l] = narr
        if errs:
            all_narr_errors[l] = errs
    # sections map ordered
    sections = {sid: sec_new[sid] for sid in SECTION_IDS}
    # limits
    limits = [
        "report_compiler is offline/deterministic: no network, no LLM, no target code execution",
        "report card is a human-review priority summary, not a risk score or verdict",
        "resolved findings mean 'not re-triggered in this version', not confirmed fixed",
        "activity_fact is an activity fact, not a risk rating; completion/maturity/unfinished-demo markers require real human sign-off",
        "unverified reproduction steps do not guarantee equivalent results; only pilot_verified sign-off allows verified wording",
        "candidate reusable assets are not human_verified and do not imply direct commercial reuse",
        "fit_inputs are discussion inputs only; fit_conclusion is always not_provided",
        "synthetic fixtures do not represent real-world accuracy; real-repo pilot remains pending until a user signs it",
    ]
    if any(all_narr_errors.values()):
        limits.append("some narrative blocks failed validation and fell back to deterministic summaries: " + json.dumps(all_narr_errors, ensure_ascii=False))
    if diff_scope == "summary_only":
        limits.append("previous raw snapshot unavailable: diff_scope=summary_only; file-level changes were not evaluated")
    if data["selection"].get("snapshot_completeness") != "full":
        limits.append("snapshot completeness is %s: absence conclusions are limited per v1.7 gate" % data["selection"].get("snapshot_completeness"))
    report = {
        "report_schema_version": rules.get("report_schema_version", SCHEMA_VERSION),
        "report_version": version,
        "change_types": ctypes,
        "evidence_key": evidence_key,
        "repo": {"repo_id": data["repo_id"], "full_name": data["full_name"], "aliases": sorted(set(state.get("aliases") or []))},
        "project_baseline": baseline,
        "prev_report_version": prev_version,
        "report_card": copy.deepcopy(card),
        "sections": sections,
        "profile_markers": profile,
        "signoffs": active_signoffs,
        "gaps": copy.deepcopy(data["selection"].get("gaps") or []),
        "limits": limits,
        "evidence_index": ev.items,
        "findings": cur_findings,
        "inputs_digest": inputs_digest,
        "rules": {"version": rules.get("version"), "sha256": rules_sha,
                  "template_version": rules.get("narrative_template_version")},
        "narrative_validation_errors": all_narr_errors,
        "generated_at": _now(),
    }
    report = redact_obj(report)
    report["deterministic_sha256"] = canonical_sha256({k: v for k, v in report.items() if k not in ("deterministic_sha256", "generated_at")})
    # write atomically to new immutable version dir
    dest = _version_dir(archive, version)
    if dest.exists():
        raise ReportError("version directory already exists (refuse to overwrite): %s" % dest)
    tmpdir = archive / (".tmp-v%s-%d" % (version, os.getpid()))
    if tmpdir.exists():
        shutil.rmtree(tmpdir)
    tmpdir.mkdir(parents=True)
    _write_json(tmpdir / "report.json", report)
    for l in active_langs:
        _write_json(tmpdir / ("narratives.%s.json" % l), narratives[l])
        _atomic_write(tmpdir / _render_filename(l), render_report_md(report, narratives[l], l))
    if prev_report is not None:
        _atomic_write(tmpdir / "DIFF.md", render_diff_md(report, "zh"))
    os.replace(str(tmpdir), str(dest))
    # update state and LATEST
    state.setdefault("latest", {})
    for l in active_langs:
        state["latest"][l] = version
    state["round_count"] = int(state.get("round_count") or 0) + 1
    state.setdefault("versions", {})[version] = dict(_snapshot_info(data, data["snap"]), **{
        "baseline": baseline, "evidence_key": evidence_key, "created_at": report["generated_at"],
        "change_types": ctypes, "langs": active_langs, "prev_report_version": prev_version,
    })
    _write_json(archive / "state.json", state)
    _update_latest_file(archive, state["latest"])
    _append_event(archive, {"action": "version_created", "report_version": version, "prev_report_version": prev_version,
                            "change_types": ctypes, "langs": active_langs, "evidence_key": evidence_key})
    return {"status": "created" if not prev_report else "updated", "report_version": version,
            "prev_report_version": prev_version, "change_types": ctypes, "langs": active_langs,
            "archive": str(archive), "section_reuse": section_reuse}


# avoid a stray helper reference; build version tree is unused placeholder removed below.
def _version_tree(archive, state, prev_version):
    return {}


def rebuild_state(archive_dir):
    archive = Path(archive_dir)
    vs = _list_versions(archive)
    if not vs:
        raise ReportError("no version directories found in %s" % archive)
    latest = {}
    versions = {}
    aliases = set()
    repo_ids = set()
    repo_id = None
    for v in vs:
        d = _version_dir(archive, v)
        rep = _load_json(d / "report.json") or {}
        if repo_id is None:
            repo_id = (rep.get("repo") or {}).get("repo_id")
        aliases.update((rep.get("repo") or {}).get("aliases") or [])
        if (rep.get("repo") or {}).get("repo_id"):
            repo_ids.add(str(rep["repo"].get("repo_id")))
        for p in d.glob("narratives.*.json"):
            lang = p.name.split(".")[1]
            latest[lang] = v
    old = _load_state(archive) or {}
    for v in vs:
        if (old.get("versions") or {}).get(v):
            versions[v] = old["versions"][v]
            continue
        rep = _load_json(_version_dir(archive, v) / "report.json") or {}
        versions[v] = {"baseline": rep.get("project_baseline"), "evidence_key": rep.get("evidence_key"),
                       "snapshot_dir": None, "manifest_sha256": None, "created_at": rep.get("generated_at"),
                       "change_types": rep.get("change_types"), "prev_report_version": rep.get("prev_report_version"),
                       "langs": sorted(l for l, vv in latest.items() if vv == v)}
    st = {"schema_version": STATE_SCHEMA, "repo_id": str(repo_id or old.get("repo_id") or archive.name),
          "repo_ids": sorted(repo_ids or {str(repo_id)}), "aliases": sorted(aliases), "latest": latest,
          "round_count": len(vs), "versions": versions}
    _write_json(archive / "state.json", st)
    _write_json(archive / "LATEST.json", latest)
    return st


# --------------------------------------------------------------------------- selftest
def _forbidden_imports_in_report_compiler():
    files = [Path(__file__)]
    bad = {}
    for f in files:
        try:
            tree = ast.parse(f.read_text(encoding="utf-8"))
            tops = set()
            for n in ast.walk(tree):
                if isinstance(n, ast.Import):
                    tops.update(a.name.split(".")[0] for a in n.names)
                elif isinstance(n, ast.ImportFrom) and n.module:
                    tops.add(n.module.split(".")[0])
            hit = sorted(tops & FORBIDDEN_IMPORTS)
            if hit:
                bad[f.name] = hit
        except Exception as e:
            bad[f.name] = ["AST_ERROR:" + type(e).__name__]
    return bad


def selftest():
    checks = []

    def ck(name, ok, detail=""):
        checks.append((name, bool(ok), detail))

    ck("offline/no-subprocess imports", not _forbidden_imports_in_report_compiler(), str(_forbidden_imports_in_report_compiler()))
    tmp = Path(tempfile.mkdtemp(prefix="report-selftest-"))
    try:
        from selection_scan import analyze_snapshot  # local stdlib-only analyzer, no network
        from selection_checks.synthetic import build_snapshot, clean_repo_files, clean_issues, clean_releases
        snap1 = tmp / "snap1"
        build_snapshot(snap1, clean_repo_files(), clean_issues(), clean_releases(),
                       meta={"id": 3001, "full_name": "fixture/report-demo", "license": {"spdx_id": "MIT"}})
        _write_json(snap1 / "selection.json", analyze_snapshot(snap1))
        reports = tmp / "reports"
        res1 = compile_report(snap1, reports, langs=("zh",))
        vdir = reports / "3001" / "v1.0"
        rep1 = _load_json(vdir / "report.json") or {}
        ck("initial version 1.0 files", res1.get("report_version") == "1.0" and
           all((vdir / f).exists() for f in ("report.json", "REPORT.md", "narratives.zh.json")))
        ck("nine sections and card", list((rep1.get("sections") or {}).keys()) == SECTION_IDS and
           rep1.get("report_card", {}).get("no_overall_verdict") is True)
        ck("fit_conclusion not_provided", ((rep1.get("sections") or {}).get("S3_supply_chain") or {}).get("facts", {})
           .get("fit_inputs", {}).get("fit_conclusion") == "not_provided")
        rep1_bytes = (vdir / "report.json").read_bytes()
        res_idem = compile_report(snap1, reports, langs=("zh",))
        ck("idempotent rerun", res_idem.get("status") == "unchanged" and res_idem.get("report_version") == "1.0")
        res_en = compile_report(snap1, reports, langs=("en",))
        ck("add language same version without modifying report.json", res_en.get("report_version") == "1.0" and
           res_en.get("status") == "language_added" and (vdir / "REPORT.en.md").exists() and
           (vdir / "report.json").read_bytes() == rep1_bytes)
        # new snapshot copy with changed evidence -> 1.1
        snap2 = tmp / "snap2"
        shutil.copytree(snap1, snap2)
        f2 = clean_repo_files()
        f2["README.md"] = f2["README.md"].replace("## Evaluation", "## Quantum Teleport\n\n- Quantum teleport engine\n\n## Evaluation")
        (snap2 / "selection_snapshot" / "files" / "README.md").write_text(f2["README.md"], encoding="utf-8")
        # update manifest file sha to reflect real change
        mf = _load_json(snap2 / "selection_snapshot" / "manifest.json")
        for it in mf.get("files", []):
            if it.get("path") == "README.md":
                it["sha256"] = _sha_file(snap2 / "selection_snapshot" / "files" / "README.md")
                it["bytes"] = (snap2 / "selection_snapshot" / "files" / "README.md").stat().st_size
        mf["head_sha"] = "c" * 40
        _write_json(snap2 / "selection_snapshot" / "manifest.json", mf)
        _write_json(snap2 / "selection.json", analyze_snapshot(snap2))
        res2 = compile_report(snap2, reports, langs=("zh", "en"))
        vdir2 = reports / "3001" / "v1.1"
        rep2 = _load_json(vdir2 / "report.json") or {}
        ck("incremental 1.1 with diff and old version intact", res2.get("report_version") == "1.1" and
           (vdir2 / "DIFF.md").exists() and (vdir / "report.json").read_bytes() == rep1_bytes and
           rep2.get("prev_report_version") == "1.0")
        ck("unchanged sections reused", ((rep2.get("sections") or {}).get("S1_identity") or {}).get("meta", {}).get("facts_reused") is True)
        res_nr = compile_report(snap2, reports, langs=("zh",), new_round=True)
        ck("new-round no change -> next minor", res_nr.get("report_version") == "1.2" and
           "no_material_change" in (res_nr.get("change_types") or []))
        # review signoff validation (profile + pilot) with real bound hashes
        tgt = ((rep2.get("sections") or {}).get("S8_profile_signoff") or {}).get("facts", {}).get("signoff_targets", {})
        prof_review = {"review_type": "profile", "reviewer": "fixture-reviewer", "reviewed_at": "2027-01-01T00:00:00Z",
                       "review_notes": "synthetic fixture only", "bound_hash": tgt.get("profile_evidence_hash"),
                       "payload": {"completion_marker": "partial", "unfinished_demo_flag": "no",
                                   "maturity_marker": {"overall": "中规中矩",
                                                       "axes": {"authenticity_reliability": "中规中矩"}}}}
        try:
            compile_report(snap2, reports, langs=("zh",), review={**prof_review, "bound_hash": "bad"})
            bad_reject = False
        except ReportError:
            bad_reject = True
        ck("stale/mismatched bound_hash rejected", bad_reject)
        res_rev = compile_report(snap2, reports, langs=("zh", "en"), review=prof_review)
        rep_rev = _load_json(reports / "3001" / ("v" + res_rev["report_version"]) / "report.json") or {}
        ck("profile signoff creates new version and signs markers",
           res_rev["report_version"] == "1.3" and
           ((rep_rev.get("profile_markers") or {}).get("completion_marker") or {}).get("review_status") == "signed" and
           ((rep_rev.get("profile_markers") or {}).get("completion_marker") or {}).get("value") == "partial")
        # rebuild state
        st = rebuild_state(reports / "3001")
        ck("state rebuildable", st.get("latest", {}).get("zh") == "1.3")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        _facts_s4_cache.clear()
        _ACTIVE_RULES.clear()
    passed = sum(1 for _, ok, _ in checks if ok)
    for name, ok, detail in checks:
        print("[%s] %s%s" % ("PASS" if ok else "FAIL", name, (" | " + detail) if detail and not ok else ""))
    print("SELFTEST: %s (%d/%d)" % ("PASS" if passed == len(checks) else "FAIL", passed, len(checks)))
    return 0 if passed == len(checks) else 1


# --------------------------------------------------------------------------- CLI
def _parse_langs(s):
    out = []
    for x in str(s or "zh").split(","):
        x = x.strip()
        if x and x not in out:
            out.append(x)
    return out or ["zh"]


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="Compile report card + detailed report + incremental report versions (offline).")
    ap.add_argument("snapshots", nargs="*", help="snapshot directory/directories (with selection.json)")
    ap.add_argument("--batch-root", help="directory whose child snapshot dirs each contain meta.json/selection.json")
    ap.add_argument("--reports-root", required=False, help="root directory for per-repo report archives")
    ap.add_argument("--new-round", action="store_true", help="explicitly start a new review round; forces next minor version")
    ap.add_argument("--lang", default="zh", help="comma-separated languages, default zh")
    ap.add_argument("--narrative-dir", action="append", default=[], help="directory with narrative.<lang>.json files")
    ap.add_argument("--review", help="JSON file with human sign-off/revision input")
    ap.add_argument("--rules", default=str(DEFAULT_RULES))
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--rebuild-state", help="rebuild state.json/LATEST.json for an archive directory")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    if args.rebuild_state:
        try:
            st = rebuild_state(args.rebuild_state)
            print("REPORT_STATE_REBUILT: " + json.dumps(st.get("latest"), ensure_ascii=False))
            return 0
        except Exception as e:
            print("REPORT_ERROR: " + str(e))
            return 2
    if not args.reports_root:
        ap.error("--reports-root is required")
    snaps = list(args.snapshots or [])
    if args.batch_root:
        br = Path(args.batch_root)
        if not br.is_dir():
            print("REPORT_ERROR: batch-root not found: %s" % br)
            return 2
        snaps.extend(str(d) for d in sorted(br.iterdir()) if d.is_dir() and (d / "selection.json").exists())
    if not snaps:
        print("REPORT_ERROR: no snapshot dirs provided")
        return 2
    review = None
    if args.review:
        try:
            review = _load_json(args.review)
            if review is None:
                raise ReportError("review file unreadable: %s" % args.review)
        except ReportError as e:
            print("REPORT_ERROR: " + str(e))
            return 2
    langs = _parse_langs(args.lang)
    results = []
    rc = 0
    for s in snaps:
        try:
            res = compile_report(s, args.reports_root, new_round=args.new_round, langs=langs,
                                 narrative_dirs=args.narrative_dir, review=review, rules_path=args.rules)
            results.append(res)
        except ReportError as e:
            print("REPORT_ERROR: %s: %s" % (s, e))
            rc = 2
            results.append({"status": "error", "snapshot": s, "error": str(e)})
        except Exception as e:
            print("REPORT_ERROR: %s: %s: %s" % (s, type(e).__name__, e))
            rc = 1
            results.append({"status": "error", "snapshot": s, "error": "%s: %s" % (type(e).__name__, e)})
    if args.json:
        print(json.dumps(results if len(results) != 1 else results[0], ensure_ascii=False, indent=2))
    else:
        for r in results:
            if r.get("status") == "error":
                print("REPORT_COMPILE: ERROR snapshot=%s error=%s" % (r.get("snapshot"), r.get("error")))
            else:
                print("REPORT_COMPILE: status=%s version=%s prev=%s archive=%s change_types=%s" % (
                    r.get("status"), r.get("report_version"), r.get("prev_report_version"),
                    r.get("archive"), ",".join(r.get("change_types") or [])))
    return rc


if __name__ == "__main__":
    sys.exit(main())
