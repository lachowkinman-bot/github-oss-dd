# -*- coding: utf-8 -*-
"""
scan_deps.py — github-oss-dd 阶段 2 依赖树与许可分区（脚本化，确定性规则）。

用法: python -I scan_deps.py <快照目录> [--use-context commercial_closed] [--no-net]
输入: collect_meta.py 产物（tree.json/head.json/snapshot.txt）；锁文件内容按需经
      GitHub contents API 拉取（1 个文件 1 次请求，结果缓存进快照目录 files/）。
输出: <快照目录>/deps.json —— {direct:[], indirect:[], counts, license_zone 汇总}
许可分区: 按 license_policy 语义（permissive绿/弱copyleft黄/GPL·AGPL按use_context/
NC·SSPL·BUSL·无声明红/UNKNOWN fail-closed）。许可元数据可选走 deps.dev（不可达→UNKNOWN）。
"""
import os
import re
import sys
import json
import glob
import argparse
import base64
import datetime
import urllib.request
import urllib.error

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

PERM = {"MIT", "BSD-2-Clause", "BSD-3-Clause", "Apache-2.0", "ISC", "0BSD",
        "Unlicense", "CC0-1.0"}
WEAK = {"LGPL-2.1", "LGPL-3.0", "MPL-2.0", "EPL-2.0", "CDDL-1.0"}
RED_ALWAYS_MARK = ("CC-BY-NC", "PolyForm", "SSPL", "BUSL", "Commons-Clause",
                   "Elastic-2.0")
SYS = {"package-lock.json": "npm", "pnpm-lock.yaml": "npm", "yarn.lock": "npm",
       "go.sum": "go", "requirements.txt": "pypi", "Cargo.lock": "cargo"}


def gh_token():
    try:
        r = subprocess_run(["gh", "auth", "token"])
        return r if r else ""
    except Exception:
        return ""


def subprocess_run(cmd):
    import subprocess
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
    return r.stdout.strip() if r.returncode == 0 else ""


def fetch_file(o, r, path, ref, token, cache_dir):
    import hashlib
    key = hashlib.sha256(f"{path}@{ref}".encode()).hexdigest()[:16]
    fp = os.path.join(cache_dir, key + ".b64")
    if os.path.exists(fp):
        return base64.b64decode(open(fp, "rb").read()).decode("utf-8", "replace")
    url = f"https://api.github.com/repos/{o}/{r}/contents/{path}?ref={ref}"
    req = urllib.request.Request(url, headers={
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token}" if token else "",
        "User-Agent": "github-oss-dd-scan-deps"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        d = json.loads(resp.read())
    content = base64.b64decode(d.get("content") or "").decode("utf-8", "replace")
    os.makedirs(cache_dir, exist_ok=True)
    open(fp, "wb").write(base64.b64encode(content.encode("utf-8")))
    return content


def deps_dev_licenses(system, name, version, timeout=8):
    url = f"https://api.deps.dev/v3alpha/systems/{system}/packages/{name}/versions/{version}"
    req = urllib.request.Request(url, headers={"User-Agent": "github-oss-dd"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            d = json.loads(resp.read())
        return d.get("licenses") or []
    except Exception:
        return []


def zone_of(lic, use_context):
    lic = (lic or "").strip()
    if not lic or lic.upper() in ("UNKNOWN", "NOASSERTION"):
        return "UNKNOWN"
    first = lic.split("+")[0].split(" OR ")[0]
    if any(m.lower() in lic.lower() for m in RED_ALWAYS_MARK):
        return "RED"
    if first in PERM:
        return "GREEN"
    if first in WEAK:
        return "YELLOW"
    if first in ("GPL-2.0", "GPL-3.0", "GPL-2.0-only", "GPL-3.0-only"):
        return "RED" if use_context == "commercial_closed" else "YELLOW"
    if first.startswith("AGPL"):
        return "RED" if use_context in ("commercial_closed", "commercial_saas") else "YELLOW"
    return "UNKNOWN"


def parse_lockfile(path, content, system):
    """返回 [(name, version, direct_bool_or_None)]。direct 推导不了的记 None（fail-closed）。"""
    out = []
    if os.path.basename(path) == "package-lock.json":
        try:
            d = json.loads(content)
            direct = set((d.get("packages", {}).get("") or {})
                         .get("dependencies", {}).keys())
            direct |= set((d.get("packages", {}).get("") or {})
                          .get("devDependencies", {}).keys())
            for k, v in (d.get("packages") or {}).items():
                name = k.split("node_modules/")[-1]
                if not name or name.startswith("@types/"):
                    continue
                out.append((name, v.get("version", ""), name in direct if direct else None))
        except json.JSONDecodeError:
            return None
    elif os.path.basename(path) == "go.sum":
        for line in content.splitlines():
            parts = line.split()
            if len(parts) >= 2 and not parts[1].endswith("/go.mod"):
                out.append((parts[0], parts[1].lstrip("v"), None))
    elif os.path.basename(path).startswith("requirements"):
        for line in content.splitlines():
            line = line.strip()
            if not line or line.startswith(("#", "-")):
                continue
            m = re.match(r"^([A-Za-z0-9_.\-\[\]]+)\s*==\s*([\w.]+)", line)
            if m:
                out.append((m.group(1), m.group(2), True))
            else:
                m2 = re.match(r"^([A-Za-z0-9_.\-\[\]]+)", line)
                if m2:
                    out.append((m2.group(1), "", True))
    elif os.path.basename(path) == "Cargo.lock":
        cur = None
        for line in content.splitlines():
            m = re.match(r'\s*name\s*=\s*"(.+?)"', line)
            if m:
                cur = m.group(1)
            m2 = re.match(r'\s*version\s*=\s*"(.+?)"', line)
            if m2 and cur:
                out.append((cur, m2.group(1), None))
                cur = None
    elif os.path.basename(path) == "pnpm-lock.yaml":
        in_imps = False
        for line in content.splitlines():
            if re.match(r"^importers:", line):
                in_imps = True
                continue
            if in_imps and re.match(r"^\S", line):
                in_imps = False
            if in_imps:
                continue
            m = re.match(r"^  '?([^:@\n]+(?:@[^:\n]+)?)'?:(?:\s|$)", line) or \
                re.match(r"^  ('?/?.+?@[^:]+)?:", line)
            if m:
                spec = m.group(1)
                nm = spec.split("@")[0] if not spec.startswith("@") else \
                    "@" + spec[1:].split("@")[0]
                ver = spec.split("@")[-1] if "@" in spec[1:] else ""
                out.append((nm.lstrip("/"), ver, None))
    if out is None:
        return None
    return out or None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("snapshot_dir")
    ap.add_argument("--use-context", default="commercial_closed")
    ap.add_argument("--no-net", action="store_true",
                    help="不查 deps.dev/registry，许可全 UNKNOWN（离线档3）")
    args = ap.parse_args()
    d = args.snapshot_dir
    tree = load(os.path.join(d, "tree.json"))
    meta = load(os.path.join(d, "meta.json"))
    snap = dict(l.strip().split("=", 1)
                for l in open(os.path.join(d, "snapshot.txt"), encoding="utf-8")
                if "=" in l)
    o, r = meta["full_name"].split("/", 1)
    ref = snap.get("head_sha", "main")
    token = gh_token()
    cache_dir = os.path.join(d, "files")
    lock_paths = [p for p, _ in ((t["path"], t) for t in tree.get("tree", [])
                                 if t.get("type") == "blob")
                  if SYS.get(os.path.basename(p.lower()))]
    deps, unknown_files = {}, []
    for lp in lock_paths:
        system = SYS[os.path.basename(lp.lower())]
        try:
            content = fetch_file(o, r, lp, ref, token, cache_dir)
        except urllib.error.HTTPError as e:
            unknown_files.append(f"{lp}:HTTP_{e.code}")
            continue
        except (urllib.error.URLError, OSError) as e:
            unknown_files.append(f"{lp}:{type(e).__name__}（fail-closed：该锁文件依赖记 UNKNOWN）")
            continue
        parsed = parse_lockfile(lp, content, system)
        if parsed is None:
            unknown_files.append(f"{lp}:parse_failed")
            continue
        for name, ver, direct in parsed:
            key = f"{system}:{name}@{ver}"
            if key in deps:
                continue
            lic = "UNKNOWN"
            if not args.no_net and ver:
                lics = deps_dev_licenses(system, name, ver)
                if lics:
                    lic = ",".join(lics)
            deps[key] = {"name": name, "version": ver, "system": system,
                         "direct": direct, "license": lic,
                         "zone": zone_of(lic, args.use_context)}
    rows = list(deps.values())
    direct = [x for x in rows if x["direct"] is True]
    indirect = [x for x in rows if x["direct"] is False or x["direct"] is None]
    from collections import Counter
    zones = Counter(x["zone"] for x in rows)
    out = {
        "use_context": args.use_context, "lockfiles": lock_paths,
        "unresolved_lockfiles": unknown_files,
        "counts": {"total": len(rows), "direct": len(direct),
                   "indirect_or_unknown": len(indirect),
                   "zones": dict(zones)},
        "direct": direct, "indirect": indirect,
        "red_deps": [x for x in rows if x["zone"] == "RED"],
        "unknown_license_deps": [x["name"] for x in rows
                                 if x["zone"] == "UNKNOWN"][:50],
        "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "metric_tool": "scan_deps.py v1.0 (lockfile-regex + optional deps.dev)",
    }
    json.dump(out, open(os.path.join(d, "deps.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(json.dumps(out["counts"], ensure_ascii=False))


def load(fp):
    return json.load(open(fp, encoding="utf-8"))


if __name__ == "__main__":
    main()
