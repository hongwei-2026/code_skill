#!/usr/bin/env python3
"""Analyze source files or git diff for security findings."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT = SCRIPT_DIR.parent

from scan_rules import dedupe_findings, scan_file_content, sort_findings  # noqa: E402


def _git_added_lines(path: Path, ref: str, cwd: Path) -> set[int] | None:
    """Return 1-based line numbers added in diff for path (None = scan whole file)."""
    try:
        proc = subprocess.run(
            ["git", "diff", ref, "-U0", "--", str(path.relative_to(cwd)) if path.is_relative_to(cwd) else str(path)],
            capture_output=True, text=True, timeout=30, cwd=str(cwd),
        )
        if proc.returncode != 0:
            return None
    except (FileNotFoundError, subprocess.TimeoutExpired, ValueError):
        return None

    added: set[int] = set()
    current_new = 0
    for line in proc.stdout.splitlines():
        if line.startswith("@@"):
            parts = line.split("+")
            if len(parts) > 1:
                try:
                    current_new = int(parts[1].split(",")[0]) - 1
                except ValueError:
                    current_new = 0
            continue
        if line.startswith("+") and not line.startswith("+++"):
            current_new += 1
            added.add(current_new)
        elif line.startswith(" ") or line.startswith("-"):
            if not line.startswith("---"):
                if line.startswith(" "):
                    current_new += 1
    return added if added else None


def analyze_files(
    files: list[str],
    *,
    diff_ref: str = "",
    cwd: Path | None = None,
    focus_diff: bool = False,
) -> dict:
    cwd = cwd or Path.cwd()
    all_findings = []
    scanned = []
    errors = []

    for fp in files:
        path = Path(fp).resolve()
        if not path.is_file():
            errors.append({"path": fp, "error": "file not found"})
            continue
        try:
            content = path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            errors.append({"path": str(path), "error": str(exc)})
            continue

        only_added = None
        if focus_diff and diff_ref:
            only_added = _git_added_lines(path, diff_ref, cwd)

        findings = scan_file_content(str(path), content, only_added_lines=only_added)
        all_findings.extend(findings)
        scanned.append({"path": str(path), "lines": len(content.splitlines()), "finding_count": len(findings)})

    deduped = sort_findings(dedupe_findings(all_findings))
    by_severity: dict[str, int] = {}
    for f in deduped:
        by_severity[f.severity] = by_severity.get(f.severity, 0) + 1

    return {
        "findings": [f.to_dict() for f in deduped],
        "stats": {
            "files_scanned": len(scanned),
            "total_findings": len(deduped),
            "by_severity": by_severity,
        },
        "files": scanned,
        "errors": errors,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Security static analysis for source files")
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--files", nargs="+", help="Source files to scan")
    src.add_argument("--diff", nargs="?", const="HEAD", default=None, help="Git ref for changed files")
    parser.add_argument("--focus-diff", action="store_true", help="Only scan added lines in diff")
    parser.add_argument("--max-files", type=int, default=50)
    parser.add_argument("--json", action="store_true", help="Print JSON to stdout")
    parser.add_argument("--output", "-o", help="Write JSON to file")
    args = parser.parse_args()

    cwd = Path.cwd()
    files: list[str] = []
    diff_ref = ""

    if args.files:
        files = [str(Path(f).resolve()) for f in args.files[: args.max_files or None]]
    else:
        from git_files import collect_git_changed_files

        diff_ref = args.diff or "HEAD"
        paths, err = collect_git_changed_files(diff_ref, cwd)
        if err and not paths:
            print(err, file=sys.stderr)
            return 1
        files = paths[: args.max_files] if args.max_files else paths

    if not files:
        result = {"findings": [], "stats": {"files_scanned": 0, "total_findings": 0, "by_severity": {}}, "files": [], "errors": []}
    else:
        result = analyze_files(files, diff_ref=diff_ref, cwd=cwd, focus_diff=args.focus_diff or bool(diff_ref))

    text = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output:
        Path(args.output).write_text(text, encoding="utf-8")
    if args.json or not args.output:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
