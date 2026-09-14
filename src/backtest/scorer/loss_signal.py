"""止损打分（11.2 章的 7 条 loss 信号）纯 Python 实现。

回测方法跟止盈一样：忽略"持仓浮亏 0~-10%" 的上下文，直接对所有 (股票, 日期) 打分，
统计分档 T+N 收益，检验反向单调性（分数越高 = 未来跌得更狠 = 信号有效）。

7 条信号（对齐 a_share_strategy.md 11.2）：
1. 主力资金持续流出（consecutive_outflow_3d）
2. 板块排名后 20%（在当日板块 net_inflow 排名 ≥ 后 20% 分位）
3. 板块资金净流出（该股所属板块当日 net_inflow < 0）
4. 放量破 MA10（close < ma10 × 0.98 且 vol > avg_vol_20d × 1.2）
5. 放量大阴线（body_pct > 60 且 !is_bullish 且 vol > avg_vol_20d）
6. 换手率过热（turnover_rate > 15）
7. 相对强势跑输（当日涨幅 < 板块均涨 - 2%）
"""
from __future__ import annotations

import pandas as pd

from .. import loaders

BREAK_MA10_PCT = 0.98
VOLUME_SURGE_1_2X = 1.2
BIG_BODY_PCT = 60
TURNOVER_HOT_PCT = 15
REL_WEAK_UNDERPERFORM = 2
SECTOR_RANK_BOTTOM_PCT = 0.20  # 后 20%


def _loss_main_out(symbol: str, signal_date: str) -> int:
    ff = loaders.get_fund_flow_window(symbol, signal_date, 5)
    if ff.empty or len(ff) < 3:
        return 0
    daily_pos = (ff["main_net_amount"] > 0).tolist()
    return 1 if not any(daily_pos[-3:]) else 0


def _loss_sector_rank_bottom(symbol: str, signal_date: str, sector_today_df: pd.DataFrame) -> int:
    """板块 net_inflow 排名后 20% 分位。sector_today_df 已经有 rank_desc（1 = 最多）。"""
    industry = loaders.get_industry_of(symbol)
    if industry is None or sector_today_df.empty:
        return 0
    row = sector_today_df[sector_today_df["industry"] == industry]
    if row.empty:
        return 0
    rank = row.iloc[0]["rank_desc"]
    total = len(sector_today_df)
    # 后 20% = rank > total * 0.8
    return 1 if rank > total * (1 - SECTOR_RANK_BOTTOM_PCT) else 0


def _loss_sector_outflow(symbol: str, signal_date: str, sector_today_df: pd.DataFrame) -> int:
    """所属板块当日主力净流出。"""
    industry = loaders.get_industry_of(symbol)
    if industry is None or sector_today_df.empty:
        return 0
    row = sector_today_df[sector_today_df["industry"] == industry]
    if row.empty:
        return 0
    return 1 if row.iloc[0]["net_inflow_yuan"] < 0 else 0


def _loss_break_ma10(stats: dict) -> int:
    if not stats:
        return 0
    ma10 = stats.get("ma10")
    close = stats.get("close")
    vol = stats.get("volume", 0)
    avg_vol = stats.get("avg_vol_20d", 0)
    if not ma10 or not avg_vol:
        return 0
    if close < ma10 * BREAK_MA10_PCT and vol > avg_vol * VOLUME_SURGE_1_2X:
        return 1
    return 0


def _loss_big_red(stats: dict) -> int:
    if not stats:
        return 0
    if (
        stats.get("body_pct", 0) > BIG_BODY_PCT
        and (not stats.get("is_bullish", True))
        and stats.get("volume", 0) > stats.get("avg_vol_20d", 0)
    ):
        return 1
    return 0


def _loss_turnover_hot(stats: dict) -> int:
    if not stats:
        return 0
    return 1 if stats.get("turnover_pct", 0) > TURNOVER_HOT_PCT else 0


def _loss_rel_weak(symbol: str, signal_date: str, stats: dict) -> int:
    industry = loaders.get_industry_of(symbol)
    if industry is None:
        return 0
    sector_pct = loaders.get_sector_avg_pct_change(industry, signal_date)
    if sector_pct is None:
        return 0
    stock_pct = stats.get("pct_change", 0)
    return 1 if stock_pct < sector_pct - REL_WEAK_UNDERPERFORM else 0


def compute_loss_score(
    symbol: str,
    signal_date: str,
    stats: dict,
    sector_today_df: pd.DataFrame,
) -> dict:
    l_main = _loss_main_out(symbol, signal_date)
    l_srank = _loss_sector_rank_bottom(symbol, signal_date, sector_today_df)
    l_sout = _loss_sector_outflow(symbol, signal_date, sector_today_df)
    l_ma10 = _loss_break_ma10(stats)
    l_red = _loss_big_red(stats)
    l_tov = _loss_turnover_hot(stats)
    l_rel = _loss_rel_weak(symbol, signal_date, stats)
    total = l_main + l_srank + l_sout + l_ma10 + l_red + l_tov + l_rel
    return {
        "loss_score": total,
        "l_main": l_main,
        "l_srank": l_srank,
        "l_sout": l_sout,
        "l_ma10": l_ma10,
        "l_red": l_red,
        "l_tov": l_tov,
        "l_rel": l_rel,
    }


LOSS_SIGNAL_COLS = ["l_main", "l_srank", "l_sout", "l_ma10", "l_red", "l_tov", "l_rel"]

_SIGNAL_NAMES = {
    "l_main": "主力资金持续流出",
    "l_srank": "板块排名后 20%",
    "l_sout": "板块资金净流出",
    "l_ma10": "放量破 MA10",
    "l_red": "放量大阴线",
    "l_tov": "换手率过热",
    "l_rel": "相对强势跑输",
}
