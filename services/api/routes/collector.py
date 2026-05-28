"""
新闻采集 API 路由（重构版）
移除 start/stop，保留状态查询和立即采集
"""
import asyncio
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Optional

from services.services.collector_service import NewsCollectorService

router = APIRouter(prefix="/collector", tags=["新闻采集"])

# 服务实例
collector_service = NewsCollectorService()


class CollectNowRequest(BaseModel):
    """立即采集请求"""
    stock_codes: Optional[List[str]] = None


@router.get("/status", summary="获取服务状态")
async def get_status():
    """获取新闻采集服务的当前状态"""
    return await asyncio.to_thread(collector_service.get_status)


@router.post("/collect-now", summary="立即执行采集")
async def collect_now(request: Optional[CollectNowRequest] = None):
    """
    立即执行一次新闻采集

    - **stock_codes**: 股票代码列表（可选）
    """
    stock_codes = request.stock_codes if request else None
    result = await asyncio.to_thread(collector_service.collect_now, stock_codes=stock_codes)

    if result['success']:
        return result
    else:
        raise HTTPException(status_code=400, detail=result['message'])


@router.get("/task/{task_id}", summary="获取任务状态")
async def get_task_status(task_id: str):
    """
    获取指定任务的状态

    - **task_id**: 任务 ID
    """
    return await asyncio.to_thread(collector_service.get_task_status, task_id)
