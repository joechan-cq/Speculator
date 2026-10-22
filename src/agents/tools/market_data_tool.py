"""
Market Data Tool
行情数据工具 - 提供股票、板块、指数的行情数据查询

基于 src.market_data 模块封装
"""

from typing import Any, Dict, List, Optional
from ._coerce import to_int

from ..base_tool import BaseTool
from ...market_data import MarketData, Stock

from src.monitor.logger import agent_logger as logger


def _compute_amount_stats(kline_data: List[Dict[str, Any]]) -> Dict[str, Any]:
    """日均成交额（trimmed mean，去掉最高最低各 1 日）"""
    amounts = [d.get("amount", 0) for d in kline_data if d.get("amount") is not None]
    amounts = [a for a in amounts if a > 0]
    if len(amounts) >= 3:
        trimmed = sorted(amounts)[1:-1]
        trimmed_avg = sum(trimmed) / len(trimmed)
    elif amounts:
        trimmed_avg = sum(amounts) / len(amounts)
    else:
        return {"avg_amount_trimmed_100mil": 0.0}
    return {
        "avg_amount_trimmed_100mil": round(trimmed_avg / 100_000_000, 4),
        "note": "单位=亿元；去掉最高最低 1 日均值，用于流动性一票否决（阈值 1.2 亿）",
    }


def _mean(xs: List[float]) -> float:
    return sum(xs) / len(xs) if xs else 0.0


def _ema(series: List[float], period: int) -> List[float]:
    """标准 EMA，warmup = period 起前值取 SMA。"""
    if len(series) < period:
        return []
    k = 2 / (period + 1)
    seed = _mean(series[:period])
    out = [seed]
    for v in series[period:]:
        out.append(out[-1] + k * (v - out[-1]))
    return out  # 长度 = len(series) - period + 1


def _rsi_wilder(closes: List[float], period: int = 14) -> float:
    """Wilder's RSI。需要 period+1 条数据，返回最新 RSI 值；不足则返回 None。"""
    if len(closes) < period + 1:
        return None  # type: ignore[return-value]
    alpha = 1.0 / period
    gains = []
    losses = []
    for i in range(1, len(closes)):
        d = closes[i] - closes[i - 1]
        gains.append(max(d, 0.0))
        losses.append(max(-d, 0.0))
    # Wilder smoothing (EMA with alpha=1/period, min_periods=period)
    avg_g = _mean(gains[:period])
    avg_l = _mean(losses[:period])
    for i in range(period, len(gains)):
        avg_g = avg_g * (1 - alpha) + gains[i] * alpha
        avg_l = avg_l * (1 - alpha) + losses[i] * alpha
    if avg_l == 0:
        return 100.0
    rs = avg_g / avg_l
    return 100.0 - 100.0 / (1.0 + rs)


def _compute_kline_stats(kline_data: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    从 K 线序列计算常用统计。**能算就算，样本不足则该字段缺失**。
    输入：kline_data 按时间升序排列，每条含 open/close/high/low/volume
    """
    if not kline_data:
        return {}
    closes = [float(d.get("close", 0) or 0) for d in kline_data]
    highs = [float(d.get("high", 0) or 0) for d in kline_data]
    lows = [float(d.get("low", 0) or 0) for d in kline_data]
    volumes = [float(d.get("volume", 0) or 0) for d in kline_data]
    opens = [float(d.get("open", 0) or 0) for d in kline_data]
    turnover_rates = [float(d.get("turnover_rate", 0) or 0) for d in kline_data]
    n = len(closes)
    stats: Dict[str, Any] = {"count": n}

    # 换手率（%）：最新值 + 近 5 日均值
    if turnover_rates and turnover_rates[-1] > 0:
        stats["turnover_rate_latest"] = round(turnover_rates[-1], 2)
    if n >= 5 and any(t > 0 for t in turnover_rates[-5:]):
        stats["turnover_rate_avg_5d"] = round(_mean(turnover_rates[-5:]), 2)

    # 均线
    if n >= 5:
        stats["ma5"] = round(_mean(closes[-5:]), 3)
    if n >= 10:
        stats["ma10"] = round(_mean(closes[-10:]), 3)
    if n >= 20:
        stats["ma20"] = round(_mean(closes[-20:]), 3)

    # 20 日均量
    if n >= 20:
        stats["avg_volume_20d"] = round(_mean(volumes[-20:]), 0)

    # 累计涨幅
    if n >= 6:  # 5 日累计需要 6 个 close（首末对比）
        stats["cum_pct_5d"] = round((closes[-1] - closes[-6]) / closes[-6] * 100, 2) if closes[-6] else None

    # 20 日高低点
    if n >= 20:
        stats["highest_20d"] = round(max(highs[-20:]), 3)
        stats["lowest_20d"] = round(min(lows[-20:]), 3)

    # 日收益率标准差（波动率，行业标准）
    def _return_std(window: int) -> float:
        if n < window + 1:
            return None  # type: ignore[return-value]
        rets = []
        for i in range(-window, 0):
            prev = closes[i - 1]
            if prev > 0:
                rets.append((closes[i] - prev) / prev * 100)
        if len(rets) < 2:
            return None  # type: ignore[return-value]
        m = _mean(rets)
        var = sum((r - m) ** 2 for r in rets) / (len(rets) - 1)
        return round(var ** 0.5, 3)

    std_5 = _return_std(5)
    if std_5 is not None:
        stats["daily_return_std_5d_pct"] = std_5
    std_10 = _return_std(10)
    if std_10 is not None:
        stats["daily_return_std_10d_pct"] = std_10

    # RSI14（Wilder's smoothing，与行业标准一致）
    rsi14 = _rsi_wilder(closes, 14)
    if rsi14 is not None:
        stats["rsi14"] = round(rsi14, 2)

    # MACD 12/26/9 —— 仅输出金叉标志（策略只用此字段）
    if n >= 35:  # 26 EMA + 9 DEA 收敛需求
        ema12 = _ema(closes, 12)
        ema26 = _ema(closes, 26)
        offset = len(ema12) - len(ema26)
        if offset >= 0:
            dif = [ema12[i + offset] - ema26[i] for i in range(len(ema26))]
            dea = _ema(dif, 9)
            if dea and len(dea) >= 4:
                dif_aligned = dif[-len(dea):]
                golden = False
                for i in range(-3, 0):
                    if dif_aligned[i - 1] <= dea[i - 1] and dif_aligned[i] > dea[i]:
                        golden = True
                        break
                stats["macd"] = {"golden_cross_in_last_3d": golden}

    # 最新蜡烛（实体、影线占比）
    latest_candle = None
    if n >= 1:
        o, c, h, l = opens[-1], closes[-1], highs[-1], lows[-1]
        rng = h - l
        if rng > 0:
            body = abs(c - o)
            upper_shadow = h - max(o, c)
            lower_shadow = min(o, c) - l
            latest_candle = {
                "date": kline_data[-1].get("date"),
                "body_pct": round(body / rng * 100, 1),
                "upper_shadow_pct": round(upper_shadow / rng * 100, 1),
                "lower_shadow_pct": round(lower_shadow / rng * 100, 1),
                "is_bullish": c > o,
            }
            stats["latest_candle"] = latest_candle

    # K 线组合形态（锤子线 / 看涨吞没，命中其一对应 8.1 的 s_pat = 1）
    # 严格形态定义，回测验证：锤子线 ≥4 组 T+10 +5.14%、胜率 72.5%
    pattern = None
    if latest_candle and n >= 6:
        bp = latest_candle["body_pct"]
        up = latest_candle["upper_shadow_pct"]
        lp = latest_candle["lower_shadow_pct"]
        # 下跌趋势：T-1 收盘 < T-5 收盘
        down_trend = closes[-2] < closes[-6]
        # 锤子线：下跌趋势 + 小实体(<30) + 长下影(>60) + 极短上影(<10)
        if down_trend and bp < 30 and lp > 60 and up < 10:
            pattern = "hammer"
        else:
            # 看涨吞没：T-1 阴线 + T 阳线 + T 实体完全包住 T-1 实体
            o_prev, c_prev = opens[-2], closes[-2]
            prev_bearish = c_prev < o_prev
            if prev_bearish and latest_candle["is_bullish"]:
                if o <= c_prev and c >= o_prev:
                    pattern = "bullish_engulfing"
    if pattern:
        stats["candle_pattern"] = pattern

    return stats


def _compute_chop_signals(kline_data: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    震荡市判定 4 条件（沪指近 25 日 K 线）：
    1. 近 10 日收盘价高低振幅 < 5%
    2. 近 10 日涨跌日交替 ≥ 5 次
    3. 近 5 日日收益率标准差 < 1.5%（波动率）
    4. MA20 斜率接近 0（|今 vs 10 日前| / 10日前 MA20 < 1%）
    满足 ≥ 3 条 → 震荡市
    """
    signals = {
        'amplitude_below_5pct': None,
        'amplitude_10d_pct': None,
        'alternation_ge_5': None,
        'alternation_count_10d': None,
        'return_std_below_1_5pct': None,
        'daily_return_std_5d_pct': None,
        'ma20_slope_near_zero': None,
        'ma20_slope_10d_pct': None,
        'satisfied_count': 0,
    }
    if not kline_data:
        return signals

    closes = [float(d.get('close', 0) or 0) for d in kline_data]
    highs = [float(d.get('high', 0) or 0) for d in kline_data]
    lows = [float(d.get('low', 0) or 0) for d in kline_data]
    n = len(closes)
    satisfied = 0

    # 条件 1: 近 10 日振幅 < 5%
    if n >= 10:
        h10, l10 = max(highs[-10:]), min(lows[-10:])
        if l10 > 0:
            amp = (h10 - l10) / l10 * 100
            signals['amplitude_10d_pct'] = round(amp, 2)
            signals['amplitude_below_5pct'] = amp < 5
            if signals['amplitude_below_5pct']:
                satisfied += 1

    # 条件 2: 近 10 日涨跌交替 ≥ 5 次
    if n >= 11:
        directions = []
        for i in range(-10, 0):
            diff = closes[i] - closes[i - 1]
            directions.append(1 if diff > 0 else (-1 if diff < 0 else 0))
        alternation = sum(1 for i in range(1, len(directions)) if directions[i] * directions[i - 1] < 0)
        signals['alternation_count_10d'] = alternation
        signals['alternation_ge_5'] = alternation >= 5
        if signals['alternation_ge_5']:
            satisfied += 1

    # 条件 3: 近 5 日日收益率标准差 < 1.5%（波动率）
    if n >= 6:
        rets = []
        for i in range(-5, 0):
            prev = closes[i - 1]
            if prev > 0:
                rets.append((closes[i] - prev) / prev * 100)
        if len(rets) >= 2:
            m = sum(rets) / len(rets)
            var = sum((r - m) ** 2 for r in rets) / (len(rets) - 1)
            std = var ** 0.5
            signals['daily_return_std_5d_pct'] = round(std, 3)
            signals['return_std_below_1_5pct'] = std < 1.5
            if signals['return_std_below_1_5pct']:
                satisfied += 1

    # 条件 4: MA20 斜率接近 0
    if n >= 30:
        ma20_today = sum(closes[-20:]) / 20
        ma20_10d_ago = sum(closes[-30:-10]) / 20
        if ma20_10d_ago > 0:
            slope = (ma20_today - ma20_10d_ago) / ma20_10d_ago * 100
            signals['ma20_slope_10d_pct'] = round(slope, 3)
            signals['ma20_slope_near_zero'] = abs(slope) < 1
            if signals['ma20_slope_near_zero']:
                satisfied += 1

    signals['satisfied_count'] = satisfied
    return signals


def _compute_structural_split(market_data) -> Dict[str, Any]:
    """
    结构性分化判定：沪深 300 vs 中证 1000 近 5 日累计涨跌
    - 方向相反 且 差异 > 3% → 结构性分化

    数据源：ak.stock_zh_index_daily（新浪），指数代码需 sh 前缀
    """
    result = {
        'is_split': False,
        'hs300_cum_pct_5d': None,
        'zz1000_cum_pct_5d': None,
        'direction_opposite': None,
        'diff_pct': None,
    }

    def _fetch_index_cum_pct_5d(symbol_with_prefix: str) -> Optional[float]:
        """拿指数近 5 日累计涨跌幅（% 单位）"""
        try:
            import akshare as ak
            df = ak.stock_zh_index_daily(symbol=symbol_with_prefix)
            if df is None or len(df) < 6:
                return None
            closes = df['close'].astype(float).tolist()
            if closes[-6] <= 0:
                return None
            return round((closes[-1] - closes[-6]) / closes[-6] * 100, 2)
        except Exception as e:
            logger.debug(f"结构性分化数据源获取失败 {symbol_with_prefix}: {e}")
            return None

    try:
        result['hs300_cum_pct_5d'] = _fetch_index_cum_pct_5d('sh000300')
        result['zz1000_cum_pct_5d'] = _fetch_index_cum_pct_5d('sh000852')
        hs = result.get('hs300_cum_pct_5d')
        zz = result.get('zz1000_cum_pct_5d')
        if hs is not None and zz is not None:
            opposite = (hs > 0 and zz < 0) or (hs < 0 and zz > 0)
            diff = abs(hs - zz)
            result['direction_opposite'] = opposite
            result['diff_pct'] = round(diff, 2)
            result['is_split'] = opposite and diff > 3
    except Exception as e:
        logger.warning(f"结构性分化判定失败：{e}")
    return result


class MarketDataTool(BaseTool):
    """
    行情数据工具
    
    提供以下功能：
    - 获取股票实时行情
    - 获取 K 线数据
    - 获取股票基本信息
    - 获取板块行情
    - 批量获取行情
    """
    
    name = "market_data"
    description = "获取股票、板块、指数的行情数据，包括实时价格、K 线、成交量等"
    
    # 工具方法列表：(工具名, 功能描述, 实现方法名, 参数说明, 返回说明)
    tools = [
        (
            "quote",
            "获取单个股票实时行情",
            "get_quote",
            {
                "symbol": {"type": "string", "description": "股票代码（如 '600519'）"},
            },
            {"symbol": "股票代码", "name": "股票名称", "current_price": "当前价格", "change_percent": "涨跌幅（%）", "change_amount": "涨跌额", "volume": "成交量", "turnover": "成交额", "high": "最高价", "low": "最低价", "open": "开盘价", "prev_close": "昨收价"}
        ),
        (
            "kline",
            "获取 K 线数据",
            "get_kline",
            {
                "symbol": {"type": "string", "description": "股票代码"},
                "period": {"type": "string", "enum": ["daily", "weekly", "monthly"], "description": "K 线周期", "default": "daily"},
                "days": {"type": "integer", "description": "天数", "default": 60},
                "use_cache": {"type": "boolean", "description": "是否使用缓存", "default": True},
                "include_raw_data": {"type": "boolean", "description": "是否携带完整 K 线明细数组（默认 False，节省 token；正常场景读 kline_stats 即可）", "default": False},
            },
            {"symbol": "股票代码", "period": "周期", "count": "数据条数", "data": "K 线数据列表（仅 include_raw_data=True 时返回，含 open/close/high/low/volume/amount 等）", "amount_stats": "日均成交额（trimmed mean）：avg_amount_trimmed_100mil(亿元)；用于流动性一票否决（阈值 1.2 亿）", "kline_stats": "K 线技术指标：ma5/ma10/ma20、avg_volume_20d、cum_pct_5d(5日累计涨幅%)、highest_20d/lowest_20d、daily_return_std_5d_pct/daily_return_std_10d_pct(日收益率标准差=波动率%)、rsi14(Wilder's RSI14，<40 对应 8.1 的 s_rsi=1)、candle_pattern(命中 'hammer' 锤子线 或 'bullish_engulfing' 看涨吞没 → s_pat=1)、macd.golden_cross_in_last_3d(近3日金叉 → s_macd=1)、latest_candle(实体/影线占比/is_bullish)、turnover_rate_latest/turnover_rate_avg_5d(换手率%，最新值/近5日均值)"}
        ),
        (
            "info",
            "获取股票基本信息",
            "get_stock_info",
            {
                "symbol": {"type": "string", "description": "股票代码"},
                "use_cache": {"type": "boolean", "description": "是否使用缓存", "default": True},
            },
            {"code": "股票代码", "name": "股票名称", "market": "市场", "industry": "行业"}
        ),
        (
            "batch_quote",
            "批量获取行情",
            "get_batch_quote",
            {
                "symbols": {"type": "array", "items": {"type": "string"}, "description": "股票代码列表"},
            },
            {"count": "成功获取的股票数量", "quotes": "行情数据字典"}
        ),
        (
            "sector_quote",
            "获取板块行情",
            "get_sector_quote",
            {
                "sector_name": {"type": "string", "description": "行业板块名称，必须是 sector_rank 返回的具体行业名称（如 '半导体'、'银行'、'新能源车'），不可传市场名称（如'沪深A股'）"},
            },
            {"sector_name": "板块名称", "latest_price": "最新价", "change_percent": "涨跌幅（%）", "change_amount": "涨跌额", "volume": "成交量", "turnover": "成交额", "rise_count": "上涨家数", "fall_count": "下跌家数"}
        ),
        (
            "summary",
            "获取股票数据摘要（便捷方法，含行情/基本信息/近30日K线汇总）",
            "get_summary",
            {
                "symbol": {"type": "string", "description": "股票代码"},
            },
            {"symbol": "股票代码", "quote": "实时行情（current_price/change_percent等）", "info": "基本信息（name/industry等）", "kline_summary": "K线摘要（count/start_date/end_date/latest_close/price_change）"}
        ),
        (
            "market_overview",
            "获取市场概览数据，包含市场情绪和熊市判断（is_bear_market）",
            "get_market_overview",
            {},
            {"market_sentiment": "市场情绪（含 is_bear_market 熊市标记）", "exchange_rate": "汇率", "global_indices": "全球股指", "commodities": "大宗商品"}
        ),
        (
            "strong_stocks",
            "获取当日强势股池，并统计各行业占比，返回占比最大行业及其股票列表，用于熊市对冲建仓选股",
            "get_strong_stocks",
            {},
            {"top_industry": "强势股最多的行业名称", "industry_count": "该行业在强势股池中的数量", "total_count": "强势股池总数量", "stocks": "该行业的强势股列表（code/name/change_pct/reason）"}
        ),
        (
            "oversold_stocks",
            "抄底候选股池：调用同花顺连续下跌接口(stock_rank_lxxd_ths)，筛出连续下跌累计跌幅 > 15% 的股票，按跌幅倒序取前 5 只。用于 11.4 抄底策略候选池。",
            "get_oversold_stocks",
            {},
            {"count": "返回股票数（最多 5）", "stocks": "候选股列表（code/name/close/consecutive_down_days/cum_drop_pct/industry）"}
        ),
        (
            "market_sentiment",
            "获取市场情绪指标",
            "get_market_sentiment",
            {},
            {"rise_count": "上涨家数", "fall_count": "下跌家数", "limit_up": "涨停家数", "limit_down": "跌停家数"}
        ),
        (
            "sector_rank",
            "获取板块排行榜",
            "get_sector_rank",
            {
                "rank_type": {"type": "string", "enum": ["rise", "fall"], "description": "排行榜类型（rise=涨幅，fall=跌幅）"},
                "top_n": {"type": "integer", "description": "返回前 N 个", "default": 10},
            },
            {"rank_type": "排行榜类型", "sectors": "板块列表"}
        ),
        (
            "main_force_flow",
            "获取主力资金流向；target_type=stock 时返回近5日趋势，target_type=industry 时返回行业排行",
            "get_main_force_flow",
            {
                "target_type": {"type": "string", "enum": ["industry", "stock"], "description": "目标类型（industry=行业排行，stock=个股近5日趋势）", "default": "industry"},
                "symbol": {"type": "string", "description": "target_type=stock 时填股票代码，industry 时可为空", "default": ""},
            },
            {"target_type": "目标类型", "latest": "（stock）最新一日：main_force_net_inflow/super_large_net_inflow/large_net_inflow", "trend": "（stock）近5日：daily列表 + consecutive_outflow_3d + consecutive_inflow_3d + cum_5d_main_force_net(近5日累计主力净流入，元) + cum_5d_positive(bool，用于抄底逆势资金判定)", "sectors": "（industry）行业资金流列表：name/main_force_net_inflow"}
        ),
        (
            "global_indices",
            "获取全球股指和大宗商品",
            "get_global_indices",
            {},
            {"us_indices": "美股指数", "commodities": "大宗商品价格", "exchange_rate": "汇率"}
        ),
        (
            "block_trade_active",
            "获取近一月大宗交易活跃 A 股榜单（东方财富）。返回全市场，含上榜次数（溢价/折价）、折溢率、成交额占流通市值比、上榜日后 1/5/10/20 日历史平均涨跌幅。用于选股筛选：溢价上榜为强机构买入信号，折价上榜多为大股东减持套现，需分开对待。",
            "get_block_trade_active",
            {},
            {
                "count": "记录数",
                "data": "股票列表：symbol/name/latest_price/pct_change/last_date/total_count/premium_count/discount_count/total_amount_wan/premium_ratio/amount_to_float_mcap_ratio/post_pct_1d/post_pct_5d/post_pct_10d/post_pct_20d",
            }
        ),
        (
            "margin_data",
            "获取个股融资融券数据（近5个交易日），包含融资余额、融资占流通市值比、融券余量趋势",
            "get_margin_data",
            {
                "symbol": {"type": "string", "description": "股票代码（如 '600519'）"},
            },
            {"symbol": "股票代码", "exchange": "交易所（SSE/SZSE）", "latest": "最新一日（date/margin_balance/margin_buy/short_volume）", "trend": "近5日趋势（days/balances列表/description）", "margin_ratio": "融资占流通市值比（%，>8%为高杠杆）", "risk_level": "融资风险等级"}
        ),
    ]
    
    def __init__(self, enable_cache: bool = True):
        """
        初始化行情数据工具
        
        Args:
            enable_cache: 是否启用缓存
        """
        self.market_data = MarketData(enable_cache=enable_cache)
        super().__init__()
    
    def _initialize(self):
        """初始化工具"""
        logger.debug("MarketDataTool 初始化完成")
    
    def get_quote(self, symbol: str) -> Dict[str, Any]:
        """
        获取单个股票实时行情（强制使用 5 分钟缓存）
        
        Args:
            symbol: 股票代码
        
        Returns:
            行情数据字典
        """
        try:
            logger.debug(f"获取股票 {symbol} 实时行情...")
            
            stock = Stock(symbol, self.market_data)
            quote = stock.quote(use_cache=True)
            
            result = {
                "symbol": symbol,
                "name": quote.name,
                "current_price": quote.current_price,
                "change_percent": quote.change_percent,
                "change_amount": quote.change_amount,
                "volume": quote.volume,
                "turnover": quote.turnover,
                "high": quote.high,
                "low": quote.low,
                "open": quote.open,
                "prev_close": quote.prev_close,
                "timestamp": quote.timestamp.isoformat() if quote.timestamp else None
            }
            
            logger.debug(f"股票 {symbol} 行情获取成功：{quote.current_price} ({quote.change_percent}%)")
            return result
            
        except Exception as e:
            logger.error(f"获取股票 {symbol} 行情失败：{e}")
            return {"error": str(e), "symbol": symbol}
    
    def get_kline(
        self,
        symbol: str,
        period: str = "daily",
        days: int = 30,
        use_cache: bool = True,
        include_raw_data: bool = False,
    ) -> Dict[str, Any]:
        """
        获取 K 线数据

        Args:
            symbol: 股票代码
            period: K 线周期
            days: 获取天数
            use_cache: 是否使用缓存
            include_raw_data: 是否在返回中携带完整 K 线明细数组（默认 False，节省 token）；
                              仅在需要遍历原始 K 线时才置 True，正常场景读 kline_stats 即可

        Returns:
            K 线数据字典
        """
        try:
            # 类型转换（LLM 传递的参数都是字符串）
            days = int(days) if isinstance(days, str) else days
            use_cache = use_cache.lower() == 'true' if isinstance(use_cache, str) else use_cache
            include_raw_data = include_raw_data.lower() == 'true' if isinstance(include_raw_data, str) else include_raw_data

            logger.debug(f"获取股票 {symbol} 的 {period} K 线数据（{days} 天）...")

            stock = Stock(symbol, self.market_data)
            kline_data = stock.kline(period=period, days=days, use_cache=use_cache)

            if not kline_data:
                logger.warning(f"股票 {symbol} K 线数据为空")
                return {"symbol": symbol, "period": period, "count": 0}

            result = {
                "symbol": symbol,
                "period": period,
                "count": len(kline_data),
                "start_date": kline_data[0]["date"] if kline_data else None,
                "end_date": kline_data[-1]["date"] if kline_data else None,
            }
            if include_raw_data:
                result["data"] = kline_data

            # 附加统计字段：日均成交额 + K 线技术指标（能算就算，样本不足则字段缺失）
            try:
                result["amount_stats"] = _compute_amount_stats(kline_data)
            except Exception as e:
                logger.warning(f"计算 {symbol} 日均成交额失败：{e}")

            try:
                stats = _compute_kline_stats(kline_data)
                if stats:
                    result["kline_stats"] = stats
            except Exception as e:
                logger.warning(f"计算 {symbol} K 线技术指标失败：{e}")

            logger.debug(f"股票 {symbol} K 线获取成功，共 {len(kline_data)} 条")
            return result
            
        except Exception as e:
            logger.error(f"获取股票 {symbol} K 线失败：{e}")
            return {"error": str(e), "symbol": symbol, "period": period}
    
    def get_stock_info(self, symbol: str, use_cache: bool = True) -> Dict[str, Any]:
        """
        获取股票基本信息
        
        Args:
            symbol: 股票代码
            use_cache: 是否使用缓存
        
        Returns:
            基本信息字典
        """
        try:
            # 类型转换（LLM 传递的参数都是字符串）
            use_cache = use_cache.lower() == 'true' if isinstance(use_cache, str) else use_cache
            
            logger.debug(f"获取股票 {symbol} 基本信息...")
            
            stock = Stock(symbol, self.market_data)
            info = stock.info(use_cache=use_cache)
            
            result = {
                "symbol": symbol,
                "name": info.name,
                "industry": info.industry,
                "area": info.area,
                "market": info.market,
                "list_date": info.list_date,
                "total_shares": info.total_shares,
                "circulating_shares": info.circulating_shares,
                "pe_ratio": info.pe_ratio,
                "pb_ratio": info.pb_ratio
            }
            
            logger.debug(f"股票 {symbol} 基本信息获取成功：{info.name} - {info.industry}")
            return result
            
        except Exception as e:
            logger.error(f"获取股票 {symbol} 基本信息失败：{e}")
            return {"error": str(e), "symbol": symbol}
    
    def get_batch_quote(
        self,
        symbols: List[str]
    ) -> Dict[str, Any]:
        """
        批量获取行情（强制使用 5 分钟缓存）
        
        Args:
            symbols: 股票代码列表
        
        Returns:
            行情数据字典
        """
        try:
            if isinstance(symbols, str):
                import json as _json
                try:
                    symbols = _json.loads(symbols)
                except Exception:
                    symbols = [s.strip().strip('"\'') for s in symbols.strip('[]').split(',') if s.strip()]

            logger.debug(f"批量获取 {len(symbols)} 只股票的行情...")

            result = {}
            for symbol in symbols:
                try:
                    quote_result = self.get_quote(symbol)
                    if "error" not in quote_result:
                        result[symbol] = quote_result
                except Exception as e:
                    logger.warning(f"获取 {symbol} 行情失败：{e}")
            
            logger.debug(f"批量获取成功，共 {len(result)} 只股票")
            return {
                "count": len(result),
                "quotes": result
            }
            
        except Exception as e:
            logger.error(f"批量获取行情失败：{e}")
            return {"error": str(e)}
    
    def get_sector_quote(self, sector_name: str) -> Dict[str, Any]:
        """
        获取板块行情
        
        Args:
            sector_name: 板块名称
        
        Returns:
            板块行情字典
        """
        try:
            logger.debug(f"获取板块 {sector_name} 行情...")
            
            # 使用 IndustryDataService
            from ...market_data import get_industry_service
            industry_service = get_industry_service()
            
            quote_data = industry_service.get_industry_quote(sector_name)
            
            if not quote_data:
                logger.warning(f"板块 {sector_name} 行情数据为空")
                return {"error": f"未找到板块 {sector_name} 的数据", "sector_name": sector_name}
            
            # 转换为字典（quote_data 现在是 List[Dict]）
            if len(quote_data) > 0:
                row = quote_data[0]
                result = {
                    "sector_name": sector_name,
                    "latest_price": float(row.get("最新价", 0)),
                    "change_percent": float(row.get("涨跌幅", 0)),
                    "change_amount": float(row.get("涨跌额", 0)),
                    "volume": float(row.get("成交量", 0)),
                    "turnover": float(row.get("成交额", 0)),
                    "rise_count": int(row.get("上涨家数", 0)) if "上涨家数" in row else 0,
                    "fall_count": int(row.get("下跌家数", 0)) if "下跌家数" in row else 0,
                }
            else:
                result = {"error": "数据格式异常"}
            
            logger.debug(f"板块 {sector_name} 行情获取成功：{result.get('change_percent', 0):.2f}%")
            return result
            
        except Exception as e:
            logger.error(f"获取板块 {sector_name} 行情失败：{e}")
            return {"error": str(e), "sector_name": sector_name}
    

    
    def get_summary(self, symbol: str) -> Dict[str, Any]:
        """
        获取股票数据摘要（便捷方法）
        
        Args:
            symbol: 股票代码
        
        Returns:
            数据摘要
        """
        try:
            logger.debug(f"获取股票 {symbol} 数据摘要...")
            
            # 获取行情
            quote_result = self.get_quote(symbol)
            
            # 获取基本信息
            info_result = self.get_stock_info(symbol)
            
            # 获取 K 线（最近 30 天）
            kline_result = self.get_kline(symbol, period="daily", days=30)
            
            summary = {
                "symbol": symbol,
                "quote": quote_result,
                "info": info_result,
                "kline_summary": {
                    "count": kline_result.get("count", 0),
                    "start_date": kline_result.get("start_date"),
                    "end_date": kline_result.get("end_date"),
                    "latest_close": kline_result["data"][-1]["close"] if kline_result.get("data") else 0,
                    "price_change": self._calculate_price_change(kline_result.get("data", []))
                }
            }
            
            logger.debug(f"股票 {symbol} 数据摘要获取成功")
            return summary
            
        except Exception as e:
            logger.error(f"获取股票 {symbol} 数据摘要失败：{e}")
            return {"error": str(e)}
    
    def _calculate_price_change(self, kline_data: List[Dict]) -> float:
        """
        计算价格变化
        
        Args:
            kline_data: K 线数据
        
        Returns:
            价格变化百分比
        """
        if not kline_data or len(kline_data) < 2:
            return 0.0
        
        first_close = kline_data[0]["close"]
        last_close = kline_data[-1]["close"]
        
        if first_close == 0:
            return 0.0
        
        return ((last_close - first_close) / first_close) * 100
    
    # ============== 新增工具方法实现 ==============
    
    def get_market_overview(self) -> Dict[str, Any]:
        """获取市场概览数据，并附加熊市判断"""
        try:
            from ...market_data import get_market_overview, get_market_sentiment
            result = get_market_overview()

            # 附加熊市判断
            if 'market_sentiment' not in result:
                result['market_sentiment'] = {}
            result['market_sentiment']['is_bear_market'] = None

            try:
                sentiment = get_market_sentiment()
                rise_count = sentiment.get('rise_count', 0)
                fall_count = sentiment.get('fall_count', 0)
                total = rise_count + fall_count
                rise_ratio = rise_count / total if total > 0 else 1.0

                # 拉沪指 35 日 K 线（震荡市判定含 MA20 斜率需 ≥ 30 天）
                kline_data = self.market_data.get_kline(code='000001', period='daily', days=35)

                # === 熊市判定 ===
                bear_consecutive = False
                bear_total_drop = False
                if kline_data and len(kline_data) >= 5:
                    recent5 = kline_data[-5:]
                    closes5 = [d['close'] for d in recent5]
                    bear_consecutive = all(closes5[i] > closes5[i + 1] for i in range(4))
                    total_drop = (closes5[-1] - closes5[0]) / closes5[0] * 100
                    bear_total_drop = total_drop < -5.0

                result['market_sentiment']['is_bear_market'] = bear_consecutive and bear_total_drop and rise_ratio < 0.3
                result['market_sentiment']['rise_ratio'] = round(rise_ratio, 3)
                result['market_sentiment']['bear_signals'] = {
                    'consecutive_down_5d': bear_consecutive,
                    'total_drop_over_5pct': bear_total_drop,
                    'rise_ratio_below_30pct': rise_ratio < 0.3,
                }

                # === 震荡市判定（4 条件满足 ≥ 3 即震荡市）===
                chop_signals = _compute_chop_signals(kline_data)
                result['market_sentiment']['chop_signals'] = chop_signals
                satisfied = chop_signals.get('satisfied_count', 0)
                # 熊市优先，震荡市判定不与熊市共存
                is_chop = (satisfied >= 3) and (not result['market_sentiment']['is_bear_market'])
                result['market_sentiment']['is_chop_market'] = is_chop

                # === 结构性分化判定（沪深300 vs 中证1000 近 5 日累计涨跌）===
                split_result = _compute_structural_split(self.market_data)
                result['market_sentiment']['is_structural_split'] = split_result.get('is_split', False)
                result['market_sentiment']['split_signals'] = split_result

                # === 最终市场状态（三态之一）===
                if result['market_sentiment']['is_bear_market']:
                    market_state = 'bear'
                elif is_chop:
                    market_state = 'chop'
                else:
                    market_state = 'trend'
                result['market_sentiment']['market_state'] = market_state
            except Exception as e:
                logger.warning(f"市场状态判断失败：{e}")

            logger.debug("市场概览数据获取成功")
            return result

        except Exception as e:
            logger.error(f"获取市场概览失败：{e}")
            return {"error": str(e)}

    def get_oversold_stocks(self) -> Dict[str, Any]:
        """
        抄底候选股池
        - 数据源：同花顺 stock_rank_lxxd_ths（连续下跌）
        - 过滤：累计跌幅 > 15%（"连续涨跌幅" 字段 <= -15）
        - 排序：按累计跌幅倒序
        - 数量：最多前 5 只
        """
        try:
            import akshare as ak
            df = ak.stock_rank_lxxd_ths()
            if df is None or df.empty:
                return {"count": 0, "stocks": [], "message": "连续下跌数据为空"}

            # 字段：股票代码 / 股票简称 / 收盘价 / 连涨天数（实为连跌天数）/ 连续涨跌幅 / 所属行业
            df = df.copy()
            # 累计涨跌幅（负值代表跌）
            df['_pct'] = df['连续涨跌幅'].astype(float)
            # 只保留累计跌幅 > 15%（即 _pct <= -15）
            df = df[df['_pct'] <= -15.0]
            if df.empty:
                return {"count": 0, "stocks": [], "message": "无累计跌幅 > 15% 的连跌股"}

            # 按累计跌幅倒序（跌得最狠在前）
            df = df.sort_values('_pct', ascending=True).head(5)

            stocks = []
            for _, r in df.iterrows():
                stocks.append({
                    "code": str(r.get('股票代码', '')),
                    "name": str(r.get('股票简称', '')),
                    "close": float(r.get('收盘价', 0) or 0),
                    "consecutive_down_days": int(r.get('连涨天数', 0) or 0),
                    "cum_drop_pct": round(float(r.get('_pct', 0)), 2),
                    "industry": str(r.get('所属行业', '')),
                })
            logger.debug(f"抄底候选池：命中 {len(stocks)} 只")
            return {"count": len(stocks), "stocks": stocks}
        except Exception as e:
            logger.error(f"获取抄底候选池失败：{e}")
            return {"error": str(e), "count": 0, "stocks": []}

    def get_strong_stocks(self) -> Dict[str, Any]:
        """获取当日强势股池，统计行业占比，返回占比最大行业的股票"""
        try:
            import akshare as ak
            from datetime import date
            today = date.today().strftime('%Y%m%d')

            df = ak.stock_zt_pool_strong_em(date=today)
            if df is None or df.empty:
                return {"error": "强势股池数据为空", "total_count": 0}

            total_count = len(df)

            # 统计各行业数量，取最多的行业
            industry_counts = df['所属行业'].value_counts()
            top_industry = str(industry_counts.index[0])
            industry_count = int(industry_counts.iloc[0])

            # 筛选该行业股票
            industry_df = df[df['所属行业'] == top_industry]
            stocks = [
                {
                    "code": str(row['代码']),
                    "name": str(row['名称']),
                    "change_pct": round(float(row['涨跌幅']), 2),
                    "reason": str(row['入选理由']),
                    "turnover_rate": round(float(row['换手率']), 2),
                }
                for _, row in industry_df.iterrows()
            ]

            logger.debug(f"强势股池获取成功：共 {total_count} 只，最强行业 {top_industry}（{industry_count} 只）")
            return {
                "top_industry": top_industry,
                "industry_count": industry_count,
                "total_count": total_count,
                "industry_ratio": round(industry_count / total_count * 100, 1),
                "stocks": stocks,
            }

        except Exception as e:
            logger.error(f"获取强势股池失败：{e}")
            return {"error": str(e)}
    
    def get_market_sentiment(self) -> Dict[str, Any]:
        """获取市场情绪指标"""
        try:
            from ...market_data import get_market_sentiment
            
            result = get_market_sentiment()
            
            logger.debug(f"市场情绪获取成功：{result.get('sentiment', '未知')}")
            return result
            
        except Exception as e:
            logger.error(f"获取市场情绪失败：{e}")
            return {"error": str(e)}
    
    def get_sector_rank(self, rank_type: str = "rise", top_n: int = 10) -> Dict[str, Any]:
        """获取板块排行榜"""
        try:
            top_n = to_int(top_n) or top_n
            from ...market_data import get_industry_service
            
            industry_service = get_industry_service()
            
            # 获取行业排行榜（返回 List[Dict]）
            rank_data = industry_service.get_industry_rank(rank_type=rank_type)
            
            if not rank_data:
                return {"error": "板块排行榜数据为空"}
            
            # 取前 N 个
            rank_data = rank_data[:top_n]
            
            # 转换为字典
            sectors = []
            for row in rank_data:
                sector = {
                    "name": row.get("板块名称", row.get("板块", "")),
                    "change_percent": float(row.get("涨跌幅", 0)),
                    "change_amount": float(row.get("涨跌额", 0)),
                    "latest_price": float(row.get("最新价", 0)),
                }
                sectors.append(sector)
            
            result = {
                "rank_type": rank_type,
                "top_n": top_n,
                "sectors": sectors,
            }
            
            logger.debug(f"板块排行榜获取成功，共 {len(sectors)} 个板块")
            return result
            
        except Exception as e:
            logger.error(f"获取板块排行榜失败：{e}")
            return {"error": str(e)}
    
    def get_main_force_flow(self, target_type: str = "industry", symbol: str = "") -> Dict[str, Any]:
        """获取主力资金流向"""
        try:
            from ...market_data import get_capital_flow_service, get_industry_service
            
            capital_flow_service = get_capital_flow_service()
            industry_service = get_industry_service()
            
            if target_type == "stock" and symbol:
                # 个股资金流（返回 List[Dict]，已按日期降序排列）
                flow_data = capital_flow_service.get_stock_fund_flow(symbol)

                if not flow_data:
                    return {"error": f"未找到股票 {symbol} 的资金流数据，AKShare 接口可能暂不可用"}

                # 取近 5 个交易日用于趋势分析
                recent = flow_data[:5]
                latest = recent[0]

                def _get_flow(record: dict, key: str) -> float:
                    # AKShare 列名可能带空格/连字符，兼容两种格式
                    for k in [key, key.replace(" ", ""), f"{key}-净额", f"{key} - 净额"]:
                        v = record.get(k)
                        if v is not None:
                            try:
                                return float(v)
                            except (ValueError, TypeError):
                                pass
                    return 0.0

                daily = [
                    {
                        "date": str(r.get("日期", "")),
                        "main_force_net": _get_flow(r, "主力净流入"),
                        "super_large_net": _get_flow(r, "超大单净流入"),
                        "large_net": _get_flow(r, "大单净流入"),
                    }
                    for r in recent
                ]

                super_large_vals = [d["super_large_net"] for d in daily]
                consecutive_outflow = (
                    len(super_large_vals) >= 3
                    and all(v < 0 for v in super_large_vals[:3])
                )
                consecutive_inflow = (
                    len(super_large_vals) >= 3
                    and all(v > 0 for v in super_large_vals[:3])
                )

                # 近 5 日主力净流入累计（用于抄底"逆势资金"判定）
                recent5 = daily[:5]
                cum_5d_main_force_net = sum(d.get("main_force_net", 0) or 0 for d in recent5)
                cum_5d_positive = cum_5d_main_force_net > 0

                result = {
                    "target_type": "stock",
                    "symbol": symbol,
                    "latest": {
                        "main_force_net_inflow": _get_flow(latest, "主力净流入"),
                        "super_large_net_inflow": _get_flow(latest, "超大单净流入"),
                        "large_net_inflow": _get_flow(latest, "大单净流入"),
                    },
                    "trend": {
                        "days": len(daily),
                        "daily": daily,
                        "consecutive_outflow_3d": consecutive_outflow,
                        "consecutive_inflow_3d": consecutive_inflow,
                        "cum_5d_main_force_net": round(cum_5d_main_force_net, 2),
                        "cum_5d_positive": cum_5d_positive,
                    },
                }
            
            elif target_type == "industry":
                # 行业资金流（返回 List[Dict]）
                flow_rank_data = industry_service.get_industry_fund_flow_rank()
                
                if not flow_rank_data:
                    return {"error": "行业资金流数据为空"}
                
                # 转换为字典
                sectors = []
                for row in flow_rank_data:
                    sector = {
                        "name": row.get("行业名称", row.get("板块名称", "")),
                        "main_force_net_inflow": float(row.get("主力净流入", 0)),
                    }
                    sectors.append(sector)
                
                result = {
                    "target_type": "industry",
                    "sectors": sectors,
                }
            else:
                return {"error": "参数错误"}
            
            logger.debug(f"主力资金流向获取成功")
            return result
            
        except Exception as e:
            logger.error(f"获取主力资金流向失败：{e}")
            return {"error": str(e)}

    def get_valuation(self, symbol: str) -> Dict[str, Any]:
        """获取股票估值指标"""
        try:
            from ...market_data import get_valuation
            
            valuation = get_valuation(symbol)
            
            if not valuation:
                return {"error": f"未找到股票 {symbol} 的估值数据"}
            
            logger.debug(f"股票 {symbol} 估值获取成功：PE={valuation.get('pe', 0)}")
            return valuation
            
        except Exception as e:
            logger.error(f"获取股票估值失败：{e}")
            return {"error": str(e)}
    
    def get_financial_indicators(self, symbol: str) -> Dict[str, Any]:
        """获取财务指标"""
        try:
            from ...market_data import get_financial_indicators
            
            indicators_data = get_financial_indicators(symbol)
            
            if not indicators_data:
                return {"error": f"未找到股票 {symbol} 的财务指标数据，AKShare 接口可能暂不可用"}
            
            # 安全获取最新数据
            if len(indicators_data) == 0:
                return {"error": f"股票 {symbol} 财务指标数据为空"}
            
            latest = indicators_data[0]
            
            # 安全提取指标，处理列名不存在的情况
            result = {
                "symbol": symbol,
                "indicators": {
                    "roe": float(latest.get("净资产收益率", 0) or 0),
                    "revenue": float(latest.get("营业总收入", 0) or 0),
                    "net_profit": float(latest.get("净利润", 0) or 0),
                    "gross_margin": float(latest.get("销售毛利率", 0) or 0),
                    "debt_ratio": float(latest.get("资产负债率", 0) or 0),
                }
            }
            
            logger.debug(f"股票 {symbol} 财务指标获取成功")
            return result
            
        except Exception as e:
            error_msg = str(e)
            logger.error(f"获取财务指标失败：{error_msg}")
            return {"error": f"获取财务指标失败：{error_msg}"}
    
    def get_global_indices(self) -> Dict[str, Any]:
        """获取全球股指和大宗商品价格"""
        try:
            from ...market_data import get_global_indices, get_commodity_prices, get_exchange_rate
            
            # 获取全球股指
            global_indices_df = get_global_indices()
            
            # 获取大宗商品价格
            commodities = get_commodity_prices()
            
            # 获取汇率
            exchange_rate = get_exchange_rate()
            
            result = {
                "global_indices": (
                    global_indices_df if isinstance(global_indices_df, list)
                    else (global_indices_df.to_dict(orient="records") if not global_indices_df.empty else [])
                ),
                "commodities": commodities,
                "exchange_rate": exchange_rate,
            }
            
            logger.debug(f"全球股指和大宗商品数据获取成功")
            return result
            
        except Exception as e:
            logger.error(f"获取全球股指和大宗商品失败：{e}")
            return {"error": str(e)}

    def get_block_trade_active(self) -> Dict[str, Any]:
        """
        获取近一月大宗交易活跃 A 股榜单。

        先尝试本地缓存 `data/market_data/block_trade/active_latest.parquet`
        （由 block_trade_updater_task 每日 15:45 刷新）→ 毫秒级返回。
        本地无/过期（> 1 自然日）→ 回落 akshare `stock_dzjy_hygtj`。
        """
        try:
            import math
            from pathlib import Path
            from datetime import datetime, timedelta
            import pandas as pd

            local_file = Path(__file__).resolve().parents[3] / "data" / "market_data" / "block_trade" / "active_latest.parquet"
            df = None
            if local_file.exists():
                try:
                    mtime = datetime.fromtimestamp(local_file.stat().st_mtime)
                    if datetime.now() - mtime < timedelta(days=1):
                        local_df = pd.read_parquet(local_file)
                        if not local_df.empty and "_empty" not in local_df.columns:
                            df = local_df
                            logger.debug(f"[block_trade] 本地缓存命中（刷新于 {mtime.strftime('%Y-%m-%d %H:%M')}）")
                except Exception as e:
                    logger.warning(f"[block_trade] 读本地缓存失败：{e}，回落 akshare")

            if df is None:
                import akshare as ak
                df = ak.stock_dzjy_hygtj(symbol="近一月")
            if df is None or df.empty:
                return {"error": "大宗交易活跃榜数据为空", "count": 0, "data": []}

            def _num(v, default=0.0) -> float:
                try:
                    f = float(v)
                    return default if math.isnan(f) else f
                except (TypeError, ValueError):
                    return default

            def _int(v) -> int:
                return int(_num(v, 0))

            data = []
            for _, row in df.iterrows():
                data.append({
                    "symbol": str(row.get("证券代码", "")),
                    "name": str(row.get("证券简称", "")),
                    "latest_price": _num(row.get("最新价")),
                    "pct_change": _num(row.get("涨跌幅")),
                    "last_date": str(row.get("最近上榜日", "")),
                    "total_count": _int(row.get("上榜次数-总计")),
                    "premium_count": _int(row.get("上榜次数-溢价")),
                    "discount_count": _int(row.get("上榜次数-折价")),
                    "total_amount_wan": _num(row.get("总成交额")),
                    "premium_ratio": _num(row.get("折溢率")),
                    "amount_to_float_mcap_ratio": _num(row.get("成交总额/流通市值")),
                    "post_pct_1d": _num(row.get("上榜日后平均涨跌幅-1日")),
                    "post_pct_5d": _num(row.get("上榜日后平均涨跌幅-5日")),
                    "post_pct_10d": _num(row.get("上榜日后平均涨跌幅-10日")),
                    "post_pct_20d": _num(row.get("上榜日后平均涨跌幅-20日")),
                })

            logger.debug(f"大宗交易活跃榜（近一月）：{len(data)} 条")
            return {"count": len(data), "data": data}
        except Exception as e:
            logger.error(f"获取大宗交易活跃榜失败：{e}")
            return {"error": str(e), "count": 0, "data": []}

    def get_margin_data(self, symbol: str) -> Dict[str, Any]:
        """
        获取个股融资融券数据（近5个交易日）

        根据股票代码前缀自动判断交易所：
        - 6xx / 5xx → 上交所 (stock_margin_detail_sse)
        - 0xx / 3xx / 其他 → 深交所 (stock_margin_detail_szse)

        Args:
            symbol: 股票代码

        Returns:
            融资融券数据字典，含近5日趋势和融资占流通市值比
        """
        try:
            import akshare as ak
            from datetime import datetime, timedelta

            # 判断交易所
            is_sse = symbol.startswith("6") or symbol.startswith("5")

            # 尝试获取近期交易日数据（最多往前找10个自然日以覆盖5个交易日）
            records = []
            check_date = datetime.now()
            attempts = 0
            while len(records) < 5 and attempts < 12:
                date_str = check_date.strftime("%Y%m%d")
                try:
                    if is_sse:
                        df = ak.stock_margin_detail_sse(date=date_str)
                        code_col = "标的证券代码"
                        balance_col = "融资余额"
                        buy_col = "融资买入额"
                        short_col = "融券余量"
                    else:
                        df = ak.stock_margin_detail_szse(date=date_str)
                        code_col = "证券代码"
                        balance_col = "融资余额"
                        buy_col = "融资买入额"
                        short_col = "融券余量"

                    if df is not None and not df.empty:
                        row = df[df[code_col].astype(str).str.strip() == symbol]
                        if not row.empty:
                            r = row.iloc[0]
                            records.append({
                                "date": date_str,
                                "margin_balance": float(r.get(balance_col, 0) or 0),
                                "margin_buy": float(r.get(buy_col, 0) or 0),
                                "short_volume": float(r.get(short_col, 0) or 0),
                            })
                except Exception:
                    pass  # 非交易日或接口无数据，跳过

                check_date -= timedelta(days=1)
                attempts += 1

            if not records:
                return {
                    "symbol": symbol,
                    "error": "未找到融资融券数据，该股票可能不在两融标的范围内"
                }

            latest = records[0]
            margin_balance = latest["margin_balance"]

            # 计算融资占流通市值比
            margin_ratio = None
            risk_level = "未知"
            try:
                from ...market_data.fundamental_data import get_circulating_market_cap
                circ_market_cap = get_circulating_market_cap(symbol)
                if circ_market_cap and circ_market_cap > 0:
                    margin_ratio = round(margin_balance / circ_market_cap * 100, 2)
                    if margin_ratio > 8:
                        risk_level = "高杠杆风险（>8%）"
                    elif margin_ratio > 4:
                        risk_level = "中等"
                    else:
                        risk_level = "低"
            except Exception:
                pass

            # 近5日融资余额趋势
            balances = [r["margin_balance"] for r in records]
            if len(balances) >= 2:
                consecutive_up = all(balances[i] > balances[i + 1] for i in range(min(3, len(balances) - 1)))
                consecutive_down = all(balances[i] < balances[i + 1] for i in range(min(3, len(balances) - 1)))
                if consecutive_up:
                    trend_desc = "连续上升（看多信号）"
                elif consecutive_down:
                    trend_desc = "连续下降（去杠杆信号）"
                else:
                    trend_desc = "震荡"
            else:
                trend_desc = "数据不足"

            result = {
                "symbol": symbol,
                "exchange": "SSE" if is_sse else "SZSE",
                "latest": latest,
                "trend": {
                    "days": len(records),
                    "balances": [{"date": r["date"], "margin_balance": r["margin_balance"]} for r in records],
                    "description": trend_desc,
                },
                "margin_ratio": margin_ratio,
                "risk_level": risk_level,
            }

            logger.debug(f"股票 {symbol} 融资融券数据获取成功：余额={margin_balance:.0f}, 占比={margin_ratio}%")
            return result

        except Exception as e:
            logger.error(f"获取融资融券数据失败：{e}")
            return {"error": str(e), "symbol": symbol}
