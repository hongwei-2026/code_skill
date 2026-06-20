"""Gap scoring, focus views, weak-coverage detection, and audit statistics."""

from __future__ import annotations

from typing import Any

from dedupe_gaps import (
    gap_covered_cross_file,
    gap_covered_per_file,
    gap_likely_covered,
    read_test_files,
    symbol_mentioned,
)
from expert_utils import filter_expert_gaps
from scenario_rules import SCENARIO_GAP_TYPES

GENERIC_TYPES = frozenset({
    "happy_path", "boundary", "error_path", "branch_coverage", "async_rejection",
})

TYPE_WEIGHT: dict[str, int] = {
    "auth_weak_token": 100,
    "auth_bypass": 100,
    "authz_bypass": 100,
    "code_injection": 95,
    "sensitive_leak": 90,
    "projection_drift": 88,
    "state_residue": 86,
    "metadata_drift": 84,
    "sync_barrier_loss": 83,
    "stale_carryover": 81,
    "idempotency_loss": 79,
    "saga_consistency": 85,
    "concurrency_race": 82,
    "toctou": 80,
    "business_logic_flaw": 78,
    "use_after_free": 75,
    "lock_free_ub": 75,
    "pin_violation": 75,
    "lock_scope": 70,
    "memory_leak": 68,
    "retry_storm": 65,
    "cache_stale": 62,
    "task_cancel_leak": 60,
    "resource_leak": 58,
    "channel_close_race": 58,
    "async_error_swallow": 55,
    "hook_deps": 52,
    "error_path": 20,
    "boundary": 10,
    "happy_path": 5,
    "branch_coverage": 15,
    "async_rejection": 18,
}


def score_gap(gap: dict) -> int:
    gtype = gap.get("gap_type", "")
    base = TYPE_WEIGHT.get(gtype, 30)
    if gap.get("priority") == "P0":
        base += 40
    if gap.get("weak_coverage"):
        base += 25
    from confidence import confidence_bonus
    base += confidence_bonus(gap.get("confidence", "medium"))
    if gap.get("aggregated"):
        base += 15
    line = gap.get("line") or 0
    return base * 1000 - int(line or 0)


def find_weak_coverage(
    analysis: dict,
    test_files: list[dict] | str,
) -> list[dict]:
    """Tests mention the symbol but lack strong assertions in the same file."""
    if isinstance(test_files, str):
        corpus = test_files.strip()
        if not corpus:
            return []
        test_files = [{"path": "", "name": "(merged)", "content": corpus}]

    if not test_files:
        return []

    out: list[dict] = []
    seen: set[tuple[str, str, str]] = set()
    for f in analysis.get("files", []):
        path = f.get("path", "")
        for hint in f.get("gap_hints", []):
            sym = hint.get("symbol", "")
            gtype = hint.get("gap_type", "")
            if gtype not in SCENARIO_GAP_TYPES:
                continue
            mentioning = [
                item for item in test_files
                if symbol_mentioned(item["content"], sym)
            ]
            if not mentioning:
                continue
            if gap_covered_per_file(test_files, sym, gtype):
                continue
            if test_files and gap_covered_cross_file(test_files, path, sym, gtype):
                continue
            key = (path, sym, gtype)
            if key in seen:
                continue
            seen.add(key)
            names = [m.get("name", "?") for m in mentioning]
            out.append({
                "file": path,
                "symbol": sym,
                "gap_type": gtype,
                "priority": hint.get("priority", "P0"),
                "reason": hint.get("reason", ""),
                "weak_coverage": True,
                "mentioning_tests": names,
                "coverage_note": (
                    f"测试 {', '.join(names[:3])}{'…' if len(names) > 3 else ''} "
                    "提到了符号，但同文件内缺少 403/forbidden/malformed 等强断言"
                ),
            })
    return out


def annotate_weak_flags(gaps: list[dict], weak_items: list[dict]) -> None:
    weak_keys = {
        (w.get("file", ""), w.get("symbol", ""), w.get("gap_type", ""))
        for w in weak_items
    }
    for g in gaps:
        key = (g.get("file", ""), g.get("symbol", ""), g.get("gap_type", ""))
        if key in weak_keys:
            g["weak_coverage"] = True
            g["coverage_note"] = "测试可能假覆盖：提到了符号但断言不够强"


def focus_gaps(gaps: list[dict], *, compact: bool = True) -> list[dict]:
    out = filter_expert_gaps(gaps, compact=compact) if compact else list(gaps)
    return sorted(out, key=score_gap, reverse=True)


def compute_audit_stats(
    *,
    gaps_all: list[dict],
    gaps_focus: list[dict] | None = None,
    weak_coverage: list[dict] | None = None,
    raw_hint_count: int | None = None,
) -> dict[str, Any]:
    focus = gaps_focus if gaps_focus is not None else focus_gaps(gaps_all)
    weak = weak_coverage or []
    scenario_focus = [g for g in focus if g.get("gap_type") in SCENARIO_GAP_TYPES]
    p0_all = [g for g in gaps_all if g.get("priority") == "P0"]
    generic_all = [g for g in gaps_all if g.get("gap_type") in GENERIC_TYPES]
    return {
        "raw_hint_count": raw_hint_count or len(gaps_all),
        "gap_count_full": len(gaps_all),
        "gap_count_focus": len(focus),
        "gap_count_p0": len(p0_all),
        "gap_count_scenario_focus": len(scenario_focus),
        "gap_count_generic": len(generic_all),
        "weak_coverage_count": len(weak),
        "hidden_noise": max(0, len(gaps_all) - len(focus)),
    }


def analysis_hints_as_gaps(analysis: dict) -> list[dict]:
    out: list[dict] = []
    for f in analysis.get("files", []):
        path = f.get("path", "")
        for h in f.get("gap_hints", []):
            gap = {
                "file": path,
                "symbol": h.get("symbol", ""),
                "gap_type": h.get("gap_type", ""),
                "priority": h.get("priority", "P0"),
                "reason": h.get("reason", ""),
                "confidence": h.get("confidence", "medium"),
                "signals": h.get("signals", []),
            }
            m = __import__("re").match(r"^L(\d+):", gap["reason"] or "")
            if m:
                gap["line"] = int(m.group(1))
            else:
                for s in f.get("symbols", []):
                    if s.get("name") == gap["symbol"]:
                        gap["line"] = s.get("line")
                        break
            out.append(gap)
    return out


def enrich_focus_from_diagnosed(focus: list[dict], diagnosed: list[dict]) -> list[dict]:
    """Copy HTML/AI fields from deduped diagnosis onto expert-equivalent focus rows."""
    index = {
        (g.get("file", ""), g.get("symbol", ""), g.get("gap_type", "")): g
        for g in diagnosed
    }
    merged: list[dict] = []
    for g in focus:
        key = (g.get("file", ""), g.get("symbol", ""), g.get("gap_type", ""))
        src = index.get(key, g)
        row = {**g}
        for field in (
            "title", "what", "why", "where", "action", "test_name_hint",
            "problem_headline", "failure_scenario", "code_snippet", "highlight_line",
            "action_steps", "sample_test_code", "verify_command", "open_location",
            "ai_summary", "ai_fix_hint", "expert_line", "language",
        ):
            if src.get(field):
                row[field] = src[field]
        merged.append(row)
    return merged


def merge_diagnosis_payload(
    diagnosed: dict,
    *,
    analysis: dict | None = None,
    test_files: list[dict] | None = None,
    corpus: str = "",
    coverage: dict[str, set[int]] | None = None,
    aggregate: bool = False,
    min_confidence: str = "low",
    mode: str = "auto",
    use_ai: bool = False,
    lens: str = "senior",
    file_contents: dict[str, str] | None = None,
) -> dict:
    """Enrich ai_diagnose output with focus list, weak coverage, and stats."""
    from confidence import CONFIDENCE_RANK
    from coverage_parser import coverage_stats_for_gaps
    from dynamic_ai import apply_dynamic_ai

    gaps = diagnosed.get("gaps", [])
    weak: list[dict] = []
    raw_hints = analysis_hints_as_gaps(analysis) if analysis else gaps
    min_rank = CONFIDENCE_RANK.get(min_confidence, 1)
    raw_hints = [
        g for g in raw_hints
        if CONFIDENCE_RANK.get(g.get("confidence", "medium"), 2) >= min_rank
    ]
    gaps_focus = focus_gaps(raw_hints)
    gaps_focus = enrich_focus_from_diagnosed(gaps_focus, gaps)

    files_for_weak = test_files
    if files_for_weak is None and corpus:
        files_for_weak = [{"path": "", "name": "(merged)", "content": corpus.lower()}]

    if files_for_weak or coverage:
        from coverage_verdict import annotate_gaps_coverage
        annotate_gaps_coverage(gaps, test_files=files_for_weak, coverage=coverage)
        annotate_gaps_coverage(gaps_focus, test_files=files_for_weak, coverage=coverage)

    if analysis and files_for_weak:
        weak = find_weak_coverage(analysis, files_for_weak)
        annotate_weak_flags(gaps, weak)
        annotate_weak_flags(gaps_focus, weak)

    gaps, ai_proposals, dynamic_stats = apply_dynamic_ai(
        gaps, analysis or {}, mode=mode, use_ai=use_ai,
        lens=lens, file_contents=file_contents,
    )
    if ai_proposals:
        diagnosed["ai_proposals"] = ai_proposals
    diagnosed["dynamic_ai"] = dynamic_stats

    # AI / static_miss 必须进入「建议优先」，否则 HTML 默认视图看不到
    ai_focus: list[dict] = [
        g for g in gaps
        if g.get("ai_proposed") or g.get("needs_review") or g.get("static_miss")
    ]
    seen_focus = {
        (g.get("file", ""), g.get("symbol", ""), g.get("gap_type", ""))
        for g in gaps_focus
    }
    for g in ai_focus:
        key = (g.get("file", ""), g.get("symbol", ""), g.get("gap_type", ""))
        if key not in seen_focus:
            gaps_focus.insert(0, g)
            seen_focus.add(key)

    if aggregate:
        from gap_aggregate import aggregate_gaps
        gaps_focus, merged_n = aggregate_gaps(gaps_focus)
        diagnosed["aggregate_merged_groups"] = merged_n

    raw_count = len(raw_hints)
    stats = compute_audit_stats(
        gaps_all=gaps,
        gaps_focus=gaps_focus,
        weak_coverage=weak,
        raw_hint_count=raw_count,
    )
    if coverage:
        stats.update(coverage_stats_for_gaps(gaps, coverage))
    stats["false_coverage_count"] = sum(
        1 for g in gaps if g.get("false_coverage") or g.get("coverage_status") == "false_covered"
    )
    stats.update({k: v for k, v in dynamic_stats.items() if k not in stats})
    stats["ai_proposal_count"] = len(ai_focus)
    diagnosed["gaps_focus"] = gaps_focus
    diagnosed["gaps_full"] = gaps
    diagnosed["weak_coverage"] = weak
    diagnosed["stats"] = stats
    diagnosed["gap_count"] = stats["gap_count_full"]
    diagnosed["gap_count_focus"] = stats["gap_count_focus"]
    return diagnosed
