#!/usr/bin/env python3
"""
Deduplicate gap_hints against existing test files.
Reads analyze_diff JSON (stdin or file) + test directory; outputs remaining gaps.

Usage:
  python scripts/analyze_diff.py --files src/foo.py | python scripts/dedupe_gaps.py --tests tests/
  python scripts/dedupe_gaps.py --analysis out.json --tests tests/ __tests__/
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

from scenario_rules import SCENARIO_GAP_TYPES

# Scenario gaps need explicit negative/security assertions in tests — not weak symbol mention
STRONG_SCENARIO_KEYWORDS: dict[str, list[str]] = {
    "auth_weak_token": ["401", "invalid token", "forg", "signature", "unsigned", "malformed token"],
    "auth_bypass": ["401", "403", "not admin", "malformed", "invalid token", "should not.*admin"],
    "authz_bypass": ["403", "forbidden", "should not approve", "rejects", "not.toBe(\"approved\")", "not.toBe('approved')"],
    "sensitive_leak": ["not.toContain", "not.contain", "should not leak", "no password", "no stack"],
    "code_injection": ["sanitize", "malicious", "injection", "should not eval", "no eval"],
    "business_logic_flaw": ["should not auto", "pending", "rejects large", "state machine", "not.toBe(\"approved\")"],
    "cache_stale": ["stale", "drift", "after expire", "mutate after"],
    "retry_storm": ["max retry", "retry limit", "attempts", "fanout", "storm"],
    "concurrency_race": ["concurrent", "parallel", "race", "thread", "Promise.all", "oversell"],
    "toctou": ["concurrent", "double spend", "oversell", "race"],
    "lock_scope": ["deadlock", "lock owner", "transaction rollback"],
    "memory_leak": ["map size", "buffer cleared", "leak", "snapshot cleared"],
    "lock_free_ub": ["tsan", "asan", "data race"],
    "pin_violation": ["miri", "pin violation"],
    "saga_consistency": ["compensat", "rollback", "idempot", "mirror", "projection", "not match"],
    "projection_drift": [
        "should not drift", "ghost", "bleed", "cross tenant", "cross month",
        "phase echo", "braid", "capsule", "alias vector", "wrong month",
        "resurrect", "not.toBe", "must not adopt", "forbidden",
        "mirror relay", "boundary order", "continuation echo", "report echo",
    ],
    "state_residue": [
        "cross request", "cross batch", "residue", "echo drift", "ghost",
        "boundary echo", "must not bleed", "different request", "not equal",
    ],
    "metadata_drift": [
        "shape", "metadata", "prefix.sum", "expert_token", "type drift",
        "global_bs", "count vs", "semantic",
    ],
    "sync_barrier_loss": [
        "barrier", "synchronize", "replay", "sync skip", "ordering",
        "deterministic", "capture",
    ],
    "stale_carryover": [
        "carryover", "stale budget", "adjacent bucket", "context bucket",
        "budget converge", "different context", "decode mix",
    ],
    "idempotency_loss": [
        "idempot", "dedup", "duplicate", "outbox", "replay", "at-least-once",
        "exactly once", "already published", "same key",
    ],
    "task_cancel_leak": ["cancel", "finally", "aclose"],
    "channel_close_race": ["close.*panic", "send on closed"],
    "async_error_swallow": ["reject", "partial fail", "should throw"],
    "resource_leak": ["aclose", "cleanup", "session closed"],
    "hook_deps": ["renderhook", "act(", "dependency array"],
    "use_after_free": ["uaf", "dangling", "after delete"],
}

# Generic gap types only — scenario types use STRONG_SCENARIO_KEYWORDS above
GAP_KEYWORDS: dict[str, list[str]] = {
    "happy_path": [],
    "boundary": [
        "empty", "null", "none", "zero", "boundary", "edge", "whitespace",
        "strip", "max", "min", "invalid",
    ],
    "error_path": [
        "raise", "throws", "error", "reject", "exception", "invalid",
        "fail", "illegal",
    ],
    "branch_coverage": ["branch", "case", "switch", "tier"],
    "async_rejection": ["reject", "timeout", "async", "await", "error"],
}


@dataclass
class RemainingGap:
    file: str
    symbol: str
    gap_type: str
    priority: str
    reason: str
    covered_by: str | None = None


def read_test_files(test_dirs: list[Path]) -> list[dict[str, str]]:
    """Per-file test corpus for proximity-aware coverage checks."""
    files: list[dict[str, str]] = []
    exts = {".py", ".ts", ".js", ".go", ".java", ".cpp", ".rs", ".rust", ".jsx"}
    for td in test_dirs:
        if not td.is_dir():
            continue
        for f in td.rglob("*"):
            if f.suffix.lower() not in exts or not f.is_file():
                continue
            try:
                files.append({
                    "path": str(f.resolve()),
                    "name": f.name,
                    "content": f.read_text(encoding="utf-8", errors="replace").lower(),
                })
            except OSError:
                pass
    return files


def read_test_corpus(test_dirs: list[Path]) -> str:
    return "\n".join(item["content"] for item in read_test_files(test_dirs))


def tests_linked_to_source(src_path: str, test_files: list[dict]) -> list[dict]:
    """Tests that import/require the source module (cross-file association)."""
    stem = Path(src_path).stem
    variants = {
        stem.lower(),
        stem.replace("_", "-"),
        stem.replace("-", "_"),
    }
    linked: list[dict] = []
    for item in test_files:
        content = item["content"]
        if any(v in content for v in variants):
            if any(tok in content for tok in (
                f"/{stem}", f"./{stem}", f"'{stem}", f'"{stem}',
                f"from {stem}", f"require('{stem}", f'require("{stem}',
            )):
                linked.append(item)
    return linked


def gap_covered_cross_file(
    test_files: list[dict],
    src_path: str,
    symbol: str,
    gap_type: str,
) -> bool:
    linked = tests_linked_to_source(src_path, test_files)
    pool = linked if linked else test_files
    return any(
        gap_strongly_covered_in_text(item["content"], symbol, gap_type)
        for item in pool
    )


def symbol_mentioned(corpus: str, symbol: str) -> bool:
    if symbol == "*":
        return False
    # snake_case / camelCase variants
    variants = {symbol.lower()}
    variants.add(re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", symbol).lower())
    return any(v in corpus for v in variants)


def gap_strongly_covered_in_text(text: str, symbol: str, gap_type: str) -> bool:
    """Strong assertion keywords must appear in the same test file that mentions the symbol."""
    if not symbol_mentioned(text, symbol):
        return False
    if gap_type in SCENARIO_GAP_TYPES:
        strong = STRONG_SCENARIO_KEYWORDS.get(gap_type, [])
        if not strong:
            return False
        return any(kw in text for kw in strong)
    keywords = GAP_KEYWORDS.get(gap_type, [])
    if not keywords:
        return bool(re.search(r"assert|expect|should", text))
    return any(kw in text for kw in keywords)


def gap_covered_per_file(test_files: list[dict], symbol: str, gap_type: str) -> bool:
    """True if any single test file both mentions symbol and has strong assertions."""
    return any(
        gap_strongly_covered_in_text(item["content"], symbol, gap_type)
        for item in test_files
    )


def gap_likely_covered(corpus: str, symbol: str, gap_type: str) -> bool:
    if gap_type in SCENARIO_GAP_TYPES:
        strong = STRONG_SCENARIO_KEYWORDS.get(gap_type, [])
        if not strong or not symbol_mentioned(corpus, symbol):
            return False
        return any(kw in corpus for kw in strong)
    if not symbol_mentioned(corpus, symbol):
        return False
    keywords = GAP_KEYWORDS.get(gap_type, [])
    if not keywords:
        return bool(re.search(r"assert|expect|should", corpus))
    return any(kw in corpus for kw in keywords)


def enrich_gap_with_line(analysis: dict, gap: RemainingGap) -> dict:
    d = asdict(gap)
    m = re.match(r"^L(\d+):", gap.reason or "")
    if m:
        d["line"] = int(m.group(1))
    for f in analysis.get("files", []):
        fp = f.get("path", "")
        if fp == gap.file or Path(fp).name == Path(gap.file).name:
            d.setdefault("language", f.get("language", ""))
            if d.get("line"):
                return d
            for s in f.get("symbols", []):
                if s.get("name") == gap.symbol:
                    d["line"] = s.get("line")
                    return d
    return d


def dedupe_analysis(
    data: dict,
    corpus: str,
    *,
    test_files: list[dict] | None = None,
    coverage: dict[str, set[int]] | None = None,
) -> list[RemainingGap]:
    remaining: list[RemainingGap] = []
    for f in data.get("files", []):
        path = f.get("path", "")
        for hint in f.get("gap_hints", []):
            sym = hint.get("symbol", "")
            gtype = hint.get("gap_type", "")
            covered = False
            covered_by: str | None = None

            if test_files:
                if gap_covered_cross_file(test_files, path, sym, gtype):
                    covered = True
                    covered_by = "cross_file_strong_assert"
            elif gap_likely_covered(corpus, sym, gtype):
                covered = True
                covered_by = "merged_corpus"

            if not covered and coverage:
                m = re.match(r"^L(\d+):", hint.get("reason", "") or "")
                line = int(m.group(1)) if m else None
                if not line:
                    for s in f.get("symbols", []):
                        if s.get("name") == sym:
                            line = s.get("line")
                            break
                if line:
                    from coverage_parser import line_covered
                    if line_covered(coverage, path, line):
                        conf = hint.get("confidence", "medium")
                        if conf == "high" or gtype in SCENARIO_GAP_TYPES:
                            covered = False
                        else:
                            covered = True
                            covered_by = f"line_covered:{line}"

            if covered:
                continue
            remaining.append(RemainingGap(
                file=path,
                symbol=sym,
                gap_type=gtype,
                priority=hint.get("priority", "P0"),
                reason=hint.get("reason", ""),
                covered_by=covered_by,
            ))
    return remaining


def main() -> None:
    parser = argparse.ArgumentParser(description="Dedupe gap hints against existing tests")
    parser.add_argument("--analysis", help="Path to analyze_diff JSON (default: stdin)")
    parser.add_argument("--tests", nargs="+", required=True, help="Test directories")
    parser.add_argument("--coverage-json", help="coverage.py or Istanbul JSON for line evidence")
    parser.add_argument("--json", action="store_true", help="Output JSON")
    args = parser.parse_args()

    if args.analysis:
        data = json.loads(Path(args.analysis).read_text(encoding="utf-8"))
    else:
        data = json.load(sys.stdin)

    test_file_list = read_test_files([Path(t) for t in args.tests])
    corpus = read_test_corpus([Path(t) for t in args.tests])
    coverage = None
    if args.coverage_json:
        from coverage_parser import load_coverage
        coverage = load_coverage(Path(args.coverage_json))
    remaining = dedupe_analysis(
        data, corpus, test_files=test_file_list, coverage=coverage,
    )

    if args.json:
        enriched = [enrich_gap_with_line(data, g) for g in remaining]
        print(json.dumps(enriched, indent=2, ensure_ascii=False))
    else:
        print(f"Remaining gaps: {len(remaining)}")
        for g in remaining:
            print(f"  [{g.priority}] {g.file} :: {g.symbol} / {g.gap_type}")

    # exit 0 always (robust)


if __name__ == "__main__":
    main()
