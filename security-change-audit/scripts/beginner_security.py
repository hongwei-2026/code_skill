#!/usr/bin/env python3
"""
Default entry for security audit: scan + visual HTML repair guide.

  python scripts/beginner_security.py src/auth.py --open
  python scripts/beginner_security.py --diff HEAD --open
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import webbrowser
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_OUT = Path.cwd() / ".security-change-audit" / "security-guide.html"


def main() -> int:
    parser = argparse.ArgumentParser(description="Security audit with HTML repair guide")
    parser.add_argument("files", nargs="*", help="Source files to scan")
    parser.add_argument("--diff", default="", help="Scan git-changed files vs ref")
    parser.add_argument("--since", default="", help="Alias for --diff")
    parser.add_argument("--focus-diff", action="store_true", help="Only scan added lines")
    parser.add_argument("--output", "-o", default=str(DEFAULT_OUT))
    parser.add_argument("--no-ai", action="store_true")
    parser.add_argument("--open", action="store_true")
    parser.add_argument("--max-files", type=int, default=50)
    args = parser.parse_args()

    cmd = [
        sys.executable, str(SCRIPT_DIR / "security_pipeline.py"),
        "--profile", "beginner",
        "--output", args.output,
        "--max-files", str(args.max_files),
    ]
    if args.no_ai:
        cmd.append("--no-ai")
    if args.focus_diff:
        cmd.append("--focus-diff")

    ref = args.since or args.diff
    if args.files:
        cmd += ["--files", *args.files]
    else:
        cmd += ["--diff", ref or "HEAD", "--focus-diff"]

    proc = subprocess.run(cmd, cwd=str(SCRIPT_DIR.parent))
    if proc.returncode != 0:
        return proc.returncode

    out = Path(args.output).resolve()
    print(f"安全修复指南: {out}")
    if args.open and out.is_file():
        webbrowser.open(out.as_uri())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
