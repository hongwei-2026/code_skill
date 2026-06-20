#!/usr/bin/env python3
"""Self-test suite for api-change-guide."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_ROOT = SCRIPT_DIR.parent
FIXTURES = SKILL_ROOT / "fixtures"
PASS = 0
FAIL = 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  OK  {name}")
    else:
        FAIL += 1
        print(f" FAIL {name}" + (f" — {detail}" if detail else ""))


def run_json(cmd: list[str]) -> dict:
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60, cwd=str(SKILL_ROOT))
    if proc.returncode != 0 and not proc.stdout.strip():
        return {"error": proc.stderr}
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError:
        return {"error": proc.stdout or proc.stderr}


def compare_sources(old_src: str, new_src: str, filename: str = "api.py") -> dict:
    """Extract + compare inline source snippets (used by regression tests)."""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        old_in = root / "old_in.json"
        new_in = root / "new_in.json"
        old_in.write_text(json.dumps({filename: old_src}), encoding="utf-8")
        new_in.write_text(json.dumps({filename: new_src}), encoding="utf-8")
        old_data = run_json([
            sys.executable, str(SCRIPT_DIR / "extract_api.py"),
            "--json-input", str(old_in),
        ])
        new_data = run_json([
            sys.executable, str(SCRIPT_DIR / "extract_api.py"),
            "--json-input", str(new_in),
        ])
        old_p, new_p = root / "old.json", root / "new.json"
        old_p.write_text(json.dumps(old_data), encoding="utf-8")
        new_p.write_text(json.dumps(new_data), encoding="utf-8")
        return run_json([
            sys.executable, str(SCRIPT_DIR / "compare_surface.py"),
            "--old-json", str(old_p), "--new-json", str(new_p),
        ])


def test_validate_skill() -> None:
    print("\n[validate_skill]")
    proc = subprocess.run(
        [sys.executable, str(SCRIPT_DIR / "validate_skill.py"), str(SKILL_ROOT)],
        capture_output=True, text=True,
    )
    check("validate_skill passes", proc.returncode == 0, proc.stdout + proc.stderr)


def test_extract_api() -> None:
    print("\n[extract_api]")
    before = FIXTURES / "sample_api_before.py"
    data = run_json([sys.executable, str(SCRIPT_DIR / "extract_api.py"), str(before)])
    check("extract returns files", bool(data.get("files")))
    syms = data["files"][0].get("symbols", []) if data.get("files") else []
    names = {s["name"] for s in syms}
    check("finds get_user", "get_user" in names)
    check("finds UserService", "UserService" in names)


def test_extract_routes() -> None:
    print("\n[extract routes]")
    after = FIXTURES / "sample_api_after.py"
    data = run_json([sys.executable, str(SCRIPT_DIR / "extract_api.py"), str(after)])
    syms = data["files"][0].get("symbols", []) if data.get("files") else []
    routes = [s for s in syms if s.get("kind") == "http_route"]
    check("finds Flask route", any("/api/v2/users" in s.get("name", "") for s in routes))


def test_compare_fixture() -> None:
    print("\n[compare_surface fixtures]")
    old_json = FIXTURES / ".tmp_old.json"
    new_json = FIXTURES / ".tmp_new.json"
    subprocess.run([
        sys.executable, str(SCRIPT_DIR / "extract_api.py"), str(FIXTURES / "sample_api_before.py"),
    ], capture_output=True, text=True, cwd=str(SKILL_ROOT))
    old_data = run_json([sys.executable, str(SCRIPT_DIR / "extract_api.py"), str(FIXTURES / "sample_api_before.py")])
    new_data = run_json([sys.executable, str(SCRIPT_DIR / "extract_api.py"), str(FIXTURES / "sample_api_after.py")])
    old_json.write_text(json.dumps(old_data), encoding="utf-8")
    new_json.write_text(json.dumps(new_data), encoding="utf-8")

    cmp_data = run_json([
        sys.executable, str(SCRIPT_DIR / "compare_surface.py"),
        "--old-json", str(old_json), "--new-json", str(new_json),
    ])
    changes = cmp_data.get("changes", [])
    check("detects changes", len(changes) > 0, f"got {len(changes)}")
    breaking = [c for c in changes if c.get("severity") == "breaking"]
    check("has breaking changes", len(breaking) > 0)
    types = {c.get("change_type") for c in changes}
    check("detects added", "added" in types)
    summary = cmp_data.get("summary", {})
    check("summary total matches", summary.get("total") == len(changes))


def test_compare_ts() -> None:
    print("\n[compare TS fixtures]")
    old_data = run_json([sys.executable, str(SCRIPT_DIR / "extract_api.py"), str(FIXTURES / "sample_api_before.ts")])
    new_data = run_json([sys.executable, str(SCRIPT_DIR / "extract_api.py"), str(FIXTURES / "sample_api_after.ts")])
    with tempfile.TemporaryDirectory() as td:
        old_p = Path(td) / "old.json"
        new_p = Path(td) / "new.json"
        old_p.write_text(json.dumps(old_data), encoding="utf-8")
        new_p.write_text(json.dumps(new_data), encoding="utf-8")
        cmp_data = run_json([
            sys.executable, str(SCRIPT_DIR / "compare_surface.py"),
            "--old-json", str(old_p), "--new-json", str(new_p),
        ])
    check("TS changes detected", len(cmp_data.get("changes", [])) > 0)


def test_compare_false_rename_neighbor() -> None:
    print("\n[compare false rename neighbor]")
    old_src = """
def get_user(id):
    return id

def ping():
    return "pong"
"""
    new_src = """
def list_users(page):
    return [page]

def ping():
    return "pong"
"""
    with tempfile.TemporaryDirectory() as td:
        old_json_in = Path(td) / "old_in.json"
        new_json_in = Path(td) / "new_in.json"
        old_json = Path(td) / "old.json"
        new_json = Path(td) / "new.json"
        old_json_in.write_text(json.dumps({"demo.py": old_src}), encoding="utf-8")
        new_json_in.write_text(json.dumps({"demo.py": new_src}), encoding="utf-8")
        old_data = run_json([
            sys.executable, str(SCRIPT_DIR / "extract_api.py"),
            "--json-input", str(old_json_in),
        ])
        new_data = run_json([
            sys.executable, str(SCRIPT_DIR / "extract_api.py"),
            "--json-input", str(new_json_in),
        ])
        old_json.write_text(json.dumps(old_data), encoding="utf-8")
        new_json.write_text(json.dumps(new_data), encoding="utf-8")
        cmp_data = run_json([
            sys.executable, str(SCRIPT_DIR / "compare_surface.py"),
            "--old-json", str(old_json), "--new-json", str(new_json),
        ])
    changes = cmp_data.get("changes", [])
    change_types = {c.get("change_type") for c in changes}
    check("distinct remove and add (not false rename)", "removed" in change_types and "added" in change_types)
    check("no spurious rename pair", "renamed" not in change_types)


def test_render() -> None:
    print("\n[render_changelog]")
    old_data = run_json([sys.executable, str(SCRIPT_DIR / "extract_api.py"), str(FIXTURES / "sample_api_before.py")])
    new_data = run_json([sys.executable, str(SCRIPT_DIR / "extract_api.py"), str(FIXTURES / "sample_api_after.py")])
    with tempfile.TemporaryDirectory() as td:
        old_p = Path(td) / "old.json"
        new_p = Path(td) / "new.json"
        cmp_p = Path(td) / "cmp.json"
        html_p = Path(td) / "out.html"
        md_p = Path(td) / "out.md"
        old_p.write_text(json.dumps(old_data), encoding="utf-8")
        new_p.write_text(json.dumps(new_data), encoding="utf-8")
        cmp_data = run_json([
            sys.executable, str(SCRIPT_DIR / "compare_surface.py"),
            "--old-json", str(old_p), "--new-json", str(new_p),
        ])
        cmp_p.write_text(json.dumps(cmp_data), encoding="utf-8")

        r1 = subprocess.run([
            sys.executable, str(SCRIPT_DIR / "render_changelog.py"),
            str(cmp_p), "--format", "html", "-o", str(html_p), "--title", "Test",
        ], capture_output=True, text=True)
        check("render HTML", r1.returncode == 0 and html_p.is_file())
        check("HTML has breaking badge", "breaking" in html_p.read_text(encoding="utf-8").lower())

        r2 = subprocess.run([
            sys.executable, str(SCRIPT_DIR / "render_changelog.py"),
            str(cmp_p), "--format", "md", "-o", str(md_p), "--title", "Test",
        ], capture_output=True, text=True)
        check("render MD", r2.returncode == 0 and md_p.is_file())
        check("MD has Breaking", "Breaking" in md_p.read_text(encoding="utf-8"))


def test_plain_migration() -> None:
    print("\n[plain_migration]")
    from plain_migration import enrich_change
    c = enrich_change({"change_type": "removed", "symbol": "get_user", "severity": "breaking"})
    check("plain_summary set", bool(c.get("plain_summary")))


def test_robustness() -> None:
    print("\n[robustness]")
    data = run_json([sys.executable, str(SCRIPT_DIR / "extract_api.py")])
    check("empty files no crash", "files" in data or "error" in data)

    data = run_json([sys.executable, str(SCRIPT_DIR / "compare_surface.py")])
    check("compare no files no crash", "changes" in data)

    bad = run_json([sys.executable, str(SCRIPT_DIR / "extract_api.py"), "/nonexistent/file.xyz"])
    check("unsupported ext handled", bool(bad.get("files")))


def test_openapi_diff() -> None:
    print("\n[openapi_diff]")
    data = run_json([
        sys.executable, str(SCRIPT_DIR / "openapi_diff.py"),
        "--old", str(FIXTURES / "openapi_before.json"),
        "--new", str(FIXTURES / "openapi_after.json"),
    ])
    changes = data.get("changes", [])
    check("openapi diff finds changes", len(changes) > 0)
    check("openapi has breaking", data.get("summary", {}).get("breaking", 0) > 0)
    paths = {c.get("path") for c in changes}
    check("detects v1 path removed", "/api/v1/users" in paths or any("v1" in str(c) for c in changes))


def test_openapi_diff_misses_schema_only_change() -> None:
    print("\n[openapi_diff schema blind spot]")
    old_spec = {
        "openapi": "3.0.0",
        "paths": {
            "/users": {
                "get": {
                    "responses": {
                        "200": {
                            "description": "ok",
                            "content": {
                                "application/json": {
                                    "schema": {"type": "integer"}
                                }
                            },
                        }
                    }
                }
            }
        },
    }
    new_spec = {
        "openapi": "3.0.0",
        "paths": {
            "/users": {
                "get": {
                    "responses": {
                        "200": {
                            "description": "ok",
                            "content": {
                                "application/json": {
                                    "schema": {"type": "string"}
                                }
                            },
                        }
                    }
                }
            }
        },
    }
    with tempfile.TemporaryDirectory() as td:
        old_p = Path(td) / "old.json"
        new_p = Path(td) / "new.json"
        old_p.write_text(json.dumps(old_spec), encoding="utf-8")
        new_p.write_text(json.dumps(new_spec), encoding="utf-8")
        data = run_json([
            sys.executable, str(SCRIPT_DIR / "openapi_diff.py"),
            "--old", str(old_p), "--new", str(new_p),
        ])
    check("schema-only response drift detected", len(data.get("changes", [])) > 0)
    check("schema drift is breaking", data.get("summary", {}).get("breaking", 0) > 0)


def test_openapi_diff_misses_request_body_ref_change() -> None:
    print("\n[openapi_diff request body ref blind spot]")
    old_spec = {
        "openapi": "3.0.0",
        "paths": {
            "/orders": {
                "post": {
                    "requestBody": {
                        "required": True,
                        "content": {
                            "application/json": {
                                "schema": {"$ref": "#/components/schemas/CreateOrderV1"}
                            }
                        },
                    },
                    "responses": {"200": {"description": "ok"}},
                }
            }
        },
        "components": {
            "schemas": {
                "CreateOrderV1": {"type": "object", "required": ["id"], "properties": {"id": {"type": "integer"}}}
            }
        },
    }
    new_spec = {
        "openapi": "3.0.0",
        "paths": {
            "/orders": {
                "post": {
                    "requestBody": {
                        "required": True,
                        "content": {
                            "application/json": {
                                "schema": {"$ref": "#/components/schemas/CreateOrderV2"}
                            }
                        },
                    },
                    "responses": {"200": {"description": "ok"}},
                }
            }
        },
        "components": {
            "schemas": {
                "CreateOrderV2": {"type": "object", "required": ["id", "tenant"], "properties": {"id": {"type": "integer"}, "tenant": {"type": "string"}}}
            }
        },
    }
    with tempfile.TemporaryDirectory() as td:
        old_p = Path(td) / "old.json"
        new_p = Path(td) / "new.json"
        old_p.write_text(json.dumps(old_spec), encoding="utf-8")
        new_p.write_text(json.dumps(new_spec), encoding="utf-8")
        data = run_json([
            sys.executable, str(SCRIPT_DIR / "openapi_diff.py"),
            "--old", str(old_p), "--new", str(new_p),
        ])
    check("requestBody ref drift detected", len(data.get("changes", [])) > 0)
    check("requestBody ref drift is breaking", data.get("summary", {}).get("breaking", 0) > 0)


def test_semver_advise() -> None:
    print("\n[semver_advise]")
    old_data = run_json([sys.executable, str(SCRIPT_DIR / "extract_api.py"), str(FIXTURES / "sample_api_before.py")])
    new_data = run_json([sys.executable, str(SCRIPT_DIR / "extract_api.py"), str(FIXTURES / "sample_api_after.py")])
    with tempfile.TemporaryDirectory() as td:
        old_p, new_p, cmp_p = Path(td) / "o.json", Path(td) / "n.json", Path(td) / "c.json"
        old_p.write_text(json.dumps(old_data), encoding="utf-8")
        new_p.write_text(json.dumps(new_data), encoding="utf-8")
        cmp_data = run_json([
            sys.executable, str(SCRIPT_DIR / "compare_surface.py"),
            "--old-json", str(old_p), "--new-json", str(new_p),
        ])
        cmp_p.write_text(json.dumps(cmp_data), encoding="utf-8")
        advice = run_json([
            sys.executable, str(SCRIPT_DIR / "semver_advise.py"), str(cmp_p),
            "--cwd", str(FIXTURES / "monorepo"), "--current-version", "1.2.3",
        ])
    check("semver recommends major for breaking", advice.get("recommended_bump") == "major")
    check("semver suggests next version", advice.get("suggested_version") == "2.0.0")


def test_semver_advise_ignores_openapi_compatible_additions() -> None:
    print("\n[semver_advise openapi compatible blind spot]")
    payload = {
        "changes": [],
        "openapi": {"summary": {"total": 1, "breaking": 0, "compatible": 1}},
    }
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "input.json"
        p.write_text(json.dumps(payload), encoding="utf-8")
        advice = run_json([
            sys.executable, str(SCRIPT_DIR / "semver_advise.py"), str(p),
            "--current-version", "1.2.3",
        ])
    check("openapi-only compatible additions suggest minor", advice.get("recommended_bump") == "minor")
    check("openapi minor suggests next version", advice.get("suggested_version") == "1.3.0")


def test_monorepo_impact_false_positive_same_symbol_name() -> None:
    print("\n[monorepo_impact same symbol false positive]")
    payload = {
        "changes": [{
            "symbol": "getUser", "severity": "breaking", "change_type": "removed",
            "file": "packages/core-api/index.ts",
        }]
    }
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        (root / "pnpm-workspace.yaml").write_text("packages:\n  - packages/*\n  - apps/*\n", encoding="utf-8")
        (root / "package.json").write_text('{"name":"demo","version":"1.0.0"}', encoding="utf-8")
        (root / "packages" / "core-api").mkdir(parents=True, exist_ok=True)
        (root / "packages" / "shared-utils").mkdir(parents=True, exist_ok=True)
        (root / "apps" / "web-app").mkdir(parents=True, exist_ok=True)
        (root / "packages" / "shared-utils" / "index.ts").write_text(
            "export function getUser() { return 'shared'; }\n", encoding="utf-8"
        )
        (root / "apps" / "web-app" / "main.ts").write_text(
            'import { getUser } from "@shared/utils";\nconsole.log(getUser());\n', encoding="utf-8"
        )
        p = root / "c.json"
        p.write_text(json.dumps(payload), encoding="utf-8")
        data = run_json([
            sys.executable, str(SCRIPT_DIR / "monorepo_impact.py"), str(p),
            "--cwd", str(root),
        ])
    impacts = data.get("impacts", [])
    check("same-name import from unrelated package not flagged", len(impacts) == 0)


def test_git_changed_files_misses_untracked_api_file() -> None:
    print("\n[git_files untracked blind spot]")
    if shutil.which("git") is None:
        check("git unavailable, skip untracked blind spot", True)
        return
    from git_files import collect_git_changed_files

    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        subprocess.run(["git", "init"], cwd=str(root), check=True, capture_output=True, text=True)
        subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=str(root), check=True, capture_output=True, text=True)
        subprocess.run(["git", "config", "user.name", "Test User"], cwd=str(root), check=True, capture_output=True, text=True)
        tracked = root / "api.py"
        tracked.write_text("def stable_api():\n    return 1\n", encoding="utf-8")
        subprocess.run(["git", "add", "api.py"], cwd=str(root), check=True, capture_output=True, text=True)
        subprocess.run(["git", "commit", "-m", "init"], cwd=str(root), check=True, capture_output=True, text=True)
        (root / "new_api.py").write_text("def new_public_api():\n    return 2\n", encoding="utf-8")
        paths, err = collect_git_changed_files("HEAD", root)
    check("collect_git_changed_files includes untracked source file", "new_api.py" in paths and err is None)


def test_monorepo_impact() -> None:
    print("\n[monorepo_impact]")
    payload = {
        "changes": [{
            "symbol": "getUser", "severity": "breaking", "change_type": "removed",
            "file": "packages/core-api/index.ts",
        }]
    }
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "c.json"
        p.write_text(json.dumps(payload), encoding="utf-8")
        data = run_json([
            sys.executable, str(SCRIPT_DIR / "monorepo_impact.py"), str(p),
            "--cwd", str(FIXTURES / "monorepo"),
        ])
    check("detects monorepo", data.get("is_monorepo"))
    impacts = data.get("impacts", [])
    check("finds cross-package import", len(impacts) > 0)
    pkgs = {i.get("package") for i in impacts}
    check("impact in web-app", any("web-app" in p for p in pkgs))


def test_doc_pipeline_skips_enrich_stage() -> None:
    print("\n[doc_pipeline skips enrich stage]")
    if shutil.which("git") is None:
        check("git unavailable, skip doc pipeline blind spot", True)
        return
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        subprocess.run(["git", "init"], cwd=str(root), check=True, capture_output=True, text=True)
        subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=str(root), check=True, capture_output=True, text=True)
        subprocess.run(["git", "config", "user.name", "Test User"], cwd=str(root), check=True, capture_output=True, text=True)
        api = root / "api.py"
        api.write_text("def get_user(id):\n    return id\n", encoding="utf-8")
        subprocess.run(["git", "add", "api.py"], cwd=str(root), check=True, capture_output=True, text=True)
        subprocess.run(["git", "commit", "-m", "init"], cwd=str(root), check=True, capture_output=True, text=True)
        api.write_text("def get_user(id, tenant):\n    return id, tenant\n", encoding="utf-8")
        out = root / "out.md"
        proc = subprocess.run([
            sys.executable, str(SCRIPT_DIR / "doc_pipeline.py"),
            "--files", str(api), "--since", "HEAD", "--cwd", str(root),
            "--profile", "expert", "--output", str(out), "--title", "demo",
        ], capture_output=True, text=True, timeout=120, cwd=str(SKILL_ROOT))
        text = out.read_text(encoding="utf-8") if out.exists() else ""
    check("doc_pipeline runs", proc.returncode == 0, proc.stderr)
    check("doc_pipeline output includes semver block", "Semver" in text)


def test_pack_submit_misses_secret_in_pyproject() -> None:
    print("\n[pack_submit secret scan blind spot]")
    from pack_submit import collect_files, scan_secrets

    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        fake_secret = "sk-" + "abcdefghijklmnopqrstuvwxyz" + "123456"
        (root / "pyproject.toml").write_text(
            f"[tool.demo]\ntoken = '{fake_secret}'\n",
            encoding="utf-8",
        )
        files = collect_files(root)
        errors = scan_secrets(files, root)
    check("secret in pyproject.toml detected", len(errors) > 0)


def test_report_enrich() -> None:
    print("\n[report_enrich]")
    payload = {"changes": [{"symbol": "x", "severity": "breaking", "change_type": "removed", "file": "a.py"}], "summary": {"total": 1, "breaking": 1, "compatible": 0}}
    with tempfile.TemporaryDirectory() as td:
        inp = Path(td) / "in.json"
        out = Path(td) / "out.json"
        inp.write_text(json.dumps(payload), encoding="utf-8")
        proc = subprocess.run([
            sys.executable, str(SCRIPT_DIR / "report_enrich.py"), str(inp),
            "--output", str(out), "--cwd", str(FIXTURES / "monorepo"),
            "--openapi-old", str(FIXTURES / "openapi_before.json"),
            "--openapi-new", str(FIXTURES / "openapi_after.json"),
            "--skip-monorepo",
        ], capture_output=True, text=True, timeout=60)
        check("report_enrich runs", proc.returncode == 0, proc.stderr)
        enriched = json.loads(out.read_text(encoding="utf-8"))
    check("has semver block", "semver" in enriched)
    check("has openapi block", "openapi" in enriched)
    check("merged openapi into changes", any(c.get("kind") == "openapi" for c in enriched.get("changes", [])))


def test_render_enriched() -> None:
    print("\n[render enriched HTML]")
    payload = {
        "changes": [], "summary": {"total": 0, "breaking": 0, "compatible": 0},
        "semver": {"recommended_bump": "major", "reason": "test", "action": "act", "suggested_version": "2.0.0"},
    }
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "e.json"
        html_p = Path(td) / "out.html"
        p.write_text(json.dumps(payload), encoding="utf-8")
        subprocess.run([
            sys.executable, str(SCRIPT_DIR / "render_changelog.py"),
            str(p), "--format", "html", "-o", str(html_p),
        ], check=True)
        text = html_p.read_text(encoding="utf-8")
    check("HTML shows semver banner", "Semver" in text and "2.0.0" in text)


def test_extract_ts_default_export_name() -> None:
    print("\n[extract TS default export name]")
    src = "export default function createUser() { return 1; }\n"
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "api.ts"
        p.write_text(src, encoding="utf-8")
        data = run_json([sys.executable, str(SCRIPT_DIR / "extract_api.py"), str(p)])
    names = {s["name"] for s in data["files"][0].get("symbols", [])}
    kinds = {s["name"]: s["kind"] for s in data["files"][0].get("symbols", [])}
    check("default export captures function name", "createUser" in names)
    check("default export kind tagged", kinds.get("createUser") == "default_export")


def test_compare_default_export_breaking() -> None:
    print("\n[compare default export breaking]")
    old_src = "export default function createUser() { return 1; }\n"
    new_src = "export default function createUser(id: string) { return id; }\n"
    with tempfile.TemporaryDirectory() as td:
        old_in, new_in = Path(td) / "a.json", Path(td) / "b.json"
        old_in.write_text(json.dumps({"api.ts": old_src}), encoding="utf-8")
        new_in.write_text(json.dumps({"api.ts": new_src}), encoding="utf-8")
        old_data = run_json([sys.executable, str(SCRIPT_DIR / "extract_api.py"), "--json-input", str(old_in)])
        new_data = run_json([sys.executable, str(SCRIPT_DIR / "extract_api.py"), "--json-input", str(new_in)])
        old_p, new_p = Path(td) / "o.json", Path(td) / "n.json"
        old_p.write_text(json.dumps(old_data), encoding="utf-8")
        new_p.write_text(json.dumps(new_data), encoding="utf-8")
        cmp_data = run_json([
            sys.executable, str(SCRIPT_DIR / "compare_surface.py"),
            "--old-json", str(old_p), "--new-json", str(new_p),
        ])
    changes = cmp_data.get("changes", [])
    check("default export signature change detected", any(c.get("symbol") == "createUser" for c in changes))
    check("default export param add is breaking", any(c.get("severity") == "breaking" for c in changes))


def test_compare_python_kwonly_param() -> None:
    print("\n[compare python kw-only param]")
    old_src = "def api(a, *, tenant):\n    return a\n"
    new_src = "def api(a, *, tenant, region):\n    return a\n"
    with tempfile.TemporaryDirectory() as td:
        old_in, new_in = Path(td) / "a.json", Path(td) / "b.json"
        old_in.write_text(json.dumps({"api.py": old_src}), encoding="utf-8")
        new_in.write_text(json.dumps({"api.py": new_src}), encoding="utf-8")
        old_data = run_json([sys.executable, str(SCRIPT_DIR / "extract_api.py"), "--json-input", str(old_in)])
        new_data = run_json([sys.executable, str(SCRIPT_DIR / "extract_api.py"), "--json-input", str(new_in)])
        old_p, new_p = Path(td) / "o.json", Path(td) / "n.json"
        old_p.write_text(json.dumps(old_data), encoding="utf-8")
        new_p.write_text(json.dumps(new_data), encoding="utf-8")
        cmp_data = run_json([
            sys.executable, str(SCRIPT_DIR / "compare_surface.py"),
            "--old-json", str(old_p), "--new-json", str(new_p),
        ])
    changes = cmp_data.get("changes", [])
    check("kw-only param addition detected", any(c.get("change_type") == "modified" for c in changes))
    check("kw-only param addition is breaking", any(c.get("severity") == "breaking" for c in changes))


def test_openapi_diff_enum_drift() -> None:
    print("\n[openapi_diff enum drift]")
    old_spec = {
        "openapi": "3.0.0",
        "paths": {
            "/status": {
                "get": {
                    "responses": {
                        "200": {
                            "description": "ok",
                            "content": {
                                "application/json": {
                                    "schema": {"type": "string", "enum": ["draft", "published"]}
                                }
                            },
                        }
                    }
                }
            }
        },
    }
    new_spec = {
        "openapi": "3.0.0",
        "paths": {
            "/status": {
                "get": {
                    "responses": {
                        "200": {
                            "description": "ok",
                            "content": {
                                "application/json": {
                                    "schema": {"type": "string", "enum": ["draft", "archived"]}
                                }
                            },
                        }
                    }
                }
            }
        },
    }
    with tempfile.TemporaryDirectory() as td:
        old_p = Path(td) / "old.json"
        new_p = Path(td) / "new.json"
        old_p.write_text(json.dumps(old_spec), encoding="utf-8")
        new_p.write_text(json.dumps(new_spec), encoding="utf-8")
        data = run_json([
            sys.executable, str(SCRIPT_DIR / "openapi_diff.py"),
            "--old", str(old_p), "--new", str(new_p),
        ])
    check("enum value drift detected", len(data.get("changes", [])) > 0)
    check("enum drift is breaking", data.get("summary", {}).get("breaking", 0) > 0)


def test_pack_submit_detects_package_json_secret() -> None:
    print("\n[pack_submit package.json secret]")
    from pack_submit import collect_files, scan_secrets

    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        fake_secret = "sk-" + "abcdefghijklmnopqrstuvwxyz" + "123456"
        (root / "package.json").write_text(
            json.dumps({"name": "demo", "config": {"apiKey": fake_secret}}),
            encoding="utf-8",
        )
        files = collect_files(root)
        errors = scan_secrets(files, root)
    check("secret in package.json detected", len(errors) > 0)


def test_compare_optional_default_compatible() -> None:
    print("\n[compare optional default compatible]")
    cmp_data = compare_sources(
        "def api(a):\n    return a\n",
        "def api(a, b=1):\n    return a, b\n",
    )
    changes = cmp_data.get("changes", [])
    check("optional default param detected", any(c.get("change_type") == "modified" for c in changes))
    check("optional default param is compatible", all(c.get("severity") != "breaking" for c in changes))


def test_compare_varargs_kwargs_compatible() -> None:
    print("\n[compare varargs kwargs compatible]")
    cmp_data = compare_sources(
        "def api(a, *args):\n    return a\n",
        "def api(a, *args, **kwargs):\n    return a\n",
    )
    changes = cmp_data.get("changes", [])
    check("kwargs addition detected", any(c.get("change_type") == "modified" for c in changes))
    check("kwargs addition is compatible", all(c.get("severity") != "breaking" for c in changes))


def test_extract_ts_re_export() -> None:
    print("\n[extract TS re-export]")
    src = "export { getUser, listUsers as list } from './legacy';\nexport * from './utils';\n"
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "index.ts"
        p.write_text(src, encoding="utf-8")
        data = run_json([sys.executable, str(SCRIPT_DIR / "extract_api.py"), str(p)])
    syms = data["files"][0].get("symbols", []) if data.get("files") else []
    by_name = {s["name"]: s for s in syms}
    check("re-export getUser found", "getUser" in by_name)
    check("re-export getUser kind", by_name.get("getUser", {}).get("kind") == "re_export")
    check("re-export alias list found", "list" in by_name)
    check("re-export star found", any(s.get("name") == "*" and s.get("kind") == "re_export" for s in syms))


def test_compare_ts_re_export_source_change() -> None:
    print("\n[compare TS re-export source change]")
    cmp_data = compare_sources(
        "export { getUser } from './legacy';\n",
        "export { getUser } from './v2';\n",
        filename="index.ts",
    )
    changes = cmp_data.get("changes", [])
    check("re-export source change detected", any(
        c.get("symbol") == "getUser" and c.get("change_type") == "modified" for c in changes
    ))
    check("re-export source change is breaking", any(
        c.get("symbol") == "getUser" and c.get("severity") == "breaking" for c in changes
    ))


def test_compare_ts_re_export_removed() -> None:
    print("\n[compare TS re-export removed]")
    cmp_data = compare_sources(
        "export { getUser } from './legacy';\n",
        "",
        filename="index.ts",
    )
    changes = cmp_data.get("changes", [])
    check("re-export removal detected", any(
        c.get("symbol") == "getUser" and c.get("change_type") == "removed" for c in changes
    ))
    check("re-export removal is breaking", any(
        c.get("symbol") == "getUser" and c.get("severity") == "breaking" for c in changes
    ))


def test_compare_ts_re_export_added() -> None:
    print("\n[compare TS re-export added]")
    cmp_data = compare_sources(
        "",
        "export { getUser } from './legacy';\n",
        filename="index.ts",
    )
    changes = cmp_data.get("changes", [])
    check("re-export addition detected", any(
        c.get("symbol") == "getUser" and c.get("change_type") == "added" for c in changes
    ))
    check("re-export addition is compatible", any(
        c.get("symbol") == "getUser" and c.get("severity") == "compatible" for c in changes
    ))


def test_openapi_http_method_swap() -> None:
    print("\n[openapi_diff HTTP method swap]")
    old_spec = {
        "openapi": "3.0.0",
        "paths": {"/items": {"get": {"responses": {"200": {"description": "ok"}}}}},
    }
    new_spec = {
        "openapi": "3.0.0",
        "paths": {"/items": {"post": {"responses": {"200": {"description": "ok"}}}}},
    }
    with tempfile.TemporaryDirectory() as td:
        old_p = Path(td) / "old.json"
        new_p = Path(td) / "new.json"
        old_p.write_text(json.dumps(old_spec), encoding="utf-8")
        new_p.write_text(json.dumps(new_spec), encoding="utf-8")
        data = run_json([
            sys.executable, str(SCRIPT_DIR / "openapi_diff.py"),
            "--old", str(old_p), "--new", str(new_p),
        ])
    check("method swap emits changes", len(data.get("changes", [])) >= 2)
    check("method swap has breaking", data.get("summary", {}).get("breaking", 0) > 0)


def test_report_enrich_openapi_only_breaking_semver() -> None:
    print("\n[report_enrich openapi-only semver]")
    payload = {"changes": [], "summary": {"total": 0, "breaking": 0, "compatible": 0}}
    with tempfile.TemporaryDirectory() as td:
        inp = Path(td) / "in.json"
        out = Path(td) / "out.json"
        inp.write_text(json.dumps(payload), encoding="utf-8")
        proc = subprocess.run([
            sys.executable, str(SCRIPT_DIR / "report_enrich.py"), str(inp),
            "--output", str(out), "--cwd", str(FIXTURES / "monorepo"),
            "--openapi-old", str(FIXTURES / "openapi_before.json"),
            "--openapi-new", str(FIXTURES / "openapi_after.json"),
            "--skip-monorepo",
        ], capture_output=True, text=True, timeout=60)
        check("report_enrich openapi-only runs", proc.returncode == 0, proc.stderr)
        enriched = json.loads(out.read_text(encoding="utf-8"))
    check("openapi-only breaking suggests major", enriched.get("semver", {}).get("recommended_bump") == "major")


def test_openapi_deep_response_ref() -> None:
    print("\n[openapi_diff deep response ref]")
    old_p = FIXTURES / "openapi" / "case02_deep_response_ref_before.json"
    new_p = FIXTURES / "openapi" / "case02_deep_response_ref_after.json"
    data = run_json([
        sys.executable, str(SCRIPT_DIR / "openapi_diff.py"),
        "--old", str(old_p), "--new", str(new_p),
    ])
    check("deep response ref drift detected", len(data.get("changes", [])) > 0)
    check("deep response ref drift is breaking", data.get("summary", {}).get("breaking", 0) > 0)


def test_compare_bulk_rename() -> None:
    print("\n[compare surface bulk rename]")
    old_p = FIXTURES / "surface" / "case01_bulk_rename_before.ts"
    new_p = FIXTURES / "surface" / "case01_bulk_rename_after.ts"
    old_data = run_json([sys.executable, str(SCRIPT_DIR / "extract_api.py"), str(old_p)])
    new_data = run_json([sys.executable, str(SCRIPT_DIR / "extract_api.py"), str(new_p)])
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        old_j, new_j = root / "old.json", root / "new.json"
        old_j.write_text(json.dumps(old_data), encoding="utf-8")
        new_j.write_text(json.dumps(new_data), encoding="utf-8")
        cmp_data = run_json([
            sys.executable, str(SCRIPT_DIR / "compare_surface.py"),
            "--old-json", str(old_j), "--new-json", str(new_j),
        ])
    changes = cmp_data.get("changes", [])
    renames = sum(1 for c in changes if c.get("change_type") == "renamed")
    check("bulk rename detects renamed pairs", renames >= 2, f"renames={renames}")
    check("bulk rename keeps real addition", any(c.get("symbol") == "preloadUser" for c in changes))


def test_pack_submit_detects_ini_cfg_secret() -> None:
    print("\n[pack_submit ini/cfg secret]")
    from pack_submit import collect_files, scan_secrets

    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        fake_ghp = "ghp_" + "abcdefghijklmnopqrstuvwxyz123456"
        fake_akia = "AKIA" + "1234567890ABCDEF"
        (root / "settings.ini").write_text(
            f"[auth]\napi_key={fake_ghp}\n",
            encoding="utf-8",
        )
        (root / "app.cfg").write_text(
            f"[service]\nsecret={fake_akia}\n",
            encoding="utf-8",
        )
        files = collect_files(root)
        errors = scan_secrets(files, root)
    check("secret in settings.ini detected", any("settings.ini" in e for e in errors))
    check("secret in app.cfg detected", any("app.cfg" in e for e in errors))


def test_validate_skill_rejects_bad_frontmatter_types() -> None:
    print("\n[validate_skill frontmatter types]")
    proc = subprocess.run(
        [sys.executable, str(SCRIPT_DIR / "validate_skill.py"),
         str(FIXTURES / "validate" / "case01_frontmatter_types")],
        capture_output=True, text=True,
    )
    check("invalid frontmatter types rejected", proc.returncode != 0, proc.stdout + proc.stderr)


def test_report_enrich_idempotent() -> None:
    print("\n[report_enrich idempotency]")
    inp = FIXTURES / "report" / "case01_enrich_idempotency_input.json"
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "out.json"
        proc = subprocess.run([
            sys.executable, str(SCRIPT_DIR / "report_enrich.py"), str(inp),
            "--output", str(out), "--cwd", str(FIXTURES / "monorepo"),
            "--skip-monorepo",
        ], capture_output=True, text=True, timeout=60)
        check("report_enrich idempotent run", proc.returncode == 0, proc.stderr)
        enriched = json.loads(out.read_text(encoding="utf-8"))
    openapi_rows = [c for c in enriched.get("changes", []) if c.get("kind") == "openapi"]
    check("no duplicate openapi rows", len(openapi_rows) == 1, f"rows={len(openapi_rows)}")
    check("summary total unchanged", enriched.get("summary", {}).get("total") == 2)


def test_semver_no_double_count_openapi() -> None:
    print("\n[semver_advise openapi double count]")
    inp = FIXTURES / "report" / "case02_semver_double_count_input.json"
    data = run_json([sys.executable, str(SCRIPT_DIR / "semver_advise.py"), str(inp)])
    stats = data.get("stats", {})
    check("compatible not double counted", stats.get("compatible", 99) == 1, str(stats))


def test_expert_changelog_breaking_only_md() -> None:
    print("\n[expert_changelog breaking-only markdown]")
    inp = FIXTURES / "pipeline" / "case01_breaking_only_input.json"
    with tempfile.TemporaryDirectory() as td:
        td_path = Path(td)
        data_path = td_path / "data.json"
        data_path.write_text(inp.read_text(encoding="utf-8"), encoding="utf-8")
        md_out = td_path / "out.md"
        subprocess.run([
            sys.executable, str(SCRIPT_DIR / "render_changelog.py"),
            str(data_path), "--format", "md", "-o", str(md_out),
            "--title", "test",
        ], check=True, timeout=60)
        # simulate expert --breaking-only filter before render
        data = json.loads(data_path.read_text(encoding="utf-8"))
        breaking = [c for c in data.get("changes", []) if c.get("severity") == "breaking"]
        data["changes"] = breaking
        filtered_md = td_path / "filtered.md"
        filtered_path = td_path / "filtered.json"
        filtered_path.write_text(json.dumps(data), encoding="utf-8")
        subprocess.run([
            sys.executable, str(SCRIPT_DIR / "render_changelog.py"),
            str(filtered_path), "--format", "md", "-o", str(filtered_md),
            "--title", "test",
        ], check=True, timeout=60)
        full_text = md_out.read_text(encoding="utf-8")
        filtered_text = filtered_md.read_text(encoding="utf-8")
    check("full md includes compatible section", "Compatible / Added" in full_text)
    check("breaking-only md excludes compatible symbol", "listUsers" not in filtered_text)
    check("breaking-only md keeps breaking symbol", "deleteUser" in filtered_text)


def test_openapi_oneof_branch_reduction() -> None:
    print("\n[openapi_diff oneOf branch reduction]")
    old_p = FIXTURES / "openapi" / "case03_oneof_branch_before.json"
    new_p = FIXTURES / "openapi" / "case03_oneof_branch_after.json"
    data = run_json([
        sys.executable, str(SCRIPT_DIR / "openapi_diff.py"),
        "--old", str(old_p), "--new", str(new_p),
    ])
    check("oneOf branch reduction detected", len(data.get("changes", [])) > 0)
    check("oneOf branch reduction is breaking", data.get("summary", {}).get("breaking", 0) > 0)
    changes = data.get("changes", [])
    check("oneOf change targets login endpoint", any("/auth/login" in c.get("path", "") for c in changes))


def test_compare_cross_file_rename() -> None:
    print("\n[compare cross-file rename]")
    old_p = FIXTURES / "rename" / "case01_file_symbol_before" / "src" / "user_api.ts"
    new_p = FIXTURES / "rename" / "case01_file_symbol_after" / "src" / "customer_api.ts"
    old_data = run_json([sys.executable, str(SCRIPT_DIR / "extract_api.py"), str(old_p)])
    new_data = run_json([sys.executable, str(SCRIPT_DIR / "extract_api.py"), str(new_p)])
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        old_j, new_j = root / "old.json", root / "new.json"
        old_j.write_text(json.dumps(old_data), encoding="utf-8")
        new_j.write_text(json.dumps(new_data), encoding="utf-8")
        cmp_data = run_json([
            sys.executable, str(SCRIPT_DIR / "compare_surface.py"),
            "--old-json", str(old_j), "--new-json", str(new_j),
        ])
    changes = cmp_data.get("changes", [])
    renames = [c for c in changes if c.get("change_type") == "renamed"]
    check("cross-file rename pairs detected", len(renames) >= 1, f"renames={len(renames)}")
    check("cross-file keeps real addition", any(c.get("symbol") == "preloadCustomer" for c in changes))
    check("cross-file pingUser unchanged", not any(
        c.get("symbol") == "pingUser" and c.get("change_type") != "renamed" for c in changes
    ))


def test_openapi_recursive_allof_drift() -> None:
    print("\n[openapi_diff recursive allOf drift]")
    old_p = FIXTURES / "openapi" / "case01_recursive_allof_before.json"
    new_p = FIXTURES / "openapi" / "case01_recursive_allof_after.json"
    data = run_json([
        sys.executable, str(SCRIPT_DIR / "openapi_diff.py"),
        "--old", str(old_p), "--new", str(new_p),
    ])
    check("recursive allOf drift detected", len(data.get("changes", [])) > 0)
    check("recursive allOf drift is breaking", data.get("summary", {}).get("breaking", 0) > 0)


def test_monorepo_symbol_collision_no_false_positive() -> None:
    print("\n[monorepo symbol collision]")
    sys.path.insert(0, str(SCRIPT_DIR))
    from monorepo_impact import analyze_impact

    root = FIXTURES / "projects" / "case02_symbol_collision_after"
    sales_change = [{
        "symbol": "getTicket",
        "file": "packages/sales-sdk/index.ts",
        "severity": "breaking",
        "change_type": "modified",
    }]
    support_change = [{
        "symbol": "getTicket",
        "file": "packages/support-sdk/index.ts",
        "severity": "breaking",
        "change_type": "modified",
    }]
    sales_result = analyze_impact(sales_change, root)
    support_result = analyze_impact(support_change, root)
    check("sales-sdk change does not flag portal", not any(
        "portal" in hit.package for hit in sales_result.impacts
    ), str([(h.package, h.symbol) for h in sales_result.impacts]))
    check("support-sdk change flags portal", any(
        hit.package == "apps/portal" and hit.symbol == "getTicket" for hit in support_result.impacts
    ))


def test_monorepo_reexport_chain_impact() -> None:
    print("\n[monorepo re-export chain impact]")
    sys.path.insert(0, str(SCRIPT_DIR))
    from monorepo_impact import analyze_impact

    root = FIXTURES / "projects" / "case01_reexport_chain_after"
    changes = [{
        "symbol": "getProfile",
        "file": "packages/domain-user/index.ts",
        "severity": "breaking",
        "change_type": "modified",
    }]
    result = analyze_impact(changes, root)
    check("reexport chain detects monorepo", result.is_monorepo)
    check("reexport chain finds admin-console impact", any(
        "admin-console" in hit.package for hit in result.impacts
    ), str([(h.package, h.file) for h in result.impacts]))
    check("reexport chain impact references getProfile", any(
        hit.symbol == "getProfile" for hit in result.impacts
    ))


def test_openapi_multi_spec_binding() -> None:
    print("\n[openapi multi-spec binding]")
    sys.path.insert(0, str(SCRIPT_DIR))
    from openapi_diff import find_spec_files

    cwd = FIXTURES / "projects" / "case03_multi_spec_binding_after"
    changes = [{"file": "services/payment/src/api.ts", "symbol": "createPayment"}]
    specs = find_spec_files(cwd, changes)
    check("binds payment spec", specs and "payment" in str(specs[0]))


def test_pack_submit() -> None:
    print("\n[pack_submit]")
    proc = subprocess.run(
        [sys.executable, str(SCRIPT_DIR / "pack_submit.py"), "--check-only"],
        capture_output=True, text=True, cwd=str(SKILL_ROOT),
    )
    check("pack check-only passes", proc.returncode == 0, proc.stdout + proc.stderr)


def main() -> int:
    global PASS, FAIL
    print("api-change-guide self_test")
    test_validate_skill()
    test_extract_api()
    test_extract_routes()
    test_compare_fixture()
    test_compare_ts()
    test_compare_false_rename_neighbor()
    test_extract_ts_default_export_name()
    test_compare_default_export_breaking()
    test_compare_python_kwonly_param()
    test_compare_optional_default_compatible()
    test_compare_varargs_kwargs_compatible()
    test_extract_ts_re_export()
    test_compare_ts_re_export_source_change()
    test_compare_ts_re_export_removed()
    test_compare_ts_re_export_added()
    test_render()
    test_plain_migration()
    test_robustness()
    test_openapi_diff()
    test_openapi_diff_misses_schema_only_change()
    test_openapi_diff_misses_request_body_ref_change()
    test_openapi_diff_enum_drift()
    test_openapi_http_method_swap()
    test_openapi_deep_response_ref()
    test_openapi_oneof_branch_reduction()
    test_openapi_recursive_allof_drift()
    test_compare_bulk_rename()
    test_compare_cross_file_rename()
    test_semver_advise()
    test_semver_advise_ignores_openapi_compatible_additions()
    test_monorepo_impact()
    test_monorepo_reexport_chain_impact()
    test_monorepo_symbol_collision_no_false_positive()
    test_monorepo_impact_false_positive_same_symbol_name()
    test_git_changed_files_misses_untracked_api_file()
    test_doc_pipeline_skips_enrich_stage()
    test_pack_submit_misses_secret_in_pyproject()
    test_pack_submit_detects_package_json_secret()
    test_pack_submit_detects_ini_cfg_secret()
    test_validate_skill_rejects_bad_frontmatter_types()
    test_report_enrich()
    test_report_enrich_idempotent()
    test_report_enrich_openapi_only_breaking_semver()
    test_semver_no_double_count_openapi()
    test_openapi_multi_spec_binding()
    test_expert_changelog_breaking_only_md()
    test_render_enriched()
    test_pack_submit()

    print(f"\n{'=' * 40}")
    print(f"Results: {PASS} passed, {FAIL} failed")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
