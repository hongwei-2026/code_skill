#!/usr/bin/env python3
"""
Optional DeepSeek AI enrichment for migration explanations.
Falls back to plain_migration templates when no API key.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

from plain_migration import enrich_all

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_ROOT = SCRIPT_DIR.parent


def load_api_key() -> str | None:
    key = os.environ.get("DEEPSEEK_API_KEY", "").strip()
    return key or None


def ai_explain_change(change: dict, api_key: str) -> str:
    prompt = (
        "你是 API 文档助手。用一两句大白话告诉开发者如何迁移，不要术语堆砌。\n"
        f"变更类型: {change.get('change_type')}\n"
        f"符号: {change.get('symbol')}\n"
        f"旧签名: {change.get('old_signature')}\n"
        f"新签名: {change.get('new_signature')}\n"
        f"是否破坏性: {change.get('severity')}\n"
    )
    body = json.dumps({
        "model": "deepseek-chat",
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 200,
        "temperature": 0.3,
    }).encode("utf-8")
    req = urllib.request.Request(
        "https://api.deepseek.com/chat/completions",
        data=body,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return data["choices"][0]["message"]["content"].strip()
    except (urllib.error.URLError, KeyError, json.JSONDecodeError, TimeoutError):
        return change.get("plain_summary", change.get("migration_hint", ""))


def enrich_with_ai(changes: list[dict], use_ai: bool = True) -> list[dict]:
    base = enrich_all(changes)
    if not use_ai:
        return base
    key = load_api_key()
    if not key:
        return base
    out = []
    for c in base:
        if c.get("severity") == "breaking" or c.get("change_type") in ("modified", "renamed", "removed"):
            try:
                c = dict(c)
                c["ai_summary"] = ai_explain_change(c, key)
                c["plain_summary"] = c["ai_summary"]
            except Exception:
                pass
        out.append(c)
    return out


def main() -> int:
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("input_json")
    parser.add_argument("--output", "-o", required=True)
    parser.add_argument("--no-ai", action="store_true")
    args = parser.parse_args()

    data = json.loads(Path(args.input_json).read_text(encoding="utf-8"))
    data["changes"] = enrich_with_ai(data.get("changes", []), use_ai=not args.no_ai)
    Path(args.output).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(args.output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
