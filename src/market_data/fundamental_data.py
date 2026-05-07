"""
Fundamental Data Service
基本面数据服务 - 提供上市公司基本面数据
基于 AKShare 封装
"""

import akshare as ak
import pandas as pd
from typing import Dict, Any, Optional

from ..monitor.logger import get_market_data_logger

logger = get_market_data_logger()


class FundamentalDataService:
    """基本面数据服务"""
    
    def __init__(self):
        """初始化基本面数据服务"""
        pass
    
    def get_main_stock_holder(self, symbol: str) -> pd.DataFrame:
        """
        获取股票主要股东信息
        
        Args:
            symbol: 股票代码（如 "600519"）
        
        Returns:
            主要股东 DataFrame（按截至日期降序排序，最新数据在第一行）
            
        数据字段示例:
            - 编号
            - 股东名称
            - 持股数量
            - 持股比例
            - 股本性质
            - 截至日期
            - 公告日期
            - 股东说明
            - 股东总数
            - 平均持股数
        """
        try:
            df = ak.stock_main_stock_holder(stock=symbol)
            
            if df is None or df.empty:
                logger.warning(f"股票 {symbol} 主要股东数据为空")
                return pd.DataFrame()
            
            # 按截至日期降序排序，最新数据在第一行
            df['截至日期'] = pd.to_datetime(df['截至日期'])
            
            logger.info(f"获取股票 {symbol} 主要股东信息成功，共 {len(df)} 条记录")
            return df
            
        except Exception as e:
            logger.error(f"获取股票 {symbol} 主要股东信息失败：{e}")
            return pd.DataFrame()
