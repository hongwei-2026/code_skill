# api-change-guide — API 变更文档向导

> 科大讯飞 AI 开发者大赛 · 代码智能 Skill 赛道 · **文档与接口** 方向

基于 git diff 或指定文件，**自动检测公开 API / HTTP 路由变更**，区分破坏性与兼容变更，为新手生成可视化 HTML 迁移指南 + DeepSeek AI 大白话解释；老手获得紧凑 Markdown Changelog 与 `file:line` 定位。

## 与 change-test-audit 的关系

| 作品 | 方向 | 回答的问题 |
|------|------|-----------|
| **change-test-audit** | 测试与质量保障 | 代码有什么问题？测试怎么补？ |
| **api-change-guide**（本作品） | 文档与接口 | 接口变了什么？调用方怎么迁移？ |

同一套工程模式（双模式、git 聚焦、HTML 报告、pack_submit），**不同赛道痛点**，可独立安装或配合使用。

## 解决的问题

- 改了 API 不知道哪些是 **Breaking Change**
- PR 缺少 changelog，前端/集成方不知道要改什么
- 路由升级后客户端 404，没有迁移文档
- 新手看不懂「签名变更」「export 删除」等技术术语

## 目录结构

```
api-change-guide/
├── SKILL.md
├── README.md
├── TEST_REPORT.md              # 自测与 CASE-MATRIX 覆盖（大赛材料）
├── scripts/
│   ├── extract_api.py          # 提取公开 API / HTTP 路由
│   ├── compare_surface.py      # 旧版 vs 新版对比
│   ├── plain_migration.py      # 离线迁移话术模板
│   ├── ai_migration.py         # DeepSeek 大白话（可选）
│   ├── render_changelog.py     # HTML / Markdown 报告
│   ├── beginner_changelog.py   # ★ 新手默认入口
│   ├── expert_changelog.py     # 老手 Changelog + file:line
│   ├── report_enrich.py        # OpenAPI + Semver + Monorepo 合并
│   ├── openapi_diff.py         # OpenAPI/Swagger 契约 diff
│   ├── semver_advise.py        # MAJOR/MINOR/PATCH 建议
│   ├── monorepo_impact.py      # 跨包 import 影响扫描
│   ├── validate_skill.py
│   ├── pack_submit.py
│   └── self_test.py
├── references/
├── fixtures/                   # 自测语料（before/after API）
└── config/
    └── README.md                     # AI 环境变量说明（不含密钥文件）
```

## 快速开始

```bash
# 1. (可选) 启用 AI — 在 shell 中设置环境变量，勿写入仓库内文件
# Linux/macOS:  export DEEPSEEK_API_KEY="..."
# PowerShell:   $env:DEEPSEEK_API_KEY="..."

# 2. 改完 API 后
python scripts/beginner_changelog.py src/your_api.py --open

# 3. 提交前自检
python scripts/validate_skill.py .
python scripts/self_test.py
python scripts/pack_submit.py --check-only
```

详见 [TEST_REPORT.md](TEST_REPORT.md) 与 [references/competition-checklist.md](references/competition-checklist.md)。

答辩演示场景：[references/demo-scenarios.md](references/demo-scenarios.md)

## 支持语言

Python、TypeScript/JavaScript、Go、Java、Rust（公开符号 + 常见 HTTP 路由框架）

## 提交参赛

1. 阅读仓库根 [COMPETITION.md](../COMPETITION.md)
2. 作品名称：**api-change-guide**（与 SKILL.md `name` 一致）
3. 在赛题页面「作品提交」上传 ZIP（勿跳过赛题页直接传 SkillHub）

```bash
cd api-change-guide
python scripts/pack_submit.py --check-only
python scripts/pack_submit.py                 # 生成 api-change-guide-submit.zip
```

作品名称：**api-change-guide**（与 SKILL.md `name` 一致）

## 版本

- **v1.1.9** — TEST_REPORT、大赛合规自检表、答辩 Demo 场景、已知局限文档
- **v1.1.8** — monorepo 路径规范化、re-export 别名溯源、同名符号碰撞防误报
- **v1.1.7** — 多跳 re-export monorepo 传导、跨文件路径重命名、oneOf 分支缩减断言
- **v1.1.6** — 深层 OpenAPI $ref、批量重命名、ini/cfg 密钥扫描、enrich 幂等、semver 防双计、多 spec 绑定
- **v1.1.5** — TS 再导出（barrel）提取与源路径变更检测
- **v1.1.4** — 兼容可选/默认参数、varargs/kwargs 签名、OpenAPI HTTP 方法互换检测
- **v1.1.3** — TS default export 命名、kw-only 参数签名、default export breaking 分类
- **v1.1.2** — requestBody $ref diff、monorepo 误报修复、未跟踪文件、pipeline enrich、toml 密钥扫描
- **v1.1.1** — 修复误报 rename、OpenAPI schema diff、Semver 读 OpenAPI 兼容项
- **v1.1.0** — OpenAPI/Swagger diff、Semver 建议、Monorepo 跨包影响分析
- **v1.0.0** — 初版：API 表面提取、破坏性检测、HTML 迁移指南、Expert Changelog

## 开源引用

见 [references/attribution.md](references/attribution.md) 与 [COMPETITION.md](../COMPETITION.md) 第十节。

## 许可证

核心 Skill 内容为原创。结构校验与安全清单设计参考 Agent Skills 开放标准及社区安全实践，详见 [references/attribution.md](references/attribution.md)。
