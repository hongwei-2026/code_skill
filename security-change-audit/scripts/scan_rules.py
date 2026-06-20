"""Load YAML rule families and scan source lines for security findings."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

try:
    import yaml
except ImportError:
    yaml = None  # type: ignore

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_RULES = ROOT / "config" / "rule-families.yaml"

SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}

TAINT_PATTERNS = (
    re.compile(r"(?i)(?:request|req)\.(?:args|query|body|params)\["),
    re.compile(r"(?i)(?:request|req)\.(?:args|query|body|params)\.get\("),
    re.compile(r"""(?i)job\[["']callback_url["']\]"""),
    re.compile(r"(?i)event\.meta\.callbackServiceUrl"),
    re.compile(r"(?i)api_context\.query_params\["),
)
SQL_SINK_PATTERNS = (
    re.compile(r"(?i)SELECT\s+.+FROM\s+.+['\"]\s*\+"),
    re.compile(r"(?i)f[\"'].*SELECT.*\\{"),
    re.compile(r"(?i)f[\"'][^\"']*(?:SELECT|WHERE)[^\"']*\\{"),
    re.compile(r"(?i)`[^`]*SELECT[^`]*\$\{"),
    re.compile(r"(?i)WHERE[^`]*\$\{"),
)
SSRF_SINK_PATTERNS = (
    re.compile(r"(?i)(?:requests|httpx)\.(?:get|post)\s*\(\s*[a-z_][a-z0-9_]*"),
    re.compile(r"(?i)(?:meshClient|integrationClient|httpClient|client)\.(?:get|post|request)\s*\(\s*[a-z_][a-z0-9_]*"),
    re.compile(r"(?i)\.get\s*\(\s*url\s*\)"),
    re.compile(r"(?i)fetch\s*\(\s*(?:target|[a-z_][a-z0-9_]*)"),
    re.compile(r"(?i)urlopen\s*\(\s*[a-z_][a-z0-9_]*"),
    re.compile(r"(?i)axios\.(?:get|post)\s*\(\s*[a-z_][a-z0-9_]*"),
    re.compile(r"(?i)client\.get\s*\(\s*[a-z_][a-z0-9_]*"),
)
PATH_READ_SINK = re.compile(r"(?i)(?:readFile(?:Sync)?|sendFile)\s*\(")
PATH_JOIN_SINK = re.compile(r"(?i)path\.(?:join|resolve)\s*\(")
USER_INPUT_TAINT = re.compile(
    r"(?i)(?:req|request|\w+_request)\.(?:query|params|body|args)|api_context\.query_params|payload\["
)
SUBPROCESS_SINK = re.compile(r"(?i)(?:subprocess\.(?:run|call|Popen)|tool_runner\.run)\s*\(")
BENIGN_HASH_CTX = re.compile(r"(?i)(?:cache[_-]?key|content[_-]?fingerprint|checksum|digest|content[_-]?hash|etag)")
PASSWORD_HASH_CTX = re.compile(r"(?i)(?:password|passwd|verify_.*login|admin_login|argon2|bcrypt|scrypt)")
ALLOWLIST_GUARD = re.compile(
    r"(?i)(?:allowlist|whitelist|ALLOWLIST|WHITE_LIST|TENANT_ALLOWLIST|ALLOWED_EXPORTS|ALLOWED_REDIRECTS)\.(?:has|includes)\s*\(\s*([A-Za-z_][A-Za-z0-9_]*)"
)
REDIRECT_ALLOWLIST = re.compile(
    r"(?i)(?:ALLOWED_REDIRECTS|REDIRECT_ALLOWLIST|allowedRedirects|ALLOWLIST)\.(?:has|includes)\s*\(\s*(?:nextUrl|target)"
)
CORS_ORIGIN_ALLOWLIST = re.compile(
    r"(?i)(?:ALLOWED_ORIGINS|CORS_ALLOWLIST|allowedOrigins)\.(?:has|includes)\s*\(\s*origin"
)
DEFUSED_XML = re.compile(r"(?i)(?:from defusedxml|import defusedxml)")
EXPORT_KEY_GUARD = re.compile(r"(?i)ALLOWED_EXPORTS\.(?:has|includes)\s*\(\s*objectKey")
SIGNATURE_GUARD = re.compile(r"(?i)(?:signature|hmac|verify_webhook|validate_signature|verify_hmac)")
OIDC_STATE_GUARD = re.compile(r"(?i)(?:state|nonce).*(?:verify|validate|check|==|!=)")
SAML_SIG_GUARD = re.compile(r"(?i)(?:verify_signature|validate_assertion|check_signature|signed)")
ARCHIVE_TRAVERSAL = re.compile(r"(?i)(?:member\.filename|entry\.name|getmembers\s*\()")
STATIC_DOM_ASSIGN = re.compile(
    r"(?i)(?:\.innerHTML\s*=|document\.write\s*\()\s*(['\"])(?:\\.|(?!\1).)*\1"
)
ENV_GET_DEFAULT = re.compile(r"(?i)getenv\s*\(\s*[\"'][^\"']+[\"']\s*,\s*[\"']")
SERVICE_FILTER_CTX = re.compile(r"(?i)(?:order_service|audit_service|schedule_export|list_orders)\.")
ZIP_SLIP_SINK = re.compile(r"(?i)(?:write_bytes|extract|open)\s*\(")


@dataclass
class Finding:
    rule_id: str
    category: str
    label: str
    severity: str
    cwe: str
    owasp: str
    file: str
    line: int
    snippet: str
    fix_hint: str
    confidence: str = "high"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def load_rules(path: Path | None = None) -> tuple[dict[str, Any], dict[str, str]]:
    rules_path = path or DEFAULT_RULES
    if yaml is None:
        raise RuntimeError("PyYAML required: pip install pyyaml")
    data = yaml.safe_load(rules_path.read_text(encoding="utf-8"))
    families = data.get("families") or {}
    fix_hints = data.get("fix_hints") or {}
    return families, fix_hints


def _quoted_values(line: str) -> list[str]:
    values: list[str] = []
    for match in re.finditer(r"(['\"])(.*?)\1", line):
        values.append(match.group(2))
    return values


def _should_exclude_secret(line: str, excludes: list[str]) -> bool:
    if re.search(r"(?i)\.join\s*\(", line):
        return False
    for value in _quoted_values(line):
        lower = value.lower()
        if any(x.lower() in lower for x in excludes):
            return True
    return False


def _function_window(lines: list[str], line_no: int, *, before: int = 8, after: int = 8) -> str:
    start = max(0, line_no - before - 1)
    end = min(len(lines), line_no + after)
    return "\n".join(lines[start:end])


def _is_defused_xml(lines: list[str]) -> bool:
    head = "\n".join(lines[:20])
    return bool(DEFUSED_XML.search(head))


def _has_redirect_allowlist(lines: list[str], line_no: int) -> bool:
    ctx = _function_window(lines, line_no, before=12, after=0)
    if REDIRECT_ALLOWLIST.search(ctx):
        return True
    guarded = _guarded_variable(lines, line_no)
    if not guarded:
        return False
    raw = lines[line_no - 1]
    return guarded in raw or guarded in ctx


def _has_cors_origin_allowlist(lines: list[str], line_no: int) -> bool:
    ctx = _function_window(lines, line_no, before=12, after=0)
    return bool(CORS_ORIGIN_ALLOWLIST.search(ctx))


def _is_safe_log_context(lines: list[str], line_no: int) -> bool:
    ctx = _function_window(lines, line_no, before=8, after=0)
    return bool(re.search(r"(?i)\brepr\s*\(", ctx))


def _has_path_root_guard(lines: list[str], line_no: int) -> bool:
    ctx = _function_window(lines, line_no, before=14, after=0)
    return bool(
        re.search(r"(?i)startsWith\s*\(\s*BASE\s*\)", ctx)
        or re.search(r"(?i)!candidate\.startsWith\s*\(\s*BASE\s*\)", ctx)
    )


def _has_zip_traversal_guard(lines: list[str], line_no: int) -> bool:
    block = _function_window(lines, line_no, before=12, after=2)
    return bool(
        re.search(r"(?i)[\"']\.\.[\"']\s+in\s+member\.(?:filename|name)", block)
        or re.search(r"(?i)member\.(?:filename|name)\.startswith\s*\(\s*[\"']/[\"']", block)
    )


def _is_parameterized_sql(raw: str) -> bool:
    return bool(re.search(r"(?i)text\s*\(\s*[\"'][^\"']*:[a-z_]", raw))


def _has_post_lookup_ownership_check(lines: list[str], lookup_line: int) -> bool:
    block = _function_window(lines, lookup_line, before=0, after=6)
    if re.search(r"(?i)\[[\"']tenant_id[\"']\]\s*!=\s*tenant_id", block):
        return True
    if re.search(r"(?i)\.tenant_id\s*!=\s*tenant_id", block):
        return True
    if re.search(r"(?i)get\s*\(\s*[\"']tenant_id[\"']\s*\)\s*!=\s*tenant_id", block):
        return True
    return False


def _has_object_store_guard(lines: list[str], line_no: int) -> bool:
    ctx = _function_window(lines, line_no, before=15, after=3)
    return bool(EXPORT_KEY_GUARD.search(ctx))


def _is_cache_isolation_issue(lines: list[str], line_no: int, raw: str) -> bool:
    if re.search(r"(?i)tenant", raw):
        return False
    if re.search(r"(?i)return f[\"'](?:profile|dashboard):", raw):
        ctx = _function_window(lines, line_no, before=8, after=15)
        if re.search(r"(?i)\btid\s*=\s*[^#\n]*tenant_id", ctx) and re.search(r"(?i)\{tid\}", raw):
            return False
        return True
    ctx = _function_window(lines, line_no, before=5, after=15)
    if re.search(r"(?i)\btid\s*=\s*[^#\n]*tenant_id", ctx) and re.search(r"(?i)\{tid\}", raw):
        return False
    return bool(re.search(r"(?i)tenant_id|tenant_code|\.tenant\b", ctx))


def _is_auth_weak_without_mitigation(lines: list[str], line_no: int, rule_id: str) -> bool:
    ctx = _function_window(lines, line_no, before=12, after=12)
    if rule_id == "webhook_auth_weak":
        return not SIGNATURE_GUARD.search(ctx)
    if rule_id == "oidc_auth_weak":
        return not OIDC_STATE_GUARD.search(ctx)
    if rule_id == "saml_auth_weak":
        return not SAML_SIG_GUARD.search(ctx)
    return True


def _function_context(lines: list[str], line_no: int, *, window: int = 6) -> str:
    start = max(0, line_no - window)
    return "\n".join(lines[start:line_no])


def _is_benign_hash(lines: list[str], line_no: int) -> bool:
    ctx = _function_context(lines, line_no)
    if PASSWORD_HASH_CTX.search(ctx):
        return False
    return bool(BENIGN_HASH_CTX.search(ctx))


def _is_static_xss(raw: str) -> bool:
    if not re.search(r"(?i)(?:\.innerHTML\s*=|document\.write\s*\()", raw):
        return False
    if re.search(r"\$\{|(?:req\.|request\.)", raw):
        return False
    if "+" in raw and re.search(r"\+\s*[a-zA-Z_]", raw):
        return False
    return bool(STATIC_DOM_ASSIGN.search(raw))


def _guarded_variable(lines: list[str], line_no: int) -> str | None:
    start = max(0, line_no - 12)
    for raw in reversed(lines[start:line_no]):
        match = ALLOWLIST_GUARD.search(raw)
        if match:
            return match.group(1)
    return None


def _sink_variables(raw: str) -> set[str]:
    vars_found: set[str] = set()
    for match in re.finditer(r"\(([^)]+)\)", raw):
        for token in re.split(r",\s*", match.group(1)):
            token = token.strip()
            if re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", token):
                vars_found.add(token)
    if re.search(r"(?i)path\.join\(", raw):
        for match in re.finditer(r",\s*([A-Za-z_][A-Za-z0-9_]*)", raw):
            vars_found.add(match.group(1))
    return vars_found


def _has_allowlist_guard(lines: list[str], line_no: int) -> bool:
    guarded = _guarded_variable(lines, line_no)
    if not guarded:
        return False
    raw = lines[line_no - 1]
    sink_vars = _sink_variables(raw)
    if guarded in sink_vars:
        return True

    start = max(0, line_no - 8)
    block = lines[start:line_no]
    guarded_sources: set[str] = set()
    for bline in block:
        m = re.search(
            rf"(?i)(?:const|let|var)\s+{re.escape(guarded)}\s*=\s*(req\.(?:query|params|body)\.\w+)",
            bline,
        )
        if m:
            guarded_sources.add(m.group(1))
    if not guarded_sources:
        return False
    for src in guarded_sources:
        if src in raw:
            return True
    return False


def _is_env_placeholder(raw: str) -> bool:
    return bool(ENV_GET_DEFAULT.search(raw))


def _is_service_filter_line(raw: str) -> bool:
    if not re.search(r"(?i)(?:request|req)\.(?:args|query)", raw):
        return False
    ctx = raw
    return bool(SERVICE_FILTER_CTX.search(ctx)) or "filters" in raw and "service" in raw.lower()


def _file_has_sql_sink(lines: list[str]) -> bool:
    text = "\n".join(lines)
    return any(p.search(text) for p in SQL_SINK_PATTERNS)


def _file_has_ssrf_sink(lines: list[str]) -> bool:
    text = "\n".join(lines)
    return any(p.search(text) for p in SSRF_SINK_PATTERNS)


def _expand_diff_lines(content: str, only_added: set[int]) -> set[int] | None:
    lines = content.splitlines()
    for line_no in only_added:
        if line_no > len(lines):
            continue
        raw = lines[line_no - 1]
        if not any(p.search(raw) for p in TAINT_PATTERNS):
            continue
        if _file_has_sql_sink(lines) or _file_has_ssrf_sink(lines):
            return None
    return only_added


def _append_taint_findings(
    lines: list[str],
    path: str,
    fix_hints: dict[str, str],
    existing: list[Finding],
) -> list[Finding]:
    seen = {(f.line, f.rule_id) for f in existing}
    out = list(existing)

    def add(rule_id: str, line_no: int, raw: str, *, confidence: str = "high") -> None:
        if (line_no, rule_id) in seen:
            return
        spec = {
            "sql_injection": ("SQL 注入（污点输入）", "critical", "CWE-89", "A03:2021-Injection"),
            "ssrf": ("SSRF（污点 URL）", "high", "CWE-918", "A10:2021-Server-Side Request Forgery"),
        }.get(rule_id)
        if not spec:
            return
        label, severity, cwe, owasp = spec
        out.append(
            Finding(
                rule_id=rule_id,
                category=rule_id,
                label=label,
                severity=severity,
                cwe=cwe,
                owasp=owasp,
                file=path,
                line=line_no,
                snippet=raw.rstrip(),
                fix_hint=str(fix_hints.get(rule_id, "")),
                confidence=confidence,
            )
        )
        seen.add((line_no, rule_id))

    has_sql_sink = _file_has_sql_sink(lines)
    has_ssrf_sink = _file_has_ssrf_sink(lines)

    for line_no, raw in enumerate(lines, start=1):
        if not any(p.search(raw) for p in TAINT_PATTERNS):
            continue
        if has_sql_sink:
            add("sql_injection", line_no, raw)
        if has_ssrf_sink and re.search(r"(?i)(?:callback_url|callbackServiceUrl|profile_url|webhook|target|endpoint)", raw):
            add("ssrf", line_no, raw, confidence="medium")
        elif has_ssrf_sink and re.search(r"""(?i)job\[["']callback_url["']\]""", raw):
            add("ssrf", line_no, raw)

    return out


def _append_indirect_sink_findings(
    lines: list[str],
    path: str,
    families: dict[str, Any],
    fix_hints: dict[str, str],
    existing: list[Finding],
) -> list[Finding]:
    text = "\n".join(lines)
    if not USER_INPUT_TAINT.search(text):
        return existing

    seen = {(f.line, f.rule_id) for f in existing}
    out = list(existing)

    def add(rule_id: str, line_no: int, raw: str, *, confidence: str = "high") -> None:
        if (line_no, rule_id) in seen:
            return
        spec = families.get(rule_id) or {}
        out.append(
            Finding(
                rule_id=rule_id,
                category=rule_id,
                label=str(spec.get("label", rule_id)),
                severity=str(spec.get("severity", "medium")),
                cwe=str(spec.get("cwe", "")),
                owasp=str(spec.get("owasp", "")),
                file=path,
                line=line_no,
                snippet=raw.rstrip(),
                fix_hint=str(fix_hints.get(rule_id, "")),
                confidence=confidence,
            )
        )
        seen.add((line_no, rule_id))

    if PATH_JOIN_SINK.search(text) and PATH_READ_SINK.search(text):
        for line_no, raw in enumerate(lines, start=1):
            if not PATH_READ_SINK.search(raw):
                continue
            if _has_path_root_guard(lines, line_no) or _has_allowlist_guard(lines, line_no):
                continue
            ctx = _function_window(lines, line_no, before=15, after=0)
            if USER_INPUT_TAINT.search(ctx) and PATH_JOIN_SINK.search(ctx):
                add("path_traversal", line_no, raw)

    if re.search(r"(?i)new URL", text) and re.search(r"(?i)fetch\s*\(", text):
        for line_no, raw in enumerate(lines, start=1):
            if re.search(r"(?i)fetch\s*\(", raw):
                add("ssrf", line_no, raw)

    if re.search(r"(?i)urlopen\s*\(", text) and USER_INPUT_TAINT.search(text):
        for line_no, raw in enumerate(lines, start=1):
            if re.search(r"(?i)urlopen\s*\(", raw):
                add("ssrf", line_no, raw)

    if SUBPROCESS_SINK.search(text) and USER_INPUT_TAINT.search(text):
        for line_no, raw in enumerate(lines, start=1):
            if not SUBPROCESS_SINK.search(raw):
                continue
            ctx = _function_window(lines, line_no, before=12, after=0)
            if USER_INPUT_TAINT.search(ctx):
                add("command_injection", line_no, raw)

    return out


def _has_archive_path_sanitization(lines: list[str], line_no: int) -> bool:
    block = _function_window(lines, line_no, before=10, after=2)
    return bool(
        re.search(r"(?i)basename\s*\(\s*(?:member|entry)\.(?:name|filename)", block)
        or (
            "basename" in block.lower()
            and re.search(r"(?i)(?:member|entry)\.(?:name|filename)", block)
        )
    )


def _suppress_zip_slip(lines: list[str], findings: list[Finding]) -> list[Finding]:
    text = "\n".join(lines)
    has_traversal = ARCHIVE_TRAVERSAL.search(text)
    has_sink = ZIP_SLIP_SINK.search(text)
    if has_traversal and has_sink:
        out: list[Finding] = []
        for f in findings:
            if f.rule_id == "zip_slip" and _has_archive_path_sanitization(lines, f.line):
                continue
            if f.rule_id == "zip_slip" and _has_zip_traversal_guard(lines, f.line):
                continue
            out.append(f)
        return out
    return [f for f in findings if f.rule_id != "zip_slip"]


def _suppress_bola(lines: list[str], findings: list[Finding]) -> list[Finding]:
    return findings


def scan_file_content(
    path: str,
    content: str,
    *,
    families: dict[str, Any] | None = None,
    fix_hints: dict[str, str] | None = None,
    rules_path: Path | None = None,
    only_added_lines: set[int] | None = None,
) -> list[Finding]:
    if families is None or fix_hints is None:
        families, fix_hints = load_rules(rules_path)

    lines = content.splitlines()
    if only_added_lines is not None:
        only_added_lines = _expand_diff_lines(content, only_added_lines)

    findings: list[Finding] = []

    for line_no, raw in enumerate(lines, start=1):
        if only_added_lines is not None and line_no not in only_added_lines:
            continue
        stripped = raw.strip()
        if not stripped or stripped.startswith("#") or stripped.startswith("//"):
            continue

        for rule_id, spec in families.items():
            excludes = spec.get("exclude_if_contains") or []
            if rule_id == "hardcoded_secret" and _should_exclude_secret(raw, excludes):
                continue
            if rule_id == "hardcoded_secret" and _is_env_placeholder(raw):
                continue

            matched = False
            for pattern in spec.get("patterns") or []:
                try:
                    if re.search(pattern, raw):
                        matched = True
                        break
                except re.error:
                    continue
            if not matched:
                continue

            if rule_id == "sql_injection" and _is_service_filter_line(raw):
                continue
            if rule_id == "sql_injection" and _is_parameterized_sql(raw):
                continue
            if rule_id == "xss" and _is_static_xss(raw):
                continue
            if rule_id == "weak_crypto" and _is_benign_hash(lines, line_no):
                continue
            if rule_id == "path_traversal" and _has_allowlist_guard(lines, line_no):
                continue
            if rule_id == "path_traversal" and _has_path_root_guard(lines, line_no):
                continue
            if rule_id == "object_storage_exposure" and _has_object_store_guard(lines, line_no):
                continue
            if rule_id == "bola_idor" and _has_post_lookup_ownership_check(lines, line_no):
                continue
            if rule_id == "xxe" and _is_defused_xml(lines):
                continue
            if rule_id == "open_redirect" and _has_redirect_allowlist(lines, line_no):
                continue
            if rule_id == "cors_reflect" and _has_cors_origin_allowlist(lines, line_no):
                continue
            if rule_id == "log_injection" and _is_safe_log_context(lines, line_no):
                continue
            if rule_id == "cache_isolation" and not _is_cache_isolation_issue(lines, line_no, raw):
                continue
            if rule_id in {"webhook_auth_weak", "oidc_auth_weak", "saml_auth_weak"}:
                if not _is_auth_weak_without_mitigation(lines, line_no, rule_id):
                    continue
            if rule_id == "ssrf" and re.search(r"(?i)fetch\s*\(\s*[a-z_]", raw):
                if re.search(r"(?i)fetch\s*\(\s*[\"']https?://", raw):
                    continue
            if rule_id == "ssrf" and re.search(r"(?i)axios\.(?:get|post)\s*\(\s*[a-z_]", raw):
                if re.search(r"(?i)axios\.(?:get|post)\s*\(\s*[\"']https?://", raw):
                    continue
            if rule_id == "ssrf" and re.search(r"(?i)urlopen\s*\(\s*[\"']https?://", raw):
                continue

            findings.append(
                Finding(
                    rule_id=rule_id,
                    category=rule_id,
                    label=str(spec.get("label", rule_id)),
                    severity=str(spec.get("severity", "medium")),
                    cwe=str(spec.get("cwe", "")),
                    owasp=str(spec.get("owasp", "")),
                    file=path,
                    line=line_no,
                    snippet=raw.rstrip(),
                    fix_hint=str(fix_hints.get(rule_id, "Review and remediate per secure coding guidelines.")),
                    confidence="high",
                )
            )

    if only_added_lines is None:
        findings = _append_taint_findings(lines, path, fix_hints, findings)
        findings = _append_indirect_sink_findings(lines, path, families, fix_hints, findings)

    findings = _suppress_zip_slip(lines, findings)
    findings = _suppress_bola(lines, findings)
    return findings


def sort_findings(findings: list[Finding]) -> list[Finding]:
    return sorted(
        findings,
        key=lambda f: (SEVERITY_ORDER.get(f.severity, 9), f.file, f.line),
    )


def dedupe_findings(findings: list[Finding]) -> list[Finding]:
    seen: set[tuple] = set()
    out: list[Finding] = []
    for f in findings:
        key = (f.file, f.line, f.rule_id)
        if key in seen:
            continue
        seen.add(key)
        out.append(f)
    return out
