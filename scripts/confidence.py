"""Confidence scoring for gap hints (high / medium / low)."""

from __future__ import annotations

from dataclasses import dataclass

from scenario_rules import SCENARIO_GAP_TYPES

GENERIC_GAP_TYPES = frozenset({
    "happy_path", "boundary", "error_path", "branch_coverage", "async_rejection",
})

HIGH_CONFIDENCE_SCENARIO = frozenset({
    "auth_bypass", "auth_weak_token", "authz_bypass", "code_injection",
    "sensitive_leak", "use_after_free", "lock_free_ub", "pin_violation",
    "idempotency_loss", "projection_drift",
})

CONFIDENCE_RANK = {"high": 3, "medium": 2, "low": 1}


@dataclass
class HintConfidence:
    level: str
    signals: list[str]


def _has_line(reason: str) -> bool:
    return bool(reason and reason.startswith("L") and ": " in reason)


def infer_confidence(gap_type: str, *, reason: str = "", priority: str = "P0") -> HintConfidence:
    signals: list[str] = []
    if gap_type in GENERIC_GAP_TYPES:
        if gap_type == "happy_path":
            return HintConfidence("low", ["generic_happy_path"])
        if gap_type == "boundary":
            return HintConfidence("low", ["generic_boundary"])
        if gap_type == "async_rejection" and priority == "P1":
            return HintConfidence("low", ["async_p1"])
        return HintConfidence("medium", ["generic_structural"])

    if gap_type not in SCENARIO_GAP_TYPES:
        return HintConfidence("medium", ["unknown_type"])

    if _has_line(reason):
        signals.append("line_anchor")
    if gap_type in HIGH_CONFIDENCE_SCENARIO:
        signals.append("high_value_rule")
    else:
        signals.append("scenario_rule")

    if gap_type in HIGH_CONFIDENCE_SCENARIO and _has_line(reason):
        return HintConfidence("high", signals)
    if _has_line(reason):
        return HintConfidence("medium", signals)
    return HintConfidence("medium", signals)


def confidence_bonus(level: str) -> int:
    return {"high": 60, "medium": 0, "low": -40}.get(level, 0)


def merge_confidence(a: str, b: str) -> str:
    return a if CONFIDENCE_RANK.get(a, 0) >= CONFIDENCE_RANK.get(b, 0) else b
