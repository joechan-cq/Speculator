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
from src.stock_screening.announcement_filter import build_risk_map, is_blocked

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

# 日内振幅天数占比：近 30 日中 (high-low)/open >= DAILY_AMP_THRESHOLD 的天数 / 30 >= MIN_HIT_RATIO
# 这是网格触发频率的真实指标——比均值更严格，排除"几天爆发 + 大量平静日"的股票
DEFAULT_DAILY_AMP_THRESHOLD_PCT = 2.0    # 日内振幅阈值 2%（匹配常用 grid_pct）
DEFAULT_MIN_DAILY_AMP_HIT_RATIO = 0.40   # 近 30 日 ≥ 40% 的天数满足（实证可达）

LOT_SIZE = 100
STAR_LOT_SIZE = 200    # 科创板（68 开头）起买 200 股


def lot_size_for(symbol: str) -> int:
    """科创板 (688xxx) 起买 200 股，其他 100 股"""
    return STAR_LOT_SIZE if symbol.startswith('688') else LOT_SIZE


def is_tradable_name(name: str) -> bool:
    """排除 ST / 退市 / 新股首日(N) / 新股次日(C) / *号股"""
    if not name:
        return False
    first = name[0].upper()
    if first in ('N', 'C'):
        return False
    if 'ST' in name:
        return False
    if '退' in name:
        return False
    if '*' in name:
        return False
    return True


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
    daily_amp_threshold_pct: float = DEFAULT_DAILY_AMP_THRESHOLD_PCT
    min_daily_amp_hit_ratio: float = DEFAULT_MIN_DAILY_AMP_HIT_RATIO
    exclude_announcement_risk: bool = True       # 公告反向过滤：剔除近期有重大事件的股票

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
    # 近 30 日有多少比例的交易日满足 (high-low)/open >= threshold
    # 这是网格触发频率的核心指标（比日均振幅均值更严格）
    daily_amp_hit_ratio_30d: float = 0.0
    # 近 30 日日均振幅（均值，供参考）
    daily_amp_mean_30d: float = 0.0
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
def compute_metrics(
    symbol: str,
    name: str,
    industry: str,
    start_date: str,
    end_date: str,
    exclude_bear: bool,
    bear_start: str,
    bear_end: str,
    daily_amp_threshold_pct: float = DEFAULT_DAILY_AMP_THRESHOLD_PCT,
) -> Optional[Candidate]:
    """只计算各档指标，不应用阈值过滤。可缓存复用（Review M2 修复）。

    Review C1/C2 修复：
    - 日期锚定指标 (cum_2y/cum_1y/cum_60d) 走 k_all
    - 统计量 (ann_vol/range/30d rolling) 走 k_stat（排除熊市）
    - 30d 滚动跳过跨熊窗口
    """
    kline = loaders.load_kline(symbol)
    if kline.empty:
        return None

    k_all = kline[(kline['trade_date'] >= start_date)
                  & (kline['trade_date'] <= end_date)].reset_index(drop=True)
    if len(k_all) < 100:
        return None

    if exclude_bear:
        is_bear = ((k_all['trade_date'] >= bear_start)
                   & (k_all['trade_date'] <= bear_end)).values
        k_stat = k_all[~is_bear].reset_index(drop=True)
        if len(k_stat) < 100:
            return None
    else:
        k_stat = k_all

    close_all = k_all['close'].values
    close_stat = k_stat['close'].values
    high_stat = k_stat['high'].values
    low_stat = k_stat['low'].values
    open_stat = k_stat['open'].values
    amount_stat = k_stat['amount'].values if 'amount' in k_stat.columns else None
    if amount_stat is None:
        return None

    # 日期锚定
    cum_2y = (close_all[-1] / close_all[0] - 1) * 100
    n_1y_all = min(252, len(close_all))
    cum_1y = (close_all[-1] / close_all[-n_1y_all] - 1) * 100
    n_60d_all = min(60, len(close_all))
    cum_60d = (close_all[-1] / close_all[-n_60d_all] - 1) * 100

    # 30 日滚动（跳过跨熊窗口）
    close_1y_all = close_all[-n_1y_all:]
    dates_1y_all = k_all['trade_date'].values[-n_1y_all:]
    max_30d_up = 0.0
    max_30d_down = 0.0
    for i in range(30, len(close_1y_all)):
        if exclude_bear:
            d_start = dates_1y_all[i - 30]
            d_end = dates_1y_all[i]
            if bear_start <= d_start <= bear_end:
                continue
            if bear_start <= d_end <= bear_end:
                continue
            if d_start < bear_start and d_end > bear_end:
                continue
        w = (close_1y_all[i] / close_1y_all[i - 30] - 1) * 100
        if w > max_30d_up:
            max_30d_up = w
        if w < max_30d_down:
            max_30d_down = w

    # range_ratio
    n_1y_stat = min(252, len(k_stat))
    high_1y = high_stat[-n_1y_stat:].max()
    low_1y = low_stat[-n_1y_stat:].min()
    range_ratio = float(high_1y / low_1y)

    # 波动率
    daily_ret = np.diff(close_stat) / close_stat[:-1]
    ann_vol = float(np.std(daily_ret) * np.sqrt(243) * 100)

    amplitude = (high_stat.max() / low_stat.min() - 1) * 100
    daily_amp = float(((high_stat - low_stat) / open_stat).mean() * 100)

    # 近 30 日日内振幅 hit_ratio：评估"每天都能触发"的能力
    # 用 k_all 最近 30 日（含熊市后），反映"当前可执行性"
    n_30d_recent = min(30, len(k_all))
    recent = k_all.tail(n_30d_recent)
    recent_amp_pct = ((recent['high'].values - recent['low'].values) / recent['open'].values) * 100
    daily_amp_mean_30d = float(recent_amp_pct.mean())
    daily_amp_hit_ratio_30d = float((recent_amp_pct >= daily_amp_threshold_pct).mean())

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
        daily_amp_hit_ratio_30d=round(daily_amp_hit_ratio_30d, 3),
        daily_amp_mean_30d=round(daily_amp_mean_30d, 2),
    )


def passes_filters(c: Candidate, params: ScreenParams) -> bool:
    """阈值过滤（可快速应用在缓存的 Candidate 列表上）"""
    if c.avg_price_hfq < params.min_price:
        return False
    if c.avg_amount_yi < params.min_liquidity_yi:
        return False
    if not (params.min_cum_2y_pct <= c.cum_2y_pct <= params.max_cum_2y_pct):
        return False
    if not (params.min_cum_1y_pct <= c.cum_1y_pct <= params.max_cum_1y_pct):
        return False
    if not (params.min_cum_60d_pct <= c.cum_60d_pct <= params.max_cum_60d_pct):
        return False
    if c.max_30d_up > params.max_30d_move_pct:
        return False
    if c.max_30d_down < -params.max_30d_move_pct:
        return False
    if c.range_ratio_1y > params.max_range_ratio:
        return False
    if c.ann_vol_pct < params.min_volatility_pct:
        return False
    # 新增：日内振幅命中率 ≥ 最低要求
    # （hit_ratio 已基于 params.daily_amp_threshold_pct 在 compute_metrics 阶段算好）
    if c.daily_amp_hit_ratio_30d < params.min_daily_amp_hit_ratio:
        return False
    return True


# 兼容旧 API（stage 老代码）
def analyze_symbol(symbol: str, name: str, industry: str, params: ScreenParams) -> Optional[Candidate]:
    c = compute_metrics(symbol, name, industry,
                        params.start_date, params.end_date,
                        params.exclude_bear, params.bear_start, params.bear_end)
    if c is None:
        return None
    return c if passes_filters(c, params) else None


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
    """批量拉实时价：直接用底层 _get_em_df/_get_sina_df 获取全市场 df，
    一次 .set_index 后 O(1) 查表（Review M4 修复：避免 N 次 pandas filter）。"""
    import logging
    logger = logging.getLogger(__name__)
    out: dict[str, Optional[float]] = {s: None for s in symbols}
    if not symbols:
        return out

    try:
        from src.market_data.fundamental_data import _get_em_df, _get_sina_df
        df = _get_em_df()
        if df is None or df.empty:
            df = _get_sina_df()
        if df is None or df.empty:
            logger.warning("[grid_screener] 全市场行情拉取失败")
            return out

        # 建立 symbol → 最新价 的 dict。
        # 新浪代码带前缀 (sh/sz/bj)，东财是纯 6 位 → 两边都去前缀后匹配
        if '代码' in df.columns and '最新价' in df.columns:
            def _strip_prefix(s: str) -> str:
                s = str(s)
                return s[2:] if len(s) > 6 and s[:2].lower() in ('sh', 'sz', 'bj') else s

            codes = df['代码'].astype(str).map(_strip_prefix)
            price_map = dict(zip(codes, df['最新价']))
            for sym in symbols:
                v = price_map.get(sym)
                if v is None:
                    continue
                try:
                    price = float(v)
                    if price > 0:
                        out[sym] = price
                except (ValueError, TypeError):
                    pass
    except Exception as e:
        logger.warning(f"[grid_screener] 批量实时价获取失败: {e}")
    return out


def feasibility_for(price: Optional[float], capital: float,
                    base_hold_pct: float, share_pct: float,
                    symbol: str = '') -> dict:
    if price is None or price <= 0:
        return {'lot_yuan': None, 'base_lots': None, 'ammo_grids': None, 'feasibility': 'price_unknown'}
    unit = lot_size_for(symbol)
    lot_yuan = price * unit
    base_lots = int((capital * base_hold_pct) // lot_yuan)
    ammo = capital * (1 - base_hold_pct)
    avg_grid_price = price * 0.90
    grids = int(ammo // (avg_grid_price * unit))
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
def compute_all_metrics(
    start_date: str,
    end_date: str,
    exclude_bear: bool,
    bear_start: str,
    bear_end: str,
    daily_amp_threshold_pct: float = DEFAULT_DAILY_AMP_THRESHOLD_PCT,
    exclude_announcement_risk: bool = True,
    progress_callback=None,
) -> list[Candidate]:
    """全市场扫一遍，计算每股指标（不应用阈值）。可被不同参数组合复用（Review M2）。

    daily_amp_threshold_pct 影响 hit_ratio 计算，所以是 compute 时的参数。
    改这个参数需要重算 metrics；改 min_daily_amp_hit_ratio 只需 filter（秒级）。

    exclude_announcement_risk=True 时，一次性构建公告风险 map（~0.5s），
    匹配到 S/A/B/C 级任一条命中则跳过该股。
    """
    stocks = loaders.load_stock_list()
    industry_df = loaders.load_stock_industry()
    industry_map = dict(zip(
        industry_df['symbol'].astype(str),
        industry_df['industry'].fillna('').astype(str),
    ))

    # 公告风险 map（一次性构建，O(公告数) 关键词匹配）
    risk_map: dict[str, set[str]] = {}
    if exclude_announcement_risk:
        try:
            risk_map = build_risk_map()
            if not risk_map:
                import logging
                logging.getLogger(__name__).warning(
                    "[grid] 公告 risk_map 为空（DB 缺失或无命中），公告过滤实际未生效"
                )
        except Exception as e:
            import logging
            logging.getLogger(__name__).warning(
                f"[grid] 构建公告 risk_map 失败: {e}", exc_info=True
            )
            risk_map = {}

    out: list[Candidate] = []
    total = len(stocks)
    for i, row in enumerate(stocks.itertuples(index=False)):
        sym = str(row.symbol)
        name = row.name or ''
        if not is_tradable_name(name):
            continue
        # 公告反向过滤
        if exclude_announcement_risk and is_blocked(risk_map, sym):
            continue
        industry = industry_map.get(sym, '')
        c = compute_metrics(sym, name, industry,
                            start_date, end_date,
                            exclude_bear, bear_start, bear_end,
                            daily_amp_threshold_pct=daily_amp_threshold_pct)
        if c is not None:
            out.append(c)
        if progress_callback and (i + 1) % 500 == 0:
            progress_callback(i + 1, total, len(out))
    return out


def screen_candidates(
    params: Optional[ScreenParams] = None,
    top_n: int = 30,
    fetch_prices: bool = True,
    progress_callback=None,
    precomputed_metrics: Optional[list[Candidate]] = None,
) -> list[Candidate]:
    """
    全市场扫一遍，返回按 osc_score 降序的 top_n 候选。
    precomputed_metrics 传入时直接复用（避免重扫 5000 股，Review M2）。
    fetch_prices=True 时为 top_n 候选批量拉实时价（秒级）。
    """
    p = params or ScreenParams()

    if precomputed_metrics is not None:
        all_metrics = precomputed_metrics
    else:
        all_metrics = compute_all_metrics(
            p.start_date, p.end_date,
            p.exclude_bear, p.bear_start, p.bear_end,
            progress_callback=progress_callback,
        )

    candidates = [c for c in all_metrics if passes_filters(c, p)]
    candidates.sort(key=lambda c: c.osc_score, reverse=True)
    top = candidates[:top_n]

    if fetch_prices and top:
        # 一次批量查价（走 FundamentalDataService 的全市场缓存）
        prices = fetch_real_prices_batch([c.symbol for c in top])
        for c in top:
            price = prices.get(c.symbol)
            c.real_price = price
            fe = feasibility_for(price, p.capital, p.base_hold_pct, p.share_pct, symbol=c.symbol)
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
COMMISSION_RATE = 0.00025    # 万 2.5
MIN_COMMISSION = 5.0         # 最低 5 元
STAMP_RATE_SELL = 0.0005     # 印花税 万 5（仅卖出）
TRANSFER_RATE = 0.00001      # 过户费 万 0.1（买卖双边）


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

    # 科创板起买 200 股
    unit = lot_size_for(symbol)

    # 每笔建议股数：低价股必须大笔否则佣金吃掉利润
    # 规则：单笔金额 >= 1000 元确保覆盖最低佣金
    min_amount = 1000.0
    lots = max(1, int(np.ceil(min_amount / (base_price * unit))))
    shares_per_order = lots * unit

    # 底仓
    base_hold_cash = capital * base_hold_pct
    base_shares = int(base_hold_cash // (base_price * unit)) * unit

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
