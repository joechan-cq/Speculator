"""
Industry Tool
行业分析工具 - 提供行业板块数据获取与分析

基于 src.market_data.industry_data 模块封装
"""

from typing import Any, Dict, List, Callable
import pandas as pd
import logging

from ..base_tool import BaseTool
from ...market_data.industry_data import IndustryDataService

logger = logging.getLogger(__name__)


class IndustryTool(BaseTool):
    """
    行业分析工具
    
    提供以下功能：
    - 获取行业板块列表
    - 获取行业实时行情
    - 获取行业成分股
    - 获取行业市盈率
    - 获取行业资金流向
    - 获取行业排行榜
    - 查询股票所属行业
    - 行业对比分析
    """
    
    name = "industry"
    description = "获取行业板块数据，包括行业列表、行情、成分股、资金流向、排行榜等"
    
    # 工具方法列表：(工具名, 功能描述, 实现方法名, 参数说明, 返回说明)
    tools = [
        (
            "list",
            "获取行业板块列表",
            "get_list",
            {"industry_type": "行业分类标准（sw=申万，zjw=证监会）"},
            {"count": "行业数量", "data": "行业列表数据"}
        ),
        (
            "quote",
            "获取行业实时行情",
            "get_quote",
            {"industry_name": "行业名称（如 '银行'、'新能源'）"},
            {"industry_name": "行业名称", "data": "行业行情数据"}
        ),
        (
            "constituents",
            "获取行业成分股列表",
            "get_constituents",
            {"industry_name": "行业名称"},
            {"industry_name": "行业名称", "count": "成分股数量", "data": "成分股列表"}
        ),
        (
            "pe",
            "获取行业市盈率",
            "get_pe",
            {"industry_name": "行业名称"},
            {"industry_name": "行业名称", "data": "行业 PE/PB 数据"}
        ),
        (
            "fund_flow",
            "获取行业资金流向",
            "get_fund_flow",
            {"industry_name": "行业名称"},
            {"industry_name": "行业名称", "data": "行业资金流向数据"}
        ),
        (
            "rank",
            "获取行业排行榜",
            "get_rank",
            {"rank_type": "排行榜类型（rise=涨幅，fall=跌幅，volume=成交量，turnover=成交额）"},
            {"rank_type": "排行榜类型", "count": "行业数量", "data": "行业排行榜数据"}
        ),
        (
            "stock_industry",
            "查询股票所属行业",
            "get_stock_industry",
            {"symbol": "股票代码"},
            {"symbol": "股票代码", "industry": "所属行业名称"}
        ),
        (
            "comparison",
            "获取多个行业对比数据",
            "get_comparison",
            {"industry_names": "行业名称列表（JSON 数组）"},
            {"count": "对比行业数量", "data": "行业对比数据"}
        ),
    ]
    
    def __init__(self):
        """初始化行业分析工具"""
        self.industry_service = IndustryDataService()
        super().__init__()
    
    def _initialize(self):
        """初始化工具"""
        logger.info("IndustryTool 初始化完成")
    
    def get_tool_methods(self) -> Dict[str, Callable]:
        """获取工具方法字典"""
        return {
            "get_list": self.get_list,
            "get_quote": self.get_quote,
            "get_constituents": self.get_constituents,
            "get_pe": self.get_pe,
            "get_fund_flow": self.get_fund_flow,
            "get_rank": self.get_rank,
            "get_stock_industry": self.get_stock_industry,
            "get_comparison": self.get_comparison,
        }
    
    def get_list(self, industry_type: str = "sw") -> Dict[str, Any]:
        """
        获取行业板块列表
        
        Args:
            industry_type: 行业分类标准（sw=申万，zjw=证监会）
        
        Returns:
            行业列表数据
        """
        try:
            logger.info(f"获取行业列表，分类：{industry_type}")
            
            df = self.industry_service.get_industry_list(industry_type)
            
            if df.empty:
                logger.warning("行业列表数据为空")
                return {"count": 0, "data": []}
            
            # 转换为字典列表
            data = self._df_to_dict_list(df)
            
            result = {
                "industry_type": industry_type,
                "count": len(data),
                "data": data
            }
            
            logger.info(f"行业列表获取成功，共 {len(data)} 个行业")
            return result
            
        except Exception as e:
            logger.error(f"获取行业列表失败：{e}")
            return {"error": str(e)}
    
    def get_quote(self, industry_name: str) -> Dict[str, Any]:
        """
        获取行业实时行情
        
        Args:
            industry_name: 行业名称（如 '银行'、'新能源'）
        
        Returns:
            行业行情数据
        """
        try:
            logger.info(f"获取行业 {industry_name} 行情")
            
            df = self.industry_service.get_industry_quote(industry_name)
            
            if df.empty:
                logger.warning(f"行业 {industry_name} 行情数据为空")
                return {"industry_name": industry_name, "data": []}
            
            # 转换为字典列表
            data = self._df_to_dict_list(df)
            
            result = {
                "industry_name": industry_name,
                "data": data
            }
            
            logger.info(f"行业 {industry_name} 行情获取成功")
            return result
            
        except Exception as e:
            logger.error(f"获取行业 {industry_name} 行情失败：{e}")
            return {"error": str(e), "industry_name": industry_name}
    
    def get_constituents(self, industry_name: str) -> Dict[str, Any]:
        """
        获取行业成分股列表
        
        Args:
            industry_name: 行业名称
        
        Returns:
            成分股列表数据
        """
        try:
            logger.info(f"获取行业 {industry_name} 成分股")
            
            df = self.industry_service.get_industry_constituents(industry_name)
            
            if df.empty:
                logger.warning(f"行业 {industry_name} 成分股数据为空")
                return {"industry_name": industry_name, "count": 0, "data": []}
            
            # 转换为字典列表
            data = self._df_to_dict_list(df)
            
            result = {
                "industry_name": industry_name,
                "count": len(data),
                "data": data
            }
            
            logger.info(f"行业 {industry_name} 成分股获取成功，共 {len(data)} 只股票")
            return result
            
        except Exception as e:
            logger.error(f"获取行业 {industry_name} 成分股失败：{e}")
            return {"error": str(e), "industry_name": industry_name}
    
    def get_pe(self, industry_name: str) -> Dict[str, Any]:
        """
        获取行业市盈率
        
        Args:
            industry_name: 行业名称
        
        Returns:
            行业 PE/PB 数据
        """
        try:
            logger.info(f"获取行业 {industry_name} 市盈率")
            
            df = self.industry_service.get_industry_pe(industry_name)
            
            if df.empty:
                logger.warning(f"行业 {industry_name} PE 数据为空")
                return {"industry_name": industry_name, "data": []}
            
            # 转换为字典列表
            data = self._df_to_dict_list(df)
            
            result = {
                "industry_name": industry_name,
                "data": data
            }
            
            logger.info(f"行业 {industry_name} PE 获取成功")
            return result
            
        except Exception as e:
            logger.error(f"获取行业 {industry_name} PE 失败：{e}")
            return {"error": str(e), "industry_name": industry_name}
    
    def get_fund_flow(self, industry_name: str) -> Dict[str, Any]:
        """
        获取行业资金流向
        
        Args:
            industry_name: 行业名称
        
        Returns:
            行业资金流向数据
        """
        try:
            logger.info(f"获取行业 {industry_name} 资金流向")
            
            df = self.industry_service.get_industry_fund_flow(industry_name)
            
            if df.empty:
                logger.warning(f"行业 {industry_name} 资金流数据为空")
                return {"industry_name": industry_name, "data": []}
            
            # 转换为字典列表
            data = self._df_to_dict_list(df)
            
            result = {
                "industry_name": industry_name,
                "data": data
            }
            
            logger.info(f"行业 {industry_name} 资金流向获取成功")
            return result
            
        except Exception as e:
            logger.error(f"获取行业 {industry_name} 资金流向失败：{e}")
            return {"error": str(e), "industry_name": industry_name}
    
    def get_rank(self, rank_type: str = "rise") -> Dict[str, Any]:
        """
        获取行业排行榜
        
        Args:
            rank_type: 排行榜类型（rise=涨幅，fall=跌幅，volume=成交量，turnover=成交额）
        
        Returns:
            行业排行榜数据
        """
        try:
            logger.info(f"获取行业排行榜，类型：{rank_type}")
            
            # 重试机制：最多重试 3 次
            df = pd.DataFrame()
            max_retries = 3
            for attempt in range(max_retries):
                try:
                    df = self.industry_service.get_industry_rank(rank_type)
                    if df is not None and not df.empty:
                        break
                    else:
                        logger.warning(f"第 {attempt + 1} 次尝试获取行业排行榜（{rank_type}）数据为空")
                except Exception as retry_error:
                    if attempt < max_retries - 1:
                        logger.warning(f"第 {attempt + 1} 次尝试获取行业排行榜失败：{retry_error}，{max_retries - attempt - 1} 秒后重试...")
                        import time
                        time.sleep(max_retries - attempt)  # 递减等待时间
                    else:
                        raise retry_error
            
            if df.empty:
                logger.warning(f"行业排行榜（{rank_type}）数据为空")
                return {
                    "rank_type": rank_type,
                    "count": 0,
                    "data": [],
                    "message": "行业排行榜数据暂时不可用，请稍后重试"
                }
            
            # 转换为字典列表
            data = self._df_to_dict_list(df)
            
            result = {
                "rank_type": rank_type,
                "count": len(data),
                "data": data
            }
            
            logger.info(f"行业排行榜（{rank_type}）获取成功，共 {len(data)} 个行业")
            return result
            
        except Exception as e:
            logger.error(f"获取行业排行榜失败：{e}")
            return {
                "error": str(e),
                "rank_type": rank_type,
                "message": "获取行业排行榜失败，可能是数据源暂时不可用，请稍后重试"
            }
    
    def get_stock_industry(self, symbol: str) -> Dict[str, Any]:
        """
        查询股票所属行业
        
        Args:
            symbol: 股票代码
        
        Returns:
            所属行业名称
        """
        try:
            logger.info(f"查询股票 {symbol} 所属行业")
            
            industry = self.industry_service.get_stock_industry(symbol)
            
            if not industry:
                logger.warning(f"股票 {symbol} 所属行业未找到")
                return {"symbol": symbol, "industry": None}
            
            result = {
                "symbol": symbol,
                "industry": industry
            }
            
            logger.info(f"股票 {symbol} 所属行业：{industry}")
            return result
            
        except Exception as e:
            logger.error(f"查询股票 {symbol} 所属行业失败：{e}")
            return {"error": str(e), "symbol": symbol}
    
    def get_comparison(self, industry_names: List[str]) -> Dict[str, Any]:
        """
        获取多个行业对比数据
        
        Args:
            industry_names: 行业名称列表（JSON 数组）
        
        Returns:
            行业对比数据
        """
        try:
            logger.info(f"获取 {len(industry_names)} 个行业对比数据")
            
            df = self.industry_service.get_industry_comparison(industry_names)
            
            if df.empty:
                logger.warning("行业对比数据为空")
                return {"count": 0, "data": []}
            
            # 转换为字典列表
            data = self._df_to_dict_list(df)
            
            result = {
                "count": len(data),
                "data": data
            }
            
            logger.info(f"行业对比数据获取成功，共 {len(data)} 个行业")
            return result
            
        except Exception as e:
            logger.error(f"获取行业对比数据失败：{e}")
            return {"error": str(e)}
    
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
