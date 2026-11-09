"""止盈打分（10.1 章的 4 条 exit 信号）纯 Python 实现。

与 a_share_strategy.md 10.1 节的策略对齐：total 只累加策略实际使用的 4 条信号
（相对强势跑输 / 板块转弱 / 放量大阴线 / 换手率过热）。另外 3 条候选信号
（主力资金持续流出 / 放量破 MA5 / 明显长上影）保留列用于消融研究，但不计入 total。

回测里忽略"浮盈 2-15% 才触发" 的持仓上下文——直接对所有 (股票, 日期) 打分，
统计分档 T+N 收益，检验反向单调性（分数越高，未来越跌 = 信号有效）。
"""
from __future__ import annotations

import pandas as pd

from .. import loaders

# 与 10.1 打分表对齐的阈值
BREAK_MA5_PCT = 0.98              # close < ma5 × 0.98 视为破 MA5
VOLUME_SURGE_1_2X = 1.2           # 放量：vol > avg_20d × 1.2
UPPER_SHADOW_HOT_PCT = 50         # 长上影：影线占比 > 50%
BIG_BODY_PCT = 60                 # 大阴线实体 > 60%
TURNOVER_HOT_PCT = 15             # 换手率过热
REL_WEAK_UNDERPERFORM = 2         # 相对板块弱 2%

# 分档阈值（跟 a_share_strategy.md 10.1 保持一致，total 只 4 条）
EXIT_MARKET_SELL = 3              # ≥ 3 分市价卖
EXIT_LIMIT_STRICT = 2             # ≥ 2 分挂 ×1.005
EXIT_LIMIT_LOOSE = 1              # ≥ 1 分挂 ×1.015


def _exit_main_out(symbol: str, signal_date: str) -> int:
    """主力资金持续流出：consecutive_outflow_3d = True → +1"""
    ff = loaders.get_fund_flow_window(symbol, signal_date, 5)
    if ff.empty or len(ff) < 3:
        return 0
    daily_pos = (ff["main_net_amount"] > 0).tolist()
    consecutive_out = not any(daily_pos[-3:])
    return 1 if consecutive_out else 0


def _exit_break_ma5(stats: dict) -> int:
    """放量破 MA5：close < ma5×0.98 且 vol > avg_vol_20d × 1.2"""
    if not stats:
        return 0
    ma5 = stats.get("ma5")
    close = stats.get("close")
    vol = stats.get("volume", 0)
    avg_vol = stats.get("avg_vol_20d", 0)
    if not ma5 or not avg_vol:
        return 0
    if close < ma5 * BREAK_MA5_PCT and vol > avg_vol * VOLUME_SURGE_1_2X:
        return 1
    return 0


def _exit_upper_shadow(stats: dict) -> int:
    """明显长上影：upper_shadow_pct > 50"""
    if not stats:
        return 0
    return 1 if stats.get("upper_shadow_pct", 0) > UPPER_SHADOW_HOT_PCT else 0


def _exit_big_red(stats: dict) -> int:
    """放量大阴线：body_pct > 60 且 is_bullish=False 且 vol > avg_vol_20d"""
    if not stats:
        return 0
    body_pct = stats.get("body_pct", 0)
    is_bullish = stats.get("is_bullish", True)
    vol = stats.get("volume", 0)
    avg_vol = stats.get("avg_vol_20d", 0)
    if body_pct > BIG_BODY_PCT and (not is_bullish) and vol > avg_vol:
        return 1
    return 0


def _exit_sector_weak(symbol: str, signal_date: str, sector_today_df: pd.DataFrame) -> int:
    """板块转弱：板块下跌 且 板块资金净流出"""
    industry = loaders.get_industry_of(symbol)
    if industry is None:
        return 0
    # 板块当日均涨（已经在 loaders 里派生）
    sector_pct = loaders.get_sector_avg_pct_change(industry, signal_date)
    if sector_pct is None or sector_pct >= 0:
        return 0
    # 板块当日主力资金
    row = sector_today_df[sector_today_df["industry"] == industry]
    if row.empty:
        return 0
    net_inflow = row.iloc[0]["net_inflow_yuan"]
    if net_inflow >= 0:
        return 0
    return 1  # 板块跌 且 资金流出


def _exit_turnover_hot(stats: dict) -> int:
    """换手率过热：turnover_rate > 15%"""
    if not stats:
        return 0
    return 1 if stats.get("turnover_pct", 0) > TURNOVER_HOT_PCT else 0


def _exit_rel_weak(symbol: str, signal_date: str, stats: dict) -> int:
    """相对强势跑输：当日涨幅比板块均值低 2% 以上"""
    industry = loaders.get_industry_of(symbol)
    if industry is None:
        return 0
    sector_pct = loaders.get_sector_avg_pct_change(industry, signal_date)
    if sector_pct is None:
        return 0
    stock_pct = stats.get("pct_change", 0)
    if stock_pct < sector_pct - REL_WEAK_UNDERPERFORM:
        return 1
    return 0


def compute_exit_score(
    symbol: str,
    signal_date: str,
    stats: dict,
    sector_today_df: pd.DataFrame,
) -> dict:
    """算 7 条候选止盈信号，total 只累加策略实际使用的 4 条。"""
    e_main = _exit_main_out(symbol, signal_date)
    e_ma5 = _exit_break_ma5(stats)
    e_shadow = _exit_upper_shadow(stats)
    e_red = _exit_big_red(stats)
    e_sec = _exit_sector_weak(symbol, signal_date, sector_today_df)
    e_tov = _exit_turnover_hot(stats)
    e_rel = _exit_rel_weak(symbol, signal_date, stats)
    # 策略 10.1 实际使用的 4 条：相对强势跑输 / 板块转弱 / 放量大阴线 / 换手率过热
    total = e_sec + e_red + e_tov + e_rel
    return {
        "exit_score": total,
        "e_main": e_main,
        "e_ma5": e_ma5,
        "e_shadow": e_shadow,
        "e_red": e_red,
        "e_sector": e_sec,
        "e_tov": e_tov,
        "e_rel": e_rel,
    }


EXIT_SIGNAL_COLS = ["e_main", "e_ma5", "e_shadow", "e_red", "e_sector", "e_tov", "e_rel"]

_SIGNAL_NAMES = {
    "e_main": "主力资金持续流出",
    "e_ma5": "放量破 MA5",
    "e_shadow": "明显长上影",
    "e_red": "放量大阴线",
    "e_sector": "板块转弱",
    "e_tov": "换手率过热",
    "e_rel": "相对强势跑输",
}
