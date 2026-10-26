"""kline 历史回补：往前补齐已有 parquet 到 BACKFILL_START。

逻辑：
- 对每只主板股的现有 parquet，读最早日期
- 若 min_date <= BACKFILL_START：skip（已覆盖）
- 否则调 sina `stock_zh_a_daily(start=BACKFILL_START, end=<min_date 前一日>)`
  拿到早期段，normalize → concat 回原 parquet → 去重 sort → 覆盖写回

5s/call（走 rate_limiter sina），断点续跑。
"""
from __future__ import annotations

from datetime import datetime, timedelta

import akshare as ak
import pandas as pd
from tqdm import tqdm

from src.monitor.logger import agent_logger as logger

from ..config import DIR_KLINE, DIR_META
from ..rate_limiter import rate_limited
from ..storage import exists, read_parquet, write_parquet

BACKFILL_START = "20250101"

# 载入交易日历，用于判断 fetch 范围是否包含真实交易日
# 可跳过元旦(1/1-1/4)、春节(2/14-2/23)等假期，避免白跑 5s rate limit
_TRADE_CAL = set(read_parquet(DIR_META / "trade_cal.parquet")["trade_date"].astype(str).tolist())


@rate_limited("sina")
def _fetch_segment(sina_symbol: str, start: str, end: str) -> pd.DataFrame:
    return ak.stock_zh_a_daily(
        symbol=sina_symbol,
        start_date=start,
        end_date=end,
        adjust="qfq",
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
    df["circulating_market_cap"] = df["outstanding_share"] * df["close"]
    return df[[
        "trade_date", "open", "close", "high", "low",
        "volume", "amount",
        "pct_change", "amplitude_pct", "change",
        "turnover_pct", "outstanding_share", "circulating_market_cap",
    ]]


def _backfill_one(symbol: str, market: str) -> str:
    """返回 'skip' / 'ok' / 'fail' / 'no_file'。"""
    path = DIR_KLINE / f"{symbol}.parquet"
    if not exists(path):
        return "no_file"

    existing = read_parquet(path)
    if existing.empty:
        return "no_file"
    min_date = existing["trade_date"].min()
    if min_date <= BACKFILL_START:
        return "skip"

    end_date = (datetime.strptime(min_date, "%Y%m%d") - timedelta(days=1)).strftime("%Y%m%d")

    # 若 [BACKFILL_START, end_date] 内无任何真实交易日（纯假期），直接 skip 省 rate limit
    if not any(BACKFILL_START <= d <= end_date for d in _TRADE_CAL):
        return "skip"

    try:
        sina_symbol = f"{market}{symbol}"
        raw = _fetch_segment(sina_symbol, BACKFILL_START, end_date)
        if raw is None or raw.empty:
            logger.debug(f"[kline_bf] {symbol} 早期段无数据，跳过")
            return "skip"
        early = _normalize(raw)
        merged = pd.concat([early, existing], ignore_index=True)
        merged = merged.drop_duplicates(subset=["trade_date"]).sort_values("trade_date").reset_index(drop=True)
        write_parquet(merged, path)
        return "ok"
    except Exception as e:
        logger.error(f"[kline_bf] {symbol} 回补失败：{e}")
        return "fail"


def fetch_and_save() -> dict:
    stock_list = read_parquet(DIR_META / "stock_list.parquet")
    stock_list = stock_list[stock_list["symbol"].str.startswith(("00", "60"))]
    pairs = list(zip(stock_list["symbol"].tolist(), stock_list["market"].tolist()))
    logger.info(f"[kline_bf] 开始回补 {len(pairs)} 只主板股到 {BACKFILL_START}")

    counts = {"ok": 0, "skip": 0, "fail": 0, "no_file": 0}
    fail_syms: list[str] = []

    for sym, mkt in tqdm(pairs, desc="kline_bf"):
        status = _backfill_one(sym, mkt)
        counts[status] += 1
        if status == "fail":
            fail_syms.append(sym)

    logger.info(f"[kline_bf] 完成：{counts}")
    if fail_syms:
        fail_path = DIR_KLINE / "_backfill_failed.txt"
        fail_path.write_text("\n".join(fail_syms), encoding="utf-8")
        logger.warning(f"[kline_bf] 失败列表 → {fail_path}")
    return counts


if __name__ == "__main__":
    fetch_and_save()
