# 新手安全审计工作流

## 什么时候用本 Skill

- 刚改完认证、支付、文件上传、SQL 相关代码
- PR 合并前想快速扫一遍常见漏洞
- 代码审查提到「注入」「硬编码密钥」但不知道具体在哪

## 一键命令

```bash
# 扫描刚改的文件
python scripts/beginner_security.py src/auth.py --open

# 扫描 git 本次变更（推荐 PR 场景）
python scripts/beginner_security.py --diff HEAD --open
```

## 输出说明

| 交付物 | 路径 | 内容 |
|--------|------|------|
| HTML 修复指南 | `.security-change-audit/security-guide.html` | 按严重级别筛选 + 修复建议 |
| Expert 报告 | `.security-change-audit/security-audit.md` | file:line 紧凑清单 |

## 与姊妹 Skill 串联

```
改代码 → security-change-audit（扫漏洞）
      → change-test-audit（补测试）
      → api-change-guide（若改了公开 API，写迁移文档）
```
