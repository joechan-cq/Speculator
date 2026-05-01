"""
Market Overview Service
市场概览服务 - 提供市场情绪、涨跌统计等数据
基于 AKShare 封装
"""

import akshare as ak
import pandas as pd
from typing import Dict, Any, Optional, List
from datetime import datetime

from ..monitor.logger import get_market_data_logger

logger = get_market_data_logger()


class MarketOverviewService:
    """市场概览服务"""
    
    def __init__(self):
        """初始化市场概览服务"""
        pass
    
    def get_market_sentiment(self) -> Dict[str, Any]:
        """
        获取市场情绪指标
        
        Returns:
            市场情绪字典
            
        数据字段:
            - rise_count: 上涨家数
            - fall_count: 下跌家数
            - limit_up: 涨停家数
            - limit_down: 跌停家数
            - northbound_flow: 北向资金净流入（亿）
        """
        try:
            result = {}
            
            # 1. 获取涨跌家数
            try:
                sentiment_df = ak.stock_market_activity_legu()
                if not sentiment_df.empty:
                    for _, row in sentiment_df.iterrows():
                        if '上涨' in str(row.get('item', '')):
                            result['rise_count'] = int(row.get('value', 0))
                        elif '下跌' in str(row.get('item', '')):
                            result['fall_count'] = int(row.get('value', 0))
                        elif '涨停' in str(row.get('item', '')):
                            result['limit_up'] = int(row.get('value', 0))
                        elif '跌停' in str(row.get('item', '')):
                            result['limit_down'] = int(row.get('value', 0))
            except Exception as e:
                logger.warning(f"获取涨跌家数失败：{e}")
            
            # 2. 获取北向资金（使用 stock_hsgt_hist_em）
            try:
                northbound_df = ak.stock_hsgt_hist_em()
                if not northbound_df.empty:
                    latest = northbound_df.iloc[0]
                    flow = latest.get('当日资金流入', 0)
                    result['northbound_flow'] = float(flow) if flow else 0
            except Exception as e:
                logger.warning(f"获取北向资金失败：{e}")
                result['northbound_flow'] = 0
            
            # 3. 计算市场情绪评价
            rise_count = result.get('rise_count', 0)
            fall_count = result.get('fall_count', 0)
            total = rise_count + fall_count
            
            if total > 0:
                rise_ratio = rise_count / total
                if rise_ratio > 0.7:
                    result['sentiment'] = '偏暖'
                elif rise_ratio > 0.4:
                    result['sentiment'] = '中性'
                else:
                    result['sentiment'] = '偏冷'
            else:
                result['sentiment'] = '未知'
            
            logger.info(f"获取市场情绪成功：{result.get('sentiment', '未知')}")
            return result
            
        except Exception as e:
            logger.error(f"获取市场情绪失败：{e}")
            return {}
    
    def get_global_indices(self) -> pd.DataFrame:
        """
        获取全球主要股指行情
        
        Returns:
            全球股指 DataFrame
        """
        try:
            result = pd.DataFrame()
            
            # 尝试获取外盘数据
            try:
                df = ak.futures_global_commodity_ranking()
                if df is not None and not df.empty:
                    result = df
            except Exception as e:
                logger.warning(f"获取全球股指失败：{e}")
            
            return result
            
        except Exception as e:
            logger.error(f"获取全球股指失败：{e}")
            return pd.DataFrame()
    
    def get_commodity_prices(self) -> Dict[str, Any]:
        """
        获取大宗商品价格
        
        Returns:
            大宗商品价格字典
        """
        try:
            result = {}
            
            try:
                df = ak.futures_global_commodity_ranking()
                if df is not None and not df.empty:
                    result['commodity_data'] = df.to_dict('records')
            except Exception as e:
                logger.warning(f"获取大宗商品价格失败：{e}")
            
            return result
            
        except Exception as e:
            logger.error(f"获取大宗商品价格失败：{e}")
            return {}
    
    def get_exchange_rate(self) -> Dict[str, float]:
        """
        获取人民币汇率
        
        Returns:
            汇率字典
            
        数据字段:
            - usd_cny: 美元/人民币
        """
        try:
            df = ak.currency_boc_sina(symbol="美元")
            
            if df is None or df.empty:
                return {"usd_cny": 0}
            
            latest_rate = float(df.iloc[-1].get('中间价', 0))
            
            return {"usd_cny": latest_rate}
            
        except Exception as e:
            logger.error(f"获取汇率失败：{e}")
            return {"usd_cny": 0}
    
    def get_market_overview(self) -> Dict[str, Any]:
        """
        获取完整市场概览
        
        Returns:
            市场概览字典
        """
        try:
            result = {}
            
            # 市场情绪
            sentiment = self.get_market_sentiment()
            result['market_sentiment'] = sentiment
            
            # 汇率
            exchange_rate = self.get_exchange_rate()
            result['exchange_rate'] = exchange_rate
            
            # 全球市场
            global_indices = self.get_global_indices()
            if not global_indices.empty:
                result['global_indices'] = global_indices.to_dict('records')
            
            # 大宗商品
            commodities = self.get_commodity_prices()
            result['commodities'] = commodities
            
            logger.info("获取完整市场概览成功")
            return result
            
        except Exception as e:
            logger.error(f"获取市场概览失败：{e}")
            return {}


_market_overview_service = None


def get_market_overview_service() -> MarketOverviewService:
    """获取市场概览服务单例"""
    global _market_overview_service
    if _market_overview_service is None:
        _market_overview_service = MarketOverviewService()
    return _market_overview_service
