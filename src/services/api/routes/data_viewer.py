"""
数据查看 API 路由
"""
from fastapi import APIRouter, HTTPException, Query
from typing import List, Dict, Any, Optional
from src.storage.database import Database
from src.collector.task_config_service import TaskConfigService
from config import get_config

router = APIRouter(prefix="/data", tags=["数据查看"])

config = get_config()


@router.get("/tables")
async def get_tables():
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


@router.get("/news")
async def get_news_data(
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
    news_type: Optional[str] = Query(None, description="新闻类型"),
    target_code: Optional[str] = Query(None, description="目标代码"),
    keyword: Optional[str] = Query(None, description="关键词")
):
    """查询新闻数据"""
    try:
        db = Database(config.database.path)
        db.connect()
        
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
        
        db.close()
        
        return {
            "data": data,
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": (total + page_size - 1) // page_size
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/collection-log")
async def get_collection_log(
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
    status: Optional[str] = Query(None, description="状态"),
    source: Optional[str] = Query(None, description="数据源")
):
    """查询采集日志"""
    try:
        db = Database(config.database.path)
        db.connect()
        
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
        
        db.close()
        
        return {
            "data": data,
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": (total + page_size - 1) // page_size
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/task-configs")
async def get_task_configs(
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
    enabled: Optional[bool] = Query(None, description="是否启用"),
    task_type: Optional[str] = Query(None, description="任务类型")
):
    """查询任务配置"""
    try:
        db = Database(config.database.path)
        db.connect()
        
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
        
        db.close()
        
        return {
            "data": data,
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": (total + page_size - 1) // page_size
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/config")
async def get_system_config():
    """查询系统配置"""
    try:
        db = Database(config.database.path)
        db.connect()
        
        sql = "SELECT key, value, description, updated_at FROM config ORDER BY key"
        cursor = db.execute(sql)
        rows = cursor.fetchall()
        
        columns = [description[0] for description in cursor.description]
        data = [dict(zip(columns, row)) for row in rows]
        
        db.close()
        
        return {
            "data": data,
            "total": len(data)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
