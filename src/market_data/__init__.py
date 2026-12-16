"""
Market Data Module
基于 AKShare 封装的股市数据模块，支持多数据源容错

提供以下数据服务:
- 实时行情、K 线数据（支持东方财富、同花顺、新浪多数据源）
- 财务数据（三大报表、财务指标、财务比率、多年趋势）
- 行业分析（行业列表、行情、成分股、资金流向、排行榜）
- 估值分析（PE/PB 指标、历史分位点、DCF 估值、格雷厄姆数）
- 资金流向（主力资金、北向资金、龙虎榜）
- 缓存管理（支持 TTL、持久化、自动清理）
"""

import akshare as ak
import pandas as pd
from pathlib import Path
from typing import Literal, Optional, List, Dict, Any
from datetime import datetime, timedelta

# 本地 kline 缓存目录（由 src/market_data/kline_updater.py 维护）
_LOCAL_KLINE_DIR = Path(__file__).resolve().parents[2] / "data" / "market_data" / "kline"
# 交易日历（由 kline_updater 维护）
_TRADE_CAL_PATH = Path(__file__).resolve().parents[2] / "data" / "market_data" / "trade_cal.parquet"
_TRADE_CAL_CACHE_TTL_SEC = 3600  # 交易日历内存缓存 1 小时，避免每次都读磁盘
_trade_cal_cache: Optional[tuple[float, list[str]]] = None  # (loaded_at, sorted_trade_dates)


def _load_trade_cal() -> list[str]:
    """加载交易日历（YYYYMMDD 字符串，升序）。带内存缓存。

    数据源：`data/market_data/trade_cal.parquet`（由 `kline_updater` 每次运行维护）。
    文件不存在 → 返回空列表，`_load_kline_from_local` 会保守 fallback 到 akshare，
    直到首次 `kline_updater` 运行后恢复本地优先。
    """
    global _trade_cal_cache
    now = datetime.now().timestamp()
    if _trade_cal_cache is not None and (now - _trade_cal_cache[0]) < _TRADE_CAL_CACHE_TTL_SEC:
        return _trade_cal_cache[1]
    cal: list[str] = []
    if _TRADE_CAL_PATH.exists():
        try:
            df = pd.read_parquet(_TRADE_CAL_PATH, columns=["trade_date"])
            cal = sorted(df["trade_date"].astype(str).tolist())
        except Exception:
            cal = []
    _trade_cal_cache = (now, cal)
    return cal


def _latest_trading_day_le(today: str, cal: list[str]) -> Optional[str]:
    """返回 ≤ today 的最新交易日。cal 为空 → None。"""
    if not cal:
        return None
    for d in reversed(cal):
        if d <= today:
            return d
    return None


# kline_updater 当日跑完的 cutoff 小时（配 config.yaml scheduler.market_data_update.hour=19，
# kline 阶段约 3 小时完成）。此刻之前，本地期望只覆盖到"上一个交易日"。
_LOCAL_SYNC_CUTOFF_HOUR = 22


def _expected_local_latest(today: str, cal: list[str], now: Optional[datetime] = None) -> Optional[str]:
    """本地 kline 应当覆盖到的最新交易日。

    - today 非交易日（周末/节假日）→ 最近一个交易日
    - today 是交易日 + 当前时间 ≥ 22:00 → today（kline_updater 应已跑完）
    - today 是交易日 + 当前时间 < 22:00 → today 之前的最近交易日
      (盘中 10:45 / 盘后 15:00 / updater 进行中 的 scan，期望本地覆盖到昨天即可)
    """
    if not cal:
        return None
    now = now or datetime.now()
    if today in cal and now.hour < _LOCAL_SYNC_CUTOFF_HOUR:
        # 盘中/updater 未完成：期望"today 之前"的最新交易日
        for d in reversed(cal):
            if d < today:
                return d
        return None
    return _latest_trading_day_le(today, cal)


def _load_kline_from_local(code: str, days: int) -> Optional[List[Dict[str, Any]]]:
    """
    从本地 parquet 读 kline 数据并转换为与 akshare 源相同的字典格式。

    返回 None 的情况：
    - 本地无文件
    - 本地数据不足（少于 days-2 行且不是因为新上市）
    - 本地最新日期 ≠ 最新交易日（通过交易日历判定，正确处理周末/长假）
    - 读文件异常

    成功时返回 List[Dict]，字段与 sina 源输出兼容：
    - date (YYYY-MM-DD)、open/close/high/low、volume（股）、amount
    - turnover_rate（%）、outstanding_share
    """
    p = _LOCAL_KLINE_DIR / f"{code}.parquet"
    if not p.exists():
        return None
    try:
        df = pd.read_parquet(p).sort_values("trade_date").reset_index(drop=True)
    except Exception:
        return None
    if df.empty:
        return None
    # 数据不足：允许 1-2 行缺口（新上市或停牌），差太多直接走 akshare
    if len(df) < max(5, days - 2):
        return None

    # 新鲜度：本地最新日期必须 >= 当前时间点应当覆盖的最新交易日
    # 关键：盘中/updater 跑完前（22:00 之前），期望本地只到"上一个交易日"即可
    # 否则 10:45 scan 时 today 本身被当成 latest_td，本地永远卡"过旧"→ 全部降级 akshare
    try:
        local_max = str(df["trade_date"].iloc[-1])
        today = datetime.now().strftime("%Y%m%d")
        cal = _load_trade_cal()
        latest_td = _expected_local_latest(today, cal)
        if latest_td is None:
            return None  # 没日历，保守 fallback
        if local_max < latest_td:
            return None  # 本地没拉到期望的最新交易日，updater 可能失败
    except Exception:
        return None

    df = df.tail(days)
    rows: List[Dict[str, Any]] = []
    for row in df.itertuples(index=False):
        trade_date = str(row.trade_date)
        date_str = f"{trade_date[:4]}-{trade_date[4:6]}-{trade_date[6:8]}"
        volume_shares = float(row.volume) * 100.0 if row.volume is not None else 0.0  # 手 → 股
        rows.append({
            "date": date_str,
            "open": float(row.open) if row.open is not None else 0.0,
            "high": float(row.high) if row.high is not None else 0.0,
            "low": float(row.low) if row.low is not None else 0.0,
            "close": float(row.close) if row.close is not None else 0.0,
            "volume": volume_shares,
            "amount": float(row.amount) if row.amount is not None else 0.0,
            "turnover_rate": float(row.turnover_pct) if row.turnover_pct is not None else 0.0,
            "outstanding_share": float(row.outstanding_share) if row.outstanding_share is not None else 0.0,
        })
    return rows

# 导入新增的数据服务
from .financial_data import FinancialDataService
from .industry_data import IndustryDataService
from .valuation_data import ValuationDataService
from .capital_flow import CapitalFlowService
from .longhu_data import LonghuDataService
from .fundamental_data import FundamentalDataService
from .kline_data import KlineSourceManager, KlineDataSource

from .cache import (
    global_cache,
    get_cache_stats,
    clear_cache,
    cleanup_expired_cache,
    CacheManager,
)

from .models import (
    Quote,
    StockInfo,
    KlineData,
    KlineBar,
    SectorInfo,
    IndexInfo,
)


class MarketData:
    """统一数据访问入口"""
    
    def __init__(self, enable_cache: bool = True):
        """初始化市场数据服务"""
        self.enable_cache = enable_cache
        self.cache_manager = CacheManager(global_cache) if enable_cache else None
        self.kline_source_manager = KlineSourceManager()
        self.fundamental_service = FundamentalDataService()
    
    def stock(self, code: str) -> 'Stock':
        """获取股票对象"""
        return Stock(code, self)
    
    def get_price(self, code: str, use_cache: bool = True) -> float:
        """快速获取当前价格"""
        def _fetch_price():
            quote_list = self.fundamental_service.get_stock_quote(symbol=code)
            if not quote_list:
                raise ValueError(f"未找到股票 {code} 的数据")
            
            quote = quote_list[0]
            if '最新价' in quote:
                return float(quote['最新价'])
            elif '收盘价' in quote:
                return float(quote['收盘价'])
            
            raise ValueError(f"无法从数据中提取价格")
        
        if not self.cache_manager or not use_cache:
            return _fetch_price()
        
        cache_key = f"price:{code}"
        return self.cache_manager.get_or_set(
            cache_key,
            _fetch_price,
            ttl=60,
            use_cache=use_cache
        )
    
    def get_kline(self, code: str, period: str = "daily", days: int = 100, use_cache: bool = True) -> List[Dict[str, Any]]:
        """
        获取 K 线数据（多数据源容错）
        
        缓存策略:
        - 包含当日数据：缓存 60 秒（避免数据过时）
        - 纯历史数据：根据周期缓存 5-10 分钟
        
        Args:
            code: 股票代码
            period: K 线周期
                - "daily": 日线
                - "1"/"1min": 1 分钟线
                - "5"/"5min": 5 分钟线
                - "15"/"15min": 15 分钟线
                - "30"/"30min": 30 分钟线
                - "60"/"60min": 60 分钟线
            days: 获取天数
            use_cache: 是否使用缓存
        
        Returns:
            K 线数据列表，按日期升序排列，每个元素是一个字典
        """
        from datetime import datetime, timedelta

        # 本地优先：仅对日线启用（分钟线/周线/月线仍走原逻辑）
        if period in ("daily", "day"):
            local = _load_kline_from_local(code, days)
            if local is not None:
                return local

        def _fetch_kline() -> List[Dict[str, Any]]:
            # 计算日期范围
            end_date = datetime.now().strftime('%Y%m%d')
            start_date = (datetime.now() - timedelta(days=days*2)).strftime('%Y%m%d')
            
            kline_list = self.kline_source_manager.get_kline(
                symbol=code,
                period=period,
                start_date=start_date,
                end_date=end_date
            )
            if not kline_list:
                raise ValueError(f"无法获取股票 {code} 的 K 线数据")
            
            # 返回最近 N 条数据
            return kline_list[-days:]
        
        if not self.cache_manager or not use_cache:
            return _fetch_kline()
        
        # 基础 TTL 映射
        ttl_map = {
            'minute': 30,
            '30min': 30,
            'hour': 60,
            'daily': 300,
            'day': 300,
            'weekly': 600,
            'week': 600,
            'monthly': 600,
            'month': 600,
        }
        base_ttl = ttl_map.get(period, 300)
        
        # 检查是否包含当日数据
        today = datetime.now().strftime('%Y%m%d')
        cache_key = f"kline:{code}:{period}:{days}"
        
        # 对于日线数据，检查最后一条数据的日期，决定 TTL
        # 先查内存缓存，命中则直接返回，避免重复拉取
        cached = self.cache_manager.get(cache_key)
        if cached is not None:
            return cached

        # 拉取一次数据，同时用于日期检查和缓存存储
        try:
            fetched = _fetch_kline()
        except Exception:
            return []

        if period in ['daily', 'day'] and fetched:
            last_date = fetched[-1].get('date', '')
            if last_date == today:
                base_ttl = 60

        self.cache_manager.set(cache_key, fetched, ttl=base_ttl)
        return fetched
    
    def get_kline_by_date(
        self, 
        code: str, 
        period: str = "daily", 
        start_date: Optional[str] = None, 
        end_date: Optional[str] = None,
        use_cache: bool = True
    ) -> List[Dict[str, Any]]:
        """
        按日期范围获取 K 线数据（优化版）
        
        说明:
        - 东方财富接口：支持日期范围，直接在服务器端过滤，效率高
        - 同花顺/新浪接口：下载全部数据后在本地过滤，效率较低
        - 建议：优先使用东方财富接口，或启用缓存
        
        缓存策略:
        - 历史数据（已收盘）：缓存 24 小时
        - 当日数据（交易中）：缓存 60 秒（避免数据过时）
        - 非交易日：缓存 24 小时
        
        Args:
            code: 股票代码
            period: K 线周期
                - "daily": 日线
                - "1"/"1min": 1 分钟线
                - "5"/"5min": 5 分钟线
                - "15"/"15min": 15 分钟线
                - "30"/"30min": 30 分钟线
                - "60"/"60min": 60 分钟线
            start_date: 开始日期（格式：YYYY-MM-DD 或 YYYYMMDD）
            end_date: 结束日期（格式：YYYY-MM-DD 或 YYYYMMDD）
            use_cache: 是否使用缓存（建议启用）
        
        Returns:
            K 线数据列表，每个元素是一个字典
        
        Examples:
            >>> md = MarketData()
            >>> # 获取单日数据
            >>> data = md.get_kline_by_date('600519', 'daily', '2026-04-27', '2026-04-27')
            >>> # 获取月份数据
            >>> data = md.get_kline_by_date('600519', 'daily', '2026-04-01', '2026-04-30')
        """
        from datetime import datetime, time
        
        def _fetch_kline_by_date() -> List[Dict[str, Any]]:
            # 格式化日期为 YYYYMMDD
            if start_date:
                start = start_date.replace('-', '')
            else:
                start = "19700101"
            
            if end_date:
                end = end_date.replace('-', '')
            else:
                end = "20500101"
            
            kline_list = self.kline_source_manager.get_kline(
                symbol=code,
                period=period,
                start_date=start,
                end_date=end
            )
            
            if not kline_list:
                raise ValueError(f"无法获取股票 {code} 在 {start_date} 至 {end_date} 的 K 线数据")
            
            return kline_list
        
        if not self.cache_manager or not use_cache:
            return _fetch_kline_by_date()
        
        # 缓存键
        cache_key = f"kline_date:{code}:{period}:{start_date}:{end_date}"
        
        # 动态计算缓存 TTL
        # 检查 end_date 是否为今天（或包含今天）
        today = datetime.now().strftime('%Y%m%d')
        end_date_normalized = end_date.replace('-', '') if end_date else '20500101'
        
        # 判断是否为当日数据
        is_today_data = (end_date_normalized == today)
        
        if is_today_data:
            # 当日数据：缓存 60 秒（交易时段数据会实时更新）
            ttl = 60
            print(f"⚠️ 检测到当日数据，缓存 {ttl} 秒（避免数据过时）")
        else:
            # 历史数据：缓存 24 小时
            ttl = 86400
        
        return self.cache_manager.get_or_set(
            cache_key,
            _fetch_kline_by_date,
            ttl=ttl,
            use_cache=use_cache
        )
    
    def get_stock_info(self, code: str, use_cache: bool = True) -> StockInfo:
        """获取股票基本信息"""
        def _fetch_info():
            info_list = self.fundamental_service.get_stock_info(symbol=code)
            if not info_list:
                raise ValueError(f"未找到股票 {code} 的基本信息")
            # StockInfo 需要从 DataFrame 创建，所以将 List[Dict] 转回 DataFrame
            df = pd.DataFrame(info_list)
            return StockInfo.from_dataframe(df)
        
        if not self.cache_manager or not use_cache:
            return _fetch_info()
        
        cache_key = f"info:{code}"
        return self.cache_manager.get_or_set(
            cache_key,
            _fetch_info,
            ttl=86400,
            use_cache=use_cache
        )
    
    def get_stock_quote(self, code: str, use_cache: bool = True) -> Quote:
        """获取股票实时行情"""
        def _fetch_quote():
            quote_list = self.fundamental_service.get_stock_quote(symbol=code)
            if not quote_list:
                raise ValueError(f"未找到股票 {code} 的行情数据")
            # 使用 from_dict 方法从字典创建 Quote
            return Quote.from_dict(quote_list[0])
        
        if not self.cache_manager or not use_cache:
            return _fetch_quote()
        
        cache_key = f"quote:{code}"
        return self.cache_manager.get_or_set(
            cache_key,
            _fetch_quote,
            ttl=60,
            use_cache=use_cache
        )
    
    def get_quotes(self, codes: list[str]) -> dict[str, Quote]:
        """批量获取行情"""
        result = {}
        for code in codes:
            try:
                quote_list = self.fundamental_service.get_stock_quote(symbol=code)
                if quote_list:
                    result[code] = Quote.from_dict(quote_list[0])
            except Exception as e:
                print(f"获取 {code} 行情失败：{e}")
        return result
    
    def get_market_overview(self) -> dict:
        """获取市场概览"""
        return {}
    
    def get_kline_source_status(self) -> dict:
        """获取 K 线数据源状态"""
        return self.kline_source_manager.get_source_status()


class Stock:
    """股票业务对象"""
    
    def __init__(self, code: str, market_data: Optional[MarketData] = None):
        """初始化股票对象"""
        self.code = code
        self.market_data = market_data or MarketData()
    
    def quote(self, use_cache: bool = True) -> Quote:
        """获取实时行情"""
        return self.market_data.get_stock_quote(self.code, use_cache=use_cache)
    
    def kline(self, period: str = "daily", days: int = 100, use_cache: bool = True) -> List[Dict[str, Any]]:
        """获取 K 线数据"""
        return self.market_data.get_kline(self.code, period, days, use_cache=use_cache)
    
    def kline_by_date(
        self, 
        period: str = "daily", 
        start_date: Optional[str] = None, 
        end_date: Optional[str] = None,
        use_cache: bool = True
    ) -> List[Dict[str, Any]]:
        """
        按日期范围获取 K 线数据
        
        Args:
            period: K 线周期
                - "daily": 日线
                - "1"/"1min": 1 分钟线
                - "5"/"5min": 5 分钟线
                - "15"/"15min": 15 分钟线
                - "30"/"30min": 30 分钟线
                - "60"/"60min": 60 分钟线
            start_date: 开始日期（格式：YYYY-MM-DD 或 YYYYMMDD）
            end_date: 结束日期（格式：YYYY-MM-DD 或 YYYYMMDD）
            use_cache: 是否使用缓存
        
        Returns:
            K 线数据列表，每个元素是一个字典
        
        Examples:
            >>> stock = Stock('600519')
            >>> data = stock.kline_by_date('daily', '2026-04-01', '2026-04-30')
        """
        return self.market_data.get_kline_by_date(
            self.code, 
            period, 
            start_date, 
            end_date, 
            use_cache
        )
    
    def info(self, use_cache: bool = True) -> StockInfo:
        """获取基本信息"""
        return self.market_data.get_stock_info(self.code, use_cache=use_cache)
    
    def refresh_quote(self) -> Quote:
        """强制刷新行情（跳过缓存）"""
        return self.quote(use_cache=False)
    
    def refresh_kline(self, period: str = "daily") -> List[Dict[str, Any]]:
        """强制刷新 K 线（跳过缓存）"""
        return self.kline(period, use_cache=False)
    
    def is_limit_up(self) -> bool:
        """是否涨停"""
        quote = self.quote()
        limit = 0.2 if self._is_chi_next_or_star() else 0.1
        return quote.change_percent >= limit * 100
    
    def is_limit_down(self) -> bool:
        """是否跌停"""
        quote = self.quote()
        return quote.change_percent <= -10
    
    def _is_chi_next_or_star(self) -> bool:
        """是否创业板或科创板"""
        return self.code.startswith(('300', '301', '688'))
    
    def __repr__(self):
        return f"Stock({self.code})"


# ============== 新增数据服务便捷函数 ==============

def get_financial_service() -> FinancialDataService:
    """获取财务数据服务实例"""
    return FinancialDataService()


def get_industry_service() -> IndustryDataService:
    """获取行业数据服务实例"""
    return IndustryDataService()


def get_valuation_service() -> ValuationDataService:
    """获取估值数据服务实例"""
    return ValuationDataService()


def get_capital_flow_service() -> CapitalFlowService:
    """获取资金流向服务实例"""
    return CapitalFlowService()

# 便捷函数：获取财务指标
def get_financial_indicators(symbol: str) -> List[Dict[str, Any]]:
    """获取财务指标"""
    service = FinancialDataService()
    return service.get_financial_indicators(symbol)


# 便捷函数：获取行业信息
def get_industry_info(industry_name: str) -> Dict[str, List[Dict[str, Any]]]:
    """
    获取行业综合信息
    
    Args:
        industry_name: 行业名称
    
    Returns:
        行业信息字典
    """
    service = IndustryDataService()
    quote = service.get_industry_quote(industry_name)
    
    return {
        "quote": quote,
    }


# 便捷函数：获取估值指标
def get_valuation(symbol: str) -> Dict[str, Any]:
    """获取股票估值指标"""
    service = ValuationDataService()
    return service.get_stock_valuation(symbol)

# 便捷函数：获取龙虎榜（按日期取全市场榜单）
def get_dragon_tiger_list(date: Optional[str] = None) -> List[Dict[str, Any]]:
    """获取指定日期的龙虎榜数据（全市场）。参数为日期 YYYYMMDD，默认今日。"""
    service = LonghuDataService()
    return service.get_daily_board(date=date)


def get_longhu_service() -> LonghuDataService:
    """获取龙虎榜数据服务实例"""
    return LonghuDataService()


# ============== 市场概览服务 ==============

from .market_overview import (
    MarketOverviewService,
    get_market_overview_service,
)


# 便捷函数：获取市场概览
def get_market_overview() -> Dict[str, Any]:
    """
    获取市场概览数据
    
    Returns:
        市场概览字典，包含：
        - market_sentiment: 市场情绪
        - exchange_rate: 汇率
        - global_indices: 全球股指
        - commodities: 大宗商品
    """
    service = get_market_overview_service()
    return service.get_market_overview()


# 便捷函数：获取市场情绪
def get_market_sentiment() -> Dict[str, Any]:
    """获取市场情绪指标"""
    service = get_market_overview_service()
    return service.get_market_sentiment()


# 便捷函数：获取全球股指
def get_global_indices() -> pd.DataFrame:
    """获取全球主要股指行情"""
    service = get_market_overview_service()
    return service.get_global_indices()  # type: ignore


# 便捷函数：获取大宗商品价格
def get_commodity_prices() -> List[Dict[str, Any]]:
    """获取大宗商品价格"""
    service = get_market_overview_service()
    return service.get_commodity_prices()


# 便捷函数：获取汇率
def get_exchange_rate() -> Dict[str, float]:
    """获取人民币汇率"""
    service = get_market_overview_service()
    return service.get_exchange_rate()
