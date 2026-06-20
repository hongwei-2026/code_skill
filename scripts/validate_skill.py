#!/usr/bin/env python3
"""
Validate change-test-audit SKILL.md for SkillHub / Agent skill conventions.

UTF-8 and Astron metadata fields. See references/attribution.md.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    yaml = None  # type: ignore


ALLOWED_TOP_LEVEL = frozenset({
    "name", "description", "version", "license", "allowed-tools", "metadata", "compatibility",
})


def _allowed_frontmatter_keys(keys: set[str]) -> set[str]:
    return {k for k in keys if k in ALLOWED_TOP_LEVEL or k.startswith("x-astron-")}


def validate_skill(skill_path: Path) -> tuple[bool, str]:
    skill_md = skill_path / "SKILL.md"
    if not skill_md.is_file():
        return False, "SKILL.md not found"

    content = skill_md.read_text(encoding="utf-8")
    if not content.startswith("---"):
        return False, "No YAML frontmatter found"

    match = re.match(r"^---\n(.*?)\n---", content, re.DOTALL)
    if not match:
        return False, "Invalid frontmatter format"

    if yaml is None:
        return False, "PyYAML required: pip install pyyaml"

    try:
        frontmatter = yaml.safe_load(match.group(1))
    except yaml.YAMLError as exc:
        return False, f"Invalid YAML in frontmatter: {exc}"

    if not isinstance(frontmatter, dict):
        return False, "Frontmatter must be a YAML dictionary"

    unexpected = set(frontmatter.keys()) - _allowed_frontmatter_keys(set(frontmatter.keys()))
    if unexpected:
        return False, f"Unexpected frontmatter keys: {', '.join(sorted(unexpected))}"

    name = str(frontmatter.get("name", "")).strip()
    if not name:
        return False, "Missing 'name' in frontmatter"
    if not re.match(r"^[a-z0-9-]+$", name):
        return False, f"Name '{name}' must be kebab-case"
    if len(name) > 64:
        return False, f"Name too long ({len(name)} chars, max 64)"

    description = str(frontmatter.get("description", "")).strip()
    if not description:
        return False, "Missing 'description' in frontmatter"
    if "<" in description or ">" in description:
        return False, "Description cannot contain angle brackets"
    if len(description) > 1024:
        return False, f"Description too long ({len(description)} chars, max 1024)"

    metadata = frontmatter.get("metadata") or {}
    if metadata and not isinstance(metadata, dict):
        return False, "metadata must be a mapping"

    readme = skill_path / "README.md"
    if not readme.is_file():
        return False, "README.md missing (required for competition docs)"

    scripts = skill_path / "scripts" / "self_test.py"
    if not scripts.is_file():
        return False, "scripts/self_test.py missing"

    return True, "Skill structure valid (SKILL.md + README + self_test)"


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: python scripts/validate_skill.py <skill_directory>")
        return 1
    ok, msg = validate_skill(Path(sys.argv[1]))
    print(msg)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
