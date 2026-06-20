#!/usr/bin/env python3
"""
老手/CI 入口：紧凑 Markdown 变更说明 + file:line 定位，无 HTML。

用法：
  python scripts/expert_changelog.py src/api.py --no-ai
  python scripts/expert_changelog.py --since HEAD
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_OUT_DIR = Path.cwd() / ".api-change-guide"


def _find_project_root(start: Path) -> Path:
    base = start if start.is_dir() else start.parent
    markers = (".git", "package.json", "pyproject.toml", "go.mod", "pom.xml", "Cargo.toml")
    for p in [base, *base.parents]:
        if any((p / m).exists() for m in markers):
            return p
    return base


def compact_line(change: dict) -> str:
    sev = change.get("severity", "?")
    sym = change.get("symbol", "?")
    ctype = change.get("change_type", "?")
    f = change.get("file", "?")
    line = change.get("line", 0)
    loc = f"{f}:{line}" if line else f
    tag = "BREAKING" if sev == "breaking" else "OK"
    return f"[{tag}] {ctype:8} {sym:30} @ {loc}"


def main() -> int:
    parser = argparse.ArgumentParser(description="老手：紧凑 API 变更清单")
    parser.add_argument("files", nargs="*", help="源码文件")
    parser.add_argument("--since", default="HEAD")
    parser.add_argument("--diff", default="")
    parser.add_argument("--breaking-only", action="store_true")
    parser.add_argument("--no-ai", action="store_true")
    parser.add_argument("--output", "-o", help="Markdown 输出路径")
    parser.add_argument("--openapi-old")
    parser.add_argument("--openapi-new")
    parser.add_argument("--skip-monorepo", action="store_true")
    args = parser.parse_args()

    ref = args.since or args.diff or "HEAD"
    project_root = _find_project_root(Path.cwd())
    out_dir = DEFAULT_OUT_DIR
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.files:
        files = [str(Path(f).resolve()) for f in args.files]
    else:
        from git_files import collect_git_changed_files
        rel_paths, err = collect_git_changed_files(ref, project_root)
        if err:
            print(err, file=sys.stderr)
            return 1
        if not rel_paths:
            print(f"相对 {ref} 无源码变更")
            return 0
        files = [str((project_root / p).resolve()) for p in rel_paths]

    cmd = [
        sys.executable, str(SCRIPT_DIR / "compare_surface.py"),
        "--files", *files, "--since", ref, "--cwd", str(project_root),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    data = json.loads(proc.stdout) if proc.stdout.strip() else {"changes": [], "summary": {}}

    tmp_json = out_dir / "compare-result.json"
    tmp_json.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    enrich_cmd = [
        sys.executable, str(SCRIPT_DIR / "report_enrich.py"),
        str(tmp_json), "--output", str(tmp_json), "--cwd", str(project_root),
    ]
    if args.openapi_old:
        enrich_cmd.extend(["--openapi-old", args.openapi_old])
    if args.openapi_new:
        enrich_cmd.extend(["--openapi-new", args.openapi_new])
    if args.skip_monorepo:
        enrich_cmd.append("--skip-monorepo")
    subprocess.run(enrich_cmd, timeout=180)
    data = json.loads(tmp_json.read_text(encoding="utf-8"))

    if not args.no_ai:
        subprocess.run([
            sys.executable, str(SCRIPT_DIR / "ai_migration.py"),
            str(tmp_json), "--output", str(tmp_json),
        ], timeout=180)
        data = json.loads(tmp_json.read_text(encoding="utf-8"))

    changes = data.get("changes", [])
    if args.breaking_only:
        changes = [c for c in changes if c.get("severity") == "breaking"]
        data["changes"] = changes
        data["summary"] = {
            "total": len(changes),
            "breaking": len(changes),
            "compatible": 0,
        }
        tmp_json.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    summary = data.get("summary", {})
    semver = data.get("semver", {})
    print(f"API changes: {summary.get('total', len(changes))} total, "
          f"{summary.get('breaking', 0)} breaking")
    if semver.get("recommended_bump") not in (None, "none"):
        print(f"Semver: bump {semver.get('recommended_bump')}" +
              (f" → {semver.get('suggested_version')}" if semver.get("suggested_version") else ""))
    mono = data.get("monorepo", {})
    if mono.get("impacts"):
        print(f"Monorepo impacts: {len(mono['impacts'])} refs in {mono.get('summary', {}).get('affected_packages', 0)} packages")
    print("-" * 72)
    for c in changes:
        print(compact_line(c))
        hint = c.get("plain_summary") or c.get("migration_hint", "")
        if hint:
            print(f"         → {hint[:100]}{'…' if len(hint) > 100 else ''}")

    md_out = Path(args.output) if args.output else out_dir / "api-changelog.md"
    subprocess.run([
        sys.executable, str(SCRIPT_DIR / "render_changelog.py"),
        str(tmp_json), "--format", "md", "-o", str(md_out),
        "--title", f"API Changelog — {project_root.name}",
    ], check=True, timeout=60)

    session = {"files": files, "since": ref, "summary": summary, "change_count": len(changes)}
    (out_dir / "expert-session.json").write_text(
        json.dumps(session, ensure_ascii=False, indent=2), encoding="utf-8",
    )
    print("-" * 72)
    print(f"Markdown: {md_out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
