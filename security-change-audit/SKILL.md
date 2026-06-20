---
name: security-change-audit
version: "1.7.0"
description: >-
  Scans git diffs or source files for OWASP-aligned security vulnerabilities
  (SQL injection, command injection, hardcoded secrets, XSS, path traversal,
  weak crypto, insecure deserialization, SSRF, CORS, JWT misconfig) and generates
  a visual HTML repair guide for beginners or compact file:line reports for experts.
  Use when the user changed auth, payment, upload, SQL, or security-sensitive code
  and mentions 安全审计、漏洞扫描、SQL注入、硬编码密钥、XSS、OWASP、CWE、渗透、
  security review、secret leak、insecure code、PR security check —
  even if they do not name this skill. Default offline static rules; Python 3.10+.
metadata:
  version: "1.7.0"
  x-astron-category: security
compatibility: Python 3.10+ and PyYAML; fully offline by default; no API keys required
---

# 代码变更安全审计 (Security Change Audit)

## 与姊妹 Skill 的差异（必读）

| 维度 | change-test-audit | api-change-guide | **security-change-audit（本 Skill）** |
|------|-------------------|------------------|----------------------------------------|
| 赛道 | 测试与质量保障 | 文档与接口 | **缺陷与安全** |
| 核心问题 | 测什么？测试缺口？ | 接口怎么迁移？ | **有没有 OWASP 级漏洞？怎么修？** |
| 默认交付物 | 测试修复 HTML | API 迁移 HTML | **安全修复 HTML + audit.md** |
| 检测视角 | 测试覆盖 / 场景规则 | Breaking API / semver | **CWE + OWASP Top 10 静态规则** |

**推荐串联**（同一批代码变更）：

```
security-change-audit → change-test-audit → api-change-guide（若改了公开 API）
```

---

## v1.7.0 变更摘要

- **Breaker v4（13 个新用例）**：CSRF 关闭、日志 f-string 注入、Cookie 标志缺失、跨函数 SQL、SSRF 跟随重定向、DOM setAttribute XSS、jsonpickle、CORS Origin 反射
- **新规则族**：`csrf_misconfig`、`cookie_misconfig`、`log_injection`、`cors_reflect`
- **规则扩展**：`jsonpickle.decode`、`client.get`、`follow_redirects`、`get_comment`、`setAttribute(on*)`
- **误报修复**：CORS Origin allowlist、日志 `repr()` 安全上下文
- **测试**：breaker 55/55 + adversarial 44/44 + self_test 9/9

---

## v1.6.0 变更摘要

- **Breaker v3（15 个新用例）**：subprocess 污点参数、urllib/axios SSRF、Mako SSTI、msgpack 反序列化、mass assignment、eval、RegExp 用户输入、spread 污染、share_token BOLA
- **新规则族**：`mass_assignment`、`regex_user_input`
- **规则扩展**：`eval`、`urlopen`、`axios`、`msgpack`、Mako Template、spread merge、`fetch_by_token`
- **间接分析**：subprocess + 用户输入、urlopen + 污点；path root guard 同步作用于间接 path 检测
- **误报修复**：zip `..` 校验、path `startsWith(BASE)` 根目录校验、SQLAlchemy 参数化 bind
- **测试**：breaker 42/42 + adversarial 44/44 + self_test 9/9

---

## v1.5.0 变更摘要

- **Breaker v2（16 个新用例）**：XXE、NoSQL `$where`、`new URL` SSRF、Header 重定向、lodash merge、ejs SSTI、间接 path.join、JWT options dict
- **新规则族**：`xxe`、`nosql_injection`
- **间接 sink 分析**：`path.join` + `readFileSync`、`new URL` + `fetch` 跨行关联
- **误报修复**：`ALLOWED_REDIRECTS` 白名单 redirect、`defusedxml` 安全解析
- **测试**：breaker 27/27 + adversarial 44/44 + self_test 9/9

---

## v1.4.0 变更摘要

- **Skill Breaker 对抗**：新增 11 个「专门击穿 scanner」的 fixture + `run_breaker_tests.py`
- **新规则族**：GraphQL 注入、开放重定向、LDAP 注入、原型链污染
- **规则增强**：Jinja `render_string`、URL 模板 SSRF、`load_sheet` BOLA
- **误报修复**：decoy 字段 ownership 不再 suppress BOLA；`tid` 租户别名 cache key；tar `basename` 解压
- **测试**：breaker 11/11 + adversarial 44/44 + self_test 9/9

---

## v1.3.0 变更摘要

- **企业 v3–v6 场景**：Tar Slip、public-id BOLA、SDK SSRF、审批 scope 逃逸、缓存隔离、Webhook 签名、搜索 DSL 透传
- **工作流安全**：委派绕过、脱敏绕过、MQ 路由投毒、OIDC/SAML 弱校验、审批路由绕过、模板注入、跨租户重试
- **误报修复**：后置 ownership 校验不再误报 BOLA；ALLOWED_EXPORTS 保护的 presign 不再误报
- **对抗测试**：44/44（含 enterprise_v3–v6 共 20 个新用例）

---

## v1.2.0 变更摘要

- **企业级场景**：Zip Slip、BOLA/IDOR、对象存储 presign、PowerShell/cmd.exe、YAML alias loader、HTML 模板 XSS、密钥片段拼接
- **SSRF 增强**：integrationClient.request、meshClient.post、httpClient.get、job callback 污点
- **误报修复**：API filter 层不再误判 SQL 注入；allowlist 与 sink 变量关联校验；密码哈希不再因函数名含 fingerprint 被 suppress
- **对抗测试**：24/24（含 14 个 enterprise_* 用例）

---

## v1.1.0 变更摘要

- **间接漏洞检测**：f-string / 模板字符串拼接 SQL、变量 SSRF、`sh -c` / `bash -lc` 包装命令
- **伪装密钥**：仅对密钥**值**做 placeholder 过滤，不再因变量名含 `test_` 误跳过
- **误报抑制**：静态 innerHTML/document.write、cache fingerprint 用 md5/sha1、ALLOWLIST 保护的路径、getenv 默认值
- **Diff 污点扩展**：diff 引入 `request.args` 等污点且文件含 SQL sink 时，自动扩扫全文件
- **对抗测试**：`fixtures/adversarial_cases/` + `scripts/run_adversarial_tests.py`（10/10）

---

## 核心场景（默认）

**你改了安全敏感代码 → 本 Skill 静态扫描 → 生成可视化安全修复指南。**

```
改完 auth / SQL / 上传 / 支付相关代码
    ↓
beginner_security.py（一键）
    ↓
┌─────────────────────────────────────┐
│  HTML 安全修复指南（默认交付物）       │
│  · 严重 / 高危 / 中危 筛选           │
│  · 代码行 + CWE + OWASP 标签         │
│  · 风险说明 + 修复建议               │
└─────────────────────────────────────┘
```

**Agent 默认命令：**

```bash
python scripts/beginner_security.py <file> --open
python scripts/beginner_security.py --diff HEAD --open
```

详见 [references/beginner-security-workflow.md](references/beginner-security-workflow.md)。

---

## 新手 vs 老手

| 场景 | 命令 | 交付物 |
|------|------|--------|
| 演示 / 修复步骤 | `beginner_security.py` | **HTML 修复指南** |
| CI / 快速扫 | `expert_security.py --diff HEAD` | 终端 + `security-audit.md` |
| 仅高危 | `expert_security.py --breaking-only` | critical + high |

---

## 操作步骤（Agent 工作流）

### Step 0：选对 Skill

- 用户问「接口 breaking change / changelog」→ **api-change-guide**
- 用户问「怎么测 / 测试缺口」→ **change-test-audit**
- 用户问「安全 / 注入 / 密钥泄露 / OWASP」→ **本 Skill**

### Step 1：收集范围

1. 有明确文件 → 直接传入
2. PR / 刚 commit → `--diff HEAD`（默认只扫 diff 新增行）
3. 无 git → 必须指定 `--files`

### Step 2：运行扫描

```bash
cd security-change-audit
python scripts/beginner_security.py --diff HEAD -o .security-change-audit/security-guide.html --open
```

### Step 3：向用户说明结果

- 告知 HTML 路径与问题数量
- 按 **critical → high** 优先列出 Top 3
- 提醒：静态规则不能替代专业渗透测试

### Step 4：可选串联

- 修复后 → `change-test-audit` 补安全相关测试
- 若改了公开 API → `api-change-guide` 写迁移文档

---

## 规则扩展（无需改 Python）

编辑 [config/rule-families.yaml](config/rule-families.yaml)：

```yaml
families:
  my_custom_rule:
    label: 自定义规则
    severity: high
    cwe: CWE-xxx
    patterns:
      - 'your-regex-here'
```

---

## 输出路径

| 文件 | 说明 |
|------|------|
| `.security-change-audit/security-guide.html` | 新手 HTML（默认） |
| `.security-change-audit/security-audit.md` | Expert Markdown |

---

## 已知局限

| 局限 | 说明 | 后续 |
|------|------|------|
| 静态正则 | 不能证明无漏洞；可能有误报 | 扩展 rule-families.yaml |
| 无数据流分析 | 无法追踪跨函数污点 | v2 污点分析 |
| 单文件上下文 | 复杂框架误报需人工过滤 | 框架 allowlist |
| 默认离线 | 无 AI 解释（v1） | 可选 DeepSeek 增强 |

---

## 安全与合规

- 只读用户指定源码；不写业务代码
- 默认无网络、无密钥
- 详见 [references/security-compliance.md](references/security-compliance.md)

---

## 自检与打包

```bash
python scripts/validate_skill.py .
python scripts/self_test.py
python scripts/pack_submit.py --check-only
python scripts/pack_submit.py
```

---

## 引用

- [references/attribution.md](references/attribution.md)
- 姊妹 Skill：同仓库 `change-test-audit`、`api-change-guide`
