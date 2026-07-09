"""
Industry Tool
行业分析工具 - 提供行业板块数据获取与分析

基于 src.market_data.industry_data 模块封装
"""

from typing import Any, Dict

from ..base_tool import BaseTool
from ...market_data.industry_data import IndustryDataService

from src.monitor.logger import agent_logger as logger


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
            {},
            {"count": "行业数量", "data": "行业列表数据"}
        ),
        (
            "quote",
            "获取行业实时行情",
            "get_quote",
            {
                "industry_name": {"type": "string", "description": "行业名称（如 '银行'、'新能源'）"},
            },
            {"industry_name": "行业名称", "data": "行业行情数据"}
        ),
        (
            "fund_flow",
            "获取行业资金流向",
            "get_fund_flow",
            {
                "rank_type": {"type": "string", "enum": ["即时", "3 日排行", "5 日排行", "10 日排行", "20 日排行"], "description": "排行类型", "default": "即时"},
            },
            {"rank_type": "排行类型", "count": "行业数量", "data": "行业资金流向数据列表"}
        ),
        (
            "rank",
            "获取行业排行榜",
            "get_rank",
            {
                "rank_type": {"type": "string", "enum": ["rise", "fall", "volume", "turnover"], "description": "排行榜类型（rise=涨幅，fall=跌幅，volume=成交量，turnover=成交额）", "default": "rise"},
            },
            {"rank_type": "排行榜类型", "count": "行业数量", "data": "行业排行榜数据"}
        ),
        (
            "stock_industry",
            "查询股票所属行业",
            "get_stock_industry",
            {
                "symbol": {"type": "string", "description": "股票代码"},
            },
            {"symbol": "股票代码", "industry": "所属行业名称"}
        ),
        (
            "industry_stocks",
            "获取指定行业板块的成分股列表",
            "get_industry_stocks",
            {
                "industry_name": {"type": "string", "description": "行业名称（如 '半导体'、'银行'），需与板块排行中的名称一致"},
            },
            {"industry_name": "行业名称", "count": "股票数量", "stocks": "成分股列表（code/name/change_pct/price）"}
        ),
    ]
    
    def __init__(self):
        """初始化行业分析工具"""
        self.industry_service = IndustryDataService()
        super().__init__()
    
    def _initialize(self):
        """初始化工具"""
        logger.debug("IndustryTool 初始化完成")
    

    def get_list(self) -> Dict[str, Any]:
        """
        获取行业板块列表
        
        Returns:
            行业列表数据
        """
        try:
            logger.debug(f"获取行业列表")
            
            data_list = self.industry_service.get_industry_list()
            
            if not data_list:
                logger.warning("行业列表数据为空")
                return {"count": 0, "data": []}
            
            result = {
                "count": len(data_list),
                "data": data_list
            }
            
            logger.debug(f"行业列表获取成功，共 {len(data_list)} 个行业")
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
            logger.debug(f"获取行业 {industry_name} 行情")
            
            data_list = self.industry_service.get_industry_quote(industry_name)
            
            if not data_list:
                logger.warning(f"行业 {industry_name} 行情数据为空")
                return {"industry_name": industry_name, "data": []}
            
            result = {
                "industry_name": industry_name,
                "data": data_list
            }
            
            logger.debug(f"行业 {industry_name} 行情获取成功")
            return result
            
        except Exception as e:
            logger.error(f"获取行业 {industry_name} 行情失败：{e}")
            return {"error": str(e), "industry_name": industry_name}
    
    def get_fund_flow(self, rank_type: str = "即时") -> Dict[str, Any]:
        """
        获取行业资金流向
        
        Args:
            rank_type: 排行类型
                - "即时": 即时资金流
                - "3 日排行": 3 日资金流排行
                - "5 日排行": 5 日资金流排行
                - "10 日排行": 10 日资金流排行
                - "20 日排行": 20 日资金流排行
        
        Returns:
            行业资金流向数据
        """
        try:
            _valid = {"即时", "3 日排行", "5 日排行", "10 日排行", "20 日排行"}
            if rank_type not in _valid:
                logger.warning(f"未知 rank_type '{rank_type}'，回退为'即时'")
                rank_type = "即时"

            logger.debug(f"获取行业资金流向，类型：{rank_type}")

            data_list = self.industry_service.get_industry_fund_flow(rank_type)
            
            if not data_list:
                logger.warning(f"行业资金流数据为空")
                return {"rank_type": rank_type, "count": 0, "data": []}
            
            result = {
                "rank_type": rank_type,
                "count": len(data_list),
                "data": data_list
            }
            
            logger.debug(f"行业资金流向获取成功，共 {len(data_list)} 个行业")
            return result
            
        except Exception as e:
            logger.error(f"获取行业资金流向失败：{e}")
            return {"error": str(e), "rank_type": rank_type}
    
    def get_rank(self, rank_type: str = "rise") -> Dict[str, Any]:
        """
        获取行业排行榜
        
        Args:
            rank_type: 排行榜类型（rise=涨幅，fall=跌幅，volume=成交量，turnover=成交额）
        
        Returns:
            行业排行榜数据
        """
        try:
            logger.debug(f"获取行业排行榜，类型：{rank_type}")
            
            # 重试机制：最多重试 3 次
            max_retries = 3
            data_list = []
            for attempt in range(max_retries):
                try:
                    data_list = self.industry_service.get_industry_rank(rank_type)
                    if data_list:
                        break
                    else:
                        logger.warning(f"第 {attempt + 1} 次尝试获取行业排行榜（{rank_type}）数据为空")
                except Exception as retry_error:
                    if attempt < max_retries - 1:
                        logger.warning(f"第 {attempt + 1} 次尝试获取行业排行榜失败：{retry_error}，{max_retries - attempt - 1} 秒后重试...")
                        import time
                        time.sleep(max_retries - attempt)
                    else:
                        raise retry_error
            
            if not data_list:
                logger.warning(f"行业排行榜（{rank_type}）数据为空")
                return {
                    "rank_type": rank_type,
                    "count": 0,
                    "data": [],
                    "message": "行业排行榜数据暂时不可用，请稍后重试"
                }
            
            result = {
                "rank_type": rank_type,
                "count": len(data_list),
                "data": data_list
            }
            
            logger.debug(f"行业排行榜（{rank_type}）获取成功，共 {len(data_list)} 个行业")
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
            logger.debug(f"查询股票 {symbol} 所属行业")
            
            industry = self.industry_service.get_stock_industry(symbol)
            
            if not industry:
                logger.warning(f"股票 {symbol} 所属行业未找到")
                return {"symbol": symbol, "industry": None}
            
            result = {
                "symbol": symbol,
                "industry": industry
            }
            
            logger.debug(f"股票 {symbol} 所属行业：{industry}")
            return result
            
        except Exception as e:
            logger.error(f"查询股票 {symbol} 所属行业失败：{e}")
            return {"error": str(e), "symbol": symbol}

    def get_industry_stocks(self, industry_name: str) -> Dict[str, Any]:
        """获取指定行业板块的成分股列表。
        主接口：stock_board_industry_cons_em（完整成分股）
        备用接口：stock_zt_pool_strong_em 强势股池按行业过滤（主接口不可用时）
        """
        import akshare as ak
        from datetime import date as _date

        # 主接口（完整成分股）
        try:
            logger.debug(f"获取行业 {industry_name} 成分股（主接口）")
            df = ak.stock_board_industry_cons_em(symbol=industry_name)
            if df is not None and not df.empty:
                stocks = []
                for _, row in df.iterrows():
                    try:
                        stocks.append({
                            "code": str(row.get("代码", "")),
                            "name": str(row.get("名称", "")),
                            "price": float(row.get("最新价", 0) or 0),
                            "change_pct": float(row.get("涨跌幅", 0) or 0),
                        })
                    except Exception:
                        continue
                logger.debug(f"行业 {industry_name} 共 {len(stocks)} 只成分股")
                return {"industry_name": industry_name, "count": len(stocks), "stocks": stocks}
        except Exception as e:
            logger.warning(f"成分股主接口失败（{e}），切换备用接口")

        # 备用接口：从强势股池按行业过滤
        try:
            logger.debug(f"获取行业 {industry_name} 成分股（备用：强势股池）")
            today = _date.today().strftime('%Y%m%d')
            strong_df = ak.stock_zt_pool_strong_em(date=today)
            if strong_df is not None and not strong_df.empty:
                filtered = strong_df[strong_df['所属行业'].str.contains(industry_name[:4], na=False)]
                if filtered.empty:
                    # 宽松匹配：取行业名前2字
                    filtered = strong_df[strong_df['所属行业'].str.contains(industry_name[:2], na=False)]
                stocks = []
                for _, row in filtered.iterrows():
                    try:
                        stocks.append({
                            "code": str(row.get("代码", "")),
                            "name": str(row.get("名称", "")),
                            "price": float(row.get("最新价", 0) or 0),
                            "change_pct": float(row.get("涨跌幅", 0) or 0),
                        })
                    except Exception:
                        continue
                if stocks:
                    logger.info(f"行业 {industry_name} 从强势股池获取到 {len(stocks)} 只（备用）")
                    return {
                        "industry_name": industry_name,
                        "count": len(stocks),
                        "stocks": stocks,
                        "source": "strong_pool",
                        "note": "数据来自当日强势股池，非完整成分股",
                    }
        except Exception as e:
            logger.error(f"备用接口也失败：{e}")

        return {"error": f"无法获取行业 {industry_name} 的股票数据，主备接口均不可用", "industry_name": industry_name}