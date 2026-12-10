"""网格交易选股 Service

MVP 策略：
- /candidates：同步调用 screen_candidates()，耗时约 1-3 分钟
- /params/{symbol}：同步调用 generate_grid_params()

缓存：
- 用 asyncio-friendly lock 避免并发全市场扫描
- 结果缓存 24h，前端"刷新"按钮强制重算
"""
from __future__ import annotations

import asyncio
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Optional

from src.monitor.logger import get_services_logger
from src.stock_screening.grid_screener import (
    ScreenParams,
    screen_candidates,
    generate_grid_params,
)

logger = get_services_logger()

_CACHE_TTL_SEC = 24 * 3600

# 专用线程池：避免网格筛选（1-3 分钟）耗尽 FastAPI default pool 影响其他接口
# max_workers=2：允许一次 screen + 一次 params 并发，但不会堆叠多个 screen
_EXECUTOR = ThreadPoolExecutor(max_workers=2, thread_name_prefix='grid-screener')


class GridScreenerService:
    def __init__(self):
        self._cache: dict[str, dict] = {}
        self._lock = asyncio.Lock()

    def _cache_key(self, params: ScreenParams, top_n: int, fetch_prices: bool) -> str:
        # 用固定精度格式化 float 防止 30000.0 vs 30000 产生不同 key
        return (
            f"{params.start_date}:{params.end_date}:{int(params.exclude_bear)}:"
            f"{float(params.capital):.1f}:"
            f"{float(params.max_range_ratio):.4f}:"
            f"{float(params.max_30d_move_pct):.2f}:"
            f"{int(top_n)}:{int(fetch_prices)}"
        )

    async def get_candidates(
        self,
        capital: float = 30_000,
        exclude_bear: bool = True,
        max_range_ratio: float = 1.30,
        max_30d_move: float = 20.0,
        top_n: int = 30,
        force_refresh: bool = False,
        fetch_prices: bool = True,
    ) -> dict:
        params = ScreenParams(
            capital=capital,
            exclude_bear=exclude_bear,
            max_range_ratio=max_range_ratio,
            max_30d_move_pct=max_30d_move,
        )
        key = self._cache_key(params, top_n, fetch_prices)

        if not force_refresh and key in self._cache:
            entry = self._cache[key]
            if time.time() - entry['ts'] < _CACHE_TTL_SEC:
                logger.debug(f"网格候选 cache hit: {key}")
                return {
                    'candidates': entry['data'],
                    'cached_at': entry['ts'],
                    'from_cache': True,
                    'total_screened': entry.get('total_screened', 0),
                }

        async with self._lock:
            # 双检
            if not force_refresh and key in self._cache:
                entry = self._cache[key]
                if time.time() - entry['ts'] < _CACHE_TTL_SEC:
                    return {
                        'candidates': entry['data'],
                        'cached_at': entry['ts'],
                        'from_cache': True,
                        'total_screened': entry.get('total_screened', 0),
                    }

            logger.debug(f"开始网格候选筛选: capital={capital}, exclude_bear={exclude_bear}")
            loop = asyncio.get_running_loop()

            def _run():
                return screen_candidates(
                    params=params,
                    top_n=top_n,
                    fetch_prices=fetch_prices,
                )

            # 跑在专用 executor 避免打爆 default pool
            candidates = await loop.run_in_executor(_EXECUTOR, _run)
            data = [c.to_dict() for c in candidates]
            self._cache[key] = {
                'ts': time.time(),
                'data': data,
                'total_screened': len(candidates),
            }
            logger.debug(f"筛选完成: 返回 {len(data)} 只候选")
            return {
                'candidates': data,
                'cached_at': self._cache[key]['ts'],
                'from_cache': False,
                'total_screened': len(candidates),
            }

    async def get_grid_params(
        self,
        symbol: str,
        capital: float = 30_000,
        grid_pct: float = 0.02,
        upper_pct: float = 0.20,
        lower_pct: float = 0.15,
        base_hold_pct: float = 0.40,
        real_price: Optional[float] = None,
    ) -> dict:
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(
            _EXECUTOR,
            lambda: generate_grid_params(
                symbol=symbol, capital=capital, grid_pct=grid_pct,
                upper_pct=upper_pct, lower_pct=lower_pct,
                base_hold_pct=base_hold_pct, real_price=real_price,
            ),
        )


_service: Optional[GridScreenerService] = None


def get_grid_screener_service() -> GridScreenerService:
    global _service
    if _service is None:
        _service = GridScreenerService()
    return _service
