#!/usr/bin/env python3
"""
Diff OpenAPI 3.x / Swagger 2.x specs (JSON; YAML when PyYAML available).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

try:
    import yaml
except ImportError:
    yaml = None  # type: ignore


@dataclass
class OpenApiChange:
    path: str
    method: str
    change_type: str
    severity: str
    detail: str
    migration_hint: str = ""


@dataclass
class OpenApiDiffResult:
    changes: list[OpenApiChange] = field(default_factory=list)
    summary: dict = field(default_factory=dict)
    spec_version: str = ""
    error: str | None = None


def load_spec(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8", errors="replace")
    if path.suffix.lower() in (".yaml", ".yml"):
        if yaml is None:
            raise ValueError("PyYAML required for YAML specs: pip install pyyaml")
        data = yaml.safe_load(text)
    else:
        data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError("spec root must be object")
    return data


def normalize_paths(spec: dict[str, Any]) -> dict[str, dict[str, dict]]:
    """Return {path: {method: endpoint_dict}}."""
    if "openapi" in spec or "swagger" in spec:
        paths = spec.get("paths") or {}
    else:
        return {}

    out: dict[str, dict[str, dict]] = {}
    http_methods = {"get", "post", "put", "patch", "delete", "head", "options", "trace"}
    for path, item in paths.items():
        if not isinstance(item, dict):
            continue
        out[path] = {}
        for method, endpoint in item.items():
            if method.lower() in http_methods and isinstance(endpoint, dict):
                out[path][method.lower()] = endpoint
    return out


def _schema_fingerprint(schema: Any) -> str:
    if not isinstance(schema, dict):
        return str(schema)
    return json.dumps(schema, sort_keys=True, ensure_ascii=True)


def _response_schema_fingerprint(responses: dict, spec: dict | None = None) -> str:
    spec = spec or {}
    parts: list[str] = []
    for code, resp in sorted(responses.items()):
        if not isinstance(resp, dict):
            continue
        content = resp.get("content") or {}
        if not isinstance(content, dict):
            continue
        for ctype, body in sorted(content.items()):
            if isinstance(body, dict) and body.get("schema") is not None:
                resolved = _resolve_schema_deep(spec, body["schema"])
                parts.append(f"{code}:{ctype}:{_schema_fingerprint(resolved)}")
    return ";".join(parts)


def _resolve_schema(spec: dict, schema: Any) -> Any:
    return _resolve_schema_deep(spec, schema)


def _resolve_schema_deep(spec: dict, schema: Any, seen: frozenset[str] | None = None) -> Any:
    """Recursively resolve $ref and nested schema composition for stable fingerprints."""
    if not isinstance(schema, dict):
        return schema
    ref = schema.get("$ref")
    if isinstance(ref, str) and ref.startswith("#/"):
        if ref in (seen or frozenset()):
            return {"$ref": ref}
        seen = (seen or frozenset()) | {ref}
        node: Any = spec
        for part in ref.lstrip("#/").split("/"):
            if isinstance(node, dict):
                node = node.get(part, schema)
            else:
                return schema
        merged = _resolve_schema_deep(spec, node, seen)
        extras = {k: v for k, v in schema.items() if k != "$ref"}
        if extras and isinstance(merged, dict):
            return {**merged, **extras}
        return merged

    out: dict[str, Any] = {}
    for k, v in schema.items():
        if k == "properties" and isinstance(v, dict):
            out[k] = {pk: _resolve_schema_deep(spec, pv, seen) for pk, pv in v.items()}
        elif k == "items":
            out[k] = _resolve_schema_deep(spec, v, seen)
        elif k in ("allOf", "oneOf", "anyOf") and isinstance(v, list):
            out[k] = [_resolve_schema_deep(spec, item, seen) for item in v]
        elif k == "additionalProperties" and isinstance(v, dict):
            out[k] = _resolve_schema_deep(spec, v, seen)
        else:
            out[k] = v
    return out


def _request_body_fingerprint(spec: dict, ep: dict) -> str:
    req = ep.get("requestBody") or {}
    if not isinstance(req, dict):
        return ""
    parts: list[str] = []
    if req.get("required"):
        parts.append("body:required")
    content = req.get("content") or {}
    if isinstance(content, dict):
        for ctype, body in sorted(content.items()):
            if isinstance(body, dict) and body.get("schema") is not None:
                resolved = _resolve_schema_deep(spec, body["schema"])
                parts.append(f"req:{ctype}:{_schema_fingerprint(resolved)}")
    return ";".join(parts)


def endpoint_fingerprint(ep: dict, spec: dict | None = None) -> str:
    spec = spec or {}
    parts = []
    params = ep.get("parameters") or []
    for p in params:
        if isinstance(p, dict):
            parts.append(f"{p.get('name')}:{p.get('in')}:{p.get('required', False)}")
    body_fp = _request_body_fingerprint(spec, ep)
    if body_fp:
        parts.append(body_fp)
    responses = ep.get("responses") or {}
    if isinstance(responses, dict):
        parts.append("responses:" + ",".join(str(r) for r in sorted(responses.keys())))
        schema_fp = _response_schema_fingerprint(responses, spec)
        if schema_fp:
            parts.append("schemas:" + schema_fp)
    return "|".join(parts)


def compare_specs(old: dict[str, Any], new: dict[str, Any]) -> OpenApiDiffResult:
    old_paths = normalize_paths(old)
    new_paths = normalize_paths(new)
    ver = str(new.get("openapi") or new.get("swagger") or "")
    changes: list[OpenApiChange] = []

    all_paths = set(old_paths) | set(new_paths)
    for path in sorted(all_paths):
        old_methods = old_paths.get(path, {})
        new_methods = new_paths.get(path, {})
        all_methods = set(old_methods) | set(new_methods)

        if path not in old_paths:
            for method in new_methods:
                changes.append(OpenApiChange(
                    path=path, method=method.upper(), change_type="added",
                    severity="compatible", detail=f"新增路径 {method.upper()} {path}",
                    migration_hint="OpenAPI 新增端点，旧客户端不受影响。",
                ))
            continue

        if path not in new_paths:
            for method in old_methods:
                changes.append(OpenApiChange(
                    path=path, method=method.upper(), change_type="removed",
                    severity="breaking", detail=f"删除路径 {method.upper()} {path}",
                    migration_hint="客户端请求将 404，须更新 URL 或版本。",
                ))
            continue

        for method in sorted(all_methods):
            if method not in old_methods:
                changes.append(OpenApiChange(
                    path=path, method=method.upper(), change_type="added",
                    severity="compatible", detail=f"新增 {method.upper()} {path}",
                    migration_hint="文档新增方法，按需接入。",
                ))
            elif method not in new_methods:
                changes.append(OpenApiChange(
                    path=path, method=method.upper(), change_type="removed",
                    severity="breaking", detail=f"删除 {method.upper()} {path}",
                    migration_hint="调用方须改用其他方法或路径。",
                ))
            else:
                old_fp = endpoint_fingerprint(old_methods[method], old)
                new_fp = endpoint_fingerprint(new_methods[method], new)
                if old_fp != new_fp:
                    sev = "breaking"
                    hint = "参数/请求体/响应 schema 变更，可能破坏现有客户端。"
                    old_params = old_methods[method].get("parameters") or []
                    new_params = new_methods[method].get("parameters") or []
                    old_req = {p.get("name") for p in old_params if isinstance(p, dict) and p.get("required")}
                    new_req = {p.get("name") for p in new_params if isinstance(p, dict) and p.get("required")}
                    if new_req - old_req:
                        hint = f"新增必填参数: {', '.join(sorted(new_req - old_req))}"
                    changes.append(OpenApiChange(
                        path=path, method=method.upper(), change_type="modified",
                        severity=sev, detail=f"{method.upper()} {path} 契约变更",
                        migration_hint=hint,
                    ))

    breaking = sum(1 for c in changes if c.severity == "breaking")
    return OpenApiDiffResult(
        changes=changes,
        summary={"total": len(changes), "breaking": breaking, "compatible": len(changes) - breaking},
        spec_version=ver,
    )


def _bind_spec_to_changes(cwd: Path, changes: list[dict]) -> Path | None:
    candidates = [
        p for p in cwd.rglob("openapi*.json")
        if p.is_file() and "node_modules" not in p.parts
    ]
    if not candidates:
        return None
    changed_files = [c.get("file", "").replace("\\", "/") for c in changes if c.get("file")]
    if not changed_files:
        return candidates[0]
    best: Path | None = None
    best_score = -1
    for spec in candidates:
        try:
            spec_rel = spec.parent.relative_to(cwd).as_posix()
        except ValueError:
            spec_rel = spec.parent.as_posix()
        score = sum(
            10 if cf.startswith(spec_rel + "/") or ("/" + spec_rel + "/") in ("/" + cf + "/") else 0
            for cf in changed_files
        )
        if score > best_score:
            best_score = score
            best = spec
    return best if best_score > 0 else candidates[0]


def find_spec_files(cwd: Path, changes: list[dict] | None = None) -> list[Path]:
    if changes:
        bound = _bind_spec_to_changes(cwd, changes)
        if bound:
            return [bound]
    candidates = []
    patterns = [
        "openapi.json", "openapi.yaml", "openapi.yml",
        "swagger.json", "swagger.yaml", "api/openapi.json", "docs/openapi.yaml",
    ]
    for pat in patterns:
        p = cwd / pat
        if p.is_file():
            candidates.append(p)
    if not candidates:
        for p in cwd.rglob("openapi*.json"):
            if p.is_file() and "node_modules" not in p.parts:
                candidates.append(p)
                break
    return candidates[:3]


def diff_files(old_path: Path, new_path: Path) -> OpenApiDiffResult:
    try:
        old_spec = load_spec(old_path)
        new_spec = load_spec(new_path)
        return compare_specs(old_spec, new_spec)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        return OpenApiDiffResult(error=str(exc))


def main() -> int:
    parser = argparse.ArgumentParser(description="Diff OpenAPI/Swagger specs")
    parser.add_argument("--old", help="Old spec file")
    parser.add_argument("--new", help="New spec file")
    parser.add_argument("--auto", action="store_true", help="Find spec in cwd and diff vs git HEAD")
    parser.add_argument("--cwd", default=".")
    args = parser.parse_args()

    cwd = Path(args.cwd).resolve()

    if args.old and args.new:
        result = diff_files(Path(args.old), Path(args.new))
    elif args.auto:
        specs = find_spec_files(cwd)
        if not specs:
            print(json.dumps(asdict(OpenApiDiffResult(error="no openapi spec found"))))
            return 0
        new_path = specs[0]
        from git_files import read_git_file_at_ref
        rel = str(new_path.relative_to(cwd))
        old_content = read_git_file_at_ref(rel, "HEAD", cwd)
        if old_content is None:
            try:
                new_spec = load_spec(new_path)
                paths = normalize_paths(new_spec)
                changes = [
                    OpenApiChange(
                        path=p, method=m.upper(), change_type="added", severity="compatible",
                        detail=f"新 spec 端点 {m.upper()} {p}",
                    )
                    for p, methods in paths.items() for m in methods
                ]
                result = OpenApiDiffResult(
                    changes=changes,
                    summary={"total": len(changes), "breaking": 0, "compatible": len(changes)},
                    spec_version=str(new_spec.get("openapi", "")),
                )
            except (OSError, ValueError) as exc:
                result = OpenApiDiffResult(error=str(exc))
        else:
            import tempfile
            with tempfile.NamedTemporaryFile(mode="w", suffix=new_path.suffix, delete=False, encoding="utf-8") as tf:
                tf.write(old_content)
                tmp_old = Path(tf.name)
            result = diff_files(tmp_old, new_path)
            try:
                tmp_old.unlink()
            except OSError:
                pass
    else:
        print(json.dumps(asdict(OpenApiDiffResult(error="provide --old/--new or --auto"))))
        return 0

    print(json.dumps(asdict(result), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
