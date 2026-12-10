"""网格交易选股 Service

缓存分两层（Review M2）：
- `_metrics_cache`：全市场原始指标，key=(start_date, end_date, exclude_bear)，TTL 24h
  复用 → 用户改阈值参数只需重新 filter（毫秒级），不重扫 5000 股
- `_result_cache`：带完整参数的最终结果（含实时价），TTL 24h

超时：
- screen_candidates 挂 asyncio.wait_for，180s 内返回；超时取消 future（Review FM4）
"""
from __future__ import annotations

import asyncio
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Optional

from src.monitor.logger import get_services_logger
from src.stock_screening.grid_screener import (
    Candidate,
    ScreenParams,
    screen_candidates,
    compute_all_metrics,
    generate_grid_params,
)

logger = get_services_logger()

_CACHE_TTL_SEC = 24 * 3600
_SCREEN_TIMEOUT_SEC = 180

# 专用线程池：防 1-3 分钟筛选打爆 FastAPI default pool
_EXECUTOR = ThreadPoolExecutor(max_workers=2, thread_name_prefix='grid-screener')


class GridScreenerService:
    def __init__(self):
        self._metrics_cache: dict[str, dict] = {}   # 原始指标（无参数过滤）
        self._result_cache: dict[str, dict] = {}    # 带阈值 + 实时价的最终结果
        self._metrics_lock = asyncio.Lock()
        self._result_lock = asyncio.Lock()

    def _metrics_key(self, params: ScreenParams) -> str:
        """原始指标 key：只用"影响指标计算"的参数
        （排除熊市 + daily_amp_threshold + 公告过滤 会影响候选集）"""
        return (
            f"{params.start_date}:{params.end_date}:{int(params.exclude_bear)}:"
            f"{params.bear_start}:{params.bear_end}:"
            f"{float(params.daily_amp_threshold_pct):.2f}:"
            f"{int(params.exclude_announcement_risk)}"
        )

    def _result_key(self, params: ScreenParams, top_n: int, fetch_prices: bool) -> str:
        """最终结果 key：包含所有阈值 + top_n + 是否拉价 + 公告过滤开关"""
        return (
            f"{params.start_date}:{params.end_date}:{int(params.exclude_bear)}:"
            f"{params.bear_start}:{params.bear_end}:"
            f"{float(params.capital):.1f}:"
            f"{float(params.max_range_ratio):.4f}:"
            f"{float(params.max_30d_move_pct):.2f}:"
            f"{float(params.min_cum_1y_pct):.2f}:{float(params.max_cum_1y_pct):.2f}:"
            f"{float(params.min_cum_60d_pct):.2f}:{float(params.max_cum_60d_pct):.2f}:"
            f"{float(params.daily_amp_threshold_pct):.2f}:"
            f"{float(params.min_daily_amp_hit_ratio):.3f}:"
            f"{int(params.exclude_announcement_risk)}:"
            f"{int(top_n)}:{int(fetch_prices)}"
        )

    async def _get_metrics_list(self, params: ScreenParams) -> list[Candidate]:
        """获取缓存的原始指标 list；若无则异步计算。"""
        key = self._metrics_key(params)
        if key in self._metrics_cache:
            entry = self._metrics_cache[key]
            if time.time() - entry['ts'] < _CACHE_TTL_SEC:
                return entry['data']

        async with self._metrics_lock:
            if key in self._metrics_cache:
                entry = self._metrics_cache[key]
                if time.time() - entry['ts'] < _CACHE_TTL_SEC:
                    return entry['data']

            logger.debug(f"[grid] 开始算原始指标: {key}")
            loop = asyncio.get_running_loop()

            def _run():
                return compute_all_metrics(
                    params.start_date, params.end_date,
                    params.exclude_bear, params.bear_start, params.bear_end,
                    daily_amp_threshold_pct=params.daily_amp_threshold_pct,
                    exclude_announcement_risk=params.exclude_announcement_risk,
                )

            metrics = await asyncio.wait_for(
                loop.run_in_executor(_EXECUTOR, _run),
                timeout=_SCREEN_TIMEOUT_SEC,
            )
            self._metrics_cache[key] = {'ts': time.time(), 'data': metrics}
            logger.debug(f"[grid] 原始指标算完: {len(metrics)} 只")
            return metrics

    async def get_candidates(
        self,
        capital: float = 30_000,
        exclude_bear: bool = True,
        max_range_ratio: float = 1.30,
        max_30d_move: float = 20.0,
        daily_amp_threshold_pct: float = 2.0,
        min_daily_amp_hit_ratio: float = 0.40,
        exclude_announcement_risk: bool = True,
        top_n: int = 30,
        force_refresh: bool = False,
        fetch_prices: bool = True,
    ) -> dict:
        params = ScreenParams(
            capital=capital,
            exclude_bear=exclude_bear,
            max_range_ratio=max_range_ratio,
            max_30d_move_pct=max_30d_move,
            daily_amp_threshold_pct=daily_amp_threshold_pct,
            min_daily_amp_hit_ratio=min_daily_amp_hit_ratio,
            exclude_announcement_risk=exclude_announcement_risk,
        )
        rkey = self._result_key(params, top_n, fetch_prices)

        if not force_refresh and rkey in self._result_cache:
            entry = self._result_cache[rkey]
            if time.time() - entry['ts'] < _CACHE_TTL_SEC:
                logger.debug(f"[grid] 结果 cache hit: {rkey}")
                return {
                    'candidates': entry['data'],
                    'cached_at': entry['ts'],
                    'from_cache': True,
                    'total_screened': entry.get('total_screened', 0),
                }

        async with self._result_lock:
            if not force_refresh and rkey in self._result_cache:
                entry = self._result_cache[rkey]
                if time.time() - entry['ts'] < _CACHE_TTL_SEC:
                    return {
                        'candidates': entry['data'],
                        'cached_at': entry['ts'],
                        'from_cache': True,
                        'total_screened': entry.get('total_screened', 0),
                    }

            # 复用原始指标（24h 缓存），只重做 filter + 拉价
            metrics = await self._get_metrics_list(params)

            loop = asyncio.get_running_loop()

            def _run():
                return screen_candidates(
                    params=params,
                    top_n=top_n,
                    fetch_prices=fetch_prices,
                    precomputed_metrics=metrics,
                )

            try:
                candidates = await asyncio.wait_for(
                    loop.run_in_executor(_EXECUTOR, _run),
                    timeout=_SCREEN_TIMEOUT_SEC,
                )
            except asyncio.TimeoutError:
                logger.warning(f"[grid] 筛选超时 {_SCREEN_TIMEOUT_SEC}s: {rkey}")
                raise

            data = [c.to_dict() for c in candidates]
            self._result_cache[rkey] = {
                'ts': time.time(),
                'data': data,
                'total_screened': len(candidates),
            }
            logger.debug(f"[grid] 筛选完成: 返回 {len(data)} 只")
            return {
                'candidates': data,
                'cached_at': self._result_cache[rkey]['ts'],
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
