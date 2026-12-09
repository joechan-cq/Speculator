"""
新闻存储操作
"""
import json
from datetime import datetime
from typing import List, Optional
from src.storage import Database
from .news_models import NewsItem
from src.monitor import get_collector_logger

# 获取日志记录器
logger = get_collector_logger()


class NewsStorage:
    """新闻存储管理类"""
    
    def __init__(self, db: Database):
        """
        初始化
        
        Args:
            db: Database 实例
        """
        logger.debug("初始化 NewsStorage")
        self.db = db
    
    def init(self):
        """初始化数据库表"""
        from src.storage import get_schema
        logger.debug("初始化数据库表结构")
        self.db.init_schema(get_schema())
        logger.debug("数据库表结构初始化完成")
    
    def insert_news(self, news_list: List[NewsItem]) -> dict:
        """
        插入新闻数据（使用 SQLAlchemy ORM）
        
        Args:
            news_list: 新闻列表
            
        Returns:
            dict: 插入结果统计
        """
        if not news_list:
            logger.debug("新闻列表为空，跳过插入")
            return {'total': 0, 'inserted': 0, 'duplicate': 0}
        
        logger.debug(f"开始插入 {len(news_list)} 条新闻")
        
        from src.storage.sqlalchemy_db import get_database
        from src.storage.task import News
        
        db = get_database(str(self.db.db_path))
        
        inserted = 0
        duplicate = 0
        
        with db.session_scope() as session:
            for news in news_list:
                try:
                    # 检查是否已存在
                    existing = session.query(News).filter(
                        News.checksum == news.checksum
                    ).first()
                    
                    if existing:
                        duplicate += 1
                        logger.debug(f"新闻重复：{news.title[:50]}...")
                    else:
                        news_item = News(
                            title=news.title,
                            content=news.content,
                            source=news.source,
                            url=news.url,
                            publish_time=news.publish_time,
                            news_type=news.news_type,
                            target_code=news.target_code,
                            target_name=news.target_name,
                            keywords=json.dumps(news.keywords, ensure_ascii=False) if news.keywords else None,
                            summary=news.summary,
                            tags=json.dumps(news.tags, ensure_ascii=False) if news.tags else None,
                            sentiment_score=news.sentiment_score,
                            sentiment_label=news.sentiment_label,
                            importance_score=news.importance_score,
                            announcement_type=news.announcement_type or None,
                            importance_level=news.importance_level,
                            news_category=news.news_category,
                            raw_data=json.dumps(news.raw_data, ensure_ascii=False) if news.raw_data else None,
                            checksum=news.checksum
                        )
                        session.add(news_item)
                        inserted += 1
                        
                except Exception as e:
                    logger.error(f"插入新闻失败：{e}")
                    raise
        
        logger.debug(f"插入完成：新增 {inserted} 条，重复 {duplicate} 条")
        
        return {
            'total': len(news_list),
            'inserted': inserted,
            'duplicate': duplicate
        }
    
    def query_by_stock(self, stock_code: str, days: int = 7, limit: int = 100) -> List[dict]:
        """
        查询股票新闻（使用 SQLAlchemy ORM）
        
        Args:
            stock_code: 股票代码
            days: 最近 N 天
            limit: 返回数量限制
            
        Returns:
            list: 新闻列表
        """
        from datetime import timedelta
        from src.storage.sqlalchemy_db import get_database
        from src.storage.task import News
        
        db = get_database(str(self.db.db_path))
        cutoff_time = datetime.now() - timedelta(days=days)
        
        with db.session_scope() as session:
            news_items = session.query(News).filter(
                News.target_code == stock_code,
                News.news_type == 'stock',
                News.publish_time >= cutoff_time
            ).order_by(
                News.publish_time.desc()
            ).limit(limit).all()
            
            return [self._news_to_dict(news) for news in news_items]
    
    def _news_to_dict(self, news) -> dict:
        """将 ORM 对象转换为字典"""
        return {
            'id': news.id,
            'title': news.title,
            'content': news.content,
            'source': news.source,
            'url': news.url,
            'publish_time': news.publish_time,
            'news_type': news.news_type,
            'target_code': news.target_code,
            'target_name': news.target_name,
            'keywords': news.keywords,
            'sentiment_label': news.sentiment_label,
            'sentiment_score': news.sentiment_score,
            'importance_score': news.importance_score,
            'summary': news.summary,
            'tags': news.tags,
            'created_at': news.created_at,
            'updated_at': news.updated_at
        }
    
    def query_by_sector(self, sector_name: str, days: int = 7, limit: int = 100) -> List[dict]:
        """
        查询板块新闻（使用 SQLAlchemy ORM）
        
        Args:
            sector_name: 板块名称
            days: 最近 N 天
            limit: 返回数量限制
            
        Returns:
            list: 新闻列表
        """
        from datetime import timedelta
        from src.storage.sqlalchemy_db import get_database
        from src.storage.task import News
        
        db = get_database(str(self.db.db_path))
        cutoff_time = datetime.now() - timedelta(days=days)
        
        with db.session_scope() as session:
            news_items = session.query(News).filter(
                News.target_code == sector_name,
                News.news_type == 'sector',
                News.publish_time >= cutoff_time
            ).order_by(
                News.publish_time.desc()
            ).limit(limit).all()
            
            return [self._news_to_dict(news) for news in news_items]
    
    def query_market_news(self, days: int = 7, limit: int = 100) -> List[dict]:
        """
        查询市场新闻（使用 SQLAlchemy ORM）
        
        Args:
            days: 最近 N 天
            limit: 返回数量限制
            
        Returns:
            list: 新闻列表
        """
        from datetime import timedelta
        from src.storage.sqlalchemy_db import get_database
        from src.storage.task import News
        
        db = get_database(str(self.db.db_path))
        cutoff_time = datetime.now() - timedelta(days=days)
        
        with db.session_scope() as session:
            news_items = session.query(News).filter(
                News.news_type == 'market',
                News.publish_time >= cutoff_time
            ).order_by(
                News.publish_time.desc()
            ).limit(limit).all()
            
            return [self._news_to_dict(news) for news in news_items]
    
    def get_total_count(self) -> int:
        """获取新闻总数（使用 SQLAlchemy ORM）"""
        from src.storage.sqlalchemy_db import get_database
        from src.storage.task import News
        
        db = get_database(str(self.db.db_path))
        
        with db.session_scope() as session:
            return session.query(News).count()
    
    def get_today_count(self) -> int:
        """获取今日新闻数量（使用 SQLAlchemy ORM）"""
        from datetime import datetime
        from src.storage.sqlalchemy_db import get_database
        from src.storage.task import News
        
        db = get_database(str(self.db.db_path))
        today_start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        
        with db.session_scope() as session:
            return session.query(News).filter(
                News.publish_time >= today_start
            ).count()
    
    def save_collection_log(
        self,
        source: str,
        news_type: str,
        target_code: Optional[str],
        stats: dict,
        status: str,
        error_msg: Optional[str] = None
    ):
        """
        保存采集日志到数据库（使用 SQLAlchemy Core）
        
        Args:
            source: 数据源
            news_type: 新闻类型
            target_code: 目标代码
            stats: 统计信息
            status: 状态
            error_msg: 错误信息
        """
        from sqlalchemy import text
        from src.storage.sqlalchemy_db import get_database
        
        db = get_database(str(self.db.db_path))
        
        with db.engine.connect() as conn:
            sql = text("""
                INSERT INTO collection_log (
                    source, news_type, target_code,
                    total_count, new_count, duplicate_count, error_count,
                    status, error_message
                ) VALUES (
                    :source, :news_type, :target_code,
                    :total_count, :new_count, :duplicate_count, :error_count,
                    :status, :error_message
                )
            """)
            
            params = {
                'source': source,
                'news_type': news_type,
                'target_code': target_code,
                'total_count': stats.get('total', 0),
                'new_count': stats.get('inserted', 0),
                'duplicate_count': stats.get('duplicate', 0),
                'error_count': stats.get('error', 0),
                'status': status,
                'error_message': error_msg
            }
            
            conn.execute(sql, params)
            conn.commit()
