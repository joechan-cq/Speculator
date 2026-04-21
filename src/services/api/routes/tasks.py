"""
任务管理 API 路由
提供通用任务管理接口
"""
from fastapi import APIRouter, HTTPException
from typing import List, Dict, Any
from datetime import datetime

from src.services.tasks.registry import task_registry
from src.services.tasks.base_task import TaskStatus


router = APIRouter(prefix="/tasks", tags=["任务管理"])


@router.get("/list", response_model=List[Dict[str, Any]])
async def get_all_tasks():
    """
    获取所有任务（用于展示）
    
    规则：
    - 正在执行的任务：全部显示
    - 待执行的任务：每种类型只显示下一个
    
    Returns:
        List[Dict]: 任务列表
    """
    tasks = task_registry.get_tasks_for_display()
    return [task.to_dict() for task in tasks]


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
    启动任务
    
    Args:
        task_id: 任务 ID
    """
    task = task_registry.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    
    if not task.enabled:
        raise HTTPException(status_code=400, detail="任务已禁用")
    
    if task.status == TaskStatus.RUNNING:
        raise HTTPException(status_code=400, detail="任务正在执行中")
    
    # 异步执行任务
    import asyncio
    asyncio.create_task(task.execute())
    
    return {'success': True, 'message': '任务已启动'}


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
    
    task.mark_stopped()
    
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
    获取任务统计摘要
    
    Returns:
        Dict: 统计信息
    """
    all_tasks = task_registry.get_all_tasks()
    running_tasks = task_registry.get_running_tasks()
    pending_tasks = task_registry.get_pending_tasks()
    
    # 计算启用数量
    enabled_tasks = sum(1 for t in all_tasks if t.enabled)
    
    # 计算成功率
    total_runs = sum(t.total_runs for t in all_tasks)
    success_runs = sum(t.success_runs for t in all_tasks)
    success_rate = round((success_runs / total_runs * 100), 2) if total_runs > 0 else 0.0
    
    return {
        'total_tasks': len(all_tasks),
        'running_tasks': len(running_tasks),
        'pending_tasks': len(pending_tasks),
        'enabled_tasks': enabled_tasks,
        'total_runs': total_runs,
        'success_runs': success_runs,
        'failed_runs': sum(t.failed_runs for t in all_tasks),
        'success_rate': success_rate
    }


@router.post("/init")
async def init_tasks():
    """
    手动触发任务初始化（用于调试）
    
    Returns:
        Dict: 初始化结果
    """
    from src.services.tasks.init_tasks import initialize_tasks
    
    try:
        initialize_tasks()
        return {
            'success': True,
            'message': '任务初始化完成',
            'task_count': len(task_registry.get_all_tasks())
        }
    except Exception as e:
        return {
            'success': False,
            'message': str(e)
        }
