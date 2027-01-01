# -*- coding: utf-8 -*-
"""Deterministic synthetic snapshot builder used by selftests, benchmarks and evals.

Only original fixture text is used here; no third-party repository content.
"""
import hashlib
import json
from pathlib import Path


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def build_snapshot(base, files=None, issues=None, releases=None, completeness="full",
                   meta=None, api_stats=None, ref=None, as_of="2026-01-15",
                   extra_manifest=None, snapshot_id=None):
    """Create a complete synthetic snapshot directory and return its Path."""
    base = Path(base)
    snap = base
    ss = snap / "selection_snapshot"
    ss.mkdir(parents=True, exist_ok=True)
    (ss / "files").mkdir(parents=True, exist_ok=True)
    (ss / "api").mkdir(parents=True, exist_ok=True)
    files = files or {}
    manifest_files = []
    for rel, content in sorted(files.items()):
        rel = rel.replace("\\", "/")
        while rel.startswith("./"):
            rel = rel[2:]
        rel = rel.lstrip("/")
        p = ss / "files" / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            data = content
        else:
            data = str(content).encode("utf-8")
        if data.startswith(b"\x00"):
            manifest_files.append({"path": rel, "sha256": _sha(data), "bytes": len(data), "source": "fixture", "binary": True})
            continue
        p.write_bytes(data)
        manifest_files.append({"path": rel, "sha256": _sha(data), "bytes": len(data), "source": "fixture", "binary": False})
    issues = issues or []
    releases = releases or []
    (ss / "api" / "issues_open.json").write_text(json.dumps(issues, ensure_ascii=False, indent=2), encoding="utf-8")
    (ss / "api" / "releases_window.json").write_text(json.dumps(releases, ensure_ascii=False, indent=2), encoding="utf-8")
    stats = api_stats or {}
    issue_stats = stats.get("issues") or {
        "status": "ok", "scanned": len(issues), "total_count": len(issues),
        "truncated": False, "excluded_pulls": 0,
        "path": "selection_snapshot/api/issues_open.json",
    }
    release_stats = stats.get("releases") or {
        "status": "ok", "scanned": len(releases), "total_count": len(releases),
        "truncated": False, "path": "selection_snapshot/api/releases_window.json",
    }
    if ref is None:
        ref = {"type": "commit", "name": (meta or {}).get("_head_sha", "a" * 40)[:12],
               "commit_sha": (meta or {}).get("_head_sha", "a" * 40)}
    head_sha = ref.get("commit_sha") or (meta or {}).get("_head_sha", "a" * 40)
    manifest = {
        "schema_version": "selection_snapshot.v1",
        "repo": (meta or {}).get("full_name", "fixture/repo"),
        "head_sha": head_sha,
        "as_of": as_of,
        "snapshot_id": snapshot_id or ("S" + as_of.replace("-", "") + "-fixture"),
        "completeness": completeness,
        "collected_at": as_of + "T00:00:00+00:00",
        "source": {
            "mode": "tarball" if completeness == "full" else ("whitelist" if completeness == "partial" else "none"),
            "ref_type": ref.get("type", "commit"),
            "ref_name": ref.get("name", head_sha[:12]),
            "commit_sha": ref.get("commit_sha", head_sha),
        },
        "limits": {"max_tarball_bytes": 209715200, "max_blobs": 20000, "max_issue_pages": 10, "max_releases": 100},
        "files": manifest_files,
        "skipped": [],
        "truncated": completeness != "full",
        "truncation_reasons": [] if completeness == "full" else ["fixture_partial_snapshot"],
        "api": {"issues": issue_stats, "releases": release_stats},
        "searched_scope": ["selection_snapshot/manifest.json", "selection_snapshot/files", "selection_snapshot/api"],
    }
    if extra_manifest:
        manifest.update(extra_manifest)
    (ss / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    m = dict(meta or {})
    m.pop("_head_sha", None)
    m.setdefault("id", 1000001)
    m.setdefault("full_name", "fixture/repo")
    m.setdefault("default_branch", "main")
    m.setdefault("stargazers_count", 42)
    m.setdefault("forks_count", 3)
    m.setdefault("archived", False)
    m.setdefault("fork", False)
    m.setdefault("license", {"spdx_id": "MIT"})
    (snap / "meta.json").write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")
    (snap / "head.json").write_text(json.dumps({"sha": head_sha}, ensure_ascii=False), encoding="utf-8")
    (snap / "snapshot.txt").write_text(
        "repo=%s\nhead_sha=%s\nas_of=%s\ncollected_at=%s\n" % (
            m.get("full_name", "fixture/repo"), head_sha, as_of, as_of + "T00:00:00+00:00"),
        encoding="utf-8")
    (snap / "tree.json").write_text(json.dumps({"tree": [
        {"path": f["path"], "type": "blob"} for f in manifest_files
    ], "truncated": False}, ensure_ascii=False), encoding="utf-8")
    return snap


def clean_repo_files():
    """A healthy synthetic repository covering all five evidence modules."""
    return {
        "README.md": """# Sample Graph Toolkit

[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

## Features

- Vector retrieval pipeline for documents
- Knowledge graph builder with entity linking

## Evaluation

On a 2,000 document benchmark, the pipeline reports recall 0.80 and meets its declared threshold.

## Installation

```bash
pip install -e .
```

## License

MIT
""",
        "LICENSE": """MIT License

Copyright (c) 2026 Example

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software.
""",
        "SECURITY.md": """# Security Policy

Report vulnerabilities to security@example.org. Please do not open public issues.
""",
        ".github/CODEOWNERS": "* @example/security-team\n",
        "pyproject.toml": """[project]
name = "sample-graph-toolkit"
version = "0.1.0"
requires-python = ">=3.10"
license = "MIT"
dependencies = ["requests>=2.31", "openai>=1.0"]
""",
        "src/graph_toolkit/retrieval.py": """def vector_retrieval(query, index):
    \"\"\"Retrieve documents from a vector index.\"\"\"
    return index.search(query)

class KnowledgeGraphBuilder:
    def build_graph(self, documents):
        return [{"entity": d} for d in documents]
""",
        "evals/run_eval.py": """# Run: python evals/run_eval.py --config evals/config.json --seed 42
# model: example-model-v1
def main():
    print('eval complete')
""",
        "evals/config.json": """{"model": "example-model-v1", "dataset_size": 2000, "tasks": 120, "threshold": 0.7, "metric": "recall", "value": 0.8, "operator": ">="}
""",
        "evals/results.json": """{"metrics": [{"metric": "recall", "value": 0.80, "threshold": 0.70, "operator": ">="}], "failures": 0}
""",
        "evals/failure_cases.md": """# Failure Cases

Edge cases from the 2,000 document benchmark are documented here for review.
""",
        ".env.example": "OPENAI_API_KEY=replace-me\nAPI_BASE_URL=https://api.example.org\n",
    }


def clean_issues():
    return [
        {"number": 11, "title": "Documentation typo", "state": "open", "body": "Fix spelling.", "labels": []},
    ]


def clean_releases():
    return [
        {"tag_name": "v1.2.0", "name": "v1.2.0", "prerelease": False, "published_at": "2026-01-01T00:00:00Z", "draft": False},
        {"tag_name": "v1.1.0", "name": "v1.1.0", "prerelease": False, "published_at": "2025-10-01T00:00:00Z", "draft": False},
        {"tag_name": "v1.0.0", "name": "v1.0.0", "prerelease": False, "published_at": "2025-07-01T00:00:00Z", "draft": False},
    ]
