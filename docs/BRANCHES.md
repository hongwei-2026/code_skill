# 分支说明

本仓库采用 **monorepo（main）+ 单 Skill 分支** 双布局，便于浏览与单独打包提交。

| 分支 | 赛道 / 能力 | 根目录内容 | 适用场景 |
|------|-------------|------------|----------|
| [`main`](https://github.com/hongwei-2026/code_skill/tree/main) | 总览 | 三个 Skill 子目录 + 文档 | 一次克隆、对比、CI |
| [`change-test-audit`](https://github.com/hongwei-2026/code_skill/tree/change-test-audit) | 测试与质量保障 | 仅 change-test-audit 文件（`SKILL.md` 在根） | 大赛提交 ZIP、Agent 安装 |
| [`security-change-audit`](https://github.com/hongwei-2026/code_skill/tree/security-change-audit) | 缺陷与安全 | 仅 security-change-audit 文件 | 同上 |
| [`api-change-guide`](https://github.com/hongwei-2026/code_skill/tree/api-change-guide) | 文档与接口 | 仅 api-change-guide 文件 | 同上 |

## 切换分支

```powershell
git fetch origin
git checkout change-test-audit    # 或 security-change-audit / api-change-guide
```

## 推荐串联（同一批代码变更）

```
security-change-audit  →  change-test-audit  →  api-change-guide（若改了公开 API）
```

## 各分支自测

在对应分支根目录执行：

```bash
python scripts/validate_skill.py .
python scripts/self_test.py
python scripts/pack_submit.py --check-only   # 若存在
```
