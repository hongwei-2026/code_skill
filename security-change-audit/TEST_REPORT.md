# TEST_REPORT.md

> 科大讯飞 AI 开发者大赛 · **缺陷与安全** 赛道 · 作品 `security-change-audit`

## 自测摘要

| 项目 | 结果 |
|------|------|
| validate_skill | ✅ |
| self_test | 9/9（adversarial **44/44** + breaker **55/55**） |
| pack_submit --check-only | ✅ |

## 对抗测试（fixtures/adversarial_cases）

```bash
python scripts/run_adversarial_tests.py
```

覆盖：基础 + enterprise + **v3–v6**（Tar Slip、public-id BOLA、SDK SSRF、scope 逃逸、缓存隔离、Webhook/OIDC/SAML、MQ 投毒、模板注入、跨租户重试等）。

## Skill Breaker 测试（fixtures/skill_breaker_cases）

```bash
python scripts/run_breaker_tests.py
```

v1–v4 共 **55** 个用例：专门设计来击穿 scanner 的间接 SQL/SSRF、XXE、NoSQL、Header 重定向、lodash merge、ejs SSTI、间接 path.join、subprocess 污点、mass assignment 等。

## 运行自测

```bash
cd security-change-audit
python scripts/validate_skill.py .
python scripts/self_test.py
python scripts/pack_submit.py --check-only
```

## 功能验证

### 1. 漏洞 fixture 应检出 ≥4 类问题

```bash
python scripts/analyze_security.py --files fixtures/vulnerable_sample.py --json
```

期望：`sql_injection`、`command_injection`、`insecure_deserialization`、`hardcoded_secret`

### 2. 安全 fixture 应为 0  findings

```bash
python scripts/analyze_security.py --files fixtures/safe_sample.py --json
```

### 3. HTML 报告

```bash
python scripts/beginner_security.py fixtures/vulnerable_sample.py -o /tmp/sec.html
```

## 与姊妹 Skill 差异验证

| 输入 | security-change-audit | change-test-audit |
|------|----------------------|-------------------|
| SQL f-string | ✅ sql_injection | 可能 boundary/error_path |
| 硬编码 API_KEY | ✅ hardcoded_secret | 可能 sensitive_leak |

两者互补，非重复。

## 大赛合规

见 README.md 提交清单；`name` = `security-change-audit`。
