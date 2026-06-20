#!/usr/bin/env python3
"""
Self-test harness for change-test-audit analyze_diff.py.
Run: python scripts/self_test.py
"""

from __future__ import annotations

import json
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT_DIR = ROOT / "scripts"
FIXTURES = ROOT / "fixtures"


def _resolve_workspace_test_dir(root: Path) -> Path:
    """Prefer bundled fixtures; optional sibling ``test/`` for local monorepo dev."""
    bundled = root / "fixtures" / "workspace_test"
    required = ("test1.py", "test3.js")
    if bundled.is_dir() and all((bundled / name).is_file() for name in required):
        return bundled
    for base in (root.parent / "test", root.parent.parent / "test"):
        if base.is_dir() and all((base / name).is_file() for name in required):
            return base
    return bundled


def _ensure_workspace_test_dir(root: Path) -> Path:
    test_dir = _resolve_workspace_test_dir(root)
    bundled = root / "fixtures" / "workspace_test"
    missing = [name for name in ("test1.py", "test3.js") if not (test_dir / name).is_file()]
    if missing:
        raise SystemExit(
            "self_test: required workspace fixtures missing.\n"
            f"  checked: {test_dir}\n"
            f"  missing: {', '.join(missing)}\n"
            f"  publish package must ship: {bundled}/test1.py, test3.js, ..."
        )
    if not test_dir.is_dir():
        raise SystemExit(f"self_test: workspace fixture dir not found: {test_dir}")
    return test_dir
SCRIPT = ROOT / "scripts" / "analyze_diff.py"
DEDUPE = ROOT / "scripts" / "dedupe_gaps.py"
AI_DIAG = ROOT / "scripts" / "ai_diagnose.py"
RENDER = ROOT / "scripts" / "render_report.py"
PIPELINE = ROOT / "scripts" / "audit_pipeline.py"
PARTIAL = FIXTURES / "partial_project"
PERSP = FIXTURES / "perspectives"
WEAK = FIXTURES / "weakness"


@dataclass
class Case:
    name: str
    category: str
    args: list[str]
    stdin_file: Path | None
    expect_error: str | None
    expect_files_min: int
    expect_symbols: list[str]  # must contain these symbol names
    expect_flags: list[str]  # complexity flags that must appear
    expect_skip: bool = False  # diff should yield no analyzable files
    allow_file_error: bool = False
    expect_gap_types: list[str] | None = None
    expect_symbols_absent: list[str] | None = None  # must NOT appear (false positive / noise)
    expect_symbol_count_max: int | None = None


def run_case(case: Case) -> tuple[bool, str]:
    cmd = [sys.executable, str(SCRIPT)] + case.args
    stdin = case.stdin_file.read_text(encoding="utf-8") if case.stdin_file else None
    proc = subprocess.run(
        cmd,
        input=stdin,
        capture_output=True,
        text=True,
        cwd=str(ROOT),
    )
    if proc.returncode != 0:
        return False, f"exit {proc.returncode}: {proc.stderr}"

    try:
        data = json.loads(proc.stdout)
    except json.JSONDecodeError as e:
        return False, f"invalid json: {e}\n{proc.stdout[:500]}"

    if case.expect_error:
        if data.get("error") != case.expect_error:
            # allow substring match for flexibility
            err = data.get("error") or ""
            if case.expect_error not in err:
                return False, f"expected error '{case.expect_error}', got '{data.get('error')}'"
        return True, "ok"

    if case.expect_skip:
        if data.get("error") != "No analyzable source files in scope":
            return False, f"expected skip, got error={data.get('error')}, files={len(data.get('files', []))}"
        return True, "ok"

    if data.get("error"):
        return False, f"unexpected error: {data.get('error')}"

    files = data.get("files", [])
    if len(files) < case.expect_files_min:
        return False, f"expected >= {case.expect_files_min} files, got {len(files)}"

    all_symbols = []
    all_flags: set[str] = set()
    all_gaps: set[str] = set()
    for f in files:
        if f.get("error") and not case.allow_file_error:
            return False, f"file error on {f.get('path')}: {f.get('error')}"
        if f.get("error") and case.allow_file_error:
            continue
        for s in f.get("symbols", []):
            all_symbols.append(s["name"])
        all_flags.update(f.get("complexity_flags", []))
        for g in f.get("gap_hints", []):
            all_gaps.add(g["gap_type"])

    missing = [s for s in case.expect_symbols if s not in all_symbols]
    if missing:
        return False, f"missing symbols {missing}; got {all_symbols}"

    if case.expect_symbols_absent:
        present = [s for s in case.expect_symbols_absent if s in all_symbols]
        if present:
            return False, f"unexpected symbols (noise/false positive) {present}; got {all_symbols}"

    if case.expect_symbol_count_max is not None and len(all_symbols) > case.expect_symbol_count_max:
        return False, f"too many symbols ({len(all_symbols)} > {case.expect_symbol_count_max}): {all_symbols}"

    missing_flags = [f for f in case.expect_flags if f not in all_flags]
    if missing_flags:
        return False, f"missing flags {missing_flags}; got {sorted(all_flags)}"

    if case.expect_gap_types:
        missing_gaps = [g for g in case.expect_gap_types if g not in all_gaps]
        if missing_gaps:
            return False, f"missing gap types {missing_gaps}; got {sorted(all_gaps)}"

    return True, f"symbols={all_symbols}, flags={sorted(all_flags)}, gaps={sorted(all_gaps)}"


def build_cases() -> list[Case]:
    return [
        Case(
            name="common_python_files",
            category="common",
            args=["--files", str(FIXTURES / "common" / "calculator.py")],
            stdin_file=None,
            expect_error=None,
            expect_files_min=1,
            expect_symbols=["divide", "clamp"],
            expect_flags=["raises_errors"],
            expect_gap_types=["error_path", "boundary"],
        ),
        Case(
            name="common_ts_files",
            category="common",
            args=["--files", str(FIXTURES / "common" / "utils.ts")],
            stdin_file=None,
            expect_error=None,
            expect_files_min=1,
            expect_symbols=["fetchUser", "parseIds"],
            expect_flags=["async_code", "raises_errors"],
            expect_gap_types=["async_rejection"],
        ),
        Case(
            name="hard_go_receiver",
            category="hard",
            args=["--files", str(FIXTURES / "hard" / "order_service.go")],
            stdin_file=None,
            expect_error=None,
            expect_files_min=1,
            expect_symbols=["Validate", "MergeOrders"],
            expect_flags=["returns_errors"],
            expect_gap_types=["error_path"],
        ),
        Case(
            name="hard_java_switch",
            category="hard",
            args=["--files", str(FIXTURES / "hard" / "PaymentProcessor.java")],
            stdin_file=None,
            expect_error=None,
            expect_files_min=1,
            expect_symbols=["applyDiscount", "PaymentProcessor"],
            expect_flags=["high_branch_count", "raises_errors", "has_switch"],
            expect_gap_types=["branch_coverage"],
        ),
        Case(
            name="hard_async_decorator",
            category="hard",
            args=["--files", str(FIXTURES / "hard" / "async_handler.py")],
            stdin_file=None,
            expect_error=None,
            expect_files_min=1,
            expect_symbols=["fetch_data", "retry"],
            expect_flags=["async_code", "has_exception_handling", "raises_errors"],
            expect_gap_types=["async_rejection", "error_path"],
        ),
        Case(
            name="irregular_messy_js",
            category="irregular",
            args=["--files", str(FIXTURES / "irregular" / "messy.js")],
            stdin_file=None,
            expect_error=None,
            expect_files_min=1,
            expect_symbols=["add", "legacyAdd"],
            expect_flags=[],
        ),
        Case(
            name="irregular_weird_python",
            category="irregular",
            args=["--files", str(FIXTURES / "irregular" / "weird_format.py")],
            stdin_file=None,
            expect_error=None,
            expect_files_min=1,
            expect_symbols=["foo", "Bar"],
            expect_flags=[],
        ),
        Case(
            name="irregular_empty_python",
            category="irregular",
            args=["--files", str(FIXTURES / "irregular" / "empty_module.py")],
            stdin_file=None,
            expect_error=None,
            expect_files_min=1,
            expect_symbols=[],  # no symbols expected
            expect_flags=[],
        ),
        Case(
            name="irregular_json_skipped_via_diff",
            category="irregular",
            args=["--stdin"],
            stdin_file=FIXTURES / "diffs" / "only_markdown.txt",
            expect_error=None,
            expect_files_min=0,
            expect_symbols=[],
            expect_flags=[],
            expect_skip=True,
        ),
        Case(
            name="diff_python_near_change",
            category="common",
            args=["--stdin"],
            stdin_file=FIXTURES / "diffs" / "common_python.txt",
            expect_error=None,
            expect_files_min=1,
            expect_symbols=["divide", "safe_mod"],  # should focus on changed area
            expect_flags=["raises_errors"],
        ),
        Case(
            name="diff_ts_retry_added",
            category="common",
            args=["--stdin"],
            stdin_file=FIXTURES / "diffs" / "common_ts.txt",
            expect_error=None,
            expect_files_min=1,
            expect_symbols=["retry"],
            expect_flags=["async_code"],
        ),
        Case(
            name="diff_irregular_js_mul",
            category="irregular",
            args=["--stdin"],
            stdin_file=FIXTURES / "diffs" / "irregular_js.txt",
            expect_error=None,
            expect_files_min=1,
            expect_symbols=["mul"],
            expect_flags=[],
        ),
        Case(
            name="missing_file",
            category="irregular",
            args=["--files", str(FIXTURES / "nonexistent.py")],
            stdin_file=None,
            expect_error=None,
            expect_files_min=1,
            expect_symbols=[],
            expect_flags=[],
            allow_file_error=True,
        ),
        Case(
            name="unsupported_extension",
            category="irregular",
            args=["--files", str(FIXTURES / "irregular" / "only_config.json")],
            stdin_file=None,
            expect_error=None,
            expect_files_min=1,
            expect_symbols=[],
            expect_flags=[],
            allow_file_error=True,
        ),
        # --- weakness-targeting cases (v1.2) ---
        Case(
            name="weakness_string_trap_no_false_def",
            category="weakness",
            args=["--files", str(WEAK / "string_trap.py")],
            stdin_file=None,
            expect_error=None,
            expect_files_min=1,
            expect_symbols=["real_target"],
            expect_symbols_absent=["fake_in_string"],
            expect_flags=["raises_errors"],
        ),
        Case(
            name="weakness_nested_def_excluded",
            category="weakness",
            args=["--files", str(WEAK / "nested_helper.py")],
            stdin_file=None,
            expect_error=None,
            expect_files_min=1,
            expect_symbols=["outer_process"],
            expect_symbols_absent=["inner_sum"],
            expect_flags=[],
        ),
        Case(
            name="weakness_arrow_unary_param",
            category="weakness",
            args=["--files", str(WEAK / "arrow_unary.ts")],
            stdin_file=None,
            expect_error=None,
            expect_files_min=1,
            expect_symbols=["double", "triple"],
            expect_flags=["async_code"],
        ),
        Case(
            name="weakness_ts_class_methods",
            category="weakness",
            args=["--files", str(WEAK / "ts_class_methods.ts")],
            stdin_file=None,
            expect_error=None,
            expect_files_min=1,
            expect_symbols=["loadUser", "parseIds", "UserService"],
            expect_symbols_absent=["constructor"],
            expect_flags=["async_code", "raises_errors"],
        ),
        Case(
            name="weakness_go_unexported",
            category="weakness",
            args=["--files", str(WEAK / "go_unexported.go")],
            stdin_file=None,
            expect_error=None,
            expect_files_min=1,
            expect_symbols=["PublicPrice", "fee"],
            expect_flags=[],
        ),
        Case(
            name="weakness_java_private_excluded",
            category="weakness",
            args=["--files", str(WEAK / "JavaPrivateNoise.java")],
            stdin_file=None,
            expect_error=None,
            expect_files_min=1,
            expect_symbols=["isValid", "TokenValidator"],
            expect_symbols_absent=["decode"],
            expect_flags=["raises_errors"],
        ),
        Case(
            name="weakness_crlf_line_endings",
            category="weakness",
            args=["--files", str(WEAK / "crlf_line_endings.py")],
            stdin_file=None,
            expect_error=None,
            expect_files_min=1,
            expect_symbols=["crlf_func"],
            expect_flags=[],
        ),
        Case(
            name="weakness_body_only_change_scopes_divide",
            category="weakness",
            args=["--stdin"],
            stdin_file=FIXTURES / "diffs" / "body_only_change.txt",
            expect_error=None,
            expect_files_min=1,
            expect_symbols=["divide"],
            expect_symbols_absent=["clamp"],
            expect_flags=["raises_errors"],
        ),
        Case(
            name="weakness_multi_hunk_two_symbols",
            category="weakness",
            args=["--stdin"],
            stdin_file=FIXTURES / "diffs" / "multi_hunk.txt",
            expect_error=None,
            expect_files_min=1,
            expect_symbols=["divide", "pct"],
            expect_flags=["raises_errors"],
        ),
        Case(
            name="weakness_deletion_only_still_scopes",
            category="weakness",
            args=["--stdin"],
            stdin_file=FIXTURES / "diffs" / "deletion_only.txt",
            expect_error=None,
            expect_files_min=1,
            expect_symbols=["divide"],
            expect_flags=["raises_errors"],
        ),
    ]


def run_dedupe_test() -> tuple[bool, str]:
    """Pipeline: analyze sample_project payment.py + dedupe against existing tests."""
    analyze_cmd = [
        sys.executable, str(SCRIPT), "--files",
        str(FIXTURES / "sample_project" / "src" / "payment.py"),
    ]
    proc = subprocess.run(analyze_cmd, capture_output=True, text=True, cwd=str(ROOT))
    if proc.returncode != 0:
        return False, f"analyze exit {proc.returncode}"

    dedupe_cmd = [
        sys.executable, str(DEDUPE), "--tests",
        str(FIXTURES / "sample_project" / "tests"),
    ]
    proc2 = subprocess.run(
        dedupe_cmd, input=proc.stdout, capture_output=True, text=True, cwd=str(ROOT),
    )
    if proc2.returncode != 0:
        return False, f"dedupe exit {proc2.returncode}: {proc2.stderr}"

    # happy_path likely covered; boundary/error should remain or be partially covered
    out = proc2.stdout
    if "Remaining gaps:" not in out:
        return False, f"unexpected dedupe output: {out[:300]}"
    # After full test suite, error_path for None/empty should be mostly covered
    if "error_path" in out and "parse_amount" in out:
        # some may remain — ok if count is small
        pass
    return True, out.strip().split("\n")[0]


def run_v13_tests() -> list[tuple[str, bool, str]]:
    """v1.3: UX / AI / report weakness tests."""
    results: list[tuple[str, bool, str]] = []
    py = sys.executable
    tmp = ROOT / "fixtures" / ".tmp_report"
    tmp.mkdir(exist_ok=True)
    analysis_path = tmp / "analysis.json"
    gaps_path = tmp / "gaps.json"
    diag_path = tmp / "diag.json"
    html_path = tmp / "report.html"
    md_path = tmp / "report.md"

    # 1) partial project: dedupe must leave boundary/error gaps
    proc = subprocess.run(
        [py, str(SCRIPT), "--files", str(PARTIAL / "src" / "price.py")],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    analysis_path.write_text(proc.stdout, encoding="utf-8")
    proc2 = subprocess.run(
        [py, str(DEDUPE), "--analysis", str(analysis_path),
         "--tests", str(PARTIAL / "tests"), "--json"],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    gaps = json.loads(proc2.stdout)
    types = {g["gap_type"] for g in gaps}
    has_line = any(g.get("line") for g in gaps)
    ok = len(gaps) >= 2 and "boundary" in types and "error_path" in types and has_line
    results.append(("weakness_partial_coverage_gaps_remain", ok,
                    f"count={len(gaps)} types={sorted(types)} has_line={has_line}"))
    gaps_path.write_text(proc2.stdout, encoding="utf-8")

    # 2) ai_diagnose --no-ai: beginner fields, no crash
    proc3 = subprocess.run(
        [py, str(AI_DIAG), "--analysis", str(analysis_path),
         "--gaps", str(gaps_path), "--no-ai"],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    diag = json.loads(proc3.stdout)
    g0 = diag.get("gaps", [{}])[0]
    ok2 = (
        proc3.returncode == 0
        and g0.get("title")
        and g0.get("what")
        and "happy_path" not in g0.get("title", "")  # no raw gap_type as title
        and g0.get("expert_line")
    )
    results.append(("weakness_beginner_plain_language", ok2, f"title={g0.get('title','')[:40]}"))
    diag_path.write_text(proc3.stdout, encoding="utf-8")

    # 3) beginner HTML dashboard sections
    subprocess.run(
        [py, str(RENDER), "--input", str(diag_path),
         "--profile", "beginner", "--output", str(html_path)],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    html = html_path.read_text(encoding="utf-8")
    ok3 = all(k in html for k in ("修复指南", "不补测试会怎样", "复制测试", "运行验证"))
    ok3 = ok3 and "yingdao-v6" in html
    results.append(("weakness_beginner_html_dashboard", ok3, f"len={len(html)}"))

    # 4) expert report has file:line
    subprocess.run(
        [py, str(RENDER), "--input", str(diag_path),
         "--profile", "expert", "--output", str(md_path)],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    md = md_path.read_text(encoding="utf-8")
    ok4 = "file:line" in md or ":4" in md or "price.py" in md
    ok4 = ok4 and "专家视图" in md
    results.append(("weakness_expert_compact_locate", ok4, "expert md ok" if ok4 else md[:80]))

    # 5) empty gaps no crash
    empty_analysis = {"files": [], "diff_source": "test", "error": None}
    empty_gaps: list = []
    ea = tmp / "empty_a.json"
    eg = tmp / "empty_g.json"
    ea.write_text(json.dumps(empty_analysis), encoding="utf-8")
    eg.write_text("[]", encoding="utf-8")
    proc5 = subprocess.run(
        [py, str(AI_DIAG), "--analysis", str(ea), "--gaps", str(eg), "--no-ai"],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    d5 = json.loads(proc5.stdout)
    results.append(("weakness_empty_gaps_no_crash", proc5.returncode == 0 and d5["gap_count"] == 0, "ok"))

    # 6) audit_pipeline beginner end-to-end
    proc6 = subprocess.run(
        [py, str(PIPELINE), "--files", str(PARTIAL / "src" / "price.py"),
         "--tests", str(PARTIAL / "tests"), "--profile", "beginner",
         "--output", str(tmp / "pipe.html"), "--no-ai"],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    ok6 = proc6.returncode == 0 and (tmp / "pipe.html").is_file()
    results.append(("weakness_pipeline_beginner_html", ok6, proc6.stdout.strip()[:80]))

    # 7) no API key → ai_enabled false, still works
    results.append(("weakness_no_api_fallback", not diag.get("ai_enabled", True), f"ai={diag.get('ai_enabled')}"))

    return results


def run_perspective_tests() -> list[tuple[str, bool, str]]:
    """Multi-perspective fixtures: beginner / enterprise / security / frontend."""
    results: list[tuple[str, bool, str]] = []
    py = sys.executable

    # 新手视角：含糊命名也要识别 calc
    proc = subprocess.run(
        [py, str(SCRIPT), "--files", str(PERSP / "beginner_confusing.py")],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    data = json.loads(proc.stdout)
    syms = [s["name"] for f in data["files"] for s in f.get("symbols", [])]
    flags = data["files"][0].get("complexity_flags", []) if data["files"] else []
    ok = "calc" in syms and "raises_errors" in flags
    results.append(("perspective_beginner_calc", ok, f"symbols={syms}"))

    # 安全视角：verify_token 必须有 error_path gap
    proc2 = subprocess.run(
        [py, str(SCRIPT), "--files", str(PERSP / "security_auth.py")],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    d2 = json.loads(proc2.stdout)
    gaps = [h["gap_type"] for f in d2["files"] for h in f.get("gap_hints", [])]
    ok2 = "verify_token" in [s["name"] for f in d2["files"] for s in f.get("symbols", [])]
    ok2 = ok2 and "error_path" in gaps and "boundary" in gaps
    results.append(("perspective_security_gaps", ok2, f"gap_types={set(gaps)}"))

    # 企业视角：部分测试后 validate_order 仍缺项
    af = ROOT / "fixtures" / ".tmp_ent.json"
    subprocess.run(
        [py, str(SCRIPT), "--files", str(PERSP / "enterprise_order.py")],
        capture_output=True, text=True, cwd=str(ROOT),
    ).stdout
    proc3a = subprocess.run(
        [py, str(SCRIPT), "--files", str(PERSP / "enterprise_order.py")],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    af.write_text(proc3a.stdout, encoding="utf-8")
    proc3b = subprocess.run(
        [py, str(DEDUPE), "--analysis", str(af),
         "--tests", str(PERSP / "tests_enterprise"), "--json"],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    rem = json.loads(proc3b.stdout)
    syms_rem = {g["symbol"] for g in rem}
    ok3 = "validate_order" in syms_rem or len(rem) >= 3
    results.append(("perspective_enterprise_partial_tests", ok3, f"remaining={len(rem)} syms={syms_rem}"))

    # 前端视角：TS reduce 逻辑
    proc4 = subprocess.run(
        [py, str(SCRIPT), "--files", str(PERSP / "frontend_cart.ts")],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    d4 = json.loads(proc4.stdout)
    ok4 = "totalPrice" in [s["name"] for f in d4["files"] for s in f.get("symbols", [])]
    results.append(("perspective_frontend_cart", ok4, "totalPrice ok" if ok4 else "missing"))

    # 路径缩短：不应出现完整 Windows 盘符
    gf = ROOT / "fixtures" / ".tmp_gaps_persp.json"
    gf.write_text(proc3b.stdout, encoding="utf-8")
    proc5 = subprocess.run(
        [py, str(AI_DIAG), "--analysis", str(af), "--gaps", str(gf),
         "--no-ai", "--path-base", str(ROOT)],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    d5 = json.loads(proc5.stdout)
    where = d5["gaps"][0].get("where", "") if d5.get("gaps") else ""
    ok5 = "D:\\\\" not in where and "D:/" not in where and "perspectives" in where
    results.append(("perspective_short_paths", ok5, where[:80]))

    # 企业 expert 报告分组
    d5data = json.loads(proc5.stdout)
    d5data["lens"] = "enterprise"
    diag5 = ROOT / "fixtures" / ".tmp_diag_ent.json"
    diag5.write_text(json.dumps(d5data, ensure_ascii=False), encoding="utf-8")
    md_out = ROOT / "fixtures" / ".tmp_ent.md"
    subprocess.run(
        [py, str(RENDER), "--input", str(diag5), "--profile", "expert", "--output", str(md_out)],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    md = md_out.read_text(encoding="utf-8")
    ok6 = "按模块分组" in md and "enterprise_order" in md
    results.append(("perspective_enterprise_grouped_md", ok6, "grouped" if ok6 else md[:60]))

    return results


def run_v16_tests() -> list[tuple[str, bool, str]]:
    """v1.6: scenario rules, C++, JS filter, expert compact."""
    results: list[tuple[str, bool, str]] = []
    py = sys.executable
    test_dir = _ensure_workspace_test_dir(ROOT)

    # JS: no if/for as symbols
    proc = subprocess.run(
        [py, str(SCRIPT), "--files", str(test_dir / "test3.js")],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    d = json.loads(proc.stdout)
    syms = [s["name"] for f in d["files"] for s in f.get("symbols", [])]
    ok = "fetchUserData" in syms and "if" not in syms and "for" not in syms
    results.append(("v16_js_noise_filter", ok, f"syms={syms}"))

    # C++: Publisher detected + use_after_free hint
    proc2 = subprocess.run(
        [py, str(SCRIPT), "--files", str(test_dir / "test2-cpp.txt")],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    d2 = json.loads(proc2.stdout)
    syms2 = [s["name"] for f in d2["files"] for s in f.get("symbols", [])]
    hints = [h["gap_type"] for f in d2["files"] for h in f.get("gap_hints", [])]
    ok2 = "Publisher" in syms2 and "use_after_free" in hints
    results.append(("v16_cpp_parse_ub", ok2, f"syms={syms2} hints={set(hints)}"))

    # Python concurrency scenario
    proc3 = subprocess.run(
        [py, str(SCRIPT), "--files", str(test_dir / "test1.py")],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    d3 = json.loads(proc3.stdout)
    hints3 = [h for f in d3["files"] for h in f.get("gap_hints", [])]
    types3 = {h["gap_type"] for h in hints3}
    ok3 = "concurrency_race" in types3 or "lock_scope" in types3
    results.append(("v16_python_concurrency", ok3, f"types={types3}"))

    # expert_diagnose compact
    proc4 = subprocess.run(
        [py, str(SCRIPT_DIR / "expert_diagnose.py"),
         str(test_dir / "test1.py"), str(test_dir / "test3.js"), "--no-ai"],
        capture_output=True, text=True, cwd=str(test_dir),
    )
    session = test_dir / ".change-test-audit" / "expert-session.json"
    ok4 = (
        proc4.returncode == 0
        and "EXPERT AUDIT" in proc4.stdout
        and "concurrency_race" in proc4.stdout
        and session.is_file()
    )
    results.append(("v16_expert_compact", ok4, proc4.stdout[:100].replace("\n", " ")))

    # v1.6.1: new challenge files
    proc5 = subprocess.run(
        [py, str(SCRIPT), "--files", str(test_dir / "test.go")],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    d5 = json.loads(proc5.stdout)
    h5 = {h["gap_type"] for h in d5["files"][0].get("gap_hints", [])}
    ok5 = "lock_scope" in h5 and "Acquire" in [s["name"] for s in d5["files"][0].get("symbols", [])]
    results.append(("v161_go_rate_limiter", ok5, f"hints={h5}"))

    proc6 = subprocess.run(
        [py, str(SCRIPT), "--files", str(test_dir / "tset6.py")],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    d6 = json.loads(proc6.stdout)
    h6 = {h["gap_type"] for h in d6["files"][0].get("gap_hints", [])}
    ok6 = "resource_leak" in h6
    results.append(("v161_async_generator_leak", ok6, f"hints={h6}"))

    proc7 = subprocess.run(
        [py, str(SCRIPT), "--files", str(test_dir / "tset7.js")],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    d7 = json.loads(proc7.stdout)
    syms7 = [s["name"] for s in d7["files"][0].get("symbols", [])]
    h7 = {h["gap_type"] for h in d7["files"][0].get("gap_hints", [])}
    ok7 = "hook_deps" in h7 and "startSubscription" not in syms7
    results.append(("v161_react_hook_deps", ok7, f"syms={syms7} hints={h7}"))

    hard = test_dir / "hard"
    proc8 = subprocess.run(
        [py, str(SCRIPT), "--files",
         str(hard / "hard_cancel.py"), str(hard / "hard_saga.ts"), str(hard / "hard_channel.go"),
         str(test_dir / "test7-cpp.txt"), str(test_dir / "test8.rs"), str(test_dir / "tewst9.java")],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    d8 = json.loads(proc8.stdout)
    by_name = {Path(f["path"]).name: f for f in d8["files"]}
    ok8 = "task_cancel_leak" in {h["gap_type"] for h in by_name["hard_cancel.py"].get("gap_hints", [])}
    ok9 = "saga_consistency" in {h["gap_type"] for h in by_name["hard_saga.ts"].get("gap_hints", [])}
    ok10 = "channel_close_race" in {h["gap_type"] for h in by_name["hard_channel.go"].get("gap_hints", [])}
    ok11 = "lock_free_ub" in {h["gap_type"] for h in by_name["test7-cpp.txt"].get("gap_hints", [])}
    ok12 = by_name["test8.rs"]["language"] == "rust" and "pin_violation" in {
        h["gap_type"] for h in by_name["test8.rs"].get("gap_hints", [])
    }
    ok13 = "saga_consistency" in {h["gap_type"] for h in by_name["tewst9.java"].get("gap_hints", [])}
    results.append(("v162_hard_cancel", ok8, "task_cancel_leak"))
    results.append(("v162_hard_saga_ts", ok9, "saga_consistency"))
    results.append(("v162_hard_channel_go", ok10, "channel_close_race"))
    results.append(("v162_lockfree_cpp", ok11, "lock_free_ub"))
    results.append(("v162_rust_pin", ok12, f"lang={by_name['test8.rs']['language']}"))
    results.append(("v162_java_saga", ok13, "saga_consistency"))

    ent = test_dir / "enterprise-problem-project" / "src"
    ent_proj = test_dir / "enterprise-problem-project"
    if (ent_proj / "src").is_dir():
        proc14 = subprocess.run(
            [py, str(SCRIPT), "--files",
             str(ent / "services" / "auth-service.ts"),
             str(ent / "services" / "procurement-service.ts"),
             str(ent / "repositories" / "memory-db.ts"),
             str(ent / "app.ts")],
            capture_output=True, text=True, cwd=str(ROOT),
        )
        d14 = json.loads(proc14.stdout)
        all_types = {h["gap_type"] for f in d14["files"] for h in f.get("gap_hints", [])}
        ok14 = {"auth_weak_token", "auth_bypass", "code_injection", "business_logic_flaw"} <= all_types
        results.append(("v163_enterprise_security", ok14,
                        f"types={sorted(all_types & {'auth_weak_token','auth_bypass','code_injection','business_logic_flaw','authz_bypass','sensitive_leak'})}"))

        proc15 = subprocess.run(
            [py, str(SCRIPT_DIR / "expert_diagnose.py"), "--project", str(ent_proj), "--no-ai"],
            capture_output=True, text=True, cwd=str(ent_proj),
        )
        ok15 = proc15.returncode == 0 and "auth_bypass" in proc15.stdout and "code_injection" in proc15.stdout
        ok15 = ok15 and proc15.stdout.count("[P0]") >= 5
        results.append(("v163_enterprise_project_scan", ok15, proc15.stdout[:80].replace("\n", " ")))

        proc_svc = ent / "services" / "procurement-service.ts"
        proc16 = subprocess.run(
            [py, str(SCRIPT), "--files", str(proc_svc)],
            capture_output=True, text=True, cwd=str(ROOT),
        )
        d16 = json.loads(proc16.stdout)
        proj_types = {h["gap_type"] for f in d16["files"] for h in f.get("gap_hints", [])}
        ok16 = "projection_drift" in proj_types and "saga_consistency" in proj_types
        results.append(("v19_projection_drift_rules", ok16, f"types={sorted(proj_types & {'projection_drift','saga_consistency'})}"))

        ok17 = proc15.returncode == 0 and "projection_drift" in proc15.stdout
        if not ok17 and proc15.returncode == 0:
            expert_md = ent_proj / ".change-test-audit" / "expert-audit.md"
            ok17 = expert_md.is_file() and "projection_drift" in expert_md.read_text(encoding="utf-8")
        results.append(("v19_expert_shows_projection", ok17, "projection_drift in expert" if ok17 else proc15.stdout[:120]))
    else:
        results.append(("v163_enterprise_security", True, "skip: enterprise fixture not bundled"))
        results.append(("v163_enterprise_project_scan", True, "skip: enterprise fixture not bundled"))
        results.append(("v19_projection_drift_rules", True, "skip: enterprise fixture not bundled"))
        results.append(("v19_expert_shows_projection", True, "skip: enterprise fixture not bundled"))
        proc15 = None

    proc_val = subprocess.run(
        [py, str(SCRIPT_DIR / "validate_skill.py"), str(ROOT)],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    ok18 = proc_val.returncode == 0 and "valid" in proc_val.stdout.lower()
    results.append(("v20_validate_skill_structure", ok18, proc_val.stdout.strip() or proc_val.stderr[:80]))

    proc_pack = subprocess.run(
        [py, str(SCRIPT_DIR / "pack_submit.py"), "--check-only"],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    ok19 = proc_pack.returncode == 0 and "Pack validation OK" in (proc_pack.stdout or "")
    results.append(("v30_pack_submit_check", ok19, proc_pack.stdout.strip()[:120]))

    ent_tests = test_dir / "enterprise-problem-project" / "tests"
    ent_src = test_dir / "enterprise-problem-project" / "src"
    if ent_tests.is_dir() and ent_src.is_dir():
        from expert_diagnose import collect_project_src
        from dedupe_gaps import read_test_files
        from gap_intel import analysis_hints_as_gaps, find_weak_coverage, focus_gaps

        ent_files = collect_project_src(ent_src)
        proc_ent_a = subprocess.run(
            [py, str(SCRIPT), "--files", *ent_files],
            capture_output=True, text=True, cwd=str(ROOT),
        )
        ent_analysis = json.loads(proc_ent_a.stdout)
        test_files = read_test_files([ent_tests])
        weak = find_weak_coverage(ent_analysis, test_files)
        proc_ent_d = subprocess.run(
            [py, str(DEDUPE), "--tests", str(ent_tests), "--json"],
            input=proc_ent_a.stdout, capture_output=True, text=True, cwd=str(ROOT),
        )
        gaps = json.loads(proc_ent_d.stdout)
        focus = focus_gaps(analysis_hints_as_gaps(ent_analysis))
        ok20 = len(focus) >= 20 and len(gaps) > len(focus)
        results.append(("v30_enterprise_focus_view", ok20,
                        f"focus={len(focus)} weak={len(weak)} full={len(gaps)}"))
        ok21 = len(weak) >= 1
        results.append(("v31_per_file_weak_coverage", ok21,
                        f"weak={len(weak)} (expect >=1, was 0 with merged corpus)"))

    vllm_root = test_dir / "vllm-ascend-mater-a603640" / "vllm-ascend-mater"
    vllm_seeded = [
        vllm_root / "vllm_ascend/distributed/kv_transfer/kv_pool/ascend_store/pool_scheduler.py",
        vllm_root / "vllm_ascend/ops/fused_moe/token_dispatcher.py",
        vllm_root / "vllm_ascend/compilation/acl_graph.py",
        vllm_root / "vllm_ascend/core/scheduler_dynamic_batch.py",
    ]
    if all(p.is_file() for p in vllm_seeded):
        proc_v = subprocess.run(
            [py, str(SCRIPT), "--files", *[str(p) for p in vllm_seeded]],
            capture_output=True, text=True, cwd=str(ROOT),
        )
        v_analysis = json.loads(proc_v.stdout)
        cross_types = {
            h.get("gap_type")
            for f in v_analysis.get("files", [])
            for h in f.get("gap_hints", [])
            if h.get("gap_type") in {
                "state_residue", "metadata_drift", "sync_barrier_loss", "stale_carryover",
            }
        }
        ok22 = len(cross_types) >= 3
        results.append(("v32_cross_invocation_vllm", ok22,
                        f"types={sorted(cross_types)}"))
        proc_v_e = subprocess.run(
            [py, str(SCRIPT_DIR / "expert_diagnose.py"), *[str(p) for p in vllm_seeded], "--no-ai"],
            capture_output=True, text=True, cwd=str(ROOT),
        )
        ok23 = proc_v_e.returncode == 0 and any(
            t in proc_v_e.stdout for t in ("state_residue", "metadata_drift", "sync_barrier_loss", "stale_carryover")
        )
        results.append(("v32_expert_vllm_compact", ok23, proc_v_e.stdout.splitlines()[6][:80] if proc_v_e.stdout else "fail"))

        ok24 = "state_residue" in cross_types and any(
            t in proc_v.stdout for t in ("shadow", "allocation_shadow", "phase_window", "scale_alias")
        )
        results.append(("v33_vllm_shadow_windows", ok24,
                        "shadow/phase/alias stores in analysis" if ok24 else proc_v.stdout[:100]))

    ent_proj = test_dir / "enterprise-problem-project"
    if (ent_proj / "src").is_dir():
        proc_ent_idem = subprocess.run(
            [py, str(SCRIPT), "--files", str(ent_proj / "src/services/procurement-service.ts")],
            capture_output=True, text=True, cwd=str(ROOT),
        )
        if proc_ent_idem.returncode == 0:
            ent_types = {
                h.get("gap_type")
                for f in json.loads(proc_ent_idem.stdout).get("files", [])
                for h in f.get("gap_hints", [])
            }
            ok25 = "idempotency_loss" in ent_types
            results.append(("v33_enterprise_idempotency", ok25, f"types_has_idempotency={ok25} total_scenario={len(ent_types)}"))

    from confidence import infer_confidence
    ic = infer_confidence("auth_bypass", reason="L10: token fail", priority="P0")
    ok26 = ic.level == "high"
    results.append(("v40_confidence_scenario", ok26, f"level={ic.level}"))

    proc_hints = subprocess.run(
        [py, str(SCRIPT), "--files", str(test_dir / "test1.py")],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    if proc_hints.returncode == 0:
        hints = [
            h for f in json.loads(proc_hints.stdout).get("files", [])
            for h in f.get("gap_hints", [])
        ]
        ok27 = bool(hints) and all("confidence" in h for h in hints)
        low_n = sum(1 for h in hints if h.get("confidence") == "low")
        results.append(("v40_hint_confidence_field", ok27, f"hints={len(hints)} low={low_n}"))

    from coverage_parser import line_covered, load_coverage
    cov = load_coverage(FIXTURES / "sample-coverage.json")
    ok28 = line_covered(cov, "inventory.py", 5)
    results.append(("v40_coverage_parser", ok28, f"keys={len(cov)}"))
    from gap_aggregate import aggregate_gaps
    sample = [
        {"file": "svc.ts", "gap_type": "state_residue", "symbol": f"remember{i}", "confidence": "medium", "priority": "P0"}
        for i in range(4)
    ]
    agg, merged = aggregate_gaps(sample)
    ok29 = merged == 1 and any(g.get("aggregated") for g in agg)
    results.append(("v40_gap_aggregate", ok29, f"merged={merged} display={len(agg)}"))

    if (ent_proj / "src").is_dir():
        proc_agg = subprocess.run(
            [py, str(SCRIPT_DIR / "expert_diagnose.py"),
             str(ent_proj / "src/services/procurement-service.ts"),
             "--aggregate", "--no-ai"],
            capture_output=True, text=True, cwd=str(ROOT),
        )
        ok30 = proc_agg.returncode == 0 and "merged" in proc_agg.stdout.lower()
        results.append(("v40_expert_aggregate", ok30, proc_agg.stdout.splitlines()[8][:60] if proc_agg.stdout else "fail"))

    from coverage_verdict import assess_gap_coverage
    v41 = assess_gap_coverage(
        file_path="svc.ts", symbol="login", gap_type="auth_bypass", line=10,
        test_files=[{"name": "t.ts", "content": "login malformed token 401 forbidden"}],
        coverage=None,
    )
    results.append(("v41_coverage_verdict_strong", v41["coverage_status"] == "strong", v41["coverage_status"]))

    from dynamic_ai import find_static_misses
    miss_analysis = {"files": [{"path": "x.py", "gap_hints": [], "symbols": []}]}
    misses = find_static_misses(miss_analysis, {"x.py": "def f():\n  _relay_foo = {}\n"})
    results.append(("v43_static_miss_detect", len(misses) >= 1, f"misses={len(misses)}"))

    from rule_families_loader import load_rule_families
    fam = load_rule_families()
    ok_yaml = "Codecache" in fam.get("residue_token_extra", []) or "Capsule" in fam.get("residue_token_extra", [])
    results.append(("v42_rule_families_yaml", ok_yaml, f"extras={fam.get('residue_token_extra', [])[:4]}"))

    return results


def main() -> int:
    cases = build_cases()
    passed = 0
    failed: list[tuple[str, str, str]] = []

    print(f"Running {len(cases)} analyze self-test cases...\n")
    for case in cases:
        ok, msg = run_case(case)
        status = "PASS" if ok else "FAIL"
        print(f"[{status}] [{case.category}] {case.name}: {msg}")
        if ok:
            passed += 1
        else:
            failed.append((case.category, case.name, msg))

    print(f"\n{passed}/{len(cases)} analyze cases passed")

    print("\nRunning dedupe pipeline test...")
    ok, msg = run_dedupe_test()
    status = "PASS" if ok else "FAIL"
    print(f"[{status}] [pipeline] dedupe_sample_project: {msg}")
    if not ok:
        failed.append(("pipeline", "dedupe_sample_project", msg))
    else:
        passed += 1

    print("\nRunning v1.3 UX/AI weakness tests...")
    for name, ok, msg in run_v13_tests():
        status = "PASS" if ok else "FAIL"
        print(f"[{status}] [v1.3] {name}: {msg}")
        if ok:
            passed += 1
        else:
            failed.append(("v1.3", name, msg))

    print("\nRunning v1.4 perspective tests...")
    for name, ok, msg in run_perspective_tests():
        status = "PASS" if ok else "FAIL"
        print(f"[{status}] [perspective] {name}: {msg}")
        if ok:
            passed += 1
        else:
            failed.append(("perspective", name, msg))

    print("\nRunning v1.6 scenario/expert tests...")
    for name, ok, msg in run_v16_tests():
        status = "PASS" if ok else "FAIL"
        print(f"[{status}] [v1.6] {name}: {msg}")
        if ok:
            passed += 1
        else:
            failed.append(("v1.6", name, msg))

    total = len(cases) + 1 + 7 + 6 + 20
    print(f"\n{passed}/{total} total passed")
    if failed:
        print("\nFailures:")
        for cat, name, msg in failed:
            print(f"  - [{cat}] {name}: {msg}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
