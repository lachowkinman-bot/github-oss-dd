# -*- coding: utf-8 -*-
"""Dimension 5: fit-discussion inputs only. Never computes a fit verdict."""
import fnmatch
import json
import os
import re
from pathlib import PurePosixPath

from .common import sorted_unique

PKG_NAME_RE = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9_.-]{0,80})")


def _category(name, rules):
    low = name.lower()
    cats = rules.get("external_package_categories") or {}
    for cat, pats in cats.items():
        for pat in pats:
            p = str(pat).lower()
            if low == p or low.startswith(p + "-") or low.startswith(p + "_") or low.startswith(p + ".") or fnmatch.fnmatch(low, p):
                return cat
    return "dependency"


def _extract_pkg(spec):
    s = (spec or "").strip().strip('"\'')
    if not s or s.startswith(("#", "-", "git+", "http:", "https:")):
        return None
    m = PKG_NAME_RE.match(s)
    if not m:
        return None
    name = m.group(1).lower().replace("_", "-")
    if name in ("python", "pip", "setuptools", "wheel"):
        return None
    return name


def _line_for(text, needle):
    lines = (text or "").splitlines()
    n = (needle or "").lower()
    for i, line in enumerate(lines, 1):
        if n and n in line.lower():
            return i
    return 1


def _readme_sections(ctx, terms, all_paths):
    out = []
    terms = [t.lower() for t in terms]
    for p in all_paths:
        low = p.lower()
        if "/" in low or not low.startswith("readme"):
            continue
        lines = ctx.lines(p)
        active = None
        for i, line in enumerate(lines, 1):
            hm = re.match(r"^\s*(#{1,6})\s+(.+?)\s*#*\s*$", line)
            if hm:
                level = len(hm.group(1))
                title = hm.group(2).lower()
                if any(t in title for t in terms):
                    active = level
                elif active is not None and level <= active:
                    active = None
                continue
            if active is not None:
                out.append((p, i, line))
    return out


def run(ctx, license_module, license_facts, claim_module, eval_module):
    rules = ctx.rules
    paths = ctx.file_paths()
    findings_before = len(ctx.findings)
    gaps_before = len(ctx.gaps)
    deps = []
    dep_seen = set()

    def add_dep(name, category, path, line, method):
        name = (name or "").strip().lower()
        if not name or len(name) > 100:
            return
        key = (name, category)
        if key in dep_seen or len(deps) >= 120:
            return
        dep_seen.add(key)
        ev = ctx.add_evidence(path, line, excerpt=ctx.excerpt(path, line) or ("%s: %s" % (method, name)))
        deps.append({"name": name, "category": category, "evidence_basis": "declared_dependency",
                     "evidence": ev, "detection_method": method})

    # requirements / constraints
    for p in paths:
        base = PurePosixPath(p.lower()).name
        if re.match(r"^(requirements|constraints).*\.txt$", base):
            for i, line in enumerate(ctx.lines(p), 1):
                nm = _extract_pkg(line)
                if nm:
                    add_dep(nm, _category(nm, rules), p, i, "requirements_txt")
    # pyproject.toml
    for p in paths:
        if PurePosixPath(p.lower()).name == "pyproject.toml" and p.lower().count("/") <= 1:
            text = ctx.read_path(p) or ""
            specs = []
            try:
                import tomllib
                d = tomllib.loads(text)
                proj = d.get("project") or {}
                specs.extend(proj.get("dependencies") or [])
                for _, arr in (proj.get("optional-dependencies") or {}).items():
                    specs.extend(arr or [])
                grp = (d.get("dependency-groups") or {})
                for _, arr in grp.items():
                    if isinstance(arr, list):
                        specs.extend(x for x in arr if isinstance(x, str))
            except Exception:
                pass
            for spec in specs:
                nm = _extract_pkg(spec)
                if nm:
                    add_dep(nm, _category(nm, rules), p, _line_for(text, nm.split("-")[0]), "pyproject_toml")
    # package.json
    for p in paths:
        if PurePosixPath(p.lower()).name == "package.json" and p.lower().count("/") <= 1:
            text = ctx.read_path(p) or ""
            try:
                d = json.loads(text)
            except Exception:
                d = {}
            for sec in ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies"):
                for nm in (d.get(sec) or {}):
                    add_dep(nm, _category(nm, rules), p, _line_for(text, '"' + nm + '"'), "package_json")
    # Dockerfile / compose images and pip installs
    for p in paths:
        base = PurePosixPath(p.lower()).name
        text = ctx.read_path(p) or ""
        if base in ("dockerfile", "containerfile") or base.startswith("dockerfile."):
            for i, line in enumerate(text.splitlines(), 1):
                m = re.match(r"(?i)^\s*FROM\s+(?:--\S+\s+)?([^\s]+)(?:\s+AS\s+\S+)?", line)
                if m:
                    img = m.group(1)
                    if ":" in img:
                        nm = img.split("/")[-1].split(":")[0]
                    else:
                        nm = img.split("/")[-1]
                    # FROM is an environment signal; record as declared dependency-like item
                    add_dep("image:" + nm.lower(), "container_base_image", p, i, "dockerfile")
                if re.search(r"(?i)\bpip3?\s+install\b", line):
                    tail = re.split(r"pip3?\s+install", line, maxsplit=1, flags=re.I)[-1]
                    for tok in re.split(r"\s+", tail):
                        nm = _extract_pkg(tok)
                        if nm:
                            add_dep(nm, _category(nm, rules), p, i, "dockerfile")
        elif re.match(r"^(docker-)?compose.*\.ya?ml$", base):
            for i, line in enumerate(text.splitlines(), 1):
                m = re.match(r"^\s*image:\s*['\"]?([^\s'\"]+)", line, re.I)
                if m:
                    img = m.group(1)
                    nm = img.split("/")[-1].split(":")[0].lower()
                    add_dep("image:" + nm, "container_base_image", p, i, "compose_image")
    # env templates and config templates: keys and external http endpoints
    for p in paths:
        base = PurePosixPath(p.lower()).name
        is_env = base in (".env.example", ".env.sample", ".env.template") or base.endswith(".env.example")
        if is_env:
            for i, line in enumerate(ctx.lines(p), 1):
                m = re.match(r"^\s*([A-Z][A-Z0-9_]{2,})\s*=", line)
                if not m:
                    continue
                key = m.group(1)
                low = key.lower()
                if any(low.endswith(s.lower().lstrip("_")) or low.endswith(s.lower()) for s in ("_api_key", "_key", "_token", "_secret", "_base_url", "_endpoint")):
                    cat = "credential_env_var" if re.search(r"(key|token|secret)", low) else "http_endpoint"
                    add_dep("env:" + key, cat, p, i, "env_example_key")
        # config templates (only explicit endpoint/base-url lines, never whole-repo crawling)
        if base.startswith(("config", "settings", "example")) and base.endswith((".yml", ".yaml", ".json", ".toml", ".env", ".ini", ".cfg", ".properties")):
            text = ctx.read_path(p) or ""
            if len(text) > 300000:
                continue
            for i, line in enumerate(text.splitlines(), 1):
                if not re.search(r"(?i)(base[_-]?url|endpoint|api[_-]?url|host|url)\s*[:=]", line):
                    continue
                m = re.search(r"https?://[^\s\"'<>]+", line)
                if not m:
                    continue
                url = m.group(0).rstrip("),;")
                if re.search(r"(?i)localhost|127\.0\.0\.1|0\.0\.0\.0", url):
                    continue
                add_dep("url:" + url, "http_endpoint", p, i, "config_template_endpoint")
    # runtime requirements
    readme_env_lines = _readme_sections(ctx, ["install", "installation", "setup", "quick start", "requirements",
                                               "configuration", "config", "environment", "安装", "配置", "环境", "快速开始"], paths)
    run_reqs = {"python": [], "node": [], "gpu": [], "network": [], "os": [], "other": []}
    rt_seen = set()

    def add_rt(cat, value, path, line, method, excerpt=None):
        value = (value or "").strip()
        if not value:
            return
        k = (cat, value.lower(), path, line)
        if k in rt_seen or len(run_reqs[cat]) >= 8:
            return
        rt_seen.add(k)
        ev = ctx.add_evidence(path, line, excerpt=excerpt or ctx.excerpt(path, line))
        run_reqs[cat].append({"name": cat, "value": value[:160], "path": path, "line": line,
                              "detection_method": method, "evidence_ref": ev["ref"]})

    for p in paths:
        base = PurePosixPath(p.lower()).name
        text = ctx.read_path(p) or ""
        if base == "pyproject.toml":
            try:
                import tomllib
                d = tomllib.loads(text)
                rp = (d.get("project") or {}).get("requires-python")
                if rp:
                    add_rt("python", "Python " + str(rp), p, _line_for(text, "requires-python"), "pyproject_requires_python")
            except Exception:
                m = re.search(r"(?im)^\s*requires-python\s*=\s*[\"']([^\"']+)", text)
                if m:
                    add_rt("python", "Python " + m.group(1), p, _line_for(text, "requires-python"), "pyproject_requires_python")
        elif base == ".python-version":
            for i, line in enumerate(ctx.lines(p), 1):
                if line.strip():
                    add_rt("python", "Python " + line.strip(), p, i, "python_version_file")
                    break
        elif base == ".nvmrc":
            for i, line in enumerate(ctx.lines(p), 1):
                if line.strip():
                    add_rt("node", "Node " + line.strip(), p, i, "nvmrc")
                    break
        elif base == "package.json":
            try:
                d = json.loads(text)
                node = (d.get("engines") or {}).get("node")
                if node:
                    add_rt("node", "Node " + str(node), p, _line_for(text, '"node"'), "package_json_engines")
            except Exception:
                pass
        elif base == "setup.py":
            m = re.search(r"python_requires\s*=\s*[\"']([^\"']+)", text)
            if m:
                add_rt("python", "Python " + m.group(1), p, _line_for(text, "python_requires"), "setup_py_python_requires")
        elif base in ("dockerfile", "containerfile") or base.startswith("dockerfile."):
            for i, line in enumerate(text.splitlines(), 1):
                m = re.match(r"(?i)^\s*FROM\s+python:([^\s]+)", line)
                if m:
                    add_rt("python", "Python " + m.group(1), p, i, "dockerfile_base_image")
                if re.search(r"(?i)\b(nvidia|cuda|rocm|gpu)\b", line):
                    add_rt("gpu", line.strip()[:120], p, i, "dockerfile_gpu")
                if re.search(r"(?i)\b(ubuntu|debian|alpine|linux|windows)\b", line):
                    m2 = re.search(r"(?i)\b(ubuntu|debian|alpine|linux|windows)\b", line)
                    add_rt("os", m2.group(1).lower(), p, i, "dockerfile_os")
    # GPU / OS / Python signals from runtime-related text files
    scan_for_rt = [p for p in paths if PurePosixPath(p.lower()).name in (
        "requirements.txt", "environment.yml", "environment.yaml", "setup.cfg", "docker-compose.yml",
        "docker-compose.yaml", "compose.yml", "compose.yaml") or PurePosixPath(p.lower()).name.startswith("requirements")]
    rt_lines = [(p, i, line) for p in scan_for_rt for i, line in enumerate(ctx.lines(p), 1)] + readme_env_lines
    for p, i, line in rt_lines:
        low = line.lower()
        if re.search(r"(?i)\b(cuda|nvidia|gpu|rocm|tpu)\b", line):
            add_rt("gpu", line.strip()[:120], p, i, "declared_gpu_signal")
        if re.search(r"(?i)\b(ubuntu|debian|linux|macos|darwin|windows|docker)\b", line):
            m = re.search(r"(?i)\b(ubuntu|debian|linux|macos|darwin|windows|docker)\b", line)
            add_rt("os", m.group(1).lower(), p, i, "declared_os_signal")
        if re.search(r"(?i)requires?\s+python|python\s*[>=<>]=?\s*\d|python\s*3\.\d|python版本", line):
            m = re.search(r"(?i)python[^\n]{0,40}", line)
            add_rt("python", m.group(0).strip()[:80] if m else line.strip()[:80], p, i, "readme_or_requirement_python")
    # network signals from external deps + env keys + README install mentions
    net_types = ("llm_provider_sdk", "cloud_sdk", "http_client", "browser_automation",
                 "web_discovery_scraping", "search", "credential_env_var", "http_endpoint")
    for d in deps:
        if d["category"] in net_types:
            ev = d["evidence"]
            add_rt("network", "%s (%s)" % (d["name"], d["category"]), ev["path"], ev["line"],
                   "declared_external_dependency", excerpt=ctx.excerpt(ev["path"], ev["line"]))
            if len(run_reqs["network"]) >= 8:
                break
    for p, i, line in readme_env_lines:
        if re.search(r"(?i)\b(api[_ -]?key|token|network|internet|online|endpoint|base[_ -]?url)\b|联网|网络|在线|接口密钥", line):
            if len(run_reqs["network"]) < 8:
                add_rt("network", line.strip()[:120], p, i, "readme_install_or_config_signal")
    # scale facts from eval evidence
    scale = list(eval_module.get("scale_facts") or [])
    # fit input groups
    license_inputs = {
        "source_ref": "selection.json#/modules/license_evidence",
        "use_context": license_facts.get("use_context", "commercial_closed"),
        "license_id": license_facts.get("primary_license", "UNKNOWN"),
        "zone": license_facts.get("license_zone", "UNKNOWN"),
        "conflicts": license_facts.get("conflict_count", 0),
        "additional_terms": license_facts.get("additional_terms", []),
        "cla_dco_signals": license_facts.get("cla_dco_count", 0),
        "note": "discussion input only; no legal conclusion or friendliness score",
    }
    claims_summary = {
        "source_ref": "selection.json#/modules/claim_evidence",
        "status_counts": claim_module.get("status_counts") or {},
        "claim_ids": [c["claim_id"] for c in (claim_module.get("claims") or [])],
        "low_match_claim_ids": [c["claim_id"] for c in (claim_module.get("claims") or [])
                                if c.get("status") == "not_evidence" or c.get("status") == "not_evidenced"],
    }
    license_unknown = license_facts.get("primary_license", "UNKNOWN") in ("UNKNOWN", "", None)
    eval_state = ((eval_module.get("assets") or {}).get("state"))
    missing = []
    if not scale:
        missing.append("data_scale_evidence")
    if not deps:
        missing.append("external_dependencies")
    if not any(run_reqs.values()):
        missing.append("runtime_requirements")
    if license_unknown:
        missing.append("license_commercial_constraints")
    if not (claim_module.get("claims") or []):
        missing.append("documentation_claims_evidence")
    if eval_state == "not_collected":
        missing.append("eval_evidence_presence")
    if missing:
        evm = ctx.manifest_evidence("\"completeness\"")
        ctx.add_finding("DD-FIT-001", "INFO", [evm],
                        "适配性输入不完整，仅供讨论，不构成适配性结论：" + ", ".join(missing),
                        "fit", subtype="fit_inputs_incomplete", missing_inputs=missing)
        ctx.add_gap("FIT_INPUT_INCOMPLETE", "fit", "适配性输入不完整：" + ", ".join(missing), [evm])
    module = {
        "data_scale_evidence": scale,
        "external_dependencies": deps,
        "runtime_requirements": run_reqs,
        "license_commercial_constraints": license_inputs,
        "documentation_claims_evidence": claims_summary,
        "eval_evidence_presence_ref": "selection.json#/modules/eval_evidence_presence",
        "missing_inputs": missing,
        "fit_conclusion": "not_provided",
        "note": "structured inputs for business-fit discussion only; no suitability verdict is produced",
    }
    return module
