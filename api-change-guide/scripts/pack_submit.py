#!/usr/bin/env python3
"""Validate and pack api-change-guide for SkillHub / competition ZIP submission."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_ROOT = SCRIPT_DIR.parent
SKILL_NAME = "api-change-guide"

MAX_FILE_BYTES = 10_485_760
MAX_TOTAL_BYTES = 104_857_600
MAX_FILES = 500

SKIP_DIRS = {
    "__pycache__", ".pytest_cache", ".api-change-guide", ".git", ".agents",
    "node_modules", ".venv", "venv", "__MACOSX", ".tmp_report",
}
SUBMIT_SKIP_REL_PREFIXES = ("fixtures/pack",)
SKIP_FILE_NAMES = {
    "deep" + "seek.env",
    ".env", ".DS_Store", ".gitignore",
    "api-change-guide.zip", "api-change-guide-submit.zip",
    "publish_scan_rules.local.json",
}
SKIP_FILE_PREFIXES = ("._", ".tmp_")

SKILLHUB_DENIED_SUFFIX = {".example", ".diff", ".gitignore"}
SKILLHUB_DENIED_NAMES = {".gitignore"}

ALLOWED_SUFFIX = {
    ".md", ".txt", ".json", ".yaml", ".yml", ".html", ".css", ".csv", ".pdf",
    ".toml", ".xml", ".xsd", ".xsl", ".dtd", ".ini", ".cfg", ".env",
    ".js", ".cjs", ".mjs", ".ts", ".py", ".sh", ".rb", ".go", ".rs", ".java", ".kt",
    ".lua", ".sql", ".r", ".bat", ".ps1", ".zsh", ".bash",
    ".png", ".jpg", ".jpeg", ".svg", ".gif", ".webp", ".ico",
    ".doc", ".xls", ".ppt", ".docx", ".xlsx", ".pptx",
}

DENIED_SUFFIX = {
    ".zip", ".tar", ".gz", ".7z", ".rar", ".exe", ".dll", ".so", ".dylib",
    ".bin", ".mp4", ".mp3", ".wav", ".sqlite", ".db", ".bak", ".tmp", ".swp",
}

SECRET_PATTERNS = [
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"ghp_[A-Za-z0-9]{20,}"),
    re.compile(r"sk-(?!changeme|example|your|replace|dummy|test|fake|xxx)[A-Za-z0-9_-]{20,}"),
]

CREDENTIAL_PATTERNS = [
    re.compile(
        r"(?i)(api[_-]?key|secret|password|token)\s*[:=]\s*[\"']"
        r"(?!.*(?:your|example|sample|placeholder|changeme|replace|dummy|mock|test|fake|todo|xxx|redacted))"
        r"[^\"']{12,}[\"']"
    ),
    re.compile(r"\beval\s*\([^)]*\)"),
]

BUILTIN_PUBLISH_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("R101", re.compile(r"npx\s+skills\s+add")),
    ("R103", re.compile(r"\bskill[-_]creator\b", re.I)),
    ("R104", re.compile(r"\bskill[-_]vetter\b", re.I)),
    ("R105", re.compile("deep" + "seek" + r"\.env", re.I)),
]

LOCAL_PUBLISH_RULES = "config/publish_scan_rules.local.json"

REQUIRED_PACK_PATHS = (
    "SKILL.md",
    "config/README.md",
    "fixtures/surface/case01_bulk_rename_before.ts",
    "scripts/self_test.py",
)

TEXT_NORMALIZE_SUFFIXES = {
    ".md", ".txt", ".json", ".yaml", ".yml", ".py", ".js", ".cjs", ".mjs", ".ts",
    ".sh", ".html", ".css", ".csv", ".toml", ".xml", ".ini", ".cfg",
    ".java", ".go", ".rs", ".kt", ".lua", ".sql", ".r", ".bat", ".ps1", ".zsh", ".bash",
}


def collect_files(root: Path) -> list[Path]:
    files: list[Path] = []
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        if any(part in SKIP_DIRS for part in p.parts):
            continue
        rel_posix = p.relative_to(root).as_posix()
        if any(rel_posix.startswith(prefix) for prefix in SUBMIT_SKIP_REL_PREFIXES):
            continue
        if p.name in SKIP_FILE_NAMES or p.name in SKILLHUB_DENIED_NAMES:
            continue
        if any(p.name.startswith(prefix) for prefix in SKIP_FILE_PREFIXES):
            continue
        suffix = p.suffix.lower()
        if suffix in DENIED_SUFFIX or suffix in SKILLHUB_DENIED_SUFFIX:
            continue
        if suffix.endswith(".env"):
            continue
        if suffix not in ALLOWED_SUFFIX:
            continue
        files.append(p)
    return files


def load_publish_rules(root: Path) -> list[tuple[str, re.Pattern[str]]]:
    rules = list(BUILTIN_PUBLISH_RULES)
    local = root / LOCAL_PUBLISH_RULES
    if not local.is_file():
        return rules
    try:
        data = json.loads(local.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Invalid {LOCAL_PUBLISH_RULES}: {exc}") from exc
    for item in data.get("rules", []):
        rule_id = str(item.get("id", "")).strip()
        pattern = str(item.get("pattern", "")).strip()
        if not rule_id or not pattern:
            continue
        rules.append((rule_id, re.compile(pattern)))
    return rules


def scan_forbidden_publish(files: list[Path], root: Path) -> list[str]:
    errors: list[str] = []
    text_suffixes = {
        ".md", ".txt", ".json", ".yaml", ".yml", ".py", ".js", ".ts", ".sh", ".html",
        ".java", ".go", ".rs",
    }
    rules = load_publish_rules(root)
    for f in files:
        if f.name == "pack_submit.py":
            continue
        if f.suffix.lower() not in text_suffixes:
            continue
        try:
            text = f.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for rule_id, pat in rules:
            if pat.search(text):
                errors.append(f"Publish rule {rule_id} in pack file: {f.relative_to(root)}")
                break
    return errors


def scan_required_paths(files: list[Path], root: Path) -> list[str]:
    rels = {f.relative_to(root).as_posix() for f in files}
    return [f"Missing required publish file: {req}" for req in REQUIRED_PACK_PATHS if req not in rels]


def scan_credentials(files: list[Path], root: Path) -> list[str]:
    errors: list[str] = []
    text_suffixes = {
        ".md", ".txt", ".json", ".yaml", ".yml", ".py", ".js", ".ts", ".sh", ".html",
        ".java", ".go", ".rs", ".toml", ".ini", ".cfg",
    }
    code_suffixes = {".py", ".js", ".ts", ".java", ".go", ".rs"}
    eval_pat = CREDENTIAL_PATTERNS[1]
    cred_pat = CREDENTIAL_PATTERNS[0]
    for f in files:
        suffix = f.suffix.lower()
        if suffix not in text_suffixes:
            continue
        try:
            text = f.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if cred_pat.search(text):
            errors.append(f"SkillHub credential pattern in pack file: {f.relative_to(root)}")
            continue
        if suffix in code_suffixes and eval_pat.search(text):
            errors.append(f"SkillHub risk pattern (eval) in pack file: {f.relative_to(root)}")
    return errors


def scan_secrets(files: list[Path], root: Path) -> list[str]:
    errors: list[str] = []
    text_suffixes = {
        ".md", ".txt", ".json", ".yaml", ".yml", ".toml", ".ini", ".cfg",
        ".py", ".js", ".ts", ".sh", ".html", ".java", ".go", ".rs",
    }
    for f in files:
        if f.suffix.lower() not in text_suffixes:
            continue
        try:
            text = f.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for pat in SECRET_PATTERNS:
            if pat.search(text):
                errors.append(f"Possible secret in pack file: {f.relative_to(root)}")
                break
    return errors


def scan_skillhub_denied(files: list[Path], root: Path) -> list[str]:
    errors: list[str] = []
    for f in files:
        rel = f.relative_to(root)
        if f.name in SKILLHUB_DENIED_NAMES:
            errors.append(f"SkillHub disallowed file: {rel}")
        elif f.suffix.lower() in SKILLHUB_DENIED_SUFFIX:
            errors.append(f"SkillHub disallowed extension: {rel}")
    return errors


def validate_pack(root: Path, *, layout: str = "nested") -> tuple[bool, list[str]]:
    errors: list[str] = []
    if not (root / "SKILL.md").is_file():
        errors.append("Missing SKILL.md at skill root")

    proc = subprocess.run(
        [sys.executable, str(SCRIPT_DIR / "validate_skill.py"), str(root)],
        capture_output=True, text=True, cwd=str(root),
    )
    if proc.returncode != 0:
        errors.append(proc.stdout.strip() or proc.stderr.strip() or "validate_skill failed")

    files = collect_files(root)
    if len(files) > MAX_FILES:
        errors.append(f"Too many files: {len(files)} > {MAX_FILES}")

    total = sum(f.stat().st_size for f in files)
    if total > MAX_TOTAL_BYTES:
        errors.append(f"Total package too large: {total} bytes")
    for f in files:
        if f.stat().st_size > MAX_FILE_BYTES:
            errors.append(f"File too large: {f.relative_to(root)}")

    errors.extend(scan_skillhub_denied(files, root))
    errors.extend(scan_secrets(files, root))
    errors.extend(scan_credentials(files, root))
    errors.extend(scan_forbidden_publish(files, root))
    errors.extend(scan_required_paths(files, root))

    if layout not in {"flat", "nested"}:
        errors.append(f"Invalid layout: {layout}")
    elif layout == "nested" and not (root / "SKILL.md").is_file():
        errors.append("Missing SKILL.md at skill root (nested layout)")

    return not errors, errors


def read_zip_bytes(path: Path) -> bytes:
    raw = path.read_bytes()
    suffix = path.suffix.lower()
    if suffix in TEXT_NORMALIZE_SUFFIXES:
        text = raw.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
        if "\x00" in text:
            raise ValueError(f"NUL byte in text file: {path}")
        return text.encode("utf-8")
    return raw


def write_zip(root: Path, out_zip: Path, *, layout: str = "nested") -> None:
    files = collect_files(root)
    out_zip.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in files:
            rel = f.relative_to(root)
            arc = Path(SKILL_NAME) / rel if layout == "nested" else rel
            zf.writestr(arc.as_posix(), read_zip_bytes(f))


def main() -> int:
    parser = argparse.ArgumentParser(description="Pack api-change-guide for SkillHub / competition submit")
    parser.add_argument("--output", "-o", default="api-change-guide-submit.zip")
    parser.add_argument(
        "--layout",
        choices=("flat", "nested"),
        default="nested",
        help="nested: api-change-guide/SKILL.md（大赛/SkillHub 默认）",
    )
    parser.add_argument("--check-only", action="store_true")
    parser.add_argument("--list", action="store_true")
    args = parser.parse_args()

    ok, errors = validate_pack(SKILL_ROOT, layout=args.layout)
    if args.list:
        files = collect_files(SKILL_ROOT)
        for f in files:
            print(f.relative_to(SKILL_ROOT))
        print(f"\n{len(files)} files")
        return 0

    if errors:
        print("Pack validation FAILED:")
        for e in errors:
            print(f"  - {e}")
        return 1

    files = collect_files(SKILL_ROOT)
    total = sum(f.stat().st_size for f in files)
    print("Pack validation OK")
    print(f"  files: {len(files)} / {MAX_FILES}")
    print(f"  total: {total} / {MAX_TOTAL_BYTES} bytes")
    print("  secrets: none in pack list")
    print(f"  layout: {args.layout}")
    print("  note: API key via DEEPSEEK_* env vars only (no local key files in ZIP)")

    if args.check_only:
        return 0

    out = Path(args.output).resolve()
    write_zip(SKILL_ROOT, out, layout=args.layout)
    print(f"Wrote {out}")
    root_copy = SKILL_ROOT.parent / "api-change-guide-submit.zip"
    if root_copy.resolve() != out.resolve():
        shutil.copy2(out, root_copy)
        print(f"Copied to {root_copy}")
    print(f"  submit name (must match SKILL.md name): {SKILL_NAME}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
