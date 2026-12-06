"""回测数据 loader 层。

统一从 backtest_data/ 读取各类 parquet，返回 pandas DataFrame。

**缓存策略**（关键性能点）：
- 元数据（stock_list/trade_cal/industry）：`@lru_cache` 全量加载
- per-stock 文件（kline）：懒加载 + dict 缓存
- per-day 文件（fund_flow/valuation/lhb/block/sector）：**一次性 concat 成大表**，
  按 (symbol, trade_date) 索引，后续查询走 pandas 切片而非磁盘 IO

**为什么 per-day 数据要合并**：估值分位需要 3 年 × 3000 只 = 250 万行历史 PE。
若每次查询都读 700+ parquet 文件，一次全量回测要几天；合并进内存后是秒级切片。

所有日期字段统一为 YYYYMMDD 字符串。symbol 统一 6 位字符串。
"""
from __future__ import annotations

from functools import lru_cache

import pandas as pd

from .data_warehouse.config import (
    DIR_BLOCK_TRADE,
    DIR_FUND_FLOW_TUSHARE,
    DIR_KLINE,
    DIR_LHB_INST,
    DIR_LHB_LIST,
    DIR_META,
    DIR_SECTOR_FUND_FLOW_SYN,
    DIR_VALUATION,
)

# ============================================================
# 元数据
# ============================================================


@lru_cache(maxsize=1)
def load_stock_list() -> pd.DataFrame:
    """返回 [symbol, name, market]，全 A 股主板 00/60。"""
    return pd.read_parquet(DIR_META / "stock_list.parquet")


@lru_cache(maxsize=1)
def load_trade_cal() -> list[str]:
    """返回信号窗口 buffer 内的交易日字符串列表（升序）。"""
    df = pd.read_parquet(DIR_META / "trade_cal.parquet")
    return sorted(df["trade_date"].astype(str).tolist())


@lru_cache(maxsize=1)
def load_stock_industry() -> pd.DataFrame:
    """返回 [ts_code, symbol, name, area, industry, market]。"""
    return pd.read_parquet(DIR_META / "stock_industry.parquet")


# ============================================================
# Kline（per-stock 文件，懒加载）
# ============================================================

_kline_cache: dict[str, pd.DataFrame] = {}


def load_kline(symbol: str) -> pd.DataFrame:
    """加载单只股票全部日线（截至 fetch 窗口末端）。"""
    if symbol not in _kline_cache:
        path = DIR_KLINE / f"{symbol}.parquet"
        if not path.exists():
            _kline_cache[symbol] = pd.DataFrame()
        else:
            df = pd.read_parquet(path)
            df["trade_date"] = df["trade_date"].astype(str)
            _kline_cache[symbol] = df.sort_values("trade_date").reset_index(drop=True)
    return _kline_cache[symbol]


def get_kline_window(symbol: str, end_date: str, lookback_days: int) -> pd.DataFrame:
    """取 end_date（含）之前的 lookback_days 个交易日 K 线。"""
    df = load_kline(symbol)
    if df.empty:
        return df
    upto = df[df["trade_date"] <= end_date]
    return upto.tail(lookback_days).reset_index(drop=True)


# ============================================================
# per-day 大表（合并所有分片，按需 lazy 一次性加载）
# ============================================================


def _concat_daily(dir_path, cols: list[str] | None = None) -> pd.DataFrame:
    """把某 per-day 目录里的所有 parquet concat 成一张表。空文件（_empty 列）跳过。"""
    frames: list[pd.DataFrame] = []
    for f in sorted(dir_path.glob("*.parquet")):
        df = pd.read_parquet(f)
        if "_empty" in df.columns:
            continue
        if cols is not None:
            df = df[[c for c in cols if c in df.columns]]
        frames.append(df)
    if not frames:
        return pd.DataFrame()
    out = pd.concat(frames, ignore_index=True)
    if "trade_date" in out.columns:
        out["trade_date"] = out["trade_date"].astype(str)
    if "symbol" in out.columns:
        out["symbol"] = out["symbol"].astype(str)
    return out


# ---- 个股主力资金流 ----


@lru_cache(maxsize=1)
def load_fund_flow_all() -> pd.DataFrame:
    """全部 122 天全市场主力资金流，按 (symbol, trade_date) 排序。"""
    df = _concat_daily(DIR_FUND_FLOW_TUSHARE)
    return df.sort_values(["symbol", "trade_date"]).reset_index(drop=True)


@lru_cache(maxsize=1)
def _load_fund_flow_by_symbol() -> dict[str, pd.DataFrame]:
    """per-symbol 索引，避免每次 O(N) 线性扫全表。"""
    df = load_fund_flow_all()
    return {sym: g.reset_index(drop=True) for sym, g in df.groupby("symbol", sort=False)}


def get_fund_flow_window(symbol: str, end_date: str, lookback_days: int) -> pd.DataFrame:
    """取 end_date（含）之前的 lookback_days 个交易日个股资金流。"""
    idx = _load_fund_flow_by_symbol().get(symbol)
    if idx is None or idx.empty:
        return pd.DataFrame()
    sub = idx[idx["trade_date"] <= end_date]
    return sub.tail(lookback_days).reset_index(drop=True)


# ---- 板块合成资金流 ----


@lru_cache(maxsize=1)
def load_sector_fund_flow_all() -> pd.DataFrame:
    """合成板块资金流大表：trade_date/industry/net_inflow_yuan/num_stocks/rank_desc。"""
    df = pd.read_parquet(DIR_SECTOR_FUND_FLOW_SYN / "all.parquet")
    df["trade_date"] = df["trade_date"].astype(str)
    return df


def get_sector_flow_on(date: str) -> pd.DataFrame:
    """取某一日全部行业的资金流截面。"""
    df = load_sector_fund_flow_all()
    return df[df["trade_date"] == date].reset_index(drop=True)


def get_industry_of(symbol: str) -> str | None:
    """查询某股票所属行业名称，找不到返回 None。"""
    m = load_stock_industry()
    row = m[m["symbol"] == symbol]
    if row.empty:
        return None
    val = row.iloc[0]["industry"]
    return None if pd.isna(val) else str(val)


# ---- 板块每日等权均涨幅（相对强势打分用；从 valuation.close × industry 派生）----


@lru_cache(maxsize=1)
def load_sector_daily_return() -> pd.DataFrame:
    """按 (trade_date, industry) 计算板块内所有股票的等权日均涨跌幅（%）。

    实现：从 valuation 表拿 close → 按 symbol 算 pct_change → 按 industry group mean。
    产出 DataFrame: [trade_date, industry, avg_pct_change]（~825 天 × 110 行业）
    """
    val = _concat_daily(DIR_VALUATION, cols=["trade_date", "symbol", "close"])
    val["symbol"] = val["symbol"].astype(str)
    val["trade_date"] = val["trade_date"].astype(str)
    val = val.sort_values(["symbol", "trade_date"])
    val["pct_change"] = val.groupby("symbol")["close"].pct_change() * 100
    ind_map = load_stock_industry()[["symbol", "industry"]]
    ind_map = ind_map[ind_map["industry"].notna()]
    merged = val.merge(ind_map, on="symbol", how="inner")
    result = (
        merged.groupby(["trade_date", "industry"])["pct_change"]
        .mean()
        .reset_index()
        .rename(columns={"pct_change": "avg_pct_change"})
    )
    return result


@lru_cache(maxsize=1)
def _load_sector_return_by_key() -> dict[tuple[str, str], float]:
    """把板块日均涨幅索引成 dict {(date, industry): avg_pct}，秒级查询。"""
    df = load_sector_daily_return()
    return {
        (str(row["trade_date"]), str(row["industry"])): float(row["avg_pct_change"])
        for _, row in df.iterrows()
    }


def get_sector_avg_pct_change(industry: str, date: str) -> float | None:
    """某日某行业的等权均涨幅（%）。找不到返回 None。"""
    return _load_sector_return_by_key().get((date, industry))


# ---- 龙虎榜 ----


@lru_cache(maxsize=1)
def load_lhb_list_all() -> pd.DataFrame:
    return _concat_daily(DIR_LHB_LIST)


@lru_cache(maxsize=1)
def load_lhb_inst_all() -> pd.DataFrame:
    return _concat_daily(DIR_LHB_INST)


@lru_cache(maxsize=1)
def _load_lhb_list_by_symbol() -> dict[str, pd.DataFrame]:
    df = load_lhb_list_all()
    if df.empty:
        return {}
    return {sym: g.reset_index(drop=True) for sym, g in df.groupby("symbol", sort=False)}


@lru_cache(maxsize=1)
def _load_lhb_inst_by_symbol() -> dict[str, pd.DataFrame]:
    df = load_lhb_inst_all()
    if df.empty:
        return {}
    return {sym: g.reset_index(drop=True) for sym, g in df.groupby("symbol", sort=False)}


def get_lhb_list_window(symbol: str, end_date: str, lookback_days: int) -> pd.DataFrame:
    idx = _load_lhb_list_by_symbol().get(symbol)
    if idx is None or idx.empty:
        return pd.DataFrame()
    sub = idx[idx["trade_date"] <= end_date]
    return sub.tail(lookback_days).reset_index(drop=True)


def get_lhb_inst_window(symbol: str, end_date: str, lookback_days: int) -> pd.DataFrame:
    idx = _load_lhb_inst_by_symbol().get(symbol)
    if idx is None or idx.empty:
        return pd.DataFrame()
    sub = idx[idx["trade_date"] <= end_date]
    return sub.tail(lookback_days * 20).reset_index(drop=True)


# ---- 大宗交易 ----


@lru_cache(maxsize=1)
def load_block_trade_all() -> pd.DataFrame:
    return _concat_daily(DIR_BLOCK_TRADE)


@lru_cache(maxsize=1)
def _load_block_trade_by_symbol() -> dict[str, pd.DataFrame]:
    df = load_block_trade_all()
    if df.empty:
        return {}
    return {sym: g.reset_index(drop=True) for sym, g in df.groupby("symbol", sort=False)}


def get_block_trade_window(symbol: str, end_date: str, lookback_days: int) -> pd.DataFrame:
    """近 lookback_days 交易日的大宗记录（一日可能多条）。"""
    idx = _load_block_trade_by_symbol().get(symbol)
    if idx is None or idx.empty:
        return pd.DataFrame()
    sub = idx[idx["trade_date"] <= end_date]
    if sub.empty:
        return sub
    unique_dates = sorted(sub["trade_date"].unique())[-lookback_days:]
    return sub[sub["trade_date"].isin(unique_dates)].reset_index(drop=True)


# ---- 估值（3 年 PE 分位所需，体量最大）----


@lru_cache(maxsize=1)
def load_valuation_all(cols: tuple[str, ...] = (
    "trade_date", "symbol", "pe", "pe_ttm", "pb", "turnover_rate",
    "total_mv", "circ_mv", "dv_ratio", "dv_ttm",
)) -> pd.DataFrame:
    """全部 825 天全市场估值。只保留常用列压缩内存。"""
    df = _concat_daily(DIR_VALUATION, cols=list(cols))
    return df.sort_values(["symbol", "trade_date"]).reset_index(drop=True)


@lru_cache(maxsize=1)
def _load_valuation_by_symbol() -> dict[str, pd.DataFrame]:
    """per-symbol 索引估值表——避免 2.6M 行的重复线性扫描。"""
    df = load_valuation_all()
    return {sym: g.reset_index(drop=True) for sym, g in df.groupby("symbol", sort=False)}


def get_valuation_at(symbol: str, date: str) -> pd.Series | None:
    """取某股票某日的估值行。"""
    idx = _load_valuation_by_symbol().get(symbol)
    if idx is None or idx.empty:
        return None
    row = idx[idx["trade_date"] == date]
    if row.empty:
        return None
    return row.iloc[0]


def get_pe_history(symbol: str, end_date: str, lookback_years: int = 3) -> pd.Series:
    """取截至 end_date 的 lookback_years 年 pe_ttm 序列（用于算分位）。"""
    return _get_valuation_history(symbol, end_date, "pe_ttm", lookback_years)


def get_pb_history(symbol: str, end_date: str, lookback_years: int = 3) -> pd.Series:
    """取截至 end_date 的 lookback_years 年 pb 序列（用于算分位，策略 7.1 价值陷阱护栏）。"""
    return _get_valuation_history(symbol, end_date, "pb", lookback_years)


def _get_valuation_history(symbol: str, end_date: str, col: str, lookback_years: int) -> pd.Series:
    from datetime import datetime, timedelta
    idx = _load_valuation_by_symbol().get(symbol)
    if idx is None or idx.empty or col not in idx.columns:
        return pd.Series(dtype=float)
    end_d = datetime.strptime(end_date, "%Y%m%d").date()
    # 用 timedelta 避免闰年 2-29 `.replace(year=...)` 不存在的 ValueError
    start_d = end_d - timedelta(days=lookback_years * 365)
    start_str = start_d.strftime("%Y%m%d")
    sub = idx[(idx["trade_date"] <= end_date) & (idx["trade_date"] >= start_str)]
    return sub[col].dropna().reset_index(drop=True)


def is_loss_maker(symbol: str, date: str) -> bool | None:
    """判定亏损股：pe_ttm 为 NaN 视为亏损（一票否决用）。找不到该股当日估值返回 None。"""
    row = get_valuation_at(symbol, date)
    if row is None:
        return None
    return pd.isna(row["pe_ttm"])
