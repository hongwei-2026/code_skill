#!/usr/bin/env python3
"""Validate and pack security-change-audit for SkillHub / competition ZIP submission."""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
import zipfile
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_ROOT = SCRIPT_DIR.parent
SKILL_NAME = "security-change-audit"

MAX_FILE_BYTES = 10_485_760
MAX_TOTAL_BYTES = 104_857_600
MAX_FILES = 500

SKIP_DIRS = {
    "__pycache__", ".pytest_cache", ".security-change-audit", ".git", ".agents",
    "node_modules", ".venv", "venv", "__MACOSX",
}
SKIP_FILE_NAMES = {
    "deep" + "seek.env", ".env", ".DS_Store",
    f"{SKILL_NAME}.zip", f"{SKILL_NAME}-submit.zip",
}
SKIP_FILE_PREFIXES = ("._", ".tmp_")

ALLOWED_SUFFIX = {
    ".md", ".txt", ".json", ".yaml", ".yml", ".html", ".css", ".csv", ".pdf",
    ".toml", ".xml", ".ini", ".cfg",
    ".js", ".cjs", ".mjs", ".ts", ".py", ".sh", ".rb", ".go", ".rs", ".java", ".kt",
    ".lua", ".sql", ".r", ".bat", ".ps1", ".zsh", ".bash",
    ".png", ".jpg", ".jpeg", ".svg", ".gif", ".webp", ".ico",
}

DENIED_SUFFIX = {
    ".zip", ".tar", ".gz", ".example", ".diff", ".exe", ".dll", ".sqlite", ".db",
}

SECRET_PATTERNS = [
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"ghp_[A-Za-z0-9]{20,}"),
    re.compile(r"sk-(?!changeme|example|your|replace|dummy|test|fake|xxx)[A-Za-z0-9_-]{20,}"),
]

CREDENTIAL_PATTERNS = [
    re.compile(
        r"(?i)(api[_-]?key|secret|password|token)\s*[:=]\s*[\"']"
        r"(?!.*(?:your|example|sample|placeholder|changeme|replace|dummy|mock|test|fake|todo|xxx|redacted|not-real|demo))"
        r"[^\"']{12,}[\"']"
    ),
]


def collect_files(root: Path) -> list[Path]:
    files: list[Path] = []
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        if any(part in SKIP_DIRS for part in p.parts):
            continue
        if p.name in SKIP_FILE_NAMES:
            continue
        if any(p.name.startswith(prefix) for prefix in SKIP_FILE_PREFIXES):
            continue
        suffix = p.suffix.lower()
        if suffix in DENIED_SUFFIX:
            continue
        if suffix.endswith(".env"):
            continue
        if suffix and suffix not in ALLOWED_SUFFIX:
            continue
        files.append(p)
    return files


def scan_secrets(files: list[Path], root: Path) -> list[str]:
    errors: list[str] = []
    text_suffixes = {".md", ".txt", ".json", ".yaml", ".yml", ".py", ".js", ".ts", ".html", ".sh"}
    for f in files:
        if f.suffix.lower() not in text_suffixes:
            continue
        if "fixtures" in f.parts and (
            f.name.startswith("vulnerable")
            or "adversarial_cases" in f.parts
            or "skill_breaker_cases" in f.parts
        ):
            continue
        try:
            text = f.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for pat in SECRET_PATTERNS + CREDENTIAL_PATTERNS:
            if pat.search(text):
                errors.append(f"Possible secret in pack file: {f.relative_to(root)}")
                break
    return errors


def validate_pack(root: Path) -> tuple[bool, list[str]]:
    errors: list[str] = []
    if not (root / "SKILL.md").is_file():
        errors.append("Missing SKILL.md")

    proc = subprocess.run(
        [sys.executable, str(SCRIPT_DIR / "validate_skill.py"), str(root)],
        capture_output=True, text=True,
    )
    if proc.returncode != 0:
        errors.append(proc.stdout.strip() or "validate_skill failed")

    proc2 = subprocess.run(
        [sys.executable, str(SCRIPT_DIR / "self_test.py")],
        capture_output=True, text=True, cwd=str(root),
    )
    if proc2.returncode != 0:
        errors.append("self_test failed:\n" + (proc2.stdout or proc2.stderr)[-2000:])

    files = collect_files(root)
    if len(files) > MAX_FILES:
        errors.append(f"Too many files: {len(files)}")
    total = sum(f.stat().st_size for f in files)
    if total > MAX_TOTAL_BYTES:
        errors.append(f"Package too large: {total} bytes")
    for f in files:
        if f.stat().st_size > MAX_FILE_BYTES:
            errors.append(f"File too large: {f.relative_to(root)}")

    errors.extend(scan_secrets(files, root))
    return not errors, errors


def write_zip(root: Path, out_path: Path, *, nested: bool = True) -> None:
    files = collect_files(root)
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in files:
            rel = f.relative_to(root).as_posix()
            arc = f"{SKILL_NAME}/{rel}" if nested else rel
            data = f.read_bytes()
            if f.suffix.lower() in {".md", ".txt", ".py", ".json", ".yaml", ".yml", ".html", ".sh"}:
                data = data.decode("utf-8").replace("\r\n", "\n").encode("utf-8")
            zf.writestr(arc, data)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check-only", action="store_true")
    parser.add_argument("-o", "--output", default=f"{SKILL_NAME}-submit.zip")
    args = parser.parse_args()

    ok, errors = validate_pack(SKILL_ROOT)
    if errors:
        print("Pack validation FAILED:")
        for e in errors:
            print(f"  - {e}")
        if args.check_only:
            return 1
    else:
        print("Pack validation OK")

    if args.check_only:
        return 0 if ok else 1

    if not ok:
        return 1

    out = Path(args.output)
    if not out.is_absolute():
        out = SKILL_ROOT / out
    write_zip(SKILL_ROOT, out)
    print(f"Wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
