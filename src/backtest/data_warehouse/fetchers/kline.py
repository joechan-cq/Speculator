"""日线（后复权）批量抓取。

数据源：`stock_zh_a_daily`（新浪/腾讯）。东财的 `stock_zh_a_hist` 反爬极严格，
实测 5s 间隔仍会被限制，故走新浪。

**复权方式：hfq 后复权** —— 后复权 close 不随拉取终点变化，支持增量前推/后扩
无缝拼接；前复权 qfq 会随时间动态调整基准，没法增量。

新浪返回没有涨跌幅/振幅/涨跌额，在此 fetcher 内自算，保持与东财口径一致的下游字段。
`outstanding_share`（流通股本）也一并保留，用它 × close 直接算出流通市值。

每只股票一个 parquet：backtest_data/kline/<symbol>.parquet
**增量策略**：文件存在时读 min/max trade_date：
  - 已覆盖 [FETCH_START, FETCH_END] → skip
  - 缺前段 → 只拉 [FETCH_START, existing_min]
  - 缺后段 → 只拉 [existing_max, FETCH_END]
  - 合并 drop_duplicates，重算 pct_change / amplitude_pct / change / cmc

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
def _fetch_range(sina_symbol: str, start_date: str, end_date: str) -> pd.DataFrame:
    return ak.stock_zh_a_daily(
        symbol=sina_symbol,
        start_date=start_date,
        end_date=end_date,
        adjust="hfq",
    )


def _out_path(symbol: str):
    return DIR_KLINE / f"{symbol}.parquet"


def _normalize_raw(raw: pd.DataFrame) -> pd.DataFrame:
    """新浪原始 df → 统一字段（不含派生字段，供拼接后统一重算）。"""
    df = raw.copy()
    df["trade_date"] = pd.to_datetime(df["date"]).dt.strftime("%Y%m%d")
    df["volume"] = df["volume"] / 100.0             # 股 → 手
    df["turnover_pct"] = df["turnover"] * 100.0     # 小数 → 百分数
    cols = [
        "trade_date", "open", "close", "high", "low",
        "volume", "amount",
        "turnover_pct", "outstanding_share",
    ]
    return df[cols]


def _add_derived(df: pd.DataFrame) -> pd.DataFrame:
    """按 trade_date 排序后算派生字段（pct_change / amplitude / change / cmc）。"""
    df = df.sort_values("trade_date").drop_duplicates("trade_date", keep="last").reset_index(drop=True)
    prev_close = df["close"].shift(1)
    df["change"] = df["close"] - prev_close
    df["pct_change"] = df["change"] / prev_close * 100
    df["amplitude_pct"] = (df["high"] - df["low"]) / prev_close * 100
    df["circulating_market_cap"] = df["outstanding_share"] * df["close"]
    cols = [
        "trade_date", "open", "close", "high", "low",
        "volume", "amount",
        "pct_change", "amplitude_pct", "change",
        "turnover_pct", "outstanding_share", "circulating_market_cap",
    ]
    return df[cols]


def fetch_one_and_save(symbol: str, market: str) -> bool:
    """增量：按 existing min/max 决定只补前段、后段或整段。hfq 下各段 close 独立稳定。"""
    path = _out_path(symbol)
    sina_symbol = f"{market}{symbol}"

    if exists(path):
        existing = read_parquet(path)
        if existing.empty:
            segments: list[pd.DataFrame] = []
        else:
            exist_min = str(existing["trade_date"].min())
            exist_max = str(existing["trade_date"].max())
            if exist_min <= FETCH_START_DATE and exist_max >= FETCH_END_DATE:
                return True  # 已完全覆盖
            segments = [existing[
                ["trade_date", "open", "close", "high", "low",
                 "volume", "amount", "turnover_pct", "outstanding_share"]
            ]]
            try:
                if exist_min > FETCH_START_DATE:
                    raw = _fetch_range(sina_symbol, FETCH_START_DATE, exist_min)
                    if raw is not None and not raw.empty:
                        segments.append(_normalize_raw(raw))
                if exist_max < FETCH_END_DATE:
                    raw = _fetch_range(sina_symbol, exist_max, FETCH_END_DATE)
                    if raw is not None and not raw.empty:
                        segments.append(_normalize_raw(raw))
            except Exception as e:
                logger.error(f"[kline] {symbol} 增量抓取失败：{e}")
                return False
            try:
                merged = pd.concat(segments, ignore_index=True)
                write_parquet(_add_derived(merged), path)
                return True
            except Exception as e:
                logger.error(f"[kline] {symbol} 合并写回失败：{e}")
                return False

    # 全新文件
    try:
        raw = _fetch_range(sina_symbol, FETCH_START_DATE, FETCH_END_DATE)
        if raw is None or raw.empty:
            logger.debug(f"[kline] {symbol} 返回空，跳过")
            return False
        write_parquet(_add_derived(_normalize_raw(raw)), path)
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

    success, failed = 0, 0
    fail_symbols: list[str] = []

    for sym, mkt in tqdm(pairs, desc="kline"):
        ok = fetch_one_and_save(sym, mkt)
        if ok:
            success += 1
        else:
            failed += 1
            fail_symbols.append(sym)

    logger.info(f"[kline] 完成：processed={success}, failed={failed}")
    if fail_symbols:
        fail_path = DIR_KLINE / "_failed.txt"
        fail_path.write_text("\n".join(fail_symbols), encoding="utf-8")
        logger.warning(f"[kline] 失败列表已写入 {fail_path}")
    return {"success": success, "failed": failed}
