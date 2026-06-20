# 测试缺口 — 专家视图

- 待办: **7** 项 | 视角: `enterprise`
- AI: 模板/离线

## 按模块分组（企业视图）

### `fixtures/perspectives/enterprise_order.py` (7 项)

| 行 | 符号 | 缺口 | 优先级 | 测试名 |
|---:|------|------|:------:|--------|
| 7 | `Order` | boundary | P0 | `test_Order_handles_empty_or_zero_input` |
| 7 | `Order` | error_path | P0 | `test_Order_raises_on_invalid_input` |
| 13 | `validate_order` | happy_path | P0 | `test_validate_order_returns_expected_for_valid_input` |
| 13 | `validate_order` | boundary | P0 | `test_validate_order_handles_empty_or_zero_input` |
| 13 | `validate_order` | error_path | P0 | `test_validate_order_raises_on_invalid_input` |
| 22 | `apply_discount` | boundary | P0 | `test_apply_discount_handles_empty_or_zero_input` |
| 22 | `apply_discount` | error_path | P0 | `test_apply_discount_raises_on_invalid_input` |

## 定位清单（file:line | symbol | type | action）

```
fixtures/perspectives/enterprise_order.py:7 | Order | boundary | [P0] 补测
fixtures/perspectives/enterprise_order.py:13 | validate_order | happy_path | [P0] 补测
fixtures/perspectives/enterprise_order.py:13 | validate_order | boundary | [P0] 补测
fixtures/perspectives/enterprise_order.py:22 | apply_discount | boundary | [P0] 补测
fixtures/perspectives/enterprise_order.py:7 | Order | error_path | [P0] 补测
fixtures/perspectives/enterprise_order.py:13 | validate_order | error_path | [P0] 补测
fixtures/perspectives/enterprise_order.py:22 | apply_discount | error_path | [P0] 补测
```

## 一键复制测试名
- `test_Order_handles_empty_or_zero_input`
- `test_validate_order_returns_expected_for_valid_input`
- `test_validate_order_handles_empty_or_zero_input`
- `test_apply_discount_handles_empty_or_zero_input`
- `test_Order_raises_on_invalid_input`
- `test_validate_order_raises_on_invalid_input`
- `test_apply_discount_raises_on_invalid_input`