#!/usr/bin/env python3
"""
老手默认入口：紧凑 file:line 定位 + 可选实时监控改动。

用法：
  python scripts/expert_diagnose.py src/a.py src/b.java
  python scripts/expert_diagnose.py test/test1.py --watch

Agent 对老手说：
  「已输出定位清单；改动文件时会实时提示关联缺口与修复方向」
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT = SCRIPT_DIR.parent
DEFAULT_SESSION = Path.cwd() / ".change-test-audit" / "expert-session.json"
DEFAULT_OUT = Path.cwd() / ".change-test-audit" / "expert-audit.md"

from scenario_rules import SCENARIO_GAP_TYPES  # noqa: E402

SRC_EXTS = {".py", ".ts", ".tsx", ".js", ".jsx", ".java", ".go", ".cpp", ".rs", ".rust"}
SKIP_PARTS = {"node_modules", "dist", "build", ".git", "__pycache__", "coverage", ".change-test-audit"}


def collect_project_src(project_dir: Path, *, limit: int = 50) -> list[str]:
    files: list[str] = []
    cap = limit if limit > 0 else 10_000
    for f in sorted(project_dir.rglob("*")):
        if not f.is_file() or f.suffix.lower() not in SRC_EXTS:
            continue
        if any(part in SKIP_PARTS for part in f.parts):
            continue
        files.append(str(f.resolve()))
        if len(files) >= cap:
            break
    return files


def lookup_hint(analysis: dict, file: str, symbol: str, gap_type: str) -> dict:
    for f in analysis.get("files", []):
        fp = f.get("path", "")
        if Path(fp).name != Path(file).name and fp != file:
            continue
        for h in f.get("gap_hints", []):
            if h.get("symbol") == symbol and h.get("gap_type") == gap_type:
                return h
    return {}


def enrich_gaps(gaps: list[dict], analysis: dict) -> None:
    for g in gaps:
        hint = lookup_hint(analysis, g.get("file", ""), g.get("symbol", ""), g.get("gap_type", ""))
        if hint.get("reason"):
            g["reason"] = hint["reason"]
        if g.get("line"):
            continue
        reason = g.get("reason", "")
        m = re.match(r"^L(\d+):", reason)
        if m:
            g["line"] = int(m.group(1))
            continue
        for f in analysis.get("files", []):
            fp = f.get("path", "")
            if Path(fp).name == Path(g.get("file", "")).name or fp == g.get("file"):
                for s in f.get("symbols", []):
                    if s.get("name") == g.get("symbol"):
                        g["line"] = s.get("line")
                        g.setdefault("language", f.get("language", ""))
                        break


def _console_preview_gaps(gaps: list[dict], *, limit: int = 25) -> list[dict]:
    """Show top gaps but keep at least one row per scenario family when possible."""
    if len(gaps) <= limit:
        return gaps
    picked: list[dict] = []
    seen_types: set[str] = set()
    for g in gaps:
        gtype = g.get("gap_type", "")
        if gtype in SCENARIO_GAP_TYPES and gtype not in seen_types:
            picked.append(g)
            seen_types.add(gtype)
    for g in gaps:
        if g in picked:
            continue
        picked.append(g)
        if len(picked) >= limit:
            break
    return picked


def write_expert_md(gaps: list[dict], out: Path, *, lens: str, ai_on: bool) -> None:
    from expert_utils import format_expert_line

    lines = [
        "# 测试缺口 — 老手紧凑视图",
        "",
        f"- 待办: **{len(gaps)}** 项 | 视角: `{lens}` | AI: {'开' if ai_on else '关'}",
        "",
        "## 定位清单（直接跳转改代码）",
        "",
        "```",
    ]
    for g in gaps:
        lines.append(format_expert_line(g))
    lines.extend([
        "```",
        "",
        "## 改动监控",
        "",
        "编辑上方文件时运行 `--watch`，终端会实时打印：改了哪几行 → 关联哪个缺口 → 建议怎么测。",
        "",
    ])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Expert: compact locate + change watch")
    parser.add_argument("files", nargs="*", help="Source files to audit")
    parser.add_argument("--project", help="Scan project src/ (or project root) automatically")
    parser.add_argument("--diff", default="", help="Git ref for diff-focused scan (e.g. HEAD)")
    parser.add_argument("--since", default="", help="Alias for --diff (changed files vs ref)")
    parser.add_argument("--max-files", type=int, default=50, help="Max files to scan (0 = unlimited)")
    parser.add_argument("--min-confidence", default="low", choices=("high", "medium", "low"))
    parser.add_argument("--aggregate", action="store_true", help="Merge repetitive same-file gap types")
    parser.add_argument("--coverage-json", help="coverage.py or Istanbul JSON for dedupe evidence")
    parser.add_argument("--mode", default="auto", choices=("auto", "static", "full-ai"),
                        help="auto=静态优先+AI兜底; static=仅静态; full-ai=全量AI")
    parser.add_argument("--output", "-o", help="Markdown output path")
    parser.add_argument("--session", default=str(DEFAULT_SESSION), help="Watch session JSON")
    parser.add_argument("--watch", action="store_true", help="Monitor file edits after audit")
    parser.add_argument("--watch-interval", type=float, default=2.0)
    parser.add_argument("--watch-once", action="store_true", help="Check changes once and exit")
    parser.add_argument("--lens", default="senior", choices=("senior", "enterprise", "security"))
    parser.add_argument("--no-ai", action="store_true")
    parser.add_argument("--full", action="store_true", help="Include generic happy_path/boundary gaps")
    parser.add_argument("--tests", nargs="*", help="Test dirs for weak-coverage stats")
    args = parser.parse_args()

    if args.project:
        proj = Path(args.project).resolve()
        src = proj / "src" if (proj / "src").is_dir() else proj
        files = collect_project_src(src, limit=args.max_files)
        if not files:
            print(f"No source files under {src}", file=sys.stderr)
            return 1
        path_base = proj
    elif args.diff or args.since:
        path_base = Path.cwd().resolve()
        from git_files import collect_git_changed_files
        ref = args.since or args.diff or "HEAD"
        rel_paths, err = collect_git_changed_files(ref, path_base)
        if err:
            print(err, file=sys.stderr)
            return 1
        if not rel_paths:
            print(f"No source changes vs {ref}", file=sys.stderr)
            return 1
        cap = args.max_files if args.max_files > 0 else len(rel_paths)
        files = [str((path_base / p).resolve()) for p in rel_paths[:cap]]
    elif not args.files:
        parser.error("Provide files or --project")
        return 1
    else:
        files = [str(Path(f).resolve()) for f in args.files]

    path_base = Path.cwd().resolve()
    if args.project:
        path_base = Path(args.project).resolve()
    elif args.diff or args.since:
        path_base = Path.cwd().resolve()
    out_md = Path(args.output) if args.output else DEFAULT_OUT
    session_path = Path(args.session)
    py = sys.executable

    proc = subprocess.run(
        [py, str(SCRIPT_DIR / "analyze_diff.py"), "--files", *files, "--max-files", str(args.max_files)],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    if proc.returncode != 0:
        print(proc.stderr or proc.stdout, file=sys.stderr)
        return 1
    analysis = json.loads(proc.stdout)

    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".json", delete=False, encoding="utf-8",
    ) as tf:
        tf.write(proc.stdout)
        analysis_path = tf.name

    diag_cmd = [
        py, str(SCRIPT_DIR / "ai_diagnose.py"),
        "--analysis", analysis_path,
        "--lens", args.lens,
        "--path-base", str(path_base),
        "--json",
    ]
    if args.no_ai:
        diag_cmd.append("--no-ai")
    proc2 = subprocess.run(diag_cmd, capture_output=True, text=True, cwd=str(ROOT))
    if proc2.returncode != 0:
        print(proc2.stderr or proc2.stdout, file=sys.stderr)
        return 1
    diag = json.loads(proc2.stdout)

    from beginner_diagnose import find_test_dirs
    from dedupe_gaps import read_test_files
    from expert_utils import filter_expert_gaps, format_expert_line
    from gap_intel import (
        analysis_hints_as_gaps,
        compute_audit_stats,
        find_weak_coverage,
        focus_gaps,
    )

    all_gaps = diag.get("gaps", [])
    enrich_gaps(all_gaps, analysis)
    test_dirs = args.tests if args.tests else find_test_dirs(path_base)
    file_contents: dict[str, str] = {}
    for fp in files:
        p = Path(fp)
        if p.is_file():
            try:
                file_contents[fp] = p.read_text(encoding="utf-8", errors="replace")
            except OSError:
                pass

    load_cov = None
    if args.coverage_json:
        from coverage_parser import load_coverage
        load_cov = load_coverage(Path(args.coverage_json))

    from gap_intel import merge_diagnosis_payload
    use_ai = not args.no_ai and args.mode != "static"
    merged = merge_diagnosis_payload(
        {"gaps": all_gaps, "ai_enabled": diag.get("ai_enabled", False)},
        analysis=analysis,
        test_files=read_test_files([Path(t) for t in test_dirs]) if test_dirs else None,
        coverage=load_cov,
        aggregate=False,
        min_confidence=args.min_confidence,
        mode=args.mode,
        use_ai=use_ai,
        lens=args.lens,
        file_contents=file_contents,
    )
    all_gaps = merged.get("gaps_full", all_gaps)
    dynamic_stats = merged.get("dynamic_ai", {})
    raw_hints = analysis_hints_as_gaps(analysis)
    gaps_focus = merged.get("gaps_focus") or focus_gaps(raw_hints)
    gaps = list(all_gaps)
    if not args.full:
        gaps = filter_expert_gaps(gaps, compact=True, min_confidence=args.min_confidence)

    stats_extra: dict = {}
    if args.aggregate:
        from gap_aggregate import aggregate_gaps
        gaps, merged_n = aggregate_gaps(gaps)
        stats_extra["aggregate_merged_groups"] = merged_n

    weak = merged.get("weak_coverage", [])
    stats = merged.get("stats") or compute_audit_stats(
        gaps_all=all_gaps,
        gaps_focus=gaps_focus,
        raw_hint_count=len(raw_hints),
    )
    ai_proposals = merged.get("ai_proposals", [])

    write_expert_md(gaps, out_md, lens=args.lens, ai_on=diag.get("ai_enabled", False))

    from change_watch import build_session, save_session, watch_session

    session = build_session(files=files, gaps=gaps, path_base=path_base)
    save_session(session, session_path)

    print("=" * 56)
    print("  EXPERT AUDIT — compact locate")
    print("=" * 56)
    print(f"  files   : {len(files)}")
    print(f"  gaps    : {len(gaps)} (compact view)")
    print(f"  full    : {stats.get('gap_count_full', len(all_gaps))} (deduped)")
    print(f"  focus   : {stats.get('gap_count_focus', len(gaps_focus))} (raw-hint compact)")
    if weak:
        print(f"  weak    : {len(weak)} (symbol in test, weak assert in same file)")
    if stats.get("false_coverage_count"):
        print(f"  false   : {stats['false_coverage_count']} (line hit but weak assert)")
    if dynamic_stats.get("ai_escalated_count"):
        print(f"  ai      : {dynamic_stats['ai_escalated_count']} escalated (mode={args.mode})")
    if dynamic_stats.get("static_miss_count"):
        print(f"  static? : {dynamic_stats['static_miss_count']} pattern(s) need AI/static review")
    if stats.get("hidden_noise"):
        print(f"  noise   : {stats['hidden_noise']} generic items hidden in compact view")
    scenario_types = sorted({
        g.get("gap_type", "") for g in gaps if g.get("gap_type") in SCENARIO_GAP_TYPES
    })
    if scenario_types:
        print(f"  scenario: {', '.join(scenario_types)}")
    if stats_extra.get("aggregate_merged_groups"):
        print(f"  merged  : {stats_extra['aggregate_merged_groups']} repetitive groups collapsed")
    print(f"  report  : {out_md}")
    print(f"  session : {session_path}")
    print("")
    preview = _console_preview_gaps(gaps)
    for g in preview:
        print(format_expert_line(g))
    if len(gaps) > len(preview):
        print(f"  ... +{len(gaps) - len(preview)} more in {out_md}")
    ai_items = [g for g in gaps if g.get("ai_proposed") or g.get("needs_review") or g.get("static_miss")]
    if ai_items or ai_proposals:
        print("")
        print("--- AI 提案（需人工确认）---")
        for g in ai_items[:8]:
            loc = g.get("file", "?")
            sym = g.get("symbol", "?")
            print(f"  [{g.get('gap_type','?')}] {Path(loc).name}:{sym}")
            if g.get("ai_summary"):
                print(f"    summary: {str(g['ai_summary'])[:120]}")
            if g.get("sample_test_code"):
                first = str(g["sample_test_code"]).strip().splitlines()[0][:80]
                print(f"    draft:   {first}...")
        if len(ai_items) > 8:
            print(f"  ... +{len(ai_items) - 8} more in {out_md}")
    print("=" * 56)

    if args.watch or args.watch_once:
        print("\nWatching edits (Ctrl+C to stop)...")
        try:
            watch_session(
                session_path,
                interval=args.watch_interval,
                once=args.watch_once,
            )
        except KeyboardInterrupt:
            print("\nWatch stopped.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
