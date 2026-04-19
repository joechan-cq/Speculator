"""
新闻采集 API 路由
"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Optional

from src.services.services.collector_service import NewsCollectorService

router = APIRouter(prefix="/collector", tags=["新闻采集"])

# 服务实例
collector_service = NewsCollectorService()


class StartRequest(BaseModel):
    """启动采集请求"""
    stock_codes: List[str]
    immediate: bool = False


class CollectNowRequest(BaseModel):
    """立即采集请求"""
    stock_codes: Optional[List[str]] = None


class ConfigUpdateRequest(BaseModel):
    """配置更新请求"""
    batch_size: Optional[int] = None
    delay_between_requests: Optional[int] = None
    max_retries: Optional[int] = None
    schedule_interval: Optional[int] = None


@router.post("/start", summary="启动新闻采集服务")
async def start_collector(request: StartRequest):
    """
    启动新闻采集服务
    
    - **stock_codes**: 股票代码列表
    - **immediate**: 是否立即执行一次采集
    """
    result = collector_service.start(
        stock_codes=request.stock_codes,
        immediate=request.immediate
    )
    
    if result['success']:
        return result
    else:
        raise HTTPException(status_code=400, detail=result['message'])


@router.post("/stop", summary="停止新闻采集服务")
async def stop_collector():
    """停止新闻采集服务"""
    result = collector_service.stop()
    
    if result['success']:
        return result
    else:
        raise HTTPException(status_code=400, detail=result['message'])


@router.post("/collect-now", summary="立即执行采集")
async def collect_now(request: CollectNowRequest = None):
    """
    立即执行一次新闻采集
    
    - **stock_codes**: 股票代码列表（可选）
    """
    stock_codes = request.stock_codes if request else None
    result = collector_service.collect_now(stock_codes=stock_codes)
    
    if result['success']:
        return result
    else:
        raise HTTPException(status_code=400, detail=result['message'])


@router.get("/status", summary="获取服务状态")
async def get_status():
    """获取新闻采集服务的当前状态"""
    return collector_service.get_status()


@router.get("/task/{task_id}", summary="获取任务状态")
async def get_task_status(task_id: str):
    """
    获取指定任务的状态
    
    - **task_id**: 任务 ID
    """
    return collector_service.get_task_status(task_id)


@router.put("/config", summary="更新服务配置")
async def update_config(request: ConfigUpdateRequest):
    """
    更新新闻采集服务的配置
    
    - **batch_size**: 批量采集数量
    - **delay_between_requests**: 请求间隔（秒）
    - **max_retries**: 最大重试次数
    - **schedule_interval**: 定时任务间隔（秒）
    """
    config_data = request.dict(exclude_unset=True)
    
    if not config_data:
        raise HTTPException(status_code=400, detail="未提供配置项")
    
    result = collector_service.update_config(**config_data)
    
    if result['success']:
        return result
    else:
        raise HTTPException(status_code=400, detail=result['message'])
