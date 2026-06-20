"""Git-based file collection for API change documentation."""

from __future__ import annotations

import subprocess
from pathlib import Path

SRC_EXTS = {
    ".py", ".ts", ".tsx", ".js", ".jsx", ".java", ".go", ".cpp", ".rs", ".rust",
}
SKIP_DIRS = {"node_modules", "dist", "build", ".git", "__pycache__", "coverage"}


def collect_git_changed_files(ref: str, cwd: Path) -> tuple[list[str], str | None]:
    """Return source file paths changed vs ref (git diff --name-only)."""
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
    seen: set[str] = set()
    for line in proc.stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        p = Path(line)
        if p.suffix.lower() not in SRC_EXTS:
            continue
        if any(part in SKIP_DIRS for part in p.parts):
            continue
        if line not in seen:
            seen.add(line)
            paths.append(line)

    try:
        untracked = subprocess.run(
            ["git", "ls-files", "--others", "--exclude-standard"],
            capture_output=True, text=True, timeout=30, cwd=str(cwd),
        )
        if untracked.returncode == 0:
            for line in untracked.stdout.splitlines():
                line = line.strip()
                if not line or line in seen:
                    continue
                p = Path(line)
                if p.suffix.lower() not in SRC_EXTS:
                    continue
                if any(part in SKIP_DIRS for part in p.parts):
                    continue
                seen.add(line)
                paths.append(line)
    except (FileNotFoundError, subprocess.TimeoutExpired):
        pass

    return sorted(paths), None


def read_git_file_at_ref(path: str, ref: str, cwd: Path) -> str | None:
    """Read file content at a git ref (e.g. HEAD). Returns None if missing."""
    try:
        proc = subprocess.run(
            ["git", "show", f"{ref}:{path}"],
            capture_output=True, text=True, timeout=15, cwd=str(cwd),
        )
        if proc.returncode != 0:
            return None
        return proc.stdout
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return None
