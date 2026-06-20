# 大赛合规自检（api-change-guide）

> 对照仓库根 [COMPETITION.md](../../COMPETITION.md) §四–§八、§9.1 格式。  
> 每次发版或提交 ZIP 前勾选。

## 作品标识

| 字段 | 值 |
|------|-----|
| Skill 名称 | `api-change-guide` |
| 中文名 | API 变更文档向导 |
| 赛道方向 | **文档与接口** |
| 当前版本 | 见 `SKILL.md` frontmatter |
| 姊妹作品 | `change-test-audit`（测试与质量保障，可串联） |

## 合规对照表

| 检查项 | 平台要求 | 本作品 | 说明 |
|--------|----------|--------|------|
| `SKILL.md` | 必需 | ✅ | frontmatter + 正文完整 |
| `name` slug | 小写 kebab-case | ✅ | `api-change-guide` |
| `description` | 动作 + 触发词 | ✅ | 中英文 API/接口/changelog 等 |
| `version` | 建议填写 | ✅ | frontmatter + metadata |
| 目录结构 | SKILL + 支撑文件 | ✅ | scripts / references / fixtures / config |
| 文件总数 | ≤ 500 | ✅ | pack 约 80 |
| 总包大小 | ≤ 100 MB | ✅ | 约 200 KB |
| 单文件 | ≤ 10 MB | ✅ | |
| 扩展名白名单 | SkillHub 列表 | ✅ | `pack_submit.py` 对齐 COMPETITION §8.5.3 |
| 密钥扫描 | 无真实 Key | ✅ | 仅环境变量；扫描 toml/ini/cfg |
| UTF-8 | 文本合法 | ✅ | |
| 嵌套 ZIP | 不允许 | ✅ | |
| 自测 | 鲁棒性 | ✅ | **100/100** — 见 [TEST_REPORT.md](../TEST_REPORT.md) |
| README | 工程规范 | ✅ | 安装、用法、版本、提交 |
| 赛道主旨 | 文档与接口 | ✅ | API 变更检测 + 迁移文档 + OpenAPI |
| 开源引用 | 标注来源 | ✅ | [attribution.md](attribution.md) |
| 核心自研 ≥50% | FAQ | ✅ | extract/compare/enrich/render 流水线 |
| AstronClaw | 可部署调用 | ⚠️ | **提交前在平台实测并更新 TEST_REPORT** |
| 赛题页提交 | 名称一致 | ⚠️ | 勿跳过赛题页直传 SkillHub |

## 提交前命令（必跑）

```bash
cd api-change-guide

python scripts/validate_skill.py .
python scripts/self_test.py
python scripts/pack_submit.py --check-only
python scripts/pack_submit.py                 # api-change-guide-submit.zip
```

## 迭代检查清单

- [ ] 阅读 COMPETITION.md，仍符合「文档与接口」主旨
- [ ] `name` 与赛题提交名称一致（`api-change-guide`）
- [ ] 异常输入不崩溃（self_test robustness 通过）
- [ ] TEST_REPORT.md 数字与 self_test 一致
- [ ] ZIP 不含本地密钥文件或外部 skill 安装入口
- [ ] 预留 ≥24h 审核窗口再截止更新

## 答辩话术要点

1. **痛点**：接口改了，调用方不知道 breaking、缺 changelog、Monorepo 难通知。  
2. **交付物**：HTML 迁移指南（新手）+ Markdown Changelog（老手/CI）。  
3. **差异化**：OpenAPI + Semver + Monorepo re-export 链，一条流水线。  
4. **鲁棒性**：100 项自测 + 集成案例；离线 `--no-ai` 可用。  
5. **串联**：先本 Skill 写迁移文档，再 `change-test-audit` 补测试。
