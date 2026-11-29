# -*- coding: utf-8 -*-
"""
crosscheck.py — github-oss-dd 阶段 3 交叉验证矩阵的机械行（脚本化）。

用法: python -I crosscheck.py <快照目录>
输入: collect_meta.py 产物（meta/commits/issues/releases JSON）+ static_scan.py 的
      scan.json（如存在，读取 license_cross 与 180 天窗口数值，不重算）。
输出: <快照目录>/cross.json —— 交叉验证矩阵每行的机械判定结果 + 阈值引用。
阈值对应 references/validation-rules.md §4（现为维护文档，判定标准已脚本化于此）。
"""
import os
import re
import sys
import json
import argparse
import datetime
import statistics

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BOT = re.compile(r"(bot|\[bot\]|dependabot|renovate|github-actions)", re.IGNORECASE)


def load(fp):
    return json.load(open(fp, encoding="utf-8"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("snapshot_dir")
    args = ap.parse_args()
    d = args.snapshot_dir
    meta = load(os.path.join(d, "meta.json"))
    commits = load(os.path.join(d, "commits.json"))
    issues = load(os.path.join(d, "issues.json"))
    releases = load(os.path.join(d, "releases.json"))
    snap = dict(l.strip().split("=", 1)
                for l in open(os.path.join(d, "snapshot.txt"), encoding="utf-8")
                if "=" in l)
    as_of = datetime.date.fromisoformat(snap.get("as_of", datetime.date.today().isoformat()))
    scan = {}
    sp = os.path.join(d, "scan.json")
    if os.path.exists(sp):
        scan = load(sp)
    stars = meta.get("stargazers_count") or 0
    forks = meta.get("forks_count") or 0
    # 行1 star×commit
    n180 = scan.get("commits_180d_nonbot")
    if n180 is None:
        n180 = sum(1 for c in commits
                   if not BOT.search(((c.get("author") or {}).get("login") or ""))
                   and ((c.get("commit") or {}).get("author") or {}).get("date", "")[:10]
                   >= (as_of - datetime.timedelta(days=180)).isoformat())
    growth_candidate = stars >= 5000 and n180 < 10
    x1 = {"rule": "star×commit", "stars": stars, "commits_180d_nonbot": n180,
          "verdict": "anomaly_candidate(needs_time_series)" if growth_candidate
                     else "consistent",
          "threshold": "stars≥5000 且 180天提交<10 → 异常候选（需时间序列佐证）"}
    # 行2 fork×commit
    ratio = round(forks / max(stars, 1), 3)
    x2 = {"rule": "fork×commit", "fork_star_ratio": ratio,
          "verdict": "甄别候选（自部署模式或刷量，需 commit/时间序列区分）"
                     if ratio > 0.5 else "normal_range",
          "threshold": ">0.5 → 甄别候选；仅候选不定论"}
    # 行3 维护者×响应
    resp_days = []
    open_stale = 0
    for i in issues:
        created = (i.get("created_at") or "")[:10]
        closed = (i.get("closed_at") or "")[:10]
        if i.get("state") == "closed" and created and closed:
            try:
                dd = (datetime.date.fromisoformat(closed)
                      - datetime.date.fromisoformat(created)).days
                if dd >= 0:
                    resp_days.append(dd)
            except ValueError:
                pass
        if i.get("state") == "open" and created and \
                (as_of - datetime.date.fromisoformat(created)).days > 30 \
                and not (i.get("comments") or 0):
            open_stale += 1
    median_resp = statistics.median(resp_days) if resp_days else None
    x3 = {"rule": "维护者×响应", "closed_issue_median_days": median_resp,
          "open_issues_no_reply_over_30d": open_stale,
          "verdict": "response_slow_candidate" if (median_resp is not None
                     and median_resp > 30) or open_stale > 3 else "healthy_or_sampled",
          "threshold": "中位 >30 天或 stale>3 → 黄旗候选"}
    # 行4 release×commit 时间线
    last_rel = releases[0].get("published_at", "")[:10] if releases else ""
    last_commit = ""
    for c in commits:
        d8 = ((c.get("commit") or {}).get("author") or {}).get("date", "")[:10]
        if d8:
            last_commit = d8
            break
    drift = None
    if last_rel and last_commit:
        drift = abs((datetime.date.fromisoformat(last_commit)
                     - datetime.date.fromisoformat(last_rel)).days)
    x4 = {"rule": "release×commit", "latest_release": last_rel,
          "last_commit": last_commit, "drift_days": drift,
          "verdict": "timeline_mismatch_candidate" if drift and drift > 90
                     else "consistent",
          "threshold": ">90 天错位 → 发版纪律候选"}
    # 行5 README×代码（能力声明定位）：机械代理——README 是否宣称安装方式且存在入口/容器
    has_deploy = bool(scan.get("has_dockerfile")) or scan.get("releases_n", 0) > 0
    x5 = {"rule": "README×代码", "has_deploy_artifact": has_deploy,
          "note": "能力声明与实现的语义比对属 LLM 阶段；机械层仅确认部署产物存在性"}
    out = {"repo": meta.get("full_name"), "as_of": snap.get("as_of"),
           "cross": [x1, x2, x3, x4, x5]}
    json.dump(out, open(os.path.join(d, "cross.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    for x in out["cross"]:
        print(f"{x['rule']}: {x.get('verdict', '')}")


if __name__ == "__main__":
    main()
