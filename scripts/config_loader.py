"""Shared config loader for DeepSeek / AI features (environment variables only)."""

from __future__ import annotations

import os


def load_deepseek_config() -> dict[str, str | bool]:
    return {
        "api_key": os.environ.get("DEEPSEEK_API_KEY", ""),
        "model": os.environ.get("DEEPSEEK_MODEL", "deepseek-v4-pro"),
        "base_url": os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
        "thinking": os.environ.get("DEEPSEEK_THINKING", "true").lower() in ("1", "true", "yes"),
    }
