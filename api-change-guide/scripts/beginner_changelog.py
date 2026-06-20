#!/usr/bin/env python3
"""
新手默认入口：改完 API → 生成可视化迁移指南 HTML + AI 大白话解释。

用法：
  python scripts/beginner_changelog.py src/api.py --open
  python scripts/beginner_changelog.py --since HEAD --open
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import webbrowser
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT = SCRIPT_DIR.parent
DEFAULT_OUT = Path.cwd() / ".api-change-guide" / "migration-guide.html"


def _find_project_root(start: Path) -> Path:
    base = start if start.is_dir() else start.parent
    markers = (".git", "package.json", "pyproject.toml", "go.mod", "pom.xml", "Cargo.toml")
    for p in [base, *base.parents]:
        if any((p / m).exists() for m in markers):
            return p
    return base


def run_compare(files: list[str], since: str, cwd: Path) -> dict:
    cmd = [
        sys.executable, str(SCRIPT_DIR / "compare_surface.py"),
        "--files", *files, "--since", since, "--cwd", str(cwd),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if proc.stdout.strip():
        return json.loads(proc.stdout)
    return {"changes": [], "summary": {}, "error": proc.stderr.strip()}


def main() -> int:
    parser = argparse.ArgumentParser(description="新手：API 变更可视化迁移指南")
    parser.add_argument("files", nargs="*", help="刚改的源码文件")
    parser.add_argument("--since", default="HEAD", help="对比的 git ref（旧版本）")
    parser.add_argument("--diff", default="", help="同 --since")
    parser.add_argument("--output", "-o", help="HTML 输出路径")
    parser.add_argument("--no-ai", action="store_true", help="不用 DeepSeek，仅模板解释")
    parser.add_argument("--open", action="store_true", help="生成后打开浏览器")
    parser.add_argument("--title", default="", help="报告标题")
    parser.add_argument("--openapi-old", help="旧 OpenAPI/Swagger 文件")
    parser.add_argument("--openapi-new", help="新 OpenAPI/Swagger 文件")
    parser.add_argument("--skip-monorepo", action="store_true", help="跳过 Monorepo 跨包扫描")
    args = parser.parse_args()

    ref = args.since or args.diff or "HEAD"
    project_root = _find_project_root(Path.cwd())

    if args.files:
        files = [str(Path(f).resolve()) for f in args.files]
    else:
        from git_files import collect_git_changed_files
        rel_paths, err = collect_git_changed_files(ref, project_root)
        if err:
            print(err, file=sys.stderr)
            return 1
        if not rel_paths:
            print(f"相对 {ref} 无源码变更", file=sys.stderr)
            return 1
        files = [str((project_root / p).resolve()) for p in rel_paths]

    out_dir = Path(args.output).parent if args.output else DEFAULT_OUT.parent
    out_dir.mkdir(parents=True, exist_ok=True)
    tmp_json = out_dir / "compare-result.json"

    data = run_compare(files, ref, project_root)

    enrich_cmd = [
        sys.executable, str(SCRIPT_DIR / "report_enrich.py"),
        str(tmp_json), "--output", str(tmp_json), "--cwd", str(project_root),
    ]
    if args.openapi_old:
        enrich_cmd.extend(["--openapi-old", args.openapi_old])
    if args.openapi_new:
        enrich_cmd.extend(["--openapi-new", args.openapi_new])
    if args.skip_monorepo:
        enrich_cmd.append("--skip-monorepo")
    tmp_json.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    subprocess.run(enrich_cmd, timeout=180)
    if tmp_json.is_file():
        data = json.loads(tmp_json.read_text(encoding="utf-8"))

    if not args.no_ai and data.get("changes"):
        enrich_cmd = [
            sys.executable, str(SCRIPT_DIR / "ai_migration.py"),
            str(tmp_json), "--output", str(tmp_json),
        ]
        tmp_json.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        subprocess.run(enrich_cmd, timeout=180)
        if tmp_json.is_file():
            data = json.loads(tmp_json.read_text(encoding="utf-8"))
    elif not tmp_json.is_file() or tmp_json.stat().st_size == 0:
        tmp_json.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    html_out = Path(args.output) if args.output else DEFAULT_OUT
    title = args.title or project_root.name
    render_cmd = [
        sys.executable, str(SCRIPT_DIR / "render_changelog.py"),
        str(tmp_json), "--format", "html", "-o", str(html_out), "--title", title,
    ]
    subprocess.run(render_cmd, check=True, timeout=60)

    breaking = data.get("summary", {}).get("breaking", 0)
    total = data.get("summary", {}).get("total", len(data.get("changes", [])))
    semver = data.get("semver", {})
    print(f"已生成 API 迁移指南: {html_out}")
    print(f"  变更 {total} 项 · 破坏性 {breaking} 项")
    if semver.get("recommended_bump") not in (None, "none"):
        sug = semver.get("suggested_version", "")
        print(f"  Semver 建议: bump {semver.get('recommended_bump')}" + (f" → {sug}" if sug else ""))
    mono = data.get("monorepo", {})
    if mono.get("is_monorepo") and mono.get("summary", {}).get("impact_count", 0):
        print(f"  Monorepo: {mono['summary']['impact_count']} 处跨包引用需关注")
    if breaking:
        print("  ⚠ 含破坏性变更，发版前请同步更新调用方与文档")

    if args.open:
        try:
            webbrowser.open(html_out.as_uri())
        except Exception:
            pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
