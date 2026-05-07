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
            
            logger.info(f"获取 {symbol} 资产负债表成功，共 {len(filtered_result)} 条记录")
            return filtered_result
            
        except Exception as e:
            logger.error(f"获取 {symbol} 资产负债表失败：{e}")
            return []
    
    def get_income_statement(
        self,
        symbol: str,
        report_type: str = "report"
    ) -> pd.DataFrame:
        """
        获取利润表
        
        Args:
            symbol: 股票代码
            report_type: 报表类型
                - "report": 按报告期
                - "yearly": 按年度
                - "quarterly": 按单季度
        
        Returns:
            利润表数据 DataFrame
            
        数据字段示例:
            - 营业收入、营业成本、税金及附加
            - 销售费用、管理费用、研发费用
            - 净利润、扣非净利润、ROE
        """
        try:
            if report_type == "report":
                df = ak.stock_profit_sheet_by_report_em(symbol=symbol)
            elif report_type == "yearly":
                df = ak.stock_profit_sheet_by_yearly_em(symbol=symbol)
            elif report_type == "quarterly":
                df = ak.stock_profit_sheet_by_quarterly_em(symbol=symbol)
            else:
                logger.warning(f"未知的报表类型：{report_type}，使用默认类型 report")
                df = ak.stock_profit_sheet_by_report_em(symbol=symbol)
            
            if df is None or df.empty:
                logger.warning(f"股票 {symbol} 利润表数据为空")
                return pd.DataFrame()
            
            logger.info(f"获取 {symbol} 利润表成功，共 {len(df)} 条记录")
            return df
            
        except Exception as e:
            logger.error(f"获取 {symbol} 利润表失败：{e}")
            return pd.DataFrame()
    
    def get_cash_flow_statement(
        self,
        symbol: str,
        report_type: str = "report"
    ) -> pd.DataFrame:
        """
        获取现金流量表
        
        Args:
            symbol: 股票代码
            report_type: 报表类型
                - "report": 按报告期
                - "yearly": 按年度
                - "quarterly": 按单季度
        
        Returns:
            现金流量表数据 DataFrame
            
        数据字段示例:
            - 经营性现金流净额
            - 投资性现金流净额
            - 筹资性现金流净额
        """
        try:
            if report_type == "report":
                df = ak.stock_cash_flow_sheet_by_report_em(symbol=symbol)
            elif report_type == "yearly":
                df = ak.stock_cash_flow_sheet_by_yearly_em(symbol=symbol)
            elif report_type == "quarterly":
                df = ak.stock_cash_flow_sheet_by_quarterly_em(symbol=symbol)
            else:
                logger.warning(f"未知的报表类型：{report_type}，使用默认类型 report")
                df = ak.stock_cash_flow_sheet_by_report_em(symbol=symbol)
            
            if df is None or df.empty:
                logger.warning(f"股票 {symbol} 现金流量表数据为空")
                return pd.DataFrame()
            
            logger.info(f"获取 {symbol} 现金流量表成功，共 {len(df)} 条记录")
            return df
            
        except Exception as e:
            logger.error(f"获取 {symbol} 现金流量表失败：{e}")
            return pd.DataFrame()
    
    def get_all_financial_statements(
        self,
        symbol: str,
        report_type: str = "report"
    ) -> Dict[str, pd.DataFrame]:
        """
        一次性获取三大财务报表
        
        Args:
            symbol: 股票代码
            report_type: 报表类型
        
        Returns:
            字典，包含三大报表:
            {
                "balance_sheet": 资产负债表,
                "income_statement": 利润表，
                "cash_flow": 现金流量表
            }
        """
        logger.info(f"开始获取 {symbol} 的三大财务报表...")
        
        balance_sheet = self.get_balance_sheet(symbol, report_type)
        income_statement = self.get_income_statement(symbol, report_type)
        cash_flow = self.get_cash_flow_statement(symbol, report_type)
        
        return {
            "balance_sheet": balance_sheet,
            "income_statement": income_statement,
            "cash_flow": cash_flow
        }
    
    def get_financial_indicators(self, symbol: str) -> pd.DataFrame:
        """
        获取主要财务指标
        
        Args:
            symbol: 股票代码
        
        Returns:
            财务指标 DataFrame
            
        数据字段示例:
            - 基本每股收益、扣非每股收益
            - 每股净资产、每股公积金
            - 毛利率、净利率、ROE、ROA
        """
        try:
            df = ak.stock_financial_analysis_indicator_em(symbol=symbol)
            
            # 检查返回值是否为 None
            if df is None:
                logger.warning(f"股票 {symbol} 财务指标数据为 None，AKShare 接口返回异常")
                return pd.DataFrame()
            
            if df.empty:
                logger.warning(f"股票 {symbol} 财务指标数据为空")
                return pd.DataFrame()
            
            logger.info(f"获取 {symbol} 财务指标成功，共 {len(df)} 条记录")
            return df
            
        except Exception as e:
            error_msg = str(e)
            logger.error(f"获取 {symbol} 财务指标失败：{error_msg}")
            
            # 提供更友好的错误提示
            if "NoneType" in error_msg or "subscriptable" in error_msg:
                logger.warning(f"AKShare 接口返回数据格式异常，请稍后重试")
            elif "接口" in error_msg or "访问" in error_msg:
                logger.warning(f"AKShare 接口暂时不可用")
            
            return pd.DataFrame()
    
    def get_financial_abstract(self, symbol: str) -> pd.DataFrame:
        """
        获取财务摘要数据
        
        Args:
            symbol: 股票代码
        
        Returns:
            财务摘要 DataFrame
            
        数据字段示例:
            - 每股指标
            - 盈利能力
            - 成长能力
            - 营运能力
            - 偿债能力
        """
        try:
            df = ak.stock_financial_abstract_em(symbol=symbol)
            
            if df is None or df.empty:
                logger.warning(f"股票 {symbol} 财务摘要数据为空")
                return pd.DataFrame()
            
            logger.info(f"获取 {symbol} 财务摘要成功，共 {len(df)} 条记录")
            return df
            
        except Exception as e:
            logger.error(f"获取 {symbol} 财务摘要失败：{e}")
            return pd.DataFrame()
    
    def calculate_financial_ratios(
        self,
        balance_sheet: pd.DataFrame,
        income_statement: pd.DataFrame,
        cash_flow: pd.DataFrame
    ) -> Dict[str, Any]:
        """
        计算关键财务比率
        
        Args:
            balance_sheet: 资产负债表
            income_statement: 利润表
            cash_flow: 现金流量表
        
        Returns:
            财务比率字典
        """
        try:
            if balance_sheet.empty or income_statement.empty:
                return {}
            
            # 获取最新一期数据
            latest_bs = balance_sheet.iloc[0] if len(balance_sheet) > 0 else pd.Series()
            latest_is = income_statement.iloc[0] if len(income_statement) > 0 else pd.Series()
            latest_cf = cash_flow.iloc[0] if len(cash_flow) > 0 else pd.Series()
            
            ratios = {}
            
            # 盈利能力
            if '营业总收入' in latest_is.index and '净利润' in latest_is.index:
                total_revenue = float(latest_is['营业总收入']) if latest_is['营业总收入'] else 0
                net_profit = float(latest_is['净利润']) if latest_is['净利润'] else 0
                ratios['net_margin'] = net_profit / total_revenue if total_revenue > 0 else 0
            
            # 资产负债率
            if '资产合计' in latest_bs.index and '负债合计' in latest_bs.index:
                total_assets = float(latest_bs['资产合计']) if latest_bs['资产合计'] else 0
                total_liabilities = float(latest_bs['负债合计']) if latest_bs['负债合计'] else 0
                ratios['debt_to_asset'] = total_liabilities / total_assets if total_assets > 0 else 0
            
            # 流动比率
            if '流动资产合计' in latest_bs.index and '流动负债合计' in latest_bs.index:
                current_assets = float(latest_bs['流动资产合计']) if latest_bs['流动资产合计'] else 0
                current_liabilities = float(latest_bs['流动负债合计']) if latest_bs['流动负债合计'] else 0
                ratios['current_ratio'] = current_assets / current_liabilities if current_liabilities > 0 else 0
            
            # 现金流含金量
            if '净利润' in latest_is.index and '经营活动产生的现金流量净额' in latest_cf.index:
                net_profit = float(latest_is['净利润']) if latest_is['净利润'] else 0
                operating_cf = float(latest_cf['经营活动产生的现金流量净额']) if '经营活动产生的现金流量净额' in latest_cf.index else 0
                ratios['cash_flow_quality'] = operating_cf / net_profit if net_profit > 0 else 0
            
            logger.info(f"计算 {len(ratios)} 个财务比率成功")
            return ratios
            
        except Exception as e:
            logger.error(f"计算财务比率失败：{e}")
            return {}
    
    def get_multi_year_financials(
        self,
        symbol: str,
        years: int = 5
    ) -> Dict[str, Any]:
        """
        获取多年财务数据（用于 3-5 年趋势分析）
        
        Args:
            symbol: 股票代码
            years: 年数（默认 5 年）
        
        Returns:
            多年财务数据字典
        """
        logger.info(f"获取 {symbol} 近 {years} 年财务数据...")
        
        # 获取年度数据
        balance_yearly = self.get_balance_sheet(symbol, "yearly").head(years)
        income_yearly = self.get_income_statement(symbol, "yearly").head(years)
        cash_yearly = self.get_cash_flow_statement(symbol, "yearly").head(years)
        
        # 计算复合增长率
        growth_rates = self._calculate_cagr(income_yearly, years)
        
        return {
            "balance_sheet": balance_yearly,
            "income_statement": income_yearly,
            "cash_flow": cash_yearly,
            "growth_rates": growth_rates,
            "years_covered": min(len(balance_yearly), years)
        }
    
    def _calculate_cagr(
        self,
        income_statement: pd.DataFrame,
        years: int
    ) -> Dict[str, float]:
        """
        计算复合增长率（CAGR）
        
        Args:
            income_statement: 利润表
            years: 年数
        
        Returns:
            各项指标的 CAGR
        """
        try:
            if len(income_statement) < 2:
                return {}
            
            # 获取最早和最新数据
            latest = income_statement.iloc[0]
            earliest = income_statement.iloc[min(len(income_statement) - 1, years - 1)]
            
            n = min(len(income_statement) - 1, years - 1)
            
            growth_rates = {}
            
            # 营收 CAGR
            if '营业总收入' in latest.index and '营业总收入' in earliest.index:
                latest_revenue = float(latest['营业总收入']) if latest['营业总收入'] else 0
                earliest_revenue = float(earliest['营业总收入']) if earliest['营业总收入'] else 0
                if earliest_revenue > 0 and n > 0:
                    growth_rates['revenue_cagr'] = (latest_revenue / earliest_revenue) ** (1/n) - 1
                else:
                    growth_rates['revenue_cagr'] = 0
            
            # 净利润 CAGR
            if '净利润' in latest.index and '净利润' in earliest.index:
                latest_profit = float(latest['净利润']) if latest['净利润'] else 0
                earliest_profit = float(earliest['净利润']) if earliest['净利润'] else 0
                if earliest_profit > 0 and n > 0:
                    growth_rates['net_profit_cagr'] = (latest_profit / earliest_profit) ** (1/n) - 1
                else:
                    growth_rates['net_profit_cagr'] = 0
            
            # 扣非净利润 CAGR
            if '扣非净利润' in latest.index and '扣非净利润' in earliest.index:
                latest_deducted = float(latest['扣非净利润']) if latest['扣非净利润'] else 0
                earliest_deducted = float(earliest['扣非净利润']) if earliest['扣非净利润'] else 0
                if earliest_deducted > 0 and n > 0:
                    growth_rates['deducted_profit_cagr'] = (latest_deducted / earliest_deducted) ** (1/n) - 1
                else:
                    growth_rates['deducted_profit_cagr'] = 0
            
            return growth_rates
            
        except Exception as e:
            logger.error(f"计算 CAGR 失败：{e}")
            return {}
