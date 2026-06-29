"""
预测结果数据模型
"""
from dataclasses import dataclass, field
from typing import Optional
import pandas as pd
from datetime import datetime


@dataclass
class PredictionResult:
    """预测结果"""
    
    # 预测数据
    df: pd.DataFrame
    
    # 元数据
    stock_code: str
    stock_name: str
    predict_time: datetime = field(default_factory=datetime.now)
    model_name: str = "Kronos-small"
    
    # 预测参数
    lookback: int = 0  # 历史数据长度
    pred_len: int = 0  # 预测长度
    confidence: Optional[float] = None  # 置信度（后续实现）
    
    @property
    def start_time(self) -> Optional[datetime]:
        """预测起始时间"""
        if self.df.empty:
            return None
        return self.df.index[0].to_pydatetime()  # type: ignore[no-any-return]
    
    @property
    def end_time(self) -> Optional[datetime]:
        """预测结束时间"""
        if self.df.empty:
            return None
        return self.df.index[-1].to_pydatetime()  # type: ignore[no-any-return]
    
    def get_latest_prediction(self) -> Optional[dict]:
        """获取最新一期的预测结果"""
        if self.df.empty:
            return None
        return self.df.iloc[-1].to_dict()
    
    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            'stock_code': self.stock_code,
            'stock_name': self.stock_name,
            'predict_time': self.predict_time.isoformat(),
            'model_name': self.model_name,
            'lookback': self.lookback,
            'pred_len': self.pred_len,
            'confidence': self.confidence,
            'latest_prediction': self.get_latest_prediction()
        }
