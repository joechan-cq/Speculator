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
    
    def get_stock_quote(self, symbol: str) -> List[Dict[str, Any]]:
        """
        获取股票实时行情（多数据源容错）
        
        Args:
            symbol: 股票代码
        
        Returns:
            行情数据列表，每个元素是一个字典
        
        数据源优先级:
        1. 东方财富（数据全，速度快）
        2. 新浪财经（备用数据源）
        """
        # 尝试东方财富
        try:
            df = ak.stock_zh_a_spot_em()
            if not df.empty:
                result = df[df['代码'] == symbol]
                if not result.empty:
                    # 转换为字典列表
                    return result.to_dict(orient='records')  # type: ignore
        except Exception as e:
            logger.warning(f"东方财富获取失败，切换到新浪：{e}")
        
        # 尝试新浪财经
        try:
            df = ak.stock_zh_a_spot()
            if df.empty:
                return []
            
            # 新浪接口代码格式为 sh600519 或 sz000858
            if symbol.startswith(('6', '9')):
                symbol_with_market = f"sh{symbol}"
            else:
                symbol_with_market = f"sz{symbol}"
            
            result = df[df['代码'] == symbol_with_market]
            return result.to_dict(orient='records')  # type: ignore
        except Exception as e:
            logger.error(f"新浪财经获取失败：{e}")
            return []
    
    def get_stock_info(self, symbol: str) -> List[Dict[str, Any]]:
        """
        获取股票基本信息（多数据源容错）
        
        Args:
            symbol: 股票代码
        
        Returns:
            基本信息列表，每个元素是一个字典
        
        数据源优先级:
        1. 东方财富（数据全）
        2. 巨潮资讯（备用数据源）
        """
        # 尝试东方财富
        try:
            df = ak.stock_individual_info_em(symbol=symbol)
            if not df.empty:
                # 转换为字典列表
                return df.to_dict(orient='records')
        except Exception as e:
            logger.warning(f"东方财富获取失败，切换到巨潮资讯：{e}")
        
        # 尝试巨潮资讯
        try:
            df = ak.stock_profile_cninfo(symbol=symbol)
            return df.to_dict(orient='records')  # type: ignore
        except Exception as e:
            logger.error(f"巨潮资讯获取失败：{e}")
            return []
    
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
