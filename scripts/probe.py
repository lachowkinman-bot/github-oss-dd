# -*- coding: utf-8 -*-
"""
probe.py — github-oss-dd 启动能力探测（v1.0，可移植性加固 A2）。

读取同目录上级 SKILL.md frontmatter 的 metadata 声明（requires.bins / requires.anyBins /
requires.env / optional.bins / optional.env），逐项探测：
  二进制 → shutil.which；环境变量 → 只查存在性（绝不回显值）；
  网络端点 → socket 连接（3s 超时）；凭证 → gh auth status 只判成败。
输出结构化 JSON：available / missing_required / missing_optional / degraded_paths /
blocking / credential（类型与状态，无内容）。结果缓存（TTL 600s，同一会话不重复探测）。
退出码：0 可继续（含降级）；1 blocking（必需项缺失）。
"""
import os
import re
import sys
import json
import shutil
import socket
import hashlib
import argparse
import subprocess
import tempfile
import time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL_MD = os.path.join(SKILL_DIR, "SKILL.md")
CACHE_TTL = 600
ENDPOINTS = ["api.github.com", "codeload.github.com", "star-history.com"]
CRED_PROBE = ["gh"]


def parse_metadata():
    """从 SKILL.md frontmatter 提取 metadata（受控子集，正则解析）。"""
    t = open(SKILL_MD, encoding="utf-8").read()
    fm = t.split("---")[1] if t.startswith("---") else ""
    m = {"requires": {"bins": [], "anyBins": [], "env": []},
         "optional": {"bins": [], "env": []}}
    sec = None
    key = None
    for line in fm.splitlines():
        if re.match(r"^metadata:\s*$", line):
            sec = "metadata"
            continue
        if sec == "metadata":
            if re.match(r"^\s{2}requires:\s*$", line):
                key = "requires"
                continue
            if re.match(r"^\s{2}optional:\s*$", line):
                key = "optional"
                continue
            mb = re.match(r"^\s{4}(bins|anyBins|env):\s*\[(.*)\]\s*$", line)
            if mb and key:
                items = [x.strip() for x in mb.group(2).split(",") if x.strip()]
                m[key][mb.group(1)] = items
            if re.match(r"^\S", line):
                sec, key = None, None
    return m


def net_ok(host, timeout=3):
    try:
        socket.create_connection((host, 443), timeout=timeout).close()
        return True
    except OSError:
        return False


def gh_cred_state():
    gh = shutil.which("gh")
    if not gh:
        return "gh_absent"
    try:
        r = subprocess.run([gh, "auth", "status"], capture_output=True,
                           text=True, encoding="utf-8", errors="replace",
                           timeout=15)
        if r.returncode == 0 and "Logged in" in (r.stdout + r.stderr):
            return "available"
        return "not_logged_in"
    except Exception:
        return "probe_error"


def probe(force=False):
    # 缓存键 = 技能目录 + PATH 摘要：不同环境（如剥离 PATH 的降级测试）互不污染
    env_digest = hashlib.sha256(
        (SKILL_DIR + "|" + os.environ.get("PATH", "")).encode()).hexdigest()[:12]
    cache = os.path.join(tempfile.gettempdir(),
                         "github-oss-dd-probe-" + env_digest + ".json")
    if not force and os.path.exists(cache):
        try:
            c = json.load(open(cache, encoding="utf-8"))
            if time.time() - c.get("_ts", 0) < CACHE_TTL:
                return c, True
        except (json.JSONDecodeError, OSError):
            pass
    meta = parse_metadata()
    avail, miss_req, miss_opt, degraded = {}, [], [], []
    for b in meta["requires"]["bins"]:
        ok = bool(shutil.which(b)) or (b == "python3" and sys.version_info >= (3, 10))
        avail[f"bin:{b}"] = ok
        if not ok:
            miss_req.append(f"bin:{b}")
    any_ok = []
    for b in meta["requires"]["anyBins"]:
        ok = bool(shutil.which(b))
        avail[f"bin:{b}(any)"] = ok
        if ok:
            any_ok.append(b)
    if meta["requires"]["anyBins"] and not any_ok:
        miss_req.append("anyBins:" + "|".join(meta["requires"]["anyBins"]))
    for e in meta["requires"]["env"]:
        ok = e in os.environ
        avail[f"env:{e}"] = ok
        if not ok:
            miss_req.append(f"env:{e}")
    for b in meta["optional"]["bins"]:
        ok = bool(shutil.which(b))
        avail[f"bin:{b}(opt)"] = ok
        if not ok:
            miss_opt.append(f"bin:{b}")
    for e in meta["optional"]["env"]:
        avail[f"env:{e}(opt)"] = e in os.environ
        if e not in os.environ:
            miss_opt.append(f"env:{e}")
    for h in ENDPOINTS:
        ok = net_ok(h)
        avail[f"net:{h}"] = ok
        if not ok and h == "api.github.com":
            miss_req.append(f"net:{h}")
    cred = gh_cred_state()
    avail["credential:gh"] = cred == "available"
    # 降级路径说明
    if "bin:gh" in avail and not avail["bin:gh"]:
        degraded.append("gh 缺失 → 匿名 API 60/h（单仓可行，批量限流）；凭证可改用 env:GH_TOKEN")
    if "env:GH_TOKEN(opt)" in avail and not avail["env:GH_TOKEN(opt)"]:
        degraded.append("GH_TOKEN 未设置 → 若 gh keyring 已登录则无影响，否则同上")
    if "bin:browser-use(opt)" in avail and not avail["bin:browser-use(opt)"]:
        degraded.append("browser-use 缺失 → star-history 渲染与 GitHub UI 页面核查不可，"
                        "标注 NOT_COLLECTED（commit 交叉替代）")
    if "bin:opencode(opt)" in avail and not avail["bin:opencode(opt)"]:
        degraded.append("opencode 缺失 → 独立模型审计不可用；降级为确定性自审（自审·未达独立审计强度），"
                        "不得伪造独立模型 PASS")
    if not avail.get("net:api.github.com"):
        degraded.append("api.github.com 不可达 → 档3 离线：仅基于已有快照目录继续")
    blocking = miss_req.copy()
    out = {"rules_version": "v4.1", "skill": "github-oss-dd",
           "available": avail, "missing_required": miss_req,
           "missing_optional": miss_opt, "degraded_paths": degraded,
           "blocking": blocking, "credential": {"gh": cred,
           "env_token": bool(os.environ.get("GH_TOKEN")
                             or os.environ.get("GITHUB_TOKEN"))},
           "_ts": time.time()}
    try:
        json.dump(out, open(cache, "w", encoding="utf-8"), ensure_ascii=False)
    except OSError:
        pass
    return out, False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="忽略缓存重新探测")
    ap.add_argument("--json", action="store_true", help="只输出 JSON")
    args = ap.parse_args()
    out, cached = probe(force=args.force)
    out["cache"] = "hit" if cached else "fresh"
    if args.json:
        print(json.dumps(out, ensure_ascii=False, indent=1))
    else:
        print(f"cache={out.get('cache','fresh')}  "
              f"blocking={out['blocking'] or '无'}  "
              f"missing_optional={out['missing_optional'] or '无'}")
        if out["blocking"]:
            guide = []
            for b in out["blocking"]:
                if str(b).startswith("anyBins:"):
                    guide.append("安装 GitHub CLI（winget install GitHub.cli 或 "
                                 "https://cli.github.com）或设置 GH_TOKEN 环境变量后重跑")
            if guide:
                print("  [补装指引] " + "；".join(guide))
        for d in out["degraded_paths"]:
            print(f"  [降级] {d}")
    sys.exit(1 if out["blocking"] else 0)


if __name__ == "__main__":
    main()
