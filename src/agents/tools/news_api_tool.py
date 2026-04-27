"""
News API Tool
实时新闻查询工具 - 从外部数据源获取最新新闻

基于 src.collector 模块封装
"""

from typing import Any, Dict, List, Optional, Callable
import logging

from ..base_tool import BaseTool
from ...collector.collector import NewsCollector

logger = logging.getLogger(__name__)


class NewsAPITool(BaseTool):
    """
    实时新闻查询工具
    
    提供以下功能：
    - 获取个股最新新闻
    - 获取板块最新新闻
    - 获取市场最新新闻
    - 支持多个数据源（东方财富、新浪、同花顺）
    """
    
    name = "news_api"
    description = "从外部数据源获取实时新闻，包括个股新闻、板块新闻、市场新闻等"
    
    # 工具方法列表：(工具名, 功能描述, 实现方法名, 参数说明, 返回说明)
    tools = [
        (
            "stock_news",
            "获取个股最新新闻",
            "get_stock_news",
            {"symbol": "股票代码", "source": "数据源（eastmoney/sina/ths）", "limit": "返回数量限制"},
            {"symbol": "股票代码", "source": "数据源", "count": "新闻数量", "news": "新闻列表"}
        ),
        (
            "sector_news",
            "获取板块最新新闻",
            "get_sector_news",
            {"symbol": "板块代码或名称", "source": "数据源", "limit": "返回数量限制"},
            {"symbol": "板块代码", "source": "数据源", "count": "新闻数量", "news": "新闻列表"}
        ),
        (
            "market_news",
            "获取市场最新新闻",
            "get_market_news",
            {"source": "数据源（caixin/eastmoney_all/baidu_economic/cctv/futures）", "limit": "返回数量限制"},
            {"source": "数据源", "count": "新闻数量", "news": "新闻列表"}
        ),
        (
            "latest_news",
            "获取最新新闻（便捷方法，自动选择数据源）",
            "get_latest_news",
            {"symbol": "股票代码", "limit": "返回数量限制"},
            {"symbol": "股票代码", "count": "新闻数量", "news": "新闻列表"}
        ),
    ]
    
    def __init__(self, db_path: str = "data/speculator.db"):
        """初始化实时新闻查询工具"""
        self.collector = NewsCollector(db_path=db_path)
        super().__init__()
    
    def _initialize(self):
        """初始化工具"""
        logger.info("NewsAPITool 初始化完成")
    
    def get_tool_methods(self) -> Dict[str, Callable]:
        """获取工具方法字典"""
        return {
            "get_stock_news": self.get_stock_news,
            "get_sector_news": self.get_sector_news,
            "get_market_news": self.get_market_news,
            "get_latest_news": self.get_latest_news,
        }
    
    def get_stock_news(
        self,
        symbol: str,
        source: str = "eastmoney",
        limit: int = 20
    ) -> Dict[str, Any]:
        """
        获取个股最新新闻
        
        Args:
            symbol: 股票代码
            source: 数据源
            limit: 返回数量限制
        
        Returns:
            新闻列表
        """
        try:
            logger.info(f"获取股票 {symbol} 最新新闻，数据源：{source}")
            
            # 使用采集器采集新闻
            result = self.collector.collect_stock_news(
                stock_code=symbol,
                sources=[source]
            )
            
            # 从数据库查询刚采集的新闻
            news_list = self.collector.get_stock_news(symbol, days=1, limit=limit)
            
            logger.info(f"获取到 {len(news_list)} 条股票 {symbol} 新闻")
            return {
                "symbol": symbol,
                "source": source,
                "count": len(news_list),
                "news": news_list
            }
            
        except Exception as e:
            logger.error(f"获取股票 {symbol} 新闻失败：{e}")
            return {"error": str(e), "symbol": symbol}
    
    def get_sector_news(
        self,
        symbol: str,
        source: str = "eastmoney",
        limit: int = 20
    ) -> Dict[str, Any]:
        """
        获取板块最新新闻
        
        Args:
            symbol: 板块名称
            source: 数据源
            limit: 返回数量限制
        
        Returns:
            新闻列表
        """
        try:
            logger.info(f"获取板块 {symbol} 最新新闻，数据源：{source}")
            
            # 使用采集器采集新闻
            result = self.collector.collect_sector_news(
                sector_name=symbol,
                sources=[source]
            )
            
            # 从数据库查询刚采集的新闻
            news_list = self.collector.get_sector_news(symbol, days=1, limit=limit)
            
            logger.info(f"获取到 {len(news_list)} 条板块 {symbol} 新闻")
            return {
                "sector": symbol,
                "source": source,
                "count": len(news_list),
                "news": news_list
            }
            
        except Exception as e:
            logger.error(f"获取板块 {symbol} 新闻失败：{e}")
            return {"error": str(e), "sector": symbol}
    
    def get_market_news(
        self,
        source: str = "caixin",
        limit: int = 20
    ) -> Dict[str, Any]:
        """
        获取市场最新新闻
        
        Args:
            source: 数据源（caixin/eastmoney_all/baidu_economic/cctv/futures）
            limit: 返回数量限制
        
        Returns:
            新闻列表
        """
        try:
            logger.info(f"获取市场最新新闻，数据源：{source}")
            
            # 使用采集器采集新闻
            result = self.collector.collect_market_news(sources=[source])
            
            # 从数据库查询刚采集的新闻
            news_list = self.collector.get_market_news(days=1, limit=limit)
            
            logger.info(f"获取到 {len(news_list)} 条市场新闻")
            return {
                "source": source,
                "count": len(news_list),
                "news": news_list
            }
            
        except Exception as e:
            logger.error(f"获取市场新闻失败：{e}")
            return {"error": str(e)}
    
    def get_latest_news(self, symbol: str, limit: int = 10) -> Dict[str, Any]:
        """
        获取最新新闻（便捷方法，自动选择数据源）
        
        Args:
            symbol: 股票代码或板块名称
            limit: 返回数量限制
        
        Returns:
            新闻列表
        """
        try:
            logger.info(f"获取 {symbol} 最新新闻...")
            
            # 优先使用东方财富
            result = self.get_stock_news(symbol, source="eastmoney", limit=limit)
            
            # 如果失败，尝试新浪
            if "error" in result:
                logger.warning(f"东方财富获取失败，尝试新浪...")
                result = self.get_stock_news(symbol, source="sina", limit=limit)
            
            return result
            
        except Exception as e:
            logger.error(f"获取最新新闻失败：{e}")
            return {"error": str(e)}
