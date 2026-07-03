"""
任务管理 API 路由
提供通用任务管理接口
"""
from fastapi import APIRouter, HTTPException
from typing import List, Dict, Any
import json

from src.storage.sqlalchemy_db import get_database
from src.storage.redis_client import get_redis_client
from src.storage.task import SentimentTaskConfig, CollectorTaskConfig, DailyReportConfig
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
    db = get_database(config.database.path)
    
    # 从 Redis 获取所有已启用任务
    registries = redis_task_queue.get_all_tasks()
    
    with db.session_scope() as session:
        for registry in registries:
            task_id = registry['task_id']
            task_type = registry['task_type']
            
            try:
                if task_type == 'sentiment':
                    task = session.query(SentimentTaskConfig).filter(
                        SentimentTaskConfig.id == task_id,
                        (SentimentTaskConfig.is_deleted == False) | (SentimentTaskConfig.is_deleted == None)
                    ).first()
                    if not task:
                        continue
                    
                    task_dict = task.to_dict()
                    task_dict['task_type'] = 'sentiment'
                
                elif task_type == 'collector':
                    task = session.query(CollectorTaskConfig).filter(
                        CollectorTaskConfig.id == task_id,
                        (CollectorTaskConfig.is_deleted == False) | (CollectorTaskConfig.is_deleted == None)
                    ).first()
                    if not task:
                        continue
                    
                    task_dict = task.to_dict()
                    task_dict['task_type'] = 'collector'
                
                elif task_type == 'daily_report':
                    task = session.query(DailyReportConfig).filter(
                        DailyReportConfig.id == task_id
                    ).first()
                    if not task:
                        continue
                    
                    task_dict = task.to_dict()
                    task_dict['task_type'] = 'daily_report'
                    task_dict['name'] = '日报生成'
                    task_dict['description'] = '每日自动生成 A 股市场日报'
                else:
                    continue
                
                # 从 Redis 获取实时运行状态（key 含 task_type 防止不同类型同 ID 冲突）
                try:
                    redis_key = f"task:status:{task_dict['task_type']}:{task_dict['id']}"
                    redis_data = redis_client.get(redis_key)
                    if redis_data:
                        status_info = json.loads(str(redis_data))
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
            except Exception as e:
                from src.monitor.logger import services_logger
                services_logger.error(f"获取任务 {task_type}:{task_id} 详情失败：{e}")
                continue
    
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
    
    db = get_database(config.database.path)
    
    with db.session_scope() as session:
        if task_type == 'sentiment':
            task = session.query(SentimentTaskConfig).filter(
                SentimentTaskConfig.id == task_id_int,
                (SentimentTaskConfig.is_deleted == False) | (SentimentTaskConfig.is_deleted == None)
            ).first()
        elif task_type == 'collector':
            task = session.query(CollectorTaskConfig).filter(
                CollectorTaskConfig.id == task_id_int,
                (CollectorTaskConfig.is_deleted == False) | (CollectorTaskConfig.is_deleted == None)
            ).first()
        elif task_type == 'daily_report':
            task = session.query(DailyReportConfig).filter(
                DailyReportConfig.id == task_id_int
            ).first()
        else:
            raise HTTPException(status_code=404, detail="任务不存在")
        
        if not task:
            raise HTTPException(status_code=404, detail="任务不存在")
        
        return {'task_id': task.id, 'task_type': task_type, 'data': task.to_dict()}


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
        redis_key = f"task:status:{task_type}:{tid}"
        redis_data = redis_client.get(redis_key)
        if redis_data:
            status_info = json.loads(str(redis_data))
            if status_info.get('status') == 'running':
                raise HTTPException(status_code=400, detail="任务正在执行中")
    except json.JSONDecodeError:
        pass
    
    db = get_database(config.database.path)
    
    # 根据任务类型提交到 Celery
    if task_type == 'sentiment':
        with db.session_scope() as session:
            task = session.query(SentimentTaskConfig).filter(
                SentimentTaskConfig.id == tid,
                (SentimentTaskConfig.is_deleted == False) | (SentimentTaskConfig.is_deleted == None)
            ).first()
            
            if not task:
                raise HTTPException(status_code=404, detail="任务配置不存在")
            
            from typing import cast
            cast(type, execute_sentiment_task).apply_async(
                args=[tid, task.name, task.time_range_hours, task.batch_size, task.cron_expression],
                queue='sentiment'
            )
    
    elif task_type == 'collector':
        with db.session_scope() as session:
            task = session.query(CollectorTaskConfig).filter(
                CollectorTaskConfig.id == tid,
                (CollectorTaskConfig.is_deleted == False) | (CollectorTaskConfig.is_deleted == None)
            ).first()
            
            if not task:
                raise HTTPException(status_code=404, detail="任务配置不存在")
            
            class TaskConfig:
                def __init__(self, data):
                    self.id = data.id
                    self.task_type = data.task_type
                    self.target = data.target
                    self.target_code = data.target_code
                    self.target_name = data.target
            
            task_config = TaskConfig(task)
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
            status_info = json.loads(str(redis_data))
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
    db = get_database(config.database.path)
    
    with db.session_scope() as session:
        # 查找任务类型
        for model, task_type in [
            (SentimentTaskConfig, 'sentiment'),
            (CollectorTaskConfig, 'collector'),
            (DailyReportConfig, 'daily_report')
        ]:
            query = session.query(model)
            if model != DailyReportConfig:
                query = query.filter(
                    (model.is_deleted == False) | (model.is_deleted == None)
                )
            
            task = query.filter(model.id == tid).first()
            if task:
                task.enabled = True
                session.flush()
                
                # 添加到 Redis 队列
                redis_task_queue.add_task(tid, task_type)
                
                return {'success': True, 'message': '任务已启用'}
    
    raise HTTPException(status_code=404, detail="任务不存在")


@router.post("/{task_id}/disable")
async def disable_task(task_id: str):
    """禁用任务"""
    from src.storage.redis_task_queue import redis_task_queue
    
    tid = int(task_id)
    db = get_database(config.database.path)
    
    with db.session_scope() as session:
        # 查找任务类型
        for model, task_type in [
            (SentimentTaskConfig, 'sentiment'),
            (CollectorTaskConfig, 'collector'),
            (DailyReportConfig, 'daily_report')
        ]:
            query = session.query(model)
            if model != DailyReportConfig:
                query = query.filter(
                    (model.is_deleted == False) | (model.is_deleted == None)
                )
            
            task = query.filter(model.id == tid).first()
            if task:
                task.enabled = False
                session.flush()
                
                # 从 Redis 队列移除
                redis_task_queue.remove_task(tid, task_type)
                
                # 清理 Redis 状态
                try:
                    redis_key = f"task:status:{tid}"
                    redis_client.delete(redis_key)
                except Exception:
                    pass
                
                return {'success': True, 'message': '任务已禁用'}
    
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
    
    db = get_database(config.database.path)
    
    total_runs = 0
    success_runs = 0
    failed_runs = 0
    
    with db.session_scope() as session:
        for registry in registries:
            task_id = registry['task_id']
            task_type = registry['task_type']
            
            if task_type == 'sentiment':
                task = session.query(SentimentTaskConfig).filter(
                    SentimentTaskConfig.id == task_id,
                    (SentimentTaskConfig.is_deleted == False) | (SentimentTaskConfig.is_deleted == None)
                ).first()
            elif task_type == 'collector':
                task = session.query(CollectorTaskConfig).filter(
                    CollectorTaskConfig.id == task_id,
                    (CollectorTaskConfig.is_deleted == False) | (CollectorTaskConfig.is_deleted == None)
                ).first()
            elif task_type == 'daily_report':
                task = session.query(DailyReportConfig).filter(
                    DailyReportConfig.id == task_id
                ).first()
            else:
                continue
            
            if task:
                total_runs += int(task.total_runs) if task.total_runs is not None else 0  # type: ignore[arg-type]
                success_runs += int(task.success_runs) if task.success_runs is not None else 0  # type: ignore[arg-type]
                failed_runs += int(task.failed_runs) if task.failed_runs is not None else 0  # type: ignore[arg-type]
    
    total_tasks = len(registries)
    enabled_tasks = total_tasks
    
    # 从 Redis 统计运行中的任务
    running_tasks = 0
    try:
        keys: List[str] = redis_client.keys("task:status:*")  # type: ignore[assignment]
        for key in keys:
            data = redis_client.get(key)
            if data:
                status_info = json.loads(str(data))
                if status_info.get('status') == 'running':
                    running_tasks += 1
    except Exception:
        pass
    
    pending_tasks = enabled_tasks - running_tasks
    if pending_tasks < 0:
        pending_tasks = 0
    
    success_rate = round(float(success_runs) / float(total_runs) * 100, 2) if int(total_runs) > 0 else 0.0
    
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
    手动触发任务初始化（从数据库重新同步已启用任务到 Redis 队列）

    Returns:
        Dict: 初始化结果
    """
    try:
        from src.storage.redis_task_queue import redis_task_queue
        result = redis_task_queue.sync_from_configs()
        total = sum(v['added'] for v in result.values())
        return {
            'success': True,
            'message': f'任务队列已重新同步，共 {total} 个任务',
            'details': result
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
