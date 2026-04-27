"""
News Tool
新闻查询工具 - 提供新闻数据的查询和检索

基于 src.storage 模块封装
"""

from typing import Any, Dict, List, Optional, Callable
from datetime import datetime, timedelta
import logging

from ..base_tool import BaseTool
from ...storage.database import Database
from config import get_config

logger = logging.getLogger(__name__)
config = get_config()


class NewsTool(BaseTool):
    """
    新闻查询工具
    
    提供以下功能：
    - 查询新闻列表（按条件筛选）
    - 查询单条新闻详情
    - 查询新闻情绪分析结果
    - 查询关键词相关新闻
    - 查询特定时间范围的新闻
    """
    
    name = "news"
    description = "查询新闻数据，包括新闻列表、详情、情绪分析结果等"
    
    # 工具方法列表：(工具名, 功能描述, 实现方法名, 参数说明, 返回说明)
    tools = [
        (
            "list",
            "查询新闻列表",
            "get_list",
            {"news_type": "新闻类型", "target_code": "目标股票代码", "sentiment_label": "情绪标签（positive/neutral/negative）", "hours": "最近 N 小时", "limit": "返回数量限制"},
            {"count": "新闻数量", "news": "新闻列表"}
        ),
        (
            "detail",
            "查询单条新闻详情",
            "get_detail",
            {"news_id": "新闻 ID"},
            {"news_id": "新闻 ID", "title": "标题", "content": "内容", "source": "来源", "publish_time": "发布时间"}
        ),
        (
            "sentiment",
            "查询新闻的情绪分析结果",
            "get_sentiment",
            {"news_id": "新闻 ID"},
            {"news_id": "新闻 ID", "sentiment_label": "情绪标签", "sentiment_score": "情绪分数"}
        ),
        (
            "search_keyword",
            "根据关键词搜索新闻",
            "search_keyword",
            {"keyword": "搜索关键词", "limit": "返回数量限制"},
            {"count": "新闻数量", "news": "新闻列表"}
        ),
        (
            "recent",
            "查询最近 N 小时的新闻",
            "get_recent",
            {"hours": "最近 N 小时", "limit": "返回数量限制"},
            {"count": "新闻数量", "news": "新闻列表"}
        ),
        (
            "summary",
            "获取新闻摘要（便捷方法）",
            "get_summary",
            {"news_id": "新闻 ID"},
            {"news_id": "新闻 ID", "title": "标题", "source": "来源", "publish_time": "发布时间", "sentiment": "情绪分析结果"}
        ),
    ]
    
    def __init__(self):
        """初始化新闻查询工具"""
        super().__init__()
    
    def _initialize(self):
        """初始化工具"""
        logger.info("NewsTool 初始化完成")
    
    def get_tool_methods(self) -> Dict[str, Callable]:
        """获取工具方法字典"""
        return {
            "get_list": self.get_list,
            "get_detail": self.get_detail,
            "get_sentiment": self.get_sentiment,
            "search_keyword": self.search_keyword,
            "get_recent": self.get_recent,
            "get_summary": self.get_summary,
        }
    
    def get_list(
        self,
        news_type: Optional[str] = None,
        target_code: Optional[str] = None,
        sentiment_label: Optional[str] = None,
        hours: int = 24,
        limit: int = 20
    ) -> Dict[str, Any]:
        """
        查询新闻列表
        
        Args:
            news_type: 新闻类型
            target_code: 目标代码
            sentiment_label: 情绪标签
            hours: 最近 N 小时
            limit: 返回数量限制
        
        Returns:
            新闻列表
        """
        try:
            logger.info(f"查询新闻列表：type={news_type}, target={target_code}, sentiment={sentiment_label}, hours={hours}")
            
            db = Database(config.database.path)
            
            # 构建查询
            query = "SELECT id, title, content, source, url, publish_time, news_type, target_code, sentiment_label, sentiment_score, importance_score, keywords, created_at FROM news WHERE 1=1"
            params = {}
            
            # 添加筛选条件
            if news_type:
                query += " AND news_type = :news_type"
                params['news_type'] = news_type
            
            if target_code:
                query += " AND target_code = :target_code"
                params['target_code'] = target_code
            
            if sentiment_label:
                query += " AND sentiment_label = :sentiment_label"
                params['sentiment_label'] = sentiment_label
            
            if hours and hours > 0:
                cutoff_time = datetime.now() - timedelta(hours=hours)
                query += " AND created_at >= :cutoff_time"
                params['cutoff_time'] = cutoff_time.isoformat()
            
            query += " ORDER BY created_at DESC LIMIT :limit"
            params['limit'] = limit
            
            cursor = db.execute(query, params)
            rows = cursor.fetchall()
            
            # 转换为字典列表
            news_list = []
            for row in rows:
                news_list.append({
                    "id": row[0],
                    "title": row[1],
                    "content": row[2],
                    "source": row[3],
                    "url": row[4],
                    "publish_time": row[5],
                    "news_type": row[6],
                    "target_code": row[7],
                    "sentiment_label": row[8],
                    "sentiment_score": row[9],
                    "importance_score": row[10],
                    "keywords": row[11].split(',') if row[11] else [],
                    "created_at": row[12]
                })
            
            db.close()
            
            logger.info(f"查询到 {len(news_list)} 条新闻")
            return {
                "count": len(news_list),
                "news": news_list
            }
            
        except Exception as e:
            logger.error(f"查询新闻列表失败：{e}")
            return {"error": str(e)}
    
    def get_detail(self, news_id: int) -> Dict[str, Any]:
        """
        查询单条新闻详情
        
        Args:
            news_id: 新闻 ID
        
        Returns:
            新闻详细信息
        """
        try:
            logger.info(f"查询新闻详情：ID={news_id}")
            
            db = Database(config.database.path)
            
            query = """
                SELECT id, title, content, source, url, publish_time, 
                       news_type, target_code, target_name, keywords,
                       sentiment_label, sentiment_score, importance_score,
                       summary, tags, created_at, updated_at
                FROM news
                WHERE id = :news_id
            """
            
            cursor = db.execute(query, {'news_id': news_id})
            row = cursor.fetchone()
            
            if not row:
                db.close()
                logger.warning(f"未找到新闻 ID={news_id}")
                return {"error": f"未找到新闻 ID={news_id}"}
            
            result = {
                "id": row[0],
                "title": row[1],
                "content": row[2],
                "source": row[3],
                "url": row[4],
                "publish_time": row[5],
                "news_type": row[6],
                "target_code": row[7],
                "target_name": row[8],
                "keywords": row[9].split(',') if row[9] else [],
                "sentiment_label": row[10],
                "sentiment_score": row[11],
                "importance_score": row[12],
                "summary": row[13],
                "tags": row[14],
                "created_at": row[15],
                "updated_at": row[16]
            }
            
            db.close()
            
            logger.info(f"新闻详情查询成功：{result['title']}")
            return result
            
        except Exception as e:
            logger.error(f"查询新闻详情失败：{e}")
            return {"error": str(e)}
    
    def get_sentiment(self, news_id: int) -> Dict[str, Any]:
        """
        查询新闻的情绪分析结果
        
        Args:
            news_id: 新闻 ID
        
        Returns:
            情绪分析结果
        """
        try:
            logger.info(f"查询新闻情绪分析结果：ID={news_id}")
            
            db = Database(config.database.path)
            
            query = """
                SELECT id, title, sentiment_label, sentiment_score, importance_score, keywords
                FROM news
                WHERE id = :news_id
            """
            
            cursor = db.execute(query, {'news_id': news_id})
            row = cursor.fetchone()
            
            if not row:
                db.close()
                logger.warning(f"未找到新闻 ID={news_id}")
                return {"error": f"未找到新闻 ID={news_id}"}
            
            result = {
                "news_id": row[0],
                "title": row[1],
                "sentiment_label": row[2] or "未分析",
                "sentiment_score": row[3],
                "importance_score": row[4],
                "keywords": row[5].split(',') if row[5] else []
            }
            
            db.close()
            
            logger.info(f"情绪分析结果查询成功：{result['sentiment_label']} ({result['sentiment_score']})")
            return result
            
        except Exception as e:
            logger.error(f"查询情绪分析结果失败：{e}")
            return {"error": str(e)}
    
    def search_keyword(
        self,
        keyword: str,
        limit: int = 20
    ) -> Dict[str, Any]:
        """
        根据关键词搜索新闻
        
        Args:
            keyword: 搜索关键词
            limit: 返回数量限制
        
        Returns:
            新闻列表
        """
        try:
            logger.info(f"关键词搜索：{keyword}")
            
            db = Database(config.database.path)
            
            # 在标题、内容、关键词中搜索
            query = """
                SELECT id, title, content, source, url, publish_time, 
                       news_type, target_code, sentiment_label, sentiment_score, created_at
                FROM news
                WHERE title LIKE :keyword 
                   OR content LIKE :keyword 
                   OR keywords LIKE :keyword
                ORDER BY created_at DESC
                LIMIT :limit
            """
            
            params = {
                'keyword': f'%{keyword}%',
                'limit': limit
            }
            
            cursor = db.execute(query, params)
            rows = cursor.fetchall()
            
            # 转换为字典列表
            news_list = []
            for row in rows:
                news_list.append({
                    "id": row[0],
                    "title": row[1],
                    "content": row[2][:200] + "..." if row[2] and len(row[2]) > 200 else row[2],
                    "source": row[3],
                    "url": row[4],
                    "publish_time": row[5],
                    "news_type": row[6],
                    "target_code": row[7],
                    "sentiment_label": row[8],
                    "sentiment_score": row[9],
                    "created_at": row[10]
                })
            
            db.close()
            
            logger.info(f"关键词搜索完成：找到 {len(news_list)} 条新闻")
            return {
                "keyword": keyword,
                "count": len(news_list),
                "news": news_list
            }
            
        except Exception as e:
            logger.error(f"关键词搜索失败：{e}")
            return {"error": str(e)}
    
    def get_recent(
        self,
        hours: int = 24,
        limit: int = 20
    ) -> Dict[str, Any]:
        """
        查询最近 N 小时的新闻
        
        Args:
            hours: 最近 N 小时
            limit: 返回数量限制
        
        Returns:
            新闻列表
        """
        try:
            logger.info(f"查询最近 {hours} 小时的新闻")
            
            db = Database(config.database.path)
            
            cutoff_time = datetime.now() - timedelta(hours=hours)
            
            query = """
                SELECT id, title, content, source, url, publish_time, 
                       news_type, target_code, sentiment_label, sentiment_score, importance_score, created_at
                FROM news
                WHERE created_at >= :cutoff_time
                ORDER BY created_at DESC
                LIMIT :limit
            """
            
            params = {
                'cutoff_time': cutoff_time.isoformat(),
                'limit': limit
            }
            
            cursor = db.execute(query, params)
            rows = cursor.fetchall()
            
            # 转换为字典列表
            news_list = []
            for row in rows:
                news_list.append({
                    "id": row[0],
                    "title": row[1],
                    "content": row[2][:200] + "..." if row[2] and len(row[2]) > 200 else row[2],
                    "source": row[3],
                    "url": row[4],
                    "publish_time": row[5],
                    "news_type": row[6],
                    "target_code": row[7],
                    "sentiment_label": row[8],
                    "sentiment_score": row[9],
                    "importance_score": row[10],
                    "created_at": row[11]
                })
            
            db.close()
            
            logger.info(f"查询到 {len(news_list)} 条最近新闻")
            return {
                "hours": hours,
                "count": len(news_list),
                "news": news_list
            }
            
        except Exception as e:
            logger.error(f"查询最近新闻失败：{e}")
            return {"error": str(e)}
    
    def get_summary(self, news_id: int) -> Dict[str, Any]:
        """
        获取新闻摘要（便捷方法）
        
        Args:
            news_id: 新闻 ID
        
        Returns:
            新闻摘要（包含基本信息和情绪分析）
        """
        try:
            logger.info(f"获取新闻摘要：ID={news_id}")
            
            # 获取详情
            detail_result = self.get_detail(news_id)
            
            if "error" in detail_result:
                return detail_result
            
            # 获取情绪分析
            sentiment_result = self.get_sentiment(news_id)
            
            summary = {
                "news_id": news_id,
                "title": detail_result.get("title"),
                "source": detail_result.get("source"),
                "publish_time": detail_result.get("publish_time"),
                "news_type": detail_result.get("news_type"),
                "target_code": detail_result.get("target_code"),
                "sentiment": sentiment_result if "error" not in sentiment_result else None,
                "created_at": detail_result.get("created_at")
            }
            
            logger.info(f"新闻摘要获取成功：{summary['title']}")
            return summary
            
        except Exception as e:
            logger.error(f"获取新闻摘要失败：{e}")
            return {"error": str(e)}
