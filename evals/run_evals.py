# -*- coding: utf-8 -*-
"""
run_evals.py — github-oss-dd 实测评估执行器（evals-based iteration loop）。

读取 evals/cases.json，逐条执行并打印 PASS/FAIL：
  - description_coverage：SKILL.md frontmatter description 是否覆盖全部中英触发词
  - trigger：触发正例/负例/歧义例（按 description 的 trigger_phrases 分类）
  - output_quality：对 data-test/pika-monitor__pika 的**临时副本**实际执行
    probe / static_scan / crosscheck / scan_deps / present / eval_dd，并校验输出；
    另含凭证边界静态守卫。

用法：python -I evals/run_evals.py [--keep-tmp]
退出码：0 全 PASS；1 有 FAIL。
"""
import os
import re
import sys
import json
import shutil
import tempfile
import subprocess
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCRIPTS = ROOT / "scripts"
FIXTURE = ROOT / "data-test" / "pika-monitor__pika"
SKILL_MD = ROOT / "SKILL.md"
CASES = HERE / "cases.json"


def relay(path: Path) -> str:
    """展示用 forward-slash 路径（需求：正向斜杠）。"""
    return path.resolve().as_posix()


def run_script(script: str, args, timeout=90):
    """以隔离模式执行 scripts/ 下脚本，返回 (rc, stdout, stderr)。"""
    cmd = [sys.executable, "-I", str(SCRIPTS / script)] + [str(a) for a in args]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout)
        return p.returncode, p.stdout or "", p.stderr or ""
    except subprocess.TimeoutExpired:
        return 124, "", "TIMEOUT"


def skill_description() -> str:
    """读取 SKILL.md frontmatter 的 description（支持 >- 折叠块）。"""
    text = SKILL_MD.read_text(encoding="utf-8")
    fm = text.split("---", 2)[1] if text.startswith("---") else ""
    out, capturing = [], False
    for line in fm.splitlines():
        if re.match(r"^description\s*:", line):
            capturing = True
            rest = line.split(":", 1)[1].strip()
            if rest and rest not in (">-", ">", "|", "|-"):
                out.append(rest)
            continue
        if capturing:
            if re.match(r"^\S", line):  # 下一个顶层 key
                break
            out.append(line.strip())
    return " ".join(out)


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def snapshot_map(snap: Path) -> dict:
    return dict(l.split("=", 1) for l in
                (snap / "snapshot.txt").read_text(encoding="utf-8").splitlines()
                if "=" in l)


def dispatch(case: dict, snap: Path, phrases: list, description: str):
    """返回 (ok: bool, detail: str)。"""
    ctype = case["type"]

    # ---- 触发面 ----
    if ctype == "description_coverage":
        missing = [p for p in phrases if p.lower() not in description.lower()]
        return (not missing), f"触发词={len(phrases)} 缺失={missing or '无'}"

    if ctype == "trigger":
        req = case["request"]
        matched = [p for p in phrases if p.lower() in req.lower()]
        expect = bool(case["expect_trigger"])
        return bool(matched) == expect, f"matched={matched or '无'} expect={expect}"

    # ---- 组合模式契约 ----
    if ctype == "portfolio_contract":
        ref = ROOT / "references" / "portfolio-mode.md"
        if not ref.exists():
            return False, "references/portfolio-mode.md 缺失"
        text = ref.read_text(encoding="utf-8")
        missing = [s for s in case.get("expect_contains", []) if s not in text]
        skill = SKILL_MD.read_text(encoding="utf-8")
        missing_skill = [s for s in case.get("skill_contains", []) if s not in skill]
        return (not missing and not missing_skill), f"参考缺={missing or '无'} 正文缺={missing_skill or '无'}"

    # ---- 许可证 / 署名 / GitHub 检索元数据契约（v1.3.1）----
    if ctype == "license_contract":
        missing = []
        for rel, needles in (case.get("files_contains") or {}).items():
            fp = ROOT / rel
            if not fp.exists():
                missing.append(f"{rel} 缺失")
                continue
            txt = fp.read_text(encoding="utf-8")
            for s in needles:
                if s not in txt:
                    missing.append(f"{rel} 缺[{s}]")
        for s in case.get("description_contains") or []:
            if s.lower() not in (description or "").lower():
                missing.append(f"description 缺[{s}]")
        skill_txt = SKILL_MD.read_text(encoding="utf-8")
        for s in case.get("skill_contains") or []:
            if s not in skill_txt:
                missing.append(f"SKILL.md 缺[{s}]")
        return (not missing), f"缺={missing or '无'}"

    # ---- 复用 / 组合本体契约（v1.3）----
    if ctype == "reuse_graph_contract":
        ref_name = case.get("reference", "reuse-graph-contract.md")
        ref = ROOT / "references" / ref_name
        if not ref.exists():
            return False, f"references/{ref_name} 缺失"
        text = ref.read_text(encoding="utf-8")
        missing = [s for s in case.get("expect_contains", []) if s not in text]
        skill = SKILL_MD.read_text(encoding="utf-8")
        missing_skill = [s for s in case.get("skill_contains", []) if s not in skill]
        return (not missing and not missing_skill), f"参考缺={missing or '无'} 正文缺={missing_skill or '无'}"

    # ---- 持续运营治理契约 ----
    if ctype == "governance_contract":
        ref_name = case.get("reference", "workflow-governance.md")
        ref = ROOT / "references" / ref_name
        if not ref.exists():
            return False, f"references/{ref_name} 缺失"
        text = ref.read_text(encoding="utf-8")
        missing = [s for s in case.get("expect_contains", []) if s not in text]
        skill = SKILL_MD.read_text(encoding="utf-8")
        missing_skill = [s for s in case.get("skill_contains", []) if s not in skill]
        return (not missing and not missing_skill), f"参考缺={missing or '无'} 正文缺={missing_skill or '无'}"

    # ---- 输出质量（实际执行脚本）----
    if ctype != "output_quality":
        return False, f"未知用例类型: {ctype}"

    kind = case["kind"]

    if kind == "probe":
        rc, out, err = run_script("probe.py", ["--json"], timeout=120)
        try:
            d = json.loads(out)
        except Exception:
            return False, f"probe 非 JSON rc={rc} out={out[:100]!r} err={err[:100]!r}"
        need = ["blocking", "missing_required", "missing_optional",
                "degraded_paths", "available", "credential"]
        miss = [k for k in need if k not in d]
        ok = d.get("rules_version") == "v4.1" and not miss
        return ok, (f"rules_version={d.get('rules_version')} 缺键={miss or '无'} "
                    f"blocking={d.get('blocking') or '无'}")

    if kind == "static_scan":
        rc, out, err = run_script("static_scan.py", [snap])
        if rc != 0 or not (snap / "scan.json").exists():
            return False, f"rc={rc} err={err[:150]}"
        d = read_json(snap / "scan.json")
        bad = {k: (d.get(k), v) for k, v in case["expect"].items() if d.get(k) != v}
        sha = snapshot_map(snap).get("head_sha")
        pinned = d.get("head_sha") == sha
        return (not bad and pinned), f"字段偏差={bad or '无'} 快照pinning={pinned}"

    if kind == "crosscheck":
        rc, out, err = run_script("crosscheck.py", [snap])
        if rc != 0 or not (snap / "cross.json").exists():
            return False, f"rc={rc} err={err[:150]}"
        rows = read_json(snap / "cross.json").get("cross", [])
        bad = []
        if len(rows) != case["expect_rules"]:
            bad.append(f"rules={len(rows)}≠{case['expect_rules']}")
        for a, b, verdict in case["expect_verdicts"]:
            got = next((x.get("verdict") for x in rows
                        if a in x.get("rule", "") and b in x.get("rule", "")), None)
            if got != verdict:
                bad.append(f"{a}×{b}={got!r}≠{verdict!r}")
        return not bad, f"偏差={bad or '无'}"

    if kind == "scan_deps":
        rc, out, err = run_script("scan_deps.py", [snap] + case.get("args", []))
        if rc != 0 or not (snap / "deps.json").exists():
            return False, f"rc={rc} err={err[:150]}"
        d = read_json(snap / "deps.json")
        counts = d.get("counts", {})
        got = {
            "use_context": d.get("use_context"),
            "total": counts.get("total"),
            "direct": counts.get("direct"),
            "indirect": counts.get("indirect_or_unknown"),
            "zone_unknown": counts.get("zones", {}).get("UNKNOWN"),
            "lockfiles": len(d.get("lockfiles", [])),
        }
        bad = {k: (got.get(k), v) for k, v in case["expect"].items() if got.get(k) != v}
        return not bad, f"实际={got} 偏差={bad or '无'}"

    if kind == "present":
        rc, out, err = run_script("present.py", [snap])
        missing = [s for s in case["expect_contains"] if s not in out]
        return (rc == 0 and not missing), f"rc={rc} 缺字段={missing or '无'}"

    if kind == "eval_dd":
        report = HERE / "fixtures" / case["report"]
        rc, out, err = run_script("eval_dd.py", [report])
        ok = rc == case["expect_exit"]
        detail = f"rc={rc} expect={case['expect_exit']}"
        if "expect_token" in case:
            hit = case["expect_token"] in out
            ok = ok and hit
            detail += f" token={hit}"
        if "must_fail" in case:
            failed = [ln.split()[1] for ln in out.splitlines()
                      if ln.startswith("FAIL") and len(ln.split()) > 1]
            miss = [c for c in case["must_fail"] if c not in failed]
            ok = ok and not miss
            detail += f" 应失败={case['must_fail']} 实际失败={failed or '无'} 缺={miss or '无'}"
        return ok, detail

    if kind == "credential_guard":
        # 只在技能正文/参考/资产/脚本中扫描；runner 自身（evals/）不纳入避免自命中。
        pats = ["ghp_", "github_pat_", "gho_", "ghs_", "ghu_"]
        files = [SKILL_MD]
        files += sorted((ROOT / "references").glob("*.md"))
        files += sorted((ROOT / "assets").glob("*.md"))
        files += sorted(SCRIPTS.glob("*.py"))
        hits = []
        for f in files:
            for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
                for p in pats:
                    if p in line:
                        hits.append(f"{f.name}:{n}")
        return not hits, f"扫描文件={len(files)} 硬编码token命中={hits or '无'}"

    return False, f"未知 output_quality kind: {kind}"


def main():
    keep = "--keep-tmp" in sys.argv
    data = read_json(CASES)
    phrases = data["trigger_phrases"]
    description = skill_description()
    tmp_root = Path(tempfile.mkdtemp(prefix="dd-eval-"))
    snap = tmp_root / "snap"
    try:
        shutil.copytree(FIXTURE, snap)
        print(f"EVAL fixture(copy)={relay(snap)}  cases={len(data['cases'])}")
        passed = 0
        for case in data["cases"]:
            try:
                ok, detail = dispatch(case, snap, phrases, description)
            except Exception as e:  # 单用例异常不中断整套
                ok, detail = False, f"EXCEPTION {type(e).__name__}: {e}"
            passed += int(ok)
            print(f"[{'PASS' if ok else 'FAIL'}] {case['id']} {case['name']} | {detail}")
        total = len(data["cases"])
        print(f"EVALS: {passed}/{total} PASS")
        return 0 if passed == total else 1
    finally:
        if not keep:
            shutil.rmtree(tmp_root, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
