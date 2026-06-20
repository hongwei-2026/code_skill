#!/usr/bin/env python3
"""Render beginner HTML security repair guide."""

from __future__ import annotations

import html
import json
from datetime import datetime, timezone
from pathlib import Path

SEVERITY_COLORS = {
    "critical": "#dc2626",
    "high": "#ea580c",
    "medium": "#ca8a04",
    "low": "#2563eb",
}
SEVERITY_LABELS = {
    "critical": "严重",
    "high": "高危",
    "medium": "中危",
    "low": "低危",
}


def _snippet_block(snippet: str, line: int) -> str:
    return (
        f'<div class="code-block">'
        f'<div class="code-meta">L{line}</div>'
        f'<pre>{html.escape(snippet)}</pre></div>'
    )


def render_html(data: dict) -> str:
    findings = data.get("findings") or []
    stats = data.get("stats") or {}
    generated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    cards = []
    for idx, f in enumerate(findings, 1):
        sev = f.get("severity", "medium")
        color = SEVERITY_COLORS.get(sev, "#64748b")
        label = SEVERITY_LABELS.get(sev, sev)
        explain = f.get("explain") or f.get("fix_hint", "")
        cards.append(
            f"""
<section class="card" id="issue-{idx}" data-severity="{html.escape(sev)}">
  <header>
    <span class="badge" style="background:{color}">{html.escape(label)}</span>
    <span class="rule">{html.escape(f.get('label', ''))}</span>
    <span class="meta">{html.escape(f.get('cwe', ''))} · {html.escape(f.get('owasp', ''))}</span>
  </header>
  <p class="path">{html.escape(f.get('file', ''))}:{f.get('line', '?')}</p>
  {_snippet_block(f.get('snippet', ''), int(f.get('line') or 0))}
  <div class="explain"><strong>风险说明</strong><p>{html.escape(explain)}</p></div>
  <div class="fix"><strong>修复建议</strong><p>{html.escape(f.get('fix_hint', ''))}</p></div>
</section>"""
        )

    empty = '<p class="empty">未发现静态规则匹配的安全问题 ✅</p>' if not findings else ""
    cards_html = empty or "\n".join(cards)

    filters = "".join(
        f'<button class="filter" data-filter="{s}">{SEVERITY_LABELS.get(s, s)} ({stats.get("by_severity", {}).get(s, 0)})</button>'
        for s in ("critical", "high", "medium", "low")
    )

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>安全修复指南 · security-change-audit</title>
<style>
:root {{ font-family: system-ui, -apple-system, "Segoe UI", sans-serif; color: #0f172a; background: #f8fafc; }}
body {{ margin: 0; }}
.hero {{ background: linear-gradient(135deg, #1e293b, #0f766e); color: #fff; padding: 2rem; }}
.hero h1 {{ margin: 0 0 .5rem; font-size: 1.5rem; }}
.stats {{ display: flex; gap: 1rem; flex-wrap: wrap; margin-top: 1rem; }}
.stat {{ background: rgba(255,255,255,.12); padding: .5rem 1rem; border-radius: 8px; }}
.layout {{ display: grid; grid-template-columns: 220px 1fr; gap: 1rem; max-width: 1100px; margin: 0 auto; padding: 1rem; }}
@media (max-width: 768px) {{ .layout {{ grid-template-columns: 1fr; }} }}
.sidebar {{ position: sticky; top: 1rem; align-self: start; }}
.filter {{ display: block; width: 100%; margin: .25rem 0; padding: .5rem; border: 1px solid #cbd5e1; background: #fff; border-radius: 6px; cursor: pointer; text-align: left; }}
.filter.active {{ border-color: #0f766e; background: #ecfdf5; }}
.card {{ background: #fff; border: 1px solid #e2e8f0; border-radius: 12px; padding: 1rem; margin-bottom: 1rem; box-shadow: 0 1px 2px rgba(0,0,0,.04); }}
.card header {{ display: flex; flex-wrap: wrap; gap: .5rem; align-items: center; margin-bottom: .5rem; }}
.badge {{ color: #fff; padding: .15rem .5rem; border-radius: 999px; font-size: .75rem; font-weight: 600; }}
.rule {{ font-weight: 700; }}
.meta {{ color: #64748b; font-size: .85rem; }}
.path {{ font-family: ui-monospace, monospace; font-size: .85rem; color: #475569; }}
.code-block {{ background: #0f172a; color: #e2e8f0; border-radius: 8px; padding: .75rem; overflow-x: auto; }}
.code-meta {{ color: #94a3b8; font-size: .75rem; margin-bottom: .25rem; }}
pre {{ margin: 0; white-space: pre-wrap; word-break: break-all; }}
.explain, .fix {{ margin-top: .75rem; padding: .75rem; border-radius: 8px; }}
.explain {{ background: #fff7ed; }}
.fix {{ background: #ecfdf5; }}
.empty {{ text-align: center; padding: 3rem; color: #64748b; }}
footer {{ text-align: center; color: #94a3b8; padding: 2rem; font-size: .85rem; }}
</style>
</head>
<body>
<div class="hero">
  <h1>代码变更安全审计</h1>
  <p>静态规则扫描 · OWASP 对齐 · 修复优先级排序</p>
  <div class="stats">
    <div class="stat">扫描文件 {stats.get('files_scanned', 0)}</div>
    <div class="stat">发现问题 {stats.get('total_findings', 0)}</div>
  </div>
</div>
<div class="layout">
  <aside class="sidebar">
    <p><strong>按严重级别筛选</strong></p>
    <button class="filter active" data-filter="all">全部</button>
    {filters}
  </aside>
  <main>{cards_html}</main>
</div>
<footer>由 security-change-audit 生成 · {generated}</footer>
<script>
document.querySelectorAll('.filter').forEach(btn => {{
  btn.addEventListener('click', () => {{
    document.querySelectorAll('.filter').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    const f = btn.dataset.filter;
    document.querySelectorAll('.card').forEach(card => {{
      card.style.display = (f === 'all' || card.dataset.severity === f) ? '' : 'none';
    }});
  }});
}});
</script>
</body>
</html>"""


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--input", "-i", required=True)
    parser.add_argument("--output", "-o", required=True)
    args = parser.parse_args()
    data = json.loads(Path(args.input).read_text(encoding="utf-8"))
    Path(args.output).write_text(render_html(data), encoding="utf-8")


if __name__ == "__main__":
    main()
