"""Sample project for end-to-end skill workflow test."""

from __future__ import annotations


def parse_amount(raw: str) -> int:
    if raw is None:
        raise TypeError("raw must be str")
    raw = raw.strip()
    if not raw:
        raise ValueError("empty amount")
    if not raw.isdigit():
        raise ValueError("non-numeric")
    return int(raw)
