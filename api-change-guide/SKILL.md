---
name: api-change-guide
version: "1.1.9"
description: >-
  Detects public API and HTTP route changes from git diffs or specified files,
  classifies breaking vs compatible changes, diffs OpenAPI/Swagger specs, suggests
  semver bumps, and scans monorepo cross-package import impact. Generates visual HTML
  migration guides for beginners or compact Markdown changelogs for experts. Use when
  the user changed an API, endpoint, export, OpenAPI spec, or public method and mentions
  接口变更、breaking change、迁移指南、changelog、semver、OpenAPI、Swagger、monorepo、
  跨包影响、路由改了、调用方怎么改、release notes —
  even if they do not name this skill. Supports Python/TS/JS/Go/Java/Rust and optional DeepSeek AI.
metadata:
  version: "1.1.9"
  x-astron-category: documentation
compatibility: Python 3.10+; optional DeepSeek API via DEEPSEEK_* env vars; offline templates without API
---

# API 变更文档向导 (API Change Guide)

## 与 change-test-audit 的差异（必读）

| 维度 | change-test-audit | **api-change-guide（本 Skill）** |
|------|-------------------|----------------------------------|
| 赛道方向 | 测试与质量保障 | **文档与接口** |
| 核心问题 | 测什么？哪里有风险？ | **接口变了什么？调用方怎么改？** |
| 默认交付物 | 测试修复 HTML | **API 迁移指南 HTML + Changelog MD** |
| 破坏性 | 测试缺口 / 假覆盖 | **Breaking change 检测 + semver 提示** |

两者可串联：先跑本 Skill 写迁移文档，再跑 change-test-audit 补测试。

---

## v1.1.9 变更摘要

- **大赛材料**：新增 `TEST_REPORT.md`、`references/competition-checklist.md`、`references/demo-scenarios.md`
- **已知局限**：SKILL 正文补充静态提取 / rename / Monorepo 边界说明

## v1.1.8 变更摘要

- **Monorepo 路径规范化**：`analyze_impact` / `build_export_origins` 统一 resolve 绝对路径，避免相对 cwd 崩溃
- **Re-export 别名溯源**：`export { foo as bar }` 正确映射到源包定义（gateway `getSalesTicket` 等）
- **同名符号碰撞**：sales-sdk 与 support-sdk 同名 export 时，仅真实调用链上的包计为影响
- **compare 性能**：多文件对比避免重复解析 surface JSON

## v1.1.7 变更摘要

- **Monorepo 多跳 re-export 传导**：追踪 `export { x } from` 链，@public-sdk 间接 import 也能命中 domain 层变更
- **跨文件重命名**：`user_api.ts→customer_api.ts` 等同名行符号配对为 rename，保留真实新增
- **oneOf 分支缩减**：OpenAPI requestBody `oneOf` 分支减少标 breaking（含专项断言）

## v1.1.6 变更摘要

- **OpenAPI 深层 $ref**：响应 schema 递归解析 components，检出嵌套类型漂移
- **批量重命名**：同行 camelCase  token 重叠识别 getUser→fetchUser；单文件 before/after 跨路径对比
- **pack 扫描**：支持 `.ini`/`.cfg` 密钥扫描；`self_test` 用临时夹具验证（不依赖未打包目录）
- **report_enrich 幂等**：已 enriched 报告不再重复合并 OpenAPI 行
- **semver 防双计**：changes 已含 openapi 行时不再叠加 openapi.summary 计数
- **validate_skill**：校验 frontmatter 字段类型（metadata、allowed-tools 等）
- **多 spec 绑定**：按变更文件路径优先匹配 sibling OpenAPI spec
- **expert --breaking-only**：Markdown 输出与控制台过滤一致

## v1.1.5 变更摘要

- **TS 再导出（barrel）**：识别 `export { x } from './y'`、`export * from './y'`、`export type { T } from './y'`
- **再导出源变更**：模块路径或 `as` 别名变更标为 breaking；新增再导出标 compatible

## v1.1.4 变更摘要

- **兼容可选参数**：新增带默认值的位置参数（如 `b=1`）标为 compatible，不再误报 breaking
- **varargs / kwargs**：Python 签名含 `*args`、`**kwargs`；仅新增 `**kwargs` 视为 compatible
- **OpenAPI HTTP 方法互换**：同一路径 GET↔POST 等变更可检出并标 breaking

## v1.1.3 变更摘要

- **TS default export**：正确识别 `export default function createUser` 名称与 `default_export` 类型
- **默认导出签名变更**：新增必填参数标为 breaking
- **Python kw-only 参数**：签名含 `*, tenant` 等仅关键字参数，变更可检出

## v1.1.2 变更摘要

- **OpenAPI requestBody $ref**：解析 components/schemas，检出 CreateOrderV1→V2 类契约漂移
- **Monorepo 误报修复**：同名符号仅在同包/同路径 import 时计为影响；支持 basename-only 变更路径解析
- **Git 未跟踪文件**：`collect_git_changed_files` 纳入 `git ls-files --others`
- **doc_pipeline 集成 enrich**：默认跑 semver/OpenAPI/monorepo 增强后再渲染
- **pack_submit 扫描 .toml**：pyproject.toml 内密钥可被检出

## v1.1.1 变更摘要

- **修复误报重命名**：相邻行的 `get_user`/`list_users` 不再被误判为 rename
- **OpenAPI schema diff**：响应 body schema 变更（如 integer→string）可检出
- **Semver + OpenAPI**：仅 OpenAPI 兼容新增时正确建议 MINOR

## v1.1.0 扩展（OpenAPI + Semver + Monorepo）

- **OpenAPI/Swagger diff**：`openapi_diff.py` / `--openapi-old` `--openapi-new` 联动契约变更
- **Semver 建议**：自动 bump MAJOR/MINOR/PATCH + 下一版本号（读 package.json / pyproject.toml）
- **Monorepo 跨包影响**：扫描 `packages/` / `apps/` 内谁 import 了被改 API
- 详见 [references/extensions-v1.1.md](references/extensions-v1.1.md)

```bash
python scripts/beginner_changelog.py --since HEAD \
  --openapi-old docs/openapi-old.json --openapi-new docs/openapi.json --open
```

---

## 核心场景（默认）

**你改了 API / 路由 / 公开函数 → 本 Skill 自动对比旧版 → 生成可视化迁移指南 + 可选 AI 大白话解释。**

```
改完接口代码
    ↓
beginner_changelog.py（一键）
    ↓
┌─────────────────────────────────────┐
│  HTML 迁移指南（默认交付物）          │
│  · 破坏性 / 兼容 分类筛选            │
│  · 旧签名 → 新签名 对照              │
│  · HTTP 路由 / OpenAPI 专项筛选      │
│  · Semver bump 建议横幅              │
│  · Monorepo 跨包引用表               │
│  · 「怎么改」迁移步骤                │
│  · AI 折叠解释（看不懂时）           │
└─────────────────────────────────────┘
    ↓
同步 PR 描述 / 通知前端 & 集成方
```

**Agent 遇到用户改 API、要写 changelog、问调用方怎么改时，优先运行：**

```bash
python scripts/beginner_changelog.py src/api.py --open
```

详见 [references/beginner-api-workflow.md](references/beginner-api-workflow.md)。

---

## 新手 vs 老手

| 场景 | 命令 | 交付物 | 适合 |
|------|------|--------|------|
| 看不懂 / 要步骤化迁移 | `beginner_changelog.py` | **HTML 迁移指南** | 新手、联调、发版说明 |
| PR 描述 / CI 摘要 | `expert_changelog.py` | 终端 + `api-changelog.md` | 老手、Tech Lead |
| 仅破坏性变更 | `expert_changelog.py --breaking-only` | 紧凑清单 | 发版 gate |
| 自定义流水线 | `doc_pipeline.py` | HTML 或 MD | 自动化 |

**默认新手。** 用户说「compact」「只要 markdown」「别 HTML」时用 expert。

---

## 一键命令

### 新手（推荐）

```bash
# 分析刚改的文件，生成 HTML，尝试打开浏览器
python scripts/beginner_changelog.py src/api.py --open

# 基于 git 变更（相对 HEAD）
python scripts/beginner_changelog.py --since HEAD --open

# 离线（无 API）
python scripts/beginner_changelog.py src/api.py --no-ai --open
```

输出：`<项目>/.api-change-guide/migration-guide.html`

### 老手 / PR Changelog

```bash
python scripts/expert_changelog.py src/api.py --no-ai
python scripts/expert_changelog.py --since HEAD --breaking-only
```

输出：终端 `[BREAKING]` 行 + `.api-change-guide/api-changelog.md`

### 完整流水线

```bash
python scripts/doc_pipeline.py \
  --files src/api.py --since HEAD \
  --profile beginner --output report.html --no-ai
```

AI 配置：设置环境变量 `DEEPSEEK_API_KEY`（见 [config/README.md](config/README.md)）

---

## Agent 工作流

```
Task Progress:
- [ ] Step 0: 用户改的是 API/接口/路由？→ 用本 Skill（不是 change-test-audit）
- [ ] Step 1: 确定范围（用户指定 / git diff / 刚编辑文件）
- [ ] Step 2: 运行 beginner_changelog.py（默认 HTML）
- [ ] Step 3: 告知用户打开 HTML，先看破坏性（红色）卡片
- [ ] Step 4: 对话中用 1–2 句概括；细节以面板为准
- [ ] Step 5: 帮用户把 api-changelog.md 贴进 PR 或发版说明
- [ ] Step 6: 若有 breaking → 提醒 bump 主版本 / 通知调用方
```

### Step 1: 确定范围

优先级：

1. 用户指定的 API/路由文件
2. 对话中刚修改的文件
3. `git diff --name-only` 中的源码
4. 询问用户

### Step 2–3: 运行并交付

```bash
python scripts/beginner_changelog.py PATH --open
```

**必须告诉用户 HTML 路径**，并说明：红色 = 破坏性，绿色 = 兼容新增。

**禁止**只输出术语表而不给报告路径。

---

## 技术流水线（内部）

`extract_api.py` → `compare_surface.py` → `ai_migration.py` → `render_changelog.py`

- **extract**：公开函数、类方法、export、Flask/FastAPI/Express/Spring 路由
- **compare**：added / removed / modified / renamed + breaking 启发式
- **render**：HTML 筛选 UI 或 Markdown Changelog
- 离线 = `plain_migration.py` 模板

---

## 适用场景

- 重构公开 API、改函数签名、删 deprecated 接口
- HTTP 路由版本升级（`/api/v1` → `/api/v2`）
- 发版前写 **Breaking Change** 说明
- Monorepo 内通知其他团队迁移
- OpenAPI 还没更新时的**临时变更文档**

---

## 前置检查（鲁棒性）

| 条件 | 降级 |
|------|------|
| 无 git | 用 `--old-json`/`--new-json` 或仅分析当前文件 |
| 无 API Key | `--no-ai`，模板迁移说明仍可用 |
| 非源码文件 | 跳过并说明 |
| 空 diff | 输出「无 API 变更」报告，不崩溃 |

## 已知局限

| 局限 | 说明 |
|------|------|
| 静态提取 | Python AST + 多语言 regex，非完整类型系统；复杂 TS 泛型可能漏检 |
| OpenAPI YAML | 需 `pip install pyyaml`；默认可用 JSON spec |
| Rename | 启发式（相似度 / 同行 token / 跨文件配对），非语义等价证明 |
| Monorepo | 静态 import + re-export 链；动态 `import()` 无法追踪 |
| AI | 可选；`--no-ai` 时模板迁移说明仍完整 |

详见 [TEST_REPORT.md](TEST_REPORT.md)。

---

## 安全约束

- API 密钥仅通过 `DEEPSEEK_*` 环境变量读取（不读本地密钥文件）
- 调 AI 时默认只发：符号名、变更类型、签名（不发完整仓库）— 见 [references/security-compliance.md](references/security-compliance.md)
- 不执行被测代码
- 维护迭代见 [references/attribution.md](references/attribution.md)

### 结构自检

```bash
python scripts/validate_skill.py .
python scripts/self_test.py          # 期望 100/100
python scripts/pack_submit.py --check-only
```

大赛合规自检：[references/competition-checklist.md](references/competition-checklist.md) · 自测报告：[TEST_REPORT.md](TEST_REPORT.md)

---

## 附加资源

- **新手流程**：[references/beginner-api-workflow.md](references/beginner-api-workflow.md)
- **答辩 Demo**：[references/demo-scenarios.md](references/demo-scenarios.md)
- **大赛自检**：[references/competition-checklist.md](references/competition-checklist.md)
- **自测报告**：[TEST_REPORT.md](TEST_REPORT.md)
- **安全合规**：[references/security-compliance.md](references/security-compliance.md)
- **开源引用**：[references/attribution.md](references/attribution.md)
- **姊妹 Skill**：同仓库 `change-test-audit`（测试缺口诊断）
