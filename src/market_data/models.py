"""
Market Data Models
数据模型定义
"""

from dataclasses import dataclass
from typing import List, Dict, Any
from datetime import datetime
import pandas as pd


@dataclass
class Quote:
    """实时行情数据模型"""
    code: str
    name: str
    current_price: float
    change_percent: float
    change_amount: float
    volume: float
    turnover: float
    high: float
    low: float
    open: float
    prev_close: float
    timestamp: datetime
    
    @classmethod
    def from_dataframe(cls, df: pd.DataFrame) -> 'Quote':
        """从 DataFrame 创建 Quote 对象"""
        if df.empty:
            raise ValueError("DataFrame 为空")
        
        # 如果是东方财富格式（键值对）
        if '项目' in df.columns and '值' in df.columns:
            data_dict = dict(zip(df['项目'], df['值']))
            
            change_percent_str = data_dict.get('板块涨幅', '0%').replace('%', '')
            try:
                change_percent = float(change_percent_str)
            except:
                change_percent = 0.0
            
            volume_str = data_dict.get('成交量 (万手)', '0')
            try:
                volume = float(volume_str) * 10000
            except:
                volume = 0.0
            
            turnover_str = data_dict.get('成交额 (亿)', '0')
            try:
                turnover = float(turnover_str) * 100000000
            except:
                turnover = 0.0
            
            open_price_str = data_dict.get('今开', '0')
            try:
                open_price = float(open_price_str)
            except:
                open_price = 0.0
            
            prev_close_str = data_dict.get('昨收', '0')
            try:
                prev_close = float(prev_close_str)
            except:
                prev_close = 0.0
            
            low_str = data_dict.get('最低', '0')
            try:
                low = float(low_str)
            except:
                low = 0.0
            
            high_str = data_dict.get('最高', '0')
            try:
                high = float(high_str)
            except:
                high = 0.0
            
            return cls(
                code=data_dict.get('板块代码', ''),
                name=data_dict.get('板块名称', ''),
                current_price=0.0,
                change_percent=change_percent,
                change_amount=0.0,
                volume=volume,
                turnover=turnover,
                high=high,
                low=low,
                open=open_price,
                prev_close=prev_close,
                timestamp=datetime.now()
            )
        
        # 如果是新浪财经格式（直接列）
        row = df.iloc[0]
        return cls(
            code=row.get('代码', ''),
            name=row.get('名称', ''),
            current_price=float(row.get('最新价', 0)),
            change_percent=float(row.get('涨跌幅', 0)),
            change_amount=float(row.get('涨跌额', 0)),
            volume=float(row.get('成交量', 0)),
            turnover=float(row.get('成交额', 0)),
            high=float(row.get('最高', 0)),
            low=float(row.get('最低', 0)),
            open=float(row.get('今开', 0)),
            prev_close=float(row.get('昨收', 0)),
            timestamp=datetime.now()
        )
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Quote':
        """从字典创建 Quote 对象"""
        return cls(
            code=data.get('代码', ''),
            name=data.get('名称', ''),
            current_price=float(data.get('最新价', 0)),
            change_percent=float(data.get('涨跌幅', 0)),
            change_amount=float(data.get('涨跌额', 0)),
            volume=float(data.get('成交量', 0)),
            turnover=float(data.get('成交额', 0)),
            high=float(data.get('最高', 0)),
            low=float(data.get('最低', 0)),
            open=float(data.get('今开', 0)),
            prev_close=float(data.get('昨收', 0)),
            timestamp=datetime.now()
        )
    
    def __str__(self) -> str:
        return f"{self.name}({self.code}): {self.current_price} ({self.change_percent}%)"


@dataclass
class StockInfo:
    """股票基本信息模型"""
    code: str
    name: str
    industry: str
    area: str
    market: str
    list_date: str
    total_shares: float
    circulating_shares: float
    pe_ratio: float
    pb_ratio: float
    
    @classmethod
    def from_dataframe(cls, df: pd.DataFrame) -> 'StockInfo':
        """从 DataFrame 创建 StockInfo 对象"""
        if df.empty:
            raise ValueError("DataFrame 为空")
        
        # 处理东方财富格式
        if '项目' in df.columns and '值' in df.columns:
            data_dict = dict(zip(df['项目'], df['值']))
            return cls(
                code=data_dict.get('股票代码', ''),
                name=data_dict.get('股票简称', ''),
                industry=data_dict.get('行业', ''),
                area=data_dict.get('地区', ''),
                market=data_dict.get('上市交易所', ''),
                list_date=data_dict.get('上市时间', ''),
                total_shares=float(data_dict.get('总股本', 0)),
                circulating_shares=float(data_dict.get('流通股本', 0)),
                pe_ratio=float(data_dict.get('市盈率-动态', 0)),
                pb_ratio=float(data_dict.get('市净率', 0))
            )
        
        # 处理巨潮资讯格式
        if '公司名称' in df.columns:
            row = df.iloc[0]
            return cls(
                code=row.get('A股代码', ''),
                name=row.get('公司名称', ''),
                industry=row.get('所属行业', ''),
                area='',
                market=row.get('所属市场', ''),
                list_date=str(row.get('上市日期', '')),
                total_shares=float(row.get('注册资金', 0)),
                circulating_shares=0,
                pe_ratio=0,
                pb_ratio=0
            )
        
        # 通用格式
        row = df.iloc[0]
        
        return cls(
            code=row.get('symbol', row.get('code', '')),
            name=row.get('name', ''),
            industry=row.get('industry', ''),
            area=row.get('area', ''),
            market=row.get('market', ''),
            list_date=str(row.get('list_date', '')),
            total_shares=float(row.get('total_shares', 0)),
            circulating_shares=float(row.get('circulating_shares', 0)),
            pe_ratio=float(row.get('pe_ratio', 0)),
            pb_ratio=float(row.get('pb_ratio', 0))
        )


@dataclass
class KlineBar:
    """K 线单根数据"""
    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float
    turnover: float  # 成交额
    turnover_rate: float = 0.0  # 换手率（%）


@dataclass
class KlineData:
    """K 线数据集合"""
    code: str
    period: str
    data: List[KlineBar]
    
    @classmethod
    def from_dataframe(cls, code: str, period: str, df: pd.DataFrame) -> 'KlineData':
        """从 DataFrame 创建 KlineData 对象"""
        bars = []
        
        for _, row in df.iterrows():
            timestamp = row.get('timestamp', row.get('datetime', row.get('date')))
            if isinstance(timestamp, str):
                timestamp = pd.to_datetime(timestamp)
            elif not isinstance(timestamp, datetime):
                timestamp = datetime.now()
            
            open_val = row.get('open', 0)
            high_val = row.get('high', 0)
            low_val = row.get('low', 0)
            close_val = row.get('close', 0)
            volume_val = row.get('volume', 0)
            turnover_val = row.get('amount', row.get('turnover', 0))
            turnover_rate_val = row.get('turnover_rate', 0)

            bar = KlineBar(
                timestamp=timestamp,
                open=float(open_val) if open_val is not None else 0.0,
                high=float(high_val) if high_val is not None else 0.0,
                low=float(low_val) if low_val is not None else 0.0,
                close=float(close_val) if close_val is not None else 0.0,
                volume=float(volume_val) if volume_val is not None else 0.0,
                turnover=float(turnover_val) if turnover_val is not None else 0.0,
                turnover_rate=float(turnover_rate_val) if turnover_rate_val is not None else 0.0,
            )
            bars.append(bar)
        
        return cls(code=code, period=period, data=bars)
    
    def to_dataframe(self) -> pd.DataFrame:
        """转换为 DataFrame"""
        if not self.data:
            return pd.DataFrame()
        
        data = []
        for bar in self.data:
            data.append({
                'timestamp': bar.timestamp,
                'open': bar.open,
                'high': bar.high,
                'low': bar.low,
                'close': bar.close,
                'volume': bar.volume,
                'turnover': bar.turnover,
                'turnover_rate': bar.turnover_rate,
            })
        
        return pd.DataFrame(data)


@dataclass
class SectorInfo:
    """板块信息模型"""
    name: str  # 板块名称
    code: str  # 板块代码
    change_percent: float  # 涨跌幅
    change_amount: float  # 涨跌额
    volume: float  # 成交量
    turnover: float  # 成交额
    stock_count: int  # 成分股数量
    rise_count: int  # 上涨家数
    fall_count: int  # 下跌家数
    
    @classmethod
    def from_dataframe(cls, df: pd.DataFrame) -> 'SectorInfo':
        """从 DataFrame 创建 SectorInfo 对象"""
        if df.empty:
            raise ValueError("DataFrame 为空")
        
        row = df.iloc[0]
        
        return cls(
            name=row.get('name', ''),
            code=row.get('symbol', row.get('code', '')),
            change_percent=float(row.get('change_percent', 0)),
            change_amount=float(row.get('change_amount', 0)),
            volume=float(row.get('volume', 0)),
            turnover=float(row.get('turnover', 0)),
            stock_count=int(row.get('stock_count', 0)),
            rise_count=int(row.get('rise_count', 0)),
            fall_count=int(row.get('fall_count', 0))
        )


@dataclass
class IndexInfo:
    """大盘指数信息模型"""
    code: str  # 指数代码
    name: str  # 指数名称
    current_point: float  # 当前点位
    change_percent: float  # 涨跌幅
    change_point: float  # 涨跌点
    volume: float  # 成交量
    turnover: float  # 成交额
    high: float  # 最高
    low: float  # 最低
    open: float  # 开盘
    prev_close: float  # 昨收
    
    @classmethod
    def from_dataframe(cls, df: pd.DataFrame) -> 'IndexInfo':
        """从 DataFrame 创建 IndexInfo 对象"""
        if df.empty:
            raise ValueError("DataFrame 为空")
        
        row = df.iloc[0]
        
        return cls(
            code=row.get('symbol', row.get('code', '')),
            name=row.get('name', ''),
            current_point=float(row.get('current_point', row.get('price', 0))),
            change_percent=float(row.get('change_percent', 0)),
            change_point=float(row.get('change_point', row.get('change', 0))),
            volume=float(row.get('volume', 0)),
            turnover=float(row.get('turnover', 0)),
            high=float(row.get('high', 0)),
            low=float(row.get('low', 0)),
            open=float(row.get('open', 0)),
            prev_close=float(row.get('prev_close', 0))
        )
