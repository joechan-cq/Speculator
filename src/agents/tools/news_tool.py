"""
News Tool（重构版 - SQLAlchemy ORM）
新闻查询工具 - 提供新闻数据的查询和检索

基于 src.storage 模块封装
"""

from typing import Any, Dict, Optional
from datetime import datetime, timedelta

from ..base_tool import BaseTool
from ...storage.sqlalchemy_db import get_database
from ...storage.task import News
from ...monitor.logger import get_agent_logger
from config import get_config

logger = get_agent_logger()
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
    

    def get_list(
        self,
        news_type: Optional[str] = None,
        target_code: Optional[str] = None,
        sentiment_label: Optional[str] = None,
        hours: int = 24,
        limit: int = 20
    ) -> Dict[str, Any]:
        """
        查询新闻列表（使用 SQLAlchemy ORM）
        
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
            
            db = get_database(config.database.path)
            
            with db.session_scope() as session:
                # 构建查询条件
                conditions = []
                
                # 添加筛选条件
                if news_type:
                    conditions.append(News.news_type == news_type)
                
                if target_code:
                    conditions.append(News.target_code == target_code)
                
                if sentiment_label:
                    conditions.append(News.sentiment_label == sentiment_label)
                
                if hours and hours > 0:
                    cutoff_time = datetime.now() - timedelta(hours=hours)
                    # 优先按发布时间过滤，publish_time 为空时回退到入库时间
                    from sqlalchemy import or_
                    conditions.append(
                        or_(
                            News.publish_time >= cutoff_time,
                            (News.publish_time.is_(None)) & (News.created_at >= cutoff_time),
                        )
                    )
                
                # 执行查询
                query = session.query(News)
                if conditions:
                    from sqlalchemy import and_
                    query = query.filter(and_(*conditions))
                
                query = query.order_by(News.created_at.desc()).limit(limit)
                news_items = query.all()
                
                # 转换为字典列表
                news_list = []
                for news in news_items:
                    keywords = news.keywords.split(',') if news.keywords is not None else []  # type: ignore[arg-type]
                    news_list.append({
                        "id": news.id,
                        "title": news.title,
                        "content": news.content,
                        "source": news.source,
                        "url": news.url,
                        "publish_time": news.publish_time,
                        "news_type": news.news_type,
                        "target_code": news.target_code,
                        "sentiment_label": news.sentiment_label,
                        "sentiment_score": news.sentiment_score,
                        "importance_score": news.importance_score,
                        "keywords": keywords,
                        "created_at": news.created_at
                    })
            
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
        查询单条新闻详情（使用 SQLAlchemy ORM）
        
        Args:
            news_id: 新闻 ID
        
        Returns:
            新闻详细信息
        """
        try:
            logger.info(f"查询新闻详情：ID={news_id}")
            
            db = get_database(config.database.path)
            
            with db.session_scope() as session:
                news = session.query(News).filter(News.id == news_id).first()
                
                if not news:
                    logger.warning(f"未找到新闻 ID={news_id}")
                    return {"error": f"未找到新闻 ID={news_id}"}
                
                keywords = news.keywords.split(',') if news.keywords is not None else []  # type: ignore[arg-type]
                tags = news.tags.split(',') if news.tags is not None else []  # type: ignore[arg-type]
                result_dict = {
                    "id": news.id,
                    "title": news.title,
                    "content": news.content,
                    "source": news.source,
                    "url": news.url,
                    "publish_time": news.publish_time,
                    "news_type": news.news_type,
                    "target_code": news.target_code,
                    "target_name": news.target_name,
                    "keywords": keywords,
                    "sentiment_label": news.sentiment_label,
                    "sentiment_score": news.sentiment_score,
                    "importance_score": news.importance_score,
                    "summary": news.summary,
                    "tags": tags,
                    "created_at": news.created_at,
                    "updated_at": news.updated_at
                }
            
            logger.info(f"新闻详情查询成功：{result_dict['title']}")
            return result_dict
            
        except Exception as e:
            logger.error(f"查询新闻详情失败：{e}")
            return {"error": str(e)}
    
    def get_sentiment(self, news_id: int) -> Dict[str, Any]:
        """
        查询新闻的情绪分析结果（使用 SQLAlchemy ORM）
        
        Args:
            news_id: 新闻 ID
        
        Returns:
            情绪分析结果
        """
        try:
            logger.info(f"查询新闻情绪分析结果：ID={news_id}")
            
            db = get_database(config.database.path)
            
            with db.session_scope() as session:
                news = session.query(News).filter(News.id == news_id).first()
                
                if not news:
                    logger.warning(f"未找到新闻 ID={news_id}")
                    return {"error": f"未找到新闻 ID={news_id}"}
                
                keywords = news.keywords.split(',') if news.keywords is not None else []  # type: ignore[arg-type]
                result_dict = {
                    "news_id": news.id,
                    "title": news.title,
                    "sentiment_label": news.sentiment_label or "未分析",
                    "sentiment_score": news.sentiment_score,
                    "importance_score": news.importance_score,
                    "keywords": keywords
                }
            
            logger.info(f"情绪分析结果查询成功：{result_dict['sentiment_label']} ({result_dict['sentiment_score']})")
            return result_dict
            
        except Exception as e:
            logger.error(f"查询情绪分析结果失败：{e}")
            return {"error": str(e)}
    
    def search_keyword(
        self,
        keyword: str,
        limit: int = 20
    ) -> Dict[str, Any]:
        """
        根据关键词搜索新闻（使用 SQLAlchemy ORM）
        
        Args:
            keyword: 搜索关键词
            limit: 返回数量限制
        
        Returns:
            新闻列表
        """
        try:
            logger.info(f"关键词搜索：{keyword}")
            
            db = get_database(config.database.path)
            
            with db.session_scope() as session:
                # 在标题、内容、关键词中搜索
                news_items = session.query(News).filter(
                    (News.title.like(f'%{keyword}%')) |
                    (News.content.like(f'%{keyword}%')) |
                    (News.keywords.like(f'%{keyword}%'))
                ).order_by(
                    News.created_at.desc()
                ).limit(limit).all()
                
                # 转换为字典列表
                news_list = []
                for news in news_items:
                    content = news.content
                    content_preview = content[:200] + "..." if content is not None and len(content) > 200 else content  # type: ignore[arg-type]
                    news_list.append({
                        "id": news.id,
                        "title": news.title,
                        "content": content_preview,
                        "source": news.source,
                        "url": news.url,
                        "publish_time": news.publish_time,
                        "news_type": news.news_type,
                        "target_code": news.target_code,
                        "sentiment_label": news.sentiment_label,
                        "sentiment_score": news.sentiment_score,
                        "created_at": news.created_at
                    })
            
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
        查询最近 N 小时的新闻（使用 SQLAlchemy ORM）
        
        Args:
            hours: 最近 N 小时
            limit: 返回数量限制
        
        Returns:
            新闻列表
        """
        try:
            logger.info(f"查询最近 {hours} 小时的新闻")
            
            db = get_database(config.database.path)
            
            with db.session_scope() as session:
                cutoff_time = datetime.now() - timedelta(hours=hours)

                from sqlalchemy import or_
                # 查询最近 N 小时的新闻（优先 publish_time，回退到 created_at）
                news_items = session.query(News).filter(
                    or_(
                        News.publish_time >= cutoff_time,
                        (News.publish_time.is_(None)) & (News.created_at >= cutoff_time),
                    )
                ).order_by(
                    News.created_at.desc()
                ).limit(limit).all()
                
                # 转换为字典列表
                news_list = []
                for news in news_items:
                    content = news.content
                    content_preview = content[:200] + "..." if content is not None and len(content) > 200 else content  # type: ignore[arg-type]
                    news_list.append({
                        "id": news.id,
                        "title": news.title,
                        "content": content_preview,
                        "source": news.source,
                        "url": news.url,
                        "publish_time": news.publish_time,
                        "news_type": news.news_type,
                        "target_code": news.target_code,
                        "sentiment_label": news.sentiment_label,
                        "sentiment_score": news.sentiment_score,
                        "importance_score": news.importance_score,
                        "created_at": news.created_at
                    })
            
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
