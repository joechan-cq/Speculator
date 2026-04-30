"""
数据查看服务（重构版 - SQLAlchemy）
"""
from typing import List, Dict, Any, Optional
from sqlalchemy import text, func, or_, and_
from src.storage.sqlalchemy_db import SQLAlchemyDatabase
from src.storage.task import CollectorTaskConfig
from src.collector.collect_task_config_service import TaskConfigService
from config import get_config


class DataViewerService:
    """数据查看服务（API 适配层）"""
    
    def __init__(self):
        self.config = get_config()
        # 初始化数据库表结构
        self._init_database()
    
    def _init_database(self):
        """初始化数据库表结构"""
        db = SQLAlchemyDatabase(self.config.database.path)
        # init_database 会自动创建表，无需手动操作
        # 如果需要手动初始化，可以在这里调用
    
    def get_tables(self) -> Dict[str, Any]:
        """获取所有可查看的表"""
        return {
            "tables": [
                {
                    "name": "news",
                    "label": "新闻数据",
                    "description": "采集的新闻数据"
                },
                {
                    "name": "collection_log",
                    "label": "采集日志",
                    "description": "采集任务执行日志"
                },
                {
                    "name": "task_configs",
                    "label": "任务配置",
                    "description": "采集任务配置信息"
                },
                {
                    "name": "config",
                    "label": "系统配置",
                    "description": "系统配置项"
                }
            ]
        }
    
    def get_news_data(
        self,
        page: int = 1,
        page_size: int = 20,
        news_type: Optional[str] = None,
        target_code: Optional[str] = None,
        keyword: Optional[str] = None
    ) -> Dict[str, Any]:
        """查询新闻数据"""
        db = SQLAlchemyDatabase(self.config.database.path)
        
        with db.engine.connect() as conn:
            # 构建查询条件
            conditions = ["1=1"]
            params = {}
            
            if news_type:
                conditions.append("news_type = :news_type")
                params['news_type'] = news_type
            
            if target_code:
                conditions.append("target_code = :target_code")
                params['target_code'] = target_code
            
            if keyword:
                conditions.append("(title LIKE :keyword1 OR content LIKE :keyword2)")
                params['keyword1'] = f"%{keyword}%"
                params['keyword2'] = f"%{keyword}%"
            
            where_clause = " AND ".join(conditions)
            
            # 查询总数
            count_sql = text(f"SELECT COUNT(*) FROM news WHERE {where_clause}")
            total = conn.execute(count_sql, params).scalar()
            
            # 分页查询
            offset = (page - 1) * page_size
            sql = text(f"""
                SELECT id, title, content, source, url, publish_time, 
                       news_type, target_code, target_name, keywords,
                       summary, tags, sentiment_score, sentiment_label,
                       importance_score, created_at
                FROM news
                WHERE {where_clause}
                ORDER BY publish_time DESC
                LIMIT :limit OFFSET :offset
            """)
            
            params['limit'] = page_size
            params['offset'] = offset
            
            result = conn.execute(sql, params)
            rows = result.fetchall()
            
            # 转换为字典列表
            columns = result.keys()
            data = [dict(zip(columns, row)) for row in rows]
        
        return {
            "data": data,
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": (total + page_size - 1) // page_size
        }
    
    def get_collection_log(
        self,
        page: int = 1,
        page_size: int = 20,
        status: Optional[str] = None,
        source: Optional[str] = None
    ) -> Dict[str, Any]:
        """查询采集日志"""
        from sqlalchemy import text
        
        db = SQLAlchemyDatabase(self.config.database.path)
        
        with db.engine.connect() as conn:
            # 构建查询条件
            conditions = ["1=1"]
            params = {}
            
            if status:
                conditions.append("status = :status")
                params['status'] = status
            
            if source:
                conditions.append("source = :source")
                params['source'] = source
            
            where_clause = " AND ".join(conditions)
            
            # 查询总数
            count_sql = text(f"SELECT COUNT(*) FROM collection_log WHERE {where_clause}")
            total = conn.execute(count_sql, params).scalar()
            
            # 分页查询
            offset = (page - 1) * page_size
            sql = text(f"""
                SELECT id, source, news_type, target_code,
                       total_count, new_count, duplicate_count, error_count,
                       start_time, end_time, created_at,
                       status, error_message
                FROM collection_log
                WHERE {where_clause}
                ORDER BY created_at DESC
                LIMIT :limit OFFSET :offset
            """)
            
            params['limit'] = page_size
            params['offset'] = offset
            
            result = conn.execute(sql, params)
            rows = result.fetchall()
            
            # 转换为字典列表
            columns = result.keys()
            data = [dict(zip(columns, row)) for row in rows]
        
        return {
            "data": data,
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": (total + page_size - 1) // page_size
        }
    
    def get_task_configs(
        self,
        page: int = 1,
        page_size: int = 20,
        enabled: Optional[bool] = None,
        task_type: Optional[str] = None
    ) -> Dict[str, Any]:
        """查询任务配置"""
        db = SQLAlchemyDatabase(self.config.database.path)
        
        with db.session_scope() as session:
            # 构建查询条件
            query = session.query(CollectorTaskConfig)
            
            conditions = []
            
            if enabled is not None:
                conditions.append(CollectorTaskConfig.enabled == enabled)
            
            if task_type:
                conditions.append(CollectorTaskConfig.task_type == task_type)
            
            if conditions:
                query = query.filter(and_(*conditions))
            
            # 查询总数
            total = query.count()
            
            # 分页查询
            offset = (page - 1) * page_size
            configs = query.order_by(CollectorTaskConfig.created_at.desc()).offset(offset).limit(page_size).all()
            
            # 转换为字典列表
            data = [config.to_dict() for config in configs]
        
        return {
            "data": data,
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": (total + page_size - 1) // page_size
        }
    
    def get_system_config(self) -> Dict[str, Any]:
        """查询系统配置"""
        from sqlalchemy import text
        
        db = SQLAlchemyDatabase(self.config.database.path)
        
        with db.engine.connect() as conn:
            sql = text("SELECT key, value, description, updated_at FROM config ORDER BY key")
            result = conn.execute(sql)
            rows = result.fetchall()
            
            # 转换为字典列表
            columns = result.keys()
            data = [dict(zip(columns, row)) for row in rows]
        
        return {
            "data": data,
            "total": len(data)
        }
