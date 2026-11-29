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

    passed = sum(1 for _, ok, _ in checks if ok)
    for name, ok, detail in checks:
        print(f"{'PASS' if ok else 'FAIL'}  {name}  {detail}")
    print(f"eval: {passed}/{len(checks)}")
    sys.exit(0 if passed == len(checks) else 1)


if __name__ == "__main__":
    main()
