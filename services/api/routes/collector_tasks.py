"""
采集任务配置 API 路由
"""
from fastapi import APIRouter, HTTPException, Body
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field

from src.collector.task_config_service import TaskConfigService
from src.collector.task_scheduler import run_task_by_config, get_task_status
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
    collection_interval: int = Field(3600, description="采集间隔（秒）", ge=60)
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
    collection_interval: Optional[int] = Field(None, description="采集间隔（秒）", ge=60)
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
    with TaskConfigService() as service:
        tasks = service.get_all_tasks(enabled_only)
        # 添加实时状态
        result = []
        for task in tasks:
            task_dict = task.to_dict()
            status = get_task_status(task.id)
            task_dict['current_status'] = status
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
        status = get_task_status(task.id)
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
    
    task_data = {
        'name': request.name,
        'task_type': request.task_type,
        'description': request.description,
        'target_code': request.target_code,
        'target_name': request.target_name,
        'collection_interval': request.collection_interval,
        'retry_times': request.retry_times,
        'retry_interval': request.retry_interval,
        'extra_params': request.extra_params,
        'enabled': True,
        'is_running': False
    }
    
    with TaskConfigService() as service:
        task = service.create_task(task_data)
        
        # 同步注册到任务注册表
        try:
            from services.tasks.news_task import create_news_task_from_config
            registry_task = create_news_task_from_config(task.id)
            services_logger.info(f"已创建并注册新任务到注册表：news_{task.id}")
        except Exception as e:
            services_logger.warning(f"注册任务到注册表失败：{e}")
        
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
    update_data = request.dict(exclude_unset=True)
    
    with TaskConfigService() as service:
        task = service.update_task(task_id, update_data)
        if not task:
            raise HTTPException(status_code=404, detail="任务不存在")
        
        # 如果任务已启用且服务正在运行，更新任务注册表中的任务实例
        if task.enabled:
            try:
                from services.tasks.registry import task_registry
                from services.tasks.news_task import create_news_task_from_config
                
                # 检查任务是否已在注册表中
                existing_task = task_registry.get_task(f"news_{task_id}")
                if existing_task:
                    # 更新现有任务的配置
                    existing_task.interval = task.collection_interval
                    existing_task.extra_params['target_code'] = task.target_code
                    existing_task.extra_params['target_name'] = task.target_name
                    # 重新计算下次执行时间
                    from datetime import datetime, timedelta
                    existing_task.next_run_time = datetime.now() + timedelta(seconds=task.collection_interval)
                    services_logger.info(f"已更新任务注册表中的任务：news_{task_id}")
                    
                    # 通过 WebSocket 推送任务配置更新
                    from services.api.websocket_manager import ws_manager
                    await ws_manager.broadcast_event(
                        event_type='task_updated',
                        data={
                            'task_id': f'news_{task_id}',
                            'task_name': task.name,
                            'updates': update_data,
                            'next_run': existing_task.next_run_time.isoformat()
                        },
                        channel='tasks'
                    )
            except Exception as e:
                services_logger.warning(f"更新任务注册表失败：{e}")
        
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
        
        # 同步从任务注册表中移除
        try:
            from services.tasks.registry import task_registry
            registry_task_id = f"news_{task_id}"
            task_registry.unregister(registry_task_id)
            services_logger.info(f"已从任务注册表中移除：{registry_task_id}")
        except Exception as e:
            services_logger.warning(f"从任务注册表移除失败：{e}")
        
        # 通过 WebSocket 推送任务删除事件
        try:
            from services.api.websocket_manager import ws_manager
            await ws_manager.broadcast_event(
                event_type='task_deleted',
                data={
                    'task_id': f'news_{task_id}',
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
        
        # 同步更新任务注册表中的任务实例
        try:
            from services.tasks.registry import task_registry
            from services.tasks.news_task import create_news_task_from_config
            
            registry_task_id = f"news_{task_id}"
            registry_task = task_registry.get_task(registry_task_id)
            
            if registry_task:
                # 任务已存在，更新状态
                registry_task.enabled = True
                # 重新计算下次执行时间
                from datetime import datetime, timedelta
                registry_task.next_run_time = datetime.now() + timedelta(seconds=task.collection_interval)
                # 将状态从 STOPPED 改为 PENDING，使其出现在任务队列中
                registry_task.mark_pending()
                services_logger.info(f"已启用任务注册表中的任务：{registry_task_id}")
            else:
                # 任务不存在，创建并注册（create_news_task_from_config 内部会自动注册）
                registry_task = create_news_task_from_config(task_id)
                services_logger.info(f"已创建并注册新任务：{registry_task_id}")
        except Exception as e:
            services_logger.warning(f"同步任务注册表失败：{e}")
            import traceback
            traceback.print_exc()
        
        # 通过 WebSocket 推送任务状态变化
        try:
            from services.api.websocket_manager import ws_manager
            await ws_manager.broadcast_event(
                event_type='task_status_changed',
                data={
                    'task_id': f'news_{task_id}',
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
        
        # 同步更新任务注册表中的任务实例
        try:
            from services.tasks.registry import task_registry
            registry_task = task_registry.get_task(f"news_{task_id}")
            if registry_task:
                registry_task.enabled = False
                # 禁用时清除下次执行时间
                registry_task.next_run_time = None
                registry_task.mark_stopped()
                services_logger.info(f"已禁用任务注册表中的任务：news_{task_id}")
        except Exception as e:
            services_logger.warning(f"同步任务注册表失败：{e}")
        
        # 通过 WebSocket 推送任务状态变化
        try:
            from services.api.websocket_manager import ws_manager
            await ws_manager.broadcast_event(
                event_type='task_status_changed',
                data={
                    'task_id': f'news_{task_id}',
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
        new_enabled = not task.enabled
        task = service.update_task(task_id, {'enabled': new_enabled})
        
        # 同步更新任务注册表中的任务实例
        try:
            from services.tasks.registry import task_registry
            registry_task = task_registry.get_task(f"news_{task_id}")
            if registry_task:
                registry_task.enabled = new_enabled
                if not new_enabled:
                    # 禁用时清除下次执行时间
                    registry_task.next_run_time = None
                    registry_task.mark_stopped()
                else:
                    # 启用时重新计算下次执行时间
                    from datetime import datetime, timedelta
                    registry_task.next_run_time = datetime.now() + timedelta(seconds=task.collection_interval)
                    # 将状态从 STOPPED 改为 PENDING，使其出现在任务队列中
                    registry_task.mark_pending()
                services_logger.info(f"已同步任务注册表状态：news_{task_id} = {new_enabled}")
        except Exception as e:
            services_logger.warning(f"同步任务注册表失败：{e}")
        
        # 通过 WebSocket 推送任务状态变化
        try:
            from services.api.websocket_manager import ws_manager
            await ws_manager.broadcast_event(
                event_type='task_status_changed',
                data={
                    'task_id': f'news_{task_id}',
                    'task_name': task.name,
                    'enabled': new_enabled,
                    'action': 'disabled' if not new_enabled else 'enabled'
                },
                channel='tasks'
            )
        except Exception as e:
            services_logger.warning(f"WebSocket 推送失败：{e}")
        
        return {'success': True, 'task': task.to_dict()}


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
        if not task.enabled:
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
        enabled_not_running = [t for t in all_tasks if t.enabled and not t.is_running]
        
        total_news = sum(task.total_news for task in all_tasks)
        total_runs = sum(task.total_runs for task in all_tasks)
        success_runs = sum(task.success_runs for task in all_tasks)
        failed_runs = sum(task.failed_runs for task in all_tasks)
        
        return {
            'total_tasks': len(all_tasks),
            'running_tasks': len(running_tasks),  # 真正在运行的任务数
            'enabled_tasks': len([t for t in all_tasks if t.enabled]),  # 已启用的任务数
            'pending_tasks': len(enabled_not_running),  # 已启用但未运行的任务数
            'total_news': total_news,
            'total_runs': total_runs,
            'success_runs': success_runs,
            'failed_runs': failed_runs,
            'success_rate': round(success_runs / total_runs * 100, 2) if total_runs > 0 else 0
        }
