"""
Kline Predictor Tool
K 线预测工具 - 基于 Kronos 模型预测股票未来走势

基于 src.predictor 模块封装
"""

from typing import Any, Dict
import pandas as pd

from ..base_tool import BaseTool
from ...predictor import KlinePredictor
from ...market_data import MarketData
from ...monitor.logger import get_agent_logger

logger = get_agent_logger()


class KlinePredictorTool(BaseTool):
    """
    K 线预测工具
    
    提供以下功能：
    - 预测股票未来 K 线走势
    - 支持多周期预测（日线/周线/月线）
    - 支持自定义预测参数（温度、top_p）
    - 返回预测数据和关键指标
    """
    
    name = "kline_predictor"
    description = "基于 Kronos 模型预测股票未来 K 线走势，支持日线、周线、月线等多周期预测"
    
    # 工具方法列表：(工具名, 功能描述, 实现方法名, 参数说明, 返回说明)
    tools = [
        (
            "predict",
            "预测股票未来 K 线走势（日K级别，仅使用已收盘的完整日线）",
            "predict",
            {
                "symbol": {"type": "string", "description": "股票代码（如 '600519'）"},
                "pred_len": {"type": "integer", "description": "预测交易日数量，默认 7", "default": 7},
                "period": {"type": "string", "enum": ["daily", "weekly", "monthly"], "description": "K 线周期", "default": "daily"},
                "temperature": {"type": "number", "description": "采样温度（0.1-2.0，越高越随机）", "default": 1.0},
                "top_p": {"type": "number", "description": "Top P 参数（0.1-1.0）", "default": 0.9},
            },
            {
                "historical_latest": "最后一个已收盘交易日的收盘价（预测基准价）",
                "total_change": "pred_len 个交易日后的预测累计涨跌幅（%），相对 historical_latest。用于判断中期趋势和止损，例如 total_change=-9% 表示预测未来7日累计跌9%",
                "day1_date": "第1预测日的日期（YYYY-MM-DD），明确表明预测的是哪天",
                "day1_change": "第1预测日（day1_date当天）相对 historical_latest 的涨跌幅（%），适合短期止损判断",
                "trend": "基于 total_change 的趋势判断：unreliable(|幅度|>20%，极端预测不可靠，降低权重) / strong_bullish(>+5%) / bullish(+2~5%) / neutral(-2~+2%) / bearish(-5~-2%) / strong_bearish(<-5%)",
                "trend_desc": "趋势中文：强烈看涨 / 看涨 / 震荡 / 看跌 / 强烈看跌",
                "predictions": "逐日预测 OHLC 数据列表"
            }
        ),
        (
            "quick_predict",
            "快速预测（默认7个交易日，日K，仅使用已收盘数据）",
            "quick_predict",
            {
                "symbol": {"type": "string", "description": "股票代码"},
                "pred_len": {"type": "integer", "description": "预测交易日数量，默认 7", "default": 7},
            },
            {
                "historical_latest": "最后已收盘交易日收盘价",
                "total_change": "7日累计预测涨跌幅（%）。负值表示预测下跌，止损判断用此字段，例如 -9% 表示7日内预测跌9%",
                "day1_date": "第1预测日日期（YYYY-MM-DD）",
                "day1_change": "第1预测日（day1_date）相对当前收盘价的涨跌幅（%），适合短期止损判断",
                "trend": "趋势：unreliable(极端预测，降低权重) / strong_bullish / bullish / neutral / bearish / strong_bearish",
                "trend_desc": "趋势中文描述",
                "predictions": "逐日预测数据列表"
            }
        ),
    ]
    
    def __init__(self, model_name: str = "NeoQuasar/Kronos-small"):
        """
        初始化 K 线预测工具
        
        Args:
            model_name: Kronos 模型名称
        """
        self.model_name = model_name
        self.market_data = MarketData(enable_cache=True)
        self._predictor = None
        self._predictor_initialized = False
        super().__init__()
    
    def _get_predictor(self):
        """
        懒加载获取预测器实例
        
        Returns:
            KlinePredictor 实例或 None
        """
        if not self._predictor_initialized:
            try:
                self._predictor = KlinePredictor(model_name=self.model_name)
                logger.debug(f"KlinePredictor 懒加载完成，模型：{self.model_name}")
            except ImportError as e:
                logger.warning(f"Kronos 模型未安装，预测功能将不可用：{e}")
                self._predictor = None
            except Exception as e:
                logger.error(f"KlinePredictor 加载失败：{e}")
                self._predictor = None
            finally:
                self._predictor_initialized = True
        return self._predictor
    
    def _initialize(self):
        """初始化工具（不加载模型，改为懒加载）"""
        logger.debug(f"KlinePredictorTool 初始化完成（模型懒加载），模型：{self.model_name}")
    

    def predict(
        self,
        symbol: str,
        pred_len: int = 7,
        period: str = "daily",
        temperature: float = 1.0,
        top_p: float = 0.9
    ) -> Dict[str, Any]:
        """
        预测股票未来 K 线
        
        Args:
            symbol: 股票代码
            pred_len: 预测长度（K 线数量）
            period: K 线周期（daily/weekly/monthly）
            temperature: 采样温度
            top_p: Top P 参数
            
        Returns:
            预测结果字典
        """
        try:
            # 类型转换（LLM 传递的参数都是字符串）
            pred_len = int(pred_len) if isinstance(pred_len, str) else pred_len
            temperature = float(temperature) if isinstance(temperature, str) else temperature
            top_p = float(top_p) if isinstance(top_p, str) else top_p
            
            predictor = self._get_predictor()
            if predictor is None:
                return {
                    "error": "Kronos 模型未安装，无法进行预测",
                    "symbol": symbol,
                    "suggestion": "请安装依赖：pip install torch transformers huggingface_hub"
                }
            
            # 根据周期自动设置历史数据天数
            lookback_map = {
                "daily": 60,
                "weekly": 180,
                "monthly": 365
            }
            lookback_days = lookback_map.get(period, 60)
            
            logger.debug(f"开始预测股票 {symbol}，周期：{period}，预测长度：{pred_len}，历史天数：{lookback_days}")
            
            # 1. 获取历史 K 线数据（返回 List[Dict]）
            kline_data = self.market_data.get_kline(
                code=symbol,
                period=period,
                days=lookback_days
            )
            
            if not kline_data:
                return {
                    "error": f"无法获取股票 {symbol} 的 K 线数据",
                    "symbol": symbol,
                    "period": period
                }

            # 日线模型只用已收盘的完整日线：若最后一条是今日且盘中（<15:00），剔除
            if period in ("daily", "day"):
                from datetime import datetime as _dt
                now = _dt.now()
                today_str = now.strftime("%Y-%m-%d")
                last_date = kline_data[-1].get("date", "")
                if str(last_date)[:10] == today_str and now.hour < 15:
                    kline_data = kline_data[:-1]
                    logger.debug(f"盘中调用，已剔除今日未收盘 K 线（{today_str}）")
            
            # 转换为 DataFrame（Kronos 需要）
            df = pd.DataFrame(kline_data)
            # 将 date 列设置为索引并转换为 DatetimeIndex
            df['date'] = pd.to_datetime(df['date'])
            df = df.set_index('date')
            
            # 2. 执行预测
            result = predictor.predict(
                df=df,
                pred_len=pred_len,
                temperature=temperature,
                top_p=top_p
            )
            
            # 3. 构建返回数据
            predictions = []
            for idx, row in result.df.iterrows():
                date_str = pd.Timestamp(idx).strftime("%Y-%m-%d")  # type: ignore[arg-type]
                predictions.append({
                    "date": date_str,
                    "open": round(float(row["open"]), 2),
                    "high": round(float(row["high"]), 2),
                    "low": round(float(row["low"]), 2),
                    "close": round(float(row["close"]), 2),
                    "volume": int(row["volume"]) if "volume" in row else 0
                })
            
            # 4. 计算关键指标
            latest_price = predictions[-1]["close"] if predictions else 0
            first_price = predictions[0]["close"] if predictions else 0
            price_change = ((latest_price - first_price) / first_price * 100) if first_price > 0 else 0
            
            # 获取历史最新价格用于对比
            historical_latest = float(df.iloc[-1]["close"]) if len(df) > 0 else 0
            total_change = ((latest_price - historical_latest) / historical_latest * 100) if historical_latest > 0 else 0
            # 次日（第1预测日）相对当前价格的涨跌幅
            day1_change = ((first_price - historical_latest) / historical_latest * 100) if historical_latest > 0 else 0
            day1_date = predictions[0]["date"] if predictions else ""
            
            # 趋势判断（极端预测优先标记为不可靠）
            if abs(total_change) > 20:
                trend = "unreliable"
                trend_desc = f"预测不可靠（幅度过大：{total_change:+.1f}%，请降低 Kronos 权重）"
            elif total_change > 5:
                trend = "strong_bullish"
                trend_desc = "强烈看涨"
            elif total_change > 2:
                trend = "bullish"
                trend_desc = "看涨"
            elif total_change > -2:
                trend = "neutral"
                trend_desc = "震荡"
            elif total_change > -5:
                trend = "bearish"
                trend_desc = "看跌"
            else:
                trend = "strong_bearish"
                trend_desc = "强烈看跌"
            
            return {
                "symbol": symbol,
                "period": period,
                "pred_len": pred_len,
                "lookback_days": lookback_days,
                "predictions": predictions,
                "latest_price": latest_price,
                "first_price": first_price,
                "historical_latest": round(float(historical_latest), 2),
                "price_change": round(price_change, 2),
                "total_change": round(total_change, 2),
                "day1_date": day1_date,
                "day1_change": round(day1_change, 2),
                "trend": trend,
                "trend_desc": trend_desc,
                "model_name": result.model_name
            }
            
        except Exception as e:
            logger.error(f"预测股票 {symbol} 失败：{e}")
            return {
                "error": str(e),
                "symbol": symbol,
                "period": period
            }
    
    def quick_predict(
        self,
        symbol: str,
        pred_len: int = 7
    ) -> Dict[str, Any]:
        """
        快速预测（使用默认参数）
        
        Args:
            symbol: 股票代码
            pred_len: 预测长度
            
        Returns:
            预测结果字典
        """
        return self.predict(
            symbol=symbol,
            pred_len=pred_len,
            period="daily",
            temperature=1.0,
            top_p=0.9
        )
