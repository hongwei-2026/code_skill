#!/usr/bin/env python3
"""Dump AI proposals for static_miss gaps (demo)."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT = SCRIPT_DIR.parent
sys.path.insert(0, str(SCRIPT_DIR))


def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: dump_ai_proposals.py <file1> [file2...]", file=sys.stderr)
        return 1
    files = [str(Path(f).resolve()) for f in sys.argv[1:]]
    py = sys.executable
    proc = subprocess.run(
        [py, str(SCRIPT_DIR / "analyze_diff.py"), "--files", *files],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    analysis = json.loads(proc.stdout)
    file_contents = {
        fp: Path(fp).read_text(encoding="utf-8", errors="replace") for fp in files
    }
    from ai_propose import enrich_with_ai_proposals
    from dynamic_ai import find_static_misses, gaps_needing_ai_escalation

    misses = find_static_misses(analysis, file_contents)
    print("=== STATIC MISS (AI escalated) ===")
    for m in misses:
        print(f"- {Path(m['file']).name} -> {m['gap_type']}: {m['reason'][:100]}")

    to_ai = gaps_needing_ai_escalation(misses, mode="auto")
    _, proposals = enrich_with_ai_proposals(
        to_ai, analysis,
        lens="enterprise",
        file_contents=file_contents,
    )
    print(f"\n=== AI PROPOSALS ({len(proposals)}) needs_review ===")
    for i, p in enumerate(proposals, 1):
        print(f"\n--- [{i}] {p.get('ai_source')} | {Path(p.get('file', '')).name} | {p.get('proposed_gap_type')} ---")
        print("summary:", p.get("summary", ""))
        print("test_draft:")
        print(p.get("test_draft", "(empty)"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
