"""
Financial Data Tool
财务数据工具 - 提供上市公司财务数据查询

基于 src.market_data.financial_data 模块封装
"""

from typing import Any, Dict, List, Optional, Callable
import pandas as pd
import logging

from ..base_tool import BaseTool
from ...market_data.financial_data import FinancialDataService

logger = logging.getLogger(__name__)


class FinancialDataTool(BaseTool):
    """
    财务数据工具
    
    提供以下功能：
    - 获取三大财务报表（资产负债表、利润表、现金流量表）
    - 获取财务指标和摘要
    - 计算关键财务比率
    - 获取多年财务数据用于趋势分析
    """
    
    name = "financial_data"
    description = "获取上市公司财务数据，包括三大财务报表、财务指标、财务比率分析等"
    
    # 工具方法列表：(工具名, 功能描述, 实现方法名, 参数说明, 返回说明)
    tools = [
        (
            "balance_sheet",
            "获取资产负债表",
            "get_balance_sheet",
            {"symbol": "股票代码（如 '600519'）", "report_type": "报表类型（report/yearly/quarterly）"},
            {"symbol": "股票代码", "report_type": "报表类型", "count": "数据条数", "data": "资产负债表数据列表"}
        ),
        (
            "income_statement",
            "获取利润表",
            "get_income_statement",
            {"symbol": "股票代码", "report_type": "报表类型（report/yearly/quarterly）"},
            {"symbol": "股票代码", "report_type": "报表类型", "count": "数据条数", "data": "利润表数据列表"}
        ),
        (
            "cash_flow",
            "获取现金流量表",
            "get_cash_flow",
            {"symbol": "股票代码", "report_type": "报表类型（report/yearly/quarterly）"},
            {"symbol": "股票代码", "report_type": "报表类型", "count": "数据条数", "data": "现金流量表数据列表"}
        ),
        (
            "all_statements",
            "一次性获取三大财务报表",
            "get_all_statements",
            {"symbol": "股票代码", "report_type": "报表类型（report/yearly/quarterly）"},
            {"symbol": "股票代码", "balance_sheet": "资产负债表", "income_statement": "利润表", "cash_flow": "现金流量表"}
        ),
        (
            "indicators",
            "获取主要财务指标",
            "get_indicators",
            {"symbol": "股票代码"},
            {"symbol": "股票代码", "count": "数据条数", "data": "财务指标数据列表"}
        ),
        (
            "abstract",
            "获取财务摘要数据",
            "get_abstract",
            {"symbol": "股票代码"},
            {"symbol": "股票代码", "count": "数据条数", "data": "财务摘要数据列表"}
        ),
        (
            "ratios",
            "计算关键财务比率",
            "get_ratios",
            {"symbol": "股票代码", "report_type": "报表类型（report/yearly/quarterly）"},
            {"symbol": "股票代码", "net_margin": "净利率", "debt_to_asset": "资产负债率", "current_ratio": "流动比率", "cash_flow_quality": "现金流含金量"}
        ),
        (
            "multi_year",
            "获取多年财务数据（用于趋势分析）",
            "get_multi_year",
            {"symbol": "股票代码", "years": "年数（默认 5 年）"},
            {"symbol": "股票代码", "years_covered": "覆盖年数", "growth_rates": "复合增长率", "balance_sheet": "资产负债表", "income_statement": "利润表", "cash_flow": "现金流量表"}
        ),
    ]
    
    def __init__(self):
        """初始化财务数据工具"""
        self.financial_service = FinancialDataService()
        super().__init__()
    
    def _initialize(self):
        """初始化工具"""
        logger.info("FinancialDataTool 初始化完成")
    
    def get_tool_methods(self) -> Dict[str, Callable]:
        """获取工具方法字典"""
        return {
            "get_balance_sheet": self.get_balance_sheet,
            "get_income_statement": self.get_income_statement,
            "get_cash_flow": self.get_cash_flow,
            "get_all_statements": self.get_all_statements,
            "get_indicators": self.get_indicators,
            "get_abstract": self.get_abstract,
            "get_ratios": self.get_ratios,
            "get_multi_year": self.get_multi_year,
        }
    
    def get_balance_sheet(
        self,
        symbol: str,
        report_type: str = "report"
    ) -> Dict[str, Any]:
        """
        获取资产负债表
        
        Args:
            symbol: 股票代码
            report_type: 报表类型（report=按报告期，yearly=按年度，quarterly=按单季度）
        
        Returns:
            资产负债表数据
        """
        try:
            logger.info(f"获取股票 {symbol} 资产负债表，类型：{report_type}")
            
            df = self.financial_service.get_balance_sheet(symbol, report_type)
            
            if df.empty:
                logger.warning(f"股票 {symbol} 资产负债表数据为空")
                return {"symbol": symbol, "report_type": report_type, "count": 0, "data": []}
            
            # 转换为字典列表
            data = self._df_to_dict_list(df)
            
            result = {
                "symbol": symbol,
                "report_type": report_type,
                "count": len(data),
                "data": data
            }
            
            logger.info(f"股票 {symbol} 资产负债表获取成功，共 {len(data)} 条记录")
            return result
            
        except Exception as e:
            logger.error(f"获取股票 {symbol} 资产负债表失败：{e}")
            return {"error": str(e), "symbol": symbol}
    
    def get_income_statement(
        self,
        symbol: str,
        report_type: str = "report"
    ) -> Dict[str, Any]:
        """
        获取利润表
        
        Args:
            symbol: 股票代码
            report_type: 报表类型（report=按报告期，yearly=按年度，quarterly=按单季度）
        
        Returns:
            利润表数据
        """
        try:
            logger.info(f"获取股票 {symbol} 利润表，类型：{report_type}")
            
            df = self.financial_service.get_income_statement(symbol, report_type)
            
            if df.empty:
                logger.warning(f"股票 {symbol} 利润表数据为空")
                return {"symbol": symbol, "report_type": report_type, "count": 0, "data": []}
            
            # 转换为字典列表
            data = self._df_to_dict_list(df)
            
            result = {
                "symbol": symbol,
                "report_type": report_type,
                "count": len(data),
                "data": data
            }
            
            logger.info(f"股票 {symbol} 利润表获取成功，共 {len(data)} 条记录")
            return result
            
        except Exception as e:
            logger.error(f"获取股票 {symbol} 利润表失败：{e}")
            return {"error": str(e), "symbol": symbol}
    
    def get_cash_flow(
        self,
        symbol: str,
        report_type: str = "report"
    ) -> Dict[str, Any]:
        """
        获取现金流量表
        
        Args:
            symbol: 股票代码
            report_type: 报表类型（report=按报告期，yearly=按年度，quarterly=按单季度）
        
        Returns:
            现金流量表数据
        """
        try:
            logger.info(f"获取股票 {symbol} 现金流量表，类型：{report_type}")
            
            df = self.financial_service.get_cash_flow_statement(symbol, report_type)
            
            if df.empty:
                logger.warning(f"股票 {symbol} 现金流量表数据为空")
                return {"symbol": symbol, "report_type": report_type, "count": 0, "data": []}
            
            # 转换为字典列表
            data = self._df_to_dict_list(df)
            
            result = {
                "symbol": symbol,
                "report_type": report_type,
                "count": len(data),
                "data": data
            }
            
            logger.info(f"股票 {symbol} 现金流量表获取成功，共 {len(data)} 条记录")
            return result
            
        except Exception as e:
            logger.error(f"获取股票 {symbol} 现金流量表失败：{e}")
            return {"error": str(e), "symbol": symbol}
    
    def get_all_statements(
        self,
        symbol: str,
        report_type: str = "report"
    ) -> Dict[str, Any]:
        """
        一次性获取三大财务报表
        
        Args:
            symbol: 股票代码
            report_type: 报表类型（report=按报告期，yearly=按年度，quarterly=按单季度）
        
        Returns:
            三大财务报表数据
        """
        try:
            logger.info(f"获取股票 {symbol} 三大财务报表，类型：{report_type}")
            
            statements = self.financial_service.get_all_financial_statements(symbol, report_type)
            
            result = {
                "symbol": symbol,
                "report_type": report_type,
                "balance_sheet": self._df_to_dict_list(statements["balance_sheet"]) if not statements["balance_sheet"].empty else [],
                "income_statement": self._df_to_dict_list(statements["income_statement"]) if not statements["income_statement"].empty else [],
                "cash_flow": self._df_to_dict_list(statements["cash_flow"]) if not statements["cash_flow"].empty else []
            }
            
            logger.info(f"股票 {symbol} 三大财务报表获取成功")
            return result
            
        except Exception as e:
            logger.error(f"获取股票 {symbol} 三大财务报表失败：{e}")
            return {"error": str(e), "symbol": symbol}
    
    def get_indicators(self, symbol: str) -> Dict[str, Any]:
        """
        获取主要财务指标
        
        Args:
            symbol: 股票代码
        
        Returns:
            财务指标数据
        """
        try:
            logger.info(f"获取股票 {symbol} 财务指标")
            
            df = self.financial_service.get_financial_indicators(symbol)
            
            if df.empty:
                logger.warning(f"股票 {symbol} 财务指标数据为空")
                return {"symbol": symbol, "count": 0, "data": []}
            
            # 转换为字典列表
            data = self._df_to_dict_list(df)
            
            result = {
                "symbol": symbol,
                "count": len(data),
                "data": data
            }
            
            logger.info(f"股票 {symbol} 财务指标获取成功，共 {len(data)} 条记录")
            return result
            
        except Exception as e:
            logger.error(f"获取股票 {symbol} 财务指标失败：{e}")
            return {"error": str(e), "symbol": symbol}
    
    def get_abstract(self, symbol: str) -> Dict[str, Any]:
        """
        获取财务摘要数据
        
        Args:
            symbol: 股票代码
        
        Returns:
            财务摘要数据
        """
        try:
            logger.info(f"获取股票 {symbol} 财务摘要")
            
            df = self.financial_service.get_financial_abstract(symbol)
            
            if df.empty:
                logger.warning(f"股票 {symbol} 财务摘要数据为空")
                return {"symbol": symbol, "count": 0, "data": []}
            
            # 转换为字典列表
            data = self._df_to_dict_list(df)
            
            result = {
                "symbol": symbol,
                "count": len(data),
                "data": data
            }
            
            logger.info(f"股票 {symbol} 财务摘要获取成功，共 {len(data)} 条记录")
            return result
            
        except Exception as e:
            logger.error(f"获取股票 {symbol} 财务摘要失败：{e}")
            return {"error": str(e), "symbol": symbol}
    
    def get_ratios(
        self,
        symbol: str,
        report_type: str = "report"
    ) -> Dict[str, Any]:
        """
        计算关键财务比率
        
        Args:
            symbol: 股票代码
            report_type: 报表类型（report=按报告期，yearly=按年度，quarterly=按单季度）
        
        Returns:
            财务比率数据
        """
        try:
            logger.info(f"计算股票 {symbol} 财务比率，类型：{report_type}")
            
            # 获取三大报表
            statements = self.financial_service.get_all_financial_statements(symbol, report_type)
            
            # 计算财务比率
            ratios = self.financial_service.calculate_financial_ratios(
                statements["balance_sheet"],
                statements["income_statement"],
                statements["cash_flow"]
            )
            
            if not ratios:
                logger.warning(f"股票 {symbol} 财务比率计算结果为空")
                return {"symbol": symbol, "report_type": report_type, "ratios": {}}
            
            result = {
                "symbol": symbol,
                "report_type": report_type,
                "ratios": ratios,
                "analysis": self._analyze_ratios(ratios)
            }
            
            logger.info(f"股票 {symbol} 财务比率计算成功")
            return result
            
        except Exception as e:
            logger.error(f"计算股票 {symbol} 财务比率失败：{e}")
            return {"error": str(e), "symbol": symbol}
    
    def get_multi_year(
        self,
        symbol: str,
        years: int = 5
    ) -> Dict[str, Any]:
        """
        获取多年财务数据（用于趋势分析）
        
        Args:
            symbol: 股票代码
            years: 年数（默认 5 年）
        
        Returns:
            多年财务数据
        """
        try:
            logger.info(f"获取股票 {symbol} 近 {years} 年财务数据")
            
            multi_year = self.financial_service.get_multi_year_financials(symbol, years)
            
            result = {
                "symbol": symbol,
                "years_covered": multi_year["years_covered"],
                "growth_rates": multi_year["growth_rates"],
                "balance_sheet": self._df_to_dict_list(multi_year["balance_sheet"]) if not multi_year["balance_sheet"].empty else [],
                "income_statement": self._df_to_dict_list(multi_year["income_statement"]) if not multi_year["income_statement"].empty else [],
                "cash_flow": self._df_to_dict_list(multi_year["cash_flow"]) if not multi_year["cash_flow"].empty else []
            }
            
            logger.info(f"股票 {symbol} 多年财务数据获取成功，覆盖 {multi_year['years_covered']} 年")
            return result
            
        except Exception as e:
            logger.error(f"获取股票 {symbol} 多年财务数据失败：{e}")
            return {"error": str(e), "symbol": symbol}
    
    def _df_to_dict_list(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """
        将 DataFrame 转换为字典列表
        
        Args:
            df: DataFrame
        
        Returns:
            字典列表
        """
        try:
            if df.empty:
                return []
            
            # 将 NaN 转换为 None
            df = df.where(pd.notnull(df), None)
            
            # 转换为字典列表
            return df.to_dict(orient="records")
            
        except Exception as e:
            logger.error(f"DataFrame 转换失败：{e}")
            return []
    
    def _analyze_ratios(self, ratios: Dict[str, float]) -> Dict[str, str]:
        """
        分析财务比率，给出简单评价
        
        Args:
            ratios: 财务比率字典
        
        Returns:
            分析评价
        """
        analysis = {}
        
        # 净利率分析
        if "net_margin" in ratios:
            net_margin = ratios["net_margin"]
            if net_margin > 0.2:
                analysis["net_margin"] = "优秀（>20%）"
            elif net_margin > 0.1:
                analysis["net_margin"] = "良好（10-20%）"
            elif net_margin > 0.05:
                analysis["net_margin"] = "一般（5-10%）"
            else:
                analysis["net_margin"] = "较差（<5%）"
        
        # 资产负债率分析
        if "debt_to_asset" in ratios:
            debt_ratio = ratios["debt_to_asset"]
            if debt_ratio < 0.4:
                analysis["debt_to_asset"] = "健康（<40%）"
            elif debt_ratio < 0.6:
                analysis["debt_to_asset"] = "合理（40-60%）"
            elif debt_ratio < 0.7:
                analysis["debt_to_asset"] = "偏高（60-70%）"
            else:
                analysis["debt_to_asset"] = "高风险（>70%）"
        
        # 流动比率分析
        if "current_ratio" in ratios:
            current_ratio = ratios["current_ratio"]
            if current_ratio > 2:
                analysis["current_ratio"] = "优秀（>2）"
            elif current_ratio > 1.5:
                analysis["current_ratio"] = "良好（1.5-2）"
            elif current_ratio > 1:
                analysis["current_ratio"] = "一般（1-1.5）"
            else:
                analysis["current_ratio"] = "较差（<1）"
        
        # 现金流含金量分析
        if "cash_flow_quality" in ratios:
            cf_quality = ratios["cash_flow_quality"]
            if cf_quality > 1.2:
                analysis["cash_flow_quality"] = "优秀（>1.2）"
            elif cf_quality > 0.8:
                analysis["cash_flow_quality"] = "良好（0.8-1.2）"
            elif cf_quality > 0.5:
                analysis["cash_flow_quality"] = "一般（0.5-0.8）"
            else:
                analysis["cash_flow_quality"] = "较差（<0.5）"
        
        return analysis
