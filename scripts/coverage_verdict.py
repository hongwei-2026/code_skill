"""Unified coverage verdict: strong / weak / false_covered / uncovered / line_only."""

from __future__ import annotations

from dedupe_gaps import (
    gap_covered_cross_file,
    gap_strongly_covered_in_text,
    symbol_mentioned,
    tests_linked_to_source,
)
from scenario_rules import SCENARIO_GAP_TYPES


def assess_gap_coverage(
    *,
    file_path: str,
    symbol: str,
    gap_type: str,
    line: int | None,
    test_files: list[dict] | None,
    coverage: dict[str, set[int]] | None,
    confidence: str = "medium",
) -> dict:
    """
    Returns coverage_status and human-readable coverage_note.
    Status: strong | weak | false_covered | line_only | uncovered
    """
    if not test_files:
        return {"coverage_status": "uncovered", "coverage_note": "无测试语料"}

    linked = tests_linked_to_source(file_path, test_files)
    pool = linked if linked else test_files
    mentioning = [t for t in pool if symbol_mentioned(t["content"], symbol)]

    strong = any(
        gap_strongly_covered_in_text(t["content"], symbol, gap_type) for t in pool
    )
    if strong:
        src = "cross_file" if linked else "same_or_any_test"
        return {
            "coverage_status": "strong",
            "coverage_note": f"强断言已覆盖（{src}）",
            "linked_tests": [t.get("name", "?") for t in mentioning[:3]],
        }

    line_hit = False
    if coverage and line:
        from coverage_parser import line_covered
        line_hit = line_covered(coverage, file_path, line)

    if mentioning and line_hit:
        return {
            "coverage_status": "false_covered",
            "coverage_note": "假覆盖：行已执行但缺 403/forbidden/idempot 等强断言",
            "linked_tests": [t.get("name", "?") for t in mentioning[:3]],
        }

    if mentioning:
        return {
            "coverage_status": "weak",
            "coverage_note": "弱覆盖：测试提到符号但断言不够强",
            "linked_tests": [t.get("name", "?") for t in mentioning[:3]],
        }

    if line_hit and gap_type not in SCENARIO_GAP_TYPES and confidence == "low":
        return {
            "coverage_status": "line_only",
            "coverage_note": "行已覆盖但无符号级断言（低置信通用项）",
            "linked_tests": [],
        }

    return {"coverage_status": "uncovered", "coverage_note": "未覆盖"}


def annotate_gaps_coverage(
    gaps: list[dict],
    *,
    test_files: list[dict] | None,
    coverage: dict[str, set[int]] | None,
) -> None:
    for g in gaps:
        verdict = assess_gap_coverage(
            file_path=g.get("file", ""),
            symbol=g.get("symbol", ""),
            gap_type=g.get("gap_type", ""),
            line=g.get("line"),
            test_files=test_files,
            coverage=coverage,
            confidence=g.get("confidence", "medium"),
        )
        g["coverage_status"] = verdict["coverage_status"]
        g["coverage_note"] = verdict.get("coverage_note", "")
        if verdict.get("linked_tests"):
            g["linked_tests"] = verdict["linked_tests"]
        if verdict["coverage_status"] == "false_covered":
            g["false_coverage"] = True
        elif verdict["coverage_status"] == "weak":
            g["weak_coverage"] = True
