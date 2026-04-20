"""
新闻存储操作
"""
import json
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
        logger.info("数据库表结构初始化完成")
    
    def insert_news(self, news_list: List[NewsItem]) -> dict:
        """
        插入新闻数据
        
        Args:
            news_list: 新闻列表
            
        Returns:
            dict: 插入结果统计
        """
        if not news_list:
            logger.debug("新闻列表为空，跳过插入")
            return {'total': 0, 'inserted': 0, 'duplicate': 0}
        
        logger.debug(f"开始插入 {len(news_list)} 条新闻")
        
        cursor = self.db.get_connection().cursor()
        
        inserted = 0
        duplicate = 0
        
        for news in news_list:
            try:
                # 尝试插入
                sql = """
                    INSERT INTO news (
                        title, content, source, url, publish_time,
                        news_type, target_code, target_name, keywords,
                        summary, tags, sentiment_score, sentiment_label, importance_score,
                        raw_data, checksum
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """
                
                params = (
                    news.title,
                    news.content,
                    news.source,
                    news.url,
                    news.publish_time.isoformat() if news.publish_time else None,
                    news.news_type,
                    news.target_code,
                    news.target_name,
                    json.dumps(news.keywords, ensure_ascii=False),
                    news.summary,
                    json.dumps(news.tags, ensure_ascii=False) if news.tags else None,
                    news.sentiment_score,
                    news.sentiment_label,
                    news.importance_score,
                    json.dumps(news.raw_data, ensure_ascii=False) if news.raw_data else None,
                    news.checksum
                )
                
                cursor.execute(sql, params)
                inserted += 1
                
            except Exception as e:
                # 如果是唯一约束冲突，则是重复数据
                if 'UNIQUE constraint failed' in str(e):
                    duplicate += 1
                    logger.debug(f"新闻重复：{news.title[:50]}...")
                else:
                    logger.error(f"插入新闻失败：{e}")
                    raise
        
        self.db.get_connection().commit()
        
        logger.debug(f"插入完成：新增 {inserted} 条，重复 {duplicate} 条")
        
        return {
            'total': len(news_list),
            'inserted': inserted,
            'duplicate': duplicate
        }
    
    def query_by_stock(self, stock_code: str, days: int = 7, limit: int = 100) -> List[dict]:
        """
        查询股票新闻
        
        Args:
            stock_code: 股票代码
            days: 最近 N 天
            limit: 返回数量限制
            
        Returns:
            list: 新闻列表
        """
        sql = """
            SELECT * FROM news 
            WHERE target_code = ? 
            AND news_type = 'stock'
            AND publish_time >= datetime('now', '-{} days')
            ORDER BY publish_time DESC
            LIMIT ?
        """.format(days)
        
        results = self.db.fetchall(sql, (stock_code, limit))
        return [dict(row) for row in results]
    
    def query_by_sector(self, sector_name: str, days: int = 7, limit: int = 100) -> List[dict]:
        """
        查询板块新闻
        
        Args:
            sector_name: 板块名称
            days: 最近 N 天
            limit: 返回数量限制
            
        Returns:
            list: 新闻列表
        """
        sql = """
            SELECT * FROM news 
            WHERE target_code = ? 
            AND news_type = 'sector'
            AND publish_time >= datetime('now', '-{} days')
            ORDER BY publish_time DESC
            LIMIT ?
        """.format(days)
        
        results = self.db.fetchall(sql, (sector_name, limit))
        return [dict(row) for row in results]
    
    def query_market_news(self, days: int = 7, limit: int = 100) -> List[dict]:
        """
        查询市场新闻
        
        Args:
            days: 最近 N 天
            limit: 返回数量限制
            
        Returns:
            list: 新闻列表
        """
        sql = """
            SELECT * FROM news 
            WHERE news_type = 'market'
            AND publish_time >= datetime('now', '-{} days')
            ORDER BY publish_time DESC
            LIMIT ?
        """.format(days)
        
        results = self.db.fetchall(sql, (limit,))
        return [dict(row) for row in results]
    
    def get_total_count(self) -> int:
        """获取新闻总数"""
        sql = "SELECT COUNT(*) as count FROM news"
        result = self.db.fetchone(sql)
        return result['count'] if result else 0
    
    def get_today_count(self) -> int:
        """获取今日新闻数量"""
        sql = "SELECT COUNT(*) as count FROM news WHERE DATE(publish_time) = DATE('now')"
        result = self.db.fetchone(sql)
        return result['count'] if result else 0
    
    def log_collection(self, source: str, news_type: str, target_code: str, 
                      stats: dict, status: str = 'success', error_msg: str = None):
        """
        记录采集日志
        
        Args:
            source: 数据源
            news_type: 新闻类型
            target_code: 目标代码
            stats: 统计数据
            status: 状态
            error_msg: 错误信息
        """
        sql = """
            INSERT INTO collection_log (
                source, news_type, target_code,
                total_count, new_count, duplicate_count, error_count,
                status, error_message
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        
        params = (
            source,
            news_type,
            target_code,
            stats.get('total', 0),
            stats.get('inserted', 0),
            stats.get('duplicate', 0),
            stats.get('error', 0),
            status,
            error_msg
        )
        
        self.db.execute(sql, params)
