# security-change-audit — 代码变更安全审计

> 科大讯飞 AI 开发者大赛 · **缺陷与安全** 赛道 · 第三姊妹 Skill

## 定位

| Skill | 赛道 | 核心问题 |
|-------|------|----------|
| **security-change-audit**（本作品） | 缺陷与安全 | **有没有 OWASP 级漏洞？怎么修？** |
| change-test-audit | 测试与质量保障 | 测什么？哪里有风险？ |
| api-change-guide | 文档与接口 | 接口变了什么？调用方怎么改？ |

## 快速开始

```bash
cd security-change-audit

# 新手：HTML 修复指南
python scripts/beginner_security.py ../path/to/auth.py --open

# PR：只扫 git 变更行
python scripts/beginner_security.py --diff HEAD --open

# 老手：紧凑报告
python scripts/expert_security.py --diff HEAD
```

## 目录结构

```
security-change-audit/
├── SKILL.md
├── README.md
├── config/rule-families.yaml   # OWASP 规则（可扩展）
├── scripts/                    # analyze → explain → render
├── fixtures/                   # 自测语料
└── references/
```

## 检测能力（v1.7.0）

| 类别 | 示例 |
|------|------|
| SQL / GraphQL / LDAP / NoSQL 注入 | f-string SQL、GraphQL 拼接、LDAP filter |
| 命令注入 / eval | os.system、subprocess 污点参数、eval |
| 硬编码密钥 | password/api_key 写死在源码 |
| XSS / 模板注入 | innerHTML、Jinja/ejs/Mako render |
| 路径遍历 / Zip Slip | path.join + readFile、tar/zip 解压 |
| 弱加密 | MD5/SHA1 密码哈希 |
| 不安全反序列化 | pickle、yaml.load、msgpack、jsonpickle |
| SSRF | requests/axios/urlopen、new URL + fetch |
| BOLA/IDOR | load_by_id 无 tenant 校验 |
| CORS / CSRF / Cookie | Origin 反射、csrf:false、httpOnly:false |
| 日志注入 | logger f-string 拼接用户输入 |
| JWT 弱校验 | verify=False、verify_signature: False |

**自测**：breaker 55/55 · adversarial 44/44 · self_test 9/9

## 提交大赛

```bash
python scripts/validate_skill.py .
python scripts/self_test.py
python scripts/pack_submit.py --check-only
python scripts/pack_submit.py -o security-change-audit-submit.zip
```

作品名称：**security-change-audit**（须与 SKILL.md `name` 一致）

## 三 Skill 串联

```
代码变更
  → security-change-audit   安全漏洞扫描 + 修复指南
  → change-test-audit       测试缺口 + 补测
  → api-change-guide        API 迁移文档（若涉及公开接口）
```

## 限制

- 静态正则规则，不能证明「无漏洞」
- 误报/漏报需人工确认；扩展规则请编辑 `config/rule-families.yaml`
- 默认完全离线，不调用外部 API

## 开源引用

见 [references/attribution.md](references/attribution.md)
