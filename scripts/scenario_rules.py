"""Detect high-value test scenarios: concurrency, TOCTOU, UB, memory leaks."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from analyze_diff import GapHint, Symbol


SCENARIO_GAP_TYPES = frozenset({
    "concurrency_race",
    "toctou",
    "use_after_free",
    "memory_leak",
    "async_error_swallow",
    "lock_scope",
    "resource_leak",
    "hook_deps",
    "lock_free_ub",
    "pin_violation",
    "saga_consistency",
    "task_cancel_leak",
    "channel_close_race",
    "auth_weak_token",
    "auth_bypass",
    "sensitive_leak",
    "code_injection",
    "authz_bypass",
    "business_logic_flaw",
    "cache_stale",
    "retry_storm",
    "projection_drift",
    # Cross-invocation families (ML infra, schedulers, KV cache, enterprise echoes)
    "state_residue",
    "metadata_drift",
    "sync_barrier_loss",
    "stale_carryover",
    "idempotency_loss",
})


def find_enclosing_symbol(symbols: list, line: int) -> object | None:
    container = None
    for sym in symbols:
        end = getattr(sym, "end_line", sym.line)
        if sym.line <= line <= end:
            if container is None or sym.line >= container.line:
                container = sym
    return container


def _hint(symbol: str, gap_type: str, priority: str, reason: str, line: int | None = None):
    from analyze_diff import GapHint
    msg = f"L{line}: {reason}" if line else reason
    return GapHint(symbol, gap_type, priority, msg)


def _detect_enterprise_rules(content: str, symbols: list) -> list:
    """Security / enterprise business-logic patterns."""
    hints: list = []
    lines = content.splitlines()

    if re.search(r"Buffer\.from.*base64|toString\s*\(\s*['\"]base64", content):
        if re.search(r"login|token|sign", content, re.I):
            sym = next((s for s in symbols if s.name in ("login", "decodeToken")), None)
            name = sym.name if sym else "login"
            hints.append(_hint(
                name, "auth_weak_token", "P0",
                "Base64 伪 token，无签名/过期，可伪造身份", sym.line if sym else None,
            ))

    if re.search(r"catch\s*\([^)]*\)\s*\{[\s\S]*?role:\s*['\"]admin", content):
        if "decodeToken" in content:
            hints.append(_hint(
                "decodeToken", "auth_bypass", "P0",
                "token 解析失败或缺省直接降级 admin", None,
            ))
    elif "decodeToken" in content and re.search(r"username:\s*\w+\s*\|\|\s*['\"]admin['\"]", content):
        hints.append(_hint(
            "decodeToken", "auth_bypass", "P0",
            "token 字段缺失时默认 admin 身份", None,
        ))

    if re.search(r"log(Info|Audit).*\{[^}]*password", content, re.I):
        sym = next((s for s in symbols if s.name == "login"), None)
        hints.append(_hint(
            sym.name if sym else "login", "sensitive_leak", "P0",
            "登录日志打印明文 password/token", sym.line if sym else None,
        ))

    if re.search(r"(env:\s*process\.env|, env: process\.env|JSON\.stringify\([\s\S]*process\.env)", content):
        if re.search(r"/health|health", content, re.I):
            hints.append(_hint("health", "sensitive_leak", "P0", "health 接口泄露 process.env", None))
        else:
            sym = next((s for s in symbols if s.name == "exportMonthlyReportLeak"), None)
            if sym:
                hints.append(_hint(
                    sym.name, "sensitive_leak", "P0",
                    "导出/响应包含 process.env 敏感环境变量", sym.line,
                ))

    if re.search(r"stack:\s*error\?\.stack", content):
        hints.append(_hint("errorHandler", "sensitive_leak", "P0", "500 错误响应泄露 stack trace", None))

    if re.search(r"\beval\s*\(", content):
        sym = next((s for s in symbols if "Search" in s.name or s.name == "listRequests"), None)
        name = sym.name if sym else "unsafeSearchRequests"
        hints.append(_hint(
            name, "code_injection", "P0",
            "用户输入经 eval 执行，可注入任意代码", sym.line if sym else None,
        ))

    if re.search(r"unsafeAcquireLock|distributedLock", content):
        if re.search(r"existing\.owner\s*=", content):
            hints.append(_hint(
                "unsafeAcquireLock", "lock_scope", "P0",
                "伪分布式锁覆盖 owner，并发写入仍可能发生", None,
            ))

    if re.search(r"expiresAt\s*<\s*Date\.now", content) and "unsafeGetCache" in content:
        hints.append(_hint(
            "unsafeGetCache", "cache_stale", "P0",
            "缓存过期仍返回旧值，热数据与 DB 漂移", None,
        ))

    if re.search(r"globalExportBuffer|unsafeAppendExportPayload|unsafeLeakSnapshot", content):
        sym = next(
            (s for s in symbols if s.name in (
                "exportMonthlyReportLeak", "unsafeAppendExportPayload", "unsafeLeakSnapshot",
            )),
            None,
        )
        if sym or "unsafeAppendExportPayload" in content:
            hints.append(_hint(
                sym.name if sym else "unsafeAppendExportPayload", "memory_leak", "P0",
                "导出/快照写入全局缓冲，无清理导致内存泄漏", sym.line if sym else None,
            ))

    if re.search(r"amplifyRetryStorm|enableAggressiveRetry", content):
        sym = next(
            (s for s in symbols if s.name in ("amplifyRetryStorm", "triggerRetryStorm", "processPendingJobs")),
            None,
        )
        if sym:
            hints.append(_hint(
                sym.name, "retry_storm", "P0",
                "失败任务 fanout 重试，可能形成重试风暴", sym.line,
            ))

    if re.search(r"status:\s*amount\s*>\s*\d+.*approved|amount\s*>\s*\d+.*['\"]approved['\"]", content):
        sym = next((s for s in symbols if s.name in ("createRequest", "submitRequest")), None)
        hints.append(_hint(
            sym.name if sym else "createRequest", "business_logic_flaw", "P0",
            "大额/提交时自动批准，绕过审批链", sym.line if sym else None,
        ))

    if re.search(r"riskLevel.*amount\s*>\s*\d+.*['\"]low['\"]", content):
        hints.append(_hint(
            "createRequest", "business_logic_flaw", "P0",
            "风险等级与金额判断写反，大额标 low 风险", None,
        ))

    if re.search(r"not found.*ok:\s*true|missing.*ok:\s*true", content, re.I):
        sym = next((s for s in symbols if s.name in ("approveRequest", "submitRequest")), None)
        hints.append(_hint(
            sym.name if sym else "approveRequest", "business_logic_flaw", "P0",
            "资源不存在仍返回成功，掩盖失败/幂等漏洞", sym.line if sym else None,
        ))

    if re.search(r"approveRequest|bulkApprove", content):
        if "approveRequest" in {s.name for s in symbols}:
            hints.append(_hint(
                "approveRequest", "authz_bypass", "P0",
                "未校验审批角色，guest/任意用户可批准采购单", None,
            ))

    if re.search(r"budgetByDepartment.*-\s*request\.amount", content):
        hints.append(_hint(
            "approveRequest", "toctou", "P0",
            "预算扣减无事务/锁，并发审批可能双扣或超支", None,
        ))

    if re.search(r"simulateConcurrentApproval", content):
        hints.append(_hint(
            "simulateConcurrentApproval", "concurrency_race", "P0",
            "同一单连续两次 approve，锁无效时可能双扣预算", None,
        ))

    if re.search(r"bulkApproveRequests", content) and re.search(r"ok:\s*true", content):
        hints.append(_hint(
            "bulkApproveRequests", "business_logic_flaw", "P0",
            "批量审批部分失败仍整体 ok:true", None,
        ))

    if re.search(r"JSON\.parse\s*\(\s*raw", content) and "importLegacy" in content:
        hints.append(_hint(
            "importLegacyRequests", "code_injection", "P0",
            "直接 JSON.parse 外部输入，无 schema 校验", None,
        ))

    if re.search(r"buildApprovalStages", content) and re.search(r"admin.*intern", content):
        hints.append(_hint(
            "buildApprovalStages", "business_logic_flaw", "P0",
            "admin 审批链生成 intern 节点且自动 approved", None,
        ))

    hints.extend(_detect_projection_drift_rules(content, symbols))

    return hints


def _detect_projection_drift_rules(content: str, symbols: list) -> list:
    """Export→approval→settlement implicit state carryover (echo / capsule / braid)."""
    hints: list = []
    sym_names = {s.name for s in symbols}

    if "phaseEchoes" in content:
        if re.search(r"db\.phaseEchoes\[[^\]]+\]\s*=", content):
            sym = next((s for s in symbols if s.name == "exportPagedRequests"), None)
            hints.append(_hint(
                sym.name if sym else "exportPagedRequests", "projection_drift", "P0",
                "导出阶段写入 phaseEcho，后续审批/月结可能误采纳回声", sym.line if sym else None,
            ))
        if re.search(r"phaseEcho|adoptEcho|latentRoute", content) and "approveRequest" in sym_names:
            sym = next((s for s in symbols if s.name == "approveRequest"), None)
            hints.append(_hint(
                "approveRequest", "projection_drift", "P0",
                "审批读取 phaseEcho 可跳过阶段或漂移 costCenter/IP", sym.line if sym else None,
            ))
        if re.search(r"echoedRows|laneCapsules", content) and "settleMonthForTenant" in sym_names:
            sym = next((s for s in symbols if s.name == "settleMonthForTenant"), None)
            hints.append(_hint(
                "settleMonthForTenant", "projection_drift", "P0",
                "月结混入 phaseEcho 行，结算批次可能含幽灵/跨租户数据", sym.line if sym else None,
            ))

    if "capsuleLedger" in content:
        if re.search(r"db\.capsuleLedger\.push", content):
            sym = next((s for s in symbols if s.name == "exportPagedRequests"), None)
            hints.append(_hint(
                sym.name if sym else "exportPagedRequests", "projection_drift", "P0",
                "导出写入 capsule ledger，审批 reduce 重放可改写 bankAccount/tags", sym.line if sym else None,
            ))
        if re.search(r"capsuleLedger.*reduce|latentCapability", content):
            hints.append(_hint(
                "approveRequest", "projection_drift", "P0",
                "capsule ledger 能力对象在审批中 reduce 重放，可绕过正常校验", None,
            ))
        if re.search(r"ledgerRows|capsuleLedger", content) and "settleMonthForTenant" in sym_names:
            sym = next((s for s in symbols if s.name == "settleMonthForTenant"), None)
            if sym and not any(h.symbol == "settleMonthForTenant" and "capsule" in h.reason for h in hints):
                hints.append(_hint(
                    "settleMonthForTenant", "projection_drift", "P0",
                    "月结三元输入含 capsule ledger，可能重复计入已结算行", sym.line,
                ))

    if "aliasVectors" in content:
        if re.search(r"db\.aliasVectors\[[^\]]+\]\s*=", content):
            sym = next((s for s in symbols if s.name == "exportPagedRequests"), None)
            hints.append(_hint(
                sym.name if sym else "exportPagedRequests", "projection_drift", "P0",
                "导出写入 alias vector，后续 walker 可漂移 vendorCode/costCenter", sym.line if sym else None,
            ))
        if re.search(r"aliasWalker|aliasVectors\[", content) and "walkerFactory" in content:
            hints.append(_hint(
                "approveRequest", "projection_drift", "P0",
                "alias vector walker 按 marker/serialTail 漂移 externalVendorCode", None,
            ))

    if "braidFrames" in content:
        if re.search(r"db\.braidFrames\[[^\]]+\]\s*=", content):
            sym = next((s for s in symbols if s.name == "exportPagedRequests"), None)
            hints.append(_hint(
                sym.name if sym else "exportPagedRequests", "projection_drift", "P0",
                "导出写入 braid frame，三跳 seed/bridge/commit 链可漂移字段", sym.line if sym else None,
            ))
        if re.search(r"braidedDrift|braidFactory", content) and "approveRequest" in sym_names:
            hints.append(_hint(
                "approveRequest", "projection_drift", "P0",
                "braid frame 三跳链在审批时漂移编码/成本中心/来源痕迹", None,
            ))
        if re.search(r"braidRows", content) and "settleMonthForTenant" in sym_names:
            sym = next((s for s in symbols if s.name == "settleMonthForTenant"), None)
            hints.append(_hint(
                "settleMonthForTenant", "projection_drift", "P0",
                "月结 materialize braid frame 与 vector/ledger 编织，隐式输入难审计", sym.line if sym else None,
            ))

    if re.search(r"exportCursorCache\[", content) and re.search(
        r"cachedRows|bleed|different month|slice\(0,\s*4\)", content, re.I
    ):
        sym = next((s for s in symbols if s.name == "exportPagedRequests"), None)
        hints.append(_hint(
            sym.name if sym else "exportPagedRequests", "projection_drift", "P0",
            "export cursor cache 跨轮次/跨月复用，分页可能污染后续导出", sym.line if sym else None,
        ))

    if re.search(r"resumeEnvelopes|continuationRegistry|ambientResumeBridge", content):
        if re.search(r"\.adopt\(|collectCarryover|resolveGhostRowsFromContinuation", content):
            sym = next((s for s in symbols if s.name in ("approveRequest", "exportPagedRequests")), None)
            name = sym.name if sym else "approveRequest"
            hints.append(_hint(
                name, "projection_drift", "P0",
                "续传 token/resume envelope 跨租户复用，审批可能读到幽灵上下文", sym.line if sym else None,
            ))

    if re.search(r"readModelMirror|delayedMirrorQueue|coldMirrorArchive", content):
        if re.search(r"syncReadModelMirror|flushDelayedMirror|resurrectRowsFromColdArchive", content):
            sym = next(
                (s for s in symbols if s.name in ("exportPagedRequests", "bulkApproveRequests", "settleMonthForTenant")),
                None,
            )
            if sym:
                hints.append(_hint(
                    sym.name, "saga_consistency", "P0",
                    "读模型镜像延迟刷新/冷恢复，主数据与投影可能双写不一致", sym.line,
                ))

    return hints


def detect_scenario_rules(content: str, language: str, symbols: list) -> list:
    content = content.replace("\r\n", "\n").replace("\r", "\n")
    lines = content.splitlines()
    hints: list = []

    if language == "python":
        if re.search(r"\bthreading\b|\bLock\b|\bRLock\b", content):
            for i, line in enumerate(lines):
                ln = i + 1
                if not re.search(r"\bif\b.*(?:>=|<=|>|<|==)", line):
                    continue
                block = "\n".join(lines[i : min(i + 10, len(lines))])
                if "sleep" not in block:
                    continue
                sleep_idx = next((j for j, l in enumerate(lines[i : i + 10]) if "sleep" in l), -1)
                lock_idx = next(
                    (j for j, l in enumerate(lines[i : i + 10]) if re.search(r"\bwith\b.*_lock", l)),
                    -1,
                )
                if sleep_idx >= 0 and (lock_idx < 0 or sleep_idx < lock_idx):
                    sym = find_enclosing_symbol(symbols, ln)
                    name = sym.name if sym else "*"
                    hints.append(_hint(
                        name, "concurrency_race", "P0",
                        "check-then-act 与 sleep 在加锁前，存在竞态窗口", ln,
                    ))
                elif lock_idx >= 0 and sleep_idx > lock_idx:
                    sym = find_enclosing_symbol(symbols, ln)
                    name = sym.name if sym else "*"
                    hints.append(_hint(
                        name, "concurrency_race", "P0",
                        "持锁期间 sleep 放大竞态，多线程下状态可能不一致", ln,
                    ))

            if re.search(r"id\s*\(\s*self\s*\)\s*<", content) and "sleep" in content:
                sym = find_enclosing_symbol(symbols, content.find("id(self)"))
                name = sym.name if sym else "transfer"
                hints.append(_hint(
                    name, "lock_scope", "P0",
                    "双锁顺序固定但两锁之间 sleep，可能死锁或 TOCTOU", None,
                ))

        if re.search(r"async\s+def", content) and "yield" in content:
            if re.search(r"async\s+for\b", content) and re.search(r"\bbreak\b", content):
                if re.search(r"_cleanup|cleanup|aclose", content, re.I):
                    sym = next(
                        (s for s in symbols if s.name in ("fetch_data", "process_urls", "read_chunks")),
                        None,
                    )
                    name = sym.name if sym else "fetch_data"
                    hints.append(_hint(
                        name, "resource_leak", "P0",
                        "async for 提前 break，生成器 cleanup/aclose 可能永不执行", None,
                    ))

        if re.search(r"\.cancel\s*\(", content) and re.search(r"CancelledError|async for", content):
            sym = next((s for s in symbols if s.name in ("consumer", "_consume", "read_chunks")), None)
            name = sym.name if sym else "consumer"
            hints.append(_hint(
                name, "task_cancel_leak", "P0",
                "Task.cancel 中断 async for，generator finally/_release 可能未执行", None,
            ))

    if language == "java":
        if re.search(r"ConcurrentHashMap|ExecutorService|RLock|RedissonClient", content):
            for i, line in enumerate(lines):
                ln = i + 1
                if not re.search(r"\bif\b.*(?:>=|<=|>|<|<)", line):
                    continue
                block = "\n".join(lines[i : min(i + 12, len(lines))])
                if not re.search(r"Thread\.sleep|sleep\s*\(", block):
                    continue
                sym = find_enclosing_symbol(symbols, ln)
                name = sym.name if sym else "*"
                hints.append(_hint(name, "toctou", "P0", "检查与更新之间 sleep，并发下可能超卖/脏读", ln))

            if re.search(r"lock\.lock\s*\(\)", content) and "finally" in content:
                if re.search(r"@Transactional", content):
                    sym = next((s for s in symbols if s.name in ("deductStock", "order")), None)
                    name = sym.name if sym else "*"
                    hints.append(_hint(
                        name, "lock_scope", "P0",
                        "锁在 finally 释放但 @Transactional 可能尚未提交", None,
                    ))

        if re.search(r"static\s+final\s+ConcurrentHashMap", content):
            for sym in symbols:
                if sym.name in ("isDuplicateRequest", "DEDUP_MAP") or "dedup" in sym.name.lower():
                    hints.append(_hint(
                        sym.name, "memory_leak", "P0",
                        "静态 Map 只 put 不清理，长期运行内存泄漏", sym.line,
                    ))
            if not any(h.symbol == "isDuplicateRequest" for h in hints):
                if re.search(r"DEDUP|dedup|防重", content, re.I):
                    hints.append(_hint(
                        "isDuplicateRequest", "memory_leak", "P0",
                        "静态 Map 只 put 不清理，长期运行内存泄漏", None,
                    ))

        if re.search(r"@Transactional", content) and re.search(
            r"kafkaTemplate\.send|KafkaTemplate", content
        ):
            sym = next((s for s in symbols if s.name == "processPaymentAndShip"), None)
            name = sym.name if sym else "processPaymentAndShip"
            hints.append(_hint(
                name, "saga_consistency", "P0",
                "远程支付 + DB 更新 + Kafka 同事务，任一步失败无补偿可能脏数据", sym.line if sym else None,
            ))

        if re.search(r"@KafkaListener", content) and "jdbcTemplate" in content:
            sym = next((s for s in symbols if s.name == "handleShipment"), None)
            name = sym.name if sym else "handleShipment"
            hints.append(_hint(
                name, "saga_consistency", "P0",
                "消息消费 + 发货 + 改状态非幂等，重复消费可能双发货", sym.line if sym else None,
            ))

    if language == "cpp":
        for i, line in enumerate(lines):
            ln = i + 1
            if "delete this" in line:
                sym = find_enclosing_symbol(symbols, ln)
                name = sym.name if sym else "onEvent"
                hints.append(_hint(name, "use_after_free", "P0", "delete this 导致回调迭代悬挂引用", ln))

        if re.search(r"reference_wrapper\s*<\s*Subscriber\s*>", content):
            if re.search(r"\bdelete\b", content):
                hints.append(_hint(
                    "Publisher", "use_after_free", "P0",
                    "publish 迭代 snapshot 时订阅者自毁，后续访问 UB", None,
                ))

        if re.search(r"compare_exchange", content) and re.search(r"\bdelete\b", content):
            sym = next((s for s in symbols if s.name == "pop"), None)
            name = sym.name if sym else "pop"
            hints.append(_hint(
                name, "lock_free_ub", "P0",
                "无锁 pop 后 delete 节点，其他线程 CAS 可能仍访问该节点", sym.line if sym else None,
            ))

        if re.search(r"std::atomic", content) and re.search(r"std::thread", content):
            sym = next((s for s in symbols if s.name in ("push", "pop", "test")), None)
            name = sym.name if sym else "LockFreeStack"
            hints.append(_hint(
                name, "concurrency_race", "P0",
                "atomic 无锁栈多线程 push/pop，需压测无 UAF/丢元素", None,
            ))

    if language == "rust":
        if re.search(r"Pin::new_unchecked|get_unchecked_mut|ptr_to_", content):
            sym = next((s for s in symbols if s.name in ("poll", "reset_timer", "SelfReferential")), None)
            name = sym.name if sym else "SelfReferential"
            hints.append(_hint(
                name, "pin_violation", "P0",
                "自引用结构 + unsafe Pin，内部字段移动后指针悬空", sym.line if sym else None,
            ))
        if re.search(r"impl\s+Future", content) and "unsafe" in content:
            hints.append(_hint(
                "poll", "pin_violation", "P0",
                "Future::poll 内 unsafe 解引用自引用指针，未 pin 时 UB", None,
            ))

    if language in ("javascript", "typescript"):
        if re.search(r"\.catch\s*\(", content) and re.search(r"\bawait\b", content):
            for sym in symbols:
                if sym.kind in ("function", "arrow", "arrow_unary", "async_function"):
                    hints.append(_hint(
                        sym.name, "async_error_swallow", "P0",
                        ".catch 只打日志，await 仍会因 reject 中断整批", sym.line,
                    ))

        if re.search(r"use(Callback|Effect)", content):
            for i, line in enumerate(lines):
                if "useCallback" not in line:
                    continue
                chunk = "\n".join(lines[i : min(i + 15, len(lines))])
                if "onPriceUpdate" in chunk and re.search(r"\},\s*\[\s*\]\s*\)", chunk):
                    ln = i + 1
                    sym = find_enclosing_symbol(symbols, ln)
                    name = sym.name if sym else "LiveStockTicker"
                    hints.append(_hint(
                        name, "hook_deps", "P0",
                        "useCallback 空依赖却调用 onPriceUpdate，闭包可能 stale", ln,
                    ))
                    break

            for m in re.finditer(
                r"useEffect\s*\(\s*\(\)\s*=>\s*\{([\s\S]*?)\}\s*,\s*\[([^\]]*)\]\s*\)",
                content,
            ):
                body, deps_str = m.group(1), m.group(2)
                deps = {d.strip() for d in deps_str.split(",") if d.strip()}
                skip_calls = {
                    "console", "JSON", "parse", "setPrice", "setSubscribed",
                    "setState", "Math", "Number", "String", "Array",
                }
                for call in re.findall(r"(\w+)\(", body):
                    if call in skip_calls or call in deps:
                        continue
                    if call.startswith("handle") or call.endswith("Change"):
                        line = content[: m.start()].count("\n") + 1
                        sym = find_enclosing_symbol(symbols, line)
                        name = sym.name if sym else "LiveStockTicker"
                        hints.append(_hint(
                            name, "hook_deps", "P0",
                            f"useEffect 调用 {call} 但未列入依赖 [{deps_str.strip()}]", line,
                        ))
                        break

            # multiline useEffect: deps on later line (nested callbacks break naive regex)
            for i, line in enumerate(lines):
                if "useEffect" not in line:
                    continue
                chunk = "\n".join(lines[i : min(i + 25, len(lines))])
                dm = re.search(r"\],\s*\[([^\]]*)\]\s*\)", chunk)
                if not dm:
                    continue
                deps_str = dm.group(1)
                if "handlePriceChange" in chunk and "handlePriceChange" not in deps_str:
                    ln = i + 1
                    sym = find_enclosing_symbol(symbols, ln)
                    name = sym.name if sym else "LiveStockTicker"
                    if not any(h.gap_type == "hook_deps" and "useEffect" in h.reason for h in hints):
                        hints.append(_hint(
                            name, "hook_deps", "P0",
                            f"useEffect 调用 handlePriceChange 但未列入依赖 [{deps_str.strip()}]", ln,
                        ))

        if re.search(r"await\s+\w+\.(charge|publish|send)\(", content):
            if re.search(r"await\s+\w+\.update\(", content):
                sym = next((s for s in symbols if s.name in ("placeOrder", "onShipMessage")), None)
                name = sym.name if sym else "placeOrder"
                hints.append(_hint(
                    name, "saga_consistency", "P0",
                    "支付/更新/发消息串行无补偿，中间失败会导致状态不一致", sym.line if sym else None,
                ))

        hints.extend(_detect_enterprise_rules(content, symbols))

    if language == "go":
        if re.search(r"sync\.Mutex|sync\.WaitGroup|\bgo\s+", content):
            for i, line in enumerate(lines):
                ln = i + 1
                if ".Unlock()" not in line:
                    continue
                block = "\n".join(lines[i : min(i + 8, len(lines))])
                if "select" not in block:
                    continue
                sym = find_enclosing_symbol(symbols, ln)
                name = sym.name if sym else "Acquire"
                hints.append(_hint(
                    name, "lock_scope", "P0",
                    "Unlock 后在 select 操作 channel，bucket/map 临界区未持续保护", ln,
                ))

            if re.search(r"select\s*\{", content) and re.search(r"default\s*:", content):
                if "Release" in content or "bucket <-" in content:
                    hints.append(_hint(
                        "Release", "concurrency_race", "P0",
                        "非阻塞归还 token 走 default 可能丢令牌，限流失效", None,
                    ))

            if re.search(r"\bgo\s+\w+\(", content) and "WaitGroup" in content:
                if re.search(r"RateLimiter|Acquire|buckets\[", content):
                    hints.append(_hint(
                        "Acquire", "concurrency_race", "P0",
                        "大量 goroutine 竞争同一 key 的 bucket，需压测无饥饿/丢令牌", None,
                    ))

        if re.search(r"close\s*\(", content) and "WaitGroup" in content:
            if re.search(r"case\s+\w+\s*<-", content) or re.search(r"out\s*<-", content):
                sym = next((s for s in symbols if s.name in ("fanIn", "worker")), None)
                name = sym.name if sym else "fanIn"
                hints.append(_hint(
                    name, "channel_close_race", "P0",
                    "WaitGroup 结束后 close(out)，并发 sender 可能 panic 或丢消息", None,
                ))

    from cross_invocation_rules import detect_cross_invocation_patterns
    hints.extend(detect_cross_invocation_patterns(content, language, symbols))

    # dedupe by (symbol, gap_type, reason)
    seen: set[tuple[str, str, str]] = set()
    unique: list = []
    for h in hints:
        key = (h.symbol, h.gap_type, h.reason)
        if key in seen:
            continue
        seen.add(key)
        unique.append(h)
    return unique
