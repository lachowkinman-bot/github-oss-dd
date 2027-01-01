# -*- coding: utf-8 -*-
"""workflow_review.py — deterministic workflow review / self-review gate (portable, stdlib-only).

Checks the seven governance loops of the github-oss-dd skill distribution and its
review artifacts. All checks are file/command based; no network, no LLM calls.

Usage:
  python -I scripts/workflow_review.py [--base <skill-or-project>] [--selftest]
"""
import argparse
import ast
import json
import os
import re
import shutil
import sys
import tempfile

REQUIRED_REFS = [
    "reuse-graph-contract.md", "full-catalog-relock-audit.md", "task-routing-token-policy.md",
    "script-manifests.md", "data-governance.md", "review-revision.md",
    "local-audit-no-third-party.md", "dd-issue-ledger.md", "selection-evidence.md", "report-contract.md",
    "iteration-rules.md", "workflow-governance.md", "portability.md",
]
REQUIRED_FILES = ["SKILL.md", "README.md", "README.zh-CN.md", "LICENSE", "NOTICE",
                  "assets/CHANGELOG.md", "assets/review-packet-template.md",
                  "assets/review-packet-v1.5.0.md", "assets/review-packet-v1.5.1.md",
                  "assets/review-packet-v1.6.0.md", "assets/iteration-review-v3-baseline.md",
                  "assets/iteration-review-v3-report.md", "assets/release-notes-v1.5.0.md",
                  "assets/release-notes-v1.5.1.md", "assets/iteration-review-v4-baseline.md",
                  "assets/iteration-review-v4-report.md", "assets/release-notes-v1.6.0.md",
                  "scripts/local_audit.py", "rules/local_audit_rules.json", "hooks/pre-commit",
                  "scripts/collect_selection.py", "scripts/selection_scan.py", "rules/selection_rules.json",
                  "assets/iteration-review-v5-baseline.md", "assets/iteration-review-v5-report.md",
                  "assets/review-packet-v1.7.0.md", "assets/release-notes-v1.7.0.md",
                  "assets/selection-pilot-review-template.md",
                  "scripts/report_compile.py", "rules/report_rules.json", "references/report-contract.md",
                  "assets/iteration-review-v6-baseline.md", "assets/iteration-review-v6-report.md",
                  "assets/review-packet-v1.8.0.md", "assets/release-notes-v1.8.0.md"]


def read(base, rel):
    p = os.path.join(base, rel)
    return open(p, encoding="utf-8", errors="ignore").read() if os.path.exists(p) else ""


def run_checks(base):
    checks = []

    def add(wid, name, errs):
        checks.append({"id": wid, "name": name, "ok": not errs, "errors": errs})

    # W01 触发与 evals 回归
    e1 = []
    cp = os.path.join(base, "evals", "cases.json")
    if not os.path.exists(cp):
        e1.append("evals/cases.json 缺失")
    else:
        try:
            c = json.load(open(cp, encoding="utf-8"))
            if int(len(c.get("cases", []))) < 112:
                e1.append("cases < 112")
            if int(len(c.get("trigger_phrases", []))) < 88:
                e1.append("trigger_phrases < 88")
            if not c.get("schema_version"):
                e1.append("schema_version 缺失")
        except Exception as e:
            e1.append("cases.json 解析失败: %s" % e)
    if not os.path.exists(os.path.join(base, "evals", "run_evals.py")):
        e1.append("evals/run_evals.py 缺失")
    add("W01", "触发与 evals 回归用例", e1)

    # W02 环境声明（含 opencode 可选依赖）
    e2 = []
    sk = read(base, "SKILL.md")
    if not re.search(r"optional:[\s\S]{0,400}?bins:\s*\[[^\]]*opencode", sk):
        e2.append("SKILL metadata optional.bins 缺 opencode")
    if "opencode" not in read(base, "scripts/probe.py"):
        e2.append("probe.py 缺 opencode 探测/降级")
    if "opencode" not in read(base, "references/portability.md"):
        e2.append("portability.md 缺 opencode")
    add("W02", "环境声明与可选依赖探测", e2)

    # W03 任务分级路由与 token 策略
    e3 = []
    rt = read(base, "references/task-routing-token-policy.md")
    for s in ["单仓快速", "单仓完整", "批量", "千仓全量", "审计降级阶梯", "deferred", "token"]:
        if s not in rt:
            e3.append("task-routing-token-policy.md 缺[%s]" % s)
    add("W03", "任务分级路由与 token 策略", e3)

    # W04 脚本 manifest 与 AST
    e4 = []
    man = read(base, "references/script-manifests.md")
    for s in ["输入", "输出", "适用任务", "版本", "测试用例", "benchmark", "失败回退", "任务路由"]:
        if s not in man:
            e4.append("manifest 缺字段[%s]" % s)
    sdir = os.path.join(base, "scripts")
    scripts = sorted(f for f in os.listdir(sdir) if f.endswith(".py")) if os.path.isdir(sdir) else []
    for f in scripts:
        if f not in man:
            e4.append("manifest 未登记 " + f)
        try:
            ast.parse(open(os.path.join(sdir, f), encoding="utf-8").read())
        except Exception as e:
            e4.append("AST 解析失败 %s: %s" % (f, e))
    add("W04", "可复用脚本 manifest 与语法", e4)

    # W05 数据治理
    e5 = []
    dg = read(base, "references/data-governance.md")
    for s in ["缓存", "索引", "增量", "快照", "迁移", "清理", "血缘", "回滚", "schema_version", "--base", "actions=0", "只读"]:
        if s not in dg:
            e5.append("data-governance.md 缺[%s]" % s)
    add("W05", "工作区数据治理契约", e5)

    # W06 review-revision 与自审阶梯
    e6 = []
    rev = read(base, "references/review-revision.md")
    tpl = read(base, "assets/review-packet-template.md")
    rd = read(base, "README.md")
    for s in ["自审（确定性）·未达独立审计强度", "独立模型审计", "workflow_review.py",
              "check_relock_deliverables.py", "eval_dd.py", "evals/run_evals.py"]:
        if s not in rev:
            e6.append("review-revision.md 缺[%s]" % s)
    for s in ["证据索引", "复现命令", "环境锁", "自动检查结果", "交叉评审记录", "抽样人工复核点", "已知风险", "修订记录"]:
        if s not in tpl:
            e6.append("review-packet-template.md 缺[%s]" % s)
    for fn in ("assets/review-packet-v1.5.0.md", "assets/review-packet-v1.5.1.md",
               "assets/review-packet-v1.6.0.md", "assets/review-packet-v1.7.0.md", "assets/review-packet-v1.8.0.md"):
        fp = os.path.join(base, fn)
        if not os.path.exists(fp):
            e6.append("缺少实际 review packet: " + fn)
            continue
        ptxt = open(fp, encoding="utf-8", errors="ignore").read()
        for s in ["证据索引", "复现命令", "环境锁", "自动检查结果", "交叉评审记录", "抽样人工复核点", "已知风险", "修订记录"]:
            if s not in ptxt:
                e6.append(fn + " 缺[" + s + "]")
        if re.search(r"<[^>]*(填写|样本|finding|版本|时间)[^>]*>", ptxt):
            e6.append(fn + " 仍有模板占位符")
    if "自审（确定性）·未达独立审计强度" not in rd:
        e6.append("README 缺自审降级口径")
    add("W06", "review-revision 与审计降级阶梯", e6)

    # W07 发布留痕与必需文件
    e7 = []
    for rel in REQUIRED_FILES + ["references/" + r for r in REQUIRED_REFS]:
        if not os.path.exists(os.path.join(base, rel)):
            e7.append("缺失 " + rel)
    ch = read(base, "assets/CHANGELOG.md")
    if any(x not in ch for x in ("## v1.5.1", "## v1.6.0", "## v1.7.0", "## v1.8.0")):
        e7.append("CHANGELOG 缺 v1.5.1/v1.6.0/v1.7.0/v1.8.0")
    if any(x not in rd for x in ("v1.5.1", "v1.6.0", "v1.7.0", "v1.8.0")):
        e7.append("README 缺 v1.5.1/v1.6.0/v1.7.0/v1.8.0")
    # host binding scan (exclude eval runner itself / package artifacts)
    pat = re.compile(r"(?<![A-Za-z])[A-Za-z]:[\\/]|[A-Za-z]\s*盘|" + "Baidu" + "Netdisk|Kin" + "man|AI\\+" + "时代")
    for dp, dn, fn in os.walk(base):
        dn[:] = [d for d in dn if d not in (".git", "data-test", "__pycache__")]
        for f in fn:
            if not f.endswith((".md", ".py", ".json", ".txt")):
                continue
            if f == "run_evals.py":
                continue
            fp = os.path.join(dp, f)
            try:
                txt = open(fp, encoding="utf-8", errors="ignore").read()
            except Exception:
                continue
            if pat.search(txt):
                e7.append("主机绑定残留 " + os.path.relpath(fp, base).replace("\\", "/"))
    add("W07", "发布留痕、契约文件与主机清洁", e7)
    return checks


def print_report(checks):
    for c in checks:
        print("[%s] %s %s %s" % ("PASS" if c["ok"] else "FAIL", c["id"], c["name"],
                                 ("errors=" + "; ".join(c["errors"][:4])) if c["errors"] else ""))
    passed = sum(1 for c in checks if c["ok"])
    ok = passed == len(checks)
    print("WORKFLOW_REVIEW: %s (%d/%d)" % ("PASS" if ok else "FAIL", passed, len(checks)))
    return 0 if ok else 1


def selftest():
    tmp = tempfile.mkdtemp(prefix="workflow-review-selftest-")
    results = []

    def w(rel, txt):
        p = os.path.join(tmp, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "w", encoding="utf-8").write(txt)

    try:
        w("SKILL.md", "---\nmetadata:\n  optional:\n    bins: [git, opencode]\n---\n")
        w("README.md", "v1.5.1 v1.6.0 v1.7.0 v1.8.0 自审（确定性）·未达独立审计强度\n")
        w("README.zh-CN.md", "v1.6.0 v1.7.0 v1.8.0\n")
        w("LICENSE", "Apache License 2.0\n")
        w("NOTICE", "github-oss-dd\n")
        w("assets/CHANGELOG.md", "## v1.5.1 — test\n## v1.6.0 — test\n## v1.7.0 — test\n## v1.8.0 — test\n")
        w("assets/review-packet-template.md", "证据索引 复现命令 环境锁 自动检查结果 交叉评审记录 抽样人工复核点 已知风险 修订记录\n")
        packet = "证据索引 复现命令 环境锁 自动检查结果 交叉评审记录 抽样人工复核点 已知风险 修订记录\n"
        w("assets/review-packet-v1.5.0.md", packet)
        w("assets/review-packet-v1.5.1.md", packet)
        w("assets/review-packet-v1.6.0.md", packet)
        w("assets/review-packet-v1.7.0.md", packet)
        w("assets/review-packet-v1.8.0.md", packet)
        w("assets/iteration-review-v3-baseline.md", "v1.4.0 55/55\n")
        w("assets/iteration-review-v3-report.md", "report\n")
        w("assets/iteration-review-v4-baseline.md", "v1.5.1 69/69\n")
        w("assets/iteration-review-v4-report.md", "v1.6.0 report\n")
        w("assets/release-notes-v1.5.0.md", "release\n")
        w("assets/release-notes-v1.5.1.md", "release\n")
        w("assets/release-notes-v1.6.0.md", "release\n")
        w("assets/release-notes-v1.7.0.md", "release\n")
        w("assets/release-notes-v1.8.0.md", "release\n")
        w("assets/iteration-review-v6-baseline.md", "v1.7.0 95/95\n")
        w("assets/iteration-review-v6-report.md", "report\n")
        w("assets/iteration-review-v5-baseline.md", "v1.6.0 77/77\n")
        w("assets/iteration-review-v5-report.md", "report\n")
        w("assets/selection-pilot-review-template.md", "pending\n")
        w("rules/local_audit_rules.json", "{}\n")
        w("hooks/pre-commit", "# hook\n")
        refs = {
            "references/reuse-graph-contract.md": "x",
            "references/full-catalog-relock-audit.md": "x",
            "references/task-routing-token-policy.md": "单仓快速 单仓完整 批量 千仓全量 审计降级阶梯 deferred token",
            "references/script-manifests.md": "输入 输出 适用任务 版本 测试用例 benchmark 失败回退 任务路由 probe.py workflow_review.py local_audit.py collect_selection.py selection_scan.py report_compile.py",
            "references/data-governance.md": "缓存 索引 增量 快照 迁移 清理 血缘 回滚 schema_version --base actions=0 只读",
            "references/review-revision.md": "自审（确定性）·未达独立审计强度 独立模型审计 workflow_review.py check_relock_deliverables.py eval_dd.py evals/run_evals.py local_audit.py",
            "references/local-audit-no-third-party.md": "x",
            "references/dd-issue-ledger.md": "x",
            "references/selection-evidence.md": "x",
            "references/report-contract.md": "x",
            "references/iteration-rules.md": "x", "references/workflow-governance.md": "x",
            "references/portability.md": "opencode",
        }
        for rel, txt in refs.items():
            w(rel, txt)
        w("evals/cases.json", json.dumps({"schema_version": "1.9", "cases": [1] * 112, "trigger_phrases": [1] * 88}))
        w("evals/run_evals.py", "# stub\n")
        w("scripts/probe.py", "# opencode\n")
        w("scripts/workflow_review.py", "# stub\n")
        w("scripts/local_audit.py", "# stub\n")
        w("scripts/collect_selection.py", "# stub\n")
        w("scripts/selection_scan.py", "# stub\n")
        w("scripts/report_compile.py", "# stub\n")
        w("rules/report_rules.json", "{}\n")
        w("rules/selection_rules.json", "{}\n")
        ok1 = all(c["ok"] for c in run_checks(tmp))
        results.append(("valid_fixture_passes", ok1))
        w("SKILL.md", "---\nmetadata:\n  optional:\n    bins: [git]\n---\n")
        ok2 = not all(c["ok"] for c in run_checks(tmp))
        results.append(("missing_opencode_detected", ok2))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    passed = sum(1 for _, ok in results if ok)
    for name, ok in results:
        print("  [%s] %s" % ("PASS" if ok else "FAIL", name))
    print("SELFTEST: %s (%d/%d pass)" % ("PASS" if passed == len(results) else "FAIL", passed, len(results)))
    return 0 if passed == len(results) else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    return print_report(run_checks(os.path.abspath(args.base)))


if __name__ == "__main__":
    sys.exit(main())
