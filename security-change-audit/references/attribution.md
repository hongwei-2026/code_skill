# 开源引用与致谢

| 引用来源 | 用途 | 在本作品中的体现 |
|----------|------|------------------|
| **skill-creator** | Skill 结构、frontmatter 校验 | `validate_skill.py`、目录结构 |
| **skill-vetter** | 安装前安全审查 | `references/security-compliance.md` |
| **change-test-audit**（同仓库） | 工程模式参考 | 流水线结构；**核心 OWASP 规则引擎为自研** |
| **api-change-guide**（同仓库） | HTML 报告模式 | 交付物形态参考 |

核心自研：静态规则扫描（`scan_rules.py`）、OWASP 分类（`config/rule-families.yaml`）、HTML 修复指南渲染。
