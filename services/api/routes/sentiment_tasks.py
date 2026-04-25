"""
情绪分析任务管理 API 路由
"""
from fastapi import APIRouter, HTTPException, Query
from typing import Optional
from pydantic import BaseModel, Field
from services.services.sentiment_task_service import SentimentTaskService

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
    schedule_interval: float = Field(default=0, description="调度间隔（秒），0 表示手动执行", ge=0)
    enabled: bool = Field(default=True, description="是否启用")


class TaskConfigUpdate(BaseModel):
    """更新任务配置请求"""
    name: Optional[str] = Field(None, description="任务名称", min_length=1, max_length=100)
    description: Optional[str] = Field(None, description="任务描述")
    task_type: Optional[str] = Field(None, description="任务类型：manual/scheduled/trigger")
    time_range_hours: Optional[int] = Field(None, description="时间范围（小时），0 表示不限")
    batch_size: Optional[int] = Field(None, description="每批次处理数量", ge=1, le=100)
    schedule_interval: Optional[float] = Field(None, description="调度间隔（秒），0 表示手动执行", ge=0)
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
        from src.tasks.registry import task_registry
        
        result = task_service.get_task_configs(
            enabled=enabled,
            task_type=task_type,
            page=page,
            page_size=page_size
        )
        
        # 添加实时状态
        configs = result['data']
        for config in configs:
            task = task_registry.get_task(config['id'])
            if task:
                config['is_running'] = task.status.value == 'running'
                config['status'] = task.status.value
            else:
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
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/configs", summary="创建任务配置")
async def create_task_config(config_data: TaskConfigCreate):
    """创建新的情绪分析任务配置"""
    try:
        task_id = task_service.create_task_config(config_data.dict())
        
        # 加载任务到注册表
        from src.tasks.registry import task_registry
        task_registry.reload_task(task_id)
        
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
        success = task_service.update_task_config(task_id, config_data.dict(exclude_unset=True))
        if not success:
            raise HTTPException(status_code=404, detail="任务配置不存在")
        
        # 重新加载任务到注册表
        from src.tasks.registry import task_registry
        task_registry.reload_task(task_id)
        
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
        
        # 从注册表移除任务
        from src.tasks.registry import task_registry
        task_registry.remove_task(task_id)
        
        return {
            'success': True,
            'message': '任务配置删除成功'
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==================== 任务执行 ====================

@router.post("/execute/{task_id}", summary="执行任务")
async def execute_task(task_id: int):
    """立即执行情绪分析任务"""
    try:
        from src.tasks.registry import task_registry
        
        # 从注册表获取任务
        task = task_registry.get_task(task_id)
        if not task:
            raise HTTPException(status_code=404, detail="任务不存在或未启用")
        
        if task.status == TaskStatus.RUNNING:
            raise HTTPException(status_code=400, detail="任务正在执行中")
        
        # 异步执行任务，不阻塞事件循环
        import asyncio
        asyncio.create_task(task.execute())
        
        return {
            'success': True,
            'message': '任务已启动，请在任务队列中查看执行状态'
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/cancel/{task_id}", summary="取消任务")
async def cancel_task(task_id: int):
    """取消正在执行的情绪分析任务"""
    try:
        from src.tasks.registry import task_registry
        
        # 从注册表获取任务
        task = task_registry.get_task(task_id)
        if not task:
            raise HTTPException(status_code=404, detail="任务不存在或未启用")
        
        if task.status != TaskStatus.RUNNING:
            raise HTTPException(status_code=400, detail="任务未在执行中，无法取消")
        
        # 取消任务
        task.cancel()
        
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
        db_path = task_service.db_path
        from src.storage.database import Database
        
        db = Database(db_path)
        query = """
            SELECT * FROM sentiment_task_log
            WHERE id = :id
        """
        cursor = db.execute(query, {'id': log_id})
        row = cursor.fetchone()
        
        if not row:
            raise HTTPException(status_code=404, detail="日志记录不存在")
        
        log_data = task_service._log_row_to_dict(row)
        
        return {
            'success': True,
            'data': log_data
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
