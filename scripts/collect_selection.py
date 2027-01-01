# -*- coding: utf-8 -*-
"""collect_selection.py — read-only GitHub evidence collector for v1.7.

Usage:
  python -I scripts/collect_selection.py <snapshot_dir> [--ref auto|<tag|commit>]
  python -I scripts/collect_selection.py --selftest

Network is used ONLY here (read-only GitHub API / codeload tarball). Everything is
frozen under <snapshot_dir>/selection_snapshot/ for offline analysis by selection_scan.py.
"""
import argparse
import base64
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path, PurePosixPath

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
RULES_PATH = ROOT / "rules" / "selection_rules.json"
MAX_TARBALL_BYTES = 200 * 1024 * 1024
MAX_BLOBS = 20000
MAX_ISSUE_PAGES = 10
MAX_RELEASES = 100
MAX_WHITELIST_FILES = 250
MAX_WHITELIST_FILE_BYTES = 1024 * 1024
BINARY_EXT = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".bmp", ".tiff", ".pdf", ".zip",
    ".gz", ".tgz", ".bz2", ".xz", ".7z", ".rar", ".mp4", ".mov", ".avi", ".mkv", ".webm",
    ".mp3", ".wav", ".flac", ".ogg", ".woff", ".woff2", ".ttf", ".otf", ".eot", ".exe",
    ".dll", ".so", ".dylib", ".apk", ".jar", ".class", ".pyc", ".pyo", ".o", ".a", ".bin",
    ".onnx", ".pt", ".pth", ".safetensors", ".gguf", ".parquet", ".sqlite", ".db", ".b64",
}


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _gh_token():
    try:
        r = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, timeout=15)
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.strip()
    except Exception:
        pass
    return os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN") or ""


def _request(url, token="", accept="application/vnd.github+json", timeout=40, max_bytes=None):
    headers = {"User-Agent": "github-oss-dd-selection-collector"}
    if accept:
        headers["Accept"] = accept
    if token:
        headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            chunks, total = [], 0
            while True:
                chunk = resp.read(1024 * 256)
                if not chunk:
                    break
                total += len(chunk)
                if max_bytes is not None and total > max_bytes:
                    raise RuntimeError("SIZE_CAP_EXCEEDED:%d>%d" % (total, max_bytes))
                chunks.append(chunk)
            return resp.status, dict(resp.headers.items()), b"".join(chunks)
    except urllib.error.HTTPError as e:
        body = b""
        try:
            body = e.read()[:500]
        except Exception:
            pass
        code = e.code
        reason = body.decode("utf-8", "replace")[:200]
        raise RuntimeError("HTTP_%d:%s" % (code, reason)) from e


def _api_json(path_or_url, token="", allow_404=False):
    url = path_or_url if path_or_url.startswith("http") else "https://api.github.com" + path_or_url
    status, headers, data = _request(url, token, timeout=40)
    return json.loads(data.decode("utf-8")), headers


def _resolve_ref(repo, ref, token, fallback_sha):
    """Resolve --ref. None keeps the already pinned snapshot head (v1.7 backward compatible)."""
    if ref is None:
        return {"type": "commit", "name": str(fallback_sha)[:12], "commit_sha": fallback_sha, "auto_rule": "pinned_snapshot_head"}
    if ref == "auto":
        try:
            rels, _ = _api_json("/repos/%s/releases?per_page=20" % repo, token)
        except Exception:
            rels = []
        for r in rels if isinstance(rels, list) else []:
            if r.get("draft") or r.get("prerelease"):
                continue
            tag = r.get("tag_name")
            if tag:
                c, _ = _api_json("/repos/%s/commits/%s" % (repo, urllib.parse.quote(tag, safe="")), token)
                return {"type": "tag", "name": tag, "commit_sha": c.get("sha", ""), "auto_rule": "latest_non_prerelease_tag"}
        try:
            meta, _ = _api_json("/repos/%s" % repo, token)
            br = meta.get("default_branch") or "main"
            c, _ = _api_json("/repos/%s/commits/%s" % (repo, urllib.parse.quote(br, safe="")), token)
            return {"type": "commit", "name": br, "commit_sha": c.get("sha", ""), "auto_rule": "default_branch_head"}
        except Exception as e:
            raise RuntimeError("REF_AUTO_RESOLVE_FAILED:%s" % e)
    # explicit tag/branch/commit: GitHub commits endpoint resolves all of them
    try:
        c, _ = _api_json("/repos/%s/commits/%s" % (repo, urllib.parse.quote(str(ref), safe="")), token)
        sha = c.get("sha")
        if not sha:
            raise RuntimeError("REF_NOT_RESOLVED")
        rtype = "tag" if not re.fullmatch(r"[0-9a-fA-F]{40}", str(ref)) else "commit"
        return {"type": rtype, "name": str(ref), "commit_sha": sha, "auto_rule": "explicit_ref"}
    except Exception as e:
        raise RuntimeError("REF_RESOLVE_FAILED:%s:%s" % (ref, e))


def _safe_member_path(name):
    """Return repo-relative safe path from a tarball member, or None if unsafe."""
    n = (name or "").replace("\\", "/")
    if n.startswith("/") or re.match(r"^[A-Za-z]:", n):
        return None
    parts = [p for p in n.split("/") if p not in ("", ".")]
    if any(p == ".." for p in parts):
        return None
    if not parts:
        return None
    # strip single top-level GitHub archive directory (repo-sha/)
    if len(parts) >= 2 and re.match(r"^.+-[0-9a-f]{7,40}$", parts[0]):
        parts = parts[1:]
    if not parts:
        return None
    return "/".join(parts)


def _is_binary_bytes(data, path=""):
    ext = os.path.splitext((path or "").lower())[1]
    if ext in BINARY_EXT:
        return True
    return b"\x00" in data[:4096]


def _extract_tarball(data, files_dir, max_bytes=MAX_TARBALL_BYTES, max_blobs=MAX_BLOBS, max_text=5 * 1024 * 1024):
    """Safely extract text members; return (files, binary, skipped, reasons, truncated)."""
    files, binary, skipped, reasons = [], [], [], []
    truncated = False
    if len(data) > max_bytes:
        return files, binary, skipped, ["tarball_bytes_exceeded"], True
    try:
        tf = tarfile.open(fileobj=io.BytesIO(data), mode="r:gz")
    except Exception as e:
        return files, binary, skipped, ["tarball_open_failed:" + type(e).__name__], True
    n = 0
    with tf:
        for m in tf.getmembers():
            if m.isdir():
                continue
            n += 1
            if n > max_blobs:
                truncated = True
                reasons.append("blob_cap_exceeded")
                break
            rel = _safe_member_path(m.name)
            if rel is None:
                skipped.append({"path": m.name[:200], "reason": "unsafe_path"})
                continue
            if m.issym() or m.islnk() or not m.isfile():
                skipped.append({"path": rel, "reason": "link_or_special_member"})
                continue
            if m.size > max_text:
                skipped.append({"path": rel, "reason": "file_too_large_for_text_scan"})
                truncated = True
                reasons.append("text_file_cap_exceeded:" + rel)
                continue
            try:
                f = tf.extractfile(m)
                content = f.read() if f else b""
            except Exception:
                skipped.append({"path": rel, "reason": "read_failed"})
                truncated = True
                reasons.append("member_read_failed:" + rel)
                continue
            if _is_binary_bytes(content, rel):
                binary.append({"path": rel, "sha256": _sha(content), "bytes": len(content)})
                continue
            dest = files_dir / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(content)
            files.append({"path": rel, "sha256": _sha(content), "bytes": len(content),
                          "source": "tarball", "binary": False})
    files.sort(key=lambda x: x["path"])
    binary.sort(key=lambda x: x["path"])
    if not files and not binary:
        reasons.append("tarball_empty")
        truncated = True
    return files, binary, skipped, sorted(set(reasons)), truncated


def _whitelist_paths(tree_paths, rules, cap=MAX_WHITELIST_FILES):
    excluded = set(x.lower() for x in (rules.get("excluded_dirs") or []))
    src_ext = set(rules.get("source_extensions") or [])
    cfg_ext = set(rules.get("config_extensions") or [])
    eval_pats = rules.get("eval_path_patterns") or []
    name_re = re.compile(
        r"^(readme.*|licen[cs]e.*|copying.*|notice.*|security\.md|codeowners|contributing.*|cla.*|"
        r"pyproject\.toml|setup\.py|setup\.cfg|package\.json|requirements.*\.txt|environment.*\.ya?ml|"
        r"dockerfile.*|containerfile.*|(docker-)?compose.*\.ya?ml|\.python-version|\.nvmrc|"
        r"\.env\.(example|sample|template)|changelog.*|config[^/]*\.(json|ya?ml|toml))$", re.I)

    def kind_priority(p):
        low = p.lower()
        parts = low.split("/")
        base = parts[-1]
        if any(x in excluded for x in parts[:-1]):
            return None
        if base == "security.md" and (len(parts) == 1 or parts[0] in (".github", "docs")):
            return 0
        if name_re.match(base) and not any(x in excluded for x in parts[:-1]):
            return 0
        if any(re.search(pat, low) for pat in eval_pats):
            return 1
        ext = os.path.splitext(base)[1]
        if ext in src_ext:
            return 2
        if ext in cfg_ext or base in rules.get("config_basenames", []):
            return 3
        return None

    cands = []
    for p in tree_paths:
        pr = kind_priority(p)
        if pr is None:
            continue
        if os.path.splitext(p.lower())[1] in BINARY_EXT:
            continue
        cands.append((pr, p))
    cands.sort(key=lambda x: (x[0], x[1]))
    truncated = len(cands) > cap
    return [p for _, p in cands[:cap]], truncated


def _fetch_whitelist(repo, sha, tree_paths, files_dir, token, rules, limit=MAX_WHITELIST_FILES):
    paths, truncated = _whitelist_paths(tree_paths, rules, limit)
    files, skipped, reasons = [], [], []
    for p in paths:
        try:
            blob, _ = _api_json("/repos/%s/contents/%s?ref=%s" % (repo, urllib.parse.quote(p, safe=""), sha), token)
            if not isinstance(blob, dict) or blob.get("type") != "file":
                skipped.append({"path": p, "reason": "not_a_file"})
                continue
            size = int(blob.get("size") or 0)
            if size > MAX_WHITELIST_FILE_BYTES:
                skipped.append({"path": p, "reason": "file_too_large"})
                truncated = True
                reasons.append("whitelist_file_too_large:" + p)
                continue
            raw = base64.b64decode(blob.get("content") or "") if blob.get("encoding") == "base64" else (blob.get("content") or "").encode("utf-8")
            if _is_binary_bytes(raw, p):
                skipped.append({"path": p, "reason": "binary"})
                continue
            rel = _safe_member_path(p)
            if not rel:
                skipped.append({"path": p, "reason": "unsafe_path"})
                continue
            dest = files_dir / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(raw)
            files.append({"path": rel, "sha256": _sha(raw), "bytes": len(raw),
                          "source": "whitelist_api", "binary": False})
        except Exception as e:
            skipped.append({"path": p, "reason": "fetch_failed:" + type(e).__name__})
            truncated = True
            reasons.append("whitelist_fetch_failed:" + p)
    files.sort(key=lambda x: x["path"])
    return files, skipped, sorted(set(reasons)), truncated


def _parse_link_next(headers):
    link = ""
    for k, v in headers.items():
        if k.lower() == "link":
            link = v
            break
    return 'rel="next"' in link or "rel='next'" in link


def _fetch_issues(repo, token, max_pages=MAX_ISSUE_PAGES):
    items, excluded, pages = [], 0, 0
    truncated = False
    for page in range(1, max_pages + 1):
        data, headers = _api_json("/repos/%s/issues?state=open&per_page=100&page=%d" % (repo, page), token)
        pages = page
        if not isinstance(data, list):
            raise RuntimeError("issues_not_list")
        for it in data:
            if isinstance(it, dict) and ("pull_request" in it or "merged_at" in it and "pull_request" in it):
                excluded += 1
                continue
            items.append(it)
        if len(data) < 100:
            break
        if page == max_pages:
            truncated = True
    return items, excluded, truncated, pages


def _fetch_releases(repo, token, limit=MAX_RELEASES):
    data, headers = _api_json("/repos/%s/releases?per_page=100&page=1" % repo, token)
    if not isinstance(data, list):
        raise RuntimeError("releases_not_list")
    trunc = len(data) >= limit and _parse_link_next(headers)
    return data[:limit], bool(trunc)


def collect(snapshot_dir, ref=None, rules_path=None, token=None, max_bytes=MAX_TARBALL_BYTES, max_blobs=MAX_BLOBS):
    snap = Path(snapshot_dir)
    meta = json.loads((snap / "meta.json").read_text(encoding="utf-8"))
    snap_txt = {}
    for line in (snap / "snapshot.txt").read_text(encoding="utf-8").splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            snap_txt[k.strip()] = v.strip()
    repo = meta["full_name"]
    as_of = snap_txt.get("as_of") or time.strftime("%Y-%m-%d", time.gmtime())
    fallback_sha = snap_txt.get("head_sha") or (json.loads((snap / "head.json").read_text(encoding="utf-8")).get("sha") if (snap / "head.json").exists() else "")
    rules = json.loads(Path(rules_path or RULES_PATH).read_text(encoding="utf-8"))
    token = token if token is not None else _gh_token()
    resolved = _resolve_ref(repo, ref, token, fallback_sha)
    sha = resolved.get("commit_sha")
    if not sha:
        raise RuntimeError("EMPTY_COMMIT_SHA")
    ss = snap / "selection_snapshot"
    if ss.exists():
        shutil.rmtree(ss)
    tmp = snap / ".selection_snapshot.tmp"
    if tmp.exists():
        shutil.rmtree(tmp)
    (tmp / "files").mkdir(parents=True)
    (tmp / "api").mkdir(parents=True)
    reasons = []
    files, binary, skipped = [], [], []
    mode = "tarball"
    tarball_ok = False
    tarball_data = b""
    try:
        url = "https://codeload.github.com/%s/tar.gz/%s" % (repo, sha)
        status, headers, tarball_data = _request(url, token, accept="application/gzip", timeout=120, max_bytes=max_bytes)
        t_files, t_binary, t_skipped, t_reasons, t_trunc = _extract_tarball(tarball_data, tmp / "files", max_bytes, max_blobs)
        if t_trunc or not t_files:
            reasons.extend(t_reasons or ["tarball_incomplete"])
        else:
            files, binary, skipped = t_files, t_binary, t_skipped
            tarball_ok = True
    except Exception as e:
        reasons.append("tarball_failed:" + str(e)[:120])
    if not tarball_ok:
        mode = "whitelist"
        try:
            tree, _ = _api_json("/repos/%s/git/trees/%s?recursive=1" % (repo, sha), token)
            if tree.get("truncated"):
                reasons.append("tree_truncated")
            tree_paths = [x["path"] for x in (tree.get("tree") or []) if x.get("type") == "blob"]
            (tmp / "files").mkdir(parents=True, exist_ok=True)
            for p in list((tmp / "files").glob("*")):
                if p.is_dir():
                    shutil.rmtree(p, ignore_errors=True)
                else:
                    p.unlink(missing_ok=True)
            files, skipped, w_reasons, w_trunc = _fetch_whitelist(repo, sha, tree_paths, tmp / "files", token, rules)
            reasons.extend(w_reasons)
            if w_trunc:
                reasons.append("whitelist_cap_or_fetch_truncated")
        except Exception as e:
            reasons.append("whitelist_failed:" + str(e)[:120])
            files = []
    # API datasets (issues / releases)
    issue_status = "ok"
    try:
        issues, excluded_prs, issue_trunc, pages = _fetch_issues(repo, token)
        issue_stats = {"status": "ok", "scanned": len(issues),
                       "total_count": len(issues) if not issue_trunc else None,
                       "truncated": bool(issue_trunc), "excluded_pulls": excluded_prs,
                       "pages": pages, "path": "selection_snapshot/api/issues_open.json"}
        (tmp / "api" / "issues_open.json").write_text(json.dumps(issues, ensure_ascii=False, indent=2), encoding="utf-8")
        if issue_trunc:
            reasons.append("issues_paginated_cap")
    except Exception as e:
        issue_status = "unavailable"
        issue_stats = {"status": "unavailable", "scanned": 0, "total_count": None, "truncated": True,
                       "excluded_pulls": 0, "error": str(e)[:160],
                       "path": "selection_snapshot/api/issues_open.json"}
        (tmp / "api" / "issues_open.json").write_text("[]\n", encoding="utf-8")
        reasons.append("issues_api_failed:" + str(e)[:100])
    release_status = "ok"
    try:
        releases, rel_trunc = _fetch_releases(repo, token)
        rel_stats = {"status": "ok", "scanned": len(releases),
                     "total_count": len(releases) if not rel_trunc else None,
                     "truncated": bool(rel_trunc), "path": "selection_snapshot/api/releases_window.json"}
        (tmp / "api" / "releases_window.json").write_text(json.dumps(releases, ensure_ascii=False, indent=2), encoding="utf-8")
        if rel_trunc:
            reasons.append("releases_window_truncated")
    except Exception as e:
        release_status = "unavailable"
        rel_stats = {"status": "unavailable", "scanned": 0, "total_count": None, "truncated": True,
                     "error": str(e)[:160], "path": "selection_snapshot/api/releases_window.json"}
        (tmp / "api" / "releases_window.json").write_text("[]\n", encoding="utf-8")
        reasons.append("releases_api_failed:" + str(e)[:100])
    reasons = sorted(set(reasons))
    full = bool(tarball_ok and issue_status == "ok" and release_status == "ok" and not reasons and not issue_stats["truncated"] and not rel_stats["truncated"])
    completeness = "full" if full else ("partial" if (files or not reasons or True) else "partial")
    history = {}
    hist_path = snap / "selection_history.jsonl"
    if hist_path.exists():
        try:
            lines = hist_path.read_text(encoding="utf-8").splitlines()
            if lines:
                history = json.loads(lines[-1])
        except Exception:
            history = {}
    manifest = {
        "schema_version": "selection_snapshot.v1",
        "repo": repo,
        "head_sha": sha,
        "as_of": as_of,
        "snapshot_id": "S%s-%s-%s" % (as_of.replace("-", ""), sha[:8], mode),
        "completeness": completeness,
        "collected_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "source": {"mode": mode, "ref_type": resolved.get("type"), "ref_name": resolved.get("name"),
                   "commit_sha": sha, "auto_rule": resolved.get("auto_rule", ""),
                   "tarball_sha256": _sha(tarball_data) if tarball_data else None},
        "limits": {"max_tarball_bytes": max_bytes, "max_blobs": max_blobs,
                   "max_issue_pages": MAX_ISSUE_PAGES, "max_releases": MAX_RELEASES,
                   "max_whitelist_files": MAX_WHITELIST_FILES,
                   "max_whitelist_file_bytes": MAX_WHITELIST_FILE_BYTES},
        "files": files,
        "binary_files": binary,
        "skipped": skipped,
        "truncated": completeness != "full",
        "truncation_reasons": reasons,
        "api": {"issues": issue_stats, "releases": rel_stats},
        "searched_scope": ["selection_snapshot/manifest.json", "selection_snapshot/files", "selection_snapshot/api"],
        "update": {"previous": history or None},
    }
    (tmp / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    shutil.move(str(tmp), str(ss))
    with hist_path.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"snapshot_id": manifest["snapshot_id"], "ref_type": manifest["source"]["ref_type"],
                            "ref_name": manifest["source"]["ref_name"], "commit_sha": sha,
                            "completeness": completeness, "collected_at": manifest["collected_at"]},
                           ensure_ascii=False) + "\n")
    return manifest


def selftest():
    checks = []

    def ck(name, ok, detail=""):
        checks.append((name, bool(ok), detail))

    # safe path handling
    ck("strip github top-level prefix", _safe_member_path("repo-abcdef1/README.md") == "README.md")
    ck("reject absolute path", _safe_member_path("/etc/passwd") is None)
    ck("reject traversal", _safe_member_path("repo-abcdef1/../../evil.txt") is None)
    ck("reject windows drive", _safe_member_path("C" + ":" + "/evil.txt") is None)
    ck("binary detection", _is_binary_bytes(b"\x00\x01\x02", "data.bin") and not _is_binary_bytes(b"# Title\n", "README.md"))
    tmp = Path(tempfile.mkdtemp(prefix="collect-selection-selftest-"))
    try:
        # build a synthetic tar.gz in memory with safe file, binary file, symlink, traversal member
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w:gz") as tf:
            def add_file(name, data):
                ti = tarfile.TarInfo(name)
                ti.size = len(data)
                ti.mode = 0o644
                tf.addfile(ti, io.BytesIO(data))
            add_file("repo-deadbee/README.md", b"# Demo\n")
            add_file("repo-deadbee/src/app.py", b"def run():\n    return 1\n")
            add_file("repo-deadbee/logo.png", b"\x89PNG\r\n\x1a\n" + b"\x00" * 8)
            ti = tarfile.TarInfo("repo-deadbee/link")
            ti.type = tarfile.SYMTYPE
            ti.linkname = "/etc/passwd"
            tf.addfile(ti)
            add_file("repo-deadbee/../evil.txt", b"bad")
        tgz = buf.getvalue()
        out = tmp / "files"
        out.mkdir()
        files, binary, skipped, reasons, trunc = _extract_tarball(tgz, out, max_blobs=100)
        paths = {f["path"] for f in files}
        ck("extract safe text files", paths == {"README.md", "src/app.py"}, str(paths))
        ck("binary registered not extracted", any(b["path"] == "logo.png" for b in binary) and not (out / "logo.png").exists())
        ck("symlink/traversal skipped", len(skipped) >= 2 and not (tmp / "evil.txt").exists())
        ck("extraction complete not truncated", trunc is False, str(reasons))
        # size cap / truncation
        f2, b2, s2, r2, t2 = _extract_tarball(tgz, tmp / "files2", max_blobs=1)
        ck("blob cap triggers truncation", t2 is True and any("blob_cap" in x for x in r2), str(r2))
        # whitelist selection
        rules = json.loads(RULES_PATH.read_text(encoding="utf-8"))
        wl, wt = _whitelist_paths(["README.md", "src/a.py", "evals/run.py", "node_modules/x/a.js", "logo.png"], rules)
        ck("whitelist includes docs/eval/source and excludes vendor/binary",
           "README.md" in wl and "evals/run.py" in wl and "src/a.py" in wl and not any("node_modules" in x or x.endswith(".png") for x in wl), str(wl))
        # ref resolver fail-closed without touching the network (monkeypatch API helper)
        global _api_json
        orig_api = _api_json
        try:
            def _offline_api(*a, **k):
                raise RuntimeError("OFFLINE_TEST")
            _api_json = _offline_api
            try:
                _resolve_ref("a/b", "missing", "", "a" * 40)
                ck("ref resolver fails closed offline", False, "did not raise")
            except Exception as e:
                ck("ref resolver fails closed offline", "REF_RESOLVE_FAILED" in str(e), str(e)[:80])
        finally:
            _api_json = orig_api
        # explicit no-network behaviour of selftest: all checks stay local
        ck("manual ref fallback stays pinned", _resolve_ref("a/b", None, "", "d" * 40).get("commit_sha") == "d" * 40)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    passed = sum(1 for _, ok, _ in checks if ok)
    for name, ok, detail in checks:
        print("[%s] %s%s" % ("PASS" if ok else "FAIL", name, (" | " + detail) if detail and not ok else ""))
    print("SELFTEST: %s (%d/%d)" % ("PASS" if passed == len(checks) else "FAIL", passed, len(checks)))
    return 0 if passed == len(checks) else 1


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="Read-only GitHub selection evidence collector.")
    ap.add_argument("snapshot_dir", nargs="?")
    ap.add_argument("--ref", default=None, help="auto | tag | commit; omitted keeps pinned snapshot head")
    ap.add_argument("--rules", default=str(RULES_PATH))
    ap.add_argument("--max-bytes", type=int, default=MAX_TARBALL_BYTES)
    ap.add_argument("--max-blobs", type=int, default=MAX_BLOBS)
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    if not args.snapshot_dir:
        ap.print_help()
        return 2
    try:
        manifest = collect(args.snapshot_dir, ref=args.ref, rules_path=args.rules,
                           max_bytes=args.max_bytes, max_blobs=args.max_blobs)
    except Exception as e:
        print("COLLECT_SELECTION: FAILED " + str(e)[:300])
        return 1
    print("COLLECT_SELECTION: %s completeness=%s mode=%s files=%d skipped=%d issues_truncated=%s releases_truncated=%s ref=%s@%s" % (
        manifest["snapshot_id"], manifest["completeness"], manifest["source"]["mode"],
        len(manifest["files"]), len(manifest["skipped"]),
        manifest["api"]["issues"].get("truncated"), manifest["api"]["releases"].get("truncated"),
        manifest["source"]["ref_name"], manifest["source"]["commit_sha"][:12]))
    return 0 if manifest["completeness"] == "full" else 3


if __name__ == "__main__":
    sys.exit(main())
