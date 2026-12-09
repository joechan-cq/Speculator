"""单日回测（MVP）：对给定 signal_date，对全主板股票跑一票否决 + 8 条打分 + T+N 收益。

流程：
1. 加载所有 loader（首次 ~2s 建缓存）
2. 遍历主板股票列表
3. 一票否决预筛（触发任一则跳过）
4. 8 条信号打分（不含 Kronos）
5. T+1/T+3/T+5/T+10 前瞻收益（严格 T+1 撮合，用开盘价）
6. 汇总为 DataFrame

使用：
    from src.backtest.scorer.single_day import run_single_day
    result = run_single_day('20260825')
    print(result.groupby('score').agg({'r_5d': 'mean', 'symbol': 'count'}))
"""
from __future__ import annotations

import pandas as pd
from tqdm import tqdm

from .. import loaders

# ============================================================
# Kronos 单例（模型只加载一次；不用 Kronos 时不会触发加载）
# ============================================================
_kronos_predictor = None


def _get_kronos():
    global _kronos_predictor
    if _kronos_predictor is None:
        from src.predictor.kronos_predictor import KlinePredictor
        _kronos_predictor = KlinePredictor(model_name="NeoQuasar/Kronos-small")
        _kronos_predictor._load_model()
    return _kronos_predictor

# ============================================================
# 常量（严格对齐 a_share_strategy.md 第 7.1 节）
# ============================================================
STRONG_SECTOR_INFLOW_YUAN = 1e8       # 1亿元
STRONG_SECTOR_RANK = 5                # 排名前 5

# 主力资金档（Phase 6 调整：熊市回测显示 5000 万门槛触发太密噪音大，收紧到 3 亿）
STRONG_MAIN_INFLOW_5D_YUAN = 3e8      # 强触发：近 5 日累计 > 3 亿元 + 连续 3 日流入
WEAK_MAIN_INFLOW_5D_YUAN = 5e6        # 弱触发：> 500 万（避免小流入噪音）

CUM_5D_STRONG_RALLY_PCT = 20          # 5日涨幅 > 20% 一票否决
TURNOVER_HOT_PCT = 15                 # 打分制反向阈值
TURNOVER_VETO_PCT = 20                # 一票否决阈值
LIMIT_UP_PCT = 9.9                    # 主板 10% 涨停判定阈
LOW_LIQUIDITY_AMOUNT_YIYUAN = 1.2     # 20日均额 < 1.2亿一票否决
LOW_PRICE_VETO = 2.0                  # 股价 < 2 元
PE_LOW_PERCENTILE = 20                # PE 3 年分位低估阈
PE_HIGH_PERCENTILE = 80               # PE 3 年分位高估阈

# 股息率打分（dv_ttm 口径，门槛对齐生产 5%）
# 2026-12-03 两阶段修正：
#   - 字段：dv_ratio（当年）→ dv_ttm（滚动 12 个月），覆盖率翻倍
#   - 门槛：3% → 5%，剔除周期股/消费股的"假高股息"（分红不稳定），WR 从 59% 恢复到 65%+
STRONG_DIVIDEND_PCT = 7.0             # 强触发：dv_ttm > 7% +2（真·高股息龙头）
WEAK_DIVIDEND_PCT = 5.0               # 弱触发：5% < dv_ttm ≤ 7% +1（对齐生产 s_div=1 门槛）
PULLBACK_MA_DEVIATION = 0.02          # 回踩 MA 偏离 ≤ 2%
CANDLE_LOWER_SHADOW_PCT = 30          # 下影线占比 > 30% 视为反弹迹象

# 相对强势（Phase 6 弱化：只保留强触发档 +1，去除弱触发/反向档，避免单日涨跌噪音）
STRONG_RELATIVE_STRENGTH_PCT = 3      # 涨幅 > 板块均值 +3% 才 +1

ENTRY_THRESHOLD = 3                   # 入场分数阈值


# ============================================================
# 辅助计算：K 线派生字段（补足工具里 kline_stats 的核心指标）
# ============================================================


def _kline_stats(kw: pd.DataFrame) -> dict:
    """给定截至 signal_date 的 kline 窗口（≥20 日），算 kline_stats 关键字段。

    需要 ≥ 30 日历史才能算 MACD（EMA26 稳定），推荐传入 60 日窗口。
    """
    if len(kw) < 20:
        return {}
    latest = kw.iloc[-1]
    close = latest["close"]
    volume = latest["volume"]

    ma5 = kw["close"].tail(5).mean()
    ma10 = kw["close"].tail(10).mean()
    ma20 = kw["close"].tail(20).mean()
    avg_vol_20d = kw["volume"].tail(20).mean()

    # 均线多头排列
    ma_bullish = bool(ma5 > ma10 > ma20)

    # 20 日新高（不含今日）
    if len(kw) >= 21:
        highest_20d_ex_today = float(kw["close"].iloc[-21:-1].max())
    else:
        highest_20d_ex_today = float(kw["close"].iloc[:-1].max()) if len(kw) > 1 else close

    # MACD 金叉近 3 日：EMA12 - EMA26 = DIF，DIF 的 9 日 EMA = DEA
    macd_golden_cross_last_3d = False
    if len(kw) >= 30:
        close_series = kw["close"]
        ema12 = close_series.ewm(span=12, adjust=False).mean()
        ema26 = close_series.ewm(span=26, adjust=False).mean()
        dif = ema12 - ema26
        dea = dif.ewm(span=9, adjust=False).mean()
        gc_flags = (dif.shift(1) < dea.shift(1)) & (dif > dea)
        macd_golden_cross_last_3d = bool(gc_flags.tail(3).any())

    # 最新 K 线形态
    body = abs(latest["close"] - latest["open"])
    upper = latest["high"] - max(latest["close"], latest["open"])
    lower = min(latest["close"], latest["open"]) - latest["low"]
    span = latest["high"] - latest["low"]
    body_pct = body / span * 100 if span > 0 else 0.0
    lower_shadow_pct = lower / span * 100 if span > 0 else 0.0
    upper_shadow_pct = upper / span * 100 if span > 0 else 0.0
    is_bullish = latest["close"] > latest["open"]

    # 5 日累计涨幅（对比 5 日前收盘）
    if len(kw) >= 6:
        cum_pct_5d = (close / kw.iloc[-6]["close"] - 1) * 100
    else:
        cum_pct_5d = 0.0
    # 20 日累计涨幅（抄底 B：cum_pct_20d < -15 判定"月跌严重"）
    if len(kw) >= 21:
        cum_pct_20d = (close / kw.iloc[-21]["close"] - 1) * 100
    else:
        cum_pct_20d = 0.0

    # Wilder's RSI14
    rsi14 = None
    if len(kw) >= 15:
        delta = kw["close"].diff()
        gain = delta.clip(lower=0)
        loss = -delta.clip(upper=0)
        avg_g = gain.ewm(alpha=1/14, adjust=False, min_periods=14).mean()
        avg_l = loss.ewm(alpha=1/14, adjust=False, min_periods=14).mean()
        rs = avg_g / avg_l
        rsi_series = 100 - 100 / (1 + rs)
        v = rsi_series.iloc[-1]
        if pd.notna(v):
            rsi14 = float(v)

    # K 线组合形态（锤子线 / 看涨吞没）
    candle_pattern = None
    if len(kw) >= 6:
        latest = kw.iloc[-1]
        prev = kw.iloc[-2]
        o_t, c_t, h_t, l_t = latest["open"], latest["close"], latest["high"], latest["low"]
        rng = h_t - l_t
        if rng > 0:
            body_pct_t = abs(c_t - o_t) / rng * 100
            upper_t = (h_t - max(o_t, c_t)) / rng * 100
            lower_t = (min(o_t, c_t) - l_t) / rng * 100
            down_trend = kw.iloc[-2]["close"] < kw.iloc[-6]["close"]
            if down_trend and body_pct_t < 30 and lower_t > 60 and upper_t < 10:
                candle_pattern = "hammer"
            else:
                prev_bearish = prev["close"] < prev["open"]
                today_bullish = c_t > o_t
                if prev_bearish and today_bullish and o_t <= prev["close"] and c_t >= prev["open"]:
                    candle_pattern = "bullish_engulfing"

    # 20 日均额（trimmed mean：去掉最高最低各 1 日）单位：亿元
    amt20 = kw["amount"].tail(20).sort_values()
    if len(amt20) >= 3:
        trimmed = amt20.iloc[1:-1].mean() / 1e8
    else:
        trimmed = amt20.mean() / 1e8

    # 均线/突破/放量衍生字段（供新策略探索用）
    close_over_ma5 = float(close / ma5) if ma5 and ma5 > 0 else None
    close_over_ma10 = float(close / ma10) if ma10 and ma10 > 0 else None
    close_over_ma20 = float(close / ma20) if ma20 and ma20 > 0 else None
    close_over_high20d = float(close / highest_20d_ex_today) if highest_20d_ex_today and highest_20d_ex_today > 0 else None
    vol_ratio_20d = float(latest["volume"] / avg_vol_20d) if avg_vol_20d and avg_vol_20d > 0 else None

    return {
        "close": close, "volume": volume,
        "ma5": ma5, "ma10": ma10, "ma20": ma20,
        "avg_vol_20d": avg_vol_20d,
        "ma_bullish": ma_bullish,
        "highest_20d_ex_today": highest_20d_ex_today,
        "macd_golden_cross_last_3d": macd_golden_cross_last_3d,
        "body_pct": body_pct,
        "lower_shadow_pct": lower_shadow_pct,
        "upper_shadow_pct": upper_shadow_pct,
        "is_bullish": is_bullish,
        "cum_pct_5d": cum_pct_5d,
        "cum_pct_20d": cum_pct_20d,
        "avg_amount_trimmed_100mil": trimmed,
        "turnover_pct": float(latest.get("turnover_pct", 0) or 0),
        "pct_change": float(latest.get("pct_change", 0) or 0),
        "rsi14": rsi14,
        "candle_pattern": candle_pattern,
        # 新增：均线/突破/放量
        "close_over_ma5": close_over_ma5,
        "close_over_ma10": close_over_ma10,
        "close_over_ma20": close_over_ma20,
        "close_over_high20d": close_over_high20d,
        "vol_ratio_20d": vol_ratio_20d,
    }


# ============================================================
# 一票否决（7 条可数据化规则）
# ============================================================


def _vetos(symbol: str, name: str, stats: dict, valuation_row, signal_date: str) -> str | None:
    """任一触发返回否决原因字符串，全过返回 None。"""
    if not stats:
        return "kline_insufficient"
    if "ST" in name.upper():
        return "st"
    if stats["pct_change"] >= LIMIT_UP_PCT:
        return "limit_up"
    if stats["pct_change"] <= -LIMIT_UP_PCT:
        return "limit_down"
    if stats["close"] < LOW_PRICE_VETO:
        return "low_price"
    if stats["cum_pct_5d"] > CUM_5D_STRONG_RALLY_PCT:
        return "recent_rally_high"
    if stats["avg_amount_trimmed_100mil"] < LOW_LIQUIDITY_AMOUNT_YIYUAN:
        return "low_liquidity"
    if stats["turnover_pct"] > TURNOVER_VETO_PCT:
        return "turnover_overheat"
    if valuation_row is None or pd.isna(valuation_row.get("pe_ttm")):
        return "loss_maker"
    return None


# ============================================================
# 8 条打分信号（不含 Kronos）
# ============================================================


def _score_sector(symbol: str, signal_date: str, sector_df_today: pd.DataFrame) -> int:
    industry = loaders.get_industry_of(symbol)
    if industry is None:
        return 0
    row = sector_df_today[sector_df_today["industry"] == industry]
    if row.empty:
        return 0
    row = row.iloc[0]
    inflow = row["net_inflow_yuan"]
    rank = row["rank_desc"]
    if inflow > STRONG_SECTOR_INFLOW_YUAN and rank <= STRONG_SECTOR_RANK:
        return 2
    if inflow > 0:
        return 1
    if inflow < 0:
        return -1
    return 0  # inflow == 0（罕见）


def _score_main_fund_flow(symbol: str, signal_date: str) -> int:
    """近 5 日主力资金档（Phase 6 调整：阈值大幅收紧减噪音）。

    - 强触发 (+2): 5 日累计 > 3 亿 且 连续 3 日流入
    - 弱触发 (+1): 5 日累计 > 500 万（避免小流入噪音）
    - 反向 (-1): 连续 3 日流出（保持）
    - 其他: 0

    tushare fund_flow 单位是万元，sum × 1e4 换算成元。
    """
    ff = loaders.get_fund_flow_window(symbol, signal_date, 5)
    if ff.empty:
        return 0
    main_5d_yuan = float(ff["main_net_amount"].sum() * 1e4)
    daily_pos = (ff["main_net_amount"] > 0).tolist()
    consecutive_in = len(daily_pos) >= 3 and all(daily_pos[-3:])
    consecutive_out = len(daily_pos) >= 3 and not any(daily_pos[-3:])
    if main_5d_yuan > STRONG_MAIN_INFLOW_5D_YUAN and consecutive_in:
        return 2
    if main_5d_yuan > WEAK_MAIN_INFLOW_5D_YUAN:
        return 1
    if consecutive_out:
        return -1
    return 0


def _score_relative_strength(symbol: str, signal_date: str, stats: dict) -> int:
    """相对板块强势（Phase 6 弱化：只保留"显著跑赢"档 +1）。

    去除弱触发档（涨幅 > 0）和反向档（当日下跌）——熊市里这两档都是噪音，
    大部分股票任意日期都会命中其中之一，稀释信号。
    """
    industry = loaders.get_industry_of(symbol)
    if industry is None:
        return 0
    stock_pct = stats.get("pct_change", 0)
    sector_avg_pct = loaders.get_sector_avg_pct_change(industry, signal_date)
    if sector_avg_pct is None:
        return 0

    # 只有显著跑赢板块 +3% 时才 +1；其他情况 0
    if stock_pct > sector_avg_pct + STRONG_RELATIVE_STRENGTH_PCT:
        return 1
    return 0


def _score_lhb(symbol: str, signal_date: str) -> int:
    """近 5-7 日龙虎榜机构档。"""
    inst = loaders.get_lhb_inst_window(symbol, signal_date, 7)
    lst = loaders.get_lhb_list_window(symbol, signal_date, 7)
    if inst.empty and lst.empty:
        return 0

    # 强：近5日机构专用席位连续 ≥ 2 日净买入
    if not inst.empty:
        inst_only = inst[
            (inst["exalter"] == "机构专用")
            & (inst["net_buy"] > 0)
        ]
        # 该股票在最近 5 交易日的哪几个日期出现过机构专用净买入
        recent_dates = sorted(set(inst_only["trade_date"].tolist()))
        # 判断是否有连续 ≥ 2 天
        if len(recent_dates) >= 2:
            dates_all = sorted(loaders.load_trade_cal())
            for i in range(len(recent_dates) - 1):
                d1, d2 = recent_dates[i], recent_dates[i + 1]
                if d1 in dates_all and d2 in dates_all:
                    idx1, idx2 = dates_all.index(d1), dates_all.index(d2)
                    if idx2 - idx1 == 1:
                        return 2

    # 弱：机构 或 沪深股通 近 7 日出现在买入榜
    # tushare `side` 字段实际值是 "0"（买方）/ "1"（卖方），不是中文
    if not inst.empty:
        weak = inst[
            (inst["side"].astype(str) == "0")
            & (inst["exalter"].isin(["机构专用", "深股通专用", "沪股通专用"]))
        ]
        if not weak.empty:
            return 1
    if not lst.empty:
        return 1  # 有上榜也算弱触发
    return 0


def _score_block_trade(symbol: str, signal_date: str) -> int:
    """近一月大宗活跃：premium_count 溢价笔数 & premium_ratio 溢价率均值。"""
    bt = loaders.get_block_trade_window(symbol, signal_date, 20)
    if bt.empty:
        return 0
    premium_records = bt[bt["premium_pct"] > 0]
    premium_count = len(premium_records)
    premium_ratio_mean = premium_records["premium_pct"].mean() if premium_count > 0 else 0
    if premium_count >= 3 and premium_ratio_mean > 0:
        return 2
    if premium_count >= 1:
        return 1
    return 0  # 折价套现由一票否决处理（本次跳过折价套现 veto）


def _score_pullback(stats: dict) -> int:
    """回踩企稳（强势股经典买点）。

    策略语义："回踩"指从上方跌到 MA 附近后企稳——所以必须 close ≥ MA（在均线上或轻微在下）。
    修 bug 前用 abs(dev) 会把"从下方涨到 MA"也算作回踩，语义反了。
    """
    if not stats:
        return 0
    close, ma5, ma10 = stats["close"], stats["ma5"], stats["ma10"]
    bounce = stats["lower_shadow_pct"] > CANDLE_LOWER_SHADOW_PCT or stats["is_bullish"]
    if not bounce:
        return 0
    # 有符号偏离：正 = 收在均线上方；允许在均线下方 0.5% 内视为"贴着均线企稳"
    dev_ma5 = (close - ma5) / ma5
    dev_ma10 = (close - ma10) / ma10
    if -0.005 <= dev_ma5 <= PULLBACK_MA_DEVIATION:
        return 2
    if -0.005 <= dev_ma10 <= PULLBACK_MA_DEVIATION:
        return 1
    return 0


def _score_valuation(symbol: str, signal_date: str) -> tuple[int, float | None, float | None]:
    """PE 3 年分位打分，并返回 PE/PB 分位原值（供短持价值陷阱 PB≤60 等下游过滤用）。

    返回: (s_val, pe_percentile_36m, pb_percentile_36m)
    """
    pe_hist = loaders.get_pe_history(symbol, signal_date, 3)
    pb_hist = loaders.get_pb_history(symbol, signal_date, 3)
    pe_pct = None
    pb_pct = None
    if len(pb_hist) >= 100:
        pb_pct = float((pb_hist < pb_hist.iloc[-1]).mean() * 100)
    if len(pe_hist) < 100:
        return 0, pe_pct, pb_pct
    latest = pe_hist.iloc[-1]
    pe_pct = float((pe_hist < latest).mean() * 100)
    if pe_pct < PE_LOW_PERCENTILE:
        return 1, pe_pct, pb_pct
    if pe_pct > PE_HIGH_PERCENTILE:
        return -1, pe_pct, pb_pct
    return 0, pe_pct, pb_pct


def _score_turnover_hot(stats: dict) -> int:
    """换手率反向档：>15% 减 1。"""
    if not stats:
        return 0
    return -1 if stats["turnover_pct"] > TURNOVER_HOT_PCT else 0


def _score_macd_gc(stats: dict) -> int:
    """MACD 金叉近 3 日 → +1（Phase 6 新增技术信号）。"""
    if not stats:
        return 0
    return 1 if stats.get("macd_golden_cross_last_3d") else 0


def _score_rsi(stats: dict) -> int:
    """RSI14 超卖 (<40) → +1。与 a_share_strategy.md 7.1 对齐。"""
    if not stats:
        return 0
    rsi = stats.get("rsi14")
    if rsi is None:
        return 0
    return 1 if rsi < 40 else 0


def _score_candle_pattern(stats: dict) -> int:
    """命中锤子线 / 看涨吞没 → +1（反转形态确认）。与 a_share_strategy.md 7.1 对齐。"""
    if not stats:
        return 0
    return 1 if stats.get("candle_pattern") in ("hammer", "bullish_engulfing") else 0


def _score_ma_bullish(stats: dict) -> int:
    """均线多头排列 MA5>MA10>MA20 → +1（Phase 6 新增）。"""
    if not stats:
        return 0
    return 1 if stats.get("ma_bullish") else 0


def _score_breakout(stats: dict) -> int:
    """突破 20 日新高（放量） → +1（Phase 6 新增）。

    - close > 过去 20 日（不含今日）最高收盘
    - volume > 20 日均量 × 1.5（放量确认）
    """
    if not stats:
        return 0
    close = stats.get("close", 0)
    hi20 = stats.get("highest_20d_ex_today", 0)
    vol = stats.get("volume", 0)
    avg_vol = stats.get("avg_vol_20d", 0)
    if hi20 and close > hi20 and avg_vol and vol > avg_vol * 1.5:
        return 1
    return 0


def _score_dividend(valuation_row) -> int:
    """股息率档（熊市防御信号，仅加分不减分）。

    使用 **dv_ttm**（滚动 12 个月股息率，对齐生产 strategy_scan 的 dividend_yield_pct 口径）：
    - 强触发 (+2): dv_ttm > 5%
    - 弱触发 (+1): 3% < dv_ttm ≤ 5%（对齐生产 s_div=1 门槛）
    - 其他: 0（含亏损股/不分红股，dv_ttm 为 NaN）
    """
    if valuation_row is None:
        return 0
    dv = valuation_row.get("dv_ttm")
    if dv is None or pd.isna(dv):
        return 0
    if dv > STRONG_DIVIDEND_PCT:
        return 2
    if dv > WEAK_DIVIDEND_PCT:
        return 1
    return 0


def _score_kronos(symbol: str, signal_date: str) -> int:
    """Kronos 打分（+1 或 0，不减分）。方案 B：仅在 7-signal ≥ 2 时才调用。

    trend 判定与 kline_predictor_tool 一致：
    - bullish (+2~+5%) 或 strong_bullish (>+5%) → +1
    - 其他（含 unreliable、neutral、bearish） → 0
    """
    kw = loaders.get_kline_window(symbol, signal_date, 60)
    if len(kw) < 30:
        return 0
    try:
        df = kw.copy()
        df["date"] = pd.to_datetime(df["trade_date"])
        df = df.set_index("date")
        input_df = df[["open", "high", "low", "close", "volume", "amount"]]
        result = _get_kronos().predict(df=input_df, pred_len=7, sample_count=1)
        hist_latest = float(df.iloc[-1]["close"])
        pred_latest = float(result.df.iloc[-1]["close"])
        total_change = (pred_latest - hist_latest) / hist_latest * 100
        if abs(total_change) > 20:  # unreliable
            return 0
        if total_change > 2:  # bullish / strong_bullish
            return 1
        return 0
    except Exception:
        return 0


# ============================================================
# T+N 前瞻收益（严格 T+1 撮合，买入 T+1 开盘价，卖出 T+1+N 开盘价）
# ============================================================


def _forward_returns(symbol: str, signal_date: str, ns: list[int]) -> dict:
    """T+N 前瞻收益。

    买入价：**signal_date (D) 的 OPEN**（production 10:45 scan 决策后立刻下市价 ≈ D open）
    卖出价：**D+N 的 OPEN**（production 盘中卖出 ≈ D+N open）
    r_N = (D+N open - D open) / D open
    口径：open→open（T+N = N 个隔夜 holding）
    """
    df = loaders.load_kline(symbol)
    if df.empty:
        return {f"r_{n}d": None for n in ns}
    all_dates = df["trade_date"].tolist()
    if signal_date not in all_dates:
        return {f"r_{n}d": None for n in ns}
    idx = all_dates.index(signal_date)
    buy = df.iloc[idx]["open"]
    out = {}
    for n in ns:
        sell_idx = idx + n
        if sell_idx >= len(df) or sell_idx == idx or buy <= 0:
            out[f"r_{n}d"] = None
        else:
            sell = df.iloc[sell_idx]["open"]
            out[f"r_{n}d"] = (sell - buy) / buy * 100
    return out


# ============================================================
# 单日主循环
# ============================================================


def run_single_day(signal_date: str) -> pd.DataFrame:
    """对某一信号日跑完整回测流程，返回大宽表。

    ⚠️ 信号/买入时间的关键约定（避免 lookahead bias）：
    - signal_date 代表"决策日 + 买入日"（production 的"今天 D"）
    - 所有信号、veto、估值、资金流、板块、大宗 都使用 **D-1（prev_date）** 及更早数据
      （因为 production 10:45 scan 时，D 日的 close/成交/资金流 都还没出来）
    - 买入价：**D 日 OPEN**（production 10:45 scan 决策后立刻下市价 ≈ D open）
    - 卖出价：**D+N 日 OPEN**（production 盘中卖出 ≈ D+N open）
    - 前瞻收益 r_N = (D+N open - D open) / D open（open→open 口径）
    """
    stock_list = loaders.load_stock_list()
    stock_list = stock_list[stock_list["symbol"].str.startswith(("00", "60"))]

    # 计算 prev_date（D-1）：所有信号/veto/估值/资金流/板块 都用它
    calendar = loaders.load_trade_cal()
    try:
        d_idx = calendar.index(signal_date)
    except ValueError:
        return pd.DataFrame()
    if d_idx < 1:
        # 没有前一日，跳过
        return pd.DataFrame()
    prev_date = calendar[d_idx - 1]
    sector_prev = loaders.get_sector_flow_on(prev_date)

    rows = []
    for _, row in tqdm(stock_list.iterrows(), total=len(stock_list),
                       desc=f"scoring {signal_date} (signals from {prev_date})"):
        symbol, name = row["symbol"], row["name"]

        # 60 日窗口（截止 D-1）：MACD EMA26 需要至少 30 日历史才稳定
        kw = loaders.get_kline_window(symbol, prev_date, 60)
        stats = _kline_stats(kw)

        val_row = loaders.get_valuation_at(symbol, prev_date)
        val_dict = None if val_row is None else val_row.to_dict()

        veto = _vetos(symbol, name, stats, val_dict, prev_date)
        if veto is not None:
            rows.append({
                "date": signal_date, "symbol": symbol, "name": name,
                "veto": veto, "score": None,
            })
            continue

        # Phase 6 打分表（v7）：纯价值 + 事件类，全部趋势/位置类信号删除
        # - 已删（趋势/位置类，与价值风格冲突）：相对强势、均线多头、20日新高突破、回踩企稳
        # - 已删（熊市反向）：板块资金、个股主力资金、Kronos
        # - 保留：龙虎榜、大宗、估值分位、换手率反向、股息率、MACD 金叉
        s_sec = 0
        s_main = 0
        s_rel = 0
        s_ma = 0
        s_brk = 0
        s_pb = 0
        s_lhb = _score_lhb(symbol, prev_date)
        s_blk = _score_block_trade(symbol, prev_date)  # 保留列用于消融研究，不计入 total
        s_val, pe_pct_36m, pb_pct_36m = _score_valuation(symbol, prev_date)
        s_tov = _score_turnover_hot(stats)
        s_div = _score_dividend(val_dict)
        s_macd = _score_macd_gc(stats)
        s_rsi = _score_rsi(stats)
        s_pat = _score_candle_pattern(stats)
        # 对齐 a_share_strategy.md 7.1：大宗交易活跃信号已从打分表移除（回测验证轻微有害）
        total = s_lhb + s_val + s_tov + s_div + s_macd + s_rsi + s_pat

        # T+N 收益：从 signal_date (D) close 到 D+N close
        fr = _forward_returns(symbol, signal_date, [1, 2, 3, 5, 10])

        # 主力资金近 5 日累计（截止 D-1）
        try:
            ff_window = loaders.get_fund_flow_window(symbol, prev_date, 5)
            main_cum5d_yuan = float(ff_window["net_mf_amount"].sum() * 1e4) if not ff_window.empty else None
        except Exception:
            main_cum5d_yuan = None
        sector_rank = None
        sector_inflow_yuan = None
        try:
            industry = loaders.get_industry_of(symbol)
            if industry is not None and sector_prev is not None and not sector_prev.empty:
                row_sec = sector_prev[sector_prev["industry"] == industry]
                if not row_sec.empty:
                    sector_rank = int(row_sec.iloc[0]["rank_desc"])
                    sector_inflow_yuan = float(row_sec.iloc[0]["net_inflow_yuan"])
        except Exception:
            pass

        rows.append({
            "date": signal_date, "symbol": symbol, "name": name,
            "veto": None, "score": total,
            "s_sector": s_sec, "s_main": s_main, "s_rel": s_rel,
            "s_lhb": s_lhb, "s_block": s_blk, "s_pullback": s_pb,
            "s_val": s_val, "s_tov": s_tov, "s_div": s_div,
            "s_macd": s_macd, "s_rsi": s_rsi, "s_pat": s_pat,
            "s_ma": s_ma, "s_brk": s_brk,
            # 原始分位/指标值（供下游"深度短持 RSI<26"、"PB≤60 价值陷阱"、"抄底 PE<30" 等细口径过滤用）
            "rsi14": stats.get("rsi14"),
            "pe_percentile_36m": pe_pct_36m,
            "pb_percentile_36m": pb_pct_36m,
            # 抄底 B 判定字段（T-1 日视角由报告层 shift(1) 处理）
            "cum_pct_20d": stats.get("cum_pct_20d"),
            "body_pct": stats.get("body_pct"),
            "is_bullish": stats.get("is_bullish"),
            # 新增：均线 / 突破 / 放量（供新策略探索）
            "ma_bullish": stats.get("ma_bullish"),
            "close_over_ma5": stats.get("close_over_ma5"),
            "close_over_ma10": stats.get("close_over_ma10"),
            "close_over_ma20": stats.get("close_over_ma20"),
            "close_over_high20d": stats.get("close_over_high20d"),
            "vol_ratio_20d": stats.get("vol_ratio_20d"),
            "macd_golden_cross_3d": stats.get("macd_golden_cross_last_3d"),
            # 新增：主力资金 / 板块资金（原值，score 未计入 total）
            "main_fund_cum5d_yuan": main_cum5d_yuan,
            "sector_rank": sector_rank,
            "sector_inflow_yuan": sector_inflow_yuan,
            **fr,
        })

    return pd.DataFrame(rows)


if __name__ == "__main__":
    import sys
    date = sys.argv[1] if len(sys.argv) > 1 else "20260825"
    df = run_single_day(date)

    print(f"\n=== 结果概览（signal_date={date}）===")
    print(f"总样本: {len(df)}")
    print(f"一票否决: {df['veto'].notna().sum()}")
    print(f"参与打分: {df['score'].notna().sum()}")
    print(f"\n=== 一票否决拆分 ===")
    print(df["veto"].value_counts())
    print(f"\n=== 分数分布（含入场信号）===")
    scored = df[df["score"].notna()]
    print(scored["score"].value_counts().sort_index())
    print(f"\n=== 分数-收益矩阵 ===")
    grouped = scored.groupby("score").agg(
        n=("symbol", "count"),
        r_3d=("r_3d", "mean"),
        r_5d=("r_5d", "mean"),
        r_10d=("r_10d", "mean"),
    ).round(2)
    print(grouped)
