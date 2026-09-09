"""日线（前复权）批量抓取。

数据源：`stock_zh_a_daily`（新浪/腾讯）。东财的 `stock_zh_a_hist` 反爬极严格，
实测 5s 间隔仍会被限制，故走新浪。

新浪返回没有涨跌幅/振幅/涨跌额，在此 fetcher 内自算，保持与东财口径一致的下游字段。
`outstanding_share`（流通股本）也一并保留，用它 × close 直接算出流通市值，
顺带解决 stock_list 无市值字段的问题（小盘股一票否决所需）。

每只股票一个 parquet：backtest_data/kline/<symbol>.parquet
已存在的文件直接跳过（支持断点续跑）。

落地字段：
- trade_date (YYYYMMDD)
- open, close, high, low
- volume（手）—— 新浪单位是股，转成手（÷100）与东财一致
- amount（元）
- pct_change（涨跌幅%，自算）
- amplitude_pct（振幅%，自算）
- change（涨跌额，自算）
- turnover_pct（换手率%，新浪原字段 turnover 是小数，×100 转百分数）
- outstanding_share（流通股本，股）
- circulating_market_cap（流通市值，元 = outstanding_share × close）
"""
from __future__ import annotations

import akshare as ak
import pandas as pd
from tqdm import tqdm

from src.monitor.logger import agent_logger as logger

from ..config import DIR_KLINE, DIR_META, FETCH_END_DATE, FETCH_START_DATE
from ..rate_limiter import rate_limited
from ..storage import exists, read_parquet, write_parquet


@rate_limited("sina")
def _fetch_one(sina_symbol: str) -> pd.DataFrame:
    return ak.stock_zh_a_daily(
        symbol=sina_symbol,
        start_date=FETCH_START_DATE,
        end_date=FETCH_END_DATE,
        adjust="qfq",
    )


def _out_path(symbol: str):
    return DIR_KLINE / f"{symbol}.parquet"


def _normalize(raw: pd.DataFrame) -> pd.DataFrame:
    """新浪原始 df → 项目统一字段。"""
    df = raw.copy()
    df["trade_date"] = pd.to_datetime(df["date"]).dt.strftime("%Y%m%d")

    # 派生字段
    prev_close = df["close"].shift(1)
    df["change"] = df["close"] - prev_close
    df["pct_change"] = df["change"] / prev_close * 100
    df["amplitude_pct"] = (df["high"] - df["low"]) / prev_close * 100

    # 单位对齐东财
    df["volume"] = df["volume"] / 100.0             # 股 → 手
    df["turnover_pct"] = df["turnover"] * 100.0     # 小数 → 百分数
    df["circulating_market_cap"] = df["outstanding_share"] * df["close"]

    cols = [
        "trade_date", "open", "close", "high", "low",
        "volume", "amount",
        "pct_change", "amplitude_pct", "change",
        "turnover_pct", "outstanding_share", "circulating_market_cap",
    ]
    return df[cols]


def fetch_one_and_save(symbol: str, market: str) -> bool:
    path = _out_path(symbol)
    if exists(path):
        return True
    sina_symbol = f"{market}{symbol}"
    try:
        raw = _fetch_one(sina_symbol)
        if raw is None or raw.empty:
            logger.debug(f"[kline] {symbol} 返回空，跳过")
            return False
        df = _normalize(raw)
        write_parquet(df, path)
        return True
    except Exception as e:
        logger.error(f"[kline] {symbol} 抓取失败：{e}")
        return False


def fetch_and_save() -> dict:
    stock_list = read_parquet(DIR_META / "stock_list.parquet")
    # 只抓沪深主板（00 深主板 / 60 沪主板）——用户账户无创业板(30)/科创板(68)权限
    stock_list = stock_list[stock_list["symbol"].str.startswith(("00", "60"))]
    pairs = list(zip(stock_list["symbol"].tolist(), stock_list["market"].tolist()))
    logger.info(f"[kline] 开始批量抓取，共 {len(pairs)} 只（仅沪深主板 00/60）")

    success, failed, skipped = 0, 0, 0
    fail_symbols: list[str] = []

    for sym, mkt in tqdm(pairs, desc="kline"):
        if exists(_out_path(sym)):
            skipped += 1
            continue
        ok = fetch_one_and_save(sym, mkt)
        if ok:
            success += 1
        else:
            failed += 1
            fail_symbols.append(sym)

    logger.info(f"[kline] 完成：new={success}, skipped={skipped}, failed={failed}")
    if fail_symbols:
        fail_path = DIR_KLINE / "_failed.txt"
        fail_path.write_text("\n".join(fail_symbols), encoding="utf-8")
        logger.warning(f"[kline] 失败列表已写入 {fail_path}")
    return {"success": success, "skipped": skipped, "failed": failed}
