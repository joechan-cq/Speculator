"""
采集任务配置 API 路由
"""
from fastapi import APIRouter, HTTPException
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field

from src.collector.collect_task_config_service import TaskConfigService
from src.collector.collect_task_scheduler import run_task_by_config, get_task_status
from src.monitor.logger import services_logger
from config import get_config

config = get_config()

router = APIRouter(prefix="/collector-tasks", tags=["采集任务管理"])


# Pydantic 模型
class TaskCreateRequest(BaseModel):
    """创建任务请求"""
    name: str = Field(..., description="任务名称", min_length=1, max_length=100)
    task_type: str = Field(..., description="任务类型：stock/sector/market")
    description: Optional[str] = Field(None, description="任务描述", max_length=500)
    target_code: Optional[str] = Field(None, description="目标代码（股票代码/板块名称）")
    target_name: Optional[str] = Field(None, description="目标名称")
    cron_expression: Optional[str] = Field(None, description="Cron 表达式（如：0 */2 * * * 表示每 2 小时）")
    retry_times: int = Field(3, description="重试次数", ge=0)
    retry_interval: int = Field(60, description="重试间隔（秒）", ge=10)
    data_sources: Optional[List[str]] = Field(default_factory=list, description="数据源列表")
    extra_params: Optional[Dict[str, Any]] = Field(default_factory=dict, description="扩展参数")


class TaskUpdateRequest(BaseModel):
    """更新任务请求"""
    name: Optional[str] = Field(None, description="任务名称", min_length=1, max_length=100)
    description: Optional[str] = Field(None, description="任务描述", max_length=500)
    target_code: Optional[str] = Field(None, description="目标代码")
    target_name: Optional[str] = Field(None, description="目标名称")
    cron_expression: Optional[str] = Field(None, description="Cron 表达式（如：0 */2 * * * 表示每 2 小时）")
    retry_times: Optional[int] = Field(None, description="重试次数", ge=0)
    retry_interval: Optional[int] = Field(None, description="重试间隔（秒）", ge=10)
    data_sources: Optional[List[str]] = Field(None, description="数据源列表")
    enabled: Optional[bool] = Field(None, description="是否启用")
    extra_params: Optional[Dict[str, Any]] = Field(None, description="扩展参数")


@router.get("/list", response_model=List[Dict[str, Any]])
async def get_all_tasks(enabled_only: bool = False):
    """
    获取所有采集任务配置
    
    Args:
        enabled_only: 是否只获取启用的任务
        
    Returns:
        List[Dict]: 任务配置列表
    """
    from src.tasks.registry import task_registry
    
    with TaskConfigService() as service:
        tasks = service.get_all_tasks(enabled_only)
        # 添加实时状态
        result = []
        for task in tasks:
            task_dict = task.to_dict()
            task_id = int(task.id)  # type: ignore[assignment]
            status = get_task_status(task_id)
            task_dict['current_status'] = status
            
            # 从任务注册表获取最新的 next_run
            task_instance = task_registry.get_task(task_id, 'collector')
            if task_instance:
                task_dict['next_run'] = task_instance.next_run.isoformat() if task_instance.next_run else None
                task_dict['last_run'] = task_instance.last_run_time.isoformat() if task_instance.last_run_time else None
            
            result.append(task_dict)
        return result


@router.get("/{task_id}", response_model=Dict[str, Any])
async def get_task(task_id: int):
    """
    获取单个任务配置
    
    Args:
        task_id: 任务 ID
        
    Returns:
        Dict: 任务配置信息
    """
    with TaskConfigService() as service:
        task = service.get_task(task_id)
        if not task:
            raise HTTPException(status_code=404, detail="任务不存在")
        
        task_dict = task.to_dict()
        status = get_task_status(task_id)
        task_dict['current_status'] = status
        return task_dict


@router.post("/create", response_model=Dict[str, Any])
async def create_task(request: TaskCreateRequest):
    """
    创建采集任务
    
    Args:
        request: 创建任务请求
        
    Returns:
        Dict: 创建的任务信息
    """
    # 验证参数
    if request.task_type == 'stock' and not request.target_code:
        raise HTTPException(status_code=400, detail="个股任务需要提供股票代码")
    elif request.task_type == 'sector' and not request.target_name:
        raise HTTPException(status_code=400, detail="板块任务需要提供板块名称")
    elif request.task_type == 'market':
        # 市场任务不需要额外参数
        request.target_code = 'all'
        request.target_name = '市场'
    
    # 计算下次执行时间
    next_run = None
    if request.cron_expression:
        next_run = TaskConfigService.calculate_next_run(request.cron_expression)
    
    task_data = {
        'name': request.name,
        'task_type': request.task_type,
        'description': request.description,
        'target_code': request.target_code,
        'target_name': request.target_name,
        'cron_expression': request.cron_expression,
        'next_run': next_run,
        'retry_times': request.retry_times,
        'retry_interval': request.retry_interval,
        'data_sources': request.data_sources,
        'extra_params': request.extra_params,
        'enabled': True,
        'is_running': False
    }
    
    with TaskConfigService() as service:
        task = service.create_task(task_data)
        
        # 同步注册到 task_queue
        try:
            from src.storage.redis_task_queue import redis_task_queue
            task_id = int(task.id)  # type: ignore[assignment]
            redis_task_queue.add_task(task_id, 'collector')
            services_logger.info(f"已注册任务到 task_queue: {task_id}")
        except Exception as e:
            services_logger.warning(f"注册任务失败：{e}")
        
        return {'success': True, 'task': task.to_dict()}


@router.put("/{task_id}/update", response_model=Dict[str, Any])
async def update_task(task_id: int, request: TaskUpdateRequest):
    """
    更新任务配置
    
    Args:
        task_id: 任务 ID
        request: 更新请求
        
    Returns:
        Dict: 更新结果
    """
    update_data = request.model_dump(exclude_unset=True)
    
    # 如果更新了 cron_expression，计算下次执行时间
    if 'cron_expression' in update_data and update_data['cron_expression']:
        update_data['next_run'] = TaskConfigService.calculate_next_run(update_data['cron_expression'])
        services_logger.info(f"已计算下次执行时间：{update_data['next_run']}")
    
    with TaskConfigService() as service:
        task = service.update_task(task_id, update_data)
        if not task:
            raise HTTPException(status_code=404, detail="任务不存在")
        
        # 如果任务已启用，更新 task_queue
        if task.enabled is True:  # type: ignore[comparison]
            try:
                from src.storage.redis_task_queue import redis_task_queue
                redis_task_queue.add_task(task_id, 'collector')
                services_logger.info(f"已更新 task_queue: {task_id}")
                
                # 通过 WebSocket 推送任务配置更新
                from services.api.websocket_manager import ws_manager
                await ws_manager.broadcast_event(
                    event_type='task_updated',
                    data={
                        'task_id': f'collector:{task_id}',
                        'task_name': task.name,
                        'updates': update_data
                    },
                    channel='tasks'
                )
            except Exception as e:
                services_logger.warning(f"更新 task_registry 失败：{e}")
        
        return {'success': True, 'task': task.to_dict()}


@router.delete("/{task_id}/delete")
async def delete_task(task_id: int):
    """
    删除任务配置
    
    Args:
        task_id: 任务 ID
        
    Returns:
        Dict: 删除结果
    """
    with TaskConfigService() as service:
        success = service.delete_task(task_id)
        if not success:
            raise HTTPException(status_code=404, detail="任务不存在")
        
        # 清理 Redis 中的任务状态
        try:
            from src.storage.redis_client import get_redis_client
            redis_client = get_redis_client(db=2)
            redis_key = f"task:status:{task_id}"
            redis_client.delete(redis_key)
            services_logger.info(f"已清理任务 Redis 状态：{redis_key}")
        except Exception as e:
            services_logger.warning(f"清理 Redis 状态失败：{e}")
        
        # 同步从 task_queue 移除
        try:
            from src.storage.redis_task_queue import redis_task_queue
            redis_task_queue.remove_task(task_id, 'collector')
            services_logger.info(f"已从 task_queue 移除：{task_id}")
        except Exception as e:
            services_logger.warning(f"从 task_queue 移除失败：{e}")
        
        # 通过 WebSocket 推送任务删除事件
        try:
            from services.api.websocket_manager import ws_manager
            await ws_manager.broadcast_event(
                event_type='task_deleted',
                data={
                    'task_id': f'collector:{task_id}',
                    'action': 'deleted'
                },
                channel='tasks'
            )
        except Exception as e:
            services_logger.warning(f"WebSocket 推送失败：{e}")
        
        return {'success': True, 'message': '任务已删除'}


@router.post("/{task_id}/enable")
async def enable_task(task_id: int):
    """启用任务"""
    with TaskConfigService() as service:
        task = service.enable_task(task_id)
        if not task:
            raise HTTPException(status_code=404, detail="任务不存在")
        
        # 计算下次执行时间
        cron_expr = task.cron_expression
        if cron_expr is not None and cron_expr != '':  # type: ignore[comparison]
            try:
                from datetime import datetime
                from croniter import croniter
                cron = croniter(cron_expr, datetime.now())  # type: ignore[arg-type]
                next_run = cron.get_next(datetime)
                service.update_task(task_id, {'next_run': next_run})
                services_logger.info(f"已计算下次执行时间：{next_run}")
            except Exception as e:
                services_logger.warning(f"计算下次执行时间失败：{e}")
        
        # 清理 Redis 中的旧状态，避免显示错误的运行状态
        try:
            from src.storage.redis_client import get_redis_client
            redis_client = get_redis_client(db=2)
            redis_key = f"task:status:{task_id}"
            redis_client.delete(redis_key)
            services_logger.info(f"已清理任务 Redis 状态：{redis_key}")
        except Exception as e:
            services_logger.warning(f"清理 Redis 状态失败：{e}")
        
        # 同步更新 task_queue
        try:
            from src.storage.redis_task_queue import redis_task_queue
            redis_task_queue.add_task(task_id, 'collector')
            services_logger.info(f"已注册任务到 task_queue：{task_id}")
        except Exception as e:
            services_logger.warning(f"同步 task_queue 失败：{e}")
            import traceback
            traceback.print_exc()
        
        # 通过 WebSocket 推送任务状态变化
        try:
            from services.api.websocket_manager import ws_manager
            await ws_manager.broadcast_event(
                event_type='task_status_changed',
                data={
                    'task_id': f'collector:{task_id}',
                    'task_name': task.name,
                    'enabled': True,
                    'action': 'enabled'
                },
                channel='tasks'
            )
        except Exception as e:
            services_logger.warning(f"WebSocket 推送失败：{e}")
        
        return {'success': True, 'task': task.to_dict()}


@router.post("/{task_id}/disable")
async def disable_task(task_id: int):
    """禁用任务"""
    with TaskConfigService() as service:
        task = service.disable_task(task_id)
        if not task:
            raise HTTPException(status_code=404, detail="任务不存在")
        
        # 同步从 task_queue 移除
        try:
            from src.storage.redis_task_queue import redis_task_queue
            redis_task_queue.remove_task(task_id, 'collector')
            services_logger.info(f"已从 task_queue 移除任务：{task_id}")
        except Exception as e:
            services_logger.warning(f"同步 task_queue 失败：{e}")
        
        # 通过 WebSocket 推送任务状态变化
        try:
            from services.api.websocket_manager import ws_manager
            await ws_manager.broadcast_event(
                event_type='task_status_changed',
                data={
                    'task_id': f'collector:{task_id}',
                    'task_name': task.name,
                    'enabled': False,
                    'action': 'disabled'
                },
                channel='tasks'
            )
        except Exception as e:
            services_logger.warning(f"WebSocket 推送失败：{e}")
        
        return {'success': True, 'task': task.to_dict()}


@router.post("/{task_id}/toggle-enable")
async def toggle_enable_task(task_id: int):
    """切换任务启用/禁用状态"""
    with TaskConfigService() as service:
        task = service.get_task(task_id)
        if not task:
            raise HTTPException(status_code=404, detail="任务不存在")
        
        # 切换状态
        enabled_val = bool(task.enabled)  # type: ignore[arg-type]
        new_enabled = not enabled_val
        task = service.update_task(task_id, {'enabled': new_enabled})
        
        # 同步更新 task_queue
        try:
            from src.storage.redis_task_queue import redis_task_queue
            
            if new_enabled:
                redis_task_queue.add_task(task_id, 'collector')
            else:
                redis_task_queue.remove_task(task_id, 'collector')
            
            services_logger.info(f"已切换任务状态：{task_id}, enabled={new_enabled}")
        except Exception as e:
            services_logger.warning(f"同步 task_queue 失败：{e}")
        
        # 通过 WebSocket 推送任务状态变化
        try:
            from services.api.websocket_manager import ws_manager
            if task:
                await ws_manager.broadcast_event(
                    event_type='task_status_changed',
                    data={
                        'task_id': f'collector:{task_id}',
                        'task_name': task.name,
                        'enabled': new_enabled,
                        'action': 'disabled' if not new_enabled else 'enabled'
                    },
                    channel='tasks'
                )
        except Exception as e:
            services_logger.warning(f"WebSocket 推送失败：{e}")
        
        if task:
            return {'success': True, 'task': task.to_dict()}
        else:
            raise HTTPException(status_code=404, detail="任务不存在")


@router.post("/{task_id}/run")
async def run_task(task_id: int):
    """
    立即执行任务
    
    Args:
        task_id: 任务 ID
        
    Returns:
        Dict: 执行结果
    """
    with TaskConfigService() as service:
        task = service.get_task(task_id)
        if not task:
            raise HTTPException(status_code=404, detail="任务不存在")
        
        # 检查是否已启用
        if not bool(task.enabled):  # type: ignore[arg-type]
            raise HTTPException(status_code=400, detail="任务已禁用，请先启用")
        
        # 执行任务
        run_task_by_config(task)
        
        return {
            'success': True, 
            'message': '任务已提交执行',
            'task': task.to_dict()
        }


@router.post("/{task_id}/stop")
async def stop_task(task_id: int):
    """
    停止任务
    
    Args:
        task_id: 任务 ID
        
    Returns:
        Dict: 停止结果
    """
    with TaskConfigService() as service:
        task = service.get_task(task_id)
        if not task:
            raise HTTPException(status_code=404, detail="任务不存在")
        
        service.stop_task(task_id)
        
        return {'success': True, 'task': task.to_dict()}


@router.post("/{task_id}/cancel")
async def cancel_task(task_id: int):
    """
    取消正在执行的任务
    
    Args:
        task_id: 任务 ID
        
    Returns:
        Dict: 取消结果
    """
    from src.collector.collect_task_scheduler import cancel_task_by_config
    from src.collector.collect_task_config_service import TaskConfigService
    
    with TaskConfigService() as service:
        task = service.get_task(task_id)
        if not task:
            raise HTTPException(status_code=404, detail="任务不存在")
        
        if not bool(task.is_running):  # type: ignore[arg-type]
            raise HTTPException(status_code=400, detail="任务未在执行中，无法取消")
    
    cancel_task_by_config(task_id)
    
    return {
        'success': True,
        'message': '任务已取消'
    }


@router.get("/stats/summary")
async def get_stats_summary():
    """
    获取任务统计摘要
    
    Returns:
        Dict: 统计信息
    """
    with TaskConfigService() as service:
        all_tasks = service.get_all_tasks()
        
        # 真正正在运行的任务（is_running = True）
        running_tasks = service.get_running_tasks()
        
        # 已启用但当前未运行的任务
        enabled_not_running = [t for t in all_tasks if bool(t.enabled) and not bool(t.is_running)]  # type: ignore[arg-type]
        
        total_news = sum(int(task.total_collected) for task in all_tasks)  # type: ignore[arg-type]
        total_runs = sum(int(task.total_runs) for task in all_tasks)  # type: ignore[arg-type]
        success_runs = sum(int(task.success_runs) for task in all_tasks)  # type: ignore[arg-type]
        failed_runs = sum(int(task.failed_runs) for task in all_tasks)  # type: ignore[arg-type]
        
        return {
            'total_tasks': len(all_tasks),
            'running_tasks': len(running_tasks),  # 真正在运行的任务数
            'enabled_tasks': len([t for t in all_tasks if bool(t.enabled)]),  # 已启用的任务数  # type: ignore[arg-type]
            'pending_tasks': len(enabled_not_running),  # 已启用但未运行的任务数
            'total_news': total_news,
            'total_runs': total_runs,
            'success_runs': success_runs,
            'failed_runs': failed_runs,
            'success_rate': round(success_runs / total_runs * 100, 2) if total_runs > 0 else 0
        }
