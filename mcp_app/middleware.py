import functools
import logging
import threading
from typing import Any, Callable

logger = logging.getLogger("mcp_middleware")

_locks: dict[str, threading.Lock] = {}
_locks_lock = threading.Lock()


def _get_case_lock(case_id: str) -> threading.Lock:
    with _locks_lock:
        if case_id not in _locks:
            _locks[case_id] = threading.Lock()
        return _locks[case_id]


def _truncate_output(val: Any, max_len: int = 150000) -> Any:
    """Truncate extremely long strings in tool outputs."""
    if isinstance(val, str):
        if len(val) > max_len:
            return val[:max_len] + f"\n... [TRUNCATED: Exceeded {max_len} chars. Request narrower scope.]"
        return val
    elif isinstance(val, dict):
        return {k: _truncate_output(v, max_len) for k, v in val.items()}
    elif isinstance(val, list):
        return [_truncate_output(v, max_len) for v in val]
    return val


def mcp_tool_wrapper(func: Callable) -> Callable:
    """
    Middleware decorator for MCP tools that provides:
    1. Auditing & logging
    2. Global exception interception
    3. Idempotency / file concurrency locking per-case
    4. Safety truncation for huge outputs
    """
    @functools.wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        func_name = func.__name__
        logger.info(f"Invoking {func_name} | kwargs_keys: {list(kwargs.keys())}")

        # Basic heuristic to grab case_id for locking
        case_id = kwargs.get("case_id")
        if not case_id and args and isinstance(args[0], str) and "case" in args[0].lower():
            case_id = args[0]

        lock = _get_case_lock(case_id) if case_id else None

        try:
            if lock:
                lock.acquire()
            
            result = func(*args, **kwargs)
            return _truncate_output(result)
            
        except Exception as e:
            logger.error(f"Tool {func_name} failed: {e}", exc_info=True)
            return {
                "ok": False,
                "error": f"Internal MCP Error ({type(e).__name__}): {str(e)}",
                "suggestion": "Review parameters or check system state.",
            }
        finally:
            if lock:
                lock.release()

    return wrapper
