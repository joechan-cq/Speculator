"""
News API Tool
实时新闻查询工具 - 从外部数据源获取最新新闻

基于 akshare 模块封装
"""

from typing import Any, Dict, List, Optional
import logging

from ..base_tool import BaseTool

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
    
    def __init__(self):
        """初始化实时新闻查询工具"""
        super().__init__()
    
    def _initialize(self):
        """初始化工具"""
        logger.info("NewsAPITool 初始化完成")
    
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
            import akshare as ak
            
            logger.info(f"获取股票 {symbol} 最新新闻，数据源：{source}")
            
            # 根据数据源调用不同的 API
            if source == "eastmoney":
                df = ak.stock_news_em(symbol=symbol)
            elif source == "sina":
                df = ak.stock_news_sina(symbol=symbol)
            elif source == "ths":
                df = ak.stock_news_ths(symbol=symbol)
            else:
                return {"error": f"不支持的数据源：{source}"}
            
            if df.empty:
                logger.warning(f"未获取到股票 {symbol} 的新闻")
                return {"symbol": symbol, "source": source, "count": 0, "news": []}
            
            # 转换为字典列表
            news_list = self._df_to_news_list(df, limit)
            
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
            import akshare as ak
            
            logger.info(f"获取板块 {symbol} 最新新闻，数据源：{source}")
            
            # 板块新闻使用与个股相同的 API
            if source == "eastmoney":
                df = ak.stock_news_em(symbol=symbol)
            elif source == "sina":
                df = ak.stock_news_sina(symbol=symbol)
            elif source == "ths":
                df = ak.stock_news_ths(symbol=symbol)
            else:
                return {"error": f"不支持的数据源：{source}"}
            
            if df.empty:
                logger.warning(f"未获取到板块 {symbol} 的新闻")
                return {"sector": symbol, "source": source, "count": 0, "news": []}
            
            # 转换为字典列表
            news_list = self._df_to_news_list(df, limit)
            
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
        source: str = "eastmoney",
        limit: int = 20
    ) -> Dict[str, Any]:
        """
        获取市场最新新闻
        
        Args:
            source: 数据源
            limit: 返回数量限制
        
        Returns:
            新闻列表
        """
        try:
            import akshare as ak
            
            logger.info(f"获取市场最新新闻，数据源：{source}")
            
            # 市场新闻使用东方财富的宏观新闻 API
            if source == "eastmoney":
                df = ak.stock_news_em(symbol="沪深")
            elif source == "sina":
                df = ak.stock_news_sina(symbol="沪深")
            elif source == "ths":
                df = ak.stock_news_ths(symbol="沪深")
            else:
                return {"error": f"不支持的数据源：{source}"}
            
            if df.empty:
                logger.warning("未获取到市场新闻")
                return {"source": source, "count": 0, "news": []}
            
            # 转换为字典列表
            news_list = self._df_to_news_list(df, limit)
            
            logger.info(f"获取到 {len(news_list)} 条市场新闻")
            return {
                "source": source,
                "count": len(news_list),
                "news": news_list
            }
            
        except Exception as e:
            logger.error(f"获取市场新闻失败：{e}")
            return {"error": str(e)}
    
    def _df_to_news_list(self, df, limit: int = 20) -> List[Dict[str, Any]]:
        """
        将 DataFrame 转换为新闻列表
        
        Args:
            df: DataFrame
            limit: 返回数量限制
        
        Returns:
            新闻列表
        """
        try:
            news_list = []
            
            # 限制数量
            df = df.head(limit)
            
            for _, row in df.iterrows():
                news_item = {
                    "title": str(row.get("新闻标题", row.get("title", ""))),
                    "content": str(row.get("新闻内容", row.get("content", ""))),
                    "source": str(row.get("文章来源", row.get("source", ""))),
                    "url": str(row.get("新闻链接", row.get("url", ""))),
                    "publish_time": str(row.get("发布时间", row.get("publish_time", ""))),
                }
                news_list.append(news_item)
            
            return news_list
            
        except Exception as e:
            logger.error(f"DataFrame 转换失败：{e}")
            return []
    
    def validate_params(self, **kwargs) -> bool:
        """
        验证参数
        
        Args:
            **kwargs: 待验证的参数
        
        Returns:
            参数是否有效
        """
        # 默认实现
        return True
    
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
