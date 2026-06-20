#!/usr/bin/env python3
"""
Beginner HTML report renderer.

IMPORTANT: Every project / every file uses THIS single template.
Only the gap data (issues, code snippets, tests) changes — the UI is always identical.
"""

from __future__ import annotations

import argparse
import html
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

# Unified visual theme version — bump when CSS/layout changes
UI_THEME_VERSION = "yingdao-v6"
PAGE_SIZE = 8

SECURITY_TYPES = frozenset({
    "auth_weak_token", "auth_bypass", "authz_bypass", "sensitive_leak", "code_injection",
})
CONCURRENCY_TYPES = frozenset({
    "concurrency_race", "toctou", "lock_scope", "lock_free_ub", "channel_close_race", "pin_violation",
})
BUSINESS_TYPES = frozenset({
    "business_logic_flaw", "cache_stale", "retry_storm", "saga_consistency",
    "projection_drift", "memory_leak", "resource_leak", "task_cancel_leak",
})


def _gap_filter_cat(gtype: str) -> str:
    if gtype in SECURITY_TYPES:
        return "security"
    if gtype in CONCURRENCY_TYPES:
        return "concurrency"
    if gtype in BUSINESS_TYPES or gtype in SCENARIO_TYPES:
        return "business"
    return "other"

GAP_TYPE_LABELS: dict[str, str] = {
    "auth_weak_token": "认证漏洞",
    "auth_bypass": "权限绕过",
    "sensitive_leak": "信息泄露",
    "code_injection": "代码注入",
    "authz_bypass": "越权风险",
    "business_logic_flaw": "业务逻辑",
    "concurrency_race": "并发竞态",
    "toctou": "TOCTOU",
    "lock_scope": "锁/事务",
    "memory_leak": "内存泄漏",
    "resource_leak": "资源泄漏",
    "retry_storm": "重试风暴",
    "cache_stale": "缓存过期",
    "use_after_free": "悬挂引用",
    "lock_free_ub": "无锁 UB",
    "pin_violation": "Pin UB",
    "saga_consistency": "分布式一致",
    "projection_drift": "投影漂移",
    "state_residue": "跨调用残留",
    "metadata_drift": "元数据漂移",
    "sync_barrier_loss": "屏障丢失",
    "stale_carryover": "上下文残留",
    "idempotency_loss": "幂等丢失",
    "hook_deps": "Hooks 依赖",
    "async_error_swallow": "异步吞错",
    "async_rejection": "异步异常",
    "branch_coverage": "分支覆盖",
    "error_path": "异常路径",
    "boundary": "边界输入",
    "happy_path": "正常路径",
}

SCENARIO_TYPES = frozenset({
    "concurrency_race", "toctou", "use_after_free", "memory_leak",
    "async_error_swallow", "lock_scope", "resource_leak", "hook_deps",
    "lock_free_ub", "pin_violation", "saga_consistency", "task_cancel_leak",
    "channel_close_race", "auth_weak_token", "auth_bypass", "sensitive_leak",
    "code_injection", "authz_bypass", "business_logic_flaw", "cache_stale",
    "retry_storm", "projection_drift", "state_residue", "metadata_drift",
    "sync_barrier_loss", "stale_carryover", "idempotency_loss",
})


def _filter_html_gaps(gaps: list[dict]) -> list[dict]:
    try:
        from expert_utils import filter_expert_gaps
        gaps = filter_expert_gaps(gaps, compact=True)
    except ImportError:
        pass
    p0 = [g for g in gaps if g.get("priority") == "P0"]
    rest = [g for g in gaps if g.get("priority") != "P0"]
    return p0 + rest


def _render_snippet(snippet: str, highlight: int | None) -> str:
    if not snippet.strip():
        return '<div class="code-empty">（未能读取源码片段）</div>'
    lines = snippet.split("\n")
    out = []
    for i, line in enumerate(lines):
        cls = "code-line highlight" if highlight is not None and i == highlight else "code-line"
        if " | " in line:
            num, _, content = line.partition(" | ")
            out.append(
                f'<div class="{cls}"><span class="ln">{html.escape(num.strip())}</span>'
                f'{html.escape(content)}</div>'
            )
        else:
            out.append(f'<div class="{cls}">{html.escape(line)}</div>')
    return "\n".join(out)


def _render_tabs(gaps: list[dict]) -> str:
    items = []
    for idx, g in enumerate(gaps, 1):
        sym = g.get("symbol", "?")
        short = sym if len(sym) <= 14 else sym[:12] + "…"
        active = " active" if idx == 1 else ""
        items.append(
            f'<a class="tab-pill{active}" href="#issue-{idx}" data-tab="{idx}">'
            f'{idx}. {html.escape(short)}</a>'
        )
    return "\n".join(items)


def _render_feature_checks() -> str:
    checks = [
        "100% 定位到具体代码行",
        "不测的后果一目了然",
        "一键复制测试代码",
        "运行 PASSED 即修复完成",
    ]
    return "".join(
        f'<div class="check-item"><span class="check-icon">✓</span>{html.escape(c)}</div>'
        for c in checks
    )


def _gap_key(g: dict) -> tuple:
    return (g.get("file", ""), g.get("symbol", ""), g.get("gap_type", ""))


def render_beginner_html(data: dict) -> str:
    """Single unified HTML template for ALL code audits."""
    all_gaps = data.get("gaps_full") or data.get("gaps", [])
    stats = data.get("stats", {})
    gaps_focus = data.get("gaps_focus")
    weak_list = data.get("weak_coverage", [])

    focus_keys: set[tuple] = set()
    if gaps_focus:
        focus_keys = {_gap_key(g) for g in gaps_focus}
        display_gaps = list(all_gaps)
        default_tier = "focus"
    else:
        display_gaps = _filter_html_gaps(all_gaps)
        focus_keys = {_gap_key(g) for g in display_gaps}
        default_tier = "focus"

    # AI 提案置顶，且始终属于「建议优先」视图
    def _sort_key(g: dict) -> tuple:
        ai_rank = 0 if (g.get("ai_proposed") or g.get("needs_review") or g.get("static_miss")) else 1
        return (ai_rank, g.get("priority", "P1") != "P0", g.get("file", ""))

    display_gaps = sorted(display_gaps, key=_sort_key)
    ai_proposal_list = data.get("ai_proposals") or [
        g for g in display_gaps if g.get("ai_proposed") or g.get("needs_review")
    ]
    ai_n = stats.get("ai_proposal_count", len(ai_proposal_list))

    full_count = stats.get("gap_count_full", len(all_gaps))
    focus_count = stats.get("gap_count_focus", len(gaps_focus) if gaps_focus else len(display_gaps))

    ai_on = data.get("ai_enabled", False)
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    hidden = stats.get("hidden_noise", max(0, full_count - focus_count))
    weak_n = stats.get("weak_coverage_count", len(weak_list))
    has_view_toggle = bool(gaps_focus) and full_count > focus_count
    gaps = display_gaps
    total_pages = max(1, (len(gaps) + PAGE_SIZE - 1) // PAGE_SIZE)

    filter_bar = ""
    if gaps:
        view_toggle = ""
        if has_view_toggle:
            view_toggle = f"""
      <button type="button" class="filter-btn view-toggle active" data-view="focus">建议优先 ({focus_count})</button>
      <button type="button" class="filter-btn view-toggle" data-view="full">全量未覆盖 ({full_count})</button>"""
        filter_bar = f"""
    <div class="filter-bar">
      <span class="filter-label">视图</span>{view_toggle}
      <span class="filter-label">筛选</span>
      <button type="button" class="filter-btn cat-filter active" data-filter="all">全部类型</button>
      <button type="button" class="filter-btn cat-filter" data-filter="security">P0 安全</button>
      <button type="button" class="filter-btn cat-filter" data-filter="concurrency">并发</button>
      <button type="button" class="filter-btn cat-filter" data-filter="business">业务逻辑</button>
      <button type="button" class="filter-btn cat-filter" data-filter="ai">AI提案 ({ai_n})</button>
      <button type="button" class="filter-btn cat-filter" data-filter="other">边界/其他</button>
      <span class="filter-count" id="filterCount"></span>
    </div>
    <div class="pager-bar">
      <button type="button" class="pager-btn" id="prevPage" disabled>← 上一页</button>
      <span class="pager-info" id="pageInfo">第 1 / 1 页</span>
      <button type="button" class="pager-btn" id="nextPage">下一页 →</button>
    </div>"""

    cards = []
    for idx, g in enumerate(gaps, 1):
        headline = g.get("problem_headline") or g.get("title", "发现问题")
        scenario = g.get("failure_scenario") or g.get("what", "")
        snippet_html = _render_snippet(g.get("code_snippet", ""), g.get("highlight_line"))
        steps = g.get("action_steps") or []
        sample = g.get("sample_test_code") or ""
        verify = g.get("verify_command") or "pytest -v"
        loc = g.get("open_location") or g.get("file", "")
        gtype = g.get("gap_type", "")
        gtype_label = GAP_TYPE_LABELS.get(gtype, gtype.replace("_", " "))
        pri = g.get("priority", "P0")
        tone = "card-blue" if idx % 2 == 1 else "card-warm"
        fcat = "ai" if (g.get("ai_proposed") or g.get("needs_review") or g.get("static_miss")) else _gap_filter_cat(gtype)
        is_ai = fcat == "ai"
        tier = "focus" if (is_ai or _gap_key(g) in focus_keys) else "full-only"
        weak_badge = (
            '<span class="tag tag-weak" title="测试提到符号但缺强断言">弱覆盖</span>'
            if g.get("weak_coverage") else ""
        )
        conf = g.get("confidence", "medium")
        conf_badge = ""
        if conf == "high":
            conf_badge = '<span class="tag tag-conf-high" title="多信号/高价值规则">高置信</span>'
        elif conf == "low":
            conf_badge = '<span class="tag tag-conf-low" title="通用 structural 提示">低置信</span>'
        if g.get("false_coverage") or g.get("coverage_status") == "false_covered":
            conf_badge += '<span class="tag tag-false" title="行已覆盖但断言不足">假覆盖</span>'
        if g.get("aggregated"):
            conf_badge += '<span class="tag tag-agg" title="同文件多条已合并">已合并</span>'
        if g.get("ai_proposed") or g.get("needs_review"):
            conf_badge += '<span class="tag tag-ai" title="AI 提案，需人工确认">AI提案</span>'

        steps_html = "".join(
            f'<div class="flow-chip"><em>{i}</em>{html.escape(s)}</div>'
            for i, s in enumerate(steps, 1)
        )

        ai_block = ""
        if g.get("ai_summary"):
            ai_block = f"""
            <details class="ai-box">
              <summary>💡 还是不懂？点这里看 AI 用大白话解释</summary>
              <p>{html.escape(g['ai_summary'])}</p>
              {f'<p class="ai-tip">{html.escape(g["ai_fix_hint"])}</p>' if g.get('ai_fix_hint') else ''}
            </details>"""

        cards.append(f"""
        <article class="issue-block {tone} reveal hover-card" id="issue-{idx}" style="--i:{idx}" data-cat="{fcat}" data-gtype="{html.escape(gtype)}" data-tier="{tier}" data-ai="{"1" if is_ai else "0"}">
          <div class="issue-head">
            <div class="issue-meta">
              <span class="tag tag-type">{html.escape(gtype_label)}</span>
              <span class="tag tag-pri">{html.escape(pri)}</span>
              {conf_badge}
              {weak_badge}
            </div>
            <h3 class="issue-title">{html.escape(headline)}</h3>
            <p class="issue-path">{html.escape(str(loc))}</p>
          </div>

          <div class="split">
            <div class="mock-window">
              <div class="mock-bar">
                <span></span><span></span><span></span>
                <span class="mock-title">相关代码</span>
              </div>
              <pre class="code-view">{snippet_html}</pre>
            </div>
            <div class="risk-panel">
              <h4>不补测试会怎样</h4>
              <p>{html.escape(scenario)}</p>
            </div>
          </div>

          <div class="steps-row">
            <h4 class="steps-title">按这几步做</h4>
            <div class="flow-chips">{steps_html or '<div class="flow-chip"><em>1</em>复制下方测试代码并运行</div>'}</div>
          </div>

          <div class="action-row">
            <div class="action-box">
              <h4>复制测试代码</h4>
              <p class="sub">粘贴到 tests/ 目录，按需改 import</p>
              <button type="button" class="btn btn-dark" data-copy="code-{idx}">复制测试</button>
              <pre class="code-box" id="code-{idx}">{html.escape(sample)}</pre>
            </div>
            <div class="action-box action-box-light">
              <h4>运行验证</h4>
              <p class="sub">终端执行，看到 PASSED 即完成</p>
              <button type="button" class="btn btn-ghost" data-copy="cmd-{idx}">复制命令</button>
              <pre class="code-box code-box-light" id="cmd-{idx}">{html.escape(verify)}</pre>
            </div>
          </div>
          {ai_block}
        </article>""")

    hidden_note = ""
    if full_count > focus_count or weak_n or ai_n:
        hidden_note = (
            f'<div class="stats-banner reveal">'
            f'<span><strong>{full_count}</strong> 全量缺口</span>'
            f'<span><strong>{focus_count}</strong> 建议优先（与 Expert compact 同口径）</span>'
            f'<span><strong>{ai_n}</strong> AI 提案</span>'
            f'<span><strong>{weak_n}</strong> 弱覆盖警示</span>'
            f'<span><strong>{hidden}</strong> 已降噪</span>'
            f'</div>'
        )
    if hidden and not hidden_note:
        hidden_note = (
            f'<p class="more-note">全量 {full_count} 条 · 当前视图 {len(gaps)} 条 · '
            f'另有 {hidden} 条未进入重点视图</p>'
        )

    ai_banner = ""
    if ai_n:
        ai_banner = (
            '<section class="ai-banner reveal" id="ai-proposals">'
            f'<p><strong>AI 提案 {ai_n} 条</strong> — 静态规则未完全覆盖，已由 AI 生成 vitest/pytest 测试草稿，'
            '需人工确认后再合并进仓库。</p>'
            '<p class="ai-banner-hint">默认「建议优先」视图已包含这些卡片（置顶 + 紫色 <span class="tag tag-ai">AI提案</span> 标签）。'
            '也可点筛选栏 <strong>AI提案</strong> 单独查看。</p>'
            '</section>'
        )

    empty_block = ""
    if not gaps:
        empty_block = """
        <div class="empty-hero">
          <div class="empty-mark">✓</div>
          <h2>当前没有待修复项</h2>
          <p>测试覆盖良好，或未检出高优先级风险。</p>
        </div>"""

    tabs_html = _render_tabs(gaps) if gaps else ""
    first_anchor = "#issue-1" if gaps else "#intro"
    p0_count = sum(1 for g in gaps if g.get("priority") == "P0")
    scenario_count = sum(1 for g in gaps if g.get("gap_type") in SCENARIO_TYPES)

    marquee_tags = list(dict.fromkeys(
        GAP_TYPE_LABELS.get(g.get("gap_type", ""), g.get("gap_type", ""))
        for g in gaps if g.get("gap_type") in SCENARIO_TYPES
    ))[:8]
    if not marquee_tags:
        marquee_tags = ["测试缺口", "安全审计", "并发竞态", "业务逻辑", "分支覆盖"]
    marquee_html = "".join(f"<span>{html.escape(t)}</span>" for t in marquee_tags * 2)

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1"/>
  <meta name="ui-theme" content="{UI_THEME_VERSION}"/>
  <title>测试修复指南 — change-test-audit</title>
  <style>
    :root {{
      --white: #ffffff;
      --bg: #fafafa;
      --text: #111111;
      --text-2: #333333;
      --muted: #888888;
      --line: #eeeeee;
      --blue-soft: #eef6ff;
      --warm-soft: #fff8ee;
      --green: #35b36b;
      --green-soft: #e1faf1;
      --radius-lg: 24px;
      --radius-md: 16px;
      --shadow: 0 12px 48px rgba(0,0,0,.06);
      --font: "PingFang SC", "Microsoft YaHei", "Segoe UI", system-ui, sans-serif;
      --mono: "Cascadia Code", Consolas, monospace;
    }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    html {{ scroll-behavior: smooth; }}
    body {{
      font-family: var(--font);
      background: var(--white);
      color: var(--text);
      line-height: 1.65;
      -webkit-font-smoothing: antialiased;
      overflow-x: hidden;
    }}
    @media (prefers-reduced-motion: reduce) {{
      *, *::before, *::after {{
        animation-duration: 0.01ms !important;
        animation-iteration-count: 1 !important;
        transition-duration: 0.01ms !important;
      }}
    }}

    /* ── 顶部滚动进度条 ── */
    .scroll-progress {{
      position: fixed; top: 0; left: 0; height: 3px; width: 0;
      background: linear-gradient(90deg, #ff6b35, #ff4d8d, #a855f7, #3b82f6);
      z-index: 1000;
      transition: width .12s linear;
    }}

    /* ── 动效 keyframes ── */
    @keyframes gradient-flow {{
      0%, 100% {{ background-position: 0% 50%; }}
      50% {{ background-position: 100% 50%; }}
    }}
    @keyframes fade-up {{
      from {{ opacity: 0; transform: translateY(28px); }}
      to {{ opacity: 1; transform: translateY(0); }}
    }}
    @keyframes float-orb {{
      0%, 100% {{ transform: translate(0, 0) scale(1); }}
      33% {{ transform: translate(30px, -24px) scale(1.05); }}
      66% {{ transform: translate(-20px, 16px) scale(0.95); }}
    }}
    @keyframes marquee {{
      0% {{ transform: translateX(0); }}
      100% {{ transform: translateX(-50%); }}
    }}
    @keyframes pulse-line {{
      0%, 100% {{ background: rgba(255,200,50,.12); }}
      50% {{ background: rgba(255,200,50,.28); }}
    }}
    @keyframes ring-draw {{
      from {{ stroke-dashoffset: 320; }}
      to {{ stroke-dashoffset: 0; }}
    }}
    @keyframes shimmer {{
      0% {{ background-position: -200% center; }}
      100% {{ background-position: 200% center; }}
    }}
    @keyframes pop-in {{
      0% {{ transform: scale(0.6); opacity: 0; }}
      70% {{ transform: scale(1.08); }}
      100% {{ transform: scale(1); opacity: 1; }}
    }}

    .reveal {{
      opacity: 0;
      transform: translateY(36px);
      transition:
        opacity .85s cubic-bezier(.16, 1, .3, 1),
        transform .85s cubic-bezier(.16, 1, .3, 1);
      transition-delay: calc(var(--i, 0) * 70ms);
    }}
    .reveal.visible {{
      opacity: 1;
      transform: translateY(0);
    }}

    /* ── Hero ── */
    .hero {{
      position: relative;
      text-align: center;
      padding: 96px 24px 64px;
      background: var(--white);
      overflow: hidden;
    }}
    .hero-orb {{
      position: absolute;
      border-radius: 50%;
      filter: blur(90px);
      pointer-events: none;
      animation: float-orb 12s ease-in-out infinite;
    }}
    .orb-a {{ width: 420px; height: 420px; background: #dbeafe; top: -120px; left: -80px; opacity: .55; }}
    .orb-b {{ width: 360px; height: 360px; background: #fce7f3; top: -60px; right: -60px; opacity: .5; animation-delay: -4s; }}
    .orb-c {{ width: 280px; height: 280px; background: #dcfce7; bottom: -80px; left: 40%; opacity: .45; animation-delay: -8s; }}
    .hero-inner {{ position: relative; z-index: 1; max-width: 820px; margin: 0 auto; }}
    .hero-badge {{
      display: inline-block;
      font-size: 13px;
      color: var(--muted);
      margin-bottom: 24px;
      letter-spacing: .06em;
      animation: fade-up .7s cubic-bezier(.16,1,.3,1) both;
    }}
    .hero h1 {{
      font-size: clamp(32px, 5.5vw, 52px);
      font-weight: 800;
      line-height: 1.28;
      color: var(--text);
      margin-bottom: 20px;
      letter-spacing: -.02em;
      animation: fade-up .8s cubic-bezier(.16,1,.3,1) .1s both;
    }}
    .gradient {{
      background: linear-gradient(90deg, #ff6b35, #ff4d8d, #a855f7, #3b82f6, #ff6b35);
      background-size: 300% auto;
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
      background-clip: text;
      animation: gradient-flow 5s ease infinite;
    }}
    .hero-sub {{
      font-size: clamp(17px, 2.5vw, 21px);
      font-weight: 600;
      color: var(--text-2);
      max-width: 620px;
      margin: 0 auto 32px;
      animation: fade-up .8s cubic-bezier(.16,1,.3,1) .2s both;
    }}
    .hero-metrics {{
      display: flex;
      gap: 32px;
      justify-content: center;
      flex-wrap: wrap;
      margin-bottom: 36px;
      animation: fade-up .8s cubic-bezier(.16,1,.3,1) .3s both;
    }}
    .metric {{ text-align: center; }}
    .metric-num {{
      font-size: 36px;
      font-weight: 800;
      line-height: 1;
      background: linear-gradient(135deg, #111, #444);
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
      background-clip: text;
    }}
    .metric-num.accent {{
      background: linear-gradient(135deg, #ff6b35, #a855f7);
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
      background-clip: text;
    }}
    .metric-label {{ font-size: 13px; color: var(--muted); margin-top: 6px; }}
    .hero-btns {{
      display: flex;
      gap: 16px;
      justify-content: center;
      flex-wrap: wrap;
      animation: fade-up .8s cubic-bezier(.16,1,.3,1) .4s both;
    }}
    .btn {{
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 8px;
      padding: 15px 36px;
      border-radius: 999px;
      font-size: 15px;
      font-weight: 600;
      cursor: pointer;
      border: none;
      font-family: inherit;
      transition: transform .25s cubic-bezier(.16,1,.3,1), box-shadow .25s, background .25s;
      text-decoration: none;
      position: relative;
      overflow: hidden;
    }}
    .btn:hover {{ transform: translateY(-3px); }}
    .btn:active {{ transform: translateY(-1px) scale(.98); }}
    .btn-dark {{
      background: #111;
      color: #fff;
      box-shadow: 0 8px 28px rgba(0,0,0,.18);
    }}
    .btn-dark:hover {{ box-shadow: 0 14px 40px rgba(0,0,0,.22); }}
    .btn-dark::after {{
      content: "";
      position: absolute;
      inset: 0;
      background: linear-gradient(105deg, transparent 40%, rgba(255,255,255,.15) 50%, transparent 60%);
      background-size: 200% 100%;
      opacity: 0;
      transition: opacity .3s;
    }}
    .btn-dark:hover::after {{ opacity: 1; animation: shimmer 1.2s ease; }}
    .btn-ghost {{
      background: rgba(255,255,255,.85);
      color: var(--text);
      border: 1px solid #ddd;
      backdrop-filter: blur(8px);
    }}
    .btn-ghost:hover {{ background: #fff; box-shadow: 0 8px 24px rgba(0,0,0,.06); }}

    /* ── Logo 滚动条（影刀 logowall）── */
    .marquee-wrap {{
      overflow: hidden;
      padding: 28px 0;
      background: #fafafa;
      border-top: 1px solid var(--line);
      border-bottom: 1px solid var(--line);
      mask-image: linear-gradient(90deg, transparent, #000 8%, #000 92%, transparent);
    }}
    .marquee-track {{
      display: flex;
      width: max-content;
      animation: marquee 36s linear infinite;
    }}
    .marquee-track span {{
      flex-shrink: 0;
      margin: 0 28px;
      padding: 8px 20px;
      background: #fff;
      border-radius: 999px;
      font-size: 14px;
      font-weight: 500;
      color: #555;
      box-shadow: 0 2px 12px rgba(0,0,0,.04);
      border: 1px solid #eee;
    }}

    /* ── 功能介绍大卡片 ── */
    .section-wrap {{
      max-width: 1100px;
      margin: 0 auto;
      padding: 0 24px 80px;
    }}
    .intro-card {{
      background: var(--white);
      border-radius: var(--radius-lg);
      box-shadow: var(--shadow);
      padding: 48px 40px;
      margin-bottom: 48px;
      border: 1px solid var(--line);
      transition: box-shadow .4s, transform .4s cubic-bezier(.16,1,.3,1);
    }}
    .intro-card.visible:hover {{
      box-shadow: 0 20px 60px rgba(0,0,0,.08);
      transform: translateY(-2px);
    }}
    .intro-card h2 {{
      font-size: clamp(22px, 3vw, 32px);
      font-weight: 700;
      text-align: center;
      margin-bottom: 32px;
      line-height: 1.4;
    }}
    .hand {{
      position: relative;
      display: inline-block;
    }}
    .hand-ring {{
      position: absolute;
      left: 50%; top: 50%;
      width: calc(100% + 36px);
      height: calc(100% + 20px);
      transform: translate(-50%, -50%) rotate(-3deg);
      pointer-events: none;
    }}
    .hand-ring ellipse {{
      fill: none;
      stroke: #4f7cff;
      stroke-width: 2.5;
      stroke-dasharray: 320;
      stroke-dashoffset: 320;
      animation: ring-draw 1.4s cubic-bezier(.16,1,.3,1) .6s forwards;
    }}
    .intro-body {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 40px;
      align-items: center;
    }}
    @media (max-width: 768px) {{ .intro-body {{ grid-template-columns: 1fr; }} }}
    .intro-left .lead {{
      font-size: 18px;
      font-weight: 600;
      margin-bottom: 24px;
      color: var(--text-2);
    }}
    .check-item {{
      display: flex;
      align-items: center;
      gap: 12px;
      margin-bottom: 14px;
      font-size: 15px;
    }}
    .check-icon {{
      width: 22px; height: 22px;
      background: var(--green-soft);
      color: var(--green);
      border-radius: 50%;
      display: flex; align-items: center; justify-content: center;
      font-size: 12px; font-weight: 700;
      flex-shrink: 0;
      animation: pop-in .5s cubic-bezier(.16,1,.3,1) both;
    }}
    .check-item:nth-child(1) .check-icon {{ animation-delay: .5s; }}
    .check-item:nth-child(2) .check-icon {{ animation-delay: .62s; }}
    .check-item:nth-child(3) .check-icon {{ animation-delay: .74s; }}
    .check-item:nth-child(4) .check-icon {{ animation-delay: .86s; }}
    .intro-right {{
      background: var(--blue-soft);
      border-radius: var(--radius-md);
      padding: 32px;
      text-align: center;
    }}
    .intro-flow {{
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      justify-content: center;
    }}
    .intro-flow span {{
      background: var(--white);
      padding: 10px 18px;
      border-radius: 999px;
      font-size: 14px;
      font-weight: 500;
      box-shadow: 0 2px 12px rgba(0,0,0,.05);
      transition: transform .25s, box-shadow .25s;
    }}
    .intro-flow span:hover {{
      transform: translateY(-2px);
      box-shadow: 0 6px 20px rgba(0,0,0,.08);
    }}
    .intro-flow em {{ color: var(--muted); font-style: normal; margin: 0 4px; }}

    /* ── 横向 Tab 导航 ── */
    .tabs-sticky {{
      position: sticky;
      top: 0;
      z-index: 10;
      background: rgba(255,255,255,.78);
      backdrop-filter: blur(16px) saturate(1.4);
      -webkit-backdrop-filter: blur(16px) saturate(1.4);
      border-bottom: 1px solid rgba(0,0,0,.06);
      padding: 14px 0;
      margin-bottom: 32px;
    }}
    .tabs-scroll {{
      max-width: 1100px;
      margin: 0 auto;
      padding: 0 24px;
      display: flex;
      gap: 10px;
      overflow-x: auto;
      scrollbar-width: none;
    }}
    .tabs-scroll::-webkit-scrollbar {{ display: none; }}
    .tab-pill {{
      flex-shrink: 0;
      padding: 10px 20px;
      border-radius: 999px;
      background: #f3f3f3;
      color: var(--text-2);
      text-decoration: none;
      font-size: 14px;
      font-weight: 500;
      transition: all .3s cubic-bezier(.16,1,.3,1);
    }}
    .tab-pill:hover, .tab-pill.active {{
      background: #111;
      color: #fff;
      transform: scale(1.04);
      box-shadow: 0 6px 20px rgba(0,0,0,.12);
    }}

    .filter-bar, .pager-bar {{
      display: flex;
      align-items: center;
      gap: 10px;
      flex-wrap: wrap;
      margin-bottom: 16px;
      padding: 0 4px;
    }}
    .filter-label {{ font-size: 13px; color: var(--muted); font-weight: 600; margin-right: 4px; }}
    .filter-btn, .pager-btn {{
      padding: 8px 16px;
      border-radius: 999px;
      border: 1px solid #e5e5e5;
      background: #fff;
      font-size: 13px;
      font-weight: 500;
      cursor: pointer;
      font-family: inherit;
      transition: all .2s;
    }}
    .filter-btn:hover, .pager-btn:hover:not(:disabled) {{ border-color: #111; }}
    .filter-btn.active {{ background: #111; color: #fff; border-color: #111; }}
    .pager-btn:disabled {{ opacity: .4; cursor: not-allowed; }}
    .filter-count, .pager-info {{ font-size: 13px; color: var(--muted); margin-left: auto; }}
    .issue-block.is-hidden {{ display: none !important; }}

    .hover-card {{
      transition: transform .45s cubic-bezier(.16,1,.3,1), box-shadow .45s;
    }}
    .hover-card.visible:hover {{
      transform: translateY(-6px);
      box-shadow: 0 24px 64px rgba(0,0,0,.1);
    }}

    /* ── 问题卡片（影刀大圆角 + 柔和底色）── */
    .issue-block {{
      border-radius: var(--radius-lg);
      padding: 40px;
      margin-bottom: 32px;
      scroll-margin-top: 80px;
      border: 1px solid var(--line);
    }}
    .card-blue {{ background: var(--blue-soft); }}
    .card-warm {{ background: var(--warm-soft); }}
    .issue-meta {{ display: flex; gap: 8px; margin-bottom: 12px; flex-wrap: wrap; }}
    .tag {{
      font-size: 12px;
      font-weight: 600;
      padding: 4px 12px;
      border-radius: 999px;
    }}
    .tag-type {{ background: var(--white); color: #e11; }}
    .tag-pri {{ background: rgba(0,0,0,.06); color: var(--muted); }}
    .tag-weak {{ background: #fff3e0; color: #e65100; border: 1px solid #ffcc80; }}
    .tag-conf-high {{ background: #e8f5e9; color: #2e7d32; border: 1px solid #a5d6a7; }}
    .tag-conf-low {{ background: #f5f5f5; color: #757575; border: 1px solid #e0e0e0; }}
    .tag-agg {{ background: #e3f2fd; color: #1565c0; border: 1px solid #90caf9; }}
    .tag-false {{ background: #fce4ec; color: #c62828; border: 1px solid #f48fb1; }}
    .tag-ai {{ background: #f3e5f5; color: #6a1b9a; border: 1px solid #ce93d8; }}
    .ai-banner {{
      margin: 0 0 24px;
      padding: 20px 24px;
      border-radius: 16px;
      background: linear-gradient(135deg, #f3e5f5 0%, #ede7f6 100%);
      border: 1px solid #ce93d8;
    }}
    .ai-banner p {{ margin: 0 0 8px; font-size: 15px; line-height: 1.6; }}
    .ai-banner-hint {{ color: var(--muted); font-size: 14px !important; margin-bottom: 0 !important; }}
    .stats-banner {{
      display: flex; flex-wrap: wrap; gap: 20px 32px;
      padding: 20px 24px; margin-bottom: 24px;
      background: linear-gradient(135deg, #f0f7ff 0%, #fff 100%);
      border: 1px solid var(--line); border-radius: 16px;
      font-size: 14px; color: var(--muted);
    }}
    .stats-banner strong {{ color: var(--text); font-size: 20px; margin-right: 6px; }}
    .issue-title {{
      font-size: clamp(18px, 2.5vw, 24px);
      font-weight: 700;
      line-height: 1.45;
      margin-bottom: 8px;
    }}
    .issue-path {{
      font-size: 13px;
      color: var(--muted);
      font-family: var(--mono);
    }}

    .split {{
      display: grid;
      grid-template-columns: 1.1fr .9fr;
      gap: 24px;
      margin: 28px 0;
    }}
    @media (max-width: 768px) {{ .split {{ grid-template-columns: 1fr; }} }}

    .mock-window {{
      background: #1a1d26;
      border-radius: var(--radius-md);
      overflow: hidden;
      box-shadow: 0 24px 64px rgba(0,0,0,.18);
      transition: transform .45s cubic-bezier(.16,1,.3,1), box-shadow .45s;
    }}
    .hover-card.visible:hover .mock-window {{
      transform: scale(1.01);
      box-shadow: 0 32px 80px rgba(0,0,0,.22);
    }}
    .mock-bar {{
      display: flex;
      align-items: center;
      gap: 6px;
      padding: 12px 16px;
      background: #252830;
    }}
    .mock-bar span:nth-child(-n+3) {{
      width: 10px; height: 10px;
      border-radius: 50%;
      background: #444;
    }}
    .mock-bar span:nth-child(1) {{ background: #ff5f57; }}
    .mock-bar span:nth-child(2) {{ background: #febc2e; }}
    .mock-bar span:nth-child(3) {{ background: #28c840; }}
    .mock-title {{
      margin-left: auto;
      font-size: 12px;
      color: #888;
    }}
    .code-view {{
      padding: 16px;
      overflow-x: auto;
      font-family: var(--mono);
      font-size: 12.5px;
      line-height: 1.55;
      color: #e2e8f0;
      max-height: 320px;
    }}
    .code-line {{ white-space: pre; }}
    .code-line.highlight {{
      background: rgba(255,200,50,.12);
      border-left: 3px solid #ffc832;
      padding-left: 8px; margin-left: -8px;
      animation: pulse-line 2.4s ease-in-out infinite;
    }}
    .ln {{ color: #64748b; margin-right: 10px; user-select: none; }}
    .code-empty {{ color: #888; padding: 16px; }}

    .risk-panel {{
      background: var(--white);
      border-radius: var(--radius-md);
      padding: 28px;
      display: flex;
      flex-direction: column;
      justify-content: center;
    }}
    .risk-panel h4 {{
      font-size: 16px;
      font-weight: 700;
      color: #e11;
      margin-bottom: 12px;
    }}
    .risk-panel p {{ font-size: 15px; color: var(--text-2); }}

    .steps-row {{ margin: 28px 0; }}
    .steps-title {{
      font-size: 16px;
      font-weight: 700;
      margin-bottom: 14px;
    }}
    .flow-chips {{
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
    }}
    .flow-chip {{
      background: var(--white);
      padding: 12px 18px;
      border-radius: 12px;
      font-size: 14px;
      box-shadow: 0 2px 8px rgba(0,0,0,.04);
    }}
    .flow-chip em {{
      display: inline-flex;
      width: 22px; height: 22px;
      background: #111;
      color: #fff;
      border-radius: 50%;
      align-items: center;
      justify-content: center;
      font-style: normal;
      font-size: 12px;
      margin-right: 8px;
    }}

    .action-row {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 20px;
    }}
    @media (max-width: 768px) {{ .action-row {{ grid-template-columns: 1fr; }} }}
    .action-box {{
      background: var(--white);
      border-radius: var(--radius-md);
      padding: 24px;
    }}
    .action-box-light {{ background: rgba(255,255,255,.7); }}
    .action-box h4 {{
      font-size: 15px;
      font-weight: 700;
      margin-bottom: 4px;
    }}
    .action-box .sub {{
      font-size: 13px;
      color: var(--muted);
      margin-bottom: 14px;
    }}
    .action-box .btn {{ padding: 10px 24px; font-size: 14px; margin-bottom: 12px; }}
    .code-box {{
      background: #1a1d26;
      color: #e2e8f0;
      border-radius: 10px;
      padding: 14px;
      font-family: var(--mono);
      font-size: 12px;
      white-space: pre-wrap;
      overflow-x: auto;
      max-height: 200px;
    }}
    .code-box-light {{ background: #f5f5f5; color: #333; }}

    .ai-box {{
      margin-top: 24px;
      background: var(--white);
      border-radius: var(--radius-md);
      padding: 16px 20px;
    }}
    .ai-box summary {{
      cursor: pointer;
      font-size: 14px;
      color: var(--muted);
      list-style: none;
    }}
    .ai-box summary::-webkit-details-marker {{ display: none; }}
    .ai-box p {{ margin-top: 12px; font-size: 14px; }}
    .ai-tip {{ color: var(--green); font-weight: 600; }}

    .more-note {{
      text-align: center;
      color: var(--muted);
      font-size: 14px;
      margin-bottom: 24px;
    }}
    .empty-hero {{
      text-align: center;
      padding: 80px 24px;
    }}
    .empty-mark {{
      width: 72px; height: 72px;
      background: var(--green-soft);
      color: var(--green);
      border-radius: 50%;
      display: flex; align-items: center; justify-content: center;
      font-size: 32px;
      margin: 0 auto 20px;
    }}

    /* ── 底部 CTA（影刀 footer 风格）── */
    .cta-footer {{
      text-align: center;
      padding: 96px 24px;
      background: linear-gradient(180deg, #fafafa 0%, #fff 100%);
    }}
    .cta-footer h2 {{
      font-size: clamp(22px, 4vw, 36px);
      font-weight: 700;
      margin-bottom: 12px;
    }}
    .cta-footer p {{ color: var(--muted); margin-bottom: 28px; }}

    .page-footer {{
      text-align: center;
      padding: 24px;
      font-size: 12px;
      color: var(--muted);
      border-top: 1px solid var(--line);
    }}
  </style>
</head>
<body>
  <div class="scroll-progress" id="scrollProgress"></div>

  <header class="hero">
    <div class="hero-orb orb-a"></div>
    <div class="hero-orb orb-b"></div>
    <div class="hero-orb orb-c"></div>
    <div class="hero-inner">
      <div class="hero-badge">change-test-audit · 修复指南</div>
      <h1>代码智能诊断，<span class="gradient">帮你写好测试</span></h1>
      <p class="hero-sub">
        我们帮你找出代码里还没被测试保护的风险，让你不需要像机器一样重复排查
      </p>
      <div class="hero-metrics">
        <div class="metric">
          <div class="metric-num accent" data-count="{focus_count}">0</div>
          <div class="metric-label">建议优先</div>
        </div>
        <div class="metric">
          <div class="metric-num" data-count="{full_count}">0</div>
          <div class="metric-label">全量缺口</div>
        </div>
        <div class="metric">
          <div class="metric-num" data-count="{weak_n}">0</div>
          <div class="metric-label">弱覆盖警示</div>
        </div>
      </div>
      <div class="hero-btns">
        <a class="btn btn-dark" href="{first_anchor}">{'开始修复 ↓' if gaps else '查看介绍 ↓'}</a>
        <span class="btn btn-ghost">统一 UI · 任意项目</span>
      </div>
    </div>
  </header>

  <div class="marquee-wrap">
    <div class="marquee-track">{marquee_html}</div>
  </div>

  <div class="section-wrap">
    <section class="intro-card reveal" id="intro" style="--i:0">
      <h2>
        <span class="hand">简单易用
          <svg class="hand-ring" viewBox="0 0 200 60" preserveAspectRatio="none">
            <ellipse cx="100" cy="30" rx="96" ry="26"/>
          </svg>
        </span>，按步骤就能补测试
      </h2>
      <div class="intro-body">
        <div class="intro-left">
          <p class="lead">任何语言、任何项目，生成的报告都是同一套界面 — 只有问题内容会变。</p>
          {_render_feature_checks()}
        </div>
        <div class="intro-right">
          <div class="intro-flow">
            <span>① 看代码</span><em>→</em>
            <span>② 懂风险</span><em>→</em>
            <span>③ 复制测试</span><em>→</em>
            <span>④ 运行 PASSED</span>
          </div>
        </div>
      </div>
    </section>

    {f'<div class="tabs-sticky"><div class="tabs-scroll">{tabs_html}</div></div>' if gaps else ''}
    {filter_bar}
    {ai_banner}
    {hidden_note}
    {empty_block}
    {''.join(cards)}
  </div>

  <section class="cta-footer reveal" style="--i:0">
    <h2>找到缺口，<span class="gradient">补好测试</span></h2>
    <p>复制测试 → 运行 PASSED → 问题关闭。这就是修复指南。</p>
    <a class="btn btn-dark" href="{first_anchor}">回到第一个问题</a>
  </section>

  <footer class="page-footer">
    生成于 {now} · UI 主题 {UI_THEME_VERSION} · AI {'开启' if ai_on else '关闭'}
  </footer>

  <script>
    // 滚动进度条
    const bar = document.getElementById('scrollProgress');
    window.addEventListener('scroll', () => {{
      const h = document.documentElement;
      const pct = (h.scrollTop / Math.max(h.scrollHeight - h.clientHeight, 1)) * 100;
      bar.style.width = pct + '%';
    }}, {{ passive: true }});

    // 数字滚动动画
    function animateCount(el) {{
      const target = parseInt(el.dataset.count || '0', 10);
      if (!target) {{ el.textContent = '0'; return; }}
      const dur = 900;
      const t0 = performance.now();
      function tick(now) {{
        const p = Math.min((now - t0) / dur, 1);
        const ease = 1 - Math.pow(1 - p, 3);
        el.textContent = Math.round(target * ease);
        if (p < 1) requestAnimationFrame(tick);
      }}
      requestAnimationFrame(tick);
    }}
    document.querySelectorAll('[data-count]').forEach(animateCount);

    // 滚动入场
    const revealObs = new IntersectionObserver(entries => {{
      entries.forEach(en => {{
        if (en.isIntersecting) {{
          en.target.classList.add('visible');
          revealObs.unobserve(en.target);
        }}
      }});
    }}, {{ threshold: 0.06, rootMargin: '0px 0px -30px 0px' }});
    document.querySelectorAll('.reveal').forEach(el => revealObs.observe(el));

    // 复制按钮
    document.querySelectorAll('[data-copy]').forEach(btn => {{
      const id = btn.dataset.copy;
      const isCmd = id.startsWith('cmd');
      const label = isCmd ? '复制命令' : '复制测试';
      btn.addEventListener('click', () => {{
        const el = document.getElementById(id);
        if (!el) return;
        navigator.clipboard.writeText(el.innerText).then(() => {{
          btn.textContent = '已复制 ✓';
          btn.style.transform = 'scale(1.05)';
          setTimeout(() => {{ btn.textContent = label; btn.style.transform = ''; }}, 2000);
        }}).catch(() => {{
          const r = document.createRange();
          r.selectNode(el);
          window.getSelection()?.removeAllRanges();
          window.getSelection()?.addRange(r);
          document.execCommand('copy');
          btn.textContent = '已复制 ✓';
        }});
      }});
    }});

    // Tab 导航 + 滚动高亮
    document.querySelectorAll('.tab-pill').forEach(tab => {{
      tab.addEventListener('click', e => {{
        e.preventDefault();
        document.querySelectorAll('.tab-pill').forEach(t => t.classList.remove('active'));
        tab.classList.add('active');
        document.querySelector(tab.getAttribute('href'))?.scrollIntoView({{ behavior: 'smooth', block: 'start' }});
      }});
    }});
    const tabObs = new IntersectionObserver(entries => {{
      entries.forEach(en => {{
        if (en.isIntersecting) {{
          const id = en.target.id;
          document.querySelectorAll('.tab-pill').forEach(t => {{
            t.classList.toggle('active', t.getAttribute('href') === '#' + id);
          }});
        }}
      }});
    }}, {{ rootMargin: '-25% 0px -55% 0px' }});
    document.querySelectorAll('.issue-block').forEach(el => tabObs.observe(el));

    // 筛选 + 分页 + 视图切换
    const PAGE_SIZE = {PAGE_SIZE};
    let activeFilter = 'all';
    let viewTier = '{default_tier}';
    let currentPage = 1;
    const cards = Array.from(document.querySelectorAll('.issue-block'));
    const countEl = document.getElementById('filterCount');
    const pageInfo = document.getElementById('pageInfo');
    const prevBtn = document.getElementById('prevPage');
    const nextBtn = document.getElementById('nextPage');

    function tierVisible(c) {{
      if (viewTier === 'full') return true;
      return c.dataset.tier === 'focus';
    }}

    function filteredCards() {{
      return cards.filter(c => tierVisible(c) && (
        activeFilter === 'all' ||
        (activeFilter === 'ai' && c.dataset.ai === '1') ||
        (activeFilter !== 'ai' && c.dataset.cat === activeFilter)
      ));
    }}

    function applyView() {{
      const list = filteredCards();
      const pages = Math.max(1, Math.ceil(list.length / PAGE_SIZE));
      if (currentPage > pages) currentPage = pages;
      cards.forEach(c => c.classList.add('is-hidden'));
      const start = (currentPage - 1) * PAGE_SIZE;
      list.slice(start, start + PAGE_SIZE).forEach(c => c.classList.remove('is-hidden'));
      if (countEl) countEl.textContent = `显示 ${{Math.min(PAGE_SIZE, list.length - start)}} / ${{list.length}} 条`;
      if (pageInfo) pageInfo.textContent = `第 ${{currentPage}} / ${{pages}} 页`;
      if (prevBtn) prevBtn.disabled = currentPage <= 1;
      if (nextBtn) nextBtn.disabled = currentPage >= pages;
    }}

    document.querySelectorAll('.cat-filter').forEach(btn => {{
      btn.addEventListener('click', () => {{
        document.querySelectorAll('.cat-filter').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        activeFilter = btn.dataset.filter;
        currentPage = 1;
        applyView();
      }});
    }});
    document.querySelectorAll('.view-toggle').forEach(btn => {{
      btn.addEventListener('click', () => {{
        document.querySelectorAll('.view-toggle').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        viewTier = btn.dataset.view;
        currentPage = 1;
        applyView();
      }});
    }});
    if (prevBtn) prevBtn.addEventListener('click', () => {{ currentPage--; applyView(); }});
    if (nextBtn) nextBtn.addEventListener('click', () => {{ currentPage++; applyView(); }});
    if (cards.length) applyView();
  </script>
</body>
</html>"""


def render_expert_md(data: dict) -> str:
    gaps = data.get("gaps", [])
    lens = data.get("lens", "senior")
    try:
        from expert_utils import format_expert_line, filter_expert_gaps
        gaps = filter_expert_gaps(gaps, compact=lens != "enterprise")
    except ImportError:
        format_expert_line = None  # type: ignore

    lines = [
        "# 测试缺口 — 专家视图",
        "",
        f"- 待办: **{len(gaps)}** 项 | 视角: `{lens}`",
        f"- AI: {'启用' if data.get('ai_enabled') else '模板/离线'}",
        "",
    ]

    if lens == "enterprise":
        by_file: dict[str, list] = defaultdict(list)
        for g in gaps:
            by_file[g.get("file", "?")].append(g)
        lines.append("## 按模块分组（企业视图）")
        lines.append("")
        for fp, items in sorted(by_file.items()):
            lines.append(f"### `{fp}` ({len(items)} 项)")
            lines.append("")
            lines.append("| 行 | 符号 | 缺口 | 优先级 | 说明 |")
            lines.append("|---:|------|------|:------:|------|")
            for g in sorted(items, key=lambda x: (x.get("line") or 0)):
                reason = (g.get("reason") or g.get("why", ""))[:40]
                lines.append(
                    f"| {g.get('line','?')} | `{g.get('symbol')}` | {g.get('gap_type')} "
                    f"| {g.get('priority')} | {reason} |"
                )
            lines.append("")

    lines.extend([
        "## 定位清单（file:line | symbol | type | action）",
        "",
        "```",
    ])
    for g in gaps:
        if format_expert_line:
            lines.append(format_expert_line(g))
        else:
            lines.append(g.get("expert_line", ""))
    lines.append("```")
    lines.append("")
    if gaps:
        lines.append("## 一键复制测试名")
        for g in gaps:
            lines.append(f"- `{g.get('test_name_hint','')}`")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Render diagnosis report")
    parser.add_argument("--input", required=True, help="ai_diagnose JSON output")
    parser.add_argument("--profile", choices=("beginner", "expert"), default="beginner")
    parser.add_argument("--output", help="Output file (default: stdout)")
    args = parser.parse_args()

    data = json.loads(Path(args.input).read_text(encoding="utf-8"))
    if args.profile == "beginner":
        content = render_beginner_html(data)
    else:
        content = render_expert_md(data)

    if args.output:
        Path(args.output).write_text(content, encoding="utf-8")
        print(f"Wrote {args.output}")
    else:
        print(content)


if __name__ == "__main__":
    main()
