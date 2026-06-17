"""
Valuation Data Service
估值分析服务 - 提供股票估值指标与 DCF 计算
基于 AKShare 封装
"""

import akshare as ak
import pandas as pd
import numpy as np
from typing import Dict, Any, Optional, List

from ..monitor.logger import get_market_data_logger

logger = get_market_data_logger()


class ValuationDataService:
    """估值数据服务"""
    
    def __init__(self):
        """初始化估值数据服务"""
        pass
    
    def get_stock_pe_pb(self, symbol: str) -> List[Dict[str, Any]]:
        """
        获取股票 PE/PB 数据（使用东方财富数据源）
        
        Args:
            symbol: 股票代码（如 "600000"）
        
        Returns:
            PE/PB 数据 DataFrame
            
        数据字段示例:
            - 数据日期
            - 当日收盘价
            - 当日涨跌幅
            - PE(TTM): 滚动市盈率
            - PE(静): 静态市盈率
            - 市净率: PB
            - PEG 值
            - 市现率
            - 市销率
        """
        try:
            # 使用东方财富估值数据 API
            df = ak.stock_value_em(symbol=symbol)
            
            if df is None or df.empty:
                logger.warning(f"股票 {symbol} 估值数据为空")
                return []
            
            # 重命名列以匹配原有字段
            df = df.rename(columns={
                'PE(TTM)': '市盈率 TTM',
                'PE(静)': '市盈率',
                '市净率': '市净率',
                'PEG 值': 'PEG',
                '市销率': '市销率',
                '市现率': '市现率'
            })
            # 将日期列转换为字符串
            if '数据日期' in df.columns:
                df['数据日期'] = df['数据日期'].astype(str)
            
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
            
            logger.debug(f"获取股票 {symbol} PE/PB 成功，共 {len(filtered_result)} 条记录")
            return filtered_result
            
        except Exception as e:
            logger.error(f"获取股票 {symbol} PE/PB 失败：{e}")
            return []
    
    def get_stock_valuation(self, symbol: str) -> Dict[str, Any]:
        """
        获取股票综合估值指标
        
        Args:
            symbol: 股票代码
        
        Returns:
            估值指标字典
        """
        try:
            # 获取 PE/PB 数据
            pe_pb_list = self.get_stock_pe_pb(symbol)
            if not pe_pb_list:
                return {}
            
            # 获取最新一期的估值数据
            latest = pe_pb_list[-1]
            
            valuation = {
                "pe": float(latest.get("市盈率", 0)),
                "pe_ttm": float(latest.get("市盈率 TTM", 0)),
                "pb": float(latest.get("市净率", 0)),
                "ps": float(latest.get("市销率", 0)) if latest.get("市销率") is not None else 0,
                "peg": float(latest.get("PEG", 0)) if latest.get("PEG") is not None else 0,
                "pcf": float(latest.get("市现率", 0)) if latest.get("市现率") is not None else 0,
            }
            
            logger.debug(f"获取股票 {symbol} 估值指标成功")
            return valuation
            
        except Exception as e:
            logger.error(f"获取股票 {symbol} 估值指标失败：{e}")
            return {}
    
    def get_pe_history(
        self,
        symbol: str,
        months: int = 3
    ) -> List[Dict[str, Any]]:
        """
        获取历史 PE 数据
        
        Args:
            symbol: 股票代码
            months: 月数
        
        Returns:
            历史 PE 数据列表
        """
        try:
            # 获取完整的 PE/PB 历史数据
            data_list = self.get_stock_pe_pb(symbol)
            
            if not data_list:
                logger.warning(f"股票 {symbol} 估值数据为空")
                return []
            
            # 提取市盈率相关列
            pe_columns = ['数据日期', '市盈率 TTM', '市盈率']
            
            # 检查是否有 PE 数据
            if len(data_list) > 0:
                has_pe = any(col in data_list[0] for col in pe_columns[1:])
                if not has_pe:
                    logger.warning(f"股票 {symbol} 没有市盈率历史数据")
                    return []
            
            # 按日期排序（倒序）
            from datetime import datetime, timedelta
            cutoff_date = datetime.now() - timedelta(days=months*30)
            
            filtered_data = []
            for record in data_list:
                if '数据日期' in record:
                    try:
                        record_date = pd.to_datetime(record['数据日期'])
                        if record_date >= cutoff_date:
                            # 只保留 PE 相关列
                            filtered_record = {
                                col: record[col] for col in pe_columns 
                                if col in record and record[col] is not None
                            }
                            if filtered_record:
                                filtered_data.append(filtered_record)
                    except Exception:
                        continue
            
            # 按日期倒序排序
            filtered_data.sort(key=lambda x: x.get('数据日期', ''), reverse=True)
            
            logger.debug(f"获取股票 {symbol} 历史 PE 成功，共 {len(filtered_data)} 条记录（{months}个月）")
            return filtered_data
            
        except Exception as e:
            logger.error(f"获取股票 {symbol} 历史 PE 失败：{e}")
            return []
    
    def calculate_pe_percentile(
        self,
        symbol: str,
        months: int = 36
    ) -> Dict[str, Any]:
        """
        计算当前 PE 在历史中的分位点
        
        Args:
            symbol: 股票代码
            months: 历史月数
        
        Returns:
            分位点字典
        """
        try:
            pe_history = self.get_pe_history(symbol, months)
            
            if not pe_history:
                return {}
            
            current_pe = float(pe_history[0].get("市盈率", 0) or 0)

            if current_pe <= 0:
                # 亏损股 PE 无意义，返回说明而非空字典
                return {
                    "current_pe": current_pe,
                    "percentile": None,
                    "pe_invalid": True,
                    "reason": "PE ≤ 0（公司亏损或数据异常），请改用 PB 或 PS 指标",
                }
            
            # 计算分位点
            historical_pe = [record.get("市盈率", 0) for record in pe_history if record.get("市盈率") is not None]
            
            if not historical_pe:
                return {}
            
            # 计算当前 PE 在历史中的百分位
            percentile = sum(1 for pe in historical_pe if pe < current_pe) / len(historical_pe) * 100
            
            result = {
                "current_pe": current_pe,
                "percentile": percentile,
                "pe_min": float(min(historical_pe)),
                "pe_max": float(max(historical_pe)),
                "pe_median": float(sorted(historical_pe)[len(historical_pe)//2]),
                "pe_mean": float(sum(historical_pe) / len(historical_pe)),
            }
            
            logger.debug(f"股票 {symbol} 当前 PE 分位点：{percentile:.2f}%")
            return result
            
        except Exception as e:
            logger.error(f"计算 PE 分位点失败：{e}")
            return {}

    def get_pe_valuation_range(
        self,
        symbol: str,
        months: int = 36
    ) -> Dict[str, Any]:
        """
        获取pe估值区间（基于历史分位点）
        
        Args:
            symbol: 股票代码
            months: 历史月数
        
        Returns:
            估值区间字典
        """
        try:
            pe_percentile = self.calculate_pe_percentile(symbol, months)
            
            if not pe_percentile:
                return {}
            
            # 根据分位点判断估值水平
            percentile = pe_percentile["percentile"]

            # PE <= 0（亏损股），直接返回无效标记，不做分位比较
            if percentile is None:
                return {
                    "current_pe": pe_percentile.get("current_pe"),
                    "pe_invalid": True,
                    "reason": pe_percentile.get("reason", "PE 数据无效，请改用 PB 或 PS 指标"),
                }

            if percentile < 20:
                level = "极度低估"
                suggestion = "买入"
            elif percentile < 40:
                level = "低估"
                suggestion = "增持"
            elif percentile < 60:
                level = "合理"
                suggestion = "持有"
            elif percentile < 80:
                level = "高估"
                suggestion = "减持"
            else:
                level = "极度高估"
                suggestion = "卖出"
            
            result = {
                "current_pe": pe_percentile["current_pe"],
                "percentile": percentile,
                "valuation_level": level,
                "suggestion": suggestion,
                "pe_range": {
                    "min": pe_percentile["pe_min"],
                    "max": pe_percentile["pe_max"],
                    "median": pe_percentile["pe_median"]
                }
            }
            
            logger.debug(f"股票 {symbol} pe估值水平：{level}（{percentile:.1f}%分位）")
            return result
            
        except Exception as e:
            logger.error(f"获取估值区间失败：{e}")
            return {}