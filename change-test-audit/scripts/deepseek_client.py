"""DeepSeek chat completions via stdlib HTTP (no third-party SDK)."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any


def chat_completion(
    cfg: dict[str, str],
    messages: list[dict[str, str]],
    *,
    stream: bool = False,
    reasoning_effort: str | None = None,
    extra_body: dict[str, Any] | None = None,
) -> str:
    """Call DeepSeek ``/chat/completions`` and return assistant message text."""
    base = (cfg.get("base_url") or "https://api.deepseek.com").rstrip("/")
    url = f"{base}/chat/completions"

    body: dict[str, Any] = {
        "model": cfg["model"],
        "messages": messages,
        "stream": stream,
    }
    if reasoning_effort:
        body["reasoning_effort"] = reasoning_effort
    if extra_body:
        body.update(extra_body)

    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {cfg['api_key']}",
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"DeepSeek API HTTP {exc.code}: {detail[:300]}") from exc

    choices = payload.get("choices") or []
    if not choices:
        return ""
    message = choices[0].get("message") or {}
    return (message.get("content") or "").strip()
