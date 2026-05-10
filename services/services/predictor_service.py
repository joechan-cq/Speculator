"""
预测服务（API 适配层）
调用 predictor 模块实现 K 线预测功能
"""
from typing import Dict, Any, List
import pandas as pd
from datetime import datetime

# 调用下层模块
from src.market_data import MarketData
from src.predictor import KlinePredictor


class PredictorService:
    """预测服务（API 适配层）"""
    
    def __init__(self):
        self.market_data = MarketData(enable_cache=False)
        self.model_path = "/Users/joechan/.cache/huggingface/hub/models--NeoQuasar--Kronos-small/snapshots/901c26c1332695a2a8f243eb2f37243a37bea320"
        self._predictor = None
    
    def _get_predictor(self) -> KlinePredictor:
        """获取预测器实例"""
        if self._predictor is None:
            self._predictor = KlinePredictor(model_name=self.model_path)
        return self._predictor
    
    def predict_stock(
        self,
        stock_code: str,
        pred_len: int = 30,
        lookback_days: int = 365,
        temperature: float = 1.0,
        top_p: float = 0.9,
        period: str = "daily",
        sort_order: str = "desc"
    ) -> Dict[str, Any]:
        """
        预测股票 K 线（调用下层模块）
        
        Args:
            stock_code: 股票代码
            pred_len: 预测长度
            lookback_days: 历史数据天数
            temperature: 采样温度
            top_p: Top P 参数
            period: K 线周期
            sort_order: 数据排序（asc=正序，desc=倒序）
            
        Returns:
            预测结果
        """
        # 1. 调用 market_data 模块获取历史 K 线数据（返回 List[Dict]）
        kline_data = self.market_data.get_kline(
            code=stock_code,
            period=period,
            days=lookback_days
        )
        
        if not kline_data:
            raise ValueError(f"无法获取股票 {stock_code} 的 K 线数据")
        
        # 转换为 DataFrame（Kronos 需要）
        df = pd.DataFrame(kline_data)
        df['date'] = pd.to_datetime(df['date'])
        df = df.set_index('date')
        
        # 2. 调用 predictor 模块执行预测
        prediction_df = self._execute_prediction(
            df, 
            pred_len, 
            temperature,
            top_p
        )
        
        # 3. 准备响应数据（根据排序参数）
        historical_data = self._prepare_historical_data(df, sort_order)
        prediction_data = self._prepare_prediction_data(prediction_df, sort_order)
        
        return {
            'stock_code': stock_code,
            'predict_time': datetime.now().isoformat(),
            'model_name': 'Kronos-small',
            'lookback': len(df),
            'pred_len': pred_len,
            'historical_data': historical_data,
            'prediction_data': prediction_data,
            'latest_prediction': prediction_df.iloc[-1].to_dict() if not prediction_df.empty else None
        }
    
    def _execute_prediction(
        self,
        historical_df: pd.DataFrame,
        pred_len: int,
        temperature: float = 1.0,
        top_p: float = 0.9
    ) -> pd.DataFrame:
        """调用 predictor 模块执行预测"""
        predictor = self._get_predictor()
        
        result = predictor.predict(
            df=historical_df,
            pred_len=pred_len,
            temperature=temperature,
            top_p=top_p,
            sample_count=1
        )
        
        pred_df = result.df.copy()
        pred_df['is_prediction'] = True
        
        return pred_df
    
    def _prepare_historical_data(self, df: pd.DataFrame, sort_order: str = "desc") -> List[Dict[str, Any]]:
        """准备历史数据（转换为前端格式）"""
        result = []
        for index, row in df.iterrows():
            date_val = pd.Timestamp(index)  # type: ignore[arg-type]
            result.append({
                'date': date_val.strftime('%Y-%m-%d'),
                'open': round(float(row['open']), 2),
                'high': round(float(row['high']), 2),
                'low': round(float(row['low']), 2),
                'close': round(float(row['close']), 2),
                'volume': int(float(row.get('volume', 0) or 0)),
                'is_prediction': False
            })
        # 根据排序参数返回
        if sort_order == "asc":
            return result  # 正序（最旧在前）
        return list(reversed(result))  # 倒序（最新在前）
    
    def _prepare_prediction_data(self, df: pd.DataFrame, sort_order: str = "desc") -> List[Dict[str, Any]]:
        """准备预测数据（转换为前端格式）"""
        result = []
        for index, row in df.iterrows():
            date_val = pd.Timestamp(index)  # type: ignore[arg-type]
            result.append({
                'date': date_val.strftime('%Y-%m-%d'),
                'open': round(float(row['open']), 2),
                'high': round(float(row['high']), 2),
                'low': round(float(row['low']), 2),
                'close': round(float(row['close']), 2),
                'volume': int(float(row.get('volume', 0) or 0)),
                'is_prediction': True
            })
        # 根据排序参数返回
        if sort_order == "asc":
            return result  # 正序（最旧在前）
        return list(reversed(result))  # 倒序（最新在前）
