"""
Valuation Tool
估值分析工具 - 提供股票估值指标与 DCF 计算

基于 src.market_data.valuation_data 模块封装
"""

from typing import Any, Dict, List, Optional
from ._coerce import to_int
import pandas as pd

from ..base_tool import BaseTool
from ...market_data.valuation_data import ValuationDataService

from src.monitor.logger import agent_logger as logger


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
            "获取股票综合估值指标（PE/PB/PS/PEG）",
            "get_metrics",
            {
                "symbol": {"type": "string", "description": "股票代码"},
            },
            {"symbol": "股票代码", "data": "估值数据（pe/pe_ttm/pb/ps/peg/pcf）"}
        ),
        (
            "pe_percentile",
            "计算当前 PE 在历史中的分位点（默认 36 个月/3 年，返回汇总数值，不含原始列表）",
            "get_pe_percentile",
            {
                "symbol": {"type": "string", "description": "股票代码"},
                "months": {"type": "integer", "description": "历史月数（建议不低于 24）", "default": 36},
            },
            {"symbol": "股票代码", "months": "实际月数", "data": "分位点数据（current_pe/percentile/pe_min/pe_max/pe_median）", "analysis": "评级结论（valuation_level/suggestion）"}
        ),
        (
            "pe_history",
            "获取历史 PE 原始列表（默认 3 个月，数据量较大）",
            "get_pe_history",
            {
                "symbol": {"type": "string", "description": "股票代码"},
                "months": {"type": "integer", "description": "历史月数", "default": 3},
            },
            {"symbol": "股票代码", "months": "实际月数", "count": "数据条数", "data": "历史 PE 列表（数据日期/市盈率 TTM/市盈率）"}
        ),
        (
            "valuation_range",
            "获取估值区间与评级（默认 36 个月历史，返回汇总结论，不含原始列表）",
            "get_pe_valuation_range",
            {
                "symbol": {"type": "string", "description": "股票代码"},
                "months": {"type": "integer", "description": "历史月数", "default": 36},
            },
            {"symbol": "股票代码", "months": "实际月数", "data": "估值结论（current_pe/percentile/valuation_level/suggestion/pe_range）"}
        ),
        (
            "dividend_yield",
            "计算股票股息率（近 12 个月每股现金分红 / 当前股价 × 100%）。数据源：巨潮 stock_dividend_cninfo + 新浪最新收盘价。传入 current_price 可省一次接口调用",
            "get_dividend_yield",
            {
                "symbol": {"type": "string", "description": "股票代码"},
                "current_price": {"type": "number", "description": "当前股价（元），不传则自动拉最新收盘价", "default": None},
            },
            {
                "symbol": "股票代码",
                "dividend_yield_pct": "股息率（%）",
                "cash_per_share": "近 12 个月每股现金分红（元）",
                "current_price": "用于计算的股价",
                "dividend_count_12m": "近 12 个月现金分红笔数",
                "latest_ex_date": "最近一次除权日（YYYY-MM-DD）",
            }
        ),
    ]
    
    def __init__(self):
        """初始化估值分析工具"""
        self.valuation_service = ValuationDataService()
        super().__init__()
    
    def _initialize(self):
        """初始化工具"""
        logger.debug("ValuationTool 初始化完成")
    

    def get_metrics(self, symbol: str) -> Dict[str, Any]:
        """
        获取股票综合估值指标
        
        Args:
            symbol: 股票代码
        
        Returns:
            估值指标字典
        """
        try:
            logger.debug(f"获取股票 {symbol} 估值指标")
            
            valuation = self.valuation_service.get_stock_valuation(symbol)
            
            if not valuation:
                logger.warning(f"股票 {symbol} 估值指标为空")
                return {"symbol": symbol, "data": {}}
            
            result = {
                "symbol": symbol,
                "data": valuation
            }
            
            logger.debug(f"股票 {symbol} 估值指标获取成功")
            return result
            
        except Exception as e:
            logger.error(f"获取股票 {symbol} 估值指标失败：{e}")
            return {"error": str(e), "symbol": symbol}
    
    def get_pe_percentile(self, symbol: str, months: int = 36) -> Dict[str, Any]:
        """
        计算当前 PE 在历史中的分位点

        Args:
            symbol: 股票代码
            months: 历史月数
        
        Returns:
            PE 分位点数据
        """
        try:
            months = to_int(months) or months
            logger.debug(f"计算股票 {symbol} PE 分位点，月数：{months}")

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
            
            logger.debug(f"股票 {symbol} PE 分位点计算成功：{percentile.get('percentile') or 0:.2f}%")
            return result
            
        except Exception as e:
            logger.error(f"计算股票 {symbol} PE 分位点失败：{e}")
            return {"error": str(e), "symbol": symbol}
    
    def get_pe_history(self, symbol: str, months: int = 3) -> Dict[str, Any]:
        """
        获取历史 PE 数据
        
        Args:
            symbol: 股票代码
            months: 历史月数
        
        Returns:
            历史 PE 数据
        """
        try:
            months = to_int(months) or months
            logger.debug(f"获取股票 {symbol} 历史 PE，月数：{months}")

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
            
            logger.debug(f"股票 {symbol} 历史 PE 获取成功，共 {len(data_list)} 条记录")
            return result
            
        except Exception as e:
            logger.error(f"获取股票 {symbol} 历史 PE 失败：{e}")
            return {"error": str(e), "symbol": symbol}
    
    def get_pe_valuation_range(self, symbol: str, months: int = 36) -> Dict[str, Any]:
        """
        获取估值区间与评级
        
        Args:
            symbol: 股票代码
            months: 历史月数
        
        Returns:
            估值区间与评级
        """
        try:
            months = to_int(months) or months
            logger.debug(f"获取股票 {symbol} 估值区间, 月数：{months}")

            valuation_range = self.valuation_service.get_pe_valuation_range(symbol, months)
            
            if not valuation_range:
                logger.warning(f"股票 {symbol} 估值区间计算结果为空")
                return {"symbol": symbol, "months": months, "data": {}}
            
            result = {
                "symbol": symbol,
                "months": months,
                "data": valuation_range
            }
            
            logger.debug(f"股票 {symbol} 估值区间获取成功：{valuation_range.get('valuation_level', '未知')}")
            return result
            
        except Exception as e:
            logger.error(f"获取股票 {symbol} 估值区间失败：{e}")
            return {"error": str(e), "symbol": symbol}
    
    def get_dividend_yield(self, symbol: str, current_price: Optional[float] = None) -> Dict[str, Any]:
        """
        计算股票股息率（近 12 个月每股现金分红 / 当前股价 × 100%）。

        用于 8.1 打分表"股息率"档：
        - 股息率 > 7% → +2（强触发）
        - 5% < 股息率 ≤ 7% → +1（弱触发）
        - 其他 → 0

        Args:
            symbol: 股票代码
            current_price: 当前股价（元，可选）。传入可省一次接口调用

        Returns:
            股息率结果字典，含 dividend_yield_pct/cash_per_share/current_price/latest_ex_date 等
        """
        try:
            logger.debug(f"计算股票 {symbol} 股息率")
            result = self.valuation_service.get_dividend_yield(symbol, current_price=current_price)
            return result
        except Exception as e:
            logger.error(f"计算股票 {symbol} 股息率失败：{e}")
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
    
    def _analyze_pe_percentile(self, percentile: Dict[str, Any]) -> Dict[str, str]:
        """分析 PE 分位点，给出简单评价"""
        # PE ≤ 0（亏损股）或数据异常时，直接返回提示
        if percentile.get("pe_invalid") or percentile.get("percentile") is None:
            return {
                "valuation_level": "PE 不适用",
                "suggestion": percentile.get("reason", "PE ≤ 0，请改用 PB 或 PS 指标评估估值"),
            }

        pe_pct = float(percentile.get("percentile", 0))

        if pe_pct < 20:
            level, suggestion = "极度低估", "强烈关注"
        elif pe_pct < 40:
            level, suggestion = "低估", "关注"
        elif pe_pct < 60:
            level, suggestion = "合理", "持有"
        elif pe_pct < 80:
            level, suggestion = "高估", "谨慎"
        else:
            level, suggestion = "极度高估", "风险较高"

        return {"valuation_level": level, "suggestion": suggestion}
    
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
