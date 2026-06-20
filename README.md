# code_skill

> 科大讯飞 AI 开发者大赛 · **代码智能 Skill** 作品集  
> 仓库：[github.com/hongwei-2026/code_skill](https://github.com/hongwei-2026/code_skill)

三个姊妹 Skill，覆盖 **安全审计 → 测试补全 → API 迁移文档** 全链路，可独立使用，也可按顺序串联。

## 作品一览

| Skill | 分支 | 赛道 | 一句话 |
|-------|------|------|--------|
| [**change-test-audit**](./change-test-audit/) | [`change-test-audit`](https://github.com/hongwei-2026/code_skill/tree/change-test-audit) | 测试与质量保障 | 改了代码，**测什么、怎么补测试**？ |
| [**security-change-audit**](./security-change-audit/) | [`security-change-audit`](https://github.com/hongwei-2026/code_skill/tree/security-change-audit) | 缺陷与安全 | 有没有 **OWASP 级漏洞**，怎么修？ |
| [**api-change-guide**](./api-change-guide/) | [`api-change-guide`](https://github.com/hongwei-2026/code_skill/tree/api-change-guide) | 文档与接口 | 公开 API **Breaking Change** 与迁移指南 |

## 推荐工作流

```mermaid
flowchart LR
  A[代码变更] --> B[security-change-audit]
  B --> C[change-test-audit]
  C --> D{改了公开 API?}
  D -->|是| E[api-change-guide]
  D -->|否| F[合并 PR]
  E --> F
```

## 快速开始

### 1. 克隆（需代理时见 [docs/PROXY.md](./docs/PROXY.md)）

```powershell
# 示例：HTTP 代理 127.0.0.1:7890
$env:HTTP_PROXY="http://127.0.0.1:7890"; $env:HTTPS_PROXY="http://127.0.0.1:7890"
git clone https://github.com/hongwei-2026/code_skill.git
cd code_skill
```

### 2. 选一个 Skill

**方式 A — 在 main 分支用子目录（便于对比）**

```bash
cd change-test-audit          # 或 security-change-audit / api-change-guide
python scripts/self_test.py
```

**方式 B — 切到单 Skill 分支（便于打包提交）**

```bash
git checkout security-change-audit
python scripts/beginner_security.py --help
```

分支说明：[docs/BRANCHES.md](./docs/BRANCHES.md)

### 3. 依赖

| 包 | 用途 | 安装 |
|----|------|------|
| Python 3.10+ | 全部 Skill | 系统自带或 pyenv |
| PyYAML | security-change-audit | `pip install pyyaml` |
| requirements-ai.txt | change-test / api-change 可选 AI | `pip install -r change-test-audit/requirements-ai.txt` |

## 各 Skill 入口命令

### change-test-audit（测试）

```bash
cd change-test-audit
python scripts/beginner_diagnose.py src/your_file.py --open
python scripts/self_test.py                    # 68 项自测
```

### security-change-audit（安全）

```bash
cd security-change-audit
python scripts/beginner_security.py src/auth.py --open
python scripts/run_breaker_tests.py            # 55 项对抗测试
python scripts/self_test.py
```

### api-change-guide（API 文档）

```bash
cd api-change-guide
python scripts/beginner_changelog.py src/api.ts --open
python scripts/self_test.py
```

## 自测摘要

| Skill | self_test | 特色测试 |
|-------|-----------|----------|
| change-test-audit | 68/58 项通过 | 场景规则 + workspace fixture |
| security-change-audit | 9/9 | breaker 55/55 + adversarial 44/44 |
| api-change-guide | 100/100 | CASE-MATRIX + OpenAPI/Semver |

## 目录结构（main 分支）

```
code_skill/
├── README.md                 # 本文件
├── docs/
│   ├── PROXY.md              # 代理 127.0.0.1:7890 配置
│   └── BRANCHES.md           # 分支与打包说明
├── change-test-audit/        # 测试审计 Skill
├── security-change-audit/    # 安全审计 Skill
└── api-change-guide/         # API 迁移 Skill
```

## 代理与 GitHub 访问

国内网络克隆/推送 GitHub 时，可在 PowerShell 中设置：

```powershell
$env:HTTP_PROXY  = "http://127.0.0.1:7890"
$env:HTTPS_PROXY = "http://127.0.0.1:7890"
```

详细说明（含 pip、DeepSeek API）：[docs/PROXY.md](./docs/PROXY.md)

## 大赛提交

每个 Skill 目录内均有 `pack_submit.py`（或 README 中的打包说明）。单 Skill 提交建议：

```bash
git checkout <skill-branch>
python scripts/pack_submit.py --check-only
python scripts/pack_submit.py -o ../skill-submit.zip
```

## License

各 Skill 目录内 `SKILL.md` frontmatter 及 `references/attribution.md` 为准。

## 作者

[hongwei-2026](https://github.com/hongwei-2026) · 科大讯飞 AI 开发者大赛 · 代码智能 Skill 赛道
