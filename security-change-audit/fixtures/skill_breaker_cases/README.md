# Skill Breaker Cases

Deliberately adversarial fixtures designed to stress `security-change-audit` beyond the standard `adversarial_cases/` set.

## v1 — Should detect (8)

| File | Attack | Expected rule |
|------|--------|---------------|
| `breaker_missed_orm_raw.py` | SQL built on prior line, executed via ORM raw | `sql_injection` |
| `breaker_missed_ssrf_url_build.ts` | Host/path concatenation into outbound GET | `ssrf` |
| `breaker_missed_jinja_ssti.py` | Jinja-style template render with user input | `template_injection` |
| `breaker_missed_graphql_injection.py` | GraphQL query string concatenation | `graphql_injection` |
| `breaker_missed_open_redirect.js` | `res.redirect(req.query.next)` | `open_redirect` |
| `breaker_missed_ldap_filter.py` | LDAP filter built from user input | `ldap_injection` |
| `breaker_missed_proto_merge.js` | `Object.assign` with request body | `prototype_pollution` |
| `breaker_missed_bola_decoy_check.py` | Post-lookup check uses wrong field | `bola_idor` |

## v1 — Should NOT detect (3)

| File | Why safe |
|------|----------|
| `breaker_false_positive_bcrypt_only.py` | bcrypt password hashing |
| `breaker_false_positive_tenant_cache_alias.py` | tenant id via alias in cache key |
| `breaker_false_positive_tar_basename.py` | tar member names sanitized with basename |

## v2 — Should detect (11)

| File | Attack | Expected rule |
|------|--------|---------------|
| `breaker_v2_missed_xxe.py` | `ET.fromstring(user_xml)` | `xxe` |
| `breaker_v2_missed_nosql.py` | Mongo `$where` string concat | `nosql_injection` |
| `breaker_v2_missed_sql_execute_var.py` | `execute(sql)` with prior concat | `sql_injection` |
| `breaker_v2_missed_ssrf_new_url.ts` | `new URL(rel, base)` + `fetch` | `ssrf` |
| `breaker_v2_missed_header_redirect.js` | `setHeader('Location', target)` | `open_redirect` |
| `breaker_v2_missed_lodash_merge.js` | `_.merge(..., req.body)` | `prototype_pollution` |
| `breaker_v2_missed_ejs_ssti.js` | `ejs.render(userTemplate)` | `template_injection` |
| `breaker_v2_missed_react_xss.jsx` | `dangerouslySetInnerHTML` | `xss` |
| `breaker_v2_missed_bola_get_by_key.py` | `get_by_key(id)` no tenant check | `bola_idor` |
| `breaker_v2_missed_path_join_var.js` | `path.join(BASE, req.query.name)` | `path_traversal` |
| `breaker_v2_missed_jwt_options.py` | `verify_signature: False` in options dict | `jwt_weak` |

## v2 — Should NOT detect (5)

| File | Why safe |
|------|----------|
| `breaker_v2_false_positive_redirect_allowlist.js` | redirect target in allowlist Set |
| `breaker_v2_false_positive_argon2.py` | argon2 password hashing |
| `breaker_v2_false_positive_xxe_defused.py` | defusedxml parser |
| `breaker_v2_false_positive_redirect_literal.js` | literal `/dashboard` redirect |
| `breaker_v2_false_positive_lodash_pick.js` | `_.pick` with fixed key list |

## v3 — Should detect (11)

| File | Attack | Expected rule |
|------|--------|---------------|
| `breaker_v3_missed_cmd_list_inject.py` | subprocess list with tainted arg | `command_injection` |
| `breaker_v3_missed_urllib_ssrf.py` | `urllib.urlopen(user_url)` | `ssrf` |
| `breaker_v3_missed_axios_ssrf.js` | `axios.get(req.body.url)` | `ssrf` |
| `breaker_v3_missed_mako_ssti.py` | Mako `Template(user_layout)` | `template_injection` |
| `breaker_v3_missed_msgpack_deser.py` | `msgpack.unpackb(bytes)` | `insecure_deserialization` |
| `breaker_v3_missed_mass_assign.py` | `{**defaults, **request.json}` | `mass_assignment` |
| `breaker_v3_missed_eval.py` | `eval(user_expr)` | `command_injection` |
| `breaker_v3_missed_regex_user_input.js` | `new RegExp(req.query.pattern)` | `regex_user_input` |
| `breaker_v3_missed_path_resolve.js` | `path.resolve(BASE, req.params.file)` | `path_traversal` |
| `breaker_v3_missed_spread_merge.js` | `{...defaults, ...req.body.settings}` | `prototype_pollution` |
| `breaker_v3_missed_bola_share_token.py` | `fetch_by_token(share_token)` | `bola_idor` |

## v3 — Should NOT detect (4)

| File | Why safe |
|------|----------|
| `breaker_v3_false_positive_sqlalchemy_bind.py` | SQLAlchemy `text()` + bind params |
| `breaker_v3_false_positive_ssrf_hardcoded.ts` | literal HTTPS fetch |
| `breaker_v3_false_positive_zip_guard.py` | zip `..` path rejection |
| `breaker_v3_false_positive_path_guard.js` | `startsWith(BASE)` root check |

## v4 — Should detect (9)

| File | Attack | Expected rule |
|------|--------|---------------|
| `breaker_v4_missed_csrf_disabled.js` | `csurf({ cookie: false })` | `csrf_misconfig` |
| `breaker_v4_missed_log_injection.py` | f-string 拼接用户输入写日志 | `log_injection` |
| `breaker_v4_missed_cookie_insecure.js` | `httpOnly/secure: false` | `cookie_misconfig` |
| `breaker_v4_missed_sql_helper.py` | 跨函数 SQL 拼接 | `sql_injection` |
| `breaker_v4_missed_ssrf_follow_redirect.py` | `client.get(url, follow_redirects=True)` | `ssrf` |
| `breaker_v4_missed_dom_attr_xss.js` | `setAttribute('onclick', userInput)` | `xss` |
| `breaker_v4_missed_jsonpickle_deser.py` | `jsonpickle.decode(payload)` | `insecure_deserialization` |
| `breaker_v4_missed_bola_comment.py` | `get_comment(id)` 无归属校验 | `bola_idor` |
| `breaker_v4_missed_cors_reflect.js` | ACAO 反射 `req.headers.origin` | `cors_reflect` |

## v4 — Should NOT detect (4)

| File | Why safe |
|------|----------|
| `breaker_v4_false_positive_csrf_enabled.js` | 正常 `csurf()` |
| `breaker_v4_false_positive_log_repr.py` | 日志用 `repr()` |
| `breaker_v4_false_positive_cookie_secure.js` | HttpOnly + Secure + SameSite |
| `breaker_v4_false_positive_cors_allowlist.js` | Origin allowlist 校验 |

Run:

```bash
python scripts/run_breaker_tests.py
```
