"""
情绪分析任务管理 API 路由
"""
from fastapi import APIRouter, HTTPException, Query
from typing import Optional
from pydantic import BaseModel, Field
from services.services.sentiment_task_service import SentimentTaskService
from src.monitor.logger import services_logger

router = APIRouter(prefix="/sentiment-tasks", tags=["情绪分析任务"])

task_service = SentimentTaskService()


# ==================== 请求模型 ====================

class TaskConfigCreate(BaseModel):
    """创建任务配置请求"""
    name: str = Field(..., description="任务名称", min_length=1, max_length=100)
    description: Optional[str] = Field(None, description="任务描述")
    task_type: str = Field(default="manual", description="任务类型：manual/scheduled/trigger")
    time_range_hours: int = Field(default=24, description="时间范围（小时），0 表示不限")
    batch_size: int = Field(default=20, description="每批次处理数量", ge=1, le=100)
    cron_expression: Optional[str] = Field(None, description="Cron 表达式（如：0 */2 * * * 表示每 2 小时）")
    enabled: bool = Field(default=True, description="是否启用")


class TaskConfigUpdate(BaseModel):
    """更新任务配置请求"""
    name: Optional[str] = Field(None, description="任务名称", min_length=1, max_length=100)
    description: Optional[str] = Field(None, description="任务描述")
    task_type: Optional[str] = Field(None, description="任务类型：manual/scheduled/trigger")
    time_range_hours: Optional[int] = Field(None, description="时间范围（小时），0 表示不限")
    batch_size: Optional[int] = Field(None, description="每批次处理数量", ge=1, le=100)
    cron_expression: Optional[str] = Field(None, description="Cron 表达式（如：0 */2 * * * 表示每 2 小时）")
    enabled: Optional[bool] = Field(None, description="是否启用")


# ==================== 任务配置管理 ====================

@router.get("/configs", summary="获取任务配置列表")
async def get_task_configs(
    enabled: Optional[bool] = Query(None, description="筛选启用/禁用状态"),
    task_type: Optional[str] = Query(None, description="任务类型"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量")
):
    """获取情绪分析任务配置列表"""
    try:
        import json
        from src.tasks.registry import task_registry
        
        result = task_service.get_task_configs(
            enabled=enabled,
            task_type=task_type,
            page=page,
            page_size=page_size
        )
        
        # 从 Redis 获取实时状态（多 worker 环境下内存状态不一致）
        from src.storage.redis_client import get_redis_client
        redis_client = get_redis_client(db=2)
        
        configs = result['data']
        for config in configs:
            redis_key = f"task:status:{config['id']}"
            redis_data = redis_client.get(redis_key)
            
            if redis_data:
                try:
                    status_info = json.loads(str(redis_data))
                    config['is_running'] = status_info.get('status') == 'running'
                    config['status'] = status_info.get('status', 'pending')
                except:
                    config['is_running'] = False
                    config['status'] = 'pending'
            else:
                config['is_running'] = False
                config['status'] = 'pending'
            
            # 从任务注册表获取最新的 next_run 和 last_run
            task_instance = task_registry.get_task(config['id'], 'sentiment')
            if task_instance:
                config['next_run'] = task_instance.next_run.isoformat() if task_instance.next_run else None
                config['last_run'] = task_instance.last_run_time.isoformat() if task_instance.last_run_time else None
                config['is_running'] = False
                config['status'] = 'pending'
        
        return {
            'success': True,
            'data': configs,
            'total': result['total'],
            'page': result['page'],
            'page_size': result['page_size']
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/configs/{task_id}", summary="获取单个任务配置")
async def get_task_config(task_id: int):
    """获取指定任务配置的详细信息"""
    try:
        config = task_service.get_task_config(task_id)
        if not config:
            raise HTTPException(status_code=404, detail="任务配置不存在")
        
        return {
            'success': True,
            'data': config
        }
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        services_logger.error(f"执行情绪分析任务失败：{task_id} - {str(e)}")
        services_logger.error(traceback.format_exc())
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/configs", summary="创建任务配置")
async def create_task_config(config_data: TaskConfigCreate):
    """创建新的情绪分析任务配置"""
    try:
        from datetime import datetime
        from croniter import croniter
        
        # 计算下次执行时间
        next_run = None
        if config_data.cron_expression:
            try:
                cron = croniter(config_data.cron_expression, datetime.now())
                next_run = cron.get_next(datetime)
            except Exception as e:
                services_logger.warning(f"计算下次执行时间失败：{e}")
        
        task_dict = config_data.model_dump()
        task_dict['next_run'] = next_run
        
        task_id = task_service.create_task_config(task_dict)
        
        # 如果任务启用，注册到 task_queue
        if config_data.enabled:
            from src.storage.redis_task_queue import redis_task_queue
            redis_task_queue.add_task(task_id, 'sentiment')
        
        return {
            'success': True,
            'message': '任务配置创建成功',
            'task_id': task_id
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/configs/{task_id}", summary="更新任务配置")
async def update_task_config(task_id: int, config_data: TaskConfigUpdate):
    """更新现有任务配置"""
    try:
        from datetime import datetime
        from croniter import croniter
        
        update_dict = config_data.model_dump(exclude_unset=True)
        
        # 获取当前配置
        current_config = task_service.get_task_config(task_id)
        if not current_config:
            raise HTTPException(status_code=404, detail="任务配置不存在")
        
        # 如果启用了任务或更新了 cron_expression，计算下次执行时间
        if config_data.enabled is True or 'cron_expression' in update_dict:
            cron_expr = config_data.cron_expression if config_data.cron_expression is not None else (current_config.get('cron_expression') if current_config else None)
            
            if cron_expr:
                try:
                    cron = croniter(cron_expr, datetime.now())
                    next_run = cron.get_next(datetime)
                    update_dict['next_run'] = next_run
                    services_logger.info(f"已计算下次执行时间：{next_run}")
                except Exception as e:
                    services_logger.warning(f"计算下次执行时间失败：{e}")
        
        success = task_service.update_task_config(task_id, update_dict)
        if not success:
            raise HTTPException(status_code=404, detail="任务配置不存在")
        
        # 同步 task_queue
        from src.storage.redis_task_queue import redis_task_queue
        
        # 判断最终 enabled 状态
        final_enabled = update_dict.get('enabled', current_config['enabled'])
        
        if final_enabled:
            redis_task_queue.add_task(task_id, 'sentiment')
        else:
            redis_task_queue.remove_task(task_id, 'sentiment')
        
        # 如果启用了任务，清理 Redis 中的旧状态
        if final_enabled:
            try:
                from src.storage.redis_client import get_redis_client
                redis_client = get_redis_client(db=2)
                redis_key = f"task:status:{task_id}"
                redis_client.delete(redis_key)
                services_logger.info(f"已清理任务 Redis 状态：{redis_key}")
            except Exception as e:
                services_logger.warning(f"清理 Redis 状态失败：{e}")
        
        return {
            'success': True,
            'message': '任务配置更新成功'
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/configs/{task_id}", summary="删除任务配置")
async def delete_task_config(task_id: int):
    """删除任务配置（软删除）"""
    try:
        success = task_service.delete_task_config(task_id)
        if not success:
            raise HTTPException(status_code=404, detail="任务配置不存在")
        
        # 从 task_queue 移除
        from src.storage.redis_task_queue import redis_task_queue
        redis_task_queue.remove_task(task_id, 'sentiment')
        
        # 清理 Redis 中的任务状态
        try:
            from src.storage.redis_client import get_redis_client
            redis_client = get_redis_client(db=2)
            redis_key = f"task:status:{task_id}"
            redis_client.delete(redis_key)
            services_logger.info(f"已清理任务 Redis 状态：{redis_key}")
        except Exception as e:
            services_logger.warning(f"清理 Redis 状态失败：{e}")
        
        return {
            'success': True,
            'message': '任务配置删除成功'
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/configs/{task_id}/enable", summary="启用任务")
async def enable_task(task_id: int):
    """启用情绪分析任务"""
    try:
        from datetime import datetime
        from croniter import croniter
        
        # 获取当前配置
        current_config = task_service.get_task_config(task_id)
        if not current_config:
            raise HTTPException(status_code=404, detail="任务配置不存在")
        
        # 计算下次执行时间
        next_run = None
        if current_config.get('cron_expression'):
            try:
                cron = croniter(current_config['cron_expression'], datetime.now())
                next_run = cron.get_next(datetime)
            except Exception as e:
                services_logger.warning(f"计算下次执行时间失败：{e}")
        
        # 更新 enabled
        task_service.update_task_config(task_id, {
            'enabled': True,
            'next_run': next_run
        })
        
        # 注册到 task_queue
        from src.storage.redis_task_queue import redis_task_queue
        redis_task_queue.add_task(task_id, 'sentiment')
        
        # 清理 Redis 中的旧状态
        try:
            from src.storage.redis_client import get_redis_client
            redis_client = get_redis_client(db=2)
            redis_key = f"task:status:{task_id}"
            redis_client.delete(redis_key)
        except Exception as e:
            services_logger.warning(f"清理 Redis 状态失败：{e}")
        
        return {
            'success': True,
            'message': '任务已启用'
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/configs/{task_id}/disable", summary="禁用任务")
async def disable_task(task_id: int):
    """禁用情绪分析任务"""
    try:
        # 获取当前配置
        current_config = task_service.get_task_config(task_id)
        if not current_config:
            raise HTTPException(status_code=404, detail="任务配置不存在")
        
        # 更新 enabled
        task_service.update_task_config(task_id, {'enabled': False})
        
        # 从 task_queue 移除
        from src.storage.redis_task_queue import redis_task_queue
        redis_task_queue.remove_task(task_id, 'sentiment')
        
        # 清理 Redis 中的状态
        try:
            from src.storage.redis_client import get_redis_client
            redis_client = get_redis_client(db=2)
            redis_key = f"task:status:{task_id}"
            redis_client.delete(redis_key)
        except Exception as e:
            services_logger.warning(f"清理 Redis 状态失败：{e}")
        
        return {
            'success': True,
            'message': '任务已禁用'
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==================== 任务执行 ====================

@router.post("/execute/{task_id}", summary="执行任务")
async def execute_task(task_id: int):
    """立即执行情绪分析任务（通过 Celery）"""
    try:
        import json
        from src.sentiment.sentiment_task_scheduler import execute_sentiment_task
        from src.storage.sqlalchemy_db import get_database
        from src.storage.task import SentimentTaskConfig
        from config import get_config
        
        config = get_config()
        
        # 直接从数据库查询任务配置
        db = get_database(config.database.path)
        
        with db.session_scope() as session:
            task = session.query(SentimentTaskConfig).filter(
                SentimentTaskConfig.id == task_id,
                (SentimentTaskConfig.is_deleted == False) | (SentimentTaskConfig.is_deleted == None)
            ).first()
            
            if not task:
                raise HTTPException(status_code=404, detail="任务配置不存在")
            
            if not bool(task.enabled):  # type: ignore[arg-type]
                raise HTTPException(status_code=400, detail="任务未启用，无法执行")
            
            task_name = str(task.name)  # type: ignore[arg-type]
            time_range_hours = int(task.time_range_hours)  # type: ignore[arg-type]
            batch_size = int(task.batch_size)  # type: ignore[arg-type]
            cron_expression = str(task.cron_expression) if task.cron_expression is not None else None  # type: ignore[arg-type]
        
        # 从 Redis 检查实时状态
        from src.storage.redis_client import get_redis_client
        redis_client = get_redis_client(db=2)
        redis_key = f"task:status:{task_id}"
        redis_data = redis_client.get(redis_key)
        if redis_data:
            try:
                status_info = json.loads(str(redis_data))
                if status_info.get('status') == 'running':
                    raise HTTPException(status_code=400, detail="任务正在执行中")
            except json.JSONDecodeError:
                pass
        
        # 提交到 Celery 队列
        from typing import cast
        celery_task = cast(type, execute_sentiment_task).apply_async(
            args=[
                task_id,
                task_name,
                time_range_hours,
                batch_size,
                cron_expression
            ],
            queue='sentiment'
        )
        
        services_logger.info(
            f"情绪分析任务已提交到 Celery：{task_id} - {task_name}, "
            f"Celery Task ID: {celery_task.id}"
        )
        
        return {
            'success': True,
            'message': '任务已提交到执行队列，请在任务队列中查看执行状态',
            'celery_task_id': celery_task.id
        }
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        services_logger.error(f"执行情绪分析任务失败：{task_id} - {str(e)}")
        services_logger.error(traceback.format_exc())
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/cancel/{task_id}", summary="取消任务")
async def cancel_task(task_id: int):
    """取消正在执行的情绪分析任务"""
    try:
        import json
        from services.celery_config import celery_app
        
        # 从 Redis 检查实时状态
        from src.storage.redis_client import get_redis_client
        redis_client = get_redis_client(db=2)
        redis_key = f"task:status:{task_id}"
        redis_data = redis_client.get(redis_key)
        
        if not redis_data:
            raise HTTPException(status_code=400, detail="任务未在执行中，无法取消")
        
        try:
            status_info = json.loads(str(redis_data))
        except json.JSONDecodeError:
            raise HTTPException(status_code=400, detail="任务未在执行中，无法取消")
        
        if status_info.get('status') != 'running':
            raise HTTPException(status_code=400, detail="任务未在执行中，无法取消")
        
        # 获取 Celery Task ID
        celery_task_id = status_info.get('celery_task_id')
        if celery_task_id:
            # 撤销 Celery 任务
            celery_app.control.revoke(celery_task_id, terminate=True, signal='SIGTERM')
            services_logger.info(f"已撤销 Celery 任务：{celery_task_id}")
        
        # 更新状态为 pending
        status_info['status'] = 'pending'
        status_info['updated_at'] = json.dumps(None, default=str)
        redis_client.setex(
            redis_key,
            3600,
            json.dumps(status_info, ensure_ascii=False, default=str)
        )
        
        return {
            'success': True,
            'message': '任务已取消'
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==================== 任务日志 ====================

@router.get("/logs", summary="获取任务日志列表")
async def get_task_logs(
    task_config_id: Optional[int] = Query(None, description="任务配置 ID"),
    status: Optional[str] = Query(None, description="执行状态"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量")
):
    """获取情绪分析任务执行日志"""
    try:
        result = task_service.get_task_logs(
            task_config_id=task_config_id,
            status=status,
            page=page,
            page_size=page_size
        )
        return {
            'success': True,
            'data': result['data'],
            'total': result['total'],
            'page': result['page'],
            'page_size': result['page_size']
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/logs/{log_id}", summary="获取单个任务日志")
async def get_task_log(log_id: int):
    """获取指定任务执行日志的详细信息"""
    try:
        from src.storage.sqlalchemy_db import get_database
        from src.storage.task import SentimentTaskLog
        from config import get_config
        
        config = get_config()
        db = get_database(config.database.path)
        
        with db.session_scope() as session:
            log = session.query(SentimentTaskLog).filter(
                SentimentTaskLog.id == log_id
            ).first()
            
            if not log:
                raise HTTPException(status_code=404, detail="日志记录不存在")
            
            log_data = log.to_dict()
        
        return {
            'success': True,
            'data': log_data
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
