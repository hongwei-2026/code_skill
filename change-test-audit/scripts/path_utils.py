"""Path helpers for readable reports."""

from __future__ import annotations

from pathlib import Path


def shorten_path(path: str, base: Path | None = None) -> str:
    """Prefer repo-relative or filename over absolute Windows paths."""
    if not path:
        return path
    p = Path(path)
    if base:
        try:
            return str(p.relative_to(base)).replace("\\", "/")
        except ValueError:
            pass
    # fallback: last 2 path parts
    parts = p.parts
    if len(parts) >= 2:
        return "/".join(parts[-2:]).replace("\\", "/")
    return p.name


def format_location(file: str, line: int | None, base: Path | None = None) -> str:
    short = shorten_path(file, base)
    return f"{short}:{line}" if line else short
