"""股票 → 行业映射。

用 tushare `stock_basic` 接口拿全市场股票的行业分类（tushare industry 字段，
基本对齐申万一级行业口径）。只需要一次调用，落到 backtest_data/meta/stock_industry.parquet。

字段：
- ts_code, symbol, name, area, industry, market
"""
from __future__ import annotations

import pandas as pd

from src.monitor.logger import agent_logger as logger

from ..config import DIR_META
from ..fetchers.fund_flow_tushare import _get_pro
from ..rate_limiter import rate_limited
from ..storage import write_parquet


@rate_limited("tushare")
def _fetch_stock_basic() -> pd.DataFrame:
    return _get_pro().stock_basic(
        exchange="",
        list_status="L",
        fields="ts_code,symbol,name,area,industry,market",
    )


def fetch_and_save() -> pd.DataFrame:
    logger.info("[stock_industry] 抓取 tushare stock_basic ...")
    df = _fetch_stock_basic()
    # 只留主板 00/60
    df = df[df["symbol"].str.startswith(("00", "60"))]
    out = DIR_META / "stock_industry.parquet"
    write_parquet(df, out)
    logger.info(f"[stock_industry] 已写入 {out}，共 {len(df)} 只，行业数 {df['industry'].nunique()}")
    return df
