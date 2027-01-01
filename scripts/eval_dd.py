# -*- coding: utf-8 -*-
"""
eval_dd.py — github-oss-dd 尽调报告评估脚本（iteration-rules 评估指标的执行器）。

用法: python -I eval_dd.py <尽调报告.md> [--snapshot <快照目录>]
对报告做可执行校验（对应 references/validation-rules.md 与 SKILL.md 词汇纪律）：
  E1 证据引用密度：每面旗至少 2 处 [来源] 引用
  E2 快照时点：报告含 as_of 与快照 sha
  E3 use_context 已标注
  E4 待补证清单存在
  E5 词汇纪律：禁用词（无风险/已验证/合规/可放心使用/已测试/已覆盖 作为结论）零命中
  E6 UNKNOWN 不写成安全
  E7 反例边界：归档/停维声明出现时必须有"上游定位"处理
  E8 交叉验证：报告至少引用 2 组交叉验证（star×commit / README×代码 / license×依赖 / 维护者×响应）
输出: 每项 PASS/FAIL + 总分；任何 FAIL 退出码 1（用于回测自动化与迭代触发）。
"""
import re
import sys
import argparse

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BANNED = re.compile(
    r"(无风险|零风险|已验证|已测试|已覆盖|可放心使用|许可干净|安全合规)", re.IGNORECASE)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("report")
    ap.add_argument("--snapshot")
    ap.add_argument("--selection", help="optional selection.json for S-series gate checks")
    args = ap.parse_args()
    t = open(args.report, encoding="utf-8").read()
    # E7 用洁净文本：剔除"反例边界检查"列的单元格，避免把规则关键词当结论
    t_clean = "\n".join(l for l in t.split("\n")
                        if "反例边界检查" not in l and not l.startswith("| 旗 ID"))
    checks = []

    # E1 每旗 ≥2 证据引用（[任意非空引用]，格式契约见 SKILL.md 输出示例）
    flags = re.findall(r"^\|\s*(MR-\d+)\s*\|.*$", t, re.MULTILINE)
    e1_lines = []
    for fid in flags:
        seg = t[t.find(fid):]
        seg = seg[:seg.find("\n")] if "\n" in seg[t.find(fid):] else seg
        refs = [x for x in re.findall(r"\[([^\[\]]{2,60})\]", seg)
                if not re.match(r"^(红|黄|绿|V\d|MR-\d+)$", x.strip())]
        e1_lines.append((fid, len(refs)))
    bad_e1 = [f for f, n in e1_lines if n < 2]
    checks.append(("E1 每旗≥2证据引用", not bad_e1,
                   f"旗={len(flags)} 不足者={bad_e1 or '无'}"))

    # E2 快照时点
    has_snapshot = bool(re.search(r"(快照|HEAD|snapshot)[^\n]{0,60}[0-9a-f]{7,40}", t))
    checks.append(("E2 快照时点+sha", has_snapshot, "as_of/sha" if has_snapshot else "缺失"))

    # E3 use_context
    has_ctx = bool(re.search(r"use_context[=:：]\s*\S+|internal_only|commercial_"
                             r"(closed|saas)|oss_compatible", t, re.IGNORECASE))
    checks.append(("E3 use_context 已标注", has_ctx, ""))

    # E4 待补证清单
    checks.append(("E4 待补证清单", "待补证" in t, ""))

    # E5 禁用词（排除"未检出"句式——只查裸命中）
    hits = [m.group(0) for m in BANNED.finditer(t)]
    checks.append(("E5 词汇纪律禁用词", len(hits) == 0, f"命中={hits or '无'}"))

    # E6 UNKNOWN 不写成安全（UNKNOWN 行附近不得有绿旗结论词）
    e6_bad = False
    for m in re.finditer(r"UNKNOWN", t):
        seg = t[max(0, m.start()-60): m.start()+120].lower()
        if ("绿" in seg and "flag" in seg) or "可放心" in seg:
            e6_bad = True
    checks.append(("E6 UNKNOWN不写成安全", not e6_bad, ""))

    # E7 反例边界（洁净文本中提及归档/停维时须有"上游定位"或"冻结版本"处理；
    # 负向机械事实如"非归档"/"archived=false"不触发——词汇纪律：布尔事实可用）
    if re.search(r"(?<!非)归档|停止维护|维护模式|(?<!非)archived(?!\s*[=:：]?\s*(false|非|未))",
                 t_clean, re.IGNORECASE):
        e7 = bool(re.search(r"上游定位|冻结版本|已声明状态", t))
        checks.append(("E7 反例边界处理", e7, "提及归档/停维须给上游定位处理"))
    else:
        checks.append(("E7 反例边界处理", True, "未涉及（不适用）"))

    # E8 交叉验证 ≥2 组
    cross_pairs = [("star", "commit"), ("readme", "代码"), ("readme", "实现"),
                   ("license", "依赖"), ("许可", "依赖"), ("维护者", "响应"),
                   ("fork", "commit"), ("api", "readme"), ("spdx", "badge"),
                   ("徽章", "实文")]
    found = set()
    tl = t.lower()
    for a, b in cross_pairs:
        if a.lower() in tl and b.lower() in tl:
            found.add((a, b))
    checks.append(("E8 交叉验证≥2组", len(found) >= 2, f"命中={len(found)}组"))

    if args.selection:
        import json
        import os
        sp = args.selection
        sel = None
        try:
            sel = json.load(open(sp, encoding="utf-8"))
        except Exception as e:
            checks.append(("S0 selection.json 可读取", False, f"{type(e).__name__}"))
        if isinstance(sel, dict):
            required_top = ["schema_version", "repo", "head_sha", "as_of", "snapshot_completeness",
                            "network_used", "executed_target_code", "rules", "modules",
                            "evidence_index", "findings", "gaps", "dd_summary", "limits",
                            "deterministic_sha256"]
            miss_top = [k for k in required_top if k not in sel]
            comp = sel.get("snapshot_completeness")
            mods = sel.get("modules") if isinstance(sel.get("modules"), dict) else {}
            req_mods = {"license_evidence", "claim_evidence", "eval_evidence_presence",
                        "readiness_signals", "fit_inputs"}
            checks.append(("S1 selection schema 必需字段", not miss_top and comp in ("full", "partial", "not_collected")
                           and req_mods <= set(mods) and sel.get("schema_version") == "selection.v1",
                           f"missing={miss_top or '无'} modules_missing={sorted(req_mods - set(mods))}"))
            # S2 evidence refs resolve
            ev_index = {}
            dup_ref = []
            for ev in sel.get("evidence_index") or []:
                if isinstance(ev, dict) and ev.get("ref"):
                    if ev["ref"] in ev_index:
                        dup_ref.append(ev["ref"])
                    ev_index[ev["ref"]] = ev
            bad_ev = []
            for f in sel.get("findings") or []:
                for e in (f.get("evidence") or []):
                    ref = e.get("ref") if isinstance(e, dict) else None
                    if not ref or ref not in ev_index:
                        bad_ev.append(f"{f.get('rule_id')}:{ref}")
                    elif ev_index[ref].get("path") != e.get("path") or ev_index[ref].get("line") != e.get("line"):
                        bad_ev.append(f"{f.get('rule_id')}:{ref}:pathline")
            checks.append(("S2 evidence 引用可解析", bool(sel.get("evidence_index")) and not bad_ev and not dup_ref,
                           f"bad={bad_ev[:5] or '无'} dup={dup_ref[:5] or '无'}"))
            # S3 completeness gates
            s3_bad = []
            evm = mods.get("eval_evidence_presence") or {}
            claims = ((mods.get("claim_evidence") or {}).get("claims") or [])
            sec = ((mods.get("readiness_signals") or {}).get("security_policy") or {})
            if comp != "full":
                if evm.get("absence_statement"):
                    s3_bad.append("absence_statement_on_incomplete")
                if (evm.get("assets") or {}).get("state") == "not_found":
                    s3_bad.append("eval_assets_not_found_on_incomplete")
                if sec.get("status") == "not_found" or sec.get("present") is True and False:
                    s3_bad.append("security_not_found_on_incomplete")
                if any(c.get("status") == "not_evidenced" for c in claims):
                    s3_bad.append("claim_not_evidenced_on_incomplete")
                for f in sel.get("findings") or []:
                    if f.get("subtype") in ("no_public_assets", "root_license_missing", "security_policy_missing"):
                        s3_bad.append("absence_finding:" + str(f.get("rule_id")))
            # state "none" / assessment_maturity forbidden in eval evidence module
            blob = json.dumps(mods.get("eval_evidence_presence") or {}, ensure_ascii=False)
            if "assessment_maturity" in blob or '"none"' in blob:
                s3_bad.append("forbidden_maturity_marker")
            checks.append(("S3 完整性门控", not s3_bad, f"bad={s3_bad[:6] or '无'}"))
            # S4 forbidden verdict fields + fit conclusion
            forbidden_exact = {"overall_score", "grade", "maturity_level", "fit_verdict", "suitable",
                               "production_ready", "recommendation", "recommend", "assessment_maturity"}
            hits = []

            def walk_keys(x, path=""):
                if isinstance(x, dict):
                    for k, v in x.items():
                        if k in forbidden_exact:
                            hits.append(path + "/" + k)
                        walk_keys(v, path + "/" + k)
                elif isinstance(x, list):
                    for i, v in enumerate(x):
                        walk_keys(v, path + "/" + str(i))
            walk_keys(sel)
            fit = mods.get("fit_inputs") or {}
            fit_ok = fit.get("fit_conclusion") == "not_provided" and isinstance(fit.get("eval_evidence_presence_ref"), str) \
                and "assessment_maturity" not in json.dumps(fit, ensure_ascii=False)
            checks.append(("S4 禁止总评/适配结论字段", not hits and fit_ok, f"forbidden={hits[:5] or '无'} fit_ok={fit_ok}"))
            # S5 offline flags / rules hash
            rules_meta = sel.get("rules") if isinstance(sel.get("rules"), dict) else {}
            s5 = (sel.get("network_used") is False and sel.get("executed_target_code") is False
                  and len(str(rules_meta.get("sha256", ""))) == 64 and bool(rules_meta.get("version")))
            checks.append(("S5 离线标志与规则版本", s5, f"network_used={sel.get('network_used')} executed={sel.get('executed_target_code')}"))
            # S6 finding shape
            bad_f = []
            allowed_sev = {"INFO", "WARN", "RED"}
            for i, f in enumerate(sel.get("findings") or []):
                if not isinstance(f, dict):
                    bad_f.append(f"#{i}:not_obj")
                    continue
                req = {"rule_id", "severity", "evidence", "reason", "human_review_required"}
                if not req <= set(f):
                    bad_f.append(str(f.get("rule_id", i)) + ":missing")
                if f.get("severity") not in allowed_sev:
                    bad_f.append(str(f.get("rule_id", i)) + ":sev")
                if str(f.get("rule_id", "")).startswith("DD-") and f.get("severity") == "RED":
                    bad_f.append(str(f.get("rule_id")) + ":auto_red")
                if not isinstance(f.get("evidence"), list) or not f.get("evidence"):
                    bad_f.append(str(f.get("rule_id", i)) + ":no_evidence")
                if f.get("human_review_required") is not True or not str(f.get("reason", "")).strip():
                    bad_f.append(str(f.get("rule_id", i)) + ":review_or_reason")
            checks.append(("S6 finding 形状统一", not bad_f, f"bad={bad_f[:6] or '无'} findings={len(sel.get('findings') or [])}"))
            # S7 dd_summary consistency
            s7_bad = []
            ds = sel.get("dd_summary") if isinstance(sel.get("dd_summary"), dict) else {}
            dims = ds.get("dimensions") if isinstance(ds.get("dimensions"), dict) else {}
            if set(dims) != {"license", "claims", "evaluation", "readiness", "fit"}:
                s7_bad.append("dimension_keys")
            dim_map = {"license": "license", "claims": "claims", "evaluation": "evaluation",
                       "readiness": "readiness", "fit": "fit"}
            for d in dim_map:
                info = dims.get(d) or {}
                if info.get("coverage") not in ("complete", "limited", "not_collected"):
                    s7_bad.append(d + ":coverage")
                counts = {"RED": 0, "WARN": 0, "INFO": 0}
                for f in sel.get("findings") or []:
                    if f.get("dimension") == d:
                        counts[f.get("severity")] = counts.get(f.get("severity"), 0) + 1
                if info.get("finding_counts") != counts:
                    s7_bad.append(d + ":counts")
                if sorted(info.get("gap_codes") or []) != sorted({g.get("code") for g in (sel.get("gaps") or []) if g.get("dimension") == d}):
                    s7_bad.append(d + ":gaps")
            if ds.get("gaps") != (sel.get("gaps") or []):
                s7_bad.append("gaps_copy")
            hr_expect = bool(any(f.get("human_review_required") for f in (sel.get("findings") or [])) or (sel.get("gaps") or []))
            if ds.get("human_review_required") is not bool(hr_expect):
                s7_bad.append("human_review_required")
            checks.append(("S7 dd_summary 一致性", not s7_bad, f"bad={s7_bad[:6] or '无'}"))

    passed = sum(1 for _, ok, _ in checks if ok)
    for name, ok, detail in checks:
        print(f"{'PASS' if ok else 'FAIL'}  {name}  {detail}")
    print(f"eval: {passed}/{len(checks)}")
    sys.exit(0 if passed == len(checks) else 1)


if __name__ == "__main__":
    main()
