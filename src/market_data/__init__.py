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
from typing import Literal, Optional, List, Dict, Any
from datetime import datetime

# 导入新增的数据服务
from .financial_data import FinancialDataService
from .industry_data import IndustryDataService
from .valuation_data import ValuationDataService
from .capital_flow import CapitalFlowService

DataSourceType = Literal["ths", "em", "sina", "eastmoney"]


class KlineDataSource:
    """K 线数据源"""
    
    def __init__(self, name: str, fetch_func, priority: int = 0):
        self.name = name
        self.fetch_func = fetch_func
        self.priority = priority  # 优先级，数字越小优先级越高
        self.last_success_time: Optional[datetime] = None
        self.last_error_time: Optional[datetime] = None
        self.error_count: int = 0
    
    def fetch(self, symbol: str, period: str = "daily", **kwargs) -> pd.DataFrame:
        """获取 K 线数据"""
        try:
            df = self.fetch_func(symbol, period, **kwargs)
            if df is not None and not df.empty:
                self.last_success_time = datetime.now()
                self.error_count = 0
                return df
            return pd.DataFrame()
        except Exception as e:
            self.last_error_time = datetime.now()
            self.error_count += 1
            print(f"⚠️ 数据源 {self.name} 获取失败：{e}")
            raise


class KlineSourceManager:
    """K 线数据源管理器"""
    
    def __init__(self):
        self.sources: List[KlineDataSource] = []
        self._init_sources()
    
    def _init_sources(self):
        """初始化数据源"""
        self.sources = [
            KlineDataSource(
                name="em",
                fetch_func=self._fetch_em_kline,
                priority=1
            ),
            KlineDataSource(
                name="ths",
                fetch_func=self._fetch_ths_kline,
                priority=2
            ),
            KlineDataSource(
                name="sina",
                fetch_func=self._fetch_sina_kline,
                priority=3
            ),
        ]
    
    def _fetch_em_kline(self, symbol: str, period: str = "daily", **kwargs) -> pd.DataFrame:
        """东方财富 K 线数据"""
        period_map = {
            "daily": "daily",
            "weekly": "weekly",
            "monthly": "monthly",
            "day": "daily",
            "week": "weekly",
            "month": "monthly",
            "1min": "1",
            "5min": "5",
            "15min": "15",
            "30min": "30",
            "60min": "60",
        }
        kline_type = period_map.get(period, "daily")
        
        df = ak.stock_zh_a_hist(
            symbol=symbol,
            period=kline_type,
            adjust="qfq"  # 前复权
        )
        
        if df.empty:
            return pd.DataFrame()
        
        # 统一列名
        df = df.rename(columns={
            "日期": "date",
            "开盘": "open",
            "收盘": "close",
            "最高": "high",
            "最低": "low",
            "成交量": "volume",
            "成交额": "amount",
            "振幅": "amplitude",
            "涨跌幅": "pct_change",
            "涨跌额": "change",
            "换手率": "turnover"
        })
        
        df["date"] = pd.to_datetime(df["date"])
        df = df.set_index("date")
        
        return df
    
    def _fetch_ths_kline(self, symbol: str, period: str = "daily", **kwargs) -> pd.DataFrame:
        """同花顺 K 线数据（使用新浪接口）"""
        # 新浪接口需要市场标识：沪市 .sh，深市 .sz
        if symbol.startswith(('6', '9')):
            symbol_with_market = f"sh{symbol}"
        else:
            symbol_with_market = f"sz{symbol}"
        
        df = ak.stock_zh_a_daily(
            symbol=symbol_with_market,
            adjust="qfq"
        )
        
        if df.empty:
            return pd.DataFrame()
        
        # 统一列名
        df = df.rename(columns={
            "date": "date",
            "open": "open",
            "close": "close",
            "high": "high",
            "low": "low",
            "volume": "volume",
        })
        
        df["date"] = pd.to_datetime(df["date"])
        df = df.set_index("date")
        
        return df
    
    def _fetch_sina_kline(self, symbol: str, period: str = "daily", **kwargs) -> pd.DataFrame:
        """新浪 K 线数据"""
        # 新浪接口需要市场标识：沪市 .sh，深市 .sz
        if symbol.startswith(('6', '9')):
            symbol_with_market = f"sh{symbol}"
        else:
            symbol_with_market = f"sz{symbol}"
        
        df = ak.stock_zh_a_daily(
            symbol=symbol_with_market,
            adjust="qfq"
        )
        
        if df.empty:
            return pd.DataFrame()
        
        # 统一列名
        df = df.rename(columns={
            "date": "date",
            "open": "open",
            "close": "close",
            "high": "high",
            "low": "low",
            "volume": "volume",
        })
        
        df["date"] = pd.to_datetime(df["date"])
        df = df.set_index("date")
        
        return df
    
    def get_kline(self, symbol: str, period: str = "daily", **kwargs) -> pd.DataFrame:
        """
        获取 K 线数据（带容错机制）
        
        按优先级尝试各个数据源，直到成功为止
        """
        # 按优先级排序
        sorted_sources = sorted(self.sources, key=lambda s: s.priority)
        
        errors = []
        for source in sorted_sources:
            try:
                print(f"📊 使用数据源 {source.name} 获取 {symbol} 的 {period} K 线数据...")
                df = source.fetch(symbol, period, **kwargs)
                if not df.empty:
                    print(f"✅ 数据源 {source.name} 获取成功，共 {len(df)} 条数据")
                    return df
            except Exception as e:
                errors.append(f"{source.name}: {str(e)}")
                print(f"⚠️ 数据源 {source.name} 失败，尝试下一个...")
                continue
        
        # 所有数据源都失败
        error_msg = f"所有数据源都失败：{'; '.join(errors)}"
        print(f"❌ {error_msg}")
        return pd.DataFrame()
    
    def get_source_status(self) -> Dict[str, Any]:
        """获取数据源状态"""
        return {
            source.name: {
                "priority": source.priority,
                "last_success": source.last_success_time.isoformat() if source.last_success_time else None,
                "last_error": source.last_error_time.isoformat() if source.last_error_time else None,
                "error_count": source.error_count
            }
            for source in self.sources
        }


class DataSourceManager:
    """数据源管理器（用于实时行情）"""
    
    def __init__(self, default_source: DataSourceType = "em"):
        self.current_source = default_source
        self.available_sources = ["ths", "em", "sina"]
    
    def set_source(self, source: DataSourceType):
        """切换数据源"""
        if source not in self.available_sources:
            raise ValueError(f"不支持的数据源：{source}")
        self.current_source = source
    
    def get_realtime_data(self, symbol: str) -> 'pd.DataFrame':
        """获取实时行情数据"""
        if self.current_source == "ths":
            return self._get_ths_data(symbol)
        elif self.current_source == "em":
            return self._get_em_data(symbol)
        elif self.current_source == "sina":
            return self._get_sina_data(symbol)
    
    def _get_ths_data(self, symbol: str) -> 'pd.DataFrame':
        """同花顺数据"""
        try:
            df = ak.stock_board_industry_name_ths()
            if df.empty:
                return pd.DataFrame()
            
            stock_info = ak.stock_board_industry_info_ths(symbol=symbol)
            return stock_info
        except Exception as e:
            print(f"同花顺获取失败：{e}")
            return pd.DataFrame()
    
    def _get_em_data(self, symbol: str) -> 'pd.DataFrame':
        """东方财富数据"""
        try:
            df = ak.stock_zh_a_spot_em()
            if df.empty:
                return pd.DataFrame()
            
            result = df[df['代码'] == symbol]
            return result
        except Exception as e:
            print(f"东方财富获取失败：{e}")
            return pd.DataFrame()
    
    def _get_sina_data(self, symbol: str) -> 'pd.DataFrame':
        """新浪财经数据"""
        try:
            df = ak.stock_zh_a_spot()
            if df.empty:
                return pd.DataFrame()
            
            result = df[df['代码'] == symbol]
            return result
        except Exception as e:
            print(f"新浪财经获取失败：{e}")
            return pd.DataFrame()


def get_realtime_data(symbol: str) -> 'pd.DataFrame':
    """
    获取实时行情数据（多数据源容错）
    
    优先使用东方财富，失败时切换到新浪财经
    """
    # 尝试东方财富
    try:
        df = ak.stock_zh_a_spot_em()
        if not df.empty:
            result = df[df['代码'] == symbol]
            if not result.empty:
                return result
    except Exception as e:
        print(f"东方财富获取失败，切换到新浪：{e}")
    
    # 尝试新浪财经
    try:
        df = ak.stock_zh_a_spot()
        if df.empty:
            return pd.DataFrame()
        
        # 新浪接口代码格式为 sh600519 或 sz000858
        if symbol.startswith(('6', '9')):
            symbol_with_market = f"sh{symbol}"
        else:
            symbol_with_market = f"sz{symbol}"
        
        result = df[df['代码'] == symbol_with_market]
        return result
    except Exception as e:
        print(f"新浪财经获取失败：{e}")
        return pd.DataFrame()


def get_basic_info(symbol: str) -> 'pd.DataFrame':
    """
    获取股票基本信息（多数据源容错）
    
    优先使用东方财富，失败时切换到巨潮资讯
    """
    # 尝试东方财富
    try:
        df = ak.stock_individual_info_em(symbol=symbol)
        if not df.empty:
            return df
    except Exception as e:
        print(f"东方财富获取失败，切换到巨潮资讯：{e}")
    
    # 尝试巨潮资讯
    try:
        df = ak.stock_profile_cninfo(symbol=symbol)
        return df
    except Exception as e:
        print(f"巨潮资讯获取失败：{e}")
        return pd.DataFrame()


def get_news_data(symbol: str = "", news_type: str = "market") -> 'pd.DataFrame':
    """获取新闻数据"""
    try:
        df = ak.stock_news_em(symbol=symbol) if symbol else ak.news_cctv()
        return df
    except Exception as e:
        print(f"获取新闻失败：{e}")
        return pd.DataFrame()


def get_financial_metrics(symbol: str, report_type: str = "report") -> 'pd.DataFrame':
    """获取财务指标"""
    try:
        df = ak.financial_analysis_report(symbol=symbol)
        return df
    except Exception as e:
        print(f"获取财务指标失败：{e}")
        return pd.DataFrame()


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
    
    def stock(self, code: str) -> 'Stock':
        """获取股票对象"""
        return Stock(code, self)
    
    def get_price(self, code: str, use_cache: bool = True) -> float:
        """快速获取当前价格"""
        def _fetch_price():
            df = get_realtime_data(symbol=code)
            if df.empty:
                raise ValueError(f"未找到股票 {code} 的数据")
            
            if '最新价' in df.columns:
                return float(df['最新价'].iloc[0])
            elif '收盘价' in df.columns:
                return float(df['收盘价'].iloc[0])
            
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
    
    def get_kline(self, code: str, period: str = "daily", days: int = 100, use_cache: bool = True) -> 'pd.DataFrame':
        """获取 K 线数据（多数据源容错）"""
        def _fetch_kline():
            df = self.kline_source_manager.get_kline(
                symbol=code,
                period=period
            )
            if df.empty:
                raise ValueError(f"无法获取股票 {code} 的 K 线数据")
            return df.tail(days)
        
        if not self.cache_manager or not use_cache:
            return _fetch_kline()
        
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
        ttl = ttl_map.get(period, 300)
        
        cache_key = f"kline:{code}:{period}:{days}"
        return self.cache_manager.get_or_set(
            cache_key,
            _fetch_kline,
            ttl=ttl,
            use_cache=use_cache
        )
    
    def get_stock_info(self, code: str, use_cache: bool = True) -> StockInfo:
        """获取股票基本信息"""
        def _fetch_info():
            df = get_basic_info(symbol=code)
            if df.empty:
                raise ValueError(f"未找到股票 {code} 的基本信息")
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
            df = get_realtime_data(symbol=code)
            if df.empty:
                raise ValueError(f"未找到股票 {code} 的行情数据")
            return Quote.from_dataframe(df)
        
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
                df = get_realtime_data(symbol=code)
                if not df.empty:
                    result[code] = Quote.from_dataframe(df)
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
    
    def __init__(self, code: str, market_data: MarketData = None):
        """初始化股票对象"""
        self.code = code
        self.market_data = market_data or MarketData()
    
    def quote(self, use_cache: bool = True) -> Quote:
        """获取实时行情"""
        return self.market_data.get_stock_quote(self.code, use_cache=use_cache)
    
    def kline(self, period: str = "daily", days: int = 100, use_cache: bool = True) -> 'pd.DataFrame':
        """获取 K 线数据"""
        return self.market_data.get_kline(self.code, period, days, use_cache=use_cache)
    
    def info(self, use_cache: bool = True) -> StockInfo:
        """获取基本信息"""
        return self.market_data.get_stock_info(self.code, use_cache=use_cache)
    
    def refresh_quote(self) -> Quote:
        """强制刷新行情（跳过缓存）"""
        return self.quote(use_cache=False)
    
    def refresh_kline(self, period: str = "daily") -> 'pd.DataFrame':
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


# 便捷函数：获取三大财务报表
def get_financial_statements(symbol: str, report_type: str = "report") -> Dict[str, pd.DataFrame]:
    """
    获取三大财务报表
    
    Args:
        symbol: 股票代码
        report_type: 报表类型
    
    Returns:
        三大报表字典
    """
    service = FinancialDataService()
    return service.get_all_financial_statements(symbol, report_type)


# 便捷函数：获取财务指标
def get_financial_indicators(symbol: str) -> pd.DataFrame:
    """获取财务指标"""
    service = FinancialDataService()
    return service.get_financial_indicators(symbol)


# 便捷函数：获取行业信息
def get_industry_info(industry_name: str) -> Dict[str, Any]:
    """
    获取行业综合信息
    
    Args:
        industry_name: 行业名称
    
    Returns:
        行业信息字典
    """
    service = IndustryDataService()
    quote = service.get_industry_quote(industry_name)
    constituents = service.get_industry_constituents(industry_name)
    pe_data = service.get_industry_pe(industry_name)
    
    return {
        "quote": quote,
        "constituents": constituents,
        "pe": pe_data
    }


# 便捷函数：获取估值指标
def get_valuation(symbol: str) -> Dict[str, Any]:
    """获取股票估值指标"""
    service = ValuationDataService()
    return service.get_stock_valuation(symbol)


# 便捷函数：计算 DCF
def calculate_dcf(
    symbol: str,
    free_cash_flow: float,
    growth_rate: float = 0.15,
    discount_rate: float = 0.10,
    terminal_growth: float = 0.03
) -> Dict[str, Any]:
    """计算 DCF 估值"""
    service = ValuationDataService()
    return service.calculate_dcf(
        symbol,
        free_cash_flow,
        growth_rate,
        discount_rate,
        terminal_growth
    )


# 便捷函数：获取资金流向
def get_capital_flow(symbol: str) -> Dict[str, Any]:
    """获取股票资金流向"""
    service = CapitalFlowService()
    return service.analyze_capital_flow(symbol)


# 便捷函数：获取北向资金持股
def get_northbound_holdings(symbol: str) -> pd.DataFrame:
    """获取北向资金持股数据"""
    service = CapitalFlowService()
    return service.get_northbound_flow(symbol)


# 便捷函数：获取龙虎榜
def get_dragon_tiger_list(symbol: str) -> pd.DataFrame:
    """获取龙虎榜数据"""
    service = CapitalFlowService()
    return service.get_dragon_tiger_list(symbol)
