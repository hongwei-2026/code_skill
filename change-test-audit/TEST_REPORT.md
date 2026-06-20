# 自测报告 (v4.3.0)

## 结果

| 套件 | 结果 |
|------|------|
| analyze + weakness (24) | 24/24 |
| pipeline + UX (8) | 8/8 |
| perspective 多视角 (6) | 6/6 |
| v4.0–v4.3 (33) | 33/33 |
| **合计** | **68/68** |

## v4.3 双模式

| `--mode` | 说明 |
|----------|------|
| `auto` | 静态优先；static_miss / 假覆盖 → AI 模板或 DeepSeek 提案 |
| `static` | 纯静态 |
| `full-ai` | 全量 AI |

## 靶场实测（2025-06）

| 项目 | Expert compact | 规则族 |
|------|----------------|--------|
| **pytorch**（新）4 文件 | 9（aggregate） | state_residue, metadata_drift, **sync_barrier_loss** |
| **enterprise-problem-project** | 29 | 17 类 + AI 升级 4 条 |

## 命令

```bash
python scripts/self_test.py
python scripts/expert_diagnose.py --project ../test/pytorch/torch_npu --aggregate --mode auto --no-ai
python scripts/expert_diagnose.py --project ../test/enterprise-problem-project --aggregate --mode auto --no-ai
```
