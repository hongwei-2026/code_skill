#!/usr/bin/env python3
"""
Merge semver advice, OpenAPI diff, and monorepo impact into compare result JSON.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from monorepo_impact import analyze_impact
from openapi_diff import compare_specs, diff_files, find_spec_files, load_spec, normalize_paths, OpenApiChange, OpenApiDiffResult
from semver_advise import read_project_version, suggest_bump


def enrich_report(data: dict, cwd: Path, openapi_old: Path | None = None, openapi_new: Path | None = None, skip_monorepo: bool = False) -> dict:
    out = dict(data)
    changes = out.get("changes", [])
    already_enriched = bool(out.get("openapi")) or any(
        c.get("kind") == "openapi" or c.get("source") == "openapi" for c in changes
    )

    # OpenAPI diff
    oa_result: OpenApiDiffResult | None = None
    if not already_enriched:
        if openapi_old and openapi_new and openapi_old.is_file() and openapi_new.is_file():
            oa_result = diff_files(openapi_old, openapi_new)
        else:
            specs = find_spec_files(cwd, changes)
            if specs:
                new_path = specs[0]
                from git_files import read_git_file_at_ref
                try:
                    rel = str(new_path.relative_to(cwd))
                except ValueError:
                    rel = new_path.name
                old_content = read_git_file_at_ref(rel, "HEAD", cwd)
                if old_content:
                    import tempfile
                    with tempfile.NamedTemporaryFile(mode="w", suffix=new_path.suffix, delete=False, encoding="utf-8") as tf:
                        tf.write(old_content)
                        tmp = Path(tf.name)
                    oa_result = diff_files(tmp, new_path)
                    try:
                        tmp.unlink()
                    except OSError:
                        pass
                else:
                    try:
                        new_spec = load_spec(new_path)
                        paths = normalize_paths(new_spec)
                        oa_changes = [
                            OpenApiChange(
                                path=p, method=m.upper(), change_type="added", severity="compatible",
                                detail=f"新 spec 端点 {m.upper()} {p}",
                            )
                            for p, methods in paths.items() for m in methods
                        ]
                        oa_result = OpenApiDiffResult(
                            changes=oa_changes,
                            summary={"total": len(oa_changes), "breaking": 0, "compatible": len(oa_changes)},
                            spec_version=str(new_spec.get("openapi", "")),
                        )
                    except (OSError, ValueError):
                        pass

    if oa_result and not already_enriched:
        from dataclasses import asdict
        out["openapi"] = asdict(oa_result)
        # Merge openapi breaking into code changes for unified report
        for oc in oa_result.changes:
            out.setdefault("changes", []).append({
                "file": f"openapi:{oc.path}",
                "symbol": f"{oc.method} {oc.path}",
                "kind": "openapi",
                "change_type": oc.change_type,
                "severity": oc.severity,
                "old_signature": "",
                "new_signature": oc.detail,
                "line": 0,
                "reason": oc.detail,
                "migration_hint": oc.migration_hint,
                "source": "openapi",
            })
        summary = out.get("summary", {})
        summary["total"] = len(out.get("changes", []))
        summary["breaking"] = sum(1 for c in out["changes"] if c.get("severity") == "breaking")
        summary["compatible"] = sum(1 for c in out["changes"] if c.get("severity") == "compatible")
        out["summary"] = summary

    # Semver
    current = read_project_version(cwd)
    out["semver"] = suggest_bump(out.get("changes", []), 0, 0, current)

    # Monorepo impact
    if not skip_monorepo:
        from dataclasses import asdict
        # Only analyze code changes, not openapi merged rows
        code_changes = [c for c in out.get("changes", []) if c.get("source") != "openapi"]
        impact = analyze_impact(code_changes, cwd)
        out["monorepo"] = asdict(impact)

    return out


def main() -> int:
    parser = argparse.ArgumentParser(description="Enrich compare JSON with semver/openapi/monorepo")
    parser.add_argument("input_json")
    parser.add_argument("--output", "-o", required=True)
    parser.add_argument("--cwd", default=".")
    parser.add_argument("--openapi-old")
    parser.add_argument("--openapi-new")
    parser.add_argument("--skip-monorepo", action="store_true")
    args = parser.parse_args()

    cwd = Path(args.cwd).resolve()
    data = json.loads(Path(args.input_json).read_text(encoding="utf-8"))
    old = Path(args.openapi_old) if args.openapi_old else None
    new = Path(args.openapi_new) if args.openapi_new else None
    enriched = enrich_report(data, cwd, old, new, args.skip_monorepo)
    Path(args.output).write_text(json.dumps(enriched, ensure_ascii=False, indent=2), encoding="utf-8")
    print(args.output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
