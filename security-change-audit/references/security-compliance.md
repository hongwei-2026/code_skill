# 安全合规说明

## security-change-audit 自审结论

```
SKILL VETTING REPORT (self)
═══════════════════════════════════════
Skill: security-change-audit
Source: 自研参赛 Skill
Risk Level: 🟡 MEDIUM（读本地源码；默认完全离线）
Verdict: ✅ 设计合规 — 权限已最小化
═══════════════════════════════════════
```

## 权限边界

| 能力 | 范围 | 说明 |
|------|------|------|
| 读文件 | 用户指定源码、git diff 变更文件 | 不扫描 `~/.ssh`、凭证目录 |
| 写文件 | 项目内 `.security-change-audit/`、用户 `-o` 路径 | 不改被测项目业务逻辑 |
| 网络 | 默认无网络 | v1 纯静态规则 |
| 执行 | 子进程调用**本 Skill 内** Python 脚本 | **不**执行被测项目代码 |

## 与 change-test-audit 的边界

- **change-test-audit**：从**测试缺口**视角发现部分安全问题
- **本 Skill**：从 **OWASP / CWE** 视角做专用安全规则扫描与修复指南

## Agent 使用约束

1. 默认 `beginner_security.py` 处理 PR / 本地改动
2. 勿在提交 ZIP 中保存真实 API Key
3. `fixtures/vulnerable_sample.py` 仅用于自测
