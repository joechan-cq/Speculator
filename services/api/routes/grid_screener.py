"""网格选股 API 路由"""
from typing import Optional

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from services.services.grid_screener_service import get_grid_screener_service
from src.monitor.logger import get_services_logger

logger = get_services_logger()

router = APIRouter(prefix="/grid-screener", tags=["网格选股"])


class GridParamsRequest(BaseModel):
    symbol: str = Field(..., min_length=6, max_length=6)
    capital: float = Field(30_000, ge=1000, le=10_000_000)
    grid_pct: float = Field(0.02, gt=0, le=0.10)       # 防 0 / 过大
    upper_pct: float = Field(0.20, gt=0, le=0.50)
    lower_pct: float = Field(0.15, gt=0, le=0.50)
    base_hold_pct: float = Field(0.40, ge=0, lt=1.0)
    real_price: Optional[float] = Field(None, gt=0)


@router.get("/candidates")
async def get_candidates(
    capital: float = Query(30_000, ge=1000, le=10_000_000, description="资金规模(元)"),
    exclude_bear: bool = Query(True, description="排除熊市期"),
    max_range_ratio: float = Query(1.30, ge=1.05, le=2.0, description="年内 high/low 比值上限"),
    max_30d_move: float = Query(20.0, ge=10.0, le=40.0, description="30 日累计涨跌上限 %"),
    daily_amp_threshold_pct: float = Query(2.0, ge=1.0, le=10.0, description="日内振幅阈值 %（通常和 grid_pct 匹配）"),
    min_daily_amp_hit_ratio: float = Query(0.40, ge=0.0, le=1.0, description="近 30 日满足阈值的天数占比"),
    exclude_announcement_risk: bool = Query(True, description="公告反向过滤：剔除近期有减持/业绩预减/立案等重大事件的股票"),
    top_n: int = Query(30, ge=5, le=100),
    force_refresh: bool = Query(False),
    fetch_prices: bool = Query(True),
):
    """返回网格交易候选股列表"""
    import asyncio
    try:
        svc = get_grid_screener_service()
        result = await svc.get_candidates(
            capital=capital,
            exclude_bear=exclude_bear,
            max_range_ratio=max_range_ratio,
            max_30d_move=max_30d_move,
            daily_amp_threshold_pct=daily_amp_threshold_pct,
            min_daily_amp_hit_ratio=min_daily_amp_hit_ratio,
            exclude_announcement_risk=exclude_announcement_risk,
            top_n=top_n,
            force_refresh=force_refresh,
            fetch_prices=fetch_prices,
        )
        return {"code": 200, "data": result}
    except asyncio.TimeoutError:
        logger.warning("网格候选筛选超时")
        return {"code": 504, "message": "筛选超时（>180s），请稍后重试", "data": None}
    except Exception as e:
        logger.error(f"网格候选筛选失败：{e}", exc_info=True)
        return {"code": 500, "message": str(e), "data": None}


@router.post("/grid-params")
async def get_grid_params(request: GridParamsRequest):
    """为单只股票生成网格参数"""
    try:
        svc = get_grid_screener_service()
        params = await svc.get_grid_params(
            symbol=request.symbol,
            capital=request.capital,
            grid_pct=request.grid_pct,
            upper_pct=request.upper_pct,
            lower_pct=request.lower_pct,
            base_hold_pct=request.base_hold_pct,
            real_price=request.real_price,
        )
        return {"code": 200, "data": params}
    except Exception as e:
        logger.error(f"生成网格参数失败：{e}", exc_info=True)
        return {"code": 500, "message": str(e), "data": None}
