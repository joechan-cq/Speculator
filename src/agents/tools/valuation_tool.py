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
            {"symbol": "股票代码", "years": "历史年数（默认 5 年）"},
            {"symbol": "股票代码", "current_pe": "当前 PE", "percentile": "历史分位点", "pe_min": "历史最低 PE", "pe_max": "历史最高 PE", "pe_median": "历史中位数 PE"}
        ),
        (
            "pe_history",
            "获取历史 PE 数据",
            "get_pe_history",
            {"symbol": "股票代码", "years": "历史年数（默认 5 年）"},
            {"symbol": "股票代码", "count": "数据条数", "data": "历史 PE 数据列表"}
        ),
        (
            "valuation_range",
            "获取估值区间与评级",
            "get_valuation_range",
            {"symbol": "股票代码", "method": "估值方法（pe/pb/ps）"},
            {"symbol": "股票代码", "current_pe": "当前 PE", "percentile": "历史分位点", "valuation_level": "估值水平", "suggestion": "操作建议"}
        ),
        (
            "dcf",
            "计算 DCF 估值",
            "calculate_dcf",
            {"symbol": "股票代码", "free_cash_flow": "自由现金流（亿元）", "growth_rate": "预期增长率（默认 0.15）", "discount_rate": "折现率（默认 0.10）", "terminal_growth": "永续增长率（默认 0.03）", "shares_outstanding": "总股本（亿股，可选）", "projection_years": "预测年数（默认 5 年）"},
            {"symbol": "股票代码", "enterprise_value": "企业价值（亿元）", "value_per_share": "每股价值（元）", "assumptions": "假设参数"}
        ),
        (
            "graham_number",
            "计算格雷厄姆数（合理估值）",
            "calculate_graham_number",
            {"symbol": "股票代码", "eps": "每股收益（可选）", "bvps": "每股净资产（可选）"},
            {"symbol": "股票代码", "graham_number": "格雷厄姆数"}
        ),
        (
            "industry_comparison",
            "对比股票与行业估值",
            "get_industry_comparison",
            {"symbol": "股票代码", "industry_name": "行业名称"},
            {"symbol": "股票代码", "industry_name": "行业名称", "stock_pe": "股票 PE", "industry_pe": "行业 PE", "pe_ratio": "PE 比值", "undervalued": "是否低估"}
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
            "get_valuation_range": self.get_valuation_range,
            "calculate_dcf": self.calculate_dcf,
            "calculate_graham_number": self.calculate_graham_number,
            "get_industry_comparison": self.get_industry_comparison,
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
    
    def get_pe_percentile(self, symbol: str, years: int = 5) -> Dict[str, Any]:
        """
        计算当前 PE 在历史中的分位点
        
        Args:
            symbol: 股票代码
            years: 历史年数（默认 5 年）
        
        Returns:
            PE 分位点数据
        """
        try:
            logger.info(f"计算股票 {symbol} PE 分位点，年数：{years}")
            
            percentile = self.valuation_service.calculate_pe_percentile(symbol, years)
            
            if not percentile:
                logger.warning(f"股票 {symbol} PE 分位点计算结果为空")
                return {"symbol": symbol, "years": years, "data": {}}
            
            result = {
                "symbol": symbol,
                "years": years,
                "data": percentile,
                "analysis": self._analyze_pe_percentile(percentile)
            }
            
            logger.info(f"股票 {symbol} PE 分位点计算成功：{percentile.get('percentile', 0):.2f}%")
            return result
            
        except Exception as e:
            logger.error(f"计算股票 {symbol} PE 分位点失败：{e}")
            return {"error": str(e), "symbol": symbol}
    
    def get_pe_history(self, symbol: str, years: int = 5) -> Dict[str, Any]:
        """
        获取历史 PE 数据
        
        Args:
            symbol: 股票代码
            years: 历史年数（默认 5 年）
        
        Returns:
            历史 PE 数据
        """
        try:
            logger.info(f"获取股票 {symbol} 历史 PE，年数：{years}")
            
            df = self.valuation_service.get_pe_history(symbol, years)
            
            if df.empty:
                logger.warning(f"股票 {symbol} 历史 PE 数据为空")
                return {"symbol": symbol, "years": years, "count": 0, "data": []}
            
            # 转换为字典列表
            data = self._df_to_dict_list(df)
            
            result = {
                "symbol": symbol,
                "years": years,
                "count": len(data),
                "data": data
            }
            
            logger.info(f"股票 {symbol} 历史 PE 获取成功，共 {len(data)} 条记录")
            return result
            
        except Exception as e:
            logger.error(f"获取股票 {symbol} 历史 PE 失败：{e}")
            return {"error": str(e), "symbol": symbol}
    
    def get_valuation_range(self, symbol: str, method: str = "pe") -> Dict[str, Any]:
        """
        获取估值区间与评级
        
        Args:
            symbol: 股票代码
            method: 估值方法（pe/pb/ps）
        
        Returns:
            估值区间与评级
        """
        try:
            logger.info(f"获取股票 {symbol} 估值区间，方法：{method}")
            
            valuation_range = self.valuation_service.get_valuation_range(symbol, method)
            
            if not valuation_range:
                logger.warning(f"股票 {symbol} 估值区间计算结果为空")
                return {"symbol": symbol, "method": method, "data": {}}
            
            result = {
                "symbol": symbol,
                "method": method,
                "data": valuation_range
            }
            
            logger.info(f"股票 {symbol} 估值区间获取成功：{valuation_range.get('valuation_level', '未知')}")
            return result
            
        except Exception as e:
            logger.error(f"获取股票 {symbol} 估值区间失败：{e}")
            return {"error": str(e), "symbol": symbol}
    
    def calculate_dcf(
        self,
        symbol: str,
        free_cash_flow: float,
        growth_rate: float = 0.15,
        discount_rate: float = 0.10,
        terminal_growth: float = 0.03,
        shares_outstanding: Optional[float] = None,
        projection_years: int = 5
    ) -> Dict[str, Any]:
        """
        计算 DCF 估值
        
        Args:
            symbol: 股票代码
            free_cash_flow: 自由现金流（亿元）
            growth_rate: 预期增长率（默认 0.15）
            discount_rate: 折现率（默认 0.10）
            terminal_growth: 永续增长率（默认 0.03）
            shares_outstanding: 总股本（亿股，可选）
            projection_years: 预测年数（默认 5 年）
        
        Returns:
            DCF 估值结果
        """
        try:
            logger.info(f"计算股票 {symbol} DCF 估值")
            
            dcf_result = self.valuation_service.calculate_dcf(
                symbol=symbol,
                free_cash_flow=free_cash_flow,
                growth_rate=growth_rate,
                discount_rate=discount_rate,
                terminal_growth=terminal_growth,
                shares_outstanding=shares_outstanding,
                projection_years=projection_years
            )
            
            if not dcf_result:
                logger.warning(f"股票 {symbol} DCF 估值计算结果为空")
                return {"symbol": symbol, "data": {}}
            
            result = {
                "symbol": symbol,
                "data": dcf_result,
                "assumptions": {
                    "free_cash_flow": free_cash_flow,
                    "growth_rate": growth_rate,
                    "discount_rate": discount_rate,
                    "terminal_growth": terminal_growth,
                    "projection_years": projection_years
                }
            }
            
            logger.info(f"股票 {symbol} DCF 估值计算成功，企业价值：{dcf_result.get('enterprise_value', 0):.2f} 亿元")
            return result
            
        except Exception as e:
            logger.error(f"计算股票 {symbol} DCF 估值失败：{e}")
            return {"error": str(e), "symbol": symbol}
    
    def calculate_graham_number(
        self,
        symbol: str,
        eps: Optional[float] = None,
        bvps: Optional[float] = None
    ) -> Dict[str, Any]:
        """
        计算格雷厄姆数（合理估值）
        
        Args:
            symbol: 股票代码
            eps: 每股收益（可选）
            bvps: 每股净资产（可选）
        
        Returns:
            格雷厄姆数
        """
        try:
            logger.info(f"计算股票 {symbol} 格雷厄姆数")
            
            graham_number = self.valuation_service.calculate_graham_number(
                symbol=symbol,
                eps=eps,
                bvps=bvps
            )
            
            if graham_number is None:
                logger.warning(f"股票 {symbol} 格雷厄姆数计算结果为空")
                return {"symbol": symbol, "graham_number": None}
            
            result = {
                "symbol": symbol,
                "graham_number": graham_number,
                "inputs": {
                    "eps": eps,
                    "bvps": bvps
                }
            }
            
            logger.info(f"股票 {symbol} 格雷厄姆数：{graham_number:.2f}")
            return result
            
        except Exception as e:
            logger.error(f"计算股票 {symbol} 格雷厄姆数失败：{e}")
            return {"error": str(e), "symbol": symbol}
    
    def get_industry_comparison(self, symbol: str, industry_name: str) -> Dict[str, Any]:
        """
        对比股票与行业估值
        
        Args:
            symbol: 股票代码
            industry_name: 行业名称
        
        Returns:
            估值对比数据
        """
        try:
            logger.info(f"对比股票 {symbol} 与行业 {industry_name} 估值")
            
            comparison = self.valuation_service.compare_with_industry(
                symbol=symbol,
                industry_name=industry_name
            )
            
            if not comparison:
                logger.warning(f"股票 {symbol} 与行业 {industry_name} 估值对比结果为空")
                return {"symbol": symbol, "industry_name": industry_name, "data": {}}
            
            result = {
                "symbol": symbol,
                "industry_name": industry_name,
                "data": comparison,
                "analysis": self._analyze_valuation_comparison(comparison)
            }
            
            logger.info(f"股票 {symbol} 与行业 {industry_name} 估值对比成功")
            return result
            
        except Exception as e:
            logger.error(f"对比股票 {symbol} 与行业 {industry_name} 估值失败：{e}")
            return {"error": str(e), "symbol": symbol, "industry_name": industry_name}
    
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
