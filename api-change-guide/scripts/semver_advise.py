#!/usr/bin/env python3
"""
Suggest semver bump (major / minor / patch) from API change summary.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path


def parse_version(raw: str) -> tuple[int, int, int] | None:
    m = re.match(r"^v?(\d+)\.(\d+)\.(\d+)", raw.strip())
    if not m:
        return None
    return int(m.group(1)), int(m.group(2)), int(m.group(3))


def suggest_bump(
    changes: list[dict],
    openapi_breaking: int = 0,
    openapi_compatible: int = 0,
    current_version: str | None = None,
) -> dict:
    breaking = sum(1 for c in changes if c.get("severity") == "breaking")
    compatible = sum(1 for c in changes if c.get("severity") == "compatible")
    has_openapi_rows = any(
        c.get("kind") == "openapi" or c.get("source") == "openapi" for c in changes
    )
    if not has_openapi_rows:
        breaking += openapi_breaking
        compatible += openapi_compatible
    total = breaking + compatible + sum(
        1 for c in changes if c.get("severity") not in ("breaking", "compatible")
    )
    if has_openapi_rows and total == 0:
        total = len(changes)

    if breaking > 0:
        bump = "major"
        reason = f"检测到 {breaking} 项破坏性变更（含 OpenAPI），须 bump 主版本号 (MAJOR)。"
        action = "通知所有调用方，更新迁移文档，考虑保留 deprecated 别名一个版本。"
    elif compatible > 0:
        bump = "minor"
        reason = f"仅有 {compatible} 项兼容新增，建议 bump 次版本号 (MINOR)。"
        action = "在 Changelog 的 Added 章节列出新 API；旧调用方无需改动。"
    elif total > 0:
        bump = "patch"
        reason = "变更均为文档/内部调整或非公开面，建议 bump 修订号 (PATCH)。"
        action = "常规发版即可。"
    else:
        bump = "none"
        reason = "未检测到公开 API 变更，可不升版本。"
        action = "无需发版；若仅修 bug 仍可按 PATCH 发版。"

    next_version = None
    if current_version:
        parsed = parse_version(current_version)
        if parsed:
            maj, mino, patch = parsed
            if bump == "major":
                next_version = f"{maj + 1}.0.0"
            elif bump == "minor":
                next_version = f"{maj}.{mino + 1}.0"
            elif bump == "patch":
                next_version = f"{maj}.{mino}.{patch + 1}"

    return {
        "recommended_bump": bump,
        "reason": reason,
        "action": action,
        "current_version": current_version,
        "suggested_version": next_version,
        "stats": {"breaking": breaking, "compatible": compatible, "total": total},
    }


def read_project_version(cwd: Path) -> str | None:
    pkg = cwd / "package.json"
    if pkg.is_file():
        try:
            data = json.loads(pkg.read_text(encoding="utf-8"))
            if data.get("version"):
                return str(data["version"])
        except (OSError, json.JSONDecodeError):
            pass
    pyproject = cwd / "pyproject.toml"
    if pyproject.is_file():
        try:
            text = pyproject.read_text(encoding="utf-8")
            m = re.search(r'^version\s*=\s*["\']([^"\']+)["\']', text, re.MULTILINE)
            if m:
                return m.group(1)
        except OSError:
            pass
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description="Semver bump suggestion")
    parser.add_argument("input_json", help="Compare result JSON with changes[]")
    parser.add_argument("--cwd", default=".")
    parser.add_argument("--current-version", default="")
    args = parser.parse_args()

    try:
        data = json.loads(Path(args.input_json).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(json.dumps({"error": str(exc)}))
        return 0

    cwd = Path(args.cwd).resolve()
    current = args.current_version or read_project_version(cwd)
    openapi_breaking = data.get("openapi", {}).get("summary", {}).get("breaking", 0)
    openapi_compatible = data.get("openapi", {}).get("summary", {}).get("compatible", 0)
    advice = suggest_bump(data.get("changes", []), openapi_breaking, openapi_compatible, current)
    print(json.dumps(advice, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
