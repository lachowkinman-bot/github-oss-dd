# -*- coding: utf-8 -*-
"""Dimension 3: meta-review of evaluation evidence (no target evaluation is run)."""
import csv
import io
import json
import re
from pathlib import PurePosixPath

from .common import posix, sorted_unique

NO_EVAL_PHRASE = "无公开可复现评估数据，准确率不可验证"
NEG_SCOPE_RE = re.compile(r"(eval|benchmark|bench|results?|report|metrics?|score)", re.I)


def _eval_related(path, rules):
    low = path.lower()
    for pat in (rules.get("eval_path_patterns") or []):
        if re.search(pat, low):
            return True
    return False


def is_result_path(path):
    low = path.lower()
    base = PurePosixPath(low).name
    ext = "." + base.rsplit(".", 1)[-1] if "." in base else ""
    if ext not in (".json", ".csv", ".tsv", ".md", ".txt", ".yaml", ".yml"):
        return False
    return bool(re.search(r"(result|report|metric|score|leaderboard|bench)", low))


def is_failure_path(path):
    low = path.lower()
    base = PurePosixPath(low).name
    return bool(re.search(r"(fail|failure|limitation|known[_-]?issue)", base)) or \
        any(x in low.split("/") for x in ("failures", "failure_cases"))


def _root_readme_files(ctx):
    return sorted(p for p in ctx.file_paths()
                  if "/" not in p.lower() and p.lower().startswith("readme"))


def readme_eval_lines(ctx, rules):
    """Lines inside README sections whose heading mentions eval/benchmark."""
    terms = [t.lower() for t in (rules.get("eval_terms") or [])]
    out = []
    for rp in _root_readme_files(ctx):
        lines = ctx.lines(rp)
        active_level = None
        for i, line in enumerate(lines, 1):
            hm = re.match(r"^\s*(#{1,6})\s+(.+?)\s*#*\s*$", line)
            if hm:
                level = len(hm.group(1))
                low = hm.group(2).lower()
                if any(t in low for t in terms):
                    active_level = level
                elif active_level is not None and level <= active_level:
                    active_level = None
                continue
            if active_level is not None:
                out.append((rp, i, line))
    return out


def _scale_from_text(ctx, path, line, text, out, seen):
    # numbers with units, both Latin and Chinese
    patterns = [
        (r"(?i)(\d[\d,]*)\s*(documents?|docs?|pages?|notes?|chunks?|tasks?|queries|questions|examples?|samples?|items?|files?|rows?|records?|users?)\b", None),
        (r"(\d[\d,]*)\s*(文档|页|条|题|样本|任务|笔记|数据|文件)", None),
        (r'(?i)"(dataset_size|tasks|samples|documents|pages|queries|examples|num_tasks|num_docs|num_documents|num_pages|corpus_size)"\s*:\s*(\d[\d,]*)', "json"),
    ]
    for pat, kind in patterns:
        for m in re.finditer(pat, text or ""):
            if kind == "json":
                unit, raw = m.group(1), m.group(2)
                ctxs = text.strip()[:160]
            else:
                raw, unit = m.group(1), m.group(2)
                ctxs = text.strip()[:160]
            try:
                value = int(raw.replace(",", ""))
            except Exception:
                continue
            key = (path, line, unit.lower(), value)
            if key in seen:
                continue
            seen.add(key)
            ev = ctx.add_evidence(path, line, excerpt=text.strip())
            out.append({"metric": "scale", "value": value, "unit": unit.lower(),
                        "context": ctxs, "path": path, "line": line, "evidence_ref": ev["ref"]})


def _eval_texts(ctx, rules, eval_files):
    out = []
    for p in eval_files:
        text = ctx.read_path(p) or ""
        for i, line in enumerate(text.splitlines(), 1):
            out.append((p, i, line))
    for p, i, line in readme_eval_lines(ctx, rules):
        out.append((p, i, line))
    # CHANGELOG evaluation-related lines
    terms = [t.lower() for t in (rules.get("eval_terms") or [])]
    for p in ctx.file_paths():
        if "/" in p.lower() and not p.lower().startswith(".github/") and "/" not in p:
            pass
        base = PurePosixPath(p.lower()).name
        if base.startswith("changelog"):
            for i, line in enumerate(ctx.lines(p), 1):
                if any(t in line.lower() for t in terms):
                    out.append((p, i, line))
    return out


def _walk_json_metrics(ctx, path, obj, raw_lines, negative, uninterpretable):
    value_keys = ("value", "score", "actual", "result")
    threshold_keys = ("threshold", "target", "baseline", "expected")
    op_keys = ("operator", "op", "direction", "comparator", "higher_is_better")

    def find_line(key, value):
        for i, line in enumerate(raw_lines, 1):
            if ('"%s"' % key) in line and (value is None or str(value) in line):
                return i
        for i, line in enumerate(raw_lines, 1):
            if ('"%s"' % key) in line:
                return i
        return 1

    def walk(node, metric_hint=None):
        if isinstance(node, dict):
            low = {str(k).lower(): v for k, v in node.items()}
            metric = str(low.get("metric") or low.get("name") or metric_hint or "").strip() or "metric"
            vkey = next((k for k in value_keys if k in low), None)
            tkey = next((k for k in threshold_keys if k in low), None)
            op = next((low.get(k) for k in op_keys if k in low), None)
            if vkey:
                val = low.get(vkey)
                try:
                    num = float(str(val).replace(",", ""))
                except Exception:
                    num = None
                if tkey:
                    thr = low.get(tkey)
                    try:
                        tnum = float(str(thr).replace(",", ""))
                    except Exception:
                        tnum = None
                    if num is not None and tnum is not None:
                        if op is None:
                            uninterpretable.append({"metric": metric, "value": num, "threshold": tnum,
                                                     "path": path, "reason": "missing_comparison_direction",
                                                     "line": find_line(tkey, thr)})
                        else:
                            ops = str(op).strip().lower()
                            higher = ops in (">=", ">", "gt", "gte", "higher_is_better", "true", "maximize", "max", "min")
                            lower = ops in ("<=", "<", "lt", "lte", "lower_is_better", "false", "minimize", "min")
                            failed = None
                            if higher:
                                failed = num < tnum
                            elif lower:
                                failed = num > tnum
                            else:
                                uninterpretable.append({"metric": metric, "value": num, "threshold": tnum,
                                                         "path": path, "reason": "unknown_comparison_direction",
                                                         "line": find_line(tkey, thr)})
                            if failed:
                                line = find_line(tkey, thr)
                                ev = ctx.add_evidence(path, line, excerpt=raw_lines[line - 1] if 1 <= line <= len(raw_lines) else None)
                                negative.append({"kind": "threshold_miss", "metric": metric,
                                                 "value": num, "threshold": tnum, "comparator": str(op),
                                                 "path": path, "line": line, "evidence_ref": ev["ref"],
                                                 "excerpt": ev["excerpt"]})
                    else:
                        uninterpretable.append({"metric": metric, "value": val, "threshold": thr,
                                                 "path": path, "reason": "non_numeric_comparison",
                                                 "line": find_line(tkey, thr)})
                elif num is not None and (low.get("metric") or low.get("name")):
                    uninterpretable.append({"metric": metric, "value": num, "path": path,
                                             "reason": "metric_without_declared_threshold",
                                             "line": find_line(vkey, val)})
            for k, v in node.items():
                if k not in ("metric", "name"):
                    walk(v, metric if isinstance(v, (dict, list)) else metric_hint)
        elif isinstance(node, list):
            for x in node:
                walk(x, metric_hint)

    walk(obj)


def _structured_metrics(ctx, eval_files, negative, uninterpretable):
    for p in eval_files:
        low = p.lower()
        if not low.endswith((".json", ".csv", ".tsv")):
            continue
        text = ctx.read_path(p) or ""
        raw_lines = text.splitlines()
        if low.endswith(".json"):
            try:
                obj = json.loads(text)
            except Exception:
                continue
            _walk_json_metrics(ctx, p, obj, raw_lines, negative, uninterpretable)
        else:
            try:
                rows = list(csv.reader(io.StringIO(text)))
            except Exception:
                continue
            if len(rows) < 2:
                continue
            header = [h.strip().lower() for h in rows[0]]
            if not any(h in header for h in ("value", "score", "actual", "result")):
                continue
            vk = next((h for h in header if h in ("value", "score", "actual", "result")), None)
            tk = next((h for h in header if h in ("threshold", "target", "baseline", "expected")), None)
            ok = next((h for h in header if h in ("operator", "op", "direction", "comparator", "higher_is_better")), None)
            mk = next((h for h in header if h in ("metric", "name", "task")), None)
            for idx, row in enumerate(rows[1:], 2):
                if len(row) <= max(header.index(vk), header.index(tk) if tk else -1):
                    continue
                metric = row[header.index(mk)] if mk else "metric"
                try:
                    val = float(row[header.index(vk)])
                except Exception:
                    continue
                if not tk:
                    uninterpretable.append({"metric": metric, "value": val, "path": p, "reason": "metric_without_declared_threshold", "line": idx})
                    continue
                try:
                    thr = float(row[header.index(tk)])
                except Exception:
                    continue
                if not ok:
                    uninterpretable.append({"metric": metric, "value": val, "threshold": thr, "path": p, "reason": "missing_comparison_direction", "line": idx})
                    continue
                ops = row[header.index(ok)].strip().lower()
                higher = ops in (">=", ">", "gt", "gte", "higher_is_better", "true", "maximize", "max", "min")
                lower = ops in ("<=", "<", "lt", "lte", "lower_is_better", "false", "minimize", "min")
                if not (higher or lower):
                    uninterpretable.append({"metric": metric, "value": val, "threshold": thr, "path": p, "reason": "unknown_comparison_direction", "line": idx})
                    continue
                failed = (val < thr) if higher else (val > thr)
                if failed:
                    ev = ctx.add_evidence(p, idx, excerpt=text.splitlines()[idx - 1] if idx - 1 < len(text.splitlines()) else None)
                    negative.append({"kind": "threshold_miss", "metric": metric, "value": val,
                                     "threshold": thr, "comparator": ops, "path": p, "line": idx,
                                     "evidence_ref": ev["ref"], "excerpt": ev["excerpt"]})


def run(ctx):
    rules = ctx.rules
    all_paths = ctx.file_paths()
    eval_files = [p for p in all_paths if _eval_related(p, rules)]
    eval_set = set(eval_files)
    assets_present = bool(eval_files)
    if assets_present:
        asset_state = "present"
    else:
        asset_state = "not_found" if ctx.is_full else "not_collected"
    asset_items = []
    for p in eval_files:
        low = p.lower()
        if "." in PurePosixPath(low).name and PurePosixPath(low).suffix in (
                ".py", ".sh", ".js", ".ts", ".rb", ".go", ".rs"):
            kind = "script"
        elif is_result_path(p):
            kind = "result"
        elif is_failure_path(p):
            kind = "failure_doc"
        else:
            kind = "eval_asset"
        ev = ctx.add_evidence(p, 1, excerpt="eval asset: " + p) if kind in ("script", "failure_doc") or "/" not in p else None
        asset_items.append({"path": p, "kind": kind, "evidence_ref": ev["ref"] if ev else None})
    # materials / fields
    ev_lines = _eval_texts(ctx, rules, eval_files)
    all_eval_text = "\n".join(l for _, _, l in ev_lines)
    present_fields = []
    materials = []
    checks = {
        "run_instructions": r"(?im)^\s*(?:#.*)?(?:python3?|pytest|uv\s+run|pip\s+install|make|bash|sh|node|npm|pnpm|yarn)\b|运行步骤|复现步骤",
        "config": r"(?im)\bconfig(?:uration)?\b|--config|配置",
        "version": r"(?im)\b(?:version|commit|model)\b|版本",
        "seed": r"(?im)\bseed\b|随机种子",
        "data": r"(?im)\b(?:dataset|data|corpus|benchmark)\b|数据集|语料",
    }
    for field, pat in checks.items():
        for p, i, line in ev_lines:
            if re.search(pat, line):
                ev = ctx.add_evidence(p, i, excerpt=line)
                materials.append({"field": field, "path": p, "line": i, "evidence_ref": ev["ref"]})
                present_fields.append(field)
                break
    present_fields = sorted_unique(present_fields)
    if present_fields:
        mat_state = "present"
    else:
        mat_state = "not_found" if ctx.is_full else "not_collected"
    # results files
    result_paths = sorted(set(p for p in eval_files if is_result_path(p)))
    # failure cases
    failure_paths = [p for p in eval_files if is_failure_path(p)]
    for p, i, line in ev_lines:
        if p not in failure_paths and re.search(r"(?i)failure\s+cases?|failure\s+modes?|known\s+failures?|失败案例|已知失败", line):
            failure_paths.append(p)
    failure_paths = sorted_unique(failure_paths)
    failure_state = "present" if failure_paths else ("not_found" if ctx.is_full else "not_collected")
    # scale facts
    scale_facts = []
    seen_scale = set()
    for p, i, line in ev_lines:
        _scale_from_text(ctx, p, i, line, scale_facts, seen_scale)
    # structured metrics + markers
    negative = []
    uninterpretable = []
    _structured_metrics(ctx, eval_files, negative, uninterpretable)
    neg_markers = [re.compile(x, re.I) for x in (rules.get("eval_negative_markers") or [])]
    seen_neg = set()
    for p, i, line in ev_lines:
        for rx in neg_markers:
            m = rx.search(line)
            if not m:
                continue
            key = (p, i, m.group(0).lower())
            if key in seen_neg:
                continue
            seen_neg.add(key)
            # ignore explicit "0 failures"/"zero failures" statements
            if re.search(r"(?i)\b(?:0|zero|no)\s+failures?\b|无失败|零失败", line):
                continue
            ev = ctx.add_evidence(p, i, excerpt=line)
            negative.append({"kind": "explicit_marker", "marker": m.group(0),
                             "path": p, "line": i, "evidence_ref": ev["ref"],
                             "excerpt": ev["excerpt"]})
    # dedupe negative by (path,line,kind)
    neg2 = []
    seen_n = set()
    for x in negative:
        k = (x["path"], x["line"], x.get("kind"), x.get("metric") or x.get("marker"))
        if k in seen_n:
            continue
        seen_n.add(k)
        neg2.append(x)
    negative = neg2
    if negative:
        neg_state = "present"
    else:
        neg_state = "not_found" if (ctx.is_full and assets_present) else "not_collected"
    if result_paths or uninterpretable or any(x["kind"] == "threshold_miss" for x in negative):
        result_state = "present"
    else:
        result_state = "not_found" if (ctx.is_full and assets_present) else "not_collected"
    # Required reproducibility fields (only meaningful when eval assets exist)
    gaps = []
    scale_ok = bool(scale_facts)
    model_ok = bool(re.search(r"(?im)\bmodel\b|\b(?:gpt|claude|llama|qwen|deepseek|mistral|gemini|ollama|vllm|openai|anthropic)[\w.-]*", all_eval_text)) or \
        ("model" in present_fields) or ("version" in present_fields)
    config_ok = "config" in present_fields
    failure_ok = bool(failure_paths)
    if assets_present:
        if not scale_ok:
            gaps.append("data_scale")
        if not model_ok:
            gaps.append("model")
        if not config_ok:
            gaps.append("config")
        if not failure_ok:
            gaps.append("failure_cases")
    # Findings
    absence_statement = None
    if not assets_present:
        if ctx.is_full:
            absence_statement = NO_EVAL_PHRASE
            ctx.add_finding("DD-EVAL-001", "WARN", [ctx.manifest_evidence("\"completeness\"")],
                            NO_EVAL_PHRASE, "evaluation", subtype="no_public_assets",
                            reason_code="no_public_assets", absence_statement=NO_EVAL_PHRASE)
            ctx.add_gap("NO_PUBLIC_ASSETS", "evaluation", NO_EVAL_PHRASE,
                        [ctx.manifest_evidence("\"completeness\"")])
        else:
            ctx.add_gap("EVAL_NOT_COLLECTED_INCOMPLETE_SNAPSHOT", "evaluation",
                        "快照不完整，无法判断是否存在公开评估资产")
    elif gaps:
        ev0 = ctx.add_evidence(eval_files[0], 1, excerpt="evaluation asset: " + eval_files[0])
        reason = "已有评估资产但复现信息不足，准确率不可验证，需补证：" + ", ".join(gaps)
        ctx.add_finding("DD-EVAL-001", "WARN", [ev0], reason, "evaluation",
                        subtype="reproducibility_gaps", reason_code="reproducibility_gaps",
                        reproducibility_gaps=gaps)
        ctx.add_gap("EVAL_REPRODUCIBILITY_GAPS", "evaluation", reason, [ev0])
    for item in negative[:10]:
        ev = next((e for e in ctx.evidence if e["ref"] == item["evidence_ref"]), None)
        evref = {"path": item["path"], "line": item["line"], "ref": item["evidence_ref"]}
        label = item.get("metric") or item.get("marker") or item.get("kind")
        ctx.add_finding("DD-EVAL-002", "WARN", [evref],
                        "存在显式负面评估证据（" + str(label) + "），需人工复核，不等同于最终效果结论",
                        "evaluation", subtype=item.get("kind", "negative_evidence"),
                        negative_item=item)
    module = {
        "assets": {"state": asset_state, "count": len(asset_items), "items": asset_items},
        "results": {"state": result_state, "count": len(result_paths), "paths": result_paths},
        "reproduction_materials": {"state": mat_state, "present_fields": present_fields,
                                   "items": materials},
        "failure_cases": {"state": failure_state, "paths": failure_paths},
        "explicit_negative_evidence": {"state": neg_state, "count": len(negative),
                                       "items": negative},
        "negative_evidence": negative,
        "uninterpretable_metrics": uninterpretable,
        "reproducibility_gaps": gaps,
        "scale_facts": scale_facts,
        "absence_statement": absence_statement,
        "searched_paths_sample": eval_files[:50],
    }
    return module
