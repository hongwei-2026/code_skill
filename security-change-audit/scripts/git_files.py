"""Git-based file collection for diff-focused security audits."""

from __future__ import annotations

import subprocess
from pathlib import Path

SRC_EXTS = {
    ".py", ".ts", ".tsx", ".js", ".jsx", ".java", ".go", ".cpp", ".rs",
    ".vue", ".php", ".rb",
}
SKIP_DIRS = {"node_modules", "dist", "build", ".git", "__pycache__", "coverage", "vendor"}


def collect_git_changed_files(ref: str, cwd: Path) -> tuple[list[str], str | None]:
    """Return source file paths changed vs ref."""
    try:
        proc = subprocess.run(
            ["git", "diff", ref, "--name-only", "--diff-filter=ACMR"],
            capture_output=True, text=True, timeout=30, cwd=str(cwd),
        )
        if proc.returncode != 0:
            return [], proc.stderr.strip() or "git diff failed"
    except FileNotFoundError:
        return [], "git not found"
    except subprocess.TimeoutExpired:
        return [], "git diff timed out"

    paths: list[str] = []
    for line in proc.stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        p = Path(line)
        if p.suffix.lower() not in SRC_EXTS:
            continue
        if any(part in SKIP_DIRS for part in p.parts):
            continue
        full = cwd / line
        if full.is_file():
            paths.append(str(full.resolve()))
    return paths, None
