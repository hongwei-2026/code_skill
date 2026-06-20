#!/usr/bin/env python3
"""Self-test suite for security-change-audit."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "fixtures"
SCRIPTS = ROOT / "scripts"

passed = 0
failed = 0


def ok(name: str) -> None:
    global passed
    passed += 1
    print(f"  OK  {name}")


def fail(name: str, detail: str = "") -> None:
    global failed
    failed += 1
    print(f"  FAIL {name}" + (f": {detail}" if detail else ""))


def run_py(args: list[str], *, cwd: Path | None = None) -> tuple[int, str]:
    proc = subprocess.run(
        [sys.executable, *args],
        capture_output=True, text=True, cwd=str(cwd or ROOT),
    )
    return proc.returncode, proc.stdout + proc.stderr


def test_validate_skill() -> None:
    code, out = run_py([str(SCRIPTS / "validate_skill.py"), str(ROOT)])
    if code == 0 and "valid" in out.lower():
        ok("validate_skill")
    else:
        fail("validate_skill", out.strip())


def test_scan_vulnerable_fixture() -> None:
    code, out = run_py([
        str(SCRIPTS / "analyze_security.py"),
        "--files", str(FIXTURES / "vulnerable_sample.py"), "--json",
    ])
    if code != 0:
        fail("analyze vulnerable", out)
        return
    data = json.loads(out)
    rules = {f["rule_id"] for f in data.get("findings", [])}
    expected = {"sql_injection", "command_injection", "insecure_deserialization", "hardcoded_secret"}
    if expected.issubset(rules):
        ok("detect core vulns in fixture")
    else:
        fail("detect core vulns", f"missing {expected - rules}")


def test_scan_safe_fixture() -> None:
    code, out = run_py([
        str(SCRIPTS / "analyze_security.py"),
        "--files", str(FIXTURES / "safe_sample.py"), "--json",
    ])
    data = json.loads(out)
    if data.get("stats", {}).get("total_findings", 99) == 0:
        ok("safe fixture clean")
    else:
        fail("safe fixture", f"found {data.get('stats')}")


def test_html_pipeline() -> None:
    out_html = ROOT / "fixtures" / ".tmp_security_guide.html"
    try:
        code, out = run_py([
            str(SCRIPTS / "security_pipeline.py"),
            "--files", str(FIXTURES / "vulnerable_sample.py"),
            "--profile", "beginner",
            "--output", str(out_html),
        ])
        if code == 0 and out_html.is_file() and "security-change-audit" in out_html.read_text(encoding="utf-8"):
            ok("html pipeline")
        else:
            fail("html pipeline", out)
    finally:
        if out_html.is_file():
            out_html.unlink()


def test_expert_pipeline() -> None:
    out_md = ROOT / "fixtures" / ".tmp_security_audit.md"
    try:
        code, _ = run_py([
            str(SCRIPTS / "security_pipeline.py"),
            "--files", str(FIXTURES / "vulnerable_sample.py"),
            "--profile", "expert",
            "--output", str(out_md),
        ])
        text = out_md.read_text(encoding="utf-8") if out_md.is_file() else ""
        if code == 0 and "[CRITICAL]" in text:
            ok("expert pipeline")
        else:
            fail("expert pipeline")
    finally:
        if out_md.is_file():
            out_md.unlink()


def test_dedupe_and_sort() -> None:
    sys.path.insert(0, str(SCRIPTS))
    from scan_rules import Finding, dedupe_findings, sort_findings

    a = Finding("sql_injection", "sql_injection", "SQL", "critical", "CWE-89", "A03", "f.py", 1, "x", "fix")
    b = Finding("sql_injection", "sql_injection", "SQL", "critical", "CWE-89", "A03", "f.py", 1, "x", "fix")
    c = Finding("xss", "xss", "XSS", "high", "CWE-79", "A03", "f.py", 2, "y", "fix")
    deduped = dedupe_findings([a, b, c])
    sorted_f = sort_findings(deduped)
    if len(deduped) == 2 and sorted_f[0].severity == "critical":
        ok("dedupe + sort")
    else:
        fail("dedupe + sort")


def test_empty_files() -> None:
    code, out = run_py([str(SCRIPTS / "analyze_security.py"), "--files", str(ROOT / "SKILL.md"), "--json"])
    if code == 0:
        ok("non-source file no crash")
    else:
        fail("non-source scan", out)


def test_adversarial_fixtures() -> None:
    adv = SCRIPTS / "run_adversarial_tests.py"
    if not adv.is_file():
        ok("adversarial fixtures (skipped — no runner)")
        return
    code, out = run_py([str(adv)])
    if code == 0 and "0 failed" in out:
        ok("adversarial fixtures")
    else:
        fail("adversarial fixtures", out.strip()[-800:])


def test_breaker_fixtures() -> None:
    brk = SCRIPTS / "run_breaker_tests.py"
    if not brk.is_file():
        ok("breaker fixtures (skipped — no runner)")
        return
    code, out = run_py([str(brk)])
    if code == 0 and "0 failed" in out:
        ok("breaker fixtures")
    else:
        fail("breaker fixtures", out.strip()[-800:])


def main() -> int:
    print("security-change-audit self_test")
    test_validate_skill()
    test_scan_vulnerable_fixture()
    test_scan_safe_fixture()
    test_html_pipeline()
    test_expert_pipeline()
    test_dedupe_and_sort()
    test_empty_files()
    test_adversarial_fixtures()
    test_breaker_fixtures()
    print(f"\n{passed} passed, {failed} failed")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
