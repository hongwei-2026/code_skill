# v1.1 扩展能力

## OpenAPI / Swagger 联动

对比 `openapi.json` / `swagger.yaml` 与代码变更一并出报告：

```bash
python scripts/beginner_changelog.py --since HEAD \
  --openapi-old docs/openapi-v1.json \
  --openapi-new docs/openapi-v2.json \
  --open
```

或单独 diff：

```bash
python scripts/openapi_diff.py \
  --old fixtures/openapi_before.json \
  --new fixtures/openapi_after.json
```

支持 OpenAPI 3.x / Swagger 2.x（JSON；YAML 需 `pip install pyyaml`）。

## Semver 自动建议

根据破坏性 / 兼容变更自动建议 bump **MAJOR / MINOR / PATCH**，并从 `package.json` / `pyproject.toml` 推算下一版本号。

```bash
python scripts/semver_advise.py .api-change-guide/compare-result.json --cwd .
```

HTML 报告顶部会显示 Semver 横幅。

## Monorepo 跨包影响

识别 `pnpm-workspace.yaml` / `lerna.json` / `packages/` 布局，扫描其他包是否 import 了已变更的公开符号。

```bash
python scripts/monorepo_impact.py .api-change-guide/compare-result.json --cwd .
```

报告中会列出：**哪个包的哪个文件**引用了被改 API。

跳过扫描：`--skip-monorepo`

## 一键 enrich

`report_enrich.py` 合并上述三项到 compare JSON，由 `beginner_changelog` / `expert_changelog` 自动调用。
