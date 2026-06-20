#!/usr/bin/env python3
"""
Extract public API surface from source files.
Covers: exported functions/classes, HTTP routes, public methods.
Output: JSON to stdout. Never crashes on bad input.
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Optional

EXT_TO_LANG = {
    ".py": "python", ".js": "javascript", ".jsx": "javascript",
    ".ts": "typescript", ".tsx": "typescript", ".go": "go",
    ".java": "java", ".cpp": "cpp", ".cc": "cpp", ".rs": "rust",
}

ROUTE_PATTERNS = [
    (re.compile(r"@(?:app|router|bp)\.(?:route|get|post|put|patch|delete)\(\s*['\"]([^'\"]+)['\"]"), "http_route"),
    (re.compile(r"@(?:Get|Post|Put|Patch|Delete|Request)Mapping\s*\(\s*(?:value\s*=\s*)?['\"]([^'\"]+)['\"]"), "http_route"),
    (re.compile(r"(?:app|router)\.(?:get|post|put|patch|delete)\(\s*['\"]([^'\"]+)['\"]"), "http_route"),
]

EXPORT_PATTERNS = {
    "javascript": [
        (re.compile(r"export\s+(?:async\s+)?function\s+(\w+)"), "function"),
        (re.compile(r"export\s+(?:const|let|var)\s+(\w+)"), "export"),
        (re.compile(r"export\s+class\s+(\w+)"), "class"),
        (re.compile(r"export\s+default\s+function\s+(\w+)"), "default_export"),
        (re.compile(r"export\s+default\s+class\s+(\w+)"), "default_export"),
        (re.compile(r"export\s+default\s+(\w+)"), "default_export"),
    ],
    "python": [
        (re.compile(r"^def\s+(\w+)\s*\(", re.MULTILINE), "function"),
        (re.compile(r"^class\s+(\w+)", re.MULTILINE), "class"),
    ],
    "go": [
        (re.compile(r"^func\s+([A-Z]\w*)\s*\(", re.MULTILINE), "function"),
    ],
    "java": [
        (re.compile(r"^\s*public\s+(?:static\s+)?[\w<>,\[\]\s]+\s+(\w+)\s*\(", re.MULTILINE), "method"),
        (re.compile(r"^\s*public\s+(?:abstract\s+)?class\s+(\w+)", re.MULTILINE), "class"),
    ],
    "rust": [
        (re.compile(r"^\s*pub\s+(?:async\s+)?fn\s+(\w+)", re.MULTILINE), "function"),
        (re.compile(r"^\s*pub\s+struct\s+(\w+)", re.MULTILINE), "struct"),
    ],
}

RE_EXPORT_NAMED = re.compile(
    r"export\s+(?:type\s+)?\{\s*([^}]+)\s*\}\s*from\s*['\"]([^'\"]+)['\"]",
)
RE_EXPORT_STAR = re.compile(
    r"export\s*\*\s*from\s*['\"]([^'\"]+)['\"]",
)

PRIVATE_PREFIXES = ("_", "__")


@dataclass
class ApiSymbol:
    name: str
    kind: str
    line: int
    signature: str = ""
    visibility: str = "public"
    http_method: str = ""


@dataclass
class FileSurface:
    path: str
    language: str
    symbols: list[ApiSymbol] = field(default_factory=list)
    error: Optional[str] = None


@dataclass
class SurfaceResult:
    files: list[FileSurface] = field(default_factory=list)
    error: Optional[str] = None


def detect_language(path: str) -> Optional[str]:
    return EXT_TO_LANG.get(Path(path).suffix.lower())


def normalize(content: str) -> str:
    return content.replace("\r\n", "\n").replace("\r", "\n")


def extract_signature_line(content: str, line: int) -> str:
    lines = content.splitlines()
    if line < 1 or line > len(lines):
        return ""
    sig = lines[line - 1].strip()
    if len(sig) > 120:
        sig = sig[:117] + "..."
    return sig


def _format_py_args(node: ast.FunctionDef | ast.AsyncFunctionDef) -> str:
    pos_args = node.args.args
    defaults = node.args.defaults
    num_no_default = len(pos_args) - len(defaults)
    parts: list[str] = []
    for i, arg in enumerate(pos_args):
        if arg.arg in ("self", "cls"):
            continue
        if i >= num_no_default:
            parts.append(f"{arg.arg}=...")
        else:
            parts.append(arg.arg)
    if node.args.vararg:
        parts.append(f"*{node.args.vararg.arg}")
    if node.args.kwonlyargs:
        kw_defaults = node.args.kw_defaults or []
        parts.append("*")
        for i, arg in enumerate(node.args.kwonlyargs):
            default = kw_defaults[i] if i < len(kw_defaults) else None
            parts.append(f"{arg.arg}=..." if default is not None else arg.arg)
    if node.args.kwarg:
        parts.append(f"**{node.args.kwarg.arg}")
    return ", ".join(parts)


def extract_python(content: str, path: str) -> list[ApiSymbol]:
    symbols: list[ApiSymbol] = []
    try:
        tree = ast.parse(content)
    except SyntaxError:
        return symbols

    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.name.startswith(PRIVATE_PREFIXES):
                continue
            args = _format_py_args(node)
            sig = f"def {node.name}({args})"
            symbols.append(ApiSymbol(
                name=node.name, kind="function", line=node.lineno, signature=sig,
            ))
        elif isinstance(node, ast.ClassDef):
            if node.name.startswith(PRIVATE_PREFIXES):
                continue
            symbols.append(ApiSymbol(
                name=node.name, kind="class", line=node.lineno,
                signature=f"class {node.name}",
            ))
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    if item.name.startswith(PRIVATE_PREFIXES):
                        continue
                    args = _format_py_args(item)
                    sig = f"def {item.name}({args})"
                    symbols.append(ApiSymbol(
                        name=f"{node.name}.{item.name}", kind="method",
                        line=item.lineno, signature=sig,
                    ))
    return symbols


def extract_routes(content: str) -> list[ApiSymbol]:
    symbols: list[ApiSymbol] = []
    for pattern, kind in ROUTE_PATTERNS:
        for match in pattern.finditer(content):
            path = match.group(1)
            line = content[: match.start()].count("\n") + 1
            http_m = "GET"
            ctx = content[max(0, match.start() - 20): match.start() + 30].lower()
            for m in ("post", "put", "patch", "delete"):
                if m in ctx:
                    http_m = m.upper()
                    break
            symbols.append(ApiSymbol(
                name=path, kind=kind, line=line,
                signature=f"{http_m} {path}", http_method=http_m,
            ))
    return symbols


def _parse_re_export_specifiers(specs: str) -> list[tuple[str, str]]:
    """Return (local_name, exported_name) pairs from a re-export brace list."""
    result: list[tuple[str, str]] = []
    for part in specs.split(","):
        part = part.strip()
        if not part:
            continue
        if " as " in part:
            local, exported = part.rsplit(" as ", 1)
            result.append((local.strip(), exported.strip()))
        else:
            result.append((part.strip(), part.strip()))
    return result


def _format_re_export_sig(local: str, exported: str, module: str, is_type: bool) -> str:
    type_kw = "type " if is_type else ""
    if local != exported:
        inner = f"{local} as {exported}"
    else:
        inner = exported
    return f"export {type_kw}{{ {inner} }} from '{module}'"


def extract_re_exports(content: str) -> list[ApiSymbol]:
    symbols: list[ApiSymbol] = []
    seen: set[tuple[str, str]] = set()

    for match in RE_EXPORT_NAMED.finditer(content):
        specs, module = match.group(1), match.group(2)
        line = content[: match.start()].count("\n") + 1
        is_type = bool(re.match(r"export\s+type\s", match.group(0)))
        for local, exported in _parse_re_export_specifiers(specs):
            kind = "re_export_type" if is_type else "re_export"
            key = (kind, exported)
            if key in seen:
                continue
            seen.add(key)
            sig = _format_re_export_sig(local, exported, module, is_type)
            symbols.append(ApiSymbol(
                name=exported, kind=kind, line=line, signature=sig,
            ))

    for match in RE_EXPORT_STAR.finditer(content):
        module = match.group(1)
        line = content[: match.start()].count("\n") + 1
        key = ("re_export", "*")
        if key in seen:
            continue
        seen.add(key)
        sig = f"export * from '{module}'"
        symbols.append(ApiSymbol(
            name="*", kind="re_export", line=line, signature=sig,
        ))

    return symbols


def extract_regex(content: str, language: str, path: str) -> list[ApiSymbol]:
    symbols: list[ApiSymbol] = []
    lang = "javascript" if language in ("javascript", "typescript") else language
    patterns = EXPORT_PATTERNS.get(lang, [])
    seen: set[tuple[str, str]] = set()

    for pattern, kind in patterns:
        for match in pattern.finditer(content):
            name = match.group(1)
            if name.startswith(PRIVATE_PREFIXES):
                continue
            key = (name, kind)
            if key in seen:
                continue
            seen.add(key)
            line = content[: match.start()].count("\n") + 1
            sig = extract_signature_line(content, line)
            symbols.append(ApiSymbol(
                name=name, kind=kind, line=line, signature=sig or name,
            ))

    if language in ("javascript", "typescript"):
        symbols.extend(extract_re_exports(content))

    symbols.extend(extract_routes(content))
    return symbols


def extract_file(path: str, content: str | None = None) -> FileSurface:
    lang = detect_language(path)
    if not lang:
        return FileSurface(path=path, language="unknown", error="unsupported extension")

    try:
        raw = content if content is not None else Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return FileSurface(path=path, language=lang, error=str(exc))

    text = normalize(raw)
    if lang == "python":
        symbols = extract_python(text, path)
    else:
        symbols = extract_regex(text, lang, path)

    # Always scan routes for Python too (Flask/FastAPI)
    if lang == "python":
        route_syms = extract_routes(text)
        existing = {(s.name, s.kind) for s in symbols}
        for r in route_syms:
            if (r.name, r.kind) not in existing:
                symbols.append(r)

    return FileSurface(path=path, language=lang, symbols=symbols)


def extract_files(paths: list[str]) -> SurfaceResult:
    result = SurfaceResult()
    for p in paths:
        result.files.append(extract_file(p))
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Extract public API surface from source files")
    parser.add_argument("files", nargs="*", help="Source files to analyze")
    parser.add_argument("--json-input", help="Read file contents from JSON {path: content}")
    args = parser.parse_args()

    contents: dict[str, str] = {}
    if args.json_input:
        try:
            contents = json.loads(Path(args.json_input).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(json.dumps({"error": str(exc)}))
            return 0

    if not args.files and not contents:
        print(json.dumps({"error": "no files", "files": []}))
        return 0

    paths = args.files or list(contents.keys())
    result = SurfaceResult()
    for p in paths:
        result.files.append(extract_file(p, contents.get(p)))

    print(json.dumps(asdict(result), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
