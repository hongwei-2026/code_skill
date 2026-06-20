#!/usr/bin/env python3
"""Plain-language migration hints (offline fallback, no AI required)."""

from __future__ import annotations

TEMPLATES = {
    "removed": "「{symbol}」已被删除。请在调用方代码中搜索该名称，改用文档中推荐的新 API，或联系维护者确认替代方案。",
    "added": "新增了「{symbol}」。现有代码不用改；若要用新功能，按签名 {signature} 接入即可。",
    "modified": "「{symbol}」的接口变了（{old_sig} → {new_sig}）。请逐处检查调用参数和返回值处理。",
    "renamed": "「{symbol}」已重命名。全局搜索旧名并替换为新名，注意 import 路径是否也要改。",
    "http_route": "HTTP 路由变更会影响前端/移动端/第三方集成。请同步更新 API 文档和客户端请求 URL。",
    "breaking": "这是破坏性变更（Breaking Change）。发版前务必写迁移说明，并考虑 bump 主版本号。",
}


def enrich_change(change: dict) -> dict:
    """Add plain_summary if missing."""
    if change.get("plain_summary"):
        return change

    ctype = change.get("change_type", "")
    symbol = change.get("symbol", "")
    kind = change.get("kind", "")
    old_sig = change.get("old_signature", "")
    new_sig = change.get("new_signature", "")
    hint = change.get("migration_hint", "")

    base = TEMPLATES.get(ctype, "接口有变动，请核对调用方。").format(
        symbol=symbol,
        signature=new_sig or old_sig,
        old_sig=old_sig,
        new_sig=new_sig,
    )
    if kind == "http_route":
        base += " " + TEMPLATES["http_route"]
    if change.get("severity") == "breaking":
        base += " " + TEMPLATES["breaking"]

    out = dict(change)
    out["plain_summary"] = hint or base
    return out


def enrich_all(changes: list[dict]) -> list[dict]:
    return [enrich_change(c) for c in changes]
