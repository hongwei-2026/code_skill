#!/usr/bin/env python3
"""
Compare API surface between old and new versions (git ref vs working tree).
Output: JSON change list with breaking hints.
"""

from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Optional

from extract_api import ApiSymbol, FileSurface, extract_file, normalize
from git_files import read_git_file_at_ref

SCRIPT_DIR = Path(__file__).resolve().parent


@dataclass
class ApiChange:
    file: str
    symbol: str
    kind: str
    change_type: str  # added | removed | modified | renamed
    severity: str  # breaking | compatible | info
    old_signature: str = ""
    new_signature: str = ""
    line: int = 0
    reason: str = ""
    migration_hint: str = ""


@dataclass
class CompareResult:
    changes: list[ApiChange] = field(default_factory=list)
    summary: dict = field(default_factory=dict)
    error: Optional[str] = None


def symbol_key(s: ApiSymbol) -> str:
    return f"{s.kind}:{s.name}"


def normalize_sig(sig: str) -> str:
    s = re.sub(r"\s+", " ", sig.strip())
    s = re.sub(r"\(\s*", "(", s)
    s = re.sub(r"\s*\n\s*(\s*)", r",\1", s)
    return s.lower()


def signatures_differ(old: str, new: str) -> bool:
    if not old or not new:
        return old != new
    return normalize_sig(old) != normalize_sig(new)


def _param_section(sig: str) -> str:
    match = re.search(r"\((.*)\)", sig, re.DOTALL)
    return match.group(1) if match else ""


def _split_params(section: str) -> list[str]:
    if not section.strip():
        return []
    parts: list[str] = []
    depth = 0
    buf: list[str] = []
    for ch in section + ",":
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        elif ch == "," and depth == 0:
            token = "".join(buf).strip()
            if token:
                parts.append(token)
            buf = []
            continue
        buf.append(ch)
    return parts


def _param_base_name(token: str) -> str:
    token = token.strip()
    for sep in ("=", ":"):
        if sep in token:
            token = token.split(sep, 1)[0].strip()
    token = token.replace("...", "").strip()
    if token.startswith("**"):
        return "**kwargs"
    if token.startswith("*"):
        return token.split()[0] if " " in token else token
    return token.split()[-1] if token else ""


def is_compatible_signature_change(old_sig: str, new_sig: str) -> bool:
    """Adding optional/defaulted params or **kwargs is backward compatible."""
    old_params = _split_params(_param_section(old_sig))
    new_params = _split_params(_param_section(new_sig))
    if len(new_params) <= len(old_params):
        return False
    for i, old_param in enumerate(old_params):
        if i >= len(new_params):
            return False
        if _param_base_name(old_param) != _param_base_name(new_params[i]):
            return False
    for extra in new_params[len(old_params):]:
        token = extra.strip()
        if not token:
            continue
        if token in ("*", "**") or token.startswith("**"):
            continue
        if token.startswith("*") and "=" not in token and ":" not in token:
            return False
        if "=" in token:
            continue
        if token.startswith("*") and ":" in token:
            return False
        return False
    return True


def severity_for_signature_change(old_s: ApiSymbol, new_s: ApiSymbol) -> str:
    if old_s.kind in ("re_export", "re_export_type"):
        return "breaking"
    if old_s.kind == "http_route" and old_s.name != new_s.name:
        return "breaking"
    if old_s.kind not in ("http_route", "function", "method", "default_export"):
        return "compatible"
    if is_compatible_signature_change(old_s.signature, new_s.signature):
        return "compatible"
    return "breaking"


def names_likely_rename(old_name: str, new_name: str) -> bool:
    """Avoid treating unrelated neighbor symbols as renames (e.g. get_user vs list_users)."""
    if old_name == new_name:
        return False
    o, n = old_name.lower(), new_name.lower()
    if o in n or n in o:
        return True
    return difflib.SequenceMatcher(None, o, n).ratio() >= 0.72


def _camel_tokens(name: str) -> set[str]:
    parts = re.findall(r"[A-Z]?[a-z]+|[A-Z]+(?=[A-Z]|$)", name)
    return {p.lower() for p in parts if len(p) >= 3}


def names_share_api_token(old_name: str, new_name: str) -> bool:
    """Detect bulk renames like getUser→fetchUser when camelCase tokens overlap."""
    if old_name == new_name:
        return False
    shared = _camel_tokens(old_name) & _camel_tokens(new_name)
    if not shared:
        return False
    return any(len(t) >= 4 for t in shared) or "user" in shared


def infer_rename(removed: list[ApiSymbol], added: list[ApiSymbol]) -> list[tuple[ApiSymbol, ApiSymbol]]:
    pairs: list[tuple[ApiSymbol, ApiSymbol]] = []
    used_added: set[int] = set()
    for r in removed:
        for i, a in enumerate(added):
            if i in used_added or r.name == a.name:
                continue
            if (
                r.kind == a.kind
                and abs(r.line - a.line) <= 3
                and (
                    names_likely_rename(r.name, a.name)
                    or (r.line == a.line and names_share_api_token(r.name, a.name))
                )
            ):
                pairs.append((r, a))
                used_added.add(i)
                break
    return pairs


def _surface_from_dict(f: dict) -> FileSurface:
    return FileSurface(
        path=f.get("path", ""),
        language=f.get("language", "unknown"),
        symbols=[ApiSymbol(**s) for s in f.get("symbols", [])],
        error=f.get("error"),
    )


def _surfaces_by_path(files: list[dict]) -> dict[str, FileSurface]:
    by_path: dict[str, FileSurface] = {}
    for f in files:
        surface = _surface_from_dict(f)
        by_path[surface.path] = surface
    return by_path


def compare_extract_results(old_files: list[dict], new_files: list[dict]) -> list[ApiChange]:
    """Compare extract_api JSON outputs; pair orphan old/new paths as file renames."""
    if len(old_files) == 1 and len(new_files) == 1:
        of, nf = old_files[0], new_files[0]
        cross = Path(of.get("path", "")).name != Path(nf.get("path", "")).name
        old_f = FileSurface(
            path=nf.get("path", of.get("path", "")),
            language=nf.get("language", of.get("language", "unknown")),
            symbols=[ApiSymbol(**s) for s in of.get("symbols", [])],
        )
        new_f = _surface_from_dict(nf)
        return compare_surfaces(old_f, new_f, cross_file=cross)

    old_by_path = _surfaces_by_path(old_files)
    new_by_path = _surfaces_by_path(new_files)
    only_old = set(old_by_path) - set(new_by_path)
    only_new = set(new_by_path) - set(old_by_path)
    common = set(old_by_path) & set(new_by_path)
    paired_old: set[str] = set()
    paired_new: set[str] = set()
    changes: list[ApiChange] = []

    if len(only_old) == 1 and len(only_new) == 1:
        old_path, new_path = next(iter(only_old)), next(iter(only_new))
        old_f = old_by_path[old_path]
        new_f = new_by_path[new_path]
        merged_old = FileSurface(path=new_f.path, language=new_f.language, symbols=old_f.symbols)
        changes.extend(compare_surfaces(merged_old, new_f, cross_file=True))
        paired_old.add(old_path)
        paired_new.add(new_path)

    for path in sorted(common):
        changes.extend(compare_surfaces(old_by_path[path], new_by_path[path]))
    for path in sorted(only_old - paired_old):
        changes.extend(compare_surfaces(old_by_path[path], FileSurface(path=path, language=old_by_path[path].language)))
    for path in sorted(only_new - paired_new):
        changes.extend(compare_surfaces(FileSurface(path=path, language="unknown"), new_by_path[path]))
    return changes


def infer_position_rename(removed: list[ApiSymbol], added: list[ApiSymbol]) -> list[tuple[ApiSymbol, ApiSymbol]]:
    """Pair symbols at the same line when comparing renamed/moved files."""
    pairs: list[tuple[ApiSymbol, ApiSymbol]] = []
    used_added: set[int] = set()
    for r in removed:
        for i, a in enumerate(added):
            if i in used_added or r.name == a.name or r.kind != a.kind:
                continue
            if r.line == a.line:
                pairs.append((r, a))
                used_added.add(i)
                break
    return pairs


def compare_surfaces(old: FileSurface, new: FileSurface, *, cross_file: bool = False) -> list[ApiChange]:
    changes: list[ApiChange] = []
    old_map = {symbol_key(s): s for s in old.symbols}
    new_map = {symbol_key(s): s for s in new.symbols}

    removed_syms = [s for k, s in old_map.items() if k not in new_map]
    added_syms = [s for k, s in new_map.items() if k not in old_map]
    if cross_file:
        renames = infer_position_rename(removed_syms, added_syms)
        leftover_removed = [s for s in removed_syms if symbol_key(s) not in {symbol_key(r) for r, _ in renames}]
        leftover_added = [s for s in added_syms if symbol_key(s) not in {symbol_key(a) for _, a in renames}]
        renames.extend(infer_rename(leftover_removed, leftover_added))
    else:
        renames = infer_rename(removed_syms, added_syms)
    renamed_old = {symbol_key(r) for r, _ in renames}
    renamed_new = {symbol_key(a) for _, a in renames}

    for old_s, new_s in renames:
        changes.append(ApiChange(
            file=new.path, symbol=old_s.name, kind=old_s.kind,
            change_type="renamed", severity="breaking",
            old_signature=old_s.signature, new_signature=new_s.signature,
            line=new_s.line,
            reason=f"符号 {old_s.name} 重命名为 {new_s.name}",
            migration_hint=f"将所有调用 {old_s.name} 改为 {new_s.name}",
        ))

    for key, old_s in old_map.items():
        if key in renamed_old:
            continue
        if key not in new_map:
            sev = "breaking" if old_s.kind in (
                "http_route", "function", "method", "default_export", "re_export", "re_export_type",
            ) else "breaking"
            hint = f"删除或替换了 {old_s.name}，调用方需移除或改用新 API"
            if old_s.kind in ("re_export", "re_export_type"):
                hint = f"不再从 barrel 再导出 {old_s.name}，依赖该路径的 import 需更新"
            if old_s.kind == "http_route":
                hint = f"路由 {old_s.signature} 已移除，前端/客户端需更新请求地址"
            changes.append(ApiChange(
                file=old.path, symbol=old_s.name, kind=old_s.kind,
                change_type="removed", severity=sev,
                old_signature=old_s.signature, line=old_s.line,
                reason=f"公开 API {old_s.name} 已删除",
                migration_hint=hint,
            ))

    for key, new_s in new_map.items():
        if key in renamed_new:
            continue
        if key not in old_map:
            changes.append(ApiChange(
                file=new.path, symbol=new_s.name, kind=new_s.kind,
                change_type="added", severity="compatible",
                new_signature=new_s.signature, line=new_s.line,
                reason=f"新增公开 API {new_s.name}",
                migration_hint="无需迁移；可选接入新能力",
            ))
        else:
            old_s = old_map[key]
            if signatures_differ(old_s.signature, new_s.signature):
                sev = severity_for_signature_change(old_s, new_s)
                hint = "检查参数/返回值是否兼容；必要时更新调用方"
                if sev == "compatible":
                    hint = "新增可选参数或 varargs，旧调用方无需改动"
                if old_s.kind in ("re_export", "re_export_type"):
                    hint = f"再导出 {new_s.name} 的来源或绑定已变更，请核对 import 解析目标"
                if old_s.kind == "http_route" and old_s.name != new_s.name:
                    hint = f"路由路径从 {old_s.name} 变为 {new_s.name}"
                changes.append(ApiChange(
                    file=new.path, symbol=new_s.name, kind=new_s.kind,
                    change_type="modified", severity=sev,
                    old_signature=old_s.signature, new_signature=new_s.signature,
                    line=new_s.line,
                    reason=f"{new_s.name} 签名或路由已变更",
                    migration_hint=hint,
                ))

    return changes


def compare_file_at_ref(path: str, ref: str, cwd: Path) -> list[ApiChange]:
    rel = path
    if Path(path).is_absolute():
        try:
            rel = str(Path(path).relative_to(cwd))
        except ValueError:
            rel = path

    old_content = read_git_file_at_ref(rel, ref, cwd)
    new_path = cwd / rel
    if not new_path.is_file() and old_content is None:
        return []

    if old_content is None:
        new_surface = extract_file(str(new_path))
        return [
            ApiChange(
                file=rel, symbol=s.name, kind=s.kind,
                change_type="added", severity="compatible",
                new_signature=s.signature, line=s.line,
                reason=f"新文件新增 API {s.name}",
                migration_hint="新文件，无需迁移",
            )
            for s in new_surface.symbols
        ]

    old_surface = extract_file(rel, old_content)
    try:
        new_content = new_path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return [
            ApiChange(
                file=rel, symbol=s.name, kind=s.kind,
                change_type="removed", severity="breaking",
                old_signature=s.signature, line=s.line,
                reason=f"文件删除，API {s.name} 不可用",
                migration_hint="整个模块已删除，需找替代实现",
            )
            for s in old_surface.symbols
        ]

    new_surface = extract_file(rel, new_content)
    old_surface.path = rel
    new_surface.path = rel
    return compare_surfaces(old_surface, new_surface)


def summarize(changes: list[ApiChange]) -> dict:
    breaking = sum(1 for c in changes if c.severity == "breaking")
    compatible = sum(1 for c in changes if c.severity == "compatible")
    by_type: dict[str, int] = {}
    for c in changes:
        by_type[c.change_type] = by_type.get(c.change_type, 0) + 1
    return {
        "total": len(changes),
        "breaking": breaking,
        "compatible": compatible,
        "by_type": by_type,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Compare API surface old vs new")
    parser.add_argument("--files", nargs="*", help="Files to compare")
    parser.add_argument("--since", default="HEAD", help="Git ref for old version")
    parser.add_argument("--cwd", default=".", help="Project root")
    parser.add_argument("--old-json", help="Old surface JSON from extract_api")
    parser.add_argument("--new-json", help="New surface JSON from extract_api")
    args = parser.parse_args()

    cwd = Path(args.cwd).resolve()

    if args.old_json and args.new_json:
        try:
            old_data = json.loads(Path(args.old_json).read_text(encoding="utf-8"))
            new_data = json.loads(Path(args.new_json).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(json.dumps({"error": str(exc), "changes": []}))
            return 0
        changes: list[ApiChange] = compare_extract_results(old_data.get("files", []), new_data.get("files", []))
        result = CompareResult(changes=changes, summary=summarize(changes))
        print(json.dumps(asdict(result), ensure_ascii=False, indent=2))
        return 0

    if not args.files:
        print(json.dumps({"error": "no files", "changes": [], "summary": {}}))
        return 0

    changes = []
    for f in args.files:
        changes.extend(compare_file_at_ref(f, args.since, cwd))

    result = CompareResult(changes=changes, summary=summarize(changes))
    print(json.dumps(asdict(result), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
