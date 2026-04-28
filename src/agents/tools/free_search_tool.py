"""
Free Search Engine Tool
免费搜索引擎工具 - 无需 API Key

使用 DuckDuckGo HTML 解析进行网页搜索

优点：
- 完全免费
- 无需 API Key
- 无需注册

缺点：
- 稳定性不如付费 API
- 解析 HTML 可能随网站更新而失效
"""

from typing import Any, Dict, List, Optional, Callable
import logging
from datetime import datetime
import re

logger = logging.getLogger(__name__)

try:
    import requests
    from bs4 import BeautifulSoup
    REQUESTS_AVAILABLE = True
except ImportError:
    REQUESTS_AVAILABLE = False
    logger.warning("requests 或 beautifulsoup4 库未安装，免费搜索功能将不可用")
    logger.warning("请安装：pip install requests beautifulsoup4")


class FreeSearchEngineTool:
    """
    免费搜索引擎工具（无需 API Key）
    
    使用 DuckDuckGo 进行网页搜索
    """
    
    name = "free_search"
    description = "免费搜索引擎，无需 API Key，可搜索网页内容获取实时信息"
    
    # 工具方法列表
    tools = [
        (
            "search",
            "搜索网页内容（使用 DuckDuckGo）",
            "search",
            {
                "query": "搜索关键词",
                "count": "返回结果数量（1-20，默认 10）"
            },
            {
                "query": "搜索关键词",
                "count": "返回结果数量",
                "results": "搜索结果列表（标题、链接、摘要）",
                "search_time": "搜索耗时（秒）"
            }
        ),
    ]
    
    # DuckDuckGo 搜索 URL
    DUCKDUCKGO_URL = "https://html.duckduckgo.com/html/"
    
    def __init__(
        self,
        timeout: int = 10,
        max_retries: int = 2
    ):
        """
        初始化免费搜索引擎工具
        
        Args:
            timeout: 请求超时时间（秒）
            max_retries: 最大重试次数
        """
        self.timeout = timeout
        self.max_retries = max_retries
        
        # User-Agent（模拟浏览器）
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
        }
        
        self._initialize()
    
    def _initialize(self):
        """初始化工具"""
        if not REQUESTS_AVAILABLE:
            logger.error("FreeSearchEngineTool 初始化失败：缺少必要的库")
        else:
            logger.info(f"FreeSearchEngineTool 初始化完成")
    
    def get_tool_methods(self) -> Dict[str, Callable]:
        """获取工具方法字典"""
        return {
            "search": self.search,
        }
    
    # ========== DuckDuckGo 搜索 ==========
    
    def search(
        self,
        query: str,
        count: int = 10
    ) -> Dict[str, Any]:
        """
        使用 DuckDuckGo 搜索网页
        
        Args:
            query: 搜索关键词
            count: 返回结果数量（1-20）
        
        Returns:
            搜索结果字典
        
        Examples:
            >>> search("Python 编程教程", count=5)
            >>> search("今天是什么日期")
        """
        if not REQUESTS_AVAILABLE:
            return {"error": "requests 或 beautifulsoup4 库未安装"}
        
        start_time = datetime.now()
        
        # 构建请求参数
        params = {
            "q": query,
            "kl": "cn-zh",  # 中文地区
        }
        
        try:
            logger.info(f"DuckDuckGo 搜索：{query}")
            
            # 发送 POST 请求（DuckDuckGo HTML 接口需要 POST）
            response = requests.post(
                self.DUCKDUCKGO_URL,
                params=params,
                headers=self.headers,
                timeout=self.timeout
            )
            response.raise_for_status()
            
            # 解析 HTML
            results = self._parse_duckduckgo_html(response.text, count)
            
            search_time = (datetime.now() - start_time).total_seconds()
            
            logger.info(f"DuckDuckGo 搜索完成：{len(results)} 条结果")
            
            return {
                "query": query,
                "count": len(results),
                "source": "DuckDuckGo",
                "results": results,
                "search_time": search_time
            }
            
        except requests.exceptions.Timeout:
            logger.error(f"搜索超时：{query}")
            return {"error": f"搜索超时，请重试", "query": query}
        except requests.exceptions.RequestException as e:
            logger.error(f"搜索失败：{query}, 错误：{e}")
            return {"error": f"搜索失败：{str(e)}", "query": query}
        except Exception as e:
            logger.error(f"解析结果失败：{e}")
            return {"error": f"解析结果失败：{str(e)}", "query": query}
    
    def _parse_duckduckgo_html(self, html: str, count: int) -> List[Dict[str, str]]:
        """
        解析 DuckDuckGo HTML 结果
        
        Args:
            html: HTML 内容
            count: 最大结果数量
        
        Returns:
            结果列表
        """
        results = []
        
        try:
            soup = BeautifulSoup(html, 'html.parser')
            
            # DuckDuckGo 结果在 .result 类中
            result_divs = soup.find_all('div', class_='result', limit=count)
            
            for div in result_divs:
                # 提取标题
                title_elem = div.find('a', class_='result__a')
                title = title_elem.get_text(strip=True) if title_elem else ""
                
                # 提取链接
                url = title_elem.get('href') if title_elem else ""
                
                # 提取摘要
                snippet_elem = div.find('a', class_='result__snippet')
                snippet = snippet_elem.get_text(strip=True) if snippet_elem else ""
                
                # 清理摘要（去除 HTML 标签）
                snippet = re.sub(r'<[^>]+>', '', snippet)
                
                if title and url:
                    results.append({
                        "title": title,
                        "url": url,
                        "snippet": snippet,
                    })
            
        except Exception as e:
            logger.error(f"解析 DuckDuckGo HTML 失败：{e}")
        
        return results


# 便捷函数
def search(query: str, count: int = 10) -> Dict[str, Any]:
    """搜索网页"""
    tool = FreeSearchEngineTool()
    return tool.search(query, count)
