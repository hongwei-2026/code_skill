"""Track source edits against expert diagnosis session."""

from __future__ import annotations

import hashlib
import json
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


@dataclass
class FileSnapshot:
    path: str
    content: str
    mtime: float
    sha256: str


def file_snapshot(path: Path) -> FileSnapshot | None:
    if not path.is_file():
        return None
    try:
        content = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    return FileSnapshot(
        path=str(path.resolve()),
        content=content,
        mtime=path.stat().st_mtime,
        sha256=hashlib.sha256(content.encode("utf-8", errors="replace")).hexdigest(),
    )


def diff_line_ranges(old: str, new: str) -> list[tuple[int, int]]:
    """Return 1-based inclusive line ranges that changed."""
    old_lines = old.splitlines()
    new_lines = new.splitlines()
    max_len = max(len(old_lines), len(new_lines))
    changed: list[int] = []
    for i in range(max_len):
        o = old_lines[i] if i < len(old_lines) else ""
        n = new_lines[i] if i < len(new_lines) else ""
        if o != n:
            changed.append(i + 1)
    if not changed:
        return []
    ranges: list[tuple[int, int]] = []
    start = end = changed[0]
    for ln in changed[1:]:
        if ln == end + 1:
            end = ln
        else:
            ranges.append((start, end))
            start = end = ln
    ranges.append((start, end))
    return ranges


def match_gaps_to_range(
    gaps: list[dict],
    file_path: str,
    start: int,
    end: int,
    *,
    slack: int = 8,
) -> list[dict]:
    from expert_utils import parse_line_from_reason

    fp = Path(file_path).name
    matched: list[dict] = []
    for g in gaps:
        gf = g.get("file", "")
        if Path(gf).name != fp and gf != file_path:
            continue
        line = g.get("line") or parse_line_from_reason(g.get("reason", ""))
        if line is None:
            matched.append(g)
            continue
        if start - slack <= line <= end + slack:
            matched.append(g)
    return matched


def build_session(
    *,
    files: list[str],
    gaps: list[dict],
    path_base: Path,
) -> dict[str, Any]:
    snapshots: dict[str, dict] = {}
    for f in files:
        p = Path(f)
        if not p.is_file():
            p = path_base / f
        snap = file_snapshot(p.resolve() if p.is_file() else Path(f))
        if snap:
            snapshots[snap.path] = asdict(snap)
    return {
        "version": "1.6",
        "created": datetime.now(timezone.utc).isoformat(),
        "path_base": str(path_base.resolve()),
        "files": list(snapshots.keys()),
        "snapshots": snapshots,
        "gaps": gaps,
    }


def save_session(session: dict[str, Any], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(session, indent=2, ensure_ascii=False), encoding="utf-8")


def load_session(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def scan_changes(session: dict[str, Any]) -> list[dict[str, Any]]:
    """Compare current files to session baseline; return change events."""
    events: list[dict[str, Any]] = []
    gaps = session.get("gaps", [])
    for path_str, old_data in session.get("snapshots", {}).items():
        path = Path(path_str)
        snap = file_snapshot(path)
        if snap is None:
            continue
        if snap.sha256 == old_data.get("sha256"):
            continue
        ranges = diff_line_ranges(old_data.get("content", ""), snap.content)
        for start, end in ranges:
            matched = match_gaps_to_range(gaps, path_str, start, end)
            events.append({
                "file": path_str,
                "start": start,
                "end": end,
                "matched_gaps": matched,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            })
        session["snapshots"][path_str] = asdict(snap)
    return events


def watch_session(
    session_path: Path,
    *,
    interval: float = 2.0,
    once: bool = False,
    on_event=None,
) -> None:
    session = load_session(session_path)
    seen: set[str] = set()

    def emit(event: dict[str, Any]) -> None:
        key = f"{event['file']}:{event['start']}-{event['end']}:{event['timestamp'][:19]}"
        if key in seen:
            return
        seen.add(key)
        if on_event:
            on_event(event)
        else:
            from expert_utils import format_change_event
            ts = event["timestamp"][11:19]
            msg = format_change_event(
                file=Path(event["file"]).name,
                start_line=event["start"],
                end_line=event["end"],
                matched_gaps=event["matched_gaps"],
            )
            print(f"\n[{ts}] {msg}")

    while True:
        events = scan_changes(session)
        save_session(session, session_path)
        for ev in events:
            emit(ev)
        if once:
            break
        time.sleep(interval)
