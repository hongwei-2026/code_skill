"""AI rule proposals + test drafts (human review required)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from scenario_rules import SCENARIO_GAP_TYPES


def _snippet(content: str, line: int | None, *, radius: int = 8) -> str:
    if not content or not line:
        return content[:400]
    lines = content.splitlines()
    i = max(0, line - 1)
    start = max(0, i - radius)
    end = min(len(lines), i + radius)
    return "\n".join(lines[start:end])


def _template_proposal(gap: dict, snippet: str) -> dict:
    sym = gap.get("symbol", "?")
    gtype = gap.get("gap_type", "boundary")
    return {
        "file": gap.get("file", ""),
        "symbol": sym,
        "gap_type": gtype,
        "proposed_gap_type": gtype,
        "summary": gap.get("reason") or f"{sym} 可能存在未测的 {gtype} 风险",
        "test_draft": (
            f"def test_{sym}_no_cross_call_residue():\n"
            f"    # TODO: 连续两次调用，断言 echo/relay 不串\n"
            f"    assert True  # 替换为真实断言\n"
        ),
        "needs_review": True,
        "ai_source": "template",
    }


def call_ai_proposals(
    gaps: list[dict],
    analysis: dict,
    cfg: dict[str, str],
    *,
    lens: str,
    file_contents: dict[str, str] | None = None,
) -> list[dict]:
    if not cfg.get("api_key"):
        return []

    from deepseek_client import chat_completion
    brief_items = []
    for g in gaps[:8]:
        path = g.get("file", "")
        content = (file_contents or {}).get(path, "")
        line = g.get("line")
        brief_items.append({
            "file": path,
            "symbol": g.get("symbol"),
            "gap_type": g.get("gap_type"),
            "reason": g.get("reason", ""),
            "snippet": _snippet(content, line)[:600],
        })

    allowed = sorted(SCENARIO_GAP_TYPES | {"boundary", "error_path"})
    prompt = (
        "你是测试缺口顾问。静态规则未能完全覆盖以下风险。\n"
        f"视角: {lens}\n"
        "对每个条目返回 JSON 数组元素：\n"
        '{"file","symbol","proposed_gap_type","summary","test_draft","confidence"}\n'
        f"proposed_gap_type 必须是以下之一: {allowed}\n"
        "test_draft 为可粘贴的 pytest/vitest 草稿，含 TODO 注释。\n"
        "不要编造不存在的 API。\n\n"
        + json.dumps(brief_items, ensure_ascii=False, indent=2)
    )

    try:
        text = chat_completion(
            cfg,
            [
                {"role": "system", "content": "只返回 JSON 数组，不要 markdown。"},
                {"role": "user", "content": prompt},
            ],
        )
        if not text:
            text = "[]"
        if text.startswith("```"):
            text = text.split("\n", 1)[-1].rsplit("```", 1)[0]
        items = json.loads(text)
        out: list[dict] = []
        for item in items:
            gtype = item.get("proposed_gap_type", "boundary")
            if gtype not in allowed:
                gtype = "boundary"
            out.append({
                "file": item.get("file", ""),
                "symbol": item.get("symbol", "?"),
                "gap_type": gtype,
                "proposed_gap_type": gtype,
                "summary": item.get("summary", ""),
                "test_draft": item.get("test_draft", ""),
                "confidence": item.get("confidence", "medium"),
                "needs_review": True,
                "ai_source": "deepseek",
            })
        return out
    except Exception:
        return []


def enrich_with_ai_proposals(
    gaps: list[dict],
    analysis: dict,
    *,
    lens: str = "senior",
    file_contents: dict[str, str] | None = None,
) -> tuple[list[dict], list[dict]]:
    from config_loader import load_deepseek_config

    cfg = load_deepseek_config()
    proposals = call_ai_proposals(gaps, analysis, cfg, lens=lens, file_contents=file_contents)

    if not proposals:
        proposals = []
        for g in gaps:
            path = g.get("file", "")
            content = (file_contents or {}).get(path, "")
            proposals.append(_template_proposal(g, _snippet(content, g.get("line"))))

    prop_index = {
        (p.get("file"), p.get("symbol"), p.get("proposed_gap_type")): p
        for p in proposals
    }
    enriched: list[dict] = []
    for g in gaps:
        row = dict(g)
        key = (g.get("file"), g.get("symbol"), g.get("gap_type"))
        alt = (g.get("file"), g.get("symbol"), g.get("gap_type"))
        p = prop_index.get(key) or prop_index.get(alt)
        if p:
            row["ai_proposed"] = True
            row["needs_review"] = True
            row["ai_summary"] = p.get("summary") or row.get("reason", "")
            row["sample_test_code"] = p.get("test_draft", "")
            row["ai_source"] = p.get("ai_source", "template")
            fname = Path(row.get("file", "")).name
            row["problem_headline"] = f"AI提案 · {fname} · {row.get('gap_type', '?')}"
            row["failure_scenario"] = row["ai_summary"]
            row["title"] = row["problem_headline"]
            row["what"] = row["ai_summary"]
            if p.get("proposed_gap_type") and g.get("static_miss"):
                row["gap_type"] = p["proposed_gap_type"]
        enriched.append(row)
    return enriched, proposals
