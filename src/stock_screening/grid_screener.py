"""网格交易选股核心模块

两个主要函数：
- screen_candidates(...) 遍历主板 + 创业板 + 科创板，按 5 层 filter 筛选候选
- generate_grid_params(symbol, capital) 为单股生成具体网格参数

筛选逻辑（5 层）：
1. 流动性：日均成交额 >= min_liquidity_yi 亿元
2. 价格：>= min_price（排除低价股退市风险）
3. 累计走势：2 年 / 1 年 / 60 日 累计涨跌都在设定区间
4. 30 日滚动窗口：过去 12 个月任一 30 日累计涨跌 ≤ ±max_30d_move
5. range_ratio_1y：过去 12 个月 high/low ≤ max_range_ratio

可选：排除熊市期（默认 2026-06 ~ 2026-10）

真实价（不复权）用 akshare 现拉，带重试。
"""
from __future__ import annotations

import time
from dataclasses import dataclass, asdict
from typing import Optional

import numpy as np
import pandas as pd

from src.backtest import loaders

# ============================================================
# 默认参数（可被调用者覆盖）
# ============================================================
DEFAULT_START_DATE = '20241125'
DEFAULT_END_DATE = '20261125'
DEFAULT_BEAR_START = '20260601'
DEFAULT_BEAR_END = '20261031'

DEFAULT_MIN_LIQUIDITY_YI = 2.0       # 日均成交额 >= 2 亿
DEFAULT_MIN_PRICE = 2.0              # 最低股价
DEFAULT_MAX_CUM_RETURN_PCT = 30.0    # 最大 2 年累计涨幅
DEFAULT_MIN_CUM_RETURN_PCT = -20.0   # 最小 2 年累计跌幅
DEFAULT_MAX_CUM_1Y_RETURN_PCT = 20.0
DEFAULT_MIN_CUM_1Y_RETURN_PCT = -20.0
DEFAULT_MAX_CUM_60D_RETURN_PCT = 20.0
DEFAULT_MIN_CUM_60D_RETURN_PCT = -15.0
DEFAULT_MIN_VOLATILITY_PCT = 20.0
DEFAULT_MAX_30D_MOVE_PCT = 20.0
DEFAULT_MAX_RANGE_RATIO = 1.30

LOT_SIZE = 100


@dataclass
class ScreenParams:
    start_date: str = DEFAULT_START_DATE
    end_date: str = DEFAULT_END_DATE
    exclude_bear: bool = True
    bear_start: str = DEFAULT_BEAR_START
    bear_end: str = DEFAULT_BEAR_END

    min_liquidity_yi: float = DEFAULT_MIN_LIQUIDITY_YI
    min_price: float = DEFAULT_MIN_PRICE
    max_cum_2y_pct: float = DEFAULT_MAX_CUM_RETURN_PCT
    min_cum_2y_pct: float = DEFAULT_MIN_CUM_RETURN_PCT
    max_cum_1y_pct: float = DEFAULT_MAX_CUM_1Y_RETURN_PCT
    min_cum_1y_pct: float = DEFAULT_MIN_CUM_1Y_RETURN_PCT
    max_cum_60d_pct: float = DEFAULT_MAX_CUM_60D_RETURN_PCT
    min_cum_60d_pct: float = DEFAULT_MIN_CUM_60D_RETURN_PCT
    min_volatility_pct: float = DEFAULT_MIN_VOLATILITY_PCT
    max_30d_move_pct: float = DEFAULT_MAX_30D_MOVE_PCT
    max_range_ratio: float = DEFAULT_MAX_RANGE_RATIO

    capital: float = 30_000.0
    base_hold_pct: float = 0.40
    share_pct: float = 0.05


@dataclass
class Candidate:
    symbol: str
    name: str
    industry: str
    cum_2y_pct: float
    cum_1y_pct: float
    cum_60d_pct: float
    max_30d_up: float
    max_30d_down: float
    range_ratio_1y: float
    ann_vol_pct: float
    amplitude_pct: float
    daily_amp_pct: float
    avg_amount_yi: float
    avg_price_hfq: float
    osc_score: float
    # 实时价字段（可能为空）
    real_price: Optional[float] = None
    lot_yuan: Optional[float] = None
    base_lots: Optional[int] = None
    ammo_grids: Optional[int] = None
    feasibility: Optional[str] = None  # good / marginal / too_expensive / price_unknown

    def to_dict(self) -> dict:
        return asdict(self)


# ============================================================
# 单股分析
# ============================================================
def analyze_symbol(
    symbol: str,
    name: str,
    industry: str,
    params: ScreenParams,
) -> Optional[Candidate]:
    """
    排除熊市期的处理（Review C1/C2 修复）：
    - 日期锚定的累计指标 (cum_2y/cum_1y/cum_60d) 走 **k_all** 原始数据
      → 这些是"过去 N 个日历日的真实涨跌"，用户直觉的含义
    - 统计量 (ann_vol/daily_amp/range_ratio/30d_rolling) 走 **k_stat**（排除熊市）
      → 这些评估"股票本身的震荡特性"，不受熊市大跌污染
    - 30d_rolling 额外防护：跨越熊市的窗口（前端在熊前，后端在熊后）会被 skip，
      否则把 6 个月的大涨跌误算成 30 日差
    """
    kline = loaders.load_kline(symbol)
    if kline.empty:
        return None

    k_all = kline[(kline['trade_date'] >= params.start_date)
                  & (kline['trade_date'] <= params.end_date)].reset_index(drop=True)
    if len(k_all) < 100:
        return None

    # 熊市 mask
    if params.exclude_bear:
        is_bear = ((k_all['trade_date'] >= params.bear_start)
                   & (k_all['trade_date'] <= params.bear_end)).values
        k_stat = k_all[~is_bear].reset_index(drop=True)
        if len(k_stat) < 100:
            return None
    else:
        is_bear = np.zeros(len(k_all), dtype=bool)
        k_stat = k_all

    close_all = k_all['close'].values
    close_stat = k_stat['close'].values
    high_stat = k_stat['high'].values
    low_stat = k_stat['low'].values
    open_stat = k_stat['open'].values
    amount_stat = k_stat['amount'].values if 'amount' in k_stat.columns else None

    # 价格 / 流动性 过滤（用 k_stat 排除熊市的均值更贴合常态）
    if close_stat.mean() < params.min_price:
        return None
    if amount_stat is None or amount_stat.mean() < params.min_liquidity_yi * 1e8:
        return None

    # ===== 日期锚定累计指标：走 k_all =====
    cum_2y = (close_all[-1] / close_all[0] - 1) * 100
    if cum_2y < params.min_cum_2y_pct or cum_2y > params.max_cum_2y_pct:
        return None

    n_1y_all = min(252, len(close_all))
    cum_1y = (close_all[-1] / close_all[-n_1y_all] - 1) * 100
    if cum_1y < params.min_cum_1y_pct or cum_1y > params.max_cum_1y_pct:
        return None

    n_60d_all = min(60, len(close_all))
    cum_60d = (close_all[-1] / close_all[-n_60d_all] - 1) * 100
    if cum_60d < params.min_cum_60d_pct or cum_60d > params.max_cum_60d_pct:
        return None

    # ===== 30 日滚动：走 k_all，跳过跨熊窗口 =====
    close_1y_all = close_all[-n_1y_all:]
    dates_1y_all = k_all['trade_date'].values[-n_1y_all:]
    max_30d_up = 0.0
    max_30d_down = 0.0
    for i in range(30, len(close_1y_all)):
        if params.exclude_bear:
            d_start = dates_1y_all[i - 30]
            d_end = dates_1y_all[i]
            # 任一端在熊市内 → skip
            if params.bear_start <= d_start <= params.bear_end:
                continue
            if params.bear_start <= d_end <= params.bear_end:
                continue
            # 跨越熊市（前在熊前、后在熊后）→ skip，否则是 6 个月差被算成 30 日
            if d_start < params.bear_start and d_end > params.bear_end:
                continue
        w = (close_1y_all[i] / close_1y_all[i - 30] - 1) * 100
        if w > max_30d_up:
            max_30d_up = w
        if w < max_30d_down:
            max_30d_down = w
    if max_30d_up > params.max_30d_move_pct or max_30d_down < -params.max_30d_move_pct:
        return None

    # ===== range_ratio: 走 k_stat（排除熊市的 1 年高低点）=====
    n_1y_stat = min(252, len(k_stat))
    high_1y = high_stat[-n_1y_stat:].max()
    low_1y = low_stat[-n_1y_stat:].min()
    range_ratio = float(high_1y / low_1y)
    if range_ratio > params.max_range_ratio:
        return None

    # ===== 波动率/振幅: 走 k_stat =====
    daily_ret = np.diff(close_stat) / close_stat[:-1]
    ann_vol = float(np.std(daily_ret) * np.sqrt(243) * 100)
    if ann_vol < params.min_volatility_pct:
        return None

    amplitude = (high_stat.max() / low_stat.min() - 1) * 100
    daily_amp = float(((high_stat - low_stat) / open_stat).mean() * 100)
    osc_score = ann_vol / (1 + abs(cum_2y))

    return Candidate(
        symbol=symbol,
        name=name,
        industry=industry,
        cum_2y_pct=round(float(cum_2y), 2),
        cum_1y_pct=round(float(cum_1y), 2),
        cum_60d_pct=round(float(cum_60d), 2),
        max_30d_up=round(float(max_30d_up), 1),
        max_30d_down=round(float(max_30d_down), 1),
        range_ratio_1y=round(range_ratio, 3),
        ann_vol_pct=round(ann_vol, 2),
        amplitude_pct=round(float(amplitude), 2),
        daily_amp_pct=round(daily_amp, 2),
        avg_amount_yi=round(float(amount_stat.mean() / 1e8), 2),
        avg_price_hfq=round(float(close_stat.mean()), 2),
        osc_score=round(float(osc_score), 3),
    )


# ============================================================
# 实时价拉取
#
# 优先走 FundamentalDataService（一次拉全市场东财 spot，带 TTL 缓存，秒级查表），
# 失败时 fallback 到 akshare 单股历史接口。
# ============================================================
def _extract_price(quote: dict) -> Optional[float]:
    """从 FundamentalDataService 返回的 quote 字典提取价格。
    东财/新浪 spot 字段都叫 '最新价'，其他是 dead code 但做个兜底。"""
    v = quote.get('最新价')
    if v is None:
        return None
    try:
        price = float(v)
        return price if price > 0 else None
    except (ValueError, TypeError):
        return None


def fetch_real_price(symbol: str, retries: int = 2, sleep: float = 1.0) -> Optional[float]:
    """单股实时价：优先用全市场缓存。"""
    import logging
    logger = logging.getLogger(__name__)

    try:
        from src.market_data.fundamental_data import FundamentalDataService
        quote_list = FundamentalDataService().get_stock_quote(symbol=symbol)
        if quote_list:
            price = _extract_price(quote_list[0])
            if price:
                return price
    except Exception as e:
        logger.warning(f"[grid_screener] FundamentalDataService 查 {symbol} 失败: {e}")

    # Fallback: 单股历史接口（不复权 = 真实价）。日期窗口动态生成，防 2027 年失效
    import akshare as ak
    from datetime import date, timedelta
    end_d = date.today()
    start_d = end_d - timedelta(days=10)
    for attempt in range(retries):
        try:
            df = ak.stock_zh_a_hist(
                symbol=symbol, period='daily',
                start_date=start_d.strftime('%Y%m%d'),
                end_date=end_d.strftime('%Y%m%d'),
                adjust='',
            )
            if df is not None and not df.empty:
                return float(df.iloc[-1]['收盘'])
        except Exception as e:
            logger.warning(f"[grid_screener] akshare fallback {symbol} 第 {attempt+1} 次失败: {e}")
            time.sleep(sleep)
    return None


def fetch_real_prices_batch(symbols: list[str]) -> dict[str, Optional[float]]:
    """批量拉实时价：一次 stock_zh_a_spot_em 调用拿全市场，内存查表。"""
    import logging
    logger = logging.getLogger(__name__)
    out: dict[str, Optional[float]] = {s: None for s in symbols}
    if not symbols:
        return out
    try:
        from src.market_data.fundamental_data import FundamentalDataService
        svc = FundamentalDataService()
        # 预热一次（首次 N 秒拉全市场）
        _ = svc.get_stock_quote(symbol=symbols[0])
        for sym in symbols:
            try:
                quote_list = svc.get_stock_quote(symbol=sym)
                if quote_list:
                    price = _extract_price(quote_list[0])
                    if price:
                        out[sym] = price
            except Exception as e:
                logger.warning(f"[grid_screener] 批量查 {sym} 失败: {e}")
    except Exception as e:
        logger.warning(f"[grid_screener] 批量实时价获取失败: {e}")
    return out


def feasibility_for(price: Optional[float], capital: float,
                    base_hold_pct: float, share_pct: float) -> dict:
    if price is None or price <= 0:
        return {'lot_yuan': None, 'base_lots': None, 'ammo_grids': None, 'feasibility': 'price_unknown'}
    lot_yuan = price * LOT_SIZE
    base_lots = int((capital * base_hold_pct) // lot_yuan)
    ammo = capital * (1 - base_hold_pct)
    avg_grid_price = price * 0.90
    grids = int(ammo // (avg_grid_price * LOT_SIZE))
    if base_lots >= 3 and grids >= 5:
        fe = 'good'
    elif grids >= 2:
        fe = 'marginal'
    else:
        fe = 'too_expensive'
    return {
        'lot_yuan': round(lot_yuan, 0),
        'base_lots': base_lots,
        'ammo_grids': grids,
        'feasibility': fe,
    }


# ============================================================
# 全市场筛选
# ============================================================
def screen_candidates(
    params: Optional[ScreenParams] = None,
    top_n: int = 30,
    fetch_prices: bool = True,
    progress_callback=None,
) -> list[Candidate]:
    """
    全市场扫一遍，返回按 osc_score 降序的 top_n 候选。
    fetch_prices=True 时为 top_n 候选现拉不复权实时价（约 1-5 分钟）。
    """
    p = params or ScreenParams()
    stocks = loaders.load_stock_list()
    industry_df = loaders.load_stock_industry()
    industry_map = dict(zip(
        industry_df['symbol'].astype(str),
        industry_df['industry'].fillna('').astype(str),
    ))

    candidates: list[Candidate] = []
    total = len(stocks)
    for i, row in enumerate(stocks.itertuples(index=False)):
        sym = str(row.symbol)
        name = row.name
        if 'ST' in name or '*' in name:
            continue
        industry = industry_map.get(sym, '')
        c = analyze_symbol(sym, name, industry, p)
        if c is not None:
            candidates.append(c)
        if progress_callback and (i + 1) % 500 == 0:
            progress_callback(i + 1, total, len(candidates))

    candidates.sort(key=lambda c: c.osc_score, reverse=True)
    top = candidates[:top_n]

    if fetch_prices and top:
        # 一次批量查价（走 FundamentalDataService 的全市场缓存）
        prices = fetch_real_prices_batch([c.symbol for c in top])
        for c in top:
            price = prices.get(c.symbol)
            c.real_price = price
            fe = feasibility_for(price, p.capital, p.base_hold_pct, p.share_pct)
            c.lot_yuan = fe['lot_yuan']
            c.base_lots = fe['base_lots']
            c.ammo_grids = fe['ammo_grids']
            c.feasibility = fe['feasibility']
        if progress_callback:
            progress_callback('price_batch_done', None, None)

    return top


# ============================================================
# 为单股生成网格参数
# ============================================================
# 佣金模型常量（A 股主流券商）
COMMISSION_RATE = 0.000025   # 万 2.5
MIN_COMMISSION = 5.0         # 最低 5 元
STAMP_RATE_SELL = 0.0005     # 印花税 万 5（仅卖出）
TRANSFER_RATE = 0.0001       # 过户费 万 1（买卖双边）


def _calc_fee(amount: float, direction: str) -> float:
    """实际 A 股费用模型：佣金用 max(最低, 比例)，印花税仅卖出，过户费双边。
    不是"累加最低 + 比例"（Review M3 修复）。"""
    commission = max(MIN_COMMISSION, amount * COMMISSION_RATE)
    stamp = amount * STAMP_RATE_SELL if direction == 'SELL' else 0.0
    transfer = amount * TRANSFER_RATE
    return commission + stamp + transfer


def generate_grid_params(
    symbol: str,
    capital: float = 30_000.0,
    grid_pct: float = 0.02,
    upper_pct: float = 0.20,
    lower_pct: float = 0.15,
    base_hold_pct: float = 0.40,
    real_price: Optional[float] = None,
) -> dict:
    """
    返回券商 App 直接可填的参数清单。
    real_price 不传则现拉。
    """
    # 参数校验（防 grid_pct=0 死循环等，Review M7 修复）
    if grid_pct <= 0 or grid_pct >= 1:
        return {'error': f'invalid_grid_pct: {grid_pct}'}
    if upper_pct <= 0 or lower_pct <= 0:
        return {'error': 'invalid_bound_pct'}
    if capital < 1000:
        return {'error': f'capital_too_small: {capital}'}
    if not (0 <= base_hold_pct < 1):
        return {'error': f'invalid_base_hold_pct: {base_hold_pct}'}

    if real_price is None:
        real_price = fetch_real_price(symbol)
    if real_price is None or real_price <= 0:
        return {'error': 'real_price_unavailable'}

    base_price = real_price
    lower_price = base_price * (1 - lower_pct)
    upper_price = base_price * (1 + upper_pct)

    # 每笔建议股数：低价股必须大笔否则佣金吃掉利润
    # 规则：单笔金额 >= 1000 元确保覆盖最低佣金
    min_amount = 1000.0
    lots = max(1, int(np.ceil(min_amount / (base_price * LOT_SIZE))))
    shares_per_order = lots * LOT_SIZE

    # 底仓
    base_hold_cash = capital * base_hold_pct
    base_shares = int(base_hold_cash // (base_price * LOT_SIZE)) * LOT_SIZE

    # 最大持仓（底仓 + 弹药能买的）
    ammo_cash = capital - base_shares * base_price
    avg_grid_price = base_price * (1 - lower_pct / 2)
    if avg_grid_price <= 0 or shares_per_order == 0:
        return {'error': 'degenerate_params'}
    ammo_grids = max(0, int(ammo_cash // (shares_per_order * avg_grid_price)))
    max_shares = base_shares + ammo_grids * shares_per_order

    # 触发价清单（额外加 _MAX_LEVELS 兜底防死循环）
    _MAX_LEVELS = 200
    sell_prices = []
    p = base_price
    for _ in range(_MAX_LEVELS):
        p = p * (1 + grid_pct)
        if p > upper_price:
            break
        sell_prices.append(round(p, 2))

    buy_prices = []
    p = base_price
    for _ in range(_MAX_LEVELS):
        p = p * (1 - grid_pct)
        if p < lower_price:
            break
        buy_prices.append(round(p, 2))

    # 预估单笔净利润（真实 A 股费用模型）
    amount = shares_per_order * base_price
    fee_buy = _calc_fee(amount, 'BUY')
    fee_sell = _calc_fee(amount * (1 + grid_pct), 'SELL')
    gross_profit = shares_per_order * base_price * grid_pct
    net_per_round = round(gross_profit - fee_buy - fee_sell, 2)

    return {
        'symbol': symbol,
        'capital': capital,
        'base_price': round(base_price, 2),
        'price_lower': round(lower_price, 2),
        'price_upper': round(upper_price, 2),
        'grid_pct': grid_pct,
        'symmetric': True,
        'base_update_enabled': False,
        'pullback_sell': False,
        'rebound_buy': False,
        'shares_per_order': shares_per_order,
        'min_base_shares': base_shares,
        'max_total_shares': max_shares,
        'sell_trigger_prices': sell_prices,
        'buy_trigger_prices': buy_prices,
        'est_net_per_round_yuan': net_per_round,
        'est_initial_base_cost': round(base_shares * base_price, 2),
        'est_ammo_max_cost': round(ammo_grids * shares_per_order * avg_grid_price, 2),
        'est_cash_reserve': round(capital - base_shares * base_price - ammo_grids * shares_per_order * avg_grid_price, 2),
    }
