#!/usr/bin/env python3
"""
Monorepo cross-package dependency impact: who imports changed API symbols?
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

MONOREPO_MARKERS = (
    "pnpm-workspace.yaml", "lerna.json", "nx.json", "turbo.json",
)
PACKAGE_DIRS = ("packages", "apps", "libs", "services", "modules")

IMPORT_PATTERNS = [
    # JS/TS named import
    re.compile(r"""import\s+\{([^}]+)\}\s+from\s+['"]([^'"]+)['"]"""),
    re.compile(r"""import\s+(\w+)\s+from\s+['"]([^'"]+)['"]"""),
    re.compile(r"""require\s*\(\s*['"]([^'"]+)['"]\s*\)"""),
    # Python
    re.compile(r"""from\s+([\w.]+)\s+import\s+([\w,\s*]+)"""),
    re.compile(r"""import\s+([\w.]+)"""),
    # Go
    re.compile(r'''import\s+(?:\(\s*)?["']([^"']+)["']'''),
]

SRC_EXTS = {".py", ".ts", ".tsx", ".js", ".jsx", ".go", ".java"}

RE_FROM = re.compile(r"""from\s*['"]([^'"]+)['"]""")
TS_EXTS = (".ts", ".tsx", ".js", ".jsx")


@dataclass
class ImpactHit:
    symbol: str
    changed_in: str
    package: str
    file: str
    line: int
    import_line: str
    severity: str = "breaking"


@dataclass
class MonorepoImpactResult:
    is_monorepo: bool = False
    workspace_root: str = ""
    packages_found: list[str] = field(default_factory=list)
    impacts: list[ImpactHit] = field(default_factory=list)
    summary: dict = field(default_factory=dict)
    error: str | None = None


def detect_monorepo_root(start: Path) -> Path | None:
    for p in [start, *start.parents]:
        if any((p / m).exists() for m in MONOREPO_MARKERS):
            return p
        if any((p / d).is_dir() for d in PACKAGE_DIRS):
            if (p / "package.json").is_file() or (p / "pnpm-workspace.yaml").is_file():
                return p
    return None


def list_packages(root: Path) -> list[tuple[str, Path]]:
    packages: list[tuple[str, Path]] = []
    for dirname in PACKAGE_DIRS:
        base = root / dirname
        if not base.is_dir():
            continue
        for child in sorted(base.iterdir()):
            if child.is_dir() and not child.name.startswith("."):
                packages.append((f"{dirname}/{child.name}", child))
    if not packages and (root / "package.json").is_file():
        packages.append((".", root))
    return packages


def symbol_short_names(symbol: str) -> set[str]:
    names = {symbol}
    if "." in symbol:
        names.add(symbol.split(".")[-1])
    return names


def file_package(path: Path, packages: list[tuple[str, Path]]) -> str:
    for name, pkg_path in packages:
        try:
            path.relative_to(pkg_path)
            return name
        except ValueError:
            continue
    return "unknown"


def scan_file_imports(path: Path) -> list[tuple[int, str, set[str], str]]:
    """Return [(line_no, full_line, imported_names, module_path)]."""
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []

    hits: list[tuple[int, str, set[str], str]] = []
    for i, line in enumerate(lines, 1):
        stripped = line.strip()
        if stripped.startswith("//") or stripped.startswith("#"):
            continue
        names: set[str] = set()
        module_path = ""
        from_match = re.search(r"""from\s+['"]([^'"]+)['"]""", line)
        if from_match:
            module_path = from_match.group(1)
        for pat in IMPORT_PATTERNS:
            for m in pat.finditer(line):
                groups = m.groups()
                if len(groups) == 2:
                    if "import" in pat.pattern and "from" in pat.pattern:
                        imported = groups[0]
                        module_path = module_path or groups[1]
                        for part in re.split(r",|\s+", imported):
                            part = part.strip()
                            if part and part != "as":
                                names.add(part.split(" as ")[0].strip())
                    elif "from" in pat.pattern:
                        mod, imported = groups[0], groups[1]
                        names.add(mod.split(".")[-1])
                        for part in imported.split(","):
                            part = part.strip().split(" as ")[0].strip()
                            if part and part != "*":
                                names.add(part)
                    else:
                        module_path = module_path or groups[0]
                        names.add(groups[0].split("/")[-1])
                elif len(groups) == 1:
                    module_path = module_path or groups[0]
                    names.add(groups[0].split("/")[-1].split(".")[-1])
        if names:
            hits.append((i, line.strip(), names, module_path))
    return hits


def resolve_ts_module(importer: Path, module: str) -> Path | None:
    if not module.startswith("."):
        return None
    base = (importer.parent / module).resolve()
    candidates = [base, base.with_suffix(".ts"), base.with_suffix(".tsx")]
    if base.is_dir():
        candidates.extend([base / "index.ts", base / "index.tsx"])
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def resolve_package_entry(module: str, packages: list[tuple[str, Path]]) -> Path | None:
    if not module.startswith("@"):
        return None
    bare = module.split("/")[0][1:]
    norm_bare = bare.replace("-", "").replace("_", "").lower()
    for _pkg_name, pkg_path in packages:
        folder = pkg_path.name.replace("-", "").replace("_", "").lower()
        if folder == norm_bare or norm_bare in folder or folder in norm_bare:
            for entry in ("index.ts", "src/index.ts", "index.tsx", "src/index.tsx"):
                candidate = pkg_path / entry
                if candidate.is_file():
                    return candidate
    return None


def resolve_import_entry(
    module_path: str,
    importer: Path,
    packages: list[tuple[str, Path]],
) -> Path | None:
    if module_path.startswith("@"):
        return resolve_package_entry(module_path, packages)
    if module_path.startswith("."):
        return resolve_ts_module(importer, module_path)
    return None


def reexport_local_name(signature: str, exported: str) -> str:
    match = re.search(r"\{([^}]+)\}", signature or "")
    if not match:
        return exported
    for part in match.group(1).split(","):
        part = part.strip()
        if not part:
            continue
        if " as " in part:
            local, alias = part.rsplit(" as ", 1)
            if alias.strip() == exported:
                return local.strip()
        elif part.strip() == exported:
            return exported
    return exported


def build_export_origins(root: Path) -> dict[str, dict[str, str]]:
    """Map package name -> {exported symbol: origin file rel path}."""
    from extract_api import extract_file

    root = root.resolve()
    file_cache: dict[str, dict[str, str]] = {}

    def exports_for_file(file: Path) -> dict[str, str]:
        key = str(file.resolve())
        if key in file_cache:
            return file_cache[key]
        rel = str(file.relative_to(root)).replace("\\", "/")
        try:
            text = file.read_text(encoding="utf-8", errors="replace")
        except OSError:
            file_cache[key] = {}
            return file_cache[key]
        surface = extract_file(str(file), text)
        out: dict[str, str] = {}
        for sym in surface.symbols:
            if sym.kind in ("function", "class", "export", "default_export", "method", "struct"):
                out[sym.name] = rel
            elif sym.kind in ("re_export", "re_export_type"):
                mod_match = RE_FROM.search(sym.signature or "")
                if not mod_match:
                    continue
                src = resolve_ts_module(file, mod_match.group(1))
                if not src:
                    continue
                inner = exports_for_file(src)
                local = reexport_local_name(sym.signature or "", sym.name)
                if sym.name == "*":
                    for name, origin in inner.items():
                        out.setdefault(name, origin)
                elif local in inner:
                    out[sym.name] = inner[local]
                elif sym.name in inner:
                    out[sym.name] = inner[sym.name]
        file_cache[key] = out
        return out

    packages = list_packages(root)
    package_origins: dict[str, dict[str, str]] = {}
    for pkg_name, pkg_path in packages:
        merged: dict[str, str] = {}
        for src in pkg_path.rglob("*"):
            if not src.is_file() or src.suffix.lower() not in TS_EXTS:
                continue
            if any(skip in src.parts for skip in ("node_modules", "dist", "build")):
                continue
            for name, origin in exports_for_file(src).items():
                merged.setdefault(name, origin)
        package_origins[pkg_name] = merged
    return package_origins


def import_resolves_to_changed_symbol(
    module_path: str,
    importer: Path,
    names: set[str],
    sym_lookup: dict[str, tuple[str, str, str | None]],
    packages: list[tuple[str, Path]],
    package_origins: dict[str, dict[str, str]],
    root: Path,
) -> tuple[str, str, str | None] | None:
    """Return matched (full_sym, changed_in, changed_pkg) when import chain reaches a changed symbol."""
    entry = resolve_import_entry(module_path, importer, packages)
    if entry is None:
        return None
    entry_pkg = file_package(entry, packages)
    available = package_origins.get(entry_pkg, {})
    for short in names:
        if short not in sym_lookup:
            continue
        full_sym, changed_in, changed_pkg = sym_lookup[short]
        origin = available.get(short)
        if not origin:
            continue
        changed_norm = changed_in.replace("\\", "/")
        origin_norm = origin.replace("\\", "/")
        if origin_norm == changed_norm:
            return full_sym, changed_in, changed_pkg
        if changed_pkg and origin_norm.startswith(changed_pkg + "/"):
            return full_sym, changed_in, changed_pkg
    return None


def resolve_changed_file(
    changed_in: str,
    root: Path,
    packages: list[tuple[str, Path]],
) -> tuple[str, str | None]:
    """Resolve basename-only paths to workspace-relative path and owning package."""
    norm = changed_in.replace("\\", "/")
    if "/" in norm:
        for name, _pkg_path in packages:
            if norm == name or norm.startswith(name + "/"):
                return norm, name
        full = root / norm
        if full.exists():
            return norm, file_package(full, packages)
        return norm, None

    matches: list[tuple[str, Path]] = []
    for pkg_name, pkg_path in packages:
        for candidate in pkg_path.rglob(changed_in):
            if candidate.is_file():
                matches.append((pkg_name, candidate))
    if not matches:
        return norm, None
    pkg_name, full = matches[0]
    rel = str(full.relative_to(root)).replace("\\", "/")
    return rel, pkg_name


def import_targets_changed_package(
    module_path: str,
    changed_in: str,
    changed_package: str | None = None,
) -> bool:
    """Only count imports that plausibly reference the changed package/file."""
    if not module_path:
        return False
    changed = changed_in.replace("\\", "/").lower()
    mod = module_path.replace("\\", "/").lower()

    import_pkg: str | None = None
    for prefix in ("packages/", "apps/", "libs/", "services/", "modules/"):
        m = re.search(rf"{prefix}([^/]+)", mod)
        if m:
            import_pkg = m.group(1).replace("-", "").replace("_", "")
            break

    if changed_package:
        changed_pkg_norm = Path(changed_package).name.replace("-", "").replace("_", "")
        if import_pkg:
            return (
                import_pkg == changed_pkg_norm
                or import_pkg in changed_pkg_norm
                or changed_pkg_norm in import_pkg
            )
        if mod.startswith("@"):
            normalized_mod = mod.replace("-", "").replace("_", "").replace("@", "")
            return changed_pkg_norm in normalized_mod
        if mod.startswith("."):
            changed_stem = Path(changed_in).stem.lower()
            return bool(changed_stem) and mod.rstrip("/").endswith(changed_stem)
        return False

    if mod.startswith("."):
        return any(
            part in mod
            for part in changed.split("/")
            if part and part not in ("packages", "apps", "libs", "src")
        )
    for prefix in ("packages/", "apps/", "libs/", "services/", "modules/"):
        idx = changed.find(prefix)
        if idx >= 0:
            pkg_name = changed[idx + len(prefix):].split("/")[0]
            normalized_pkg = pkg_name.replace("-", "").replace("_", "")
            normalized_mod = mod.replace("-", "").replace("_", "").replace("@", "")
            return normalized_pkg in normalized_mod
    stem = Path(changed_in).stem.lower().replace("-", "").replace("_", "")
    return bool(stem) and stem in mod.replace("-", "").replace("_", "")


def analyze_impact(
    changes: list[dict],
    cwd: Path,
    max_files: int = 800,
) -> MonorepoImpactResult:
    root = detect_monorepo_root(cwd)
    if root is None:
        return MonorepoImpactResult(is_monorepo=False, error="not a monorepo layout")

    root = root.resolve()
    cwd = cwd.resolve()
    packages = list_packages(root)
    if not packages:
        return MonorepoImpactResult(is_monorepo=False, workspace_root=str(root))

    changed_symbols: dict[str, tuple[str, str | None]] = {}
    for c in changes:
        if c.get("severity") != "breaking" and c.get("change_type") not in ("removed", "modified", "renamed"):
            continue
        sym = c.get("symbol", "")
        if sym:
            raw = c.get("file", "")
            resolved, pkg = resolve_changed_file(raw, root, packages)
            changed_symbols[sym] = (resolved, pkg)

    if not changed_symbols:
        return MonorepoImpactResult(
            is_monorepo=True,
            workspace_root=str(root),
            packages_found=[p[0] for p in packages],
            summary={"affected_packages": 0, "impact_count": 0},
        )

    sym_lookup: dict[str, tuple[str, str, str | None]] = {}
    for sym, (src, pkg) in changed_symbols.items():
        for short in symbol_short_names(sym):
            sym_lookup[short] = (sym, src, pkg)

    package_origins = build_export_origins(root)

    impacts: list[ImpactHit] = []
    scanned = 0
    changed_files = {c.get("file", "").replace("\\", "/") for c in changes}

    for pkg_name, pkg_path in packages:
        for src in pkg_path.rglob("*"):
            if scanned >= max_files:
                break
            if not src.is_file() or src.suffix.lower() not in SRC_EXTS:
                continue
            if any(skip in src.parts for skip in ("node_modules", "dist", "build", "__pycache__")):
                continue
            rel = str(src.relative_to(root)).replace("\\", "/")
            if rel in changed_files:
                continue
            scanned += 1
            for line_no, import_line, names, module_path in scan_file_imports(src):
                for short in names & set(sym_lookup):
                    full_sym, changed_in, changed_pkg = sym_lookup[short]
                    if import_resolves_to_changed_symbol(
                        module_path, src, {short}, sym_lookup, packages, package_origins, root,
                    ):
                        impacts.append(ImpactHit(
                            symbol=full_sym,
                            changed_in=changed_in,
                            package=pkg_name,
                            file=rel,
                            line=line_no,
                            import_line=import_line[:120],
                            severity="breaking",
                        ))
                        continue
                    if import_targets_changed_package(module_path, changed_in, changed_pkg):
                        impacts.append(ImpactHit(
                            symbol=full_sym,
                            changed_in=changed_in,
                            package=pkg_name,
                            file=rel,
                            line=line_no,
                            import_line=import_line[:120],
                            severity="breaking",
                        ))

    deduped: list[ImpactHit] = []
    seen: set[tuple[str, int, str]] = set()
    for hit in impacts:
        key = (hit.file, hit.line, hit.symbol)
        if key in seen:
            continue
        seen.add(key)
        deduped.append(hit)
    impacts = deduped

    affected_pkgs = sorted({i.package for i in impacts})
    return MonorepoImpactResult(
        is_monorepo=True,
        workspace_root=str(root),
        packages_found=[p[0] for p in packages],
        impacts=impacts,
        summary={
            "affected_packages": len(affected_pkgs),
            "impact_count": len(impacts),
            "packages": affected_pkgs,
        },
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Monorepo cross-package API impact")
    parser.add_argument("input_json", help="Compare result JSON with changes[]")
    parser.add_argument("--cwd", default=".")
    args = parser.parse_args()

    try:
        data = json.loads(Path(args.input_json).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(json.dumps({"error": str(exc)}))
        return 0

    result = analyze_impact(data.get("changes", []), Path(args.cwd).resolve())
    print(json.dumps(asdict(result), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
