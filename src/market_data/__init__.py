"""
Market Data Module
基于 AKShare 封装的股市数据模块
"""

import akshare as ak
import pandas as pd
from typing import Literal

DataSourceType = Literal["ths", "em", "sina"]

class DataSourceManager:
    """数据源管理器"""
    
    def __init__(self, default_source: DataSourceType = "ths"):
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
    """获取实时行情数据"""
    try:
        df = ak.stock_board_industry_name_ths()
        if df.empty:
            return pd.DataFrame()
        
        result = ak.stock_board_industry_info_ths(symbol=symbol)
        return result
    except Exception as e:
        print(f"获取实时行情失败：{e}")
        return pd.DataFrame()

def get_hist_data(symbol: str, interval: str = "day") -> 'pd.DataFrame':
    """获取历史 K 线数据"""
    try:
        df = ak.stock_board_industry_index_ths(
            symbol=symbol,
            start_date='20200101',
            end_date='20501231'
        )
        return df
    except Exception as e:
        print(f"获取历史数据失败：{e}")
        return pd.DataFrame()

def get_basic_info(symbol: str) -> 'pd.DataFrame':
    """获取股票基本信息"""
    try:
        df = ak.stock_board_industry_info_ths(symbol=symbol)
        return df
    except Exception as e:
        print(f"获取基本信息失败：{e}")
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
    
    def stock(self, code: str) -> 'Stock':
        """获取股票对象"""
        return Stock(code, self)
    
    def get_price(self, code: str, use_cache: bool = True) -> float:
        """快速获取当前价格"""
        def _fetch_price():
            df = get_realtime_data(symbol=code)
            if df.empty:
                raise ValueError(f"未找到板块 {code} 的数据")
            
            if '最新价' in df.columns:
                return float(df['最新价'].iloc[0])
            elif '收盘价' in df.columns:
                return float(df['收盘价'].iloc[0])
            elif '值' in df.columns and '项目' in df.columns:
                latest_price_row = df[df['项目'] == '最新价']
                if not latest_price_row.empty:
                    return float(latest_price_row['值'].iloc[0])
                
                close_price_row = df[df['项目'] == '今开']
                if not close_price_row.empty:
                    return float(close_price_row['值'].iloc[0])
            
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
    
    def get_kline(self, code: str, period: str = "day", days: int = 100, use_cache: bool = True) -> 'pd.DataFrame':
        """获取 K 线数据"""
        def _fetch_kline():
            df = get_hist_data(symbol=code, interval=period)
            return df.tail(days)
        
        if not self.cache_manager or not use_cache:
            return _fetch_kline()
        
        ttl_map = {
            'minute': 30,
            '30min': 30,
            'hour': 60,
            'day': 300,
            'week': 600,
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
                raise ValueError(f"未找到板块 {code} 的基本信息")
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
                raise ValueError(f"未找到板块 {code} 的行情数据")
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


class Stock:
    """股票业务对象"""
    
    def __init__(self, code: str, market_data: MarketData = None):
        """初始化股票对象"""
        self.code = code
        self.market_data = market_data or MarketData()
    
    def quote(self, use_cache: bool = True) -> Quote:
        """获取实时行情"""
        return self.market_data.get_stock_quote(self.code, use_cache=use_cache)
    
    def kline(self, period: str = "day", days: int = 100, use_cache: bool = True) -> 'pd.DataFrame':
        """获取 K 线数据"""
        return self.market_data.get_kline(self.code, period, days, use_cache=use_cache)
    
    def info(self, use_cache: bool = True) -> StockInfo:
        """获取基本信息"""
        return self.market_data.get_stock_info(self.code, use_cache=use_cache)
    
    def refresh_quote(self) -> Quote:
        """强制刷新行情（跳过缓存）"""
        return self.quote(use_cache=False)
    
    def refresh_kline(self, period: str = "day") -> 'pd.DataFrame':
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
