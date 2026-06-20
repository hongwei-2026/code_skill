# 答辩 / 演示场景

> 3–5 分钟现场 demo 推荐顺序（均可 `--no-ai` 离线运行）。

## 场景 A：单文件 Python API 破坏性变更

```bash
python scripts/beginner_changelog.py fixtures/sample_api_after.py \
  --since HEAD --no-ai --open
```

**讲解点**：签名变更 → breaking 徽章 → 迁移 hint。

## 场景 B：OpenAPI 契约漂移

```bash
python scripts/beginner_changelog.py \
  --openapi-old fixtures/openapi_before.json \
  --openapi-new fixtures/openapi_after.json \
  --no-ai
```

**讲解点**：代码未改但契约变了；semver 建议 major/minor。

## 场景 C：Monorepo 跨包影响（高难度案例）

```bash
cd ../test/api-change-hard-cases/case02-monorepo-ts
# 或本地已有 output/report.html 直接打开
python ../../api-change-guide/scripts/beginner_changelog.py \
  packages/payment-core/after/index.ts --no-ai
```

**讲解点**：payment-core 变更 → checkout/admin import 影响表。

## 场景 D：老手 CI 输出

```bash
python scripts/expert_changelog.py --since HEAD --breaking-only --no-ai
```

**讲解点**：控制台 + Markdown 范围一致；file:line 定位。

## 与 change-test-audit 串联（可选）

1. 本 Skill：生成 `migration-guide.html` + semver 建议  
2. change-test-audit：对同一 diff 补测试缺口  

**一句话**：文档告诉「怎么改」，测试告诉「怎么验」。
