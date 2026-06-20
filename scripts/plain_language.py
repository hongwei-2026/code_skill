"""Rule-based plain-language explanations for beginners (offline, no AI)."""

from __future__ import annotations

from dataclasses import dataclass

GAP_LABELS: dict[str, str] = {
    "happy_path": "正常情况",
    "boundary": "边界/极端输入",
    "error_path": "错误处理",
    "branch_coverage": "分支覆盖",
    "async_rejection": "异步失败",
    "concurrency_race": "并发竞态",
    "toctou": "检查-使用竞态",
    "use_after_free": "释放后使用",
    "memory_leak": "内存泄漏",
    "async_error_swallow": "异步错误吞没",
    "lock_scope": "锁/事务边界",
    "resource_leak": "资源未释放",
    "hook_deps": "Hooks 依赖",
    "lock_free_ub": "无锁 UAF",
    "pin_violation": "Pin/自引用 UB",
    "saga_consistency": "分布式一致性",
    "projection_drift": "投影/回声漂移",
    "state_residue": "跨调用残留",
    "metadata_drift": "元数据语义漂移",
    "sync_barrier_loss": "同步屏障丢失",
    "stale_carryover": "上下文残留",
    "idempotency_loss": "幂等性丢失",
    "auth_weak_token": "弱认证",
    "auth_bypass": "认证绕过",
    "authz_bypass": "越权审批",
    "sensitive_leak": "敏感泄露",
    "code_injection": "代码注入",
    "business_logic_flaw": "业务逻辑漏洞",
    "cache_stale": "缓存过期",
    "retry_storm": "重试风暴",
    "task_cancel_leak": "取消泄漏",
    "channel_close_race": "Channel 关闭竞态",
}

GAP_BEGINNER: dict[str, str] = {
    "happy_path": "用「合法、常见的输入」跑一遍，确认结果符合预期。就像先试正常登录，而不是一上来测密码错误。",
    "boundary": "专门试「容易出 bug 的输入」：空字符串、0、null、特别大的数。很多线上 bug 都藏在这里。",
    "error_path": "故意传入「不该传的值」，看程序会不会**明确报错**，而不是悄悄返回错结果或崩溃无提示。",
    "branch_coverage": "代码里有多条 if/else 或 switch 分支时，每条分支至少写 1 个测试，避免只测了 happy path。",
    "async_rejection": "异步函数在网络失败、超时、被拒绝时，要有测试确认行为（抛错或返回错误状态）。",
}

PRIORITY_HINT: dict[str, str] = {
    "P0": "建议优先补 — 漏测这里最容易出线上问题",
    "P1": "有时间再补 — 提升健壮性",
}


@dataclass
class PlainGapCard:
    title: str
    what: str
    why: str
    where: str
    action: str
    test_name_hint: str
    priority_label: str


def _test_name_hint(symbol: str, gap_type: str) -> str:
    sym = symbol if symbol != "*" else "function"
    mapping = {
        "happy_path": f"test_{sym}_returns_expected_for_valid_input",
        "boundary": f"test_{sym}_handles_empty_or_zero_input",
        "error_path": f"test_{sym}_raises_on_invalid_input",
        "branch_coverage": f"test_{sym}_each_branch_case",
        "async_rejection": f"test_{sym}_rejects_on_async_failure",
    }
    return mapping.get(gap_type, f"test_{sym}_{gap_type}")


def explain_gap_plain(
    *,
    file: str,
    symbol: str,
    gap_type: str,
    priority: str,
    line: int | None = None,
    language: str = "",
) -> PlainGapCard:
    label = GAP_LABELS.get(gap_type, gap_type)
    loc = f"{file}" + (f" 第 {line} 行附近" if line else "")
    sym_display = symbol if symbol != "*" else "（整个变更块）"

    return PlainGapCard(
        title=f"「{sym_display}」还缺「{label}」测试",
        what=GAP_BEGINNER.get(gap_type, f"需要补充 {label} 相关测试"),
        why=PRIORITY_HINT.get(priority, "建议补测"),
        where=f"去改/查看：{loc} 里的 `{sym_display}`",
        action={
            "happy_path": "写一条测试：传入正常参数，断言返回值正确",
            "boundary": "写一条测试：传入空值/0/极值，看是否符合预期",
            "error_path": "写一条测试：用 pytest.raises / expect().toThrow 断言会报错",
            "branch_coverage": "为每个 if/else 或 case 各写至少 1 条测试",
        "async_rejection": "mock 失败场景，断言 Promise 被 reject 或抛出异常",
        "concurrency_race": "多线程并发调用，断言不变量（余额守恒、库存不为负）",
        "toctou": "并发重复下单/扣减，断言无超卖",
        "use_after_free": "触发 destroy 后继续迭代/发布，断言不崩溃",
        "memory_leak": "重复调用后断言缓存/Map 有清理或上限",
        "async_error_swallow": "混入非法 ID，断言仍返回部分结果",
        "lock_scope": "并发 + 事务场景，断言锁释放与数据一致",
        "resource_leak": "提前退出 async for 后 assert session 已关闭",
        "hook_deps": "用 renderHook 变更 props，断言 effect/callback 使用最新值",
        "projection_drift": "导出后走审批/月结，断言 vendorCode/costCenter/tenant 不被 echo/capsule/braid 改写",
        "saga_consistency": "模拟镜像延迟/重放，断言主数据与读模型最终一致",
    }.get(gap_type, "参照 references/test-patterns.md 补测试"),
        test_name_hint=_test_name_hint(symbol, gap_type),
        priority_label=PRIORITY_HINT.get(priority, priority),
    )


def explain_gap_expert(
    *,
    file: str,
    symbol: str,
    gap_type: str,
    priority: str,
    line: int | None = None,
    reason: str = "",
) -> str:
    loc = f"{file}:{line}" if line else file
    detail = reason.split(": ", 1)[-1] if reason.startswith("L") and ": " in reason else reason
    if detail:
        return f"{loc} | {symbol} | {gap_type} | [{priority}] {detail}"
    return f"{loc} | {symbol} | {gap_type} | [{priority}] 补测"
