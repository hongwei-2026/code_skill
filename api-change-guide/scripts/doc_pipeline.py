#!/usr/bin/env python3
"""Full API documentation pipeline."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent


def main() -> int:
    parser = argparse.ArgumentParser(description="API change doc pipeline")
    parser.add_argument("--files", nargs="+", required=True)
    parser.add_argument("--since", default="HEAD")
    parser.add_argument("--cwd", default=".")
    parser.add_argument("--profile", choices=("beginner", "expert"), default="beginner")
    parser.add_argument("--output", "-o", required=True)
    parser.add_argument("--no-ai", action="store_true")
    parser.add_argument("--title", default="项目")
    parser.add_argument("--openapi-old")
    parser.add_argument("--openapi-new")
    parser.add_argument("--skip-monorepo", action="store_true")
    args = parser.parse_args()

    cwd = Path(args.cwd).resolve()
    tmp = Path(args.output).parent / ".pipeline-compare.json"
    tmp.parent.mkdir(parents=True, exist_ok=True)

    compare_cmd = [
        sys.executable, str(SCRIPT_DIR / "compare_surface.py"),
        "--files", *args.files, "--since", args.since, "--cwd", str(cwd),
    ]
    proc = subprocess.run(compare_cmd, capture_output=True, text=True, timeout=120)
    if proc.returncode != 0 and not proc.stdout.strip():
        print(proc.stderr, file=sys.stderr)
        return 1
    data = json.loads(proc.stdout)
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    enrich_cmd = [
        sys.executable, str(SCRIPT_DIR / "report_enrich.py"),
        str(tmp), "--output", str(tmp), "--cwd", str(cwd),
    ]
    if args.openapi_old:
        enrich_cmd.extend(["--openapi-old", args.openapi_old])
    if args.openapi_new:
        enrich_cmd.extend(["--openapi-new", args.openapi_new])
    if args.skip_monorepo:
        enrich_cmd.append("--skip-monorepo")
    subprocess.run(enrich_cmd, timeout=180)
    data = json.loads(tmp.read_text(encoding="utf-8"))

    if not args.no_ai:
        subprocess.run([
            sys.executable, str(SCRIPT_DIR / "ai_migration.py"),
            str(tmp), "--output", str(tmp),
        ], timeout=180)

    fmt = "html" if args.profile == "beginner" else "md"
    subprocess.run([
        sys.executable, str(SCRIPT_DIR / "render_changelog.py"),
        str(tmp), "--format", fmt, "-o", args.output, "--title", args.title,
    ], check=True, timeout=60)

    print(args.output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
