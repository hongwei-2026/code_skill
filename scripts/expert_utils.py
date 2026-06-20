"""Expert-mode gap filtering and compact formatting."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from scenario_rules import SCENARIO_GAP_TYPES

GENERIC_GAP_TYPES = frozenset({"happy_path", "boundary"})
HIGH_VALUE_TYPES = SCENARIO_GAP_TYPES | frozenset({
    "error_path", "async_rejection", "branch_coverage", "concurrency_race",
})

EXPERT_FIX_HINTS: dict[str, str] = {
    "concurrency_race": "多线程/并发压测，断言不变量（余额守恒、库存>=0、令牌不丢）",
    "toctou": "并发下重复调用，断言无超卖/脏读",
    "use_after_free": "触发 destroy 后继续 publish，断言不崩溃/不读悬挂引用",
    "memory_leak": "重复调用后监控 Map 大小或 mock 清理逻辑",
    "async_error_swallow": "混入 reject 输入，断言整批仍返回部分结果",
    "lock_scope": "并发 + 锁/事务场景，断言临界区与 channel 操作顺序",
    "resource_leak": "提前 break 后 assert session 已 close / await gen.aclose()",
    "hook_deps": "renderHook + act，断言 props 变更后回调使用最新 onPriceUpdate",
    "lock_free_ub": "多线程 push/pop 压测 + TSan/ASan，断言无 UAF/丢元素",
    "pin_violation": "Pin<Box<...>> + 字段移动后 poll，miri/断言不 UB",
    "saga_consistency": "模拟 mid-flight 失败，断言补偿/幂等/最终一致",
    "task_cancel_leak": "cancel 后 assert buffer released / finally 执行",
    "channel_close_race": "并发 send + close 压测，断言无 panic",
    "auth_weak_token": "断言 token 含签名/过期；伪造 base64 应 401",
    "auth_bypass": "传 malformed token，断言非 admin 且 401/403",
    "sensitive_leak": "断言日志/响应不含 password/token/env/stack",
    "code_injection": "恶意 filter 输入，断言不执行 eval/parse 任意代码",
    "authz_bypass": "guest 角色调用 approve，断言 403",
    "business_logic_flaw": "大额/缺失单/批量失败场景，断言状态机正确",
    "cache_stale": "过期 cache 后 mutate DB，断言不返回 stale",
    "retry_storm": "触发失败 job，断言重试次数有上限",
    "projection_drift": "导出→审批→月结全链路断言字段/租户/月份不被 echo/capsule/braid 漂移",
    "state_residue": "连续两次 request/batch 调用，断言 echo/relay 不串数据、hit 数不漂移",
    "metadata_drift": "不同 batch shape 下断言 dispatch 元数据语义一致（type/layout/count）",
    "sync_barrier_loss": "replay/capture 路径压测，断言 barrier 不因 echo 条件被跳过",
    "stale_carryover": "切换 context bucket 后断言 budget/state 收敛，不沿用旧 carryover",
    "idempotency_loss": "同一 idempotencyKey 重复 publish/replay，断言副作用只发生一次",
    "error_path": "pytest.raises / assertThrows 非法输入",
    "async_rejection": "mock reject/timeout，断言错误传播",
    "boundary": "0/null/极值边界断言",
    "happy_path": "正常路径 smoke assert",
}

NOISE_FILES = frozenset({"semantic-noise.ts"})
JSX_HANDLER_NOISE = frozenset({"startSubscription", "stopSubscription"})

# 基础设施/路由文件：存在场景类缺口时不展示 boundary/error_path 噪音
INFRA_NOISE_FILES = frozenset({
    "logger.ts", "types.ts", "semantic-noise.ts",
    "auth-routes.ts", "purchase-routes.ts", "audit.ts",
})
INFRA_NOISE_CONTROLLERS = frozenset({"auth-controller.ts"})


def parse_line_from_reason(reason: str) -> int | None:
    m = re.match(r"^L(\d+):", reason or "")
    return int(m.group(1)) if m else None


def filter_expert_gaps(
    gaps: list[dict],
    *,
    compact: bool = True,
    min_confidence: str = "low",
) -> list[dict]:
    """Drop noisy generic gaps when high-value scenario rules exist."""
    from confidence import CONFIDENCE_RANK
    min_rank = CONFIDENCE_RANK.get(min_confidence, 1)
    scenario_syms = {
        g["symbol"] for g in gaps if g.get("gap_type") in SCENARIO_GAP_TYPES
    }
    scenario_files = {
        Path(g.get("file", "")).name for g in gaps if g.get("gap_type") in SCENARIO_GAP_TYPES
    }
    file_has_hooks = any(g.get("gap_type") == "hook_deps" for g in gaps)
    has_scenario = any(g.get("gap_type") in SCENARIO_GAP_TYPES for g in gaps)
    generic_noise = frozenset({"boundary", "error_path", "happy_path", "branch_coverage", "async_rejection"})
    out: list[dict] = []
    for g in gaps:
        gtype = g.get("gap_type", "")
        if CONFIDENCE_RANK.get(g.get("confidence", "medium"), 2) < min_rank:
            continue
        sym = g.get("symbol", "")
        fname = Path(g.get("file", "")).name
        if compact and has_scenario and gtype in generic_noise:
            if fname in INFRA_NOISE_FILES:
                continue
            if fname in INFRA_NOISE_CONTROLLERS and gtype == "boundary":
                continue
        if compact and gtype in GENERIC_GAP_TYPES:
            if sym in scenario_syms or gtype == "happy_path":
                continue
            if fname in scenario_files:
                continue
        if compact and gtype == "boundary" and sym in scenario_syms:
            continue
        if compact and fname in scenario_files and gtype in ("boundary", "error_path", "async_rejection", "branch_coverage"):
            continue
        if compact and file_has_hooks and sym in JSX_HANDLER_NOISE:
            continue
        if compact and fname in NOISE_FILES and gtype in GENERIC_GAP_TYPES | {"error_path"}:
            if any(x.get("gap_type") in SCENARIO_GAP_TYPES for x in gaps):
                continue
        if compact and sym.startswith("_") and gtype in GENERIC_GAP_TYPES | {"error_path"}:
            if not any(g.get("symbol") == sym and g.get("gap_type") in SCENARIO_GAP_TYPES for g in gaps):
                continue
        if compact and gtype in ("boundary", "error_path") and sym in ("getStock", "NewRateLimiter", "FileProcessor", "InventoryService"):
            if any(x.get("gap_type") in SCENARIO_GAP_TYPES for x in gaps):
                continue
        out.append(g)
    return _sort_gaps(out)


def _sort_gaps(gaps: list[dict]) -> list[dict]:
    def key(g: dict) -> tuple:
        gtype = g.get("gap_type", "")
        pri = g.get("priority", "P1")
        pri_rank = 0 if pri == "P0" else 1
        scenario_rank = 0 if gtype in SCENARIO_GAP_TYPES else 1
        line = g.get("line") or parse_line_from_reason(g.get("reason", "")) or 9999
        return (pri_rank, scenario_rank, line, g.get("file", ""), gtype)

    return sorted(gaps, key=key)


def format_expert_line(g: dict) -> str:
    line = g.get("line") or parse_line_from_reason(g.get("reason", ""))
    loc = f"{g.get('file', '?')}:{line}" if line else g.get("file", "?")
    gtype = g.get("gap_type", "?")
    sym = g.get("symbol", "?")
    pri = g.get("priority", "P0")
    conf = g.get("confidence", "")
    conf_tag = f" conf={conf}" if conf and conf != "medium" else ""
    reason = g.get("reason", "") or g.get("why", "")
    if reason.startswith("L") and ": " in reason:
        reason = reason.split(": ", 1)[1]
    fix = EXPERT_FIX_HINTS.get(gtype, g.get("action", "补测"))
    return f"[{pri}][{gtype}]{conf_tag} {loc} {sym} | {reason} | fix: {fix}"


def format_change_event(
    *,
    file: str,
    start_line: int,
    end_line: int,
    matched_gaps: list[dict],
) -> str:
    lines = [
        f"MODIFIED {file}:{start_line}-{end_line}",
    ]
    for g in matched_gaps[:3]:
        line = g.get("line") or parse_line_from_reason(g.get("reason", ""))
        gtype = g.get("gap_type", "?")
        sym = g.get("symbol", "?")
        reason = g.get("reason", "")
        if reason.startswith("L") and ": " in reason:
            reason = reason.split(": ", 1)[1]
        loc = f"@{line}" if line else ""
        lines.append(f"  -> gap [{g.get('priority','P0')}] {gtype} {sym} {loc} | {reason[:80]}")
        lines.append(f"     fix: {EXPERT_FIX_HINTS.get(gtype, '补测')}")
    if not matched_gaps:
        lines.append("  -> (未匹配已知缺口，可能是新改动)")
    return "\n".join(lines)
