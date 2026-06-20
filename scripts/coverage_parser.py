"""Parse coverage reports (Python coverage.py JSON, Istanbul coverage-final.json)."""

from __future__ import annotations

import json
from pathlib import Path


def _norm_path(path: str) -> str:
    return path.replace("\\", "/").lstrip("./")


def _merge_line_sets(target: dict[str, set[int]], path: str, lines: set[int]) -> None:
    key = _norm_path(path)
    target.setdefault(key, set()).update(lines)
    name = Path(path).name
    target.setdefault(name, set()).update(lines)


def load_coverage(path: Path) -> dict[str, set[int]]:
    """Return map of path-or-basename -> covered line numbers."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    out: dict[str, set[int]] = {}

    # Python coverage.py: {"files": {"src/foo.py": {"executed_lines": [1,2,...]}}}
    if isinstance(raw.get("files"), dict):
        for fpath, meta in raw["files"].items():
            if not isinstance(meta, dict):
                continue
            executed = meta.get("executed_lines") or meta.get("summary", {}).get("covered_lines")
            if isinstance(executed, list):
                _merge_line_sets(out, fpath, {int(x) for x in executed})
            elif isinstance(meta.get("executed_lines"), dict):
                _merge_line_sets(out, fpath, {int(k) for k, v in meta["executed_lines"].items() if v > 0})

    # Istanbul / nyc: {"path/to/file.ts": {"s": {...}, "statementMap": ...}}
    for key, meta in raw.items():
        if key in ("meta", "total", "files"):
            continue
        if not isinstance(meta, dict):
            continue
        if "statementMap" in meta and "s" in meta:
            covered: set[int] = set()
            smap = meta.get("statementMap", {})
            hits = meta.get("s", {})
            for sid, hit in hits.items():
                if not hit:
                    continue
                loc = smap.get(sid, {})
                start = loc.get("start", {})
                line = start.get("line")
                if line:
                    covered.add(int(line))
            if covered:
                _merge_line_sets(out, key, covered)

    return out


def line_covered(coverage: dict[str, set[int]], file_path: str, line: int | None) -> bool:
    if not coverage or not line:
        return False
    norm = _norm_path(file_path)
    name = Path(file_path).name
    for key in (norm, name, norm.split("/")[-1]):
        if key in coverage and line in coverage[key]:
            return True
    for cov_path, lines in coverage.items():
        if cov_path.endswith(name) and line in lines:
            return True
    return False


def coverage_stats_for_gaps(gaps: list[dict], coverage: dict[str, set[int]]) -> dict[str, int]:
    with_line = [g for g in gaps if g.get("line")]
    if not with_line:
        return {"gaps_with_line": 0, "gaps_line_covered": 0}
    covered_n = sum(
        1 for g in with_line
        if line_covered(coverage, g.get("file", ""), g.get("line"))
    )
    return {
        "gaps_with_line": len(with_line),
        "gaps_line_covered": covered_n,
    }
