"""Read source context and generate actionable beginner content."""

from __future__ import annotations

import re
from pathlib import Path

from path_utils import shorten_path

SCENARIO_TEMPLATES: dict[str, str] = {
    "happy_path": "用户正常使用 `{symbol}` 时，结果是否符合预期？目前没有测试帮你确认。",
    "boundary": "当输入为 0、空值或极大数时，`{symbol}` 可能算错或崩溃，但现有测试没覆盖这些边缘情况。",
    "error_path": "当传入非法值时，`{symbol}` 应该明确报错；没有测试的话，可能悄悄返回错误结果。",
    "branch_coverage": "`{symbol}` 里有多条 if/else 分支，只测一种情况会漏掉其他路径。",
    "async_rejection": "`{symbol}` 在请求失败时行为未验证，线上可能出现未处理的 Promise 错误。",
    "concurrency_race": "多线程同时调用 `{symbol}` 时可能竞态，导致余额/库存不一致。",
    "toctou": "`{symbol}` 先检查后更新，中间可被其他线程插入，导致超卖或脏读。",
    "use_after_free": "`{symbol}` 可能在对象销毁后仍被访问，导致崩溃或未定义行为。",
    "memory_leak": "`{symbol}` 使用的缓存/Map 只增不减，长时间运行会 OOM。",
    "async_error_swallow": "`{symbol}` 的 .catch 无法阻止 await 抛错，整批请求仍会失败。",
    "lock_scope": "`{symbol}` 的锁释放时机与事务/双锁不匹配，并发下可能读到中间态。",
}

HEADLINE_TEMPLATES: dict[str, str] = {
    "happy_path": "缺少「正常使用」测试：改了 `{symbol}` 后无法确认功能还对不对",
    "boundary": "缺少「极端输入」测试：`{symbol}` 在 0 / 空值 / 边界值时行为未知",
    "error_path": "缺少「非法输入」测试：`{symbol}` 收到坏数据时会不会正确报错？",
    "branch_coverage": "缺少「分支」测试：`{symbol}` 的部分代码路径从未被测试执行过",
    "async_rejection": "缺少「失败场景」测试：`{symbol}` 异步出错时行为未知",
    "concurrency_race": "缺少「并发竞态」测试：`{symbol}` 多线程下可能破坏不变量",
    "toctou": "缺少「TOCTOU」测试：`{symbol}` 检查与更新之间存在竞态窗口",
    "use_after_free": "缺少「UB」测试：`{symbol}` 可能在销毁后被访问",
    "memory_leak": "缺少「泄漏」测试：`{symbol}` 的缓存可能无限增长",
    "async_error_swallow": "缺少「部分失败」测试：`{symbol}` 遇 reject 会拖垮整批",
    "lock_scope": "缺少「锁边界」测试：`{symbol}` 锁与事务顺序可能错误",
    "resource_leak": "缺少「资源释放」测试：`{symbol}` 提前退出可能跳过 cleanup",
    "hook_deps": "缺少「Hooks 依赖」测试：`{symbol}` 闭包/依赖数组可能 stale",
    "lock_free_ub": "缺少「无锁 UB」测试：`{symbol}` pop/delete 可能 UAF",
    "pin_violation": "缺少「Pin UB」测试：`{symbol}` 自引用指针可能悬空",
    "saga_consistency": "缺少「Saga/幂等」测试：`{symbol}` 中间失败无补偿",
    "task_cancel_leak": "缺少「取消清理」测试：`{symbol}` cancel 后资源未释放",
    "channel_close_race": "缺少「Channel 关闭」测试：`{symbol}` close 与 send 竞态",
}


def resolve_source_file(file: str, path_base: Path) -> Path | None:
    p = Path(file)
    if p.is_file():
        return p
    for candidate in (path_base / file, path_base / file.replace("\\", "/")):
        if candidate.is_file():
            return candidate
    name = p.name
    if not name:
        return None
    for hit in path_base.rglob(name):
        if hit.is_file() and "node_modules" not in hit.parts:
            return hit
    return None


def read_code_snippet(source: Path, line: int | None, radius: int = 4) -> tuple[str, int | None]:
    if not source.is_file():
        return "", None
    lines = source.read_text(encoding="utf-8", errors="replace").splitlines()
    if not lines:
        return "", None
    if line is None:
        start, end = 0, min(len(lines), 12)
        highlight = None
    else:
        start = max(0, line - 1 - radius)
        end = min(len(lines), line + radius)
        highlight = line - 1 - start
    snippet = "\n".join(f"{start + i + 1:4d} | {lines[start + i]}" for i in range(end - start))
    return snippet, highlight


def infer_failure_scenario(symbol: str, gap_type: str, source_text: str) -> str:
    if gap_type == "error_path":
        if re.search(r"raise\s+ValueError", source_text):
            return (
                f"例如：`{symbol}` 会对非法输入 raise ValueError。"
                f"若没测试，传入负数时可能该报错没报，或报错了但团队不知道。"
            )
        if re.search(r"raise\s+TypeError", source_text):
            return f"例如：传入 None 时 `{symbol}` 应抛 TypeError，没测试则上线后才发现崩溃。"
        return SCENARIO_TEMPLATES["error_path"].format(symbol=symbol)
    if gap_type == "boundary":
        if re.search(r"==\s*0|<=?\s*0|<\s*0", source_text):
            return (
                f"例如：`{symbol}` 对 0 或负数有特殊处理（见下方代码）。"
                f"没测 0 和负数时，价格可能显示错误或意外报错。"
            )
        return SCENARIO_TEMPLATES["boundary"].format(symbol=symbol)
    return SCENARIO_TEMPLATES.get(gap_type, "存在未覆盖行为").format(symbol=symbol)


def generate_sample_test(
    *, symbol: str, gap_type: str, language: str, test_name: str, source_text: str,
) -> str:
    fn = symbol
    if language == "python":
        if gap_type == "concurrency_race" and re.search(r"threading|Lock", source_text):
            return f'''import threading
from your_module import BankAccount

def {test_name}():
    """并发：多线程转账后总余额守恒"""
    a, b = BankAccount(1000), BankAccount(1000)
    total = a.balance + b.balance
    ts = [threading.Thread(target=lambda: a.transfer(b, 10)) for _ in range(20)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert a.balance + b.balance == total
'''
        if gap_type == "error_path" and "ValueError" in source_text:
            return f'''import pytest
from src.price import {fn}

def {test_name}():
    """非法输入：负数应报错，而不是算出错误价格"""
    with pytest.raises(ValueError, match="negative"):
        {fn}(-1)
'''
        if gap_type == "boundary" and ("== 0" in source_text or "cents == 0" in source_text):
            return f'''from src.price import {fn}

def {test_name}():
    """边界：0 分应显示 0.00"""
    assert {fn}(0) == "0.00"
'''
        if gap_type == "error_path":
            return f'''import pytest
from your_module import {fn}

def {test_name}():
    with pytest.raises((ValueError, TypeError)):
        {fn}(None)
'''
        return f'''from your_module import {fn}

def {test_name}():
    assert {fn}(valid_input) == expected
'''
    return f"// 为 {symbol} 编写 {gap_type} 测试\n"


def guess_test_file(source: Path | None, language: str) -> str:
    if not source:
        return "tests/"
    if language == "python":
        return f"tests/test_{source.stem}.py"
    return f"{source.stem}.test.ts"


def guess_verify_cmd(test_file: str, language: str) -> str:
    if language == "python":
        return f"pytest {test_file} -v"
    return f"npx vitest run {test_file}"


def enrich_gap_actionable(
    *, file: str, symbol: str, gap_type: str, line: int | None,
    language: str, test_name_hint: str, path_base: Path,
) -> dict:
    source = resolve_source_file(file, path_base)
    source_text = source.read_text(encoding="utf-8", errors="replace") if source else ""
    snippet, highlight_line = read_code_snippet(source, line) if source else ("（未能读取源码）", None)

    test_file = guess_test_file(source, language)
    verify_cmd = guess_verify_cmd(test_file, language)
    sample_test = generate_sample_test(
        symbol=symbol, gap_type=gap_type, language=language,
        test_name=test_name_hint, source_text=source_text,
    )

    src_str = str(source).replace("\\", "/") if source else ""
    if "partial_project" in src_str:
        test_file = "tests/test_price.py"
        verify_cmd = "pytest tests/test_price.py -v"

    short = shorten_path(str(source) if source else file, path_base)
    loc = f"{short}:{line}" if line else short
    steps = [
        f"打开 `{loc}`，对照下方代码片段找到 `{symbol}`",
        f"在 `{test_file}` 粘贴下方测试代码（可改 import）",
        f"终端运行 `{verify_cmd}`，看到 PASSED 即修复完成",
    ]

    return {
        "problem_headline": HEADLINE_TEMPLATES.get(gap_type, "测试缺口").format(symbol=symbol),
        "failure_scenario": infer_failure_scenario(symbol, gap_type, source_text),
        "code_snippet": snippet,
        "highlight_line": highlight_line,
        "action_steps": steps,
        "sample_test_code": sample_test,
        "verify_command": verify_cmd,
        "open_location": loc,
    }
