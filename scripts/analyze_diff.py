#!/usr/bin/env python3
"""
Analyze git diff or source files for test audit.
Extracts changed symbols and complexity flags. No eval/exec on source code.
Output: JSON to stdout. Errors in JSON error field, exit 0 for robustness.
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import subprocess
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Optional

# --- Symbol patterns (regex fallback; Python uses AST) ---

PATTERNS = {
    "python": {
        "function": re.compile(r"^\s*def\s+(\w+)\s*\(", re.MULTILINE),
        "class": re.compile(r"^\s*class\s+(\w+)", re.MULTILINE),
        "async_function": re.compile(r"^\s*async\s+def\s+(\w+)\s*\(", re.MULTILINE),
    },
    "javascript": {
        "function": re.compile(
            r"(?:export\s+default\s+)?(?:export\s+)?(?:async\s+)?function\s+(\w+)\s*(?:<[^>]*>)?\s*\(",
            re.MULTILINE,
        ),
        "arrow": re.compile(
            r"(?:export\s+default\s+)?(?:export\s+)?(?:const|let|var)\s+(\w+)\s*=\s*(?:async\s*)?"
            r"(?:\([^)]*\)|[\w]+)\s*(?::\s*[^=]+)?\s*=>",
            re.MULTILINE,
        ),
        "arrow_unary": re.compile(
            r"(?:export\s+default\s+)?(?:export\s+)?(?:const|let|var)\s+(\w+)\s*=\s*(?:async\s*)?[\w]+\s*=>",
            re.MULTILINE,
        ),
        "class_method": re.compile(
            r"^\s+(?:public\s+|private\s+|protected\s+)?(?:async\s+)?(\w+)\s*(?:<[^>]*>)?\s*\([^)]*\)\s*(?::\s*[^{]+)?\s*\{",
            re.MULTILINE,
        ),
        "class": re.compile(r"(?:export\s+)?class\s+(\w+)", re.MULTILINE),
    },
    "typescript": "javascript",
    "go": {
        "function": re.compile(
            r"^func\s+(?:\([^)]+\)\s+)?(\w+)\s*\(", re.MULTILINE
        ),
    },
    "java": {
        "method": re.compile(
            r"^\s*(public|protected)\s+(?:static\s+)?[\w<>,\[\]\s]+\s+(\w+)\s*\(",
            re.MULTILINE,
        ),
        "class": re.compile(
            r"^\s*(?:public\s+)?(?:abstract\s+)?class\s+(\w+)", re.MULTILINE
        ),
    },
    "cpp": {
        "class": re.compile(r"\bclass\s+(\w+)", re.MULTILINE),
        "method": re.compile(
            r"^\s*(?:virtual\s+)?(?:[\w:*&<>,\s]+?\s+)?(\w+)\s*\([^)]*\)\s*(?:const\s*)?(?:override\s*)?\{",
            re.MULTILINE,
        ),
    },
    "rust": {
        "function": re.compile(r"^\s*(?:pub\s+)?(?:async\s+)?fn\s+(\w+)", re.MULTILINE),
        "struct": re.compile(r"^\s*(?:pub\s+)?struct\s+(\w+)", re.MULTILINE),
    },
}

EXT_TO_LANG = {
    ".py": "python",
    ".js": "javascript",
    ".jsx": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".go": "go",
    ".java": "java",
    ".cpp": "cpp",
    ".cc": "cpp",
    ".cxx": "cpp",
    ".h": "cpp",
    ".hpp": "cpp",
    ".rs": "rust",
    ".rust": "rust",
}

SKIP_DIRS = {
    "node_modules", "dist", "build", ".git", "__pycache__",
    "venv", ".venv", "coverage", "target",
}

SKIP_EXT = {".md", ".json", ".yaml", ".yml", ".lock", ".png", ".jpg", ".svg", ".ico"}

NOISE_SYMBOLS = frozenset({
    "wrapper", "decorator", "fn", "inner", "callback", "constructor", "main",
    "__init__", "_cleanup", "_init_session", "_open_file",
})

RESERVED_SYMBOLS = frozenset({
    "if", "for", "while", "switch", "catch", "try", "else", "return", "case", "default",
    "do", "with", "new", "delete", "throw", "typeof", "instanceof", "import", "export",
    "class", "struct", "namespace", "using", "public", "private", "protected", "virtual",
    "override", "const", "int", "void", "bool", "auto", "template", "operator",
})

# Anonymous default export: export default x => ...
ANONYMOUS_EXPORT = re.compile(
    r"export\s+default\s+(?:async\s+)?[\w]+\s*=>", re.MULTILINE
)


@dataclass
class Symbol:
    name: str
    kind: str
    line: int
    source: str = "file"
    end_line: int = 0
    visibility: str = "public"


@dataclass
class GapHint:
    symbol: str
    gap_type: str
    priority: str
    reason: str
    confidence: str = "medium"
    signals: list[str] = field(default_factory=list)


@dataclass
class FileAnalysis:
    path: str
    language: str
    symbols: list[Symbol] = field(default_factory=list)
    complexity_flags: list[str] = field(default_factory=list)
    changed_lines: list[int] = field(default_factory=list)
    gap_hints: list[GapHint] = field(default_factory=list)
    error: Optional[str] = None


@dataclass
class AnalysisResult:
    files: list[FileAnalysis] = field(default_factory=list)
    diff_source: str = ""
    error: Optional[str] = None


def detect_language(path: str) -> Optional[str]:
    name = Path(path).name.lower()
    if name.endswith("-cpp.txt"):
        return "cpp"
    return EXT_TO_LANG.get(Path(path).suffix.lower())


def should_skip(path: str) -> bool:
    p = Path(path)
    if p.suffix.lower() in SKIP_EXT:
        return True
    return any(part in SKIP_DIRS for part in p.parts)


def normalize_newlines(content: str) -> str:
    return content.replace("\r\n", "\n").replace("\r", "\n")


def strip_js_comments_strings(content: str) -> str:
    """Reduce false positives for JS/TS regex extraction."""
    out: list[str] = []
    i = 0
    n = len(content)
    while i < n:
        if content.startswith("//", i):
            i = content.find("\n", i)
            if i == -1:
                break
            continue
        if content.startswith("/*", i):
            end = content.find("*/", i + 2)
            i = end + 2 if end != -1 else n
            continue
        ch = content[i]
        if ch in ("'", '"', "`"):
            quote = ch
            i += 1
            while i < n:
                if content[i] == "\\":
                    i += 2
                    continue
                if content[i] == quote:
                    i += 1
                    break
                i += 1
            out.append(" ")
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def extract_python_symbols_ast(content: str, source: str) -> list[Symbol]:
    try:
        tree = ast.parse(content)
    except SyntaxError:
        return []

    symbols: list[Symbol] = []
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            end = getattr(node, "end_lineno", None) or node.lineno
            symbols.append(Symbol(
                name=node.name, kind="class", line=node.lineno,
                source=source, end_line=end,
            ))
            for item in node.body:
                if isinstance(item, ast.FunctionDef):
                    item_end = getattr(item, "end_lineno", None) or item.lineno
                    symbols.append(Symbol(
                        name=item.name, kind="method", line=item.lineno,
                        source=source, end_line=item_end,
                    ))
                elif isinstance(item, ast.AsyncFunctionDef):
                    item_end = getattr(item, "end_lineno", None) or item.lineno
                    symbols.append(Symbol(
                        name=item.name, kind="async_function", line=item.lineno,
                        source=source, end_line=item_end,
                    ))
        elif isinstance(node, ast.FunctionDef):
            end = getattr(node, "end_lineno", None) or node.lineno
            symbols.append(Symbol(
                name=node.name, kind="function", line=node.lineno,
                source=source, end_line=end,
            ))
        elif isinstance(node, ast.AsyncFunctionDef):
            end = getattr(node, "end_lineno", None) or node.lineno
            symbols.append(Symbol(
                name=node.name, kind="async_function", line=node.lineno,
                source=source, end_line=end,
            ))
    return symbols


def extract_symbols_regex(content: str, language: str, source: str) -> list[Symbol]:
    symbols: list[Symbol] = []
    lang_patterns = PATTERNS.get(language)
    if lang_patterns == "javascript":
        lang_patterns = PATTERNS["javascript"]
    if not lang_patterns:
        return symbols

    work = strip_js_comments_strings(content) if language in ("javascript", "typescript") else content
    line_count = work.count("\n") + 1
    seen: set[tuple[str, str]] = set()

    for kind, pattern in lang_patterns.items():
        if kind == "class_method" and language in ("javascript", "typescript"):
            if not re.search(r"\bclass\s+\w+", work):
                continue
        for match in pattern.finditer(work):
            if kind == "method" and language == "java":
                visibility, name = match.group(1), match.group(2)
            else:
                visibility, name = "public", match.group(1)

            key = (name, kind)
            if key in seen or name in NOISE_SYMBOLS or name in RESERVED_SYMBOLS:
                continue
            if language == "cpp" and kind == "method" and name in ("if", "for", "while", "return"):
                continue
            if kind in ("arrow", "arrow_unary") and language in ("javascript", "typescript"):
                line_prefix = work[: match.start()].split("\n")[-1]
                if line_prefix.startswith((" ", "\t")):
                    continue
            seen.add(key)
            line = work[: match.start()].count("\n") + 1
            symbols.append(Symbol(
                name=name, kind=kind, line=line, source=source,
                end_line=line_count, visibility=visibility,
            ))

    if language in ("javascript", "typescript") and ANONYMOUS_EXPORT.search(work):
        symbols.append(Symbol(
            name="defaultExport", kind="arrow_unary", line=1,
            source=source, end_line=line_count,
        ))

    return symbols


def extract_symbols(content: str, language: str, source: str = "file") -> list[Symbol]:
    content = normalize_newlines(content)
    if language == "python":
        symbols = extract_python_symbols_ast(content, source)
        if not symbols:
            symbols = extract_symbols_regex(content, language, source)
    elif language in ("javascript", "typescript"):
        regex_syms = extract_symbols_regex(content, language, source)
        try:
            from js_ts_symbols import extract_js_ts_symbols
            js_syms = extract_js_ts_symbols(content, language=language)
            if len(js_syms) >= len(regex_syms):
                symbols = [
                    Symbol(name=s.name, kind=s.kind, line=s.line, source=source, end_line=s.end_line or s.line)
                    for s in js_syms
                ]
            else:
                symbols = regex_syms
        except Exception:
            symbols = regex_syms
    else:
        symbols = extract_symbols_regex(content, language, source)

    return assign_end_lines(symbols, content.count("\n") + 1)


def assign_end_lines(symbols: list[Symbol], total_lines: int) -> list[Symbol]:
    if not symbols:
        return []
    ordered = sorted(symbols, key=lambda s: s.line)
    result: list[Symbol] = []
    for i, sym in enumerate(ordered):
        if sym.end_line <= sym.line:
            next_line = ordered[i + 1].line - 1 if i + 1 < len(ordered) else total_lines
            sym.end_line = max(sym.line, next_line)
        result.append(sym)
    return [s for s in result if s.name not in NOISE_SYMBOLS]


def symbols_covering_lines(symbols: list[Symbol], changed_lines: list[int]) -> list[Symbol]:
    """Map changed lines to enclosing symbols (handles body-only edits and line drift)."""
    if not changed_lines or not symbols:
        return symbols

    matched: dict[str, Symbol] = {}
    ordered = sorted(symbols, key=lambda s: s.line)
    END_SLACK = 12  # lines past recorded end_line still inside same function

    for cl in changed_lines:
        container: Optional[Symbol] = None

        for sym in symbols:
            if sym.line <= cl <= sym.end_line:
                if container is None or sym.line >= container.line:
                    container = sym

        if container is None:
            parent: Optional[Symbol] = None
            for sym in ordered:
                if sym.line <= cl:
                    parent = sym
                else:
                    break
            if parent is not None and cl - parent.end_line <= END_SLACK:
                container = parent

        if container is None:
            nearest = min(symbols, key=lambda s: min(abs(s.line - cl), abs(s.end_line - cl)))
            if min(abs(nearest.line - cl), abs(nearest.end_line - cl)) <= 8:
                container = nearest

        if container is not None:
            matched[container.name] = container

    return list(matched.values()) if matched else symbols


def detect_complexity(content: str, language: str) -> list[str]:
    content = normalize_newlines(content)
    flags: list[str] = []
    if content.count("if ") + content.count("if(") > 5:
        flags.append("high_branch_count")
    if re.search(r"\bswitch\b", content):
        flags.append("has_switch")
        flags.append("high_branch_count")

    if language == "python":
        if re.search(r"\btry\s*:", content) and re.search(r"\bexcept\b", content):
            flags.append("has_exception_handling")
        if re.search(r"\braise\b", content):
            flags.append("raises_errors")
    elif language == "go":
        if re.search(r"errors\.New|fmt\.Errorf|return\s+.*err", content):
            flags.append("returns_errors")
    elif language == "java":
        if re.search(r"\bthrow\b", content):
            flags.append("raises_errors")
        if re.search(r"\btry\s*\{", content):
            flags.append("has_exception_handling")
    elif language == "rust":
        if re.search(r"panic!|unwrap\s*\(", content):
            flags.append("raises_errors")
        if re.search(r"\bunsafe\b", content):
            flags.append("has_unsafe")
    else:
        if re.search(r"\btry\s*\{", content) and re.search(r"\bcatch\b", content):
            flags.append("has_exception_handling")
        if re.search(r"\bthrow\b", content):
            flags.append("raises_errors")

    if re.search(r"async\s+def|async\s+function|async\s+\w+\s*=>|await\s+", content):
        flags.append("async_code")
    if re.search(r"for\s*\(|while\s*\(|for\s+\w+\s+in\s+", content):
        flags.append("has_loops")
    if re.search(
        r"\bthreading\b|\bLock\b|\bRLock\b|ConcurrentHashMap|ExecutorService|"
        r"RedissonClient|RLock|std::thread|std::mutex|sync\.Mutex|sync\.WaitGroup",
        content,
    ):
        flags.append("has_concurrency")
    if len(content.splitlines()) > 200:
        flags.append("large_file")
    return flags


def infer_gap_hints(symbols: list[Symbol], flags: list[str], language: str = "") -> list[GapHint]:
    hints: list[GapHint] = []
    for sym in symbols:
        hints.append(GapHint(sym.name, "happy_path", "P0", f"正常输入下 {sym.name} 的预期行为"))
        hints.append(GapHint(sym.name, "boundary", "P0", f"{sym.name} 的空值/零值/极值边界"))

    if any(f in flags for f in ("raises_errors", "returns_errors", "has_exception_handling")):
        for sym in symbols:
            hints.append(GapHint(sym.name, "error_path", "P0", f"{sym.name} 非法输入或依赖失败时的行为"))

    if "has_switch" in flags or "high_branch_count" in flags:
        hints.append(GapHint("*", "branch_coverage", "P0", "每个 if/else 或 switch 分支至少一条用例"))

    if "async_code" in flags and language not in ("rust",):
        for sym in symbols:
            if sym.kind in ("async_function", "function", "arrow", "arrow_unary", "class_method", "method"):
                hints.append(GapHint(sym.name, "async_rejection", "P1", f"{sym.name} 异步 reject/超时场景"))
    return hints


def _dedupe_hints(hints: list[GapHint]) -> list[GapHint]:
    by_key: dict[tuple[str, str], GapHint] = {}
    rank = {"high": 3, "medium": 2, "low": 1}
    for h in hints:
        key = (h.symbol, h.gap_type)
        prev = by_key.get(key)
        if prev is None:
            by_key[key] = h
            continue
        h_score = rank.get(h.confidence, 2)
        p_score = rank.get(prev.confidence, 2)
        if h_score > p_score:
            by_key[key] = h
        elif h_score == p_score and h.reason.startswith("L") and not prev.reason.startswith("L"):
            by_key[key] = h
        elif h_score == p_score and len(h.reason) > len(prev.reason):
            by_key[key] = h
    return list(by_key.values())


def parse_diff_changed_lines(diff_text: str) -> dict[str, list[int]]:
    result: dict[str, list[int]] = {}
    current_file: Optional[str] = None
    new_line = 0

    for line in diff_text.splitlines():
        if line.startswith("+++ b/"):
            current_file = line[6:].strip()
            if current_file == "/dev/null":
                current_file = None
            else:
                result.setdefault(current_file, [])
            continue
        if line.startswith("@@"):
            match = re.search(r"\+(\d+)", line)
            if match:
                new_line = int(match.group(1)) - 1
            continue
        if current_file is None:
            continue
        if line.startswith("+") and not line.startswith("+++"):
            new_line += 1
            result[current_file].append(new_line)
        elif line.startswith(" "):
            new_line += 1

    return result


def extract_diff_additions_by_file(diff_text: str) -> dict[str, str]:
    result: dict[str, list[str]] = {}
    current_file: Optional[str] = None

    for line in diff_text.splitlines():
        if line.startswith("+++ b/"):
            current_file = line[6:].strip()
            if current_file != "/dev/null":
                result.setdefault(current_file, [])
            else:
                current_file = None
            continue
        if current_file is None:
            continue
        if line.startswith("+") and not line.startswith("+++"):
            result[current_file].append(line[1:])

    return {k: "\n".join(v) for k, v in result.items()}


def merge_symbols(
    file_symbols: list[Symbol],
    diff_symbols: list[Symbol],
    changed_lines: Optional[list[int]] = None,
    total_lines: int = 9999,
) -> list[Symbol]:
    by_name: dict[str, Symbol] = {s.name: s for s in file_symbols}
    for s in diff_symbols:
        by_name[s.name] = s

    merged = assign_end_lines(list(by_name.values()), total_lines)

    if changed_lines:
        from_diff = [s for s in merged if s.source == "diff"]
        from_file = [s for s in merged if s.source != "diff"]
        scoped = symbols_covering_lines(from_file, changed_lines)
        combined: dict[str, Symbol] = {s.name: s for s in scoped}
        for s in from_diff:
            combined[s.name] = s
        return list(combined.values()) if combined else merged

    return merged


def resolve_path(path: str, cwd: Path) -> Path:
    p = Path(path)
    if p.is_file():
        return p
    candidate = cwd / path
    return candidate if candidate.is_file() else p


def get_git_diff(ref: str, cwd: Path) -> tuple[str, Optional[str]]:
    try:
        proc = subprocess.run(
            ["git", "diff", ref, "--no-color"],
            capture_output=True, text=True, timeout=30, cwd=str(cwd),
        )
        if proc.returncode != 0:
            return "", proc.stderr.strip() or "git diff failed"
        return proc.stdout, None
    except FileNotFoundError:
        return "", "git not found"
    except subprocess.TimeoutExpired:
        return "", "git diff timed out"


def analyze_file(
    path: str,
    cwd: Path,
    changed_lines: Optional[list[int]] = None,
    diff_additions: Optional[str] = None,
) -> FileAnalysis:
    language = detect_language(path)
    if not language:
        return FileAnalysis(path=path, language="unknown", error="unsupported language or extension")

    resolved = resolve_path(path, cwd)
    content = ""
    if resolved.is_file():
        try:
            content = normalize_newlines(resolved.read_text(encoding="utf-8", errors="replace"))
        except OSError as e:
            return FileAnalysis(path=path, language=language, error=str(e))
    elif not diff_additions:
        return FileAnalysis(path=path, language=language, error="file not found")

    total_lines = max(content.count("\n") + 1, 1)
    if diff_additions:
        total_lines = max(total_lines, diff_additions.count("\n") + 1)

    file_symbols = extract_symbols(content, language, "file") if content else []
    diff_symbols = extract_symbols(diff_additions, language, "diff") if diff_additions else []

    symbols = merge_symbols(file_symbols, diff_symbols, changed_lines, total_lines)
    combined = f"{content}\n{diff_additions}" if diff_additions else content
    flags = detect_complexity(combined, language)
    hints = infer_gap_hints(symbols, flags, language)

    try:
        from scenario_rules import detect_scenario_rules
        scenario_hints = detect_scenario_rules(combined, language, symbols)
        hints.extend(scenario_hints)
    except ImportError:
        pass

    hints = _dedupe_hints(hints)

    from confidence import infer_confidence

    enriched: list[GapHint] = []
    for h in hints:
        ic = infer_confidence(h.gap_type, reason=h.reason, priority=h.priority)
        enriched.append(GapHint(
            h.symbol, h.gap_type, h.priority, h.reason,
            confidence=ic.level, signals=ic.signals,
        ))
    hints = enriched

    return FileAnalysis(
        path=path, language=language, symbols=symbols,
        complexity_flags=flags, changed_lines=changed_lines or [],
        gap_hints=hints,
    )


def run(args: argparse.Namespace, cwd: Path) -> AnalysisResult:
    result = AnalysisResult()
    diff_text = ""

    if args.stdin:
        diff_text = sys.stdin.read()
        result.diff_source = "stdin"
    elif args.diff:
        diff_text, err = get_git_diff(args.diff, cwd)
        if err:
            result.error = err
            return result
        result.diff_source = f"git diff {args.diff}"

    if diff_text:
        changed_map = parse_diff_changed_lines(diff_text)
        diff_additions_map = extract_diff_additions_by_file(diff_text)
        paths = [p for p in changed_map if not should_skip(p)]
    elif args.files:
        result.diff_source = "files"
        changed_map = {}
        diff_additions_map = {}
        paths = [f for f in args.files if not any(part in SKIP_DIRS for part in Path(f).parts)]
    else:
        result.error = "Specify --diff, --files, or --stdin"
        return result

    if not paths:
        result.error = "No analyzable source files in scope"
        return result

    max_files = getattr(args, "max_files", 50)
    if max_files <= 0:
        max_files = len(paths)

    for path in paths[:max_files]:
        if diff_text and should_skip(path):
            continue
        result.files.append(analyze_file(
            path, cwd, changed_map.get(path), diff_additions_map.get(path),
        ))

    if not result.files:
        result.error = "No analyzable source files in scope"
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze code changes for test audit")
    parser.add_argument("--diff", default="", help="Git ref for diff")
    parser.add_argument("--files", nargs="+", default=[], help="Explicit file paths")
    parser.add_argument("--stdin", action="store_true", help="Read diff from stdin")
    parser.add_argument("--cwd", default=".", help="Working directory")
    parser.add_argument("--max-files", type=int, default=50, help="Max files (0 = unlimited)")
    args = parser.parse_args()
    cwd = Path(args.cwd).resolve()
    if not args.stdin and not args.files and not args.diff:
        args.diff = "HEAD"
    print(json.dumps(asdict(run(args, cwd)), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
