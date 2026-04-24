"""
数据查看服务（API 适配层）
调用 storage 和 collector 模块实现数据查看功能
"""
from typing import List, Dict, Any, Optional
from src.storage.database import Database
from src.storage.news_schema import init_database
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
        db = Database(self.config.database.path)
        db.connect()
        try:
            init_database(db)
        finally:
            db.close()
    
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
        db = Database(self.config.database.path)
        db.connect()
        
        try:
            # 构建查询条件
            conditions = []
            params = []
            
            if news_type:
                conditions.append("news_type = ?")
                params.append(news_type)
            
            if target_code:
                conditions.append("target_code = ?")
                params.append(target_code)
            
            if keyword:
                conditions.append("(title LIKE ? OR content LIKE ?)")
                params.extend([f"%{keyword}%", f"%{keyword}%"])
            
            where_clause = " AND ".join(conditions) if conditions else "1=1"
            
            # 查询总数
            count_sql = f"SELECT COUNT(*) FROM news WHERE {where_clause}"
            total = db.execute(count_sql, params).fetchone()[0]
            
            # 分页查询
            offset = (page - 1) * page_size
            sql = f"""
                SELECT id, title, content, source, url, publish_time, 
                       news_type, target_code, target_name, keywords,
                       summary, tags, sentiment_score, sentiment_label,
                       importance_score, created_at
                FROM news
                WHERE {where_clause}
                ORDER BY publish_time DESC
                LIMIT ? OFFSET ?
            """
            params.extend([page_size, offset])
            
            cursor = db.execute(sql, params)
            rows = cursor.fetchall()
            
            # 转换为字典列表
            columns = [description[0] for description in cursor.description]
            data = [dict(zip(columns, row)) for row in rows]
            
            return {
                "data": data,
                "total": total,
                "page": page,
                "page_size": page_size,
                "total_pages": (total + page_size - 1) // page_size
            }
        finally:
            db.close()
    
    def get_collection_log(
        self,
        page: int = 1,
        page_size: int = 20,
        status: Optional[str] = None,
        source: Optional[str] = None
    ) -> Dict[str, Any]:
        """查询采集日志"""
        db = Database(self.config.database.path)
        db.connect()
        
        try:
            # 构建查询条件
            conditions = []
            params = []
            
            if status:
                conditions.append("status = ?")
                params.append(status)
            
            if source:
                conditions.append("source = ?")
                params.append(source)
            
            where_clause = " AND ".join(conditions) if conditions else "1=1"
            
            # 查询总数
            count_sql = f"SELECT COUNT(*) FROM collection_log WHERE {where_clause}"
            total = db.execute(count_sql, params).fetchone()[0]
            
            # 分页查询
            offset = (page - 1) * page_size
            sql = f"""
                SELECT id, source, news_type, target_code,
                       total_count, new_count, duplicate_count, error_count,
                       start_time, end_time, created_at,
                       status, error_message
                FROM collection_log
                WHERE {where_clause}
                ORDER BY created_at DESC
                LIMIT ? OFFSET ?
            """
            params.extend([page_size, offset])
            
            cursor = db.execute(sql, params)
            rows = cursor.fetchall()
            
            columns = [description[0] for description in cursor.description]
            data = [dict(zip(columns, row)) for row in rows]
            
            return {
                "data": data,
                "total": total,
                "page": page,
                "page_size": page_size,
                "total_pages": (total + page_size - 1) // page_size
            }
        finally:
            db.close()
    
    def get_task_configs(
        self,
        page: int = 1,
        page_size: int = 20,
        enabled: Optional[bool] = None,
        task_type: Optional[str] = None
    ) -> Dict[str, Any]:
        """查询任务配置"""
        db = Database(self.config.database.path)
        db.connect()
        
        try:
            # 构建查询条件
            conditions = []
            params = []
            
            if enabled is not None:
                conditions.append("enabled = ?")
                params.append(1 if enabled else 0)
            
            if task_type:
                conditions.append("task_type = ?")
                params.append(task_type)
            
            where_clause = " AND ".join(conditions) if conditions else "1=1"
            
            # 查询总数
            count_sql = f"SELECT COUNT(*) FROM task_configs WHERE {where_clause}"
            total = db.execute(count_sql, params).fetchone()[0]
            
            # 分页查询
            offset = (page - 1) * page_size
            sql = f"""
                SELECT id, name, task_type, description,
                       target_code, target_name,
                       collection_interval, retry_times, retry_interval,
                       enabled, is_running,
                       last_run, next_run,
                       total_runs, success_runs, failed_runs, total_news,
                       created_at, updated_at, extra_params
                FROM task_configs
                WHERE {where_clause}
                ORDER BY created_at DESC
                LIMIT ? OFFSET ?
            """
            params.extend([page_size, offset])
            
            cursor = db.execute(sql, params)
            rows = cursor.fetchall()
            
            columns = [description[0] for description in cursor.description]
            data = [dict(zip(columns, row)) for row in rows]
            
            return {
                "data": data,
                "total": total,
                "page": page,
                "page_size": page_size,
                "total_pages": (total + page_size - 1) // page_size
            }
        finally:
            db.close()
    
    def get_system_config(self) -> Dict[str, Any]:
        """查询系统配置"""
        db = Database(self.config.database.path)
        db.connect()
        
        try:
            sql = "SELECT key, value, description, updated_at FROM config ORDER BY key"
            cursor = db.execute(sql)
            rows = cursor.fetchall()
            
            columns = [description[0] for description in cursor.description]
            data = [dict(zip(columns, row)) for row in rows]
            
            return {
                "data": data,
                "total": len(data)
            }
        finally:
            db.close()
