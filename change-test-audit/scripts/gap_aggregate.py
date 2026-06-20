"""Aggregate repetitive gaps (same file + gap_type) for compact display."""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path

from plain_language import GAP_LABELS


def aggregate_gaps(gaps: list[dict], *, min_count: int = 3) -> tuple[list[dict], int]:
    """
    Merge groups with >= min_count items sharing (file, gap_type).
    Returns (display_gaps, merged_group_count).
    """
    buckets: dict[tuple[str, str], list[dict]] = defaultdict(list)
    passthrough: list[dict] = []

    for g in gaps:
        gtype = g.get("gap_type", "")
        if gtype in ("happy_path", "boundary"):
            passthrough.append(g)
            continue
        key = (g.get("file", ""), gtype)
        buckets[key].append(g)

    display: list[dict] = list(passthrough)
    merged_groups = 0

    for (file_path, gtype), items in buckets.items():
        if len(items) < min_count:
            display.extend(items)
            continue
        merged_groups += 1
        lines = sorted({
            g.get("line") for g in items if g.get("line")
        })
        syms = [g.get("symbol", "?") for g in items[:6]]
        label = GAP_LABELS.get(gtype, gtype)
        line_hint = f"L{lines[0]}-L{lines[-1]}" if len(lines) >= 2 else (
            f"L{lines[0]}" if lines else ""
        )
        fname = Path(file_path).name
        display.append({
            **items[0],
            "symbol": f"({len(items)}× {label})",
            "aggregated": True,
            "aggregate_count": len(items),
            "aggregate_symbols": syms,
            "reason": (
                f"{fname} 中 {len(items)} 处 {label}（{line_hint or '多处'}）"
                f"：{', '.join(syms)}{'…' if len(items) > 6 else ''}"
            ),
            "confidence": max(
                (g.get("confidence", "medium") for g in items),
                key=lambda c: {"high": 3, "medium": 2, "low": 1}.get(c, 2),
            ),
        })

    return display, merged_groups
