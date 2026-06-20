# 测试缺口 — 专家视图

- 待办: **3** 项 | 视角: `security`
- AI: 启用

## 定位清单（file:line | symbol | type | action）

```
fixtures/perspectives/security_auth.py:8 | verify_token | happy_path | [P0] 补测
fixtures/perspectives/security_auth.py:8 | verify_token | boundary | [P0] 补测
fixtures/perspectives/security_auth.py:8 | verify_token | error_path | [P0] 补测
```

## 一键复制测试名
- `test_verify_token_returns_expected_for_valid_input`
- `test_verify_token_handles_empty_or_zero_input`
- `test_verify_token_raises_on_invalid_input`