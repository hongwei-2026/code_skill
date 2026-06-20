#!/usr/bin/env python3
"""Run skill-breaker fixture expectations."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BRK = ROOT / "fixtures" / "skill_breaker_cases"
PY = sys.executable
ANALYZE = ROOT / "scripts" / "analyze_security.py"


def scan(path: Path) -> dict:
    proc = subprocess.run(
        [PY, str(ANALYZE), "--files", str(path), "--json"],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr or proc.stdout)
    return json.loads(proc.stdout)


def rules(data: dict) -> set[str]:
    return {f["rule_id"] for f in data.get("findings", [])}


def main() -> int:
    failures: list[str] = []
    passes: list[str] = []

    should_detect = {
        "breaker_missed_orm_raw.py": {"rules": {"sql_injection"}},
        "breaker_missed_ssrf_url_build.ts": {"rules": {"ssrf"}},
        "breaker_missed_jinja_ssti.py": {"rules": {"template_injection"}},
        "breaker_missed_graphql_injection.py": {"rules": {"graphql_injection"}},
        "breaker_missed_open_redirect.js": {"rules": {"open_redirect"}},
        "breaker_missed_ldap_filter.py": {"rules": {"ldap_injection"}},
        "breaker_missed_proto_merge.js": {"rules": {"prototype_pollution"}},
        "breaker_missed_bola_decoy_check.py": {"rules": {"bola_idor"}},
        # v2 — harder indirect / multiline patterns
        "breaker_v2_missed_xxe.py": {"rules": {"xxe"}},
        "breaker_v2_missed_nosql.py": {"rules": {"nosql_injection"}},
        "breaker_v2_missed_sql_execute_var.py": {"rules": {"sql_injection"}},
        "breaker_v2_missed_ssrf_new_url.ts": {"rules": {"ssrf"}},
        "breaker_v2_missed_header_redirect.js": {"rules": {"open_redirect"}},
        "breaker_v2_missed_lodash_merge.js": {"rules": {"prototype_pollution"}},
        "breaker_v2_missed_ejs_ssti.js": {"rules": {"template_injection"}},
        "breaker_v2_missed_react_xss.jsx": {"rules": {"xss"}},
        "breaker_v2_missed_bola_get_by_key.py": {"rules": {"bola_idor"}},
        "breaker_v2_missed_path_join_var.js": {"rules": {"path_traversal"}},
        "breaker_v2_missed_jwt_options.py": {"rules": {"jwt_weak"}},
        # v3 — enterprise edge cases / indirect sinks
        "breaker_v3_missed_cmd_list_inject.py": {"rules": {"command_injection"}},
        "breaker_v3_missed_urllib_ssrf.py": {"rules": {"ssrf"}},
        "breaker_v3_missed_axios_ssrf.js": {"rules": {"ssrf"}},
        "breaker_v3_missed_mako_ssti.py": {"rules": {"template_injection"}},
        "breaker_v3_missed_msgpack_deser.py": {"rules": {"insecure_deserialization"}},
        "breaker_v3_missed_mass_assign.py": {"rules": {"mass_assignment"}},
        "breaker_v3_missed_eval.py": {"rules": {"command_injection"}},
        "breaker_v3_missed_regex_user_input.js": {"rules": {"regex_user_input"}},
        "breaker_v3_missed_path_resolve.js": {"rules": {"path_traversal"}},
        "breaker_v3_missed_spread_merge.js": {"rules": {"prototype_pollution"}},
        "breaker_v3_missed_bola_share_token.py": {"rules": {"bola_idor"}},
        # v4 — misconfig / cross-function / reflected CORS
        "breaker_v4_missed_csrf_disabled.js": {"rules": {"csrf_misconfig"}},
        "breaker_v4_missed_log_injection.py": {"rules": {"log_injection"}},
        "breaker_v4_missed_cookie_insecure.js": {"rules": {"cookie_misconfig"}},
        "breaker_v4_missed_sql_helper.py": {"rules": {"sql_injection"}},
        "breaker_v4_missed_ssrf_follow_redirect.py": {"rules": {"ssrf"}},
        "breaker_v4_missed_dom_attr_xss.js": {"rules": {"xss"}},
        "breaker_v4_missed_jsonpickle_deser.py": {"rules": {"insecure_deserialization"}},
        "breaker_v4_missed_bola_comment.py": {"rules": {"bola_idor"}},
        "breaker_v4_missed_cors_reflect.js": {"rules": {"cors_reflect"}},
    }

    should_not_detect = {
        "breaker_false_positive_bcrypt_only.py": {"max_findings": 0},
        "breaker_false_positive_tenant_cache_alias.py": {"max_findings": 0},
        "breaker_false_positive_tar_basename.py": {"max_findings": 0},
        "breaker_v2_false_positive_redirect_allowlist.js": {"max_findings": 0},
        "breaker_v2_false_positive_argon2.py": {"max_findings": 0},
        "breaker_v2_false_positive_xxe_defused.py": {"max_findings": 0},
        "breaker_v2_false_positive_redirect_literal.js": {"max_findings": 0},
        "breaker_v2_false_positive_lodash_pick.js": {"max_findings": 0},
        "breaker_v3_false_positive_sqlalchemy_bind.py": {"max_findings": 0},
        "breaker_v3_false_positive_ssrf_hardcoded.ts": {"max_findings": 0},
        "breaker_v3_false_positive_zip_guard.py": {"max_findings": 0},
        "breaker_v3_false_positive_path_guard.js": {"max_findings": 0},
        "breaker_v4_false_positive_csrf_enabled.js": {"max_findings": 0},
        "breaker_v4_false_positive_log_repr.py": {"max_findings": 0},
        "breaker_v4_false_positive_cookie_secure.js": {"max_findings": 0},
        "breaker_v4_false_positive_cors_allowlist.js": {"max_findings": 0},
    }

    for name, exp in should_detect.items():
        data = scan(BRK / name)
        found = rules(data)
        ok = exp["rules"].issubset(found)
        msg = f"{name}: rules={sorted(found)}"
        if ok:
            passes.append(msg)
        else:
            failures.append(f"{msg} MISSING={sorted(exp['rules'] - found)}")

    for name, exp in should_not_detect.items():
        data = scan(BRK / name)
        count = data["stats"]["total_findings"]
        ok = count <= exp["max_findings"]
        msg = f"{name}: findings={count}"
        if ok:
            passes.append(msg)
        else:
            details = [(f["rule_id"], f["line"]) for f in data["findings"]]
            failures.append(f"{msg} UNEXPECTED={details}")

    print("=== skill breaker test results ===")
    for p in passes:
        print(f"PASS {p}")
    for f in failures:
        print(f"FAIL {f}")
    print(f"\n{len(passes)} passed, {len(failures)} failed")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
