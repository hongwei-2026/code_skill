"""Load optional rule-family extensions from config/rule-families.json + .yaml."""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_JSON = ROOT / "config" / "rule-families.json"
DEFAULT_YAML = ROOT / "config" / "rule-families.yaml"


def _parse_simple_yaml(text: str) -> dict:
    """Minimal YAML subset: top-level keys with `- item` lists. No PyYAML required."""
    out: dict[str, list[str]] = {}
    current: str | None = None
    for raw in text.splitlines():
        line = raw.rstrip()
        if not line or line.lstrip().startswith("#"):
            continue
        if not line.startswith(" ") and line.endswith(":"):
            current = line[:-1].strip()
            out[current] = []
            continue
        m = re.match(r"^\s*-\s+(.+)$", line)
        if m and current:
            out[current].append(m.group(1).strip().strip('"').strip("'"))
    return out


def _merge_lists(*parts: list[str]) -> list[str]:
    seen: dict[str, None] = {}
    for p in parts:
        for x in p:
            if x:
                seen[x] = None
    return list(seen.keys())


@lru_cache(maxsize=1)
def load_rule_families(config_path: str | None = None) -> dict:
    json_path = Path(config_path) if config_path else DEFAULT_JSON
    data: dict = {"residue_token_extra": [], "db_echo_fields": [], "db_queue_fields": []}
    if json_path.is_file():
        raw = json.loads(json_path.read_text(encoding="utf-8"))
        for k in data:
            data[k] = list(raw.get(k) or [])
    if DEFAULT_YAML.is_file():
        y = _parse_simple_yaml(DEFAULT_YAML.read_text(encoding="utf-8"))
        data["residue_token_extra"] = _merge_lists(data["residue_token_extra"], y.get("residue_token_extra", []))
        data["db_echo_fields"] = _merge_lists(data["db_echo_fields"], y.get("db_echo_fields", []))
        data["db_queue_fields"] = _merge_lists(data["db_queue_fields"], y.get("db_queue_fields", []))
    return data


def extend_residue_token(base_token: str, extras: list[str]) -> str:
    if not extras:
        return base_token
    alt = "|".join(re.escape(x) for x in extras)
    return base_token.replace(")", f"|{alt})")
