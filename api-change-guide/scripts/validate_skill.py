#!/usr/bin/env python3
"""Validate api-change-guide SKILL.md for SkillHub / Agent skill conventions."""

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

    unexpected = set(frontmatter.keys()) - ALLOWED_TOP_LEVEL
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

    if not (skill_path / "README.md").is_file():
        return False, "README.md missing"

    if not (skill_path / "scripts" / "self_test.py").is_file():
        return False, "scripts/self_test.py missing"

    type_errors = validate_frontmatter_types(frontmatter)
    if type_errors:
        return False, type_errors[0]

    return True, "Skill structure valid (SKILL.md + README + self_test)"


def validate_frontmatter_types(frontmatter: dict) -> list[str]:
    errors: list[str] = []
    allowed_tools = frontmatter.get("allowed-tools")
    if allowed_tools is not None and not isinstance(allowed_tools, (str, list)):
        errors.append(f"'allowed-tools' must be string or list, got {type(allowed_tools).__name__}")
    elif isinstance(allowed_tools, list) and not all(isinstance(x, str) for x in allowed_tools):
        errors.append("'allowed-tools' list must contain only strings")

    metadata = frontmatter.get("metadata")
    if metadata is not None and not isinstance(metadata, dict):
        errors.append(f"'metadata' must be a mapping, got {type(metadata).__name__}")

    compatibility = frontmatter.get("compatibility")
    if compatibility is not None and not isinstance(compatibility, str):
        errors.append(f"'compatibility' must be a string, got {type(compatibility).__name__}")

    return errors


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: python scripts/validate_skill.py <skill_directory>")
        return 1
    ok, msg = validate_skill(Path(sys.argv[1]))
    print(msg)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
