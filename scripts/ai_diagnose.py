#!/usr/bin/env python3
"""Enrich test gaps with plain-language or DeepSeek AI explanations."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from code_context import enrich_gap_actionable
from config_loader import load_deepseek_config
from path_utils import format_location, shorten_path
from plain_language import explain_gap_expert, explain_gap_plain


@dataclass
class DiagnosedGap:
    file: str
    symbol: str
    gap_type: str
    priority: str
    line: int | None
    language: str
    title: str
    what: str
    why: str
    where: str
    action: str
    test_name_hint: str
    expert_line: str
    reason: str = ""
    ai_summary: str | None = None
    ai_fix_hint: str | None = None
    ai_source: str = "template"
    problem_headline: str = ""
    failure_scenario: str = ""
    code_snippet: str = ""
    highlight_line: int | None = None
    action_steps: list[str] | None = None
    sample_test_code: str = ""
    verify_command: str = ""
    open_location: str = ""


def lookup_symbol_meta(analysis: dict, file_path: str, symbol: str) -> tuple[int | None, str]:
    for f in analysis.get("files", []):
        fp = f.get("path", "")
        if fp == file_path or Path(fp).name == Path(file_path).name:
            for s in f.get("symbols", []):
                if s.get("name") == symbol:
                    return s.get("line"), f.get("language", "")
    return None, ""


def gaps_from_analysis(analysis: dict) -> list[dict]:
    out: list[dict] = []
    for f in analysis.get("files", []):
        for h in f.get("gap_hints", []):
            out.append({
                "file": f.get("path", ""),
                "symbol": h.get("symbol", ""),
                "gap_type": h.get("gap_type", ""),
                "priority": h.get("priority", "P0"),
            })
    return out


LENS_PROMPTS = {
    "newcomer": "面向完全零基础新手：用生活比喻，禁止英文术语，每句不超过35字。",
    "senior": "面向资深工程师：第一句给 file:line 定位，第二句给具体断言方式，不要废话。",
    "enterprise": "面向企业团队：强调风险等级、回归影响、是否阻塞发布。",
    "security": "面向安全审计：强调输入校验、越权、敏感数据泄露风险。",
}


def call_deepseek_batch(
    gaps: list[DiagnosedGap], cfg: dict[str, str], lens: str = "newcomer",
) -> list[DiagnosedGap]:
    if not cfg.get("api_key"):
        return gaps

    from deepseek_client import chat_completion
    brief = "\n".join(
        f"- {format_location(g.file, g.line)} {g.symbol} 缺 {g.gap_type}"
        for g in gaps[:15]
    )
    lens_hint = LENS_PROMPTS.get(lens, LENS_PROMPTS["newcomer"])
    prompt = (
        f"你是代码测试教练。{lens_hint}\n"
        "用户是看不懂代码的新手。对每个缺口：\n"
        "1) summary：用一句「如果不测，实际会发生什么」描述风险（要具体，如传入负数）\n"
        "2) fix_hint：一句话说怎么测\n"
        "返回 JSON 数组：[{\"symbol\",\"gap_type\",\"summary\",\"fix_hint\"}]\n\n"
        + brief
    )

    kwargs: dict = {}
    if cfg.get("thinking") and "pro" in cfg["model"]:
        kwargs["reasoning_effort"] = "high"
        kwargs["extra_body"] = {"thinking": {"type": "enabled"}}

    try:
        text = chat_completion(
            cfg,
            [
                {"role": "system", "content": "面向测试新手，避免术语。"},
                {"role": "user", "content": prompt},
            ],
            **kwargs,
        )
        if text.startswith("```"):
            text = text.split("\n", 1)[-1].rsplit("```", 1)[0]
        items = json.loads(text)
        lookup = {(i.get("symbol"), i.get("gap_type")): i for i in items}
        for g in gaps:
            item = lookup.get((g.symbol, g.gap_type), {})
            if item.get("summary"):
                g.ai_summary = item["summary"]
                g.ai_fix_hint = item.get("fix_hint", "")
                g.ai_source = "deepseek"
    except Exception:
        pass
    return gaps


def diagnose_gaps(
    analysis: dict,
    gaps_raw: list[dict],
    *,
    use_ai: bool,
    lens: str = "newcomer",
    path_base: Path | None = None,
) -> list[DiagnosedGap]:
    base = path_base or Path.cwd()
    result: list[DiagnosedGap] = []
    for g in gaps_raw:
        file_path = g.get("file", "")
        symbol = g.get("symbol", "")
        gap_type = g.get("gap_type", "")
        priority = g.get("priority", "P0")
        line = g.get("line")
        language = g.get("language", "")
        reason = g.get("reason", "")
        if line is None:
            line, language = lookup_symbol_meta(analysis, file_path, symbol)
        if not reason:
            for f in analysis.get("files", []):
                fp = f.get("path", "")
                if fp == file_path or Path(fp).name == Path(file_path).name:
                    for h in f.get("gap_hints", []):
                        if h.get("symbol") == symbol and h.get("gap_type") == gap_type:
                            reason = h.get("reason", "")
                            break

        short_file = shorten_path(file_path, base)
        card = explain_gap_plain(
            file=short_file, symbol=symbol, gap_type=gap_type,
            priority=priority, line=line, language=language,
        )
        expert = explain_gap_expert(
            file=short_file, symbol=symbol, gap_type=gap_type,
            priority=priority, line=line, reason=reason,
        )
        actionable = enrich_gap_actionable(
            file=file_path, symbol=symbol, gap_type=gap_type, line=line,
            language=language, test_name_hint=card.test_name_hint, path_base=base,
        )
        result.append(DiagnosedGap(
            file=short_file, symbol=symbol, gap_type=gap_type, priority=priority,
            line=line, language=language,
            title=card.title, what=card.what, why=card.why,
            where=card.where, action=card.action,
            test_name_hint=card.test_name_hint,
            expert_line=expert,
            reason=reason,
            problem_headline=actionable["problem_headline"],
            failure_scenario=actionable["failure_scenario"],
            code_snippet=actionable["code_snippet"],
            highlight_line=actionable["highlight_line"],
            action_steps=actionable["action_steps"],
            sample_test_code=actionable["sample_test_code"],
            verify_command=actionable["verify_command"],
            open_location=actionable["open_location"],
        ))

    if use_ai and result:
        cfg = load_deepseek_config()
        if cfg.get("api_key"):
            result = call_deepseek_batch(result, cfg, lens=lens)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="AI/template diagnosis for test gaps")
    parser.add_argument("--analysis", required=True, help="analyze_diff JSON path")
    parser.add_argument("--gaps", help="Remaining gaps JSON array (default: all gap_hints)")
    parser.add_argument("--no-ai", action="store_true")
    parser.add_argument("--lens", choices=tuple(LENS_PROMPTS.keys()), default="newcomer")
    parser.add_argument("--path-base", default=".", help="Base dir for relative paths in report")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    analysis = json.loads(Path(args.analysis).read_text(encoding="utf-8"))
    if args.gaps:
        gaps_raw = json.loads(Path(args.gaps).read_text(encoding="utf-8"))
    else:
        gaps_raw = gaps_from_analysis(analysis)

    diagnosed = diagnose_gaps(
        analysis, gaps_raw, use_ai=not args.no_ai,
        lens=args.lens, path_base=Path(args.path_base).resolve(),
    )

    out = {
        "gap_count": len(diagnosed),
        "ai_enabled": not args.no_ai and bool(load_deepseek_config().get("api_key")),
        "lens": args.lens,
        "gaps": [asdict(g) for g in diagnosed],
    }
    text = json.dumps(out, indent=2, ensure_ascii=False)
    try:
        sys.stdout.write(text + "\n")
    except UnicodeEncodeError:
        sys.stdout.buffer.write((text + "\n").encode("utf-8", errors="replace"))


if __name__ == "__main__":
    main()
