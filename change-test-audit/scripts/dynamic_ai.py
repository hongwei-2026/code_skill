"""Static-first dual mode: escalate to AI when static rules are insufficient."""

from __future__ import annotations

import re
from typing import Any

from scenario_rules import SCENARIO_GAP_TYPES

# Patterns that suggest cross-call risk but may not match a registered rule family
STATIC_MISS_PATTERNS: list[tuple[str, str]] = [
    (r"_relay_\w+|relay_\w+|_phase_echo|phase_family|codecache|window_capsule", "state_residue"),
    (r"need_sync|should_wait|barrier|synchronize", "sync_barrier_loss"),
    (r"idempotency|outbox|dedup_key", "idempotency_loss"),
    (r"_carryover|stale_budget|context_bucket", "stale_carryover"),
]

GENERIC_GAP_TYPES = frozenset({
    "happy_path", "boundary", "error_path", "branch_coverage", "async_rejection",
})


def find_static_misses(
    analysis: dict,
    file_contents: dict[str, str] | None = None,
) -> list[dict]:
    """Code smells cross-invocation risk without a matching scenario hint."""
    misses: list[dict] = []
    for f in analysis.get("files", []):
        path = f.get("path", "")
        content = (file_contents or {}).get(path, "")
        if not content:
            continue
        hint_types = {h.get("gap_type") for h in f.get("gap_hints", [])}
        for pattern, suggested in STATIC_MISS_PATTERNS:
            if not re.search(pattern, content, re.I):
                continue
            if suggested in hint_types:
                continue
            misses.append({
                "file": path,
                "symbol": "*",
                "gap_type": suggested,
                "priority": "P0",
                "reason": f"静态未命中：代码含 `{pattern}` 模式，建议人工/AI 确认 {suggested}",
                "confidence": "medium",
                "static_miss": True,
                "needs_ai": True,
            })
            break
    return misses


def gaps_needing_ai_escalation(gaps: list[dict], *, mode: str = "auto") -> list[dict]:
    if mode == "static":
        return []
    if mode == "full-ai":
        return list(gaps)
    out: list[dict] = []
    for g in gaps:
        if g.get("needs_ai") or g.get("static_miss"):
            out.append(g)
            continue
        if g.get("false_coverage"):
            out.append(g)
            continue
        if g.get("coverage_status") == "false_covered":
            out.append(g)
            continue
        gtype = g.get("gap_type", "")
        conf = g.get("confidence", "medium")
        if mode == "auto" and gtype in GENERIC_GAP_TYPES and conf == "low":
            if g.get("priority") == "P0":
                out.append(g)
    return out


def apply_dynamic_ai(
    gaps: list[dict],
    analysis: dict,
    *,
    mode: str = "auto",
    use_ai: bool,
    lens: str = "senior",
    file_contents: dict[str, str] | None = None,
) -> tuple[list[dict], list[dict], dict]:
    """
    Returns (gaps, ai_escalated, stats).
    Adds static_miss gaps and runs AI only on escalated subset when mode=auto.
    """
    stats: dict = {"mode": mode, "static_miss_count": 0, "ai_escalated_count": 0}
    misses = find_static_misses(analysis, file_contents)
    stats["static_miss_count"] = len(misses)
    merged = list(gaps)
    existing = {(g.get("file"), g.get("symbol"), g.get("gap_type")) for g in merged}
    for m in misses:
        key = (m.get("file"), m.get("symbol"), m.get("gap_type"))
        if key not in existing:
            merged.append(m)
            existing.add(key)

    to_ai = gaps_needing_ai_escalation(merged, mode=mode)
    stats["ai_escalated_count"] = len(to_ai)

    if not use_ai or not to_ai or mode == "static":
        return merged, [], stats

    from ai_propose import enrich_with_ai_proposals
    enriched, proposals = enrich_with_ai_proposals(
        to_ai, analysis, lens=lens, file_contents=file_contents,
    )
    stats["ai_proposals"] = len(proposals)
    by_key = {(g.get("file"), g.get("symbol"), g.get("gap_type")): g for g in enriched}
    out: list[dict] = []
    for g in merged:
        key = (g.get("file"), g.get("symbol"), g.get("gap_type"))
        out.append(by_key.get(key, g))
    return out, proposals, stats
