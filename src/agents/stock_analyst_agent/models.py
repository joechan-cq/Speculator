"""
Models
数据模型 - 定义 Agent 使用的数据结构
"""

from typing import Any, Dict, List, Optional
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class AnalysisRequest:
    """分析请求"""
    
    symbol: str
    """股票代码"""
    
    analysis_type: str = "basic"
    """分析类型：basic/kline/full"""
    
    days: int = 60
    """K 线天数（用于 K 线分析）"""
    
    params: Dict[str, Any] = field(default_factory=dict)
    """额外参数"""
    
    created_at: datetime = field(default_factory=datetime.now)
    """创建时间"""
    
    def __post_init__(self):
        """后处理"""
        if not self.symbol:
            raise ValueError("股票代码不能为空")
        
        # 支持 "ai" 类型，它会被转换为 "full" 分析
        if self.analysis_type == "ai":
            self.analysis_type = "full"
        
        if self.analysis_type not in ["basic", "kline", "full"]:
            raise ValueError(f"未知的分析类型：{self.analysis_type}")


@dataclass
class AnalysisResult:
    """分析结果"""
    
    symbol: str
    """股票代码"""
    
    analysis_type: str
    """分析类型"""
    
    data: Dict[str, Any]
    """原始数据"""
    
    report: str
    """分析报告文本"""
    
    errors: Optional[List[str]] = None
    """错误列表"""
    
    created_at: datetime = field(default_factory=datetime.now)
    """创建时间"""
    
    def has_error(self) -> bool:
        """是否有错误"""
        return bool(self.errors)
    
    def get_error_message(self) -> str:
        """获取错误消息"""
        if not self.errors:
            return ""
        return "; ".join(self.errors)
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "symbol": self.symbol,
            "analysis_type": self.analysis_type,
            "data": self.data,
            "report": self.report,
            "errors": self.errors,
            "created_at": self.created_at.isoformat()
        }
    
    def get_data(self, key: str, default: Any = None) -> Any:
        """获取数据字段"""
        return self.data.get(key, default)


@dataclass
class StockInfo:
    """股票信息（简化版）"""
    
    symbol: str
    """股票代码"""
    
    name: str
    """股票名称"""
    
    current_price: float
    """当前价格"""
    
    change_percent: float
    """涨跌幅"""
    
    industry: str = ""
    """所属行业"""
    
    pe_ratio: float = 0.0
    """市盈率"""
    
    pb_ratio: float = 0.0
    """市净率"""
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "symbol": self.symbol,
            "name": self.name,
            "current_price": self.current_price,
            "change_percent": self.change_percent,
            "industry": self.industry,
            "pe_ratio": self.pe_ratio,
            "pb_ratio": self.pb_ratio
        }


@dataclass
class KlineAnalysis:
    """K 线分析结果"""
    
    symbol: str
    """股票代码"""
    
    period: str
    """周期"""
    
    days: int
    """天数"""
    
    price_change_percent: float
    """区间涨跌幅"""
    
    high_price: float
    """最高价"""
    
    low_price: float
    """最低价"""
    
    avg_volume: float
    """平均成交量"""
    
    trend: str
    """趋势"""
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "symbol": self.symbol,
            "period": self.period,
            "days": self.days,
            "price_change_percent": self.price_change_percent,
            "high_price": self.high_price,
            "low_price": self.low_price,
            "avg_volume": self.avg_volume,
            "trend": self.trend
        }
