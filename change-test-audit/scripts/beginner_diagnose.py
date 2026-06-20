#!/usr/bin/env python3
"""
新手写代码时的默认入口：智能诊断 + 可视化修复指南 + AI 解释。

用法（写完后在项目根目录执行）：
  python scripts/beginner_diagnose.py src/my_code.py
  python scripts/beginner_diagnose.py src/a.py src/b.py --open

Agent 对用户说：
  「我已经生成了可视化修复指南，请用浏览器打开 xxx.html」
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
DEFAULT_OUT_DIR = Path.cwd() / ".change-test-audit"
DEFAULT_REPORT = DEFAULT_OUT_DIR / "diagnose-report.html"


def _find_project_root(start: Path) -> Path:
    """Locate project root via common markers; avoid picking unrelated ancestor test/ dirs."""
    base = start if start.is_dir() else start.parent
    markers = (".git", "package.json", "pyproject.toml", "go.mod", "pom.xml", "Cargo.toml")
    for p in [base, *base.parents]:
        if any((p / m).exists() for m in markers):
            return p
    return base


def find_test_dirs(start: Path) -> list[str]:
    root = _find_project_root(start)
    found: list[str] = []
    for name in ("tests", "test", "__tests__"):
        d = root / name
        if d.is_dir() and str(d.resolve()) not in found:
            found.append(str(d.resolve()))
    return found[:3]


def main() -> int:
    parser = argparse.ArgumentParser(
        description="新手写代码：一键诊断 + 可视化面板 + AI",
    )
    parser.add_argument("files", nargs="*", help="刚写/刚改的源码文件")
    parser.add_argument("--project", help="扫描项目 src/（或项目根）下源码，生成 HTML 指南")
    parser.add_argument("--diff", default="", help="仅分析 git diff 变更的源文件")
    parser.add_argument("--since", default="", help="同 --diff，指定 git ref")
    parser.add_argument("--max-files", type=int, default=50, help="最大扫描文件数（0=不限）")
    parser.add_argument("--aggregate", action="store_true", help="合并同文件重复缺口类型")
    parser.add_argument("--min-confidence", default="medium", choices=("high", "medium", "low"))
    parser.add_argument("--coverage-json", help="coverage 报告 JSON，辅助判断已覆盖行")
    parser.add_argument("--mode", default="auto", choices=("auto", "static", "full-ai"),
                        help="auto=静态优先+AI兜底（默认）")
    parser.add_argument("--output", "-o", help="HTML 输出路径")
    parser.add_argument("--no-ai", action="store_true", help="关闭 DeepSeek，仅用人话模板")
    parser.add_argument("--open", action="store_true", help="生成后在浏览器打开")
    parser.add_argument("--tests", nargs="*", help="测试目录（默认自动查找 tests/）")
    args = parser.parse_args()

    if args.project:
        from expert_diagnose import collect_project_src

        proj = Path(args.project).resolve()
        src = proj / "src" if (proj / "src").is_dir() else proj
        files = collect_project_src(src, limit=args.max_files)
        if not files:
            print(f"未在 {src} 下找到源码文件", file=sys.stderr)
            return 1
        project_root = proj
    elif args.diff or args.since:
        from git_files import collect_git_changed_files

        project_root = _find_project_root(Path.cwd())
        ref = args.since or args.diff or "HEAD"
        rel_paths, err = collect_git_changed_files(ref, project_root)
        if err:
            print(err, file=sys.stderr)
            return 1
        if not rel_paths:
            print(f"相对 {ref} 无源码变更", file=sys.stderr)
            return 1
        cap = args.max_files if args.max_files > 0 else len(rel_paths)
        files = [str((project_root / p).resolve()) for p in rel_paths[:cap]]
    elif not args.files:
        parser.error("请指定源码文件，或使用 --project 扫描整个项目")
        return 1
    else:
        files = [str(Path(f).resolve()) for f in args.files]
        project_root = _find_project_root(Path(files[0]))
    out = Path(args.output) if args.output else DEFAULT_REPORT
    out.parent.mkdir(parents=True, exist_ok=True)

    test_dirs = args.tests if args.tests else find_test_dirs(project_root)
    py = sys.executable
    pipeline = [
        py, str(SCRIPT_DIR / "audit_pipeline.py"),
        "--files", *files,
        "--profile", "beginner",
        "--lens", "newcomer",
        "--output", str(out.resolve()),
        "--path-base", str(project_root.resolve()),
        "--max-files", str(args.max_files),
        "--min-confidence", args.min_confidence,
        "--mode", args.mode,
    ]
    if args.aggregate:
        pipeline.append("--aggregate")
    if args.coverage_json:
        pipeline += ["--coverage-json", args.coverage_json]
    if test_dirs:
        pipeline += ["--tests", *test_dirs]
    if args.no_ai:
        pipeline.append("--no-ai")

    proc = subprocess.run(pipeline, capture_output=True, text=True, cwd=str(ROOT))
    if proc.returncode != 0:
        print(proc.stderr or proc.stdout, file=sys.stderr)
        return 1

    try:
        meta = json.loads(proc.stdout.strip())
    except json.JSONDecodeError:
        meta = {"output": str(out), "gap_count": "?"}

    gap_count = meta.get("gap_count", 0)
    gap_focus = meta.get("gap_count_focus", gap_count)
    weak_n = meta.get("weak_coverage_count", 0)
    stats = meta.get("stats", {})
    report_path = Path(meta.get("output", out)).resolve()

    print()
    print("=" * 56)
    print("  新手代码智能诊断 — 完成")
    print("=" * 56)
    print(f"  分析文件 : {', '.join(Path(f).name for f in files)}")
    print(f"  全量缺口 : {gap_count} 个（含 boundary 等通用项）")
    print(f"  建议优先 : {gap_focus} 个（与 Expert compact 同口径，HTML 默认展示）")
    if weak_n:
        print(f"  弱覆盖警示: {weak_n} 个（测试提到符号但缺强断言）")
    if stats.get("hidden_noise"):
        print(f"  已降噪   : {stats['hidden_noise']} 个通用项不在重点视图展示")
    print(f"  可视化指南: {report_path}")
    if not args.no_ai:
        print("  AI 解释   : 已启用（面板内 + 折叠区）")
    else:
        print("  AI 解释   : 关闭（使用内置人话说明）")
    print()
    if gap_focus == 0 and gap_count == 0:
        print("  当前未发现明显测试缺口，写得不错。")
    elif gap_focus == 0:
        print("  重点视图无 P0 场景项；可在 HTML 切换到「边界/其他」查看通用缺口。")
    else:
        print("  下一步：")
        print("  1. 用浏览器打开上面的 HTML 文件（默认「建议优先」视图）")
        print("  2. 按卡片顺序：看代码 → 懂风险 → 复制测试 → 运行 PASSED")
        print("  3. 看不懂某条？展开卡片底部「AI 用比喻解释」")
        print("  4. 想看全量缺口？在 HTML 顶部切换「全量未覆盖」视图")
    print("=" * 56)

    if args.open and report_path.is_file():
        webbrowser.open(report_path.as_uri())

    return 0


if __name__ == "__main__":
    sys.exit(main())
