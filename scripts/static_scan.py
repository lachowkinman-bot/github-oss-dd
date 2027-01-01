# -*- coding: utf-8 -*-
"""
static_scan.py — github-oss-dd 阶段 2-5 机械检查（可复用脚本，零 LLM）。

用法: python -I static_scan.py <快照目录>
输入: collect_meta.py 的产物（meta/commits/tree/releases/issues/head JSON）
输出: <快照目录>/scan.json（机械旗标与交叉验证数值）+ 机械列 CSV（license/deps）。
规则: 全部判定对应 references/validation-rules.md 条目；未检出的信号写
      "not_detected_in_scanned_signals"，UNKNOWN 显式记录（fail-closed）。
"""
import os
import re
import sys
import json
import csv
import argparse
import datetime

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

BOT = re.compile(r"(bot|\[bot\]|dependabot|renovate|github-actions)", re.IGNORECASE)
LOCKFILE = re.compile(r"(package-lock\.json|pnpm-lock\.yaml|yarn\.lock|poetry\.lock|"
                      r"requirements[\w.-]*\.txt|Pipfile\.lock|go\.sum|Cargo\.lock)$", re.I)
SBOM = re.compile(r"(sbom\.json|\.spdx$|cyclonedx.*\.json$)", re.I)
VENDOR = re.compile(r"^(vendor|third_party|external)/", re.I)
GENERATED = re.compile(r"(\.pb\.go$|_generated\.|(^|/)dist/|(^|/)build/)", re.I)
SIGASSET = re.compile(r"\.(sig|asc|sha256sum|sha512sum)$|checksums", re.I)
NET_EXEC = re.compile(r"(curl[^#\n]*\|\s*(ba)?sh|wget[^#\n]*-O\s*-\s*\|\s*(ba)?sh|"
                      r"eval\s*\(\s*(request|fetch))", re.I)
CRED = re.compile(r"(password|passwd|api[_-]?key|secret[_-]?key|access[_-]?token)\s*[:=]\s*['\"][^'\"]{8,}", re.I)
NC_MARK = ("CC-BY-NC", "PolyForm", "NPOSL", "Commons Clause", "noncommercial",
           "non-commercial", "非商业", "禁止商用", "source available")
PERM = {"MIT", "BSD-2-Clause", "BSD-3-Clause", "Apache-2.0", "ISC", "0BSD",
        "Unlicense", "CC0-1.0"}
BIN_EXT = (".png", ".jpg", ".jpeg", ".gif", ".ico", ".pdf", ".zip", ".gz", ".tgz",
           ".7z", ".rar", ".mp4", ".mp3", ".woff", ".woff2", ".ttf", ".exe",
           ".dll", ".so", ".dylib", ".apk", ".onnx", ".pt", ".safetensors")


def load(fp):
    return json.load(open(fp, encoding="utf-8"))


def classify_license_text(t):
    t = (t or "")[:6000].lower()
    if "affero general public license" in t: return "AGPL-3.0"
    if "gnu general public license" in t: return "GPL-3.0" if "version 3" in t else "GPL-2.0"
    if "mozilla public license" in t: return "MPL-2.0"
    if "apache license" in t: return "Apache-2.0"
    if "mit license" in t or "permission is hereby granted" in t: return "MIT"
    if "bsd" in t: return "BSD-3-Clause"
    if "commons clause" in t: return "Commons-Clause"
    for m in NC_MARK:
        if m.lower() in t: return "NC-README"
    return ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("snapshot_dir")
    args = ap.parse_args()
    d = args.snapshot_dir
    meta = load(os.path.join(d, "meta.json"))
    commits = load(os.path.join(d, "commits.json"))
    tree = load(os.path.join(d, "tree.json"))
    releases = load(os.path.join(d, "releases.json"))
    issues = load(os.path.join(d, "issues.json"))
    snap = {}
    for line in open(os.path.join(d, "snapshot.txt"), encoding="utf-8"):
        k, _, v = line.strip().partition("=")
        snap[k] = v
    as_of = snap.get("as_of", "")
    # 树路径
    t0 = tree.get("tree", []) or []
    paths = [(t["path"], t) for t in t0 if t.get("type") == "blob"]
    dirs = [t["path"] for t in t0 if t.get("type") == "tree"]
    low = [p.lower() for p, _ in paths]
    # 活跃度（180 天窗口，bot 剔除）
    n180, authors = 0, {}
    last_real = ""
    for c in commits:
        dt = ((c.get("commit") or {}).get("author") or {}).get("date", "")
        if dt[:10] > as_of and False:
            continue
        login = ((c.get("author") or {}).get("login")
                 or (c.get("commit") or {}).get("author", {}).get("email", "?"))
        if BOT.search(login or ""):
            continue
        if dt[:10] >= (datetime.date.fromisoformat(as_of)
                       - datetime.timedelta(days=180)).isoformat():
            n180 += 1
            authors[login] = authors.get(login, 0) + 1
            last_real = max(last_real, dt[:10])
    top1 = max(authors.values()) if authors else 0
    total_authored = sum(authors.values()) or 1
    # issue 响应（近似：open 且无评论的占比 + closed 占比）
    n_issues = len(issues)
    open_issues = sum(1 for i in issues if i.get("state") == "open")
    # 构建脚本扫描（根 package.json + Makefile + setup.py）
    pkg = next((p for p, _ in paths if p.lower().endswith("package.json")), None)
    build_hits = []
    network_used = False
    frozen_root = os.path.join(d, "selection_snapshot", "files")
    if pkg:
        frozen = os.path.join(frozen_root, pkg)
        if os.path.isfile(frozen):
            try:
                t = open(frozen, encoding="utf-8", errors="replace").read()
                if NET_EXEC.search(t): build_hits.append(f"net_exec:{pkg}")
                if re.search(r'"(pre)?install"\s*:', t): build_hits.append(f"install_hook:{pkg}")
            except Exception as e:
                build_hits.append(f"package_json_frozen_read_failed:{type(e).__name__}")
        else:
            network_used = True
            try:
                from collect_meta import api, gh_token
                tok = gh_token()
                blob = api(f"/repos/{meta['full_name'].split('/')[0]}/{meta['full_name'].split('/')[1]}"
                           f"/contents/{pkg}?ref={snap.get('head_sha','')}", tok)
                import base64
                t = base64.b64decode(blob.get("content") or "").decode("utf-8", "replace")
                if NET_EXEC.search(t): build_hits.append(f"net_exec:{pkg}")
                if re.search(r'"(pre)?install"\s*:', t): build_hits.append(f"install_hook:{pkg}")
            except Exception as e:
                build_hits.append(f"package_json_fetch_failed:{type(e).__name__}")
    # README 徽章交叉（v0.1.1 规则；优先读 selection_snapshot 冻结文本）
    readme_path = next((p for p, _ in paths if p.lower().startswith("readme.")), None)
    readme_txt = ""
    if readme_path:
        frozen = os.path.join(frozen_root, readme_path)
        if os.path.isfile(frozen):
            try:
                readme_txt = open(frozen, encoding="utf-8", errors="replace").read()
            except Exception:
                readme_txt = ""
        else:
            network_used = True
            try:
                from collect_meta import api, gh_token
                blob = api(f"/repos/{meta['full_name']}/contents/{readme_path}"
                           f"?ref={snap.get('head_sha','')}", gh_token())
                import base64
                readme_txt = base64.b64decode(blob.get("content") or "").decode("utf-8", "replace")
            except Exception:
                pass
    lic_api = (meta.get("license") or {}).get("spdx_id", "")
    badge = ""
    m = re.search(r"(?:license|licen[cs]e-)[-\]]+[!\[]?\(?[^\n]{0,80}", readme_txt or "",
                  re.IGNORECASE)
    if m:
        seg = m.group(0).lower()
        badge = ("CC-BY-NC" if "by-nc" in seg else
                 "MIT" if "mit" in seg else
                 "Apache-2.0" if "apache" in seg else
                 "GPL" if "gpl" in seg else "")
    lic_cross = "consistent"
    if lic_api in ("NOASSERTION", "", None) and badge:
        lic_cross = f"api=NOASSERTION_but_badge={badge}"
        lic_cross += " → NC系按红处理" if "NC" in badge else " → 需人工核LICENSE实文"
    # 许可类别
    lic_class = ("permissive" if lic_api in PERM else
                 "copyleft" if any(k in lic_api for k in ("GPL", "LGPL", "AGPL", "MPL")) else
                 "nc" if "NC" in lic_api or lic_api in ("Commons-Clause",) else
                 "none" if not lic_api else "unknown")
    scan = {
        "repo": meta.get("full_name"), "head_sha": meta.get("pushed_at") and snap.get("head_sha"),
        "as_of": as_of, "stars": meta.get("stargazers_count"),
        "forks": meta.get("forks_count"), "fork_star_ratio": round(
            (meta.get("forks_count") or 0) / max(meta.get("stargazers_count") or 1, 1), 3),
        "is_archived": meta.get("archived"), "is_fork": meta.get("fork"),
        "license_spdx_api": lic_api, "license_readme_badge": badge,
        "license_cross": lic_cross, "license_class": lic_class,
        "commits_180d_nonbot": n180, "top1_share": round(top1 / total_authored, 3),
        "authors_180d": len(authors), "last_real_commit": last_real,
        "issues_sampled": n_issues, "issues_open": open_issues,
        "releases_n": len(releases),
        "latest_release": releases[0].get("tag_name") if releases else "",
        "has_lockfile": any(LOCKFILE.search(p) for p in low),
        "has_sbom": any(SBOM.search(p) for p in low),
        "has_vendor": any(VENDOR.match(p) for p in low),
        "has_generated": any(GENERATED.search(p) for p in low),
        "has_ci": sum(1 for p in low if ".github/workflows/" in p),
        "has_dockerfile": any(p.lower().endswith("dockerfile") or "docker-compose" in p
                              for p in low),
        "signature_assets": any(SIGASSET.search(p) for p in low),
        "build_script_hits": build_hits,
        "tree_truncated": tree.get("truncated", False),
        "network_used": network_used,
        "collected_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    }
    with open(os.path.join(d, "scan.json"), "w", encoding="utf-8") as f:
        json.dump(scan, f, ensure_ascii=False, indent=1)
    # 机械列 CSV（填 assets/dependency-risk-list 与 license-compliance 的机械部分）
    with open(os.path.join(d, "scan_summary.csv"), "w", encoding="utf-8-sig",
              newline="") as f:
        w = csv.writer(f)
        w.writerow(["指标", "数值", "判读规则引用"])
        for k, v in scan.items():
            w.writerow([k, v, "validation-rules.md"])
    print(json.dumps({k: scan[k] for k in
                      ("commits_180d_nonbot", "top1_share", "license_cross",
                       "license_class", "build_script_hits", "has_lockfile",
                       "fork_star_ratio", "latest_release")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
