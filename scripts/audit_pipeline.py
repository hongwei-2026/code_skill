#!/usr/bin/env python3
"""
One-shot audit pipeline: analyze → dedupe → diagnose → report.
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


def run_cmd(cmd: list[str], *, input_text: str | None = None) -> str:
    proc = subprocess.run(
        cmd, input=input_text, capture_output=True, text=True, cwd=str(ROOT),
    )
    if proc.returncode != 0:
        raise RuntimeError(f"Command failed: {' '.join(cmd)}\n{proc.stderr}")
    return proc.stdout


def main() -> None:
    parser = argparse.ArgumentParser(description="Full change-test-audit pipeline")
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--files", nargs="+")
    src.add_argument("--diff", default="")
    src.add_argument("--stdin-diff", action="store_true")
    parser.add_argument("--tests", nargs="+", default=[], help="Test dirs for dedupe")
    parser.add_argument("--profile", choices=("beginner", "expert"), default="beginner")
    parser.add_argument("--output", help="Report output path")
    parser.add_argument("--no-ai", action="store_true")
    parser.add_argument("--lens", choices=("newcomer", "senior", "enterprise", "security"), default="newcomer")
    parser.add_argument("--path-base", default=".")
    parser.add_argument("--max-files", type=int, default=50)
    parser.add_argument("--min-confidence", default="low", choices=("high", "medium", "low"))
    parser.add_argument("--aggregate", action="store_true")
    parser.add_argument("--coverage-json", help="coverage.py or Istanbul JSON")
    parser.add_argument("--mode", default="auto", choices=("auto", "static", "full-ai"),
                        help="auto=静态优先，静态不足时 AI 兜底；static=仅静态；full-ai=全量 AI")
    args = parser.parse_args()

    py = sys.executable
    analyze_cmd = [py, str(SCRIPT_DIR / "analyze_diff.py")]

    if args.files:
        analyze_cmd += ["--files", *args.files, "--max-files", str(args.max_files)]
        analysis_json = run_cmd(analyze_cmd)
    elif args.stdin_diff:
        analyze_cmd += ["--stdin"]
        analysis_json = run_cmd(analyze_cmd, input_text=sys.stdin.read())
    else:
        analyze_cmd += ["--diff", args.diff or "HEAD", "--max-files", str(args.max_files)]
        analysis_json = run_cmd(analyze_cmd)

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        analysis_file = tmp_path / "analysis.json"
        analysis_file.write_text(analysis_json, encoding="utf-8")

        gaps_arg: list[str] = []
        coverage = None
        if args.coverage_json:
            from coverage_parser import load_coverage
            coverage = load_coverage(Path(args.coverage_json))
        if args.tests:
            dedupe_cmd = [
                py, str(SCRIPT_DIR / "dedupe_gaps.py"),
                "--analysis", str(analysis_file),
                "--tests", *args.tests, "--json",
            ]
            if args.coverage_json:
                dedupe_cmd += ["--coverage-json", args.coverage_json]
            gaps_json = run_cmd(dedupe_cmd)
            gaps_file = tmp_path / "gaps.json"
            gaps_file.write_text(gaps_json, encoding="utf-8")
            gaps_arg = ["--gaps", str(gaps_file)]

        diag_cmd = [
            py, str(SCRIPT_DIR / "ai_diagnose.py"),
            "--analysis", str(analysis_file), *gaps_arg,
            "--lens", args.lens, "--path-base", str(Path(args.path_base).resolve()),
        ]
        if args.no_ai:
            diag_cmd.append("--no-ai")

        diagnosed_json = run_cmd(diag_cmd)
        diag_data = json.loads(diagnosed_json)
        diag_file = tmp_path / "diagnosed.json"

        corpus = ""
        analysis_data = json.loads(analysis_json)
        file_contents: dict[str, str] = {}
        for f in analysis_data.get("files", []):
            fp = f.get("path", "")
            if fp:
                p = Path(fp)
                if p.is_file():
                    try:
                        file_contents[fp] = p.read_text(encoding="utf-8", errors="replace")
                    except OSError:
                        pass
        if args.tests:
            from dedupe_gaps import read_test_files
            from gap_intel import merge_diagnosis_payload

            test_file_list = read_test_files([Path(t) for t in args.tests])
            use_ai = not args.no_ai and args.mode != "static"
            diag_data = merge_diagnosis_payload(
                diag_data, analysis=analysis_data, test_files=test_file_list,
                coverage=coverage, aggregate=args.aggregate,
                min_confidence=args.min_confidence,
                mode=args.mode, use_ai=use_ai,
                lens=args.lens, file_contents=file_contents,
            )
        else:
            from gap_intel import merge_diagnosis_payload

            use_ai = not args.no_ai and args.mode != "static"
            diag_data = merge_diagnosis_payload(
                diag_data, analysis=analysis_data,
                aggregate=args.aggregate, min_confidence=args.min_confidence,
                mode=args.mode, use_ai=use_ai,
                lens=args.lens, file_contents=file_contents,
            )

        diagnosed_json = json.dumps(diag_data, ensure_ascii=False)
        diag_file.write_text(diagnosed_json, encoding="utf-8")

        out_path = args.output
        if args.profile == "beginner" and not out_path:
            out_path = str(Path.cwd() / "test-audit-report.html")

        render_cmd = [
            py, str(SCRIPT_DIR / "render_report.py"),
            "--input", str(diag_file), "--profile", args.profile,
        ]
        if out_path:
            render_cmd += ["--output", out_path]

        report_out = run_cmd(render_cmd)

    if out_path:
        data = json.loads(diagnosed_json)
        stats = data.get("stats", {})
        print(json.dumps({
            "ok": True, "profile": args.profile,
            "output": out_path,
            "gap_count": data.get("gap_count", stats.get("gap_count_full", 0)),
            "gap_count_focus": data.get("gap_count_focus", stats.get("gap_count_focus", 0)),
            "weak_coverage_count": stats.get("weak_coverage_count", 0),
            "stats": stats,
        }, ensure_ascii=False))
    else:
        print(report_out)


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as e:
        print(str(e), file=sys.stderr)
        sys.exit(1)
