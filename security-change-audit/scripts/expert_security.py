#!/usr/bin/env python3
"""Expert mode: compact file:line security findings for CI / quick scan."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_OUT = Path.cwd() / ".security-change-audit" / "security-audit.md"


def main() -> int:
    parser = argparse.ArgumentParser(description="Compact security audit report")
    parser.add_argument("files", nargs="*", help="Source files")
    parser.add_argument("--diff", default="")
    parser.add_argument("--since", default="")
    parser.add_argument("--focus-diff", action="store_true")
    parser.add_argument("--breaking-only", action="store_true", help="Only critical+high")
    parser.add_argument("--output", "-o", default=str(DEFAULT_OUT))
    parser.add_argument("--max-files", type=int, default=50)
    args = parser.parse_args()

    cmd = [
        sys.executable, str(SCRIPT_DIR / "security_pipeline.py"),
        "--profile", "expert",
        "--output", args.output,
        "--max-files", str(args.max_files),
        "--no-ai",
    ]
    ref = args.since or args.diff
    if args.files:
        cmd += ["--files", *args.files]
    else:
        cmd += ["--diff", ref or "HEAD"]
        cmd.append("--focus-diff")

    proc = subprocess.run(cmd, cwd=str(SCRIPT_DIR.parent))
    if proc.returncode != 0:
        return proc.returncode

    if args.breaking_only:
        text = Path(args.output).read_text(encoding="utf-8")
        kept = [ln for ln in text.splitlines() if ln.startswith("#") or ln.startswith("-") or "[CRITICAL]" in ln or "[HIGH]" in ln or not ln.strip()]
        Path(args.output).write_text("\n".join(kept), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
