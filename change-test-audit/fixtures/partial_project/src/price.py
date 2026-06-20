"""Partial coverage fixture — only happy_path tested; boundary/error missing."""

from __future__ import annotations


def format_price(cents: int) -> str:
    if cents < 0:
        raise ValueError("negative cents")
    if cents == 0:
        return "0.00"
    return f"{cents / 100:.2f}"
