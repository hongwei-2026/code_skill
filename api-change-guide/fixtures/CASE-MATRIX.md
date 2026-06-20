# Case Matrix

This file records intentionally difficult, non-security issue fixtures for `api-change-guide`.
These cases are meant for external scanners or other AI agents to analyze and fix.

## Cases

- `openapi/case01_recursive_allof_*`
  - Target: nested `allOf` plus `$ref` required-field drift in `requestBody`
  - Expected blind spot: top-level path and method stay stable, but merged schema semantics tighten

- `openapi/case02_deep_response_ref_*`
  - Target: deep response `$ref` drift under an unchanged top-level endpoint
  - Expected blind spot: nested component type drift propagates to clients without route-level churn

- `openapi/case03_oneof_branch_*`
  - Target: `oneOf` branch removal without changing the route or status codes
  - Expected blind spot: accepted request variants shrink while the endpoint shape stays familiar

- `surface/case01_bulk_rename_*`
  - Target: bulk rename plus real additions in one file
  - Expected blind spot: rename heuristics may mix true additions with renamed symbols

- `report/case01_enrich_idempotency_input.json`
  - Target: already enriched report fed into enrich again
  - Expected blind spot: duplicated OpenAPI rows and inflated summary/semver counts

- `report/case02_semver_double_count_input.json`
  - Target: standalone semver advice on data that already contains merged OpenAPI rows
  - Expected blind spot: compatible OpenAPI additions can be counted twice

- `report/case03_multi_spec_compare_input.json`
  - Target: compare result that points to payment code while a sibling user spec also exists
  - Expected blind spot: auto-detected OpenAPI file can be bound to the wrong service

- `projects/case01_reexport_chain_before`
- `projects/case01_reexport_chain_after`
  - Target: multi-hop monorepo re-export chain
  - Expected blind spot: source package changes propagate through `shared-sdk` and `public-sdk` to the app

- `projects/case02_symbol_collision_before`
- `projects/case02_symbol_collision_after`
  - Target: same short symbol name exported by different packages and re-aliased through a gateway
  - Expected blind spot: impact analysis may confuse the changed package with the similarly named untouched package

- `projects/case03_multi_spec_binding_before`
- `projects/case03_multi_spec_binding_after`
  - Target: workspace with multiple sibling OpenAPI specs where only one service actually changed
  - Expected blind spot: enrich phase may pick the first detected spec instead of the changed service spec

- `rename/case01_file_symbol_before`
- `rename/case01_file_symbol_after`
  - Target: file rename plus symbol rename plus real addition
  - Expected blind spot: path-level rename and symbol-level rename can be split into unstable add/remove noise

- `pipeline/case01_breaking_only_input.json`
  - Target: report containing both breaking and compatible changes
  - Expected blind spot: console filtering and rendered Markdown can diverge in scope

- `pack/case01_pyproject_secret/*`
  - Target: package structure with a secret in `pyproject.toml`
  - Expected blind spot: allowed pack file types can slip past secret scanning

- `pack/case02_ini_cfg_secret/*`
  - Target: package structure with secrets in `settings.ini` and `app.cfg`
  - Expected blind spot: `.ini` and `.cfg` are allowed into the zip but not always scanned as text

- `validate/case01_frontmatter_types/*`
  - Target: structurally wrong but key-valid frontmatter values
  - Expected blind spot: key presence can pass while field types remain invalid

## Suggested Commands

```bash
python scripts/openapi_diff.py --old fixtures/openapi/case01_recursive_allof_before.json --new fixtures/openapi/case01_recursive_allof_after.json
python scripts/openapi_diff.py --old fixtures/openapi/case02_deep_response_ref_before.json --new fixtures/openapi/case02_deep_response_ref_after.json
python scripts/openapi_diff.py --old fixtures/openapi/case03_oneof_branch_before.json --new fixtures/openapi/case03_oneof_branch_after.json
python scripts/extract_api.py fixtures/surface/case01_bulk_rename_before.ts
python scripts/extract_api.py fixtures/surface/case01_bulk_rename_after.ts
python scripts/monorepo_impact.py --cwd fixtures/projects/case01_reexport_chain_after --changes-json some-breaking-changes.json
python scripts/semver_advise.py fixtures/report/case02_semver_double_count_input.json
python scripts/validate_skill.py fixtures/validate/case01_frontmatter_types
python scripts/pack_submit.py --check-only
```

## Notes

- These fixtures are independent from `self_test.py`.
- They are not meant to "fix" the skill. They are meant to stress it.
