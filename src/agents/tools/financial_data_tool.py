"""
Financial Data Tool
财务数据工具 - 提供上市公司财务数据查询

基于 src.market_data.financial_data 模块封装
"""

from typing import Any, Dict, List, Optional
import pandas as pd

from ..base_tool import BaseTool
from ...market_data.financial_data import FinancialDataService

from src.monitor.logger import agent_logger as logger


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
            {
                "symbol": {"type": "string", "description": "股票代码（如 '600519'）"},
                "report_type": {"type": "string", "enum": ["report", "yearly"], "description": "报表类型（report=按报告期，yearly=按年度）", "default": "report"},
            },
            {"symbol": "股票代码", "report_type": "报表类型", "count": "数据条数", "data": "资产负债表数据列表"}
        ),
        (
            "income_statement",
            "获取利润表",
            "get_income_statement",
            {
                "symbol": {"type": "string", "description": "股票代码"},
                "report_type": {"type": "string", "enum": ["report", "yearly", "quarterly"], "description": "报表类型（report=按报告期，yearly=按年度，quarterly=按单季度）", "default": "report"},
            },
            {"symbol": "股票代码", "report_type": "报表类型", "count": "数据条数", "data": "利润表数据列表"}
        ),
        (
            "cash_flow",
            "获取现金流量表",
            "get_cash_flow",
            {
                "symbol": {"type": "string", "description": "股票代码"},
                "report_type": {"type": "string", "enum": ["report", "yearly", "quarterly"], "description": "报表类型（report=按报告期，yearly=按年度，quarterly=按单季度）", "default": "report"},
            },
            {"symbol": "股票代码", "report_type": "报表类型", "count": "数据条数", "data": "现金流量表数据列表"}
        ),
        (
            "indicators",
            "获取主要财务指标（仅最新 1 期报告，字段包含 REPORT_DATE 报告期 / 净利润 / ROE / ROA / EPS / 毛利率 / 每股净资产 等；报告期距今可能达 30-120 天，取决于季报披露节奏，一票否决前需读 REPORT_DATE 做新鲜度校验）",
            "get_indicators",
            {
                "symbol": {"type": "string", "description": "股票代码"},
            },
            {"symbol": "股票代码", "count": "数据条数（固定为 1）", "data": "最新 1 期财务指标列表（含 REPORT_DATE / 净利润 / ROE / ROA / EPS / 毛利率 / 每股净资产 等全部字段）"}
        ),
        (
            "abstract",
            "获取财务摘要数据",
            "get_abstract",
            {
                "symbol": {"type": "string", "description": "股票代码"},
            },
            {"symbol": "股票代码", "count": "数据条数", "data": "财务摘要数据列表"}
        ),
    ]
    
    def __init__(self):
        """初始化财务数据工具"""
        self.financial_service = FinancialDataService()
        super().__init__()
    
    def _initialize(self):
        """初始化工具"""
        logger.debug("FinancialDataTool 初始化完成")
    

    def get_balance_sheet(
        self,
        symbol: str,
        report_type: str = "report"
    ) -> Dict[str, Any]:
        """
        获取资产负债表
        
        Args:
            symbol: 股票代码
            report_type: 报表类型（report=按报告期，yearly=按年度）
        
        Returns:
            资产负债表数据
        """
        try:
            logger.debug(f"获取股票 {symbol} 资产负债表，类型：{report_type}")
            
            data_list = self.financial_service.get_balance_sheet(symbol, report_type)
            
            if not data_list:
                logger.warning(f"股票 {symbol} 资产负债表数据为空")
                return {"symbol": symbol, "report_type": report_type, "count": 0, "data": []}
            
            result = {
                "symbol": symbol,
                "report_type": report_type,
                "count": len(data_list),
                "data": data_list
            }
            
            logger.debug(f"股票 {symbol} 资产负债表获取成功，共 {len(data_list)} 条记录")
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
            logger.debug(f"获取股票 {symbol} 利润表，类型：{report_type}")
            
            data_list = self.financial_service.get_income_statement(symbol, report_type)
            
            if not data_list:
                logger.warning(f"股票 {symbol} 利润表数据为空")
                return {"symbol": symbol, "report_type": report_type, "count": 0, "data": []}
            
            result = {
                "symbol": symbol,
                "report_type": report_type,
                "count": len(data_list),
                "data": data_list
            }
            
            logger.debug(f"股票 {symbol} 利润表获取成功，共 {len(data_list)} 条记录")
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
            logger.debug(f"获取股票 {symbol} 现金流量表，类型：{report_type}")
            
            data_list = self.financial_service.get_cash_flow_statement(symbol, report_type)
            
            if not data_list:
                logger.warning(f"股票 {symbol} 现金流量表数据为空")
                return {"symbol": symbol, "report_type": report_type, "count": 0, "data": []}
            
            result = {
                "symbol": symbol,
                "report_type": report_type,
                "count": len(data_list),
                "data": data_list
            }
            
            logger.debug(f"股票 {symbol} 现金流量表获取成功，共 {len(data_list)} 条记录")
            return result
            
        except Exception as e:
            logger.error(f"获取股票 {symbol} 现金流量表失败：{e}")
            return {"error": str(e), "symbol": symbol}

    def get_indicators(self, symbol: str) -> Dict[str, Any]:
        """
        获取主要财务指标（仅最新 1 期报告）

        Args:
            symbol: 股票代码

        Returns:
            {"symbol", "count"(=1), "data"[最新一期完整指标]}
        """
        try:
            logger.debug(f"获取股票 {symbol} 财务指标")
            
            data_list = self.financial_service.get_financial_indicators(symbol)
            
            if not data_list:
                logger.warning(f"股票 {symbol} 财务指标数据为空")
                return {"symbol": symbol, "count": 0, "data": []}
            
            result = {
                "symbol": symbol,
                "count": len(data_list),
                "data": data_list
            }
            
            logger.debug(f"股票 {symbol} 财务指标获取成功，共 {len(data_list)} 条记录")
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
            logger.debug(f"获取股票 {symbol} 财务摘要")
            
            data_list = self.financial_service.get_financial_abstract(symbol)
            
            if not data_list:
                logger.warning(f"股票 {symbol} 财务摘要数据为空")
                return {"symbol": symbol, "count": 0, "data": []}
            
            result = {
                "symbol": symbol,
                "count": len(data_list),
                "data": data_list
            }
            
            logger.debug(f"股票 {symbol} 财务摘要获取成功，共 {len(data_list)} 条记录")
            return result
            
        except Exception as e:
            logger.error(f"获取股票 {symbol} 财务摘要失败：{e}")
            return {"error": str(e), "symbol": symbol}