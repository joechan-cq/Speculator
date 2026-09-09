"""交易日历。

akshare `tool_trade_date_hist_sina` 返回沪深两市历史交易日列表。
落到 backtest_data/meta/trade_cal.parquet，字段：trade_date（YYYYMMDD 字符串）。
"""
from __future__ import annotations

import akshare as ak
import pandas as pd

from src.monitor.logger import agent_logger as logger

from ..config import DIR_META, FETCH_END_DATE, FETCH_START_DATE
from ..rate_limiter import rate_limited
from ..storage import write_parquet


@rate_limited("sina")
def _fetch_trade_dates() -> pd.DataFrame:
    return ak.tool_trade_date_hist_sina()


def fetch_and_save() -> pd.DataFrame:
    logger.info("[trade_cal] 抓取交易日历 ...")
    df = _fetch_trade_dates()
    # akshare 返回 trade_date 列（datetime.date），转成 YYYYMMDD 字符串
    df["trade_date"] = pd.to_datetime(df["trade_date"]).dt.strftime("%Y%m%d")

    # 只保留 fetch 窗口内的日期（含 buffer）
    df = df[(df["trade_date"] >= FETCH_START_DATE) & (df["trade_date"] <= FETCH_END_DATE)]
    df = df.sort_values("trade_date").reset_index(drop=True)

    out = DIR_META / "trade_cal.parquet"
    write_parquet(df, out)
    logger.info(f"[trade_cal] 已写入 {out}，共 {len(df)} 个交易日")
    return df
