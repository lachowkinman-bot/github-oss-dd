# -*- coding: utf-8 -*-
"""
collect_meta.py — github-oss-dd 阶段 0-1 元数据采集（可复用脚本）。

用法: python -I collect_meta.py <owner/repo> [--out <快照目录>] [--as-of YYYY-MM-DD]
产出: <out>/<owner>__<repo>/ 下 meta.json / commits.json / tree.json / releases.json /
      issues.json + snapshot.txt（HEAD sha、as_of、采集时间）。已存在的文件跳过（断点续跑）。
认证: gh auth token（gh CLI 已登录）。所有请求带 User-Agent。
"""
import os
import re
import sys
import json
import argparse
import datetime
import subprocess
import urllib.request

sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def gh_token():
    try:
        r = subprocess.run(["gh", "auth", "token"], capture_output=True,
                           text=True, timeout=15)
        return r.stdout.strip() if r.returncode == 0 else ""
    except Exception:
        return ""  # gh 缺失/未登录 → 匿名降级（collect_meta 会打印 WARN）


def api(path, token, raw=False):
    url = f"https://api.github.com{path}"
    req = urllib.request.Request(url, headers={
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token}" if token else "",
        "User-Agent": "github-oss-dd-collector"})
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = resp.read()
    except urllib.error.HTTPError as e:
        if e.code in (403, 429):
            raise RuntimeError(
                "RATE_LIMIT_ANONYMOUS: 匿名配额(60/h)已耗尽——请通过 `gh auth login` "
                "或环境变量 GH_TOKEN 提供凭证后重跑（档3 离线则只用已有快照）") from e
        if e.code == 404:
            raise RuntimeError(f"HTTP_404: {path}（仓库不存在/私有/改名）") from e
        raise RuntimeError(f"HTTP_{e.code}: {e.reason} on {path}") from e
    except urllib.error.URLError as e:
        raise RuntimeError(
            f"NETWORK_UNREACHABLE: {e.reason}——网络不可达时为档3 离线模式，"
            "只能基于已有快照目录继续分析") from e
    return data if raw else json.loads(data)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("repo", help="owner/repo")
    ap.add_argument("--out", default=".")
    ap.add_argument("--as-of", default=datetime.datetime.now(
        datetime.timezone.utc).strftime("%Y-%m-%d"))
    args = ap.parse_args()
    o, r = args.repo.split("/", 1)
    out = os.path.join(args.out, f"{o}__{r}")
    os.makedirs(out, exist_ok=True)
    token = gh_token()
    if not token:
        print("WARN: gh auth token 未取得，匿名配额 60/h")
    steps = [
        ("meta.json", f"/repos/{o}/{r}"),
        ("commits.json", f"/repos/{o}/{r}/commits?per_page=100"),
        ("releases.json", f"/repos/{o}/{r}/releases?per_page=20"),
        ("issues.json", f"/repos/{o}/{r}/issues?per_page=30&state=all"
                        f"&sort=comments&direction=desc"),
    ]
    head_sha = ""
    meta_path = os.path.join(out, "meta.json")
    if os.path.exists(meta_path):
        head_sha = (json.load(open(meta_path, encoding="utf-8"))
                    .get("default_branch", "main"))
    else:
        for name, path in steps[:1]:
            if os.path.exists(os.path.join(out, name)):
                continue
            d = api(path, token)
            json.dump(d, open(os.path.join(out, name), "w", encoding="utf-8"),
                      ensure_ascii=False)
            head_sha = d.get("default_branch", "main")
    try:
        head = api(f"/repos/{o}/{r}/commits/{head_sha or 'main'}", token)
    except RuntimeError as e:
        print(f"DEGRADED: {e}")
        sys.exit(3)
    head_sha = head.get("sha", "")
    json.dump(head, open(os.path.join(out, "head.json"), "w",
                         encoding="utf-8"), ensure_ascii=False)
    steps += [
        ("tree.json", f"/repos/{o}/{r}/git/trees/{head_sha}?recursive=1"),
    ]
    done = 0
    for name, path in steps:
        fp = os.path.join(out, name)
        if os.path.exists(fp):
            done += 1
            continue
        try:
            d = api(path, token)
            json.dump(d, open(fp, "w", encoding="utf-8"), ensure_ascii=False)
            done += 1
        except RuntimeError as e:
            print(f"DEGRADED {name}: {e}", flush=True)
            if "RATE_LIMIT" in str(e) or "NETWORK" in str(e):
                sys.exit(3)
        except Exception as e:
            print(f"FAIL {name}: {type(e).__name__}", flush=True)
    with open(os.path.join(out, "snapshot.txt"), "w", encoding="utf-8") as f:
        f.write(f"repo={args.repo}\nhead_sha={head_sha}\nas_of={args.as_of}\n"
                f"collected_at={datetime.datetime.now(datetime.timezone.utc).isoformat()}\n")
    print(f"snapshot: {out} ({done}/{len(steps)} endpoints, head={head_sha[:12]})")


if __name__ == "__main__":
    main()
