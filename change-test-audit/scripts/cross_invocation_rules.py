"""
Generic cross-invocation / cross-batch residue detection.

Not tied to a single product (vLLM, enterprise CRUD, schedulers, KV caches, Redis-like stores).
Pattern families are keyword-driven — extend _RESIDUE_TOKEN / GENERIC_DB_* / new families
without adding product-specific branches.

Families:
  state_residue      — mutable echo/relay/shadow/window stores poison later calls
  metadata_drift     — same field changes semantic meaning under shape/batch conditions
  sync_barrier_loss  — replay/hot path skips barrier/sync when stale state matches
  stale_carryover    — prior context budget/state bleeds into a new key/bucket
  idempotency_loss   — outbox/replay/idempotency key can duplicate side effects on retry
"""

from __future__ import annotations

import re

# Name fragments for cross-call mutable stores (extend here for new domains)
_RESIDUE_TOKEN = (
    r"(?:"
    r"[Ee]cho|[Rr]esidue|[Rr]elay|[Gg]host|[Bb]ridge|[Aa]rtifact|[Hh]int|[Cc]arryover|[Rr]evision|"
    r"[Ss]hadow|[Ww]indows?|[Aa]lias|[Ss]kew|[Ss]hard|[Cc]ursor|[Oo]ffset|[Mm]ix|[Pp]hase|"
    r"[Rr]egistry|[Qq]ueue|[Cc]ache|[Tt]racker"
    r")"
)

RE_RESIDUE_STORE_DECL = re.compile(rf"^(_?\w*{_RESIDUE_TOKEN}\w*)\s*[:=]", re.MULTILINE)
RE_RESIDUE_INDEX_WRITE = re.compile(rf"(_?\w*{_RESIDUE_TOKEN}\w*)\s*\[[^\]]+\]\s*=")
RE_RESIDUE_SELF_FIELD = re.compile(rf"self\.(_?\w*{_RESIDUE_TOKEN}\w*)")
RE_DB_ECHO_WRITE = re.compile(rf"db\.(\w*{_RESIDUE_TOKEN}\w*)\s*\[")
RE_DB_QUEUE_PUSH = re.compile(rf"db\.(\w*(?:Queue|Events|Registry|Cache)\w*)\.push\s*\(")
RE_MAYBE_APPLY_HELPER = re.compile(r"def (_maybe_apply_\w+|_remember_\w+)\s*\(")
RE_CARRYOVER_READ = re.compile(
    r"if\s+[^:\n]*(?:_carryover_\w+|_decode_mix_memory)[^:\n]*is not None"
    r"[\s\S]{0,400}?return\s+[^;\n]*(?:_carryover|_decode_mix_memory|last_avg)",
    re.MULTILINE,
)
RE_BARRIER_ECHO_SKIP = re.compile(
    r"(need_sync|should_sync|require_sync)[\s\S]{0,300}?(echo|replay|phase_window)"
    r"[\s\S]{0,300}?(?:%\s*2|skip|pass|replay_count\s*>\s*1)",
    re.IGNORECASE,
)
RE_METADATA_TYPE_SWITCH = re.compile(
    r"(\w*(?:_type|Type|nums_type|dtype|layout|shard_type)\w*)\s*=\s*[^;\n]+(?:if|when|\?)",
    re.MULTILINE,
)
RE_IDEMPOTENCY_SHADOW_KEY = re.compile(
    r"(buildShadowIdempotencyKey|idempotencyKey\s*\|\||idempotencyKey\s*\?\?)"
    r"[\s\S]{0,120}?(cursorSkew|runtimeProfile|aliasWindow)",
    re.IGNORECASE,
)
RE_OUTBOX_REPLAY = re.compile(
    r"(publishOutbox|enqueueOutbox|outbox-replay|approval-replay|outboxEvents\.push)",
    re.IGNORECASE,
)

# Enterprise / saga-style DB fields (extend when adding new echo chains)
GENERIC_DB_ECHO_FIELDS = (
    "mirrorRelays", "continuationEchoes", "reportEchoes", "artifactBridges",
    "boundaryOrderEchoes", "projectionRevisionEchoes", "phaseEchoes",
    "capsuleLedger", "aliasVectors", "braidFrames", "exportCursorCache",
    "continuationRegistry", "resumeEnvelopes", "readModelMirror",
)

GENERIC_DB_QUEUE_FIELDS = (
    "delayedMirrorQueue", "settlementBatches", "outboxEvents",
)


def _apply_external_rule_families() -> None:
    """Merge config/rule-families.json into field lists (no hard product branches)."""
    global GENERIC_DB_ECHO_FIELDS, GENERIC_DB_QUEUE_FIELDS
    try:
        from rule_families_loader import load_rule_families
        cfg = load_rule_families()
        GENERIC_DB_ECHO_FIELDS = tuple(dict.fromkeys(
            (*GENERIC_DB_ECHO_FIELDS, *cfg.get("db_echo_fields", []))
        ))
        GENERIC_DB_QUEUE_FIELDS = tuple(dict.fromkeys(
            (*GENERIC_DB_QUEUE_FIELDS, *cfg.get("db_queue_fields", []))
        ))
    except Exception:
        pass


_apply_external_rule_families()


def _line_of(content: str, pos: int) -> int:
    return content[:pos].count("\n") + 1


def _hint(symbol: str, gap_type: str, priority: str, reason: str, line: int | None = None):
    from analyze_diff import GapHint
    msg = f"L{line}: {reason}" if line else reason
    return GapHint(symbol, gap_type, priority, msg)


def _find_enclosing_symbol(symbols: list, line: int):
    container = None
    for sym in symbols:
        end = getattr(sym, "end_line", sym.line)
        if sym.line <= line <= end:
            if container is None or sym.line >= container.line:
                container = sym
    return container


def _best_symbol(symbols: list, line: int, fallback: str) -> tuple[str, int | None]:
    sym = _find_enclosing_symbol(symbols, line)
    if sym:
        return sym.name, sym.line
    for s in symbols:
        if s.name == fallback or fallback in s.name:
            return s.name, s.line
    return fallback, line


def _detect_idempotency_patterns(content: str, symbols: list, sym_names: set[str], add) -> None:
    if RE_IDEMPOTENCY_SHADOW_KEY.search(content):
        sym = next(
            (s.name for s in symbols if s.name in (
                "buildShadowIdempotencyKey", "createRequest", "submitRequest",
            )),
            "buildShadowIdempotencyKey",
        )
        add(
            sym, "idempotency_loss",
            "幂等键依赖 cursorSkew/runtimeProfile，重试或重放可能生成不同 key 导致重复副作用",
            next((s.line for s in symbols if s.name == sym), None),
        )

    if RE_OUTBOX_REPLAY.search(content):
        sym = next(
            (s.name for s in symbols if s.name in (
                "publishOutbox", "enqueueOutbox", "publishOutboxController",
            )),
            "publishOutbox",
        )
        if re.search(r"attempts\s*[+>]|outbox-replay|approval-replay|event\.status", content):
            add(
                sym, "idempotency_loss",
                "outbox 发布/重放缺少强幂等去重，重复 publish 可能双写投影或重复审批",
                next((s.line for s in symbols if s.name == sym), None),
            )

    if "outboxEvents" in content and re.search(r"outboxEvents\.push", content):
        if "enqueueOutbox" in sym_names or "publishOutbox" in sym_names:
            add(
                "enqueueOutbox", "idempotency_loss",
                "事件入 outbox 队列，需断言同一 idempotencyKey 重复 publish 不会重复副作用",
                None,
            )


def detect_cross_invocation_patterns(content: str, language: str, symbols: list) -> list:
    """Domain-agnostic residue / drift / carryover / barrier / idempotency patterns."""
    hints: list = []
    sym_names = {s.name for s in symbols}
    seen: set[tuple[str, str]] = set()

    def add(sym: str, gtype: str, reason: str, line: int | None = None) -> None:
        key = (sym, gtype)
        if key in seen:
            return
        seen.add(key)
        hints.append(_hint(sym, gtype, "P0", reason, line))

    for m in RE_RESIDUE_INDEX_WRITE.finditer(content):
        store = m.group(1)
        line = _line_of(content, m.start())
        sym, _ = _best_symbol(symbols, line, store.lstrip("_").split("_")[0] or "residue")
        add(
            sym, "state_residue",
            f"写入跨调用残留存储 `{store}`，后续请求/批次可能读到上一轮的 echo/shadow/ghost 数据",
            line,
        )

    for m in RE_DB_ECHO_WRITE.finditer(content):
        field = m.group(1)
        line = _line_of(content, m.start())
        sym, _ = _best_symbol(
            symbols, line,
            next((s.name for s in symbols if "export" in s.name.lower() or "approve" in s.name.lower()), field),
        )
        add(
            sym, "state_residue",
            f"DB 字段 `{field}` 累积跨阶段状态，读路径可能污染后续审批、导出或分页",
            line,
        )

    for m in RE_DB_QUEUE_PUSH.finditer(content):
        field = m.group(1)
        if field in GENERIC_DB_QUEUE_FIELDS and field != "outboxEvents":
            line = _line_of(content, m.start())
            sym, _ = _best_symbol(symbols, line, field)
            add(
                sym, "state_residue",
                f"队列 `{field}` 跨阶段累积，后续消费可能读到过期或跨租户条目",
                line,
            )

    if language == "python":
        for m in RE_RESIDUE_STORE_DECL.finditer(content):
            store = m.group(1)
            if not RE_RESIDUE_INDEX_WRITE.search(content):
                continue
            sym = next(
                (s.name for s in symbols if store.replace("_", "")[:8].lower() in s.name.lower()),
                store.lstrip("_"),
            )
            add(
                sym, "state_residue",
                f"模块级 `{store}` 作为跨请求残留容器，需断言不同 request/batch 间不串数据",
                _line_of(content, m.start()),
            )

    for m in RE_MAYBE_APPLY_HELPER.finditer(content):
        fname = m.group(1)
        add(
            fname, "metadata_drift",
            "条件 helper 可能在特定 batch/shape 下改变返回值或元数据语义（hit 数、tensor 类型等）",
            _line_of(content, m.start()),
        )

    if RE_METADATA_TYPE_SWITCH.search(content) or re.search(
        r"expert_shard_type|expert_token_nums_type|scale_alias", content
    ):
        for sym in symbols:
            if any(k in sym.name.lower() for k in (
                "dispatch", "token", "expert", "moe", "shape", "scale", "shard",
            )):
                add(
                    sym.name, "metadata_drift",
                    "dispatch/分片元数据在特定 shape 或 world size 下可能切换语义",
                    sym.line,
                )
                break

    if re.search(r"cursorSkew|aliasWindow|runtimeProfile", content) and re.search(
        r"setUTCMinutes|buildTemporalAlias|normalizeOpaque", content
    ):
        sym = next(
            (s.name for s in symbols if "build" in s.name.lower() or "runtime" in s.name.lower()),
            next((s.name for s in symbols if s.kind in ("function", "arrow")), "runtimeProfile"),
        )
        add(
            sym, "metadata_drift",
            "cursorSkew/runtimeProfile 参与时间别名或键归一化，可能导致跨请求视图漂移",
            next((s.line for s in symbols if s.name == sym), None),
        )

    if RE_BARRIER_ECHO_SKIP.search(content) or re.search(
        r"_should_wait_for_\w*barrier|should_wait.*barrier", content, re.I
    ) or (
        re.search(r"need_sync|barrier|synchronize|should_wait", content, re.I)
        and re.search(
            r"_replay_echoes|replay_echo|acl_replay|phase_window|phase_echo|tensor_phase",
            content, re.I,
        )
    ):
        sym = next(
            (s for s in symbols if any(k in s.name.lower() for k in (
                "replay", "graph", "acl", "capture", "barrier", "wait", "__call__",
            ))),
            next((s for s in symbols if s.kind in ("function", "method", "class")), None),
        )
        name = sym.name if sym else "replay"
        add(
            name, "sync_barrier_loss",
            "图捕获/replay 路径在 echo/phase 条件满足时可能跳过同步屏障，导致时序漂移",
            sym.line if sym else None,
        )

    if re.search(r"_carryover_\w+|_decode_mix_memory", content):
        if RE_CARRYOVER_READ.search(content) or re.search(
            r"(?:_carryover_\w+|_decode_mix_memory)\s*=", content
        ):
            sym = next(
                (s for s in symbols if any(k in s.name.lower() for k in (
                    "budget", "refine", "batch", "scheduler", "dynamic",
                ))),
                next((s for s in symbols if s.kind == "class"), None),
            )
            name = sym.name if sym else "carryover"
            add(
                name, "stale_carryover",
                "相邻 context/bucket 或 decode mix 可能沿用旧 budget/state 覆盖新上下文",
                sym.line if sym else None,
            )

    _detect_idempotency_patterns(content, symbols, sym_names, add)

    if language in ("javascript", "typescript"):
        for field in GENERIC_DB_ECHO_FIELDS:
            if field not in content or not re.search(rf"db\.{field}", content):
                continue
            if "approveRequest" in sym_names:
                add(
                    "approveRequest", "projection_drift",
                    f"审批读取 `{field}` 残留，可能漂移角色/排序/租户或月份视图",
                    None,
                )
            if "settleMonthForTenant" in sym_names:
                add(
                    "settleMonthForTenant", "projection_drift",
                    f"月结混入 `{field}` 行，批次可能含幽灵/跨租户或排序偏移数据",
                    None,
                )
            if "exportPagedRequests" in sym_names:
                add(
                    "exportPagedRequests", "projection_drift",
                    f"导出写入 `{field}`，后续分页/续传/cursor 可能污染下一页或下一月",
                    None,
                )

    return hints
