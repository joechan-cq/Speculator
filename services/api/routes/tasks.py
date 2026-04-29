"""
任务管理 API 路由
提供通用任务管理接口
"""
from fastapi import APIRouter, HTTPException
from typing import List, Dict, Any
from datetime import datetime
import json
import redis

from src.tasks.registry import task_registry
from src.tasks.base_task import TaskStatus, TaskType
from src.storage.database import Database
from config import get_config

config = get_config()

router = APIRouter(prefix="/tasks", tags=["任务管理"])

redis_client = redis.Redis(host='localhost', port=6379, db=2, decode_responses=True)


@router.get("/list", response_model=List[Dict[str, Any]])
async def get_all_tasks():
    """
    获取所有任务（用于展示）
    
    直接从数据库查询，确保与任务配置页面数据一致
    
    Returns:
        List[Dict]: 任务列表
    """
    result = []
    
    # 从数据库查询情绪分析任务
    db = Database(config.database.path)
    
    sentiment_query = """
        SELECT id, name, description, task_type,
               time_range_hours, batch_size, cron_expression,
               enabled, total_runs, success_runs, failed_runs,
               last_run, next_run, total_analyzed
        FROM sentiment_task_config
        WHERE (is_deleted = FALSE OR is_deleted IS NULL)
    """
    
    cursor = db.execute(sentiment_query, {})
    for row in cursor.fetchall():
        task_dict = {
            'task_id': row[0],
            'name': row[1],
            'description': row[2],
            'task_type': 'sentiment',
            'time_range_hours': row[4],
            'batch_size': row[5],
            'cron_expression': row[6],
            'enabled': bool(row[7]),
            'total_runs': row[8] or 0,
            'success_runs': row[9] or 0,
            'failed_runs': row[10] or 0,
            'last_run': row[11],
            'next_run': row[12],
            'next_run_time': row[12],
            'total_analyzed': row[13] or 0,
            'cron_expression': row[6],
        }
        
        # 从 Redis 获取实时运行状态
        try:
            redis_key = f"task:status:{task_dict['task_id']}"
            redis_data = redis_client.get(redis_key)
            if redis_data:
                status_info = json.loads(redis_data)
                redis_status = status_info.get('status', 'pending')
                # 如果任务已禁用，强制显示为 stopped
                if not task_dict['enabled']:
                    task_dict['status'] = 'stopped'
                    task_dict['is_running'] = False
                else:
                    task_dict['status'] = redis_status
                    task_dict['is_running'] = redis_status == 'running'
                task_dict['celery_task_id'] = status_info.get('celery_task_id')
            else:
                # 如果任务已禁用，显示为 stopped
                if not task_dict['enabled']:
                    task_dict['status'] = 'stopped'
                    task_dict['is_running'] = False
                else:
                    task_dict['status'] = 'pending'
                    task_dict['is_running'] = False
        except Exception:
            if not task_dict['enabled']:
                task_dict['status'] = 'stopped'
                task_dict['is_running'] = False
            else:
                task_dict['status'] = 'pending'
                task_dict['is_running'] = False
        
        result.append(task_dict)
    
    # 从数据库查询采集任务
    collector_query = """
        SELECT id, name, description, task_type, target, target_code,
               data_sources, collection_interval, cron_expression,
               enabled, total_runs, success_runs, failed_runs,
               last_run, next_run, total_collected
        FROM collector_task_config
        WHERE (is_deleted = FALSE OR is_deleted IS NULL)
    """
    
    cursor = db.execute(collector_query, {})
    for row in cursor.fetchall():
        task_dict = {
            'task_id': row[0],
            'name': row[1],
            'description': row[2],
            'task_type': 'collector',
            'collector_task_type': row[3],
            'target': row[4],
            'target_code': row[5],
            'data_sources': row[6],
            'collection_interval': row[7],
            'cron_expression': row[8],
            'enabled': bool(row[9]),
            'total_runs': row[10] or 0,
            'success_runs': row[11] or 0,
            'failed_runs': row[12] or 0,
            'last_run': row[13],
            'next_run': row[14],
            'next_run_time': row[14],
            'total_collected': row[15] or 0,
            'cron_expression': row[8],
        }
        
        # 从 Redis 获取实时运行状态
        try:
            redis_key = f"task:status:{task_dict['task_id']}"
            redis_data = redis_client.get(redis_key)
            if redis_data:
                status_info = json.loads(redis_data)
                redis_status = status_info.get('status', 'pending')
                # 如果任务已禁用，强制显示为 stopped
                if not task_dict['enabled']:
                    task_dict['status'] = 'stopped'
                    task_dict['is_running'] = False
                else:
                    task_dict['status'] = redis_status
                    task_dict['is_running'] = redis_status == 'running'
                task_dict['celery_task_id'] = status_info.get('celery_task_id')
            else:
                # 如果任务已禁用，显示为 stopped
                if not task_dict['enabled']:
                    task_dict['status'] = 'stopped'
                    task_dict['is_running'] = False
                else:
                    task_dict['status'] = 'pending'
                    task_dict['is_running'] = False
        except Exception:
            if not task_dict['enabled']:
                task_dict['status'] = 'stopped'
                task_dict['is_running'] = False
            else:
                task_dict['status'] = 'pending'
                task_dict['is_running'] = False
        
        result.append(task_dict)
    
    db.close()
    return result


@router.get("/{task_id}", response_model=Dict[str, Any])
async def get_task(task_id: str):
    """
    获取单个任务详情
    
    Args:
        task_id: 任务 ID
        
    Returns:
        Dict: 任务详情
    """
    task = task_registry.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    
    return task.to_dict()


@router.post("/{task_id}/start")
async def start_task(task_id: str):
    """
    启动任务（通过 Celery）
    
    Args:
        task_id: 任务 ID
    """
    task = task_registry.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    
    if not task.enabled:
        raise HTTPException(status_code=400, detail="任务已禁用")
    
    # 从 Redis 检查实时状态
    try:
        redis_key = f"task:status:{task.task_id}"
        redis_data = redis_client.get(redis_key)
        if redis_data:
            status_info = json.loads(redis_data)
            if status_info.get('status') == 'running':
                raise HTTPException(status_code=400, detail="任务正在执行中")
    except json.JSONDecodeError:
        pass
    
    # 根据任务类型提交到 Celery
    if task.task_type == TaskType.SENTIMENT:
        from src.sentiment.sentiment_task_scheduler import execute_sentiment_task
        celery_task = execute_sentiment_task.apply_async(
            args=[
                task.task_id,
                task.name,
                task.time_range_hours,
                task.batch_size,
                task.cron_expression
            ],
            queue='sentiment'
        )
    elif task.task_type == TaskType.COLLECTOR:
        from src.collector.collect_task_scheduler import run_task_by_config
        run_task_by_config(task)
    else:
        raise HTTPException(status_code=400, detail=f"不支持的任务类型：{task.task_type.value}")
    
    return {'success': True, 'message': '任务已提交到 Celery 队列'}


@router.post("/{task_id}/stop")
async def stop_task(task_id: str):
    """
    停止任务
    
    Args:
        task_id: 任务 ID
    """
    task = task_registry.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    
    # 从 Redis 获取 Celery Task ID 并撤销
    try:
        redis_key = f"task:status:{task.task_id}"
        redis_data = redis_client.get(redis_key)
        if redis_data:
            status_info = json.loads(redis_data)
            celery_task_id = status_info.get('celery_task_id')
            if celery_task_id:
                from services.celery_config import celery_app
                celery_app.control.revoke(celery_task_id, terminate=True, signal='SIGTERM')
            
            # 更新状态
            status_info['status'] = 'pending'
            redis_client.setex(
                redis_key,
                3600,
                json.dumps(status_info, ensure_ascii=False, default=str)
            )
    except Exception:
        pass
    
    return {'success': True, 'message': '任务已停止'}


@router.post("/{task_id}/enable")
async def enable_task(task_id: str):
    """启用任务"""
    task = task_registry.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    
    task.enabled = True
    
    return {'success': True, 'task': task.to_dict()}


@router.post("/{task_id}/disable")
async def disable_task(task_id: str):
    """禁用任务"""
    task = task_registry.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    
    task.enabled = False
    task.mark_stopped()
    
    return {'success': True, 'task': task.to_dict()}


@router.get("/stats/summary")
async def get_task_stats():
    """
    获取任务统计摘要（从数据库查询）
    
    Returns:
        Dict: 统计信息
    """
    db = Database(config.database.path)
    
    # 查询情绪分析任务统计
    sentiment_query = """
        SELECT COUNT(*) as total,
               SUM(CASE WHEN enabled = TRUE THEN 1 ELSE 0 END) as enabled,
               SUM(total_runs) as total_runs,
               SUM(success_runs) as success_runs,
               SUM(failed_runs) as failed_runs
        FROM sentiment_task_config
        WHERE (is_deleted = FALSE OR is_deleted IS NULL)
    """
    
    cursor = db.execute(sentiment_query, {})
    sentiment_row = cursor.fetchone()
    
    # 查询采集任务统计
    collector_query = """
        SELECT COUNT(*) as total,
               SUM(CASE WHEN enabled = TRUE THEN 1 ELSE 0 END) as enabled,
               SUM(total_runs) as total_runs,
               SUM(success_runs) as success_runs,
               SUM(failed_runs) as failed_runs
        FROM collector_task_config
        WHERE (is_deleted = FALSE OR is_deleted IS NULL)
    """
    
    cursor = db.execute(collector_query, {})
    collector_row = cursor.fetchone()
    
    db.close()
    
    total_tasks = (sentiment_row[0] or 0) + (collector_row[0] or 0)
    enabled_tasks = (sentiment_row[1] or 0) + (collector_row[1] or 0)
    total_runs = (sentiment_row[2] or 0) + (collector_row[2] or 0)
    success_runs = (sentiment_row[3] or 0) + (collector_row[3] or 0)
    failed_runs = (sentiment_row[4] or 0) + (collector_row[4] or 0)
    
    # 从 Redis 统计运行中的任务
    running_tasks = 0
    try:
        keys = redis_client.keys("task:status:*")
        for key in keys:
            data = redis_client.get(key)
            if data:
                status_info = json.loads(data)
                if status_info.get('status') == 'running':
                    running_tasks += 1
    except Exception:
        pass
    
    # pending_tasks 只统计启用的任务中未运行的
    pending_tasks = enabled_tasks - running_tasks
    if pending_tasks < 0:
        pending_tasks = 0
    
    success_rate = round((success_runs / total_runs * 100), 2) if total_runs > 0 else 0.0
    
    return {
        'total_tasks': total_tasks,
        'running_tasks': running_tasks,
        'pending_tasks': total_tasks - running_tasks,
        'enabled_tasks': enabled_tasks,
        'total_runs': total_runs,
        'success_runs': success_runs,
        'failed_runs': failed_runs,
        'success_rate': success_rate
    }


@router.post("/init")
async def init_tasks():
    """
    手动触发任务初始化（用于调试）
    
    Returns:
        Dict: 初始化结果
    """
    try:
        # 重新加载所有任务
        task_registry.load_tasks_from_db()
        return {
            'success': True,
            'message': '任务重新加载完成',
            'task_count': len(task_registry.get_all_tasks())
        }
    except Exception as e:
        return {
            'success': False,
            'message': str(e)
        }
