"""
任务管理 API 路由
提供通用任务管理接口
"""
from fastapi import APIRouter, HTTPException
from typing import List, Dict, Any
from datetime import datetime
import json
import redis

from src.storage.database import Database
from src.storage.redis_client import get_redis_client
from config import get_config

config = get_config()

router = APIRouter(prefix="/tasks", tags=["任务管理"])

redis_client = get_redis_client(db=2)


@router.get("/list", response_model=List[Dict[str, Any]])
async def get_all_tasks():
    """
    获取所有已启用任务（用于展示）
    
    从 Redis 查询已启用任务，然后从对应配置表获取详情
    
    Returns:
        List[Dict]: 任务列表
    """
    from src.storage.redis_task_queue import redis_task_queue
    
    result = []
    db = Database(config.database.path)
    
    # 从 Redis 获取所有已启用任务
    registries = redis_task_queue.get_all_tasks()
    
    for registry in registries:
        task_id = registry['task_id']
        task_type = registry['task_type']
        
        if task_type == 'sentiment':
            query = """
                SELECT id, name, description, task_type,
                       time_range_hours, batch_size, cron_expression,
                       enabled, total_runs, success_runs, failed_runs,
                       last_run, next_run, total_analyzed
                FROM sentiment_task_config
                WHERE id = :id AND (is_deleted = FALSE OR is_deleted IS NULL)
            """
            cursor = db.execute(query, {'id': task_id})
            row = cursor.fetchone()
            if not row:
                continue
            
            task_dict = {
                'task_id': row[0],
                'name': row[1],
                'description': row[2],
                'task_type': 'sentiment',
                'time_range_hours': row[4],
                'batch_size': row[5],
                'cron_expression': row[6],
                'enabled': True,
                'total_runs': row[8] or 0,
                'success_runs': row[9] or 0,
                'failed_runs': row[10] or 0,
                'last_run': row[11],
                'next_run': row[12],
                'next_run_time': row[12],
                'total_analyzed': row[13] or 0,
            }
        
        elif task_type == 'collector':
            query = """
                SELECT id, name, description, task_type, target, target_code,
                       data_sources, collection_interval, cron_expression,
                       enabled, total_runs, success_runs, failed_runs,
                       last_run, next_run, total_collected
                FROM collector_task_config
                WHERE id = :id AND (is_deleted = FALSE OR is_deleted IS NULL)
            """
            cursor = db.execute(query, {'id': task_id})
            row = cursor.fetchone()
            if not row:
                continue
            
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
                'enabled': True,
                'total_runs': row[10] or 0,
                'success_runs': row[11] or 0,
                'failed_runs': row[12] or 0,
                'last_run': row[13],
                'next_run': row[14],
                'next_run_time': row[14],
                'total_collected': row[15] or 0,
            }
        
        elif task_type == 'daily_report':
            query = """
                SELECT id, cron_expression, enabled, sectors, stocks,
                       kline_period, kline_pred_len,
                       total_runs, success_runs, failed_runs,
                       last_run, next_run
                FROM daily_report_config
                WHERE id = :id
            """
            cursor = db.execute(query, {'id': task_id})
            row = cursor.fetchone()
            if not row:
                continue
            
            task_dict = {
                'task_id': row[0],
                'name': '日报生成',
                'description': '每日自动生成 A 股市场日报',
                'task_type': 'daily_report',
                'cron_expression': row[1],
                'enabled': True,
                'total_runs': row[7] or 0,
                'success_runs': row[8] or 0,
                'failed_runs': row[9] or 0,
                'last_run': row[10],
                'next_run': row[11],
                'next_run_time': row[11],
            }
        else:
            continue
        
        # 从 Redis 获取实时运行状态
        try:
            redis_key = f"task:status:{task_dict['task_id']}"
            redis_data = redis_client.get(redis_key)
            if redis_data:
                status_info = json.loads(redis_data)
                redis_status = status_info.get('status', 'pending')
                task_dict['status'] = redis_status
                task_dict['is_running'] = redis_status == 'running'
                task_dict['celery_task_id'] = status_info.get('celery_task_id')
            else:
                task_dict['status'] = 'pending'
                task_dict['is_running'] = False
        except Exception:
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
    from src.storage.redis_task_queue import redis_task_queue
    
    registries = redis_task_queue.get_all_tasks()
    registry = None
    for r in registries:
        if str(r['task_id']) == str(task_id):
            registry = r
            break
    
    if not registry:
        raise HTTPException(status_code=404, detail="任务不存在")
    
    task_id_int = int(task_id)
    task_type = registry['task_type']
    
    db = Database(config.database.path)
    
    if task_type == 'sentiment':
        query = """
            SELECT id, name, description, task_type, time_range_hours, batch_size,
                   cron_expression, enabled, total_runs, success_runs, failed_runs,
                   last_run, next_run, total_analyzed
            FROM sentiment_task_config
            WHERE id = :id AND (is_deleted = FALSE OR is_deleted IS NULL)
        """
    elif task_type == 'collector':
        query = """
            SELECT id, name, description, task_type, target, target_code,
                   data_sources, collection_interval, cron_expression,
                   enabled, total_runs, success_runs, failed_runs,
                   last_run, next_run, total_collected
            FROM collector_task_config
            WHERE id = :id AND (is_deleted = FALSE OR is_deleted IS NULL)
        """
    elif task_type == 'daily_report':
        query = """
            SELECT id, cron_expression, enabled, sectors, stocks,
                   kline_period, kline_pred_len,
                   total_runs, success_runs, failed_runs,
                   last_run, next_run
            FROM daily_report_config
            WHERE id = :id
        """
    else:
        db.close()
        raise HTTPException(status_code=404, detail="任务不存在")
    
    cursor = db.execute(query, {'id': task_id_int})
    row = cursor.fetchone()
    db.close()
    
    if not row:
        raise HTTPException(status_code=404, detail="任务不存在")
    
    return {'task_id': row[0], 'task_type': task_type, 'data': row}


@router.post("/{task_id}/start")
async def start_task(task_id: str):
    """
    启动任务（通过 Celery）
    
    Args:
        task_id: 任务 ID
    """
    from src.storage.redis_task_queue import redis_task_queue
    from src.sentiment.sentiment_task_scheduler import execute_sentiment_task
    from src.collector.collect_task_scheduler import run_task_by_config
    
    # 从 Redis 查找任务类型
    registries = redis_task_queue.get_all_tasks()
    registry = None
    for r in registries:
        if str(r['task_id']) == str(task_id):
            registry = r
            break
    
    if not registry:
        raise HTTPException(status_code=404, detail="任务不存在")
    
    task_type = registry['task_type']
    tid = int(task_id)
    
    # 从 Redis 检查实时状态
    try:
        redis_key = f"task:status:{tid}"
        redis_data = redis_client.get(redis_key)
        if redis_data:
            status_info = json.loads(redis_data)
            if status_info.get('status') == 'running':
                raise HTTPException(status_code=400, detail="任务正在执行中")
    except json.JSONDecodeError:
        pass
    
    # 根据任务类型提交到 Celery
    if task_type == 'sentiment':
        db = Database(config.database.path)
        query = """
            SELECT name, time_range_hours, batch_size, cron_expression
            FROM sentiment_task_config
            WHERE id = :id AND (is_deleted = FALSE OR is_deleted IS NULL)
        """
        cursor = db.execute(query, {'id': tid})
        row = cursor.fetchone()
        db.close()
        
        if not row:
            raise HTTPException(status_code=404, detail="任务配置不存在")
        
        celery_task = execute_sentiment_task.apply_async(
            args=[tid, row[0], row[1], row[2], row[3]],
            queue='sentiment'
        )
    elif task_type == 'collector':
        db = Database(config.database.path)
        query = """
            SELECT name, task_type, target, target_code, data_sources
            FROM collector_task_config
            WHERE id = :id AND (is_deleted = FALSE OR is_deleted IS NULL)
        """
        cursor = db.execute(query, {'id': tid})
        row = cursor.fetchone()
        db.close()
        
        if not row:
            raise HTTPException(status_code=404, detail="任务配置不存在")
        
        class TaskConfig:
            def __init__(self, data):
                self.id = data[0]
                self.task_type = data[1]
                self.target = data[2]
                self.target_code = data[3]
                self.target_name = data[2]
        
        task_config = TaskConfig((tid, row[1], row[2], row[3], row[4]))
        run_task_by_config(task_config)
    else:
        raise HTTPException(status_code=400, detail=f"不支持的任务类型：{task_type}")
    
    return {'success': True, 'message': '任务已提交到 Celery 队列'}


@router.post("/{task_id}/stop")
async def stop_task(task_id: str):
    """
    停止任务
    
    Args:
        task_id: 任务 ID
    """
    tid = int(task_id)
    
    # 从 Redis 获取 Celery Task ID 并撤销
    try:
        redis_key = f"task:status:{tid}"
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
    from src.storage.redis_task_queue import redis_task_queue
    
    tid = int(task_id)
    db = Database(config.database.path)
    
    # 查找任务类型
    for table, task_type in [
        ('sentiment_task_config', 'sentiment'),
        ('collector_task_config', 'collector'),
        ('daily_report_config', 'daily_report')
    ]:
        query = f"SELECT id FROM {table} WHERE id = :id"
        if table != 'daily_report_config':
            query += " AND (is_deleted = FALSE OR is_deleted IS NULL)"
        
        cursor = db.execute(query, {'id': tid})
        row = cursor.fetchone()
        if row:
            query = f"UPDATE {table} SET enabled = TRUE WHERE id = :id"
            db.execute(query, {'id': tid})
            db.commit()
            
            # 添加到 Redis 队列
            redis_task_queue.add_task(tid, task_type)
            
            db.close()
            return {'success': True, 'message': '任务已启用'}
    
    db.close()
    raise HTTPException(status_code=404, detail="任务不存在")


@router.post("/{task_id}/disable")
async def disable_task(task_id: str):
    """禁用任务"""
    from src.storage.redis_task_queue import redis_task_queue
    
    tid = int(task_id)
    db = Database(config.database.path)
    
    # 查找任务类型
    for table, task_type in [
        ('sentiment_task_config', 'sentiment'),
        ('collector_task_config', 'collector'),
        ('daily_report_config', 'daily_report')
    ]:
        query = f"SELECT id FROM {table} WHERE id = :id"
        if table != 'daily_report_config':
            query += " AND (is_deleted = FALSE OR is_deleted IS NULL)"
        
        cursor = db.execute(query, {'id': tid})
        row = cursor.fetchone()
        if row:
            query = f"UPDATE {table} SET enabled = FALSE WHERE id = :id"
            db.execute(query, {'id': tid})
            db.commit()
            
            # 从 Redis 队列移除
            redis_task_queue.remove_task(tid, task_type)
            
            # 清理 Redis 状态
            try:
                redis_key = f"task:status:{tid}"
                redis_client.delete(redis_key)
            except Exception:
                pass
            
            db.close()
            return {'success': True, 'message': '任务已禁用'}
    
    db.close()
    raise HTTPException(status_code=404, detail="任务不存在")


@router.get("/stats/summary")
async def get_task_stats():
    """
    获取任务统计摘要（从 Redis 查询）
    
    Returns:
        Dict: 统计信息
    """
    from src.storage.redis_task_queue import redis_task_queue
    
    registries = redis_task_queue.get_all_tasks()
    
    db = Database(config.database.path)
    
    total_runs = 0
    success_runs = 0
    failed_runs = 0
    
    for registry in registries:
        task_id = registry['task_id']
        task_type = registry['task_type']
        
        if task_type == 'sentiment':
            query = """
                SELECT total_runs, success_runs, failed_runs
                FROM sentiment_task_config
                WHERE id = :id AND (is_deleted = FALSE OR is_deleted IS NULL)
            """
        elif task_type == 'collector':
            query = """
                SELECT total_runs, success_runs, failed_runs
                FROM collector_task_config
                WHERE id = :id AND (is_deleted = FALSE OR is_deleted IS NULL)
            """
        elif task_type == 'daily_report':
            query = """
                SELECT total_runs, success_runs, failed_runs
                FROM daily_report_config
                WHERE id = :id
            """
        else:
            continue
        
        cursor = db.execute(query, {'id': task_id})
        row = cursor.fetchone()
        if row:
            total_runs += row[0] or 0
            success_runs += row[1] or 0
            failed_runs += row[2] or 0
    
    db.close()
    
    total_tasks = len(registries)
    enabled_tasks = total_tasks
    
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
    
    pending_tasks = enabled_tasks - running_tasks
    if pending_tasks < 0:
        pending_tasks = 0
    
    success_rate = round((success_runs / total_runs * 100), 2) if total_runs > 0 else 0.0
    
    return {
        'total_tasks': total_tasks,
        'running_tasks': running_tasks,
        'pending_tasks': pending_tasks,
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
        from src.tasks.registry import task_registry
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


@router.post("/queue/sync")
async def sync_task_queue():
    """
    手动同步已启用任务到 Redis 队列
    
    用于修复 Redis 队列与配置表不一致的情况
    
    Returns:
        Dict: 同步结果
    """
    try:
        from src.storage.redis_task_queue import redis_task_queue
        
        result = redis_task_queue.sync_from_configs()
        
        total_registered = sum(v['added'] for v in result.values())
        total_unregistered = sum(v['removed'] for v in result.values())
        
        return {
            'success': True,
            'message': f'同步完成：添加 {total_registered} 个，移除 {total_unregistered} 个',
            'details': result
        }
    except Exception as e:
        return {
            'success': False,
            'message': str(e)
        }
