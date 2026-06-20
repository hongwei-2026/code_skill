#!/usr/bin/env python3
"""
Security audit pipeline: analyze → explain → render.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT = SCRIPT_DIR.parent
DEFAULT_OUT = Path.cwd() / ".security-change-audit"


def run_cmd(cmd: list[str]) -> str:
    proc = subprocess.run(cmd, capture_output=True, text=True, cwd=str(ROOT))
    if proc.returncode != 0:
        raise RuntimeError(f"{' '.join(cmd)}\n{proc.stderr}")
    return proc.stdout


def enrich_findings(data: dict, *, no_ai: bool) -> dict:
    from plain_explain import explain_finding

    for f in data.get("findings") or []:
        f["explain"] = explain_finding(f)
    return data


def main() -> int:
    parser = argparse.ArgumentParser(description="security-change-audit pipeline")
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--files", nargs="+")
    src.add_argument("--diff", default="")
    parser.add_argument("--focus-diff", action="store_true")
    parser.add_argument("--profile", choices=("beginner", "expert"), default="beginner")
    parser.add_argument("--output", "-o")
    parser.add_argument("--no-ai", action="store_true")
    parser.add_argument("--max-files", type=int, default=50)
    args = parser.parse_args()

    py = sys.executable
    analyze_cmd = [py, str(SCRIPT_DIR / "analyze_security.py"), "--json"]
    if args.files:
        analyze_cmd += ["--files", *args.files, "--max-files", str(args.max_files)]
    else:
        analyze_cmd += ["--diff", args.diff or "HEAD", "--max-files", str(args.max_files)]
        if args.focus_diff:
            analyze_cmd.append("--focus-diff")

    raw = run_cmd(analyze_cmd)
    data = enrich_findings(json.loads(raw), no_ai=args.no_ai)

    out_dir = DEFAULT_OUT
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.profile == "expert":
        md_path = Path(args.output) if args.output else out_dir / "security-audit.md"
        lines = ["# Security Audit Report", ""]
        stats = data.get("stats", {})
        lines.append(f"- Files scanned: {stats.get('files_scanned', 0)}")
        lines.append(f"- Findings: {stats.get('total_findings', 0)}")
        lines.append("")
        for f in data.get("findings") or []:
            lines.append(
                f"[{f.get('severity','?').upper()}] {f.get('file')}:{f.get('line')} "
                f"{f.get('label')} ({f.get('cwe')})"
            )
            lines.append(f"  > {f.get('snippet', '')[:120]}")
            lines.append(f"  fix: {f.get('fix_hint', '')}")
            lines.append("")
        md_path.write_text("\n".join(lines), encoding="utf-8")
        print(md_path)
        for f in data.get("findings") or []:
            print(f"[{f.get('severity','?').upper()}] {f.get('file')}:{f.get('line')} {f.get('label')}")
        return 0

    html_path = Path(args.output) if args.output else out_dir / "security-guide.html"
    with tempfile.TemporaryDirectory() as tmp:
        jpath = Path(tmp) / "data.json"
        jpath.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        run_cmd([py, str(SCRIPT_DIR / "render_security_report.py"), "-i", str(jpath), "-o", str(html_path)])
    print(html_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
