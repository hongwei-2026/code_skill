"""Optional tree-sitter + brace-aware fallback for JS/TS symbol extraction."""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass
class ExtractedSymbol:
    name: str
    kind: str
    line: int
    end_line: int = 0


def extract_js_ts_symbols(content: str, *, language: str = "typescript") -> list[ExtractedSymbol]:
    """Try tree-sitter when installed; otherwise brace-aware regex."""
    try:
        return _extract_tree_sitter(content, language)
    except Exception:
        return _extract_brace_aware(content)


def _extract_tree_sitter(content: str, language: str) -> list[ExtractedSymbol]:
    from tree_sitter import Language, Parser  # type: ignore
    import tree_sitter_typescript as tst  # type: ignore

    lang = Language(tst.TYPESCRIPT_LANGUAGE) if language == "typescript" else Language(tst.TYPESCRIPT_LANGUAGE)
    parser = Parser(lang)
    tree = parser.parse(content.encode("utf-8"))
    out: list[ExtractedSymbol] = []
    cursor = tree.walk()

    def walk(node):
        t = node.type
        if t in ("function_declaration", "method_definition", "class_declaration", "arrow_function"):
            name_node = node.child_by_field_name("name")
            if name_node:
                name = content[name_node.start_byte:name_node.end_byte]
                line = node.start_point[0] + 1
                end = node.end_point[0] + 1
                kind = "class" if t == "class_declaration" else "function"
                if t == "method_definition":
                    kind = "method"
                out.append(ExtractedSymbol(name=name, kind=kind, line=line, end_line=end))
        for i in range(node.child_count):
            walk(node.child(i))

    walk(cursor.node)
    return out


def _extract_brace_aware(content: str) -> list[ExtractedSymbol]:
    """Improved regex: class body methods + module-level functions."""
    out: list[ExtractedSymbol] = []
    seen: set[tuple[str, int]] = set()

    patterns = [
        (r"^\s*(?:export\s+)?(?:async\s+)?function\s+(\w+)", "function"),
        (r"^\s*(?:export\s+)?class\s+(\w+)", "class"),
        (r"^\s+(?:public\s+|private\s+|protected\s+)?(?:async\s+)?(\w+)\s*\([^)]*\)\s*(?::\s*[^{]+)?\{", "method"),
        (r"(?:const|let|var)\s+(\w+)\s*=\s*(?:async\s*)?(?:\([^)]*\)|[\w]+)\s*=>", "arrow"),
    ]
    lines = content.splitlines()
    for i, line in enumerate(lines, 1):
        for pat, kind in patterns:
            m = re.match(pat, line)
            if not m:
                continue
            name = m.group(1)
            if name in ("if", "for", "while", "switch", "catch", "return"):
                continue
            key = (name, i)
            if key in seen:
                continue
            seen.add(key)
            out.append(ExtractedSymbol(name=name, kind=kind, line=i, end_line=i))
    return out
