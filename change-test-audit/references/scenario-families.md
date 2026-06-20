# 场景规则族说明（可延伸）

> 核心诊断不绑定单一产品。规则按**模式族**注册，vLLM / 企业采购 / Redis 缓存 / 批处理调度 / 微服务 saga 均可复用。

## 规则族一览

| 规则族 | gap_type | 识别依据（关键词/模式） | 适用域 |
|--------|----------|-------------------------|--------|
| 跨调用残留 | `state_residue` | `*echo*`、`*shadow*`、`*window*`、`*relay*`、`*shard*`、`*cursor*`、`*offset*`、`*registry*`、`*queue*` | KV 缓存、分页续传、ML dispatch、企业 echo 链 |
| 元数据语义漂移 | `metadata_drift` | `_maybe_apply_*`、`*_type` 条件赋值、`cursorSkew`、`scale_alias` | MC2 dispatch、时间别名、分片 metadata |
| 同步屏障丢失 | `sync_barrier_loss` | `need_sync` + replay/phase echo 条件跳过 | 图捕获、ACL replay、分布式 barrier |
| 上下文 carryover | `stale_carryover` | `_carryover_*`、`_decode_mix_memory` 跨 bucket 复用 | 动态 batch、profiling budget、调度器 |
| 幂等性丢失 | `idempotency_loss` | `outboxEvents.push`、`publishOutbox`、`buildShadowIdempotencyKey` + runtime | 事件驱动、outbox、saga 重放 |
| 投影漂移 | `projection_drift` | `db.*Echo*`、`capsuleLedger`、`exportCursorCache` 等 | 导出→审批→月结、读模型镜像 |

## 如何扩展（不改产品分支）

### 1. 新 DB / 模块字段名

编辑 `scripts/cross_invocation_rules.py`：

```python
GENERIC_DB_ECHO_FIELDS = (
    ...,
    "yourNewEchoField",   # 企业 / saga 链
)
GENERIC_DB_QUEUE_FIELDS = (
    ...,
    "yourPendingQueue",   # 异步队列
)
```

### 2. 新残留关键词

扩展 `_RESIDUE_TOKEN` 正则片段，例如 Redis 场景：

```python
# 在 _RESIDUE_TOKEN 内追加：|[Rr]edis|[Tt]tl|[Ee]vict
```

### 3. 新规则族

1. 在 `cross_invocation_rules.py` 增加检测函数或分支
2. 注册到 `scenario_rules.SCENARIO_GAP_TYPES`
3. 补充 `dedupe_gaps.STRONG_SCENARIO_KEYWORDS`（测试强断言关键词）
4. 补充 `expert_utils.EXPERT_FIX_HINTS` 与 `plain_language.GAP_LABELS`

## 验证

```bash
python scripts/self_test.py                    # 含 v40 置信度/聚合/coverage 用例
python scripts/expert_diagnose.py <files> --aggregate --min-confidence medium --no-ai
python scripts/beginner_diagnose.py --diff HEAD --aggregate --no-ai
python scripts/audit_pipeline.py --files src/foo.py --coverage-json coverage.json --tests tests/
```

## v4 扩展配置

`config/rule-families.json` — 追加 echo/queue 字段名，无需 fork Python 规则分支。

## 参考场景

| 项目 | 路径 | 验证规则族 |
|------|------|------------|
| vLLM Ascend 植入 | `test/vllm-ascend-mater-*/vllm_ascend/` | state_residue, metadata_drift, sync_barrier_loss, stale_carryover |
| 企业采购靶场 | `test/enterprise-problem-project/` | projection_drift, idempotency_loss, auth/saga 等 |
| 多语言样例 | `test/test*.{py,java,go,cpp,rs}` | concurrency, saga, pin, hook_deps 等 |
