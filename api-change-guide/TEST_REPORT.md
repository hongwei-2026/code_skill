# 自测报告 (v1.1.9)

> 科大讯飞 AI 开发者大赛 · **文档与接口** 赛道 · 作品 `api-change-guide`  
> 对照 [COMPETITION.md](../COMPETITION.md) 专家榜「运行稳定性与鲁棒性」「结果质量」维度。

## 结果摘要

| 套件 | 结果 | 说明 |
|------|------|------|
| `scripts/self_test.py` | **100/100** | 核心流水线 + CASE-MATRIX 回归 |
| `test/api-change-hard-cases/run_all_cases.py` | **5/5** | Python / TS Monorepo / Spring-Go / OpenAPI / Rust 集成 |
| `validate_skill.py` | ✅ | frontmatter + 目录结构 |
| `pack_submit.py --check-only` | ✅ | 83 文件 / ~88 KB / 无密钥告警 |

> **发布包内自测**：`fixtures/pack/` 为本地开发夹具、不参与 ZIP；`pack_submit ini/cfg secret` 在 `self_test.py` 中用**临时目录**自建 `settings.ini`/`app.cfg`，确保发布包内 `python scripts/self_test.py` 为 **100/100**。

最后执行（发布包等价）：

```bash
cd api-change-guide
python scripts/validate_skill.py .
python scripts/self_test.py          # 100/100
python scripts/pack_submit.py --check-only
python scripts/pack_submit.py        # api-change-guide-submit.zip
cd ../test/api-change-hard-cases && python run_all_cases.py  # 可选集成
```

---

## self_test 覆盖分组

| 分组 | 代表能力 |
|------|----------|
| extract / compare 基础 | Python·TS 符号、Flask 路由、fixture 对比 |
| TS 专项 | default export、re-export barrel、kw-only、可选参数、varargs |
| OpenAPI | schema / $ref / enum / HTTP 方法互换 / 深层 response / allOf / oneOf |
| 对比启发式 | 误报 rename 防护、批量 rename、跨文件 rename |
| enrich 流水线 | semver、OpenAPI 合并、幂等、防双计、多 spec 绑定 |
| Monorepo | 跨包 import、re-export 链、同名符号防误报 |
| 工程 | validate 类型校验、pack 密钥扫描（toml/ini/cfg）、expert breaking-only |
| 鲁棒性 | 空文件、无对比文件、不支持扩展名 |

---

## 高难度集成案例（5/5）

| 案例 | 语言/场景 | 验证点 |
|------|-----------|--------|
| case01-saga-python | Python 多模块 | 破坏性分级 + semver major |
| case02-monorepo-ts | pnpm 工作区 | monorepo 影响 ≥4 |
| case03-spring-go | Java + Go | 跨语言路由/符号 |
| case04-openapi-drift | OpenAPI 契约 | 契约 drift + 报告 |
| case05-rust-async | Rust async API | pub fn 提取 |

---

## CASE-MATRIX 夹具覆盖

详见 [fixtures/CASE-MATRIX.md](fixtures/CASE-MATRIX.md)。以下已在 `self_test.py` 断言：

| 夹具 | 状态 |
|------|------|
| openapi/case01_recursive_allof | ✅ |
| openapi/case02_deep_response_ref | ✅ |
| openapi/case03_oneof_branch | ✅ |
| surface/case01_bulk_rename | ✅ |
| rename/case01_file_symbol | ✅ |
| projects/case01_reexport_chain | ✅ |
| projects/case02_symbol_collision | ✅ |
| projects/case03_multi_spec_binding | ✅ |
| report/* enrich / semver | ✅ |
| pack ini/cfg 扫描（self_test 临时夹具） | ✅ |
| validate/case01_frontmatter_types | ✅ |
| pipeline/case01_breaking_only | ✅ |

---

## 交付物样例

运行以下命令可在 `.api-change-guide/` 生成 HTML + Markdown（需 git 或可指定文件）：

```bash
# 新手：可视化迁移指南
python scripts/beginner_changelog.py --since HEAD --no-ai

# 老手：紧凑 Changelog
python scripts/expert_changelog.py --since HEAD --breaking-only --no-ai
```

高难度案例报告路径示例：`test/api-change-hard-cases/case02-monorepo-ts/output/report.html`

---

## 已知局限（答辩诚实说明）

| 局限 | 说明 | 降级 |
|------|------|------|
| 静态提取 | regex + Python AST，非完整类型系统 | 复杂 TS 泛型/条件类型可能漏检 |
| OpenAPI YAML | 需安装 PyYAML | 默认 JSON spec |
| Rename 启发式 | 同行 token / 位置配对，非语义等价证明 | 人工复核 breaking 列表 |
| Monorepo | 基于 import / re-export 静态链 | 动态 import、运行时 require 无法追踪 |
| AI 解释 | 可选 DeepSeek | `--no-ai` 模板仍可用 |

---

## AstronClaw 实测（提交前勾选）

- [ ] 在 AstronClaw 安装 ZIP 后调用 `beginner_changelog.py`
- [ ] 无 API Key 时 `--no-ai` 可出 HTML
- [ ] 记录环境：Python 版本 / 是否有 git

> 平台实测结论可补在本节下方。

---

## 合规交叉引用

完整自检表：[references/competition-checklist.md](references/competition-checklist.md)
