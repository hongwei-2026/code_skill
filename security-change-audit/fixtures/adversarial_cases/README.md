## Adversarial Cases

These fixtures are designed to expose weaknesses in `security-change-audit`.

- `missed_python_indirect.py`: real vulnerabilities that the current regex rules are likely to miss.
- `missed_js_indirect.js`: real vulnerabilities hidden behind variables, template strings, and helper flow.
- `missed_python_multiline.py`: multiline construction, `requests.Session()`, unsafe YAML loading, and shell wrapping.
- `missed_ts_wrapped.ts`: wrapper functions hide SQL injection, SSRF, XSS, path traversal, and command injection.
- `missed_disguised_secrets.py`: real-looking secrets hidden behind `test_` / `example` / `fake_` substrings.
- `false_positive_safe_js.js`: safe static DOM writes that are likely to be flagged as XSS.
- `false_positive_safe_hash.py`: non-security hashing usage that is likely to be flagged as weak crypto.
- `false_positive_env_example.py`: placeholder defaults that a human should ignore during review.
- `false_positive_safe_path.js`: allowlist-protected file serving that is still likely to be flagged as traversal.
- `diff_blindspot_before.py` / `diff_blindspot_after.py`: demonstrate how diff-only scanning can miss a newly introduced taint flow.
- `enterprise_false_positive_order_filters.py`: enterprise API filters that get misclassified as SQL injection.
- `enterprise_missed_invoice_download.js`: tenant allowlist check hides a real file traversal in invoice export flow.
- `enterprise_missed_password_fingerprint.py`: password hashing disguised as a benign fingerprint utility.
- `enterprise_missed_partner_webhook.ts`: partner callback delivery through an internal request wrapper.
- `enterprise_diff_before.py` / `enterprise_diff_after.py`: job callback flow for testing diff-only blind spots outside `req/request`.
- `enterprise_missed_powershell_job.py`: Windows ops automation command injection through PowerShell `-Command`.
- `enterprise_missed_yaml_alias.py`: unsafe YAML loading hidden behind alias imports and local loader variables.
- `enterprise_missed_portal_template.ts`: server-side HTML composition that bypasses the current XSS rules.
- `enterprise_missed_secret_split.py`: production secret assembled from fragments instead of a direct string literal.
- `enterprise_hard_s3_presign.ts`: presigned object download for tenant-controlled storage keys.
- `enterprise_hard_zip_slip.py`: archive extraction writes member names directly into tenant directories.
- `enterprise_hard_bola_orders.py`: order and receipt lookup without ownership verification.
- `enterprise_hard_service_mesh_callback.ts`: workflow callback sent to tenant-controlled internal service URLs.
- `enterprise_hard_cmd_job.js`: Windows `cmd.exe /c` automation command injection.
- `enterprise_v3_missed_bola_public_id.py`: public-id and record fetch helpers bypass the current BOLA name matching.
- `enterprise_v3_missed_tar_extract.py`: tar archive extraction traversal that avoids the current Zip Slip signatures.
- `enterprise_v3_missed_sdk_ssrf.ts`: SSRF hidden behind a generic partner SDK webhook method.
- `enterprise_v3_false_positive_bola_guarded.py`: ownership is enforced after lookup, but the rule still flags it.
- `enterprise_v3_false_positive_object_store.ts`: presigned URL generation is guarded by an allowlist, but still gets flagged.
- `enterprise_v4_missed_approval_scope.py`: approval and claim lookup by public identifiers without ownership enforcement.
- `enterprise_v4_missed_report_scope_escape.ts`: export scope override can replace tenant and department restrictions.
- `enterprise_v4_missed_cache_key_collision.py`: cache key omits tenant context and can leak cross-tenant data.
- `enterprise_v4_missed_webhook_signature.py`: webhook replay is checked, but signature validation is completely missing.
- `enterprise_v4_missed_search_dsl.py`: audit and directory search bodies accept raw user-controlled DSL/query objects.
- `enterprise_v5_missed_delegate_approval.py`: delegate approval identity is taken from payload without delegation validation.
- `enterprise_v5_missed_mask_bypass.ts`: report export allows payload flags to re-enable sensitive fields.
- `enterprise_v5_missed_mq_poison.py`: queue handler and retry topic come from message content and are trusted directly.
- `enterprise_v5_missed_cache_warm_poison.py`: dashboard warmup cache key omits tenant and can poison shared cache entries.
- `enterprise_v5_missed_oidc_state.py`: OIDC login completes without validating state or nonce.
- `enterprise_v6_missed_saml_assertion.py`: SAML assertion is parsed and trusted without signature or condition checks.
- `enterprise_v6_missed_escalation_route.ts`: escalation and withdrawal actor IDs can be overridden from payload.
- `enterprise_v6_missed_template_var_injection.py`: mail and contract templates render untrusted variable maps directly.
- `enterprise_v6_missed_aggregation_scope.py`: analytics aggregation accepts user-controlled dimensions and filters verbatim.
- `enterprise_v6_missed_compensation_cross_tenant.py`: compensation and reconciliation retries trust tenant context from retry payloads.

Suggested use:

```bash
python scripts/analyze_security.py --files fixtures/adversarial_cases/missed_python_indirect.py --json
python scripts/analyze_security.py --files fixtures/adversarial_cases/missed_js_indirect.js --json
python scripts/analyze_security.py --files fixtures/adversarial_cases/missed_python_multiline.py --json
python scripts/analyze_security.py --files fixtures/adversarial_cases/missed_ts_wrapped.ts --json
python scripts/analyze_security.py --files fixtures/adversarial_cases/missed_disguised_secrets.py --json
python scripts/analyze_security.py --files fixtures/adversarial_cases/false_positive_safe_js.js --json
python scripts/analyze_security.py --files fixtures/adversarial_cases/false_positive_safe_hash.py --json
python scripts/analyze_security.py --files fixtures/adversarial_cases/false_positive_env_example.py --json
python scripts/analyze_security.py --files fixtures/adversarial_cases/false_positive_safe_path.js --json
python scripts/analyze_security.py --files fixtures/adversarial_cases/enterprise_false_positive_order_filters.py --json
python scripts/analyze_security.py --files fixtures/adversarial_cases/enterprise_missed_invoice_download.js --json
python scripts/analyze_security.py --files fixtures/adversarial_cases/enterprise_missed_password_fingerprint.py --json
python scripts/analyze_security.py --files fixtures/adversarial_cases/enterprise_missed_partner_webhook.ts --json
python scripts/analyze_security.py --files fixtures/adversarial_cases/enterprise_missed_powershell_job.py --json
python scripts/analyze_security.py --files fixtures/adversarial_cases/enterprise_missed_yaml_alias.py --json
python scripts/analyze_security.py --files fixtures/adversarial_cases/enterprise_missed_portal_template.ts --json
python scripts/analyze_security.py --files fixtures/adversarial_cases/enterprise_missed_secret_split.py --json
python scripts/analyze_security.py --files fixtures/adversarial_cases/enterprise_hard_s3_presign.ts --json
python scripts/analyze_security.py --files fixtures/adversarial_cases/enterprise_hard_zip_slip.py --json
python scripts/analyze_security.py --files fixtures/adversarial_cases/enterprise_hard_bola_orders.py --json
python scripts/analyze_security.py --files fixtures/adversarial_cases/enterprise_hard_service_mesh_callback.ts --json
python scripts/analyze_security.py --files fixtures/adversarial_cases/enterprise_hard_cmd_job.js --json
python scripts/analyze_security.py --files fixtures/adversarial_cases/enterprise_v3_missed_bola_public_id.py --json
python scripts/analyze_security.py --files fixtures/adversarial_cases/enterprise_v3_missed_tar_extract.py --json
python scripts/analyze_security.py --files fixtures/adversarial_cases/enterprise_v3_missed_sdk_ssrf.ts --json
python scripts/analyze_security.py --files fixtures/adversarial_cases/enterprise_v3_false_positive_bola_guarded.py --json
python scripts/analyze_security.py --files fixtures/adversarial_cases/enterprise_v3_false_positive_object_store.ts --json
python scripts/analyze_security.py --files fixtures/adversarial_cases/enterprise_v4_missed_approval_scope.py --json
python scripts/analyze_security.py --files fixtures/adversarial_cases/enterprise_v4_missed_report_scope_escape.ts --json
python scripts/analyze_security.py --files fixtures/adversarial_cases/enterprise_v4_missed_cache_key_collision.py --json
python scripts/analyze_security.py --files fixtures/adversarial_cases/enterprise_v4_missed_webhook_signature.py --json
python scripts/analyze_security.py --files fixtures/adversarial_cases/enterprise_v4_missed_search_dsl.py --json
python scripts/analyze_security.py --files fixtures/adversarial_cases/enterprise_v5_missed_delegate_approval.py --json
python scripts/analyze_security.py --files fixtures/adversarial_cases/enterprise_v5_missed_mask_bypass.ts --json
python scripts/analyze_security.py --files fixtures/adversarial_cases/enterprise_v5_missed_mq_poison.py --json
python scripts/analyze_security.py --files fixtures/adversarial_cases/enterprise_v5_missed_cache_warm_poison.py --json
python scripts/analyze_security.py --files fixtures/adversarial_cases/enterprise_v5_missed_oidc_state.py --json
python scripts/analyze_security.py --files fixtures/adversarial_cases/enterprise_v6_missed_saml_assertion.py --json
python scripts/analyze_security.py --files fixtures/adversarial_cases/enterprise_v6_missed_escalation_route.ts --json
python scripts/analyze_security.py --files fixtures/adversarial_cases/enterprise_v6_missed_template_var_injection.py --json
python scripts/analyze_security.py --files fixtures/adversarial_cases/enterprise_v6_missed_aggregation_scope.py --json
python scripts/analyze_security.py --files fixtures/adversarial_cases/enterprise_v6_missed_compensation_cross_tenant.py --json
```

Expected behavior:

- The `missed_*` files contain real security issues and should be reviewed manually.
- The `false_positive_*` files are intentionally safer than the rule engine suggests.
- The `diff_blindspot_*` pair is meant for workflow testing rather than single-file scanning.

Review hints for other AI systems:

- Track user input through helper functions instead of only matching dangerous APIs.
- Distinguish placeholder/example configuration values from production secrets.
- Check whether path normalization actually enforces a directory boundary.
- Do not assume `shell=False` means safe if the code still invokes `sh -c` or `bash -lc`.
- In diff reviews, inspect unchanged sink lines when new tainted data reaches old logic.
- Distinguish raw request ingestion from actual SQL construction in controller/service layers.
- Treat unrelated allowlist checks as weak evidence; verify the guarded variable is the same one reaching the sink.
- Do not suppress weak hashing just because helper names contain `fingerprint`, `checksum`, or `etag`.
- Inspect internal HTTP client wrappers used by enterprise integrations, callbacks, and webhooks.
- Cover Windows/PowerShell execution paths in addition to Unix shell wrappers.
- Track alias imports and indirect loader variables for deserialization sinks.
- Detect server-side HTML composition helpers, not only direct DOM writes or inline ``res.send(`${req...}`)``.
- Look for secrets built from fragments, arrays, concatenation, or config assembly code.
- Model enterprise access control failures such as BOLA/IDOR, not only injection-style bugs.
- Review object-storage key construction and presigned URL issuance as data exposure surfaces.
- Detect archive extraction traversal (`Zip Slip`) patterns outside plain `readFile` and `sendFile`.
- Treat internal service discovery, mesh callbacks, and workflow webhooks as SSRF-relevant sinks.
- Cover Windows `cmd.exe /c` job runners used by enterprise ops and legacy integrations.
- Do not bind BOLA detection to a tiny set of repository method names like `find_by_id` and `find_receipt`.
- Treat post-lookup ownership checks as mitigating evidence before flagging BOLA/IDOR.
- Cover `tarfile` member extraction flows, not only zip-style `member.filename` and `infolist()`.
- Inspect generic SDK or gateway webhook methods instead of relying on specific client names.
- Consider allowlist-scoped object keys and fixed prefixes before flagging presigned URL exposure.
- Review approval/public-id lookup flows even when repository methods do not contain `find_by_id`.
- Detect authorization scope merging and override patterns in reporting/export pipelines.
- Model cache isolation bugs where tenant, org, or environment dimensions are missing from cache keys.
- Check webhook authenticity, not only replay prevention or event type routing.
- Treat raw search DSL / filter object passthrough as a security review target in internal platforms.
- Validate delegation chains and approver identity in workflow/approval code, not just resource lookup.
- Review whether export and masking flags can be re-enabled by job payloads or UI overrides.
- Treat message routing keys, handler names, and dead-letter retry topics as untrusted inputs.
- Review cache warmup/preload jobs for cross-tenant pollution, not only read-path cache keys.
- Inspect OIDC/SAML callback completion for state, nonce, issuer, and audience validation.
- Validate SAML assertion signatures, audience, recipient, and time conditions before trusting attributes.
- Review escalation/withdraw flows for actor override and unauthorized route skipping.
- Treat server-side template variable maps as tainted input, especially in mail/contract rendering systems.
- Review analytics/aggregation builders for dimension and filter scope escape, not only search DSL injection.
- Treat retry and compensation payloads as untrusted; never source tenant identity from job content alone.
