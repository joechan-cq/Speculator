"""个股主力资金流批量抓取。

akshare `stock_individual_fund_flow(stock, market)` 只返回最近 ~120 交易日，
无法指定日期范围——直接落全量返回，后续在打分阶段按日期 filter。

每只股票一个 parquet：backtest_data/fund_flow_individual/<symbol>.parquet

字段：
- trade_date, close, pct_change
- main_net_amt / main_net_pct（主力净流入-净额/占比）
- super_large_net_amt / super_large_net_pct（超大单）
- large_net_amt / large_net_pct（大单）
- medium_net_amt / medium_net_pct（中单）
- small_net_amt / small_net_pct（小单）
"""
from __future__ import annotations

import akshare as ak
import pandas as pd
from tqdm import tqdm

from src.monitor.logger import agent_logger as logger

from ..config import DIR_FUND_FLOW_INDIVIDUAL, DIR_META
from ..rate_limiter import rate_limited
from ..storage import exists, read_parquet, write_parquet

_RENAME = {
    "日期": "trade_date",
    "收盘价": "close",
    "涨跌幅": "pct_change",
    "主力净流入-净额": "main_net_amt",
    "主力净流入-净占比": "main_net_pct",
    "超大单净流入-净额": "super_large_net_amt",
    "超大单净流入-净占比": "super_large_net_pct",
    "大单净流入-净额": "large_net_amt",
    "大单净流入-净占比": "large_net_pct",
    "中单净流入-净额": "medium_net_amt",
    "中单净流入-净占比": "medium_net_pct",
    "小单净流入-净额": "small_net_amt",
    "小单净流入-净占比": "small_net_pct",
}


@rate_limited("eastmoney")
def _fetch_one(symbol: str, market: str) -> pd.DataFrame:
    return ak.stock_individual_fund_flow(stock=symbol, market=market)


def _out_path(symbol: str):
    return DIR_FUND_FLOW_INDIVIDUAL / f"{symbol}.parquet"


def fetch_one_and_save(symbol: str, market: str) -> bool:
    path = _out_path(symbol)
    if exists(path):
        return True
    try:
        df = _fetch_one(symbol, market)
        if df is None or df.empty:
            logger.debug(f"[fund_flow_ind] {symbol} 返回空，跳过")
            return False
        df = df.rename(columns=_RENAME)
        df["trade_date"] = pd.to_datetime(df["trade_date"]).dt.strftime("%Y%m%d")
        write_parquet(df, path)
        return True
    except Exception as e:
        logger.error(f"[fund_flow_ind] {symbol}/{market} 抓取失败：{e}")
        return False


def fetch_and_save() -> dict:
    stock_list = read_parquet(DIR_META / "stock_list.parquet")
    # 只抓沪深主板（00 深主板 / 60 沪主板）——用户账户无创业板(30)/科创板(68)权限
    stock_list = stock_list[stock_list["symbol"].str.startswith(("00", "60"))]
    pairs = list(zip(stock_list["symbol"].tolist(), stock_list["market"].tolist()))
    logger.info(f"[fund_flow_ind] 开始批量抓取，共 {len(pairs)} 只（仅沪深主板 00/60）")

    success, failed, skipped = 0, 0, 0
    fail_symbols: list[str] = []

    for sym, mkt in tqdm(pairs, desc="fund_flow_ind"):
        if exists(_out_path(sym)):
            skipped += 1
            continue
        ok = fetch_one_and_save(sym, mkt)
        if ok:
            success += 1
        else:
            failed += 1
            fail_symbols.append(sym)

    logger.info(
        f"[fund_flow_ind] 完成：new={success}, skipped={skipped}, failed={failed}"
    )
    if fail_symbols:
        fail_path = DIR_FUND_FLOW_INDIVIDUAL / "_failed.txt"
        fail_path.write_text("\n".join(fail_symbols), encoding="utf-8")
        logger.warning(f"[fund_flow_ind] 失败列表已写入 {fail_path}")
    return {"success": success, "skipped": skipped, "failed": failed}
