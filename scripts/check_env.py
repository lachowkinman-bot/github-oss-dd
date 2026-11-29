# -*- coding: utf-8 -*-
"""
check_env.py — github-oss-dd 主机能力探测（可移植性声明的可执行版）。

用法: python -I scripts/check_env.py [--json]
输出: 探测结果清单（能力三档判定 + 凭证状态 + 缺失项的降级提示）。
退出码: 0=至少满足档2（API 可达）；1=仅档3（离线，只能用已有快照）。
探测是只读的：不写任何凭据、不打印任何密钥值。
"""
import os
import re
import sys
import json
import shutil
import subprocess
import urllib.request
import socket

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HOME_SKILL_HINT = os.path.expanduser(
    "~/.zcode/cli/plugins/cache/zcode-plugins-official")


def which(name):
    return shutil.which(name)


def probe_net(host, port=443, timeout=5):
    try:
        socket.create_connection((host, port), timeout=timeout).close()
        return True
    except OSError:
        return False


def gh_auth():
    gh = which("gh")
    if not gh:
        return "absent", ""
    try:
        r = subprocess.run([gh, "auth", "token"], capture_output=True,
                           text=True, timeout=15)
        if r.returncode == 0 and r.stdout.strip():
            return "authenticated", "gh keyring"
        st = subprocess.run([gh, "auth", "status"], capture_output=True,
                            text=True, timeout=15)
        return ("logged_out" if "not logged in" in (st.stderr or "").lower()
                else "unknown"), "gh keyring"
    except Exception as e:
        return "error", str(type(e).__name__)


def main():
    json_out = "--json" in sys.argv
    probes = {}
    # 二进制
    probes["python"] = {"present": True, "version": sys.version.split()[0],
                        "need": ">=3.10"}
    for b in ("gh", "git", "curl"):
        probes[b] = {"present": bool(which(b)),
                     "path": which(b) or "NOT_FOUND"}
    probes["7z"] = {"present": bool(which("7z") or which("7za")),
                    "note": "仅非 zip 归档需要"}
    # browser-use（ZCode 技能/插件形态，探测其宿主痕迹与命令）
    bu = bool(which("browser-use")) or os.path.isdir(
        os.path.join(HOME_SKILL_HINT)) or os.path.isdir(
        os.path.expanduser("~/.agents/skills/browser-use"))
    probes["browser-use"] = {"present": bu,
                             "note": "可选：star-history/GitHub UI 渲染类核查"}
    # 环境变量（只报存在性，不报值）
    probes["GH_TOKEN"] = {"present": bool(os.environ.get("GH_TOKEN"))}
    probes["GITHUB_TOKEN"] = {"present": bool(os.environ.get("GITHUB_TOKEN"))}
    probes["HTTPS_PROXY"] = {"present": bool(os.environ.get("HTTPS_PROXY"))}
    # 网络
    probes["net_api.github.com"] = {"reachable": probe_net("api.github.com")}
    probes["net_codeload.github.com"] = {"reachable": probe_net("codeload.github.com")}
    probes["net_star-history.com"] = {"reachable": probe_net("star-history.com")}
    # gh 登录态（类型，不带值）
    state, detail = gh_auth()
    probes["gh_auth"] = {"state": state, "via": detail}
    # 凭证来源判定
    has_token_env = bool(os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN"))
    cred = ("env(GH_TOKEN/GITHUB_TOKEN)" if has_token_env else
            "gh-keyring" if state == "authenticated" else "absent")
    # 三档判定
    api_ok = probes["net_api.github.com"]["reachable"] and (cred != "absent"
                                                            or True)  # 匿名也可
    tier = ("1-full" if (bu and cred != "absent") else
            "2-curl-anonymous" if probes["net_api.github.com"]["reachable"] else
            "3-offline")
    out = {"tier": tier, "credential_source": cred, "probes": probes,
           "degradation_notes": []}
    if cred == "absent":
        out["degradation_notes"].append(
            "无 GitHub 凭证：API 限流降为匿名 60/h——单仓尽调可行，批量尽调会被限流；"
            "请通过 gh auth login 或环境变量 GH_TOKEN 提供（不要把值写进任何文件）")
    if not probes["browser-use"]["present"]:
        out["degradation_notes"].append(
            "browser-use 不可用：star-history 时间序列与需要 JS 渲染的 GitHub UI "
            "页面将标注 NOT_COLLECTED（验证规则仍可用 API/commit 交叉完成）")
    if not probes["net_api.github.com"]["reachable"]:
        out["degradation_notes"].append(
            "api.github.com 不可达：离线模式——只能基于已有快照目录继续分析，"
            "无法采集新仓（输出须标注『离线模式：仅基于已有快照』）")
    if json_out:
        print(json.dumps(out, ensure_ascii=False, indent=1))
    else:
        print(f"能力档位: {tier}  凭证来源: {cred}")
        for k, v in probes.items():
            print(f"  {k}: {v}")
        for n in out["degradation_notes"]:
            print(f"  [降级] {n}")
    sys.exit(0 if probes["net_api.github.com"]["reachable"] else 1)


if __name__ == "__main__":
    main()
