"""大宗交易明细（akshare 东财 stock_dzjy_mrmx）。

接口支持指定日期范围，一次可以拉多天。为控制频次风险按 10 天一 chunk，
每 chunk 之间由 rate_limiter("eastmoney") 强制 5s 间隔。

抓完后按 trade_date 拆分成 per-day parquet，与其他 fetcher 一致：
backtest_data/block_trade/<YYYYMMDD>.parquet

字段（重命名后）：
- trade_date, symbol, name, pct_change, close, price（成交价）
- premium_pct（折溢率%，>0 溢价 / <0 折价）
- volume, amount, amount_ratio（成交额/流通市值）
- buyer, seller

只保留主板 00/60。
"""
from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

import akshare as ak
import pandas as pd
from tqdm import tqdm

from src.monitor.logger import agent_logger as logger

from ..config import (
    BLOCK_TRADE_CHUNK_DAYS,
    BLOCK_TRADE_FETCH_END,
    BLOCK_TRADE_FETCH_START,
    DIR_BLOCK_TRADE,
)
from ..rate_limiter import rate_limited
from ..storage import exists, write_parquet

_RENAME = {
    "交易日期": "trade_date",
    "证券代码": "symbol",
    "证券简称": "name",
    "涨跌幅": "pct_change",
    "收盘价": "close",
    "成交价": "price",
    "折溢率": "premium_pct",
    "成交量": "volume",
    "成交额": "amount",
    "成交额/流通市值": "amount_ratio",
    "买方营业部": "buyer",
    "卖方营业部": "seller",
}


@rate_limited("eastmoney")
def _fetch_chunk(start_date: str, end_date: str) -> pd.DataFrame:
    return ak.stock_dzjy_mrmx(symbol="A股", start_date=start_date, end_date=end_date)


def _normalize(raw: pd.DataFrame) -> pd.DataFrame:
    df = raw.rename(columns=_RENAME).copy()
    df["symbol"] = df["symbol"].astype(str).str.zfill(6)
    df["trade_date"] = pd.to_datetime(df["trade_date"]).dt.strftime("%Y%m%d")
    df = df[df["symbol"].str.startswith(("00", "60"))]
    keep = list(_RENAME.values())
    return df[[c for c in keep if c in df.columns]]


def _chunks(start: str, end: str, days: int) -> list[tuple[str, str]]:
    """把 [start, end] 切成 N 段 [s, e] 闭区间。"""
    start_d = datetime.strptime(start, "%Y%m%d").date()
    end_d = datetime.strptime(end, "%Y%m%d").date()
    out: list[tuple[str, str]] = []
    cur = start_d
    while cur <= end_d:
        nxt = min(cur + timedelta(days=days - 1), end_d)
        out.append((cur.strftime("%Y%m%d"), nxt.strftime("%Y%m%d")))
        cur = nxt + timedelta(days=1)
    return out


def _out(d: str) -> Path:
    return DIR_BLOCK_TRADE / f"{d}.parquet"


def _save_or_touch_empty(df: pd.DataFrame, path: Path) -> None:
    if df is None or df.empty:
        path.parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(columns=["_empty"]).to_parquet(
            path, engine="pyarrow", compression="snappy", index=False
        )
        return
    write_parquet(df, path)


def fetch_and_save() -> dict:
    chunks = _chunks(BLOCK_TRADE_FETCH_START, BLOCK_TRADE_FETCH_END, BLOCK_TRADE_CHUNK_DAYS)
    logger.info(
        f"[block_trade] 拉取窗口 {BLOCK_TRADE_FETCH_START} - {BLOCK_TRADE_FETCH_END}，"
        f"分 {len(chunks)} 段（每段 {BLOCK_TRADE_CHUNK_DAYS} 天）"
    )

    # 已抓过（按最新 chunk 首日 parquet 是否存在做粗判）
    success_chunks, failed_chunks = 0, 0
    all_days_written: set[str] = set()

    for s, e in tqdm(chunks, desc="block_trade"):
        # 如果该段第一个交易日已存在，认为整段抓过（简单跳过策略；后面全部结束时会保证覆盖）
        if exists(_out(s)):
            success_chunks += 1
            continue
        try:
            raw = _fetch_chunk(s, e)
            df = _normalize(raw)
            # 按天拆分落地
            if df.empty:
                # 段内无数据，标记本段起始日为空文件避免下次重复
                _save_or_touch_empty(df, _out(s))
            else:
                for d, sub in df.groupby("trade_date"):
                    write_parquet(sub, _out(str(d)))
                    all_days_written.add(str(d))
            success_chunks += 1
        except Exception as e2:
            logger.error(f"[block_trade] chunk {s}-{e} 失败：{e2}")
            failed_chunks += 1

    logger.info(
        f"[block_trade] 完成：段成功 {success_chunks}/{len(chunks)}，本次新写入 {len(all_days_written)} 天"
    )
    return {"success_chunks": success_chunks, "failed_chunks": failed_chunks, "new_days": len(all_days_written)}
