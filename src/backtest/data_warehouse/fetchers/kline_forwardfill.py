"""kline 前向增量：往后补齐已有 parquet 到 FETCH_END_DATE。

- 读 kline 文件 max_date
- 若 max_date >= FETCH_END_DATE：skip
- 否则调 sina `stock_zh_a_daily(start=max_date+1, end=FETCH_END_DATE)` 增量合并
"""
from __future__ import annotations

import time
from datetime import datetime, timedelta
from pathlib import Path

import akshare as ak
import pandas as pd
from tqdm import tqdm

from src.monitor.logger import agent_logger as logger

from ..config import DIR_KLINE, DIR_META, FETCH_END_DATE
from ..rate_limiter import rate_limited
from ..storage import exists, read_parquet, write_parquet

# 载入交易日历
_TRADE_CAL = set(read_parquet(DIR_META / "trade_cal.parquet")["trade_date"].astype(str).tolist())


@rate_limited("sina")
def _fetch_segment(sina_symbol: str, start: str, end: str) -> pd.DataFrame:
    return ak.stock_zh_a_daily(
        symbol=sina_symbol, start_date=start, end_date=end, adjust="qfq",
    )


def _normalize(raw: pd.DataFrame) -> pd.DataFrame:
    df = raw.copy()
    df["trade_date"] = pd.to_datetime(df["date"]).dt.strftime("%Y%m%d")
    prev_close = df["close"].shift(1)
    df["change"] = df["close"] - prev_close
    df["pct_change"] = df["change"] / prev_close * 100
    df["amplitude_pct"] = (df["high"] - df["low"]) / prev_close * 100
    df["volume"] = df["volume"] / 100.0
    df["turnover_pct"] = df["turnover"] * 100.0
    # akshare 新版可能不返回 circulating_market_cap；用 outstanding_share × close 近似
    if "circulating_market_cap" not in df.columns:
        df["circulating_market_cap"] = df["outstanding_share"] * df["close"]
    return df[[
        "trade_date", "open", "close", "high", "low", "volume",
        "pct_change", "amplitude_pct", "change",
        "turnover_pct", "outstanding_share", "circulating_market_cap",
    ]]


def _forwardfill_one(symbol: str, market: str) -> str:
    path = DIR_KLINE / f"{symbol}.parquet"
    if not exists(path):
        return "no_file"
    existing = read_parquet(path)
    if existing.empty:
        return "no_file"
    max_date = existing["trade_date"].max()
    if max_date >= FETCH_END_DATE:
        return "skip"
    start_date = (datetime.strptime(max_date, "%Y%m%d") + timedelta(days=1)).strftime("%Y%m%d")
    # 新窗口内无交易日？直接 skip
    if not any(start_date <= d <= FETCH_END_DATE for d in _TRADE_CAL):
        return "skip"
    try:
        sina_symbol = f"{market}{symbol}"
        raw = _fetch_segment(sina_symbol, start_date, FETCH_END_DATE)
        if raw is None or raw.empty:
            return "skip"
        new = _normalize(raw)
        merged = pd.concat([existing, new], ignore_index=True)
        merged = merged.drop_duplicates(subset=["trade_date"]).sort_values("trade_date").reset_index(drop=True)
        write_parquet(merged, path)
        return "ok"
    except Exception as e:
        logger.error(f"[kline_ff] {symbol} 增量失败：{e}")
        return "fail"


def fetch_and_save() -> dict:
    stock_list = read_parquet(DIR_META / "stock_list.parquet")
    stock_list = stock_list[stock_list["symbol"].str.startswith(("00", "60"))]
    pairs = list(zip(stock_list["symbol"].tolist(), stock_list["market"].tolist()))
    logger.info(f"[kline_ff] 开始前向增量 {len(pairs)} 只主板股到 {FETCH_END_DATE}")

    counts = {"ok": 0, "skip": 0, "fail": 0, "no_file": 0}
    fail_syms: list[str] = []
    for sym, mkt in tqdm(pairs, desc="kline_ff"):
        status = _forwardfill_one(sym, mkt)
        counts[status] += 1
        if status == "fail":
            fail_syms.append(sym)

    logger.info(f"[kline_ff] 完成：{counts}")
    if fail_syms:
        (DIR_KLINE / "_forwardfill_failed.txt").write_text("\n".join(fail_syms), encoding="utf-8")
    return counts


if __name__ == "__main__":
    fetch_and_save()
