"""
Kline Data Service
K 线数据服务 - 提供多数据源的 K 线数据获取与容错管理
基于 AKShare 封装
"""

import akshare as ak
import pandas as pd
from typing import Literal, Optional, List, Dict, Any
from datetime import datetime, timedelta

from ..monitor.logger import get_market_data_logger

logger = get_market_data_logger()

_SOURCE_COOLDOWN = 120  # 秒：某源失败后冷却时间

DataSourceType = Literal["em", "sina", "eastmoney"]


class KlineDataSource:
    """K 线数据源"""
    
    def __init__(self, name: str, fetch_func, priority: int = 0):
        self.name = name
        self.fetch_func = fetch_func
        self.priority = priority  # 优先级，数字越小优先级越高
        self.last_success_time: Optional[datetime] = None
        self.last_error_time: Optional[datetime] = None
        self.error_count: int = 0
    
    def fetch(self, symbol: str, period: str, start_date: str, end_date: str) -> pd.DataFrame:
        """获取 K 线数据"""
        try:
            df = self.fetch_func(symbol, period, start_date, end_date)
            if df is not None and not df.empty:
                self.last_success_time = datetime.now()
                self.error_count = 0
                return df
            return pd.DataFrame()
        except Exception as e:
            self.last_error_time = datetime.now()
            self.error_count += 1
            # debug 级别，避免与 KlineSourceManager 的 warning 双打；外部直接调用时可按需打开
            logger.debug(
                f"[kline] source={self.name} fetch 抛出 symbol={symbol} period={period} "
                f"err_count={self.error_count} | {type(e).__name__}: {e}"
            )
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
                name="sina",
                fetch_func=self._fetch_sina_kline,
                priority=2
            ),
        ]
    
    @staticmethod
    def _format_symbol_for_sina(symbol: str) -> str:
        """
        为新浪接口格式化股票代码（添加市场前缀）
        
        Args:
            symbol: 股票代码（纯数字）
            
        Returns:
            带市场前缀的股票代码（小写）
        """
        if symbol.startswith(('6', '9')):
            return f"sh{symbol}"
        else:
            return f"sz{symbol}"
    
    @staticmethod
    def _is_minute_period(period: str) -> bool:
        """
        判断是否为分时周期
        
        Args:
            period: 周期参数
            
        Returns:
            True 表示分时周期，False 表示日频周期
        """
        minute_periods = ["1", "5", "15", "30", "60", 
                         "1min", "5min", "15min", "30min", "60min"]
        return period.lower() in minute_periods
    
    @staticmethod
    def _normalize_minute_period(period: str) -> str:
        """
        标准化分时周期参数
        
        Args:
            period: 周期参数（如 "5min", "5"）
            
        Returns:
            标准化的周期参数（如 "5"）
        """
        period = period.lower()
        if period.endswith("min"):
            return period[:-3]  # 去掉 "min" 后缀
        return period
    
    def _fetch_em_daily(self, symbol: str, start_date: str, end_date: str) -> pd.DataFrame:
        """
        东方财富日线数据
        
        Args:
            symbol: 股票代码（纯数字）
            start_date: 开始日期（格式：YYYYMMDD）
            end_date: 结束日期（格式：YYYYMMDD）
            
        Returns:
            DataFrame 格式的 K 线数据
        """
        df = ak.stock_zh_a_hist(
            symbol=symbol,
            period="daily",
            adjust="qfq",  # 前复权
            start_date=start_date,
            end_date=end_date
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
            "换手率": "turnover_rate"
        })
        
        df["date"] = pd.to_datetime(df["date"])
        df = df.set_index("date")
        
        return df
    
    def _fetch_em_minute(self, symbol: str, period: str, start_date: str, end_date: str) -> pd.DataFrame:
        """
        东方财富分时 K 线数据（1/5/15/30/60 分钟）
        
        Args:
            symbol: 股票代码（纯数字）
            period: 分钟周期（1/5/15/30/60）
            start_date: 开始日期（格式：YYYYMMDD）
            end_date: 结束日期（格式：YYYYMMDD）
            
        Returns:
            DataFrame 格式的 K 线数据
        """
        period = self._normalize_minute_period(period)
        
        # 东方财富分钟线接口需要完整的日期时间格式：YYYY-MM-DD HH:MM:SS
        start_dt = f"{start_date[:4]}-{start_date[4:6]}-{start_date[6:]} 09:30:00"
        end_dt = f"{end_date[:4]}-{end_date[4:6]}-{end_date[6:]} 15:00:00"
        
        df = ak.stock_zh_a_hist_min_em(
            symbol=symbol,
            period=period,
            start_date=start_dt,
            end_date=end_dt
        )
        
        if df.empty:
            return pd.DataFrame()
        
        # 统一列名
        df = df.rename(columns={
            "时间": "date",
            "开盘": "open",
            "收盘": "close",
            "最高": "high",
            "最低": "low",
            "成交量": "volume",
            "成交额": "amount",
        })
        
        df["date"] = pd.to_datetime(df["date"])
        df = df.set_index("date")
        
        return df
    
    def _fetch_sina_daily(self, symbol: str, start_date: str, end_date: str) -> pd.DataFrame:
        """
        新浪日线数据
        
        Args:
            symbol: 股票代码（纯数字）
            start_date: 开始日期（格式：YYYYMMDD）
            end_date: 结束日期（格式：YYYYMMDD）
            
        Returns:
            DataFrame 格式的 K 线数据
        """
        symbol_with_market = self._format_symbol_for_sina(symbol)
        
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
        
        # 根据日期范围过滤
        start = pd.to_datetime(start_date)
        end = pd.to_datetime(end_date)
        df = df.loc[(df.index >= start) & (df.index <= end)]
        
        return df
    
    def _fetch_sina_minute(self, symbol: str, period: str, start_date: str, end_date: str) -> pd.DataFrame:
        """
        新浪分时 K 线数据（1/5/15/30/60 分钟）
        
        Args:
            symbol: 股票代码（纯数字）
            period: 分钟周期（1/5/15/30/60）
            start_date: 开始日期（格式：YYYYMMDD）
            end_date: 结束日期（格式：YYYYMMDD）
            
        Returns:
            DataFrame 格式的 K 线数据
        """
        symbol_with_market = self._format_symbol_for_sina(symbol)
        period = self._normalize_minute_period(period)
        
        df = ak.stock_zh_a_minute(
            symbol=symbol_with_market,
            period=period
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
        
        # 根据日期范围过滤
        start = pd.to_datetime(start_date)
        end = pd.to_datetime(end_date)
        df = df.loc[(df.index >= start) & (df.index <= end)]
        
        return df
    
    def _fetch_em_kline(self, symbol: str, period: str, start_date: str, end_date: str) -> pd.DataFrame:
        """
        东方财富 K 线数据（统一入口）
        
        Args:
            symbol: 股票代码（纯数字）
            period: K 线周期
            start_date: 开始日期（格式：YYYYMMDD）
            end_date: 结束日期（格式：YYYYMMDD）
            
        Returns:
            DataFrame 格式的 K 线数据
        """
        if self._is_minute_period(period):
            return self._fetch_em_minute(symbol, period, start_date, end_date)
        else:
            return self._fetch_em_daily(symbol, start_date, end_date)
    
    def _fetch_sina_kline(self, symbol: str, period: str, start_date: str, end_date: str) -> pd.DataFrame:
        """
        新浪 K 线数据（统一入口）
        
        Args:
            symbol: 股票代码（纯数字）
            period: K 线周期
            start_date: 开始日期（格式：YYYYMMDD）
            end_date: 结束日期（格式：YYYYMMDD）
            
        Returns:
            DataFrame 格式的 K 线数据
        """
        if self._is_minute_period(period):
            return self._fetch_sina_minute(symbol, period, start_date, end_date)
        else:
            return self._fetch_sina_daily(symbol, start_date, end_date)
    
    def get_kline(self, symbol: str, period: str, start_date: str, end_date: str) -> List[Dict[str, Any]]:
        """
        获取 K 线数据（带容错机制）
        
        Args:
            symbol: 股票代码
            period: K 线周期 - "daily" 或 "1"/"5"/"15"/"30"/"60"
            start_date: 开始日期（格式：YYYYMMDD）
            end_date: 结束日期（格式：YYYYMMDD）
            
        Returns:
            K 线数据列表，每条数据为字典格式
        """
        # 按优先级排序
        sorted_sources = sorted(self.sources, key=lambda s: s.priority)
        
        now = datetime.now()
        errors = []
        for source in sorted_sources:
            # 冷却期内跳过：上次失败 < 120s 前，且失败比成功更晚
            last_err = source.last_error_time
            in_cooldown = False
            if last_err is not None:
                in_cooldown = (
                    (now - last_err) < timedelta(seconds=_SOURCE_COOLDOWN)
                    and (source.last_success_time is None or last_err > source.last_success_time)
                )
            if in_cooldown:
                elapsed = int((now - source.last_error_time).total_seconds()) if source.last_error_time else 0
                logger.info(f"[kline] 数据源 {source.name} 冷却中（上次失败 {elapsed}s 前），跳过 symbol={symbol}")
                errors.append(f"{source.name}: 冷却中")
                continue

            try:
                kline_type = "分时" if self._is_minute_period(period) else "日频"
                logger.debug(f"[kline] 使用数据源 {source.name} 获取 {symbol} {period} {kline_type}")
                _t0 = datetime.now()
                df = source.fetch(symbol, period, start_date, end_date)
                _elapsed = (datetime.now() - _t0).total_seconds()
                if not df.empty:
                    logger.info(f"[kline] {source.name} OK symbol={symbol} period={period} rows={len(df)} 耗时:{_elapsed:.2f}s")
                    df_reset = df.reset_index()
                    for col in df_reset.select_dtypes(include='datetime64').columns:
                        df_reset[col] = df_reset[col].dt.strftime('%Y-%m-%d')
                    return df_reset.to_dict(orient='records')
            except Exception as e:
                errors.append(f"{source.name}: {type(e).__name__}: {e}")
                logger.warning(
                    f"[kline] 数据源 {source.name} 失败，尝试下一个 symbol={symbol} period={period} "
                    f"err_count={source.error_count} | {type(e).__name__}: {e}"
                )
                continue

        # 所有数据源都失败
        error_msg = f"所有数据源都失败：{'; '.join(errors)}"
        logger.error(f"[kline] {error_msg} symbol={symbol} period={period} range={start_date}~{end_date}")
        return []
    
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
