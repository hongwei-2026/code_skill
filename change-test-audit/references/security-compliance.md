# 安全合规说明

> 审查清单参考常见 Agent Skill 安全实践（权限最小化、密钥隔离）。详见 [attribution.md](attribution.md)。

## change-test-audit 自审结论

```
SKILL VETTING REPORT (self)
═══════════════════════════════════════
Skill: change-test-audit
Source: 自研参赛 Skill
Risk Level: 🟡 MEDIUM（读本地源码 + 可选外呼 DeepSeek）
Verdict: ✅ 设计合规 — 权限已最小化
═══════════════════════════════════════
```

## 权限边界

| 能力 | 范围 | 说明 |
|------|------|------|
| 读文件 | 用户指定源码、`--project` 下 src、git diff | 不扫描 `~/.ssh`、`~/.aws`、用户主目录 |
| 写文件 | 项目内 `.change-test-audit/`、用户 `-o` 报告路径 | 不改系统配置 |
| 网络 | 仅设置 `DEEPSEEK_API_KEY` 且未加 `--no-ai` 时 | 默认 `--no-ai` 完全离线 |
| 执行 | 子进程调用**本 Skill 内** Python 脚本 | **不**执行被测项目代码 |
| 密钥 | 仅 `DEEPSEEK_*` 环境变量 | 不读本地 `.env` / 配置文件 |

## AI 外发数据最小化

`ai_diagnose.py` 外呼时**仅发送**：

- 相对路径 + 行号
- 符号名、`gap_type`
- 最多 15 条缺口摘要

**不发送**：完整仓库、用户密码字段、无关文件内容。

## 红队自检（本 Skill 脚本）

| 检查项 | 状态 |
|--------|------|
| 无 `eval()`/`exec()` 处理外部输入 | ✅ |
| 无 curl/wget 到未知 URL | ✅ |
| 无读取 MEMORY.md / 凭证目录 | ✅ |
| subprocess 仅调用自有脚本 | ✅ |
| `scenario_rules` 中 `eval` 为**检测**被测代码模式 | ✅（非执行） |

## Agent 使用约束

1. 默认 `beginner_diagnose.py --no-ai` 处理不可信环境
2. 启用 AI 前确认用户已在环境变量中配置密钥且同意外发缺口摘要
3. 勿在 Skill 目录或提交 ZIP 中保存 API Key
