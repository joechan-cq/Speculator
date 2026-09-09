"""股票基础列表。

使用 akshare `stock_info_a_code_name`（沪深京 A 股，含代码 + 名称）。
市值字段（用于小盘股判定）不在本 fetcher 处理——`stock_zh_a_spot_em` 反爬严重、
`stock_zh_a_spot` 又没有市值字段。放到 Phase 3 的 stock_meta fetcher，用
per-stock 的 `stock_individual_info_em` 或 close × 总股本 补齐。

字段：
- symbol: 6 位代码字符串
- name: 股票名称（含 ST 标签，用于一票否决）
- market: sh / sz / bj
"""
from __future__ import annotations

import akshare as ak
import pandas as pd

from src.monitor.logger import agent_logger as logger

from ..config import DIR_META
from ..rate_limiter import rate_limited
from ..storage import write_parquet


@rate_limited("eastmoney")
def _fetch_code_name() -> pd.DataFrame:
    return ak.stock_info_a_code_name()


def _infer_market(code: str) -> str:
    if code.startswith(("60", "68", "9")):
        return "sh"
    if code.startswith(("00", "30", "20")):
        return "sz"
    if code.startswith(("43", "83", "87", "88")):
        return "bj"
    return "unknown"


def fetch_and_save() -> pd.DataFrame:
    """抓取股票基础列表并写入 parquet，返回落地后的 DataFrame。"""
    logger.info("[stock_list] 抓取 stock_info_a_code_name ...")
    df = _fetch_code_name()
    df = df.rename(columns={"code": "symbol", "name": "name"})
    df["symbol"] = df["symbol"].astype(str).str.zfill(6)
    df["market"] = df["symbol"].apply(_infer_market)
    df = df[["symbol", "name", "market"]]

    out = DIR_META / "stock_list.parquet"
    write_parquet(df, out)
    logger.info(f"[stock_list] 已写入 {out}，共 {len(df)} 只")
    return df
