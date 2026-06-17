"""
Financial Data Service
财务数据服务 - 提供上市公司财务数据获取
基于 AKShare 封装
"""

import akshare as ak
import pandas as pd
from typing import Dict, Any, Optional, List

from ..monitor.logger import get_market_data_logger

logger = get_market_data_logger()


class FinancialDataService:
    """财务数据服务"""
    
    def __init__(self):
        """初始化财务数据服务"""
        pass
    
    def get_balance_sheet(
        self, 
        symbol: str, 
        report_type: str = "report"
    ) -> List[Dict[str, Any]]:
        """
        获取资产负债表
        
        Args:
            symbol: 股票代码（如 "600519"）
            report_type: 报表类型
                - "report": 按报告期（季报/年报）
                - "yearly": 按年度
        
        Returns:
            资产负债表数据列表，每个元素是一个字典
            
        数据字段示例:
            - 货币资金、应收账款、存货、总资产
            - 应付账款、预收账款、总负债
            - 股东权益合计、资产负债率
        """
        try:
            # 根据股票代码前缀判断市场
            if symbol.startswith("6") or symbol.startswith("9"):
                market_symbol = f"sh{symbol}"
            else:
                market_symbol = f"sz{symbol}"
            
            if report_type == "report":
                # 按报告期
                df = ak.stock_balance_sheet_by_report_em(symbol=market_symbol)
            elif report_type == "yearly":
                # 按年度
                df = ak.stock_balance_sheet_by_yearly_em(symbol=market_symbol)
            else:
                logger.warning(f"未知的报表类型：{report_type}，使用默认类型 report")
                df = ak.stock_balance_sheet_by_report_em(symbol=market_symbol)
            
            if df is None or df.empty:
                logger.warning(f"股票 {symbol} 资产负债表数据为空")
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
            
            logger.debug(f"获取 {symbol} 资产负债表成功，共 {len(filtered_result)} 条记录")
            return filtered_result
            
        except Exception as e:
            logger.error(f"获取 {symbol} 资产负债表失败：{e}")
            return []
    
    def get_income_statement(
        self,
        symbol: str,
        report_type: str = "report"
    ) -> List[Dict[str, Any]]:
        """
        获取利润表
        
        Args:
            symbol: 股票代码
            report_type: 报表类型
                - "report": 按报告期
                - "yearly": 按年度
                - "quarterly": 按单季度
        
        Returns:
            利润表数据列表，每个元素是一个字典
            
        数据字段示例:
            - 营业收入、营业成本、税金及附加
            - 销售费用、管理费用、研发费用
            - 净利润、扣非净利润、ROE
        """
        try:
            # 根据股票代码前缀判断市场
            if symbol.startswith("6") or symbol.startswith("9"):
                market_symbol = f"sh{symbol}"
            else:
                market_symbol = f"sz{symbol}"
            
            if report_type == "report":
                df = ak.stock_profit_sheet_by_report_em(symbol=market_symbol)
            elif report_type == "yearly":
                df = ak.stock_profit_sheet_by_yearly_em(symbol=market_symbol)
            elif report_type == "quarterly":
                df = ak.stock_profit_sheet_by_quarterly_em(symbol=market_symbol)
            else:
                logger.warning(f"未知的报表类型：{report_type}，使用默认类型 report")
                df = ak.stock_profit_sheet_by_report_em(symbol=market_symbol)
            
            if df is None or df.empty:
                logger.warning(f"股票 {symbol} 利润表数据为空")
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
            
            logger.debug(f"获取 {symbol} 利润表成功，共 {len(filtered_result)} 条记录")
            return filtered_result
            
        except Exception as e:
            logger.error(f"获取 {symbol} 利润表失败：{e}")
            return []
    
    def get_cash_flow_statement(
        self,
        symbol: str,
        report_type: str = "report"
    ) -> List[Dict[str, Any]]:
        """
        获取现金流量表
        
        Args:
            symbol: 股票代码
            report_type: 报表类型
                - "report": 按报告期
                - "yearly": 按年度
                - "quarterly": 按单季度
        
        Returns:
            现金流量表数据列表，每个元素是一个字典
            
        数据字段示例:
            - 经营性现金流净额
            - 投资性现金流净额
            - 筹资性现金流净额
        """
        try:
            # 根据股票代码前缀判断市场
            if symbol.startswith("6") or symbol.startswith("9"):
                market_symbol = f"sh{symbol}"
            else:
                market_symbol = f"sz{symbol}"
            
            if report_type == "report":
                df = ak.stock_cash_flow_sheet_by_report_em(symbol=market_symbol)
            elif report_type == "yearly":
                df = ak.stock_cash_flow_sheet_by_yearly_em(symbol=market_symbol)
            elif report_type == "quarterly":
                df = ak.stock_cash_flow_sheet_by_quarterly_em(symbol=market_symbol)
            else:
                logger.warning(f"未知的报表类型：{report_type}，使用默认类型 report")
                df = ak.stock_cash_flow_sheet_by_report_em(symbol=market_symbol)
            
            if df is None or df.empty:
                logger.warning(f"股票 {symbol} 现金流量表数据为空")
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
            
            logger.debug(f"获取 {symbol} 现金流量表成功，共 {len(filtered_result)} 条记录")
            return filtered_result
            
        except Exception as e:
            logger.error(f"获取 {symbol} 现金流量表失败：{e}")
            return []

    def get_financial_indicators(
        self,
        symbol: str,
        indicator: str = "按报告期"
    ) -> List[Dict[str, Any]]:
        """
        获取主要财务指标
        
        Args:
            symbol: 股票代码
            indicator: 指标类型
                - "按报告期": 按报告期
                - "按单季度": 按单季度
        
        Returns:
            财务指标列表，每个元素是一个字典
            
        数据字段示例:
            - 基本每股收益、扣非每股收益
            - 每股净资产、每股公积金
            - 毛利率、净利率、ROE、ROA
        """
        try:
            # 根据股票代码前缀判断市场
            if symbol.startswith("6") or symbol.startswith("9"):
                market_symbol = f"{symbol}.SH"
            else:
                market_symbol = f"{symbol}.SZ"
            
            df = ak.stock_financial_analysis_indicator_em(symbol=market_symbol, indicator=indicator)
            
            # 检查返回值是否为 None
            if df is None:
                logger.warning(f"股票 {symbol} 财务指标数据为 None，AKShare 接口返回异常")
                return []
            
            if df.empty:
                logger.warning(f"股票 {symbol} 财务指标数据为空")
                return []
            
            # 将日期列转换为字符串
            date_columns = [col for col in df.columns if '日期' in col or 'date' in col.lower()]
            for col in date_columns:
                df[col] = df[col].astype(str)
            
            # 转换为字典列表
            result = df.to_dict(orient='records')
            
            # 过滤掉值为 nan 的属性
            import math
            from datetime import datetime, timedelta
            filtered_result = []
            for record in result:
                filtered_record = {
                    key: value for key, value in record.items()
                    if not (isinstance(value, float) and math.isnan(value))
                }
                filtered_result.append(filtered_record)

            # 只保留最近 2 年的财务数据
            cutoff = datetime.now() - timedelta(days=730)
            date_col = next(
                (col for col in filtered_result[0] if '日期' in col or 'date' in col.lower()),
                None
            ) if filtered_result else None
            if date_col:
                def _parse_date(s):
                    try:
                        return datetime.strptime(str(s)[:10].replace('/', '-'), '%Y-%m-%d')
                    except Exception:
                        return None
                filtered_result = [
                    r for r in filtered_result
                    if (_parse_date(r.get(date_col)) or cutoff) >= cutoff
                ]

            logger.debug(f"获取 {symbol} 财务指标成功，共 {len(filtered_result)} 条记录（近 2 年）")
            return filtered_result
            
        except Exception as e:
            error_msg = str(e)
            logger.error(f"获取 {symbol} 财务指标失败：{error_msg}")
            
            # 提供更友好的错误提示
            if "NoneType" in error_msg or "subscriptable" in error_msg:
                logger.warning(f"AKShare 接口返回数据格式异常，请稍后重试")
            elif "接口" in error_msg or "访问" in error_msg:
                logger.warning(f"AKShare 接口暂时不可用")
            
            return []
    
    def get_financial_abstract(self, symbol: str) -> List[Dict[str, Any]]:
        """
        获取财务摘要数据
        
        Args:
            symbol: 股票代码
        
        Returns:
            财务摘要列表，每个元素是一个字典（按日期重组）
            
        数据字段示例:
            - 日期、报告期
            - 营业总收入、归母净利润、扣非净利润
            - 毛利率、净利率、ROE 等
        """
        try:
            df = ak.stock_financial_abstract(symbol=symbol)
            
            if df is None or df.empty:
                logger.warning(f"股票 {symbol} 财务摘要数据为空")
                return []
            
            # 提取日期列（除了'选项'和'指标'列，其他都是日期列）
            date_columns = [col for col in df.columns if col not in ['选项', '指标']]
            
            # 转置 DataFrame，使日期成为行，指标成为列
            df_transposed = df.set_index('指标')[date_columns].T
            df_transposed.index.name = '日期'
            df_transposed = df_transposed.reset_index()
            
            # 转换为字典列表
            result = df_transposed.to_dict(orient='records')
            
            # 过滤掉值为 nan 的属性
            import math
            from datetime import datetime, timedelta
            filtered_result = []
            for record in result:
                filtered_record = {
                    key: value for key, value in record.items()
                    if not (isinstance(value, float) and math.isnan(value))
                }
                filtered_result.append(filtered_record)

            # 只保留最近 2 年的数据
            cutoff = datetime.now() - timedelta(days=730)
            def _parse_date(s):
                try:
                    return datetime.strptime(str(s)[:10].replace('/', '-'), '%Y-%m-%d')
                except Exception:
                    return None
            filtered_result = [
                r for r in filtered_result
                if (_parse_date(r.get('日期')) or cutoff) >= cutoff
            ]

            logger.debug(f"获取 {symbol} 财务摘要成功，共 {len(filtered_result)} 条记录（近 2 年）")
            return filtered_result
            
        except Exception as e:
            logger.error(f"获取 {symbol} 财务摘要失败：{e}")
            return []