#!/usr/bin/env python3
"""
Render API change report as HTML (beginner) or Markdown (expert).
"""

from __future__ import annotations

import argparse
import html
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from plain_migration import enrich_all

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>API 变更指南 — {title}</title>
<style>
:root {{
  --bg: #f6f8fb; --card: #fff; --text: #1a1f36; --muted: #5c6678;
  --breaking: #dc2626; --ok: #059669; --info: #2563eb; --border: #e5e7eb;
}}
* {{ box-sizing: border-box; }}
body {{ font-family: system-ui, -apple-system, "Segoe UI", sans-serif; margin: 0; background: var(--bg); color: var(--text); line-height: 1.55; }}
header {{ background: linear-gradient(135deg, #1e3a5f, #2563eb); color: #fff; padding: 1.5rem 2rem; }}
header h1 {{ margin: 0 0 .25rem; font-size: 1.5rem; }}
header p {{ margin: 0; opacity: .9; font-size: .95rem; }}
.wrap {{ max-width: 960px; margin: 0 auto; padding: 1.5rem; }}
.stats {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: .75rem; margin-bottom: 1.25rem; }}
.stat {{ background: var(--card); border-radius: 10px; padding: 1rem; border: 1px solid var(--border); text-align: center; }}
.stat b {{ display: block; font-size: 1.75rem; }}
.stat span {{ color: var(--muted); font-size: .85rem; }}
.filters {{ margin-bottom: 1rem; display: flex; gap: .5rem; flex-wrap: wrap; }}
.filters button {{ border: 1px solid var(--border); background: var(--card); padding: .4rem .85rem; border-radius: 999px; cursor: pointer; font-size: .85rem; }}
.filters button.active {{ background: #2563eb; color: #fff; border-color: #2563eb; }}
.semver-banner {{ background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 1rem 1.25rem; margin-bottom: 1rem; }}
.semver-banner.major {{ border-left: 4px solid var(--breaking); }}
.semver-banner.minor {{ border-left: 4px solid var(--info); }}
.semver-banner.patch {{ border-left: 4px solid var(--ok); }}
.semver-banner b {{ font-size: 1.1rem; }}
.section-title {{ font-size: 1rem; font-weight: 600; margin: 1.25rem 0 .65rem; color: var(--text); }}
.impact-table {{ width: 100%; border-collapse: collapse; font-size: .88rem; background: var(--card); border-radius: 8px; overflow: hidden; }}
.impact-table th, .impact-table td {{ border: 1px solid var(--border); padding: .5rem .65rem; text-align: left; }}
.impact-table th {{ background: #f3f4f6; }}
.card {{ background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 1.1rem 1.25rem; margin-bottom: .85rem; }}
.card.breaking {{ border-left: 4px solid var(--breaking); }}
.card.compatible {{ border-left: 4px solid var(--ok); }}
.badge {{ display: inline-block; font-size: .72rem; font-weight: 600; padding: .15rem .5rem; border-radius: 4px; text-transform: uppercase; }}
.badge.breaking {{ background: #fee2e2; color: var(--breaking); }}
.badge.compatible {{ background: #d1fae5; color: var(--ok); }}
.badge.added {{ background: #dbeafe; color: var(--info); }}
.meta {{ color: var(--muted); font-size: .85rem; margin: .35rem 0 .75rem; }}
.sig {{ font-family: ui-monospace, Consolas, monospace; font-size: .82rem; background: #f3f4f6; padding: .65rem .75rem; border-radius: 6px; overflow-x: auto; }}
.sig .old {{ color: #b91c1c; text-decoration: line-through; }}
.sig .new {{ color: #047857; }}
.plain {{ background: #fffbeb; border: 1px solid #fcd34d; border-radius: 8px; padding: .75rem 1rem; margin-top: .75rem; font-size: .92rem; }}
.plain strong {{ color: #92400e; }}
footer {{ text-align: center; color: var(--muted); font-size: .8rem; padding: 2rem 1rem; }}
.hidden {{ display: none !important; }}
</style>
</head>
<body>
<header>
  <h1>API 变更指南</h1>
  <p>{subtitle}</p>
</header>
<div class="wrap">
  {semver_html}
  <div class="stats">
    <div class="stat"><b>{total}</b><span>变更总数</span></div>
    <div class="stat"><b style="color:var(--breaking)">{breaking}</b><span>破坏性</span></div>
    <div class="stat"><b style="color:var(--ok)">{compatible}</b><span>兼容新增</span></div>
  </div>
  {monorepo_html}
  <div class="filters">
    <button class="active" data-filter="all">全部</button>
    <button data-filter="breaking">仅破坏性</button>
    <button data-filter="compatible">仅兼容</button>
    <button data-filter="http_route">HTTP 路由</button>
    <button data-filter="openapi">OpenAPI</button>
  </div>
  <div id="cards">{cards_html}</div>
</div>
<footer>由 api-change-guide 生成 · {timestamp}</footer>
<script>
document.querySelectorAll('.filters button').forEach(btn => {{
  btn.addEventListener('click', () => {{
    document.querySelectorAll('.filters button').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    const f = btn.dataset.filter;
    document.querySelectorAll('.card').forEach(card => {{
      if (f === 'all') {{ card.classList.remove('hidden'); return; }}
      if (f === 'breaking') card.classList.toggle('hidden', !card.dataset.breaking);
      else if (f === 'compatible') card.classList.toggle('hidden', card.dataset.severity !== 'compatible');
      else if (f === 'http_route') card.classList.toggle('hidden', card.dataset.kind !== 'http_route');
      else if (f === 'openapi') card.classList.toggle('hidden', card.dataset.kind !== 'openapi');
    }});
  }});
}});
</script>
</body>
</html>
"""


def render_card(change: dict) -> str:
    sev = change.get("severity", "info")
    kind = change.get("kind", "")
    ctype = change.get("change_type", "")
    symbol = html.escape(change.get("symbol", ""))
    file = html.escape(change.get("file", ""))
    line = change.get("line", 0)
    plain = html.escape(change.get("plain_summary", change.get("migration_hint", "")))
    old_sig = html.escape(change.get("old_signature", ""))
    new_sig = html.escape(change.get("new_signature", ""))

    sig_html = ""
    if old_sig or new_sig:
        parts = []
        if old_sig:
            parts.append(f'<span class="old">{old_sig}</span>')
        if new_sig:
            parts.append(f'<span class="new">{new_sig}</span>')
        sig_html = f'<div class="sig">{" → ".join(parts)}</div>'

    badge_cls = "breaking" if sev == "breaking" else ("added" if ctype == "added" else "compatible")
    breaking_attr = "1" if sev == "breaking" else "0"

    return f"""
<div class="card {sev}" data-severity="{sev}" data-breaking="{breaking_attr}" data-kind="{html.escape(kind)}">
  <span class="badge {badge_cls}">{html.escape(ctype)} · {html.escape(sev)}</span>
  <h3 style="margin:.5rem 0 .25rem">{symbol}</h3>
  <div class="meta">{file}{f' :{line}' if line else ''} · {html.escape(kind)}</div>
  {sig_html}
  <div class="plain"><strong>怎么改：</strong>{plain}</div>
</div>"""


def render_semver_banner(semver: dict) -> str:
    if not semver:
        return ""
    bump = semver.get("recommended_bump", "none")
    if bump == "none":
        return ""
    cls = bump if bump in ("major", "minor", "patch") else ""
    suggested = semver.get("suggested_version", "")
    ver_line = f" → 建议版本 <code>{html.escape(suggested)}</code>" if suggested else ""
    return f"""
<div class="semver-banner {cls}">
  <b>Semver 建议：bump {html.escape(bump.upper())}</b>{ver_line}
  <p style="margin:.5rem 0 0;color:var(--muted);font-size:.9rem">{html.escape(semver.get('reason', ''))}</p>
  <p style="margin:.35rem 0 0;font-size:.88rem">{html.escape(semver.get('action', ''))}</p>
</div>"""


def render_monorepo_section(monorepo: dict) -> str:
    if not monorepo or not monorepo.get("is_monorepo"):
        return ""
    impacts = monorepo.get("impacts") or []
    if not impacts:
        pkgs = ", ".join(monorepo.get("packages_found", [])[:5])
        return f'<p class="section-title">Monorepo 影响</p><p style="color:var(--muted);font-size:.9rem">工作区 {html.escape(pkgs)} — 未扫描到跨包引用受影响。</p>'

    rows = []
    for hit in impacts[:30]:
        rows.append(
            f"<tr><td><code>{html.escape(hit.get('symbol', ''))}</code></td>"
            f"<td>{html.escape(hit.get('package', ''))}</td>"
            f"<td><code>{html.escape(hit.get('file', ''))}:{hit.get('line', 0)}</code></td>"
            f"<td style=\"font-size:.8rem\">{html.escape(hit.get('import_line', '')[:80])}</td></tr>"
        )
    summary = monorepo.get("summary", {})
    return f"""
<p class="section-title">Monorepo 跨包影响（{summary.get('affected_packages', 0)} 个包 · {summary.get('impact_count', 0)} 处引用）</p>
<table class="impact-table"><thead><tr><th>变更符号</th><th>受影响包</th><th>文件</th><th>import 行</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table>"""


def render_html(data: dict, title: str = "项目") -> str:
    changes = enrich_all(data.get("changes", []))
    summary = data.get("summary", {})
    cards = "".join(render_card(c) for c in changes) or '<p style="color:#5c6678">未检测到公开 API 变更。</p>'

    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    semver_html = render_semver_banner(data.get("semver", {}))
    monorepo_html = render_monorepo_section(data.get("monorepo", {}))
    return HTML_TEMPLATE.format(
        title=html.escape(title),
        subtitle=f"共 {summary.get('total', len(changes))} 项变更 · 破坏性 {summary.get('breaking', 0)} 项",
        semver_html=semver_html,
        monorepo_html=monorepo_html,
        total=summary.get("total", len(changes)),
        breaking=summary.get("breaking", 0),
        compatible=summary.get("compatible", 0),
        cards_html=cards,
        timestamp=ts,
    )


def render_markdown(data: dict, title: str = "API Changelog") -> str:
    changes = enrich_all(data.get("changes", []))
    summary = data.get("summary", {})
    lines = [
        f"# {title}",
        "",
        f"> 生成时间：{datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
        "",
    ]

    semver = data.get("semver", {})
    if semver and semver.get("recommended_bump") not in (None, "none"):
        lines.extend([
            "## Semver Recommendation",
            "",
            f"- **Bump:** `{semver.get('recommended_bump')}`",
        ])
        if semver.get("suggested_version"):
            lines.append(f"- **Suggested version:** `{semver.get('suggested_version')}`")
        lines.extend([
            f"- **Reason:** {semver.get('reason', '')}",
            f"- **Action:** {semver.get('action', '')}",
            "",
        ])

    monorepo = data.get("monorepo", {})
    if monorepo.get("is_monorepo") and monorepo.get("impacts"):
        lines.extend(["## Monorepo Impact", ""])
        for hit in monorepo["impacts"][:40]:
            lines.append(
                f"- `{hit.get('symbol')}` → **{hit.get('package')}** "
                f"`{hit.get('file')}:{hit.get('line')}`"
            )
        lines.append("")

    openapi = data.get("openapi", {})
    if openapi.get("changes"):
        lines.extend(["## OpenAPI Diff", ""])
        for oc in openapi["changes"]:
            lines.append(f"- [{oc.get('severity')}] `{oc.get('method')} {oc.get('path')}` — {oc.get('detail')}")
        lines.append("")

    lines.extend([
        "## Summary",
        "",
        f"- **Total changes:** {summary.get('total', len(changes))}",
        f"- **Breaking:** {summary.get('breaking', 0)}",
        f"- **Compatible:** {summary.get('compatible', 0)}",
        "",
    ])

    breaking = [c for c in changes if c.get("severity") == "breaking"]
    if breaking:
        lines.extend(["## Breaking Changes", ""])
        for c in breaking:
            lines.append(f"### `{c.get('symbol')}` ({c.get('change_type')})")
            lines.append(f"- **File:** `{c.get('file')}`")
            if c.get("old_signature"):
                lines.append(f"- **Before:** `{c.get('old_signature')}`")
            if c.get("new_signature"):
                lines.append(f"- **After:** `{c.get('new_signature')}`")
            lines.append(f"- **Migration:** {c.get('plain_summary', c.get('migration_hint', ''))}")
            lines.append("")

    compatible = [c for c in changes if c.get("severity") == "compatible"]
    if compatible:
        lines.extend(["## Compatible / Added", ""])
        for c in compatible:
            lines.append(f"- `{c.get('symbol')}` ({c.get('change_type')}) — `{c.get('file')}`")
        lines.append("")

    if not changes:
        lines.append("_No public API changes detected._")

    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Render API change report")
    parser.add_argument("input_json", help="Compare result JSON")
    parser.add_argument("--format", choices=("html", "md"), default="html")
    parser.add_argument("--output", "-o", required=True)
    parser.add_argument("--title", default="项目")
    args = parser.parse_args()

    try:
        data = json.loads(Path(args.input_json).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    if args.format == "html":
        content = render_html(data, args.title)
    else:
        content = render_markdown(data, args.title)

    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(content, encoding="utf-8")
    print(str(out.resolve()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
