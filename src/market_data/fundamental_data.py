"""
Fundamental Data Service
基本面数据服务 - 提供上市公司基本面数据
基于 AKShare 封装
"""

import akshare as ak
import pandas as pd
from typing import Dict, Any, List

from ..monitor.logger import get_market_data_logger

logger = get_market_data_logger()


class FundamentalDataService:
    """基本面数据服务"""
    
    def __init__(self):
        """初始化基本面数据服务"""
        pass
    
    def get_main_stock_holder(self, symbol: str) -> List[Dict[str, Any]]:
        """
        获取股票主要股东信息
        
        Args:
            symbol: 股票代码（如 "600519"）
        
        Returns:
            主要股东列表，每个元素是一个字典
            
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
                return []
            
            # 将日期列转换为字符串
            date_columns = [col for col in df.columns if '日期' in col or 'date' in col.lower()]
            for col in date_columns:
                df[col] = df[col].astype(str)
            
            # 转换为字典列表
            result = df.to_dict(orient='records')
            
            # 过滤掉值为 nan 的属性
            import math
            filtered_result = []
            for record in result:
                filtered_record = {
                    key: value for key, value in record.items() 
                    if not (isinstance(value, float) and math.isnan(value))
                }
                filtered_result.append(filtered_record)
            
            logger.info(f"获取股票 {symbol} 主要股东信息成功，共 {len(filtered_result)} 条记录")
            return filtered_result
            
        except Exception as e:
            logger.error(f"获取股票 {symbol} 主要股东信息失败：{e}")
            return []
