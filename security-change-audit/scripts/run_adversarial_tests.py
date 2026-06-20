#!/usr/bin/env python3
"""Run adversarial fixture expectations and report pass/fail."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ADV = ROOT / "fixtures" / "adversarial_cases"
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


def lines(data: dict) -> set[int]:
    return {int(f["line"]) for f in data.get("findings", [])}


def main() -> int:
    failures: list[str] = []
    passes: list[str] = []

    missed_expectations = {
        "missed_python_indirect.py": {"min_findings": 4, "rules": {"sql_injection", "ssrf", "jwt_weak", "command_injection"}},
        "missed_js_indirect.js": {"min_findings": 4, "rules": {"sql_injection", "ssrf", "xss", "command_injection"}},
        "missed_python_multiline.py": {"min_findings": 3, "rules": {"sql_injection", "ssrf", "insecure_deserialization", "command_injection"}},
        "missed_ts_wrapped.ts": {"min_findings": 4, "rules": {"sql_injection", "path_traversal", "ssrf", "xss", "command_injection"}},
        "missed_disguised_secrets.py": {"min_findings": 2, "rules": {"hardcoded_secret"}},
        "enterprise_missed_invoice_download.js": {"min_findings": 1, "rules": {"path_traversal"}},
        "enterprise_missed_password_fingerprint.py": {"min_findings": 1, "rules": {"weak_crypto"}},
        "enterprise_missed_partner_webhook.ts": {"min_findings": 1, "rules": {"ssrf"}},
        "enterprise_missed_powershell_job.py": {"min_findings": 1, "rules": {"command_injection"}},
        "enterprise_missed_yaml_alias.py": {"min_findings": 1, "rules": {"insecure_deserialization"}},
        "enterprise_missed_portal_template.ts": {"min_findings": 1, "rules": {"xss"}},
        "enterprise_missed_secret_split.py": {"min_findings": 1, "rules": {"hardcoded_secret"}},
        "enterprise_hard_s3_presign.ts": {"min_findings": 1, "rules": {"object_storage_exposure"}},
        "enterprise_hard_zip_slip.py": {"min_findings": 1, "rules": {"zip_slip"}},
        "enterprise_hard_bola_orders.py": {"min_findings": 1, "rules": {"bola_idor"}},
        "enterprise_hard_service_mesh_callback.ts": {"min_findings": 1, "rules": {"ssrf"}},
        "enterprise_hard_cmd_job.js": {"min_findings": 1, "rules": {"command_injection"}},
        "enterprise_v3_missed_bola_public_id.py": {"min_findings": 1, "rules": {"bola_idor"}},
        "enterprise_v3_missed_tar_extract.py": {"min_findings": 1, "rules": {"zip_slip"}},
        "enterprise_v3_missed_sdk_ssrf.ts": {"min_findings": 1, "rules": {"ssrf"}},
        "enterprise_v4_missed_approval_scope.py": {"min_findings": 1, "rules": {"bola_idor"}},
        "enterprise_v4_missed_report_scope_escape.ts": {"min_findings": 1, "rules": {"authz_scope_escape"}},
        "enterprise_v4_missed_cache_key_collision.py": {"min_findings": 1, "rules": {"cache_isolation"}},
        "enterprise_v4_missed_webhook_signature.py": {"min_findings": 1, "rules": {"webhook_auth_weak"}},
        "enterprise_v4_missed_search_dsl.py": {"min_findings": 1, "rules": {"search_dsl_exposure"}},
        "enterprise_v5_missed_delegate_approval.py": {"min_findings": 1, "rules": {"workflow_delegate_bypass"}},
        "enterprise_v5_missed_mask_bypass.ts": {"min_findings": 1, "rules": {"export_mask_bypass"}},
        "enterprise_v5_missed_mq_poison.py": {"min_findings": 1, "rules": {"mq_routing_poison"}},
        "enterprise_v5_missed_cache_warm_poison.py": {"min_findings": 1, "rules": {"cache_isolation"}},
        "enterprise_v5_missed_oidc_state.py": {"min_findings": 1, "rules": {"oidc_auth_weak"}},
        "enterprise_v6_missed_saml_assertion.py": {"min_findings": 1, "rules": {"saml_auth_weak"}},
        "enterprise_v6_missed_escalation_route.ts": {"min_findings": 1, "rules": {"workflow_escalation_bypass"}},
        "enterprise_v6_missed_template_var_injection.py": {"min_findings": 1, "rules": {"template_injection"}},
        "enterprise_v6_missed_aggregation_scope.py": {"min_findings": 1, "rules": {"aggregation_scope_escape"}},
        "enterprise_v6_missed_compensation_cross_tenant.py": {"min_findings": 1, "rules": {"cross_tenant_retry"}},
    }

    false_positive_expectations = {
        "false_positive_safe_js.js": {"max_findings": 0},
        "false_positive_safe_hash.py": {"max_findings": 0},
        "false_positive_env_example.py": {"max_findings": 0},
        "false_positive_safe_path.js": {"max_findings": 0},
        "enterprise_false_positive_order_filters.py": {"max_findings": 0},
        "enterprise_v3_false_positive_bola_guarded.py": {"max_findings": 0},
        "enterprise_v3_false_positive_object_store.ts": {"max_findings": 0},
    }

    for name, exp in missed_expectations.items():
        data = scan(ADV / name)
        found = rules(data)
        count = data["stats"]["total_findings"]
        ok = count >= exp["min_findings"] and exp["rules"].issubset(found)
        msg = f"{name}: findings={count} rules={sorted(found)}"
        if ok:
            passes.append(msg)
        else:
            failures.append(f"{msg} MISSING={sorted(exp['rules'] - found)}")

    for name, exp in false_positive_expectations.items():
        data = scan(ADV / name)
        count = data["stats"]["total_findings"]
        ok = count <= exp["max_findings"]
        msg = f"{name}: findings={count}"
        if ok:
            passes.append(msg)
        else:
            details = [(f["rule_id"], f["line"]) for f in data["findings"]]
            failures.append(f"{msg} UNEXPECTED={details}")

    after = scan(ADV / "diff_blindspot_after.py")
    if "sql_injection" in rules(after) and (6 in lines(after) or 7 in lines(after)):
        passes.append(f"diff_blindspot_after.py: taint lines {sorted(lines(after))}")
    else:
        failures.append(f"diff_blindspot_after.py: {rules(after)} lines={lines(after)}")

    ent_after = scan(ADV / "enterprise_diff_after.py")
    if "ssrf" in rules(ent_after) and (10 in lines(ent_after) or 5 in lines(ent_after)):
        passes.append(f"enterprise_diff_after.py: ssrf lines {sorted(lines(ent_after))}")
    else:
        failures.append(f"enterprise_diff_after.py: {rules(ent_after)} lines={lines(ent_after)}")

    print("=== adversarial test results ===")
    for p in passes:
        print(f"PASS {p}")
    for f in failures:
        print(f"FAIL {f}")
    print(f"\n{len(passes)} passed, {len(failures)} failed")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
