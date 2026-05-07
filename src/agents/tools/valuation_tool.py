"""
Valuation Tool
估值分析工具 - 提供股票估值指标与 DCF 计算

基于 src.market_data.valuation_data 模块封装
"""

from typing import Any, Dict, List, Optional, Callable
import pandas as pd
import logging

from ..base_tool import BaseTool
from ...market_data.valuation_data import ValuationDataService

logger = logging.getLogger(__name__)


class ValuationTool(BaseTool):
    """
    估值分析工具
    
    提供以下功能：
    - 获取股票 PE/PB 估值指标
    - 获取历史 PE 数据与分位点
    - 计算 DCF 估值
    - 获取估值区间与评级
    - 计算格雷厄姆数
    - 股票与行业估值对比
    """
    
    name = "valuation"
    description = "获取股票估值数据，包括 PE/PB 指标、DCF 估值、历史分位点、格雷厄姆数等"
    
    # 工具方法列表：(工具名, 功能描述, 实现方法名, 参数说明, 返回说明)
    tools = [
        (
            "metrics",
            "获取股票综合估值指标",
            "get_metrics",
            {"symbol": "股票代码"},
            {"symbol": "股票代码", "pe": "市盈率", "pe_ttm": "市盈率 TTM", "pb": "市净率", "ps": "市销率", "peg": "PEG"}
        ),
        (
            "pe_percentile",
            "计算当前 PE 在历史中的分位点",
            "get_pe_percentile",
            {"symbol": "股票代码", "months": "历史月数（默认 1 个月）"},
            {"symbol": "股票代码", "current_pe": "当前 PE", "percentile": "历史分位点", "pe_min": "历史最低 PE", "pe_max": "历史最高 PE", "pe_median": "历史中位数 PE"}
        ),
        (
            "pe_history",
            "获取历史 PE 数据",
            "get_pe_history",
            {"symbol": "股票代码", "months": "历史月数（默认 1 个月）"},
            {"symbol": "股票代码", "count": "数据条数", "data": "历史 PE 数据列表"}
        ),
        (
            "valuation_range",
            "获取估值区间与评级",
            "get_pe_valuation_range",
            {"symbol": "股票代码", "method": "估值方法（pe/pb/ps）", "months": "历史月数（默认 60 个月）"},
            {"symbol": "股票代码", "current_pe": "当前 PE", "percentile": "历史分位点", "valuation_level": "估值水平", "suggestion": "操作建议"}
        ),
    ]
    
    def __init__(self):
        """初始化估值分析工具"""
        self.valuation_service = ValuationDataService()
        super().__init__()
    
    def _initialize(self):
        """初始化工具"""
        logger.info("ValuationTool 初始化完成")
    
    def get_tool_methods(self) -> Dict[str, Callable]:
        """获取工具方法字典"""
        return {
            "get_metrics": self.get_metrics,
            "get_pe_percentile": self.get_pe_percentile,
            "get_pe_history": self.get_pe_history,
            "get_pe_valuation_range": self.get_pe_valuation_range,
        }
    
    def get_metrics(self, symbol: str) -> Dict[str, Any]:
        """
        获取股票综合估值指标
        
        Args:
            symbol: 股票代码
        
        Returns:
            估值指标字典
        """
        try:
            logger.info(f"获取股票 {symbol} 估值指标")
            
            valuation = self.valuation_service.get_stock_valuation(symbol)
            
            if not valuation:
                logger.warning(f"股票 {symbol} 估值指标为空")
                return {"symbol": symbol, "data": {}}
            
            result = {
                "symbol": symbol,
                "data": valuation
            }
            
            logger.info(f"股票 {symbol} 估值指标获取成功")
            return result
            
        except Exception as e:
            logger.error(f"获取股票 {symbol} 估值指标失败：{e}")
            return {"error": str(e), "symbol": symbol}
    
    def get_pe_percentile(self, symbol: str, months: int = 60) -> Dict[str, Any]:
        """
        计算当前 PE 在历史中的分位点
        
        Args:
            symbol: 股票代码
            months: 历史月数（默认 60 个月=5 年）
        
        Returns:
            PE 分位点数据
        """
        try:
            logger.info(f"计算股票 {symbol} PE 分位点，月数：{months}")
            
            percentile = self.valuation_service.calculate_pe_percentile(symbol, months)
            
            if not percentile:
                logger.warning(f"股票 {symbol} PE 分位点计算结果为空")
                return {"symbol": symbol, "months": months, "data": {}}
            
            result = {
                "symbol": symbol,
                "months": months,
                "data": percentile,
                "analysis": self._analyze_pe_percentile(percentile)
            }
            
            logger.info(f"股票 {symbol} PE 分位点计算成功：{percentile.get('percentile', 0):.2f}%")
            return result
            
        except Exception as e:
            logger.error(f"计算股票 {symbol} PE 分位点失败：{e}")
            return {"error": str(e), "symbol": symbol}
    
    def get_pe_history(self, symbol: str, months: int = 60) -> Dict[str, Any]:
        """
        获取历史 PE 数据
        
        Args:
            symbol: 股票代码
            months: 历史月数（默认 60 个月=5 年）
        
        Returns:
            历史 PE 数据
        """
        try:
            logger.info(f"获取股票 {symbol} 历史 PE，月数：{months}")
            
            data_list = self.valuation_service.get_pe_history(symbol, months)
            
            if not data_list:
                logger.warning(f"股票 {symbol} 历史 PE 数据为空")
                return {"symbol": symbol, "months": months, "count": 0, "data": []}
            
            result = {
                "symbol": symbol,
                "months": months,
                "count": len(data_list),
                "data": data_list
            }
            
            logger.info(f"股票 {symbol} 历史 PE 获取成功，共 {len(data_list)} 条记录")
            return result
            
        except Exception as e:
            logger.error(f"获取股票 {symbol} 历史 PE 失败：{e}")
            return {"error": str(e), "symbol": symbol}
    
    def get_pe_valuation_range(self, symbol: str, method: str = "pe", months: int = 60) -> Dict[str, Any]:
        """
        获取估值区间与评级
        
        Args:
            symbol: 股票代码
            method: 估值方法（pe/pb/ps）
            months: 历史月数（默认 60 个月=5 年）
        
        Returns:
            估值区间与评级
        """
        try:
            logger.info(f"获取股票 {symbol} 估值区间，方法：{method}, 月数：{months}")
            
            valuation_range = self.valuation_service.get_pe_valuation_range(symbol, method, months)
            
            if not valuation_range:
                logger.warning(f"股票 {symbol} 估值区间计算结果为空")
                return {"symbol": symbol, "method": method, "months": months, "data": {}}
            
            result = {
                "symbol": symbol,
                "method": method,
                "months": months,
                "data": valuation_range
            }
            
            logger.info(f"股票 {symbol} 估值区间获取成功：{valuation_range.get('valuation_level', '未知')}")
            return result
            
        except Exception as e:
            logger.error(f"获取股票 {symbol} 估值区间失败：{e}")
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
    
    def _analyze_pe_percentile(self, percentile: Dict[str, float]) -> Dict[str, str]:
        """
        分析 PE 分位点，给出简单评价
        
        Args:
            percentile: PE 分位点字典
        
        Returns:
            分析评价
        """
        analysis = {}
        
        pe_percentile = percentile.get("percentile", 0)
        
        if pe_percentile < 20:
            analysis["valuation_level"] = "极度低估"
            analysis["suggestion"] = "强烈关注"
        elif pe_percentile < 40:
            analysis["valuation_level"] = "低估"
            analysis["suggestion"] = "关注"
        elif pe_percentile < 60:
            analysis["valuation_level"] = "合理"
            analysis["suggestion"] = "持有"
        elif pe_percentile < 80:
            analysis["valuation_level"] = "高估"
            analysis["suggestion"] = "谨慎"
        else:
            analysis["valuation_level"] = "极度高估"
            analysis["suggestion"] = "风险较高"
        
        return analysis
    
    def _analyze_valuation_comparison(self, comparison: Dict[str, Any]) -> Dict[str, str]:
        """
        分析估值对比，给出简单评价
        
        Args:
            comparison: 估值对比字典
        
        Returns:
            分析评价
        """
        analysis = {}
        
        pe_ratio = comparison.get("pe_ratio", 0)
        undervalued = comparison.get("undervalued", False)
        
        if undervalued:
            analysis["valuation_status"] = "相对低估"
            analysis["suggestion"] = "相对行业具有估值优势"
        else:
            if pe_ratio > 1.5:
                analysis["valuation_status"] = "显著高估"
                analysis["suggestion"] = "相对行业估值偏高"
            elif pe_ratio > 1.2:
                analysis["valuation_status"] = "略高估"
                analysis["suggestion"] = "相对行业估值略高"
            else:
                analysis["valuation_status"] = "接近行业平均"
                analysis["suggestion"] = "估值与行业基本一致"
        
        return analysis
