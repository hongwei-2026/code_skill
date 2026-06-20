#!/usr/bin/env python3
"""Live DeepSeek integration test — requires DEEPSEEK_API_KEY in the environment."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable
PARTIAL = ROOT / "fixtures" / "partial_project"
PERSP = ROOT / "fixtures" / "perspectives"


def run_live(name: str, cmd: list[str]) -> tuple[bool, str]:
    proc = subprocess.run(cmd, capture_output=True, text=True, cwd=str(ROOT), timeout=120)
    if proc.returncode != 0:
        return False, proc.stderr[:200]
    return True, proc.stdout


def main() -> int:
    if not os.environ.get("DEEPSEEK_API_KEY"):
        print("Set DEEPSEEK_API_KEY in your environment to run live AI tests.", file=sys.stderr)
        return 1
    print("=== DeepSeek Live AI Tests ===\n")
    passed = 0
    tests = [
        (
            "partial_project AI pipeline",
            [
                PY, str(ROOT / "scripts/audit_pipeline.py"),
                "--files", str(PARTIAL / "src/price.py"),
                "--tests", str(PARTIAL / "tests"),
                "--profile", "beginner",
                "--output", str(ROOT / "fixtures/demo-ai-report.html"),
                "--lens", "newcomer",
            ],
        ),
        (
            "security lens AI diagnose",
            [
                PY, str(ROOT / "scripts/audit_pipeline.py"),
                "--files", str(PERSP / "security_auth.py"),
                "--profile", "expert",
                "--output", str(ROOT / "fixtures/demo-security-expert.md"),
                "--lens", "security",
            ],
        ),
    ]

    for name, cmd in tests:
        ok, out = run_live(name, cmd)
        if not ok:
            print(f"[FAIL] {name}: {out}")
            continue
        try:
            meta = json.loads(out)
            gap_count = meta.get("gap_count", -1)
        except json.JSONDecodeError:
            gap_count = -1
        # verify AI report file
        html = ROOT / "fixtures/demo-ai-report.html"
        has_ai = html.is_file() and "AI 补充解释" in html.read_text(encoding="utf-8")
        ok2 = gap_count >= 0 and (has_ai or "security" in name)
        print(f"[{'PASS' if ok2 else 'FAIL'}] {name}: gaps={gap_count} ai_html={has_ai}")
        if ok2:
            passed += 1

    print(f"\n{passed}/{len(tests)} live tests passed")
    return 0 if passed == len(tests) else 1


if __name__ == "__main__":
    sys.exit(main())
