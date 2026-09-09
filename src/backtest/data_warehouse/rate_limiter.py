"""接口限速 + 失败重试。

per-endpoint 的最小间隔（避免 akshare 底层被反爬拉黑），
配合指数退避重试。线程安全，将来若并行抓取可直接复用。
"""
from __future__ import annotations

import functools
import threading
import time
from typing import Any, Callable

from src.monitor.logger import agent_logger as logger

from .config import BACKOFF_BASE_SEC, ENDPOINT_INTERVALS, MAX_RETRIES


class _EndpointClock:
    """记录每个 endpoint 上一次调用时刻，强制最小间隔。"""

    def __init__(self):
        self._last_ts: dict[str, float] = {}
        self._locks: dict[str, threading.Lock] = {}
        self._registry_lock = threading.Lock()

    def _lock_for(self, endpoint: str) -> threading.Lock:
        with self._registry_lock:
            if endpoint not in self._locks:
                self._locks[endpoint] = threading.Lock()
            return self._locks[endpoint]

    def wait(self, endpoint: str) -> None:
        interval = ENDPOINT_INTERVALS.get(endpoint, ENDPOINT_INTERVALS["default"])
        lock = self._lock_for(endpoint)
        with lock:
            last = self._last_ts.get(endpoint, 0.0)
            elapsed = time.monotonic() - last
            wait = interval - elapsed
            if wait > 0:
                time.sleep(wait)
            self._last_ts[endpoint] = time.monotonic()


_clock = _EndpointClock()


def rate_limited(endpoint: str = "default", max_retries: int = MAX_RETRIES):
    """装饰器：函数调用前先按 endpoint 限速，失败按指数退避重试。

    被装饰函数应该是同步的 akshare 调用；返回值原样透传。
    捕获所有 Exception 触发重试，重试耗尽后重新抛出最后一次异常。
    """

    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            last_exc: Exception | None = None
            for attempt in range(1, max_retries + 1):
                _clock.wait(endpoint)
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    last_exc = e
                    if attempt < max_retries:
                        backoff = BACKOFF_BASE_SEC * (2 ** (attempt - 1))
                        logger.warning(
                            f"[rate_limited] {func.__name__} 第 {attempt} 次失败：{e}，"
                            f"{backoff:.1f}s 后重试"
                        )
                        time.sleep(backoff)
                    else:
                        logger.error(
                            f"[rate_limited] {func.__name__} 已重试 {max_retries} 次仍失败：{e}"
                        )
            assert last_exc is not None
            raise last_exc

        return wrapper

    return decorator
