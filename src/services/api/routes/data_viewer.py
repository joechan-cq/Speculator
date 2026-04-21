"""
数据查看 API 路由
调用 data_viewer_service 实现数据查看功能
"""
from fastapi import APIRouter, HTTPException, Query
from typing import List, Dict, Any, Optional

# 调用 services 层
from src.services.services.data_viewer_service import DataViewerService

router = APIRouter(prefix="/data", tags=["数据查看"])

# 服务实例
data_viewer_service = DataViewerService()


@router.get("/tables")
async def get_tables():
    """获取所有可查看的表"""
    return data_viewer_service.get_tables()


@router.get("/news")
async def get_news_data(
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
    news_type: Optional[str] = Query(None, description="新闻类型"),
    target_code: Optional[str] = Query(None, description="目标代码"),
    keyword: Optional[str] = Query(None, description="关键词")
):
    """查询新闻数据"""
    try:
        return data_viewer_service.get_news_data(
            page=page,
            page_size=page_size,
            news_type=news_type,
            target_code=target_code,
            keyword=keyword
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/collection-log")
async def get_collection_log(
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
    status: Optional[str] = Query(None, description="状态"),
    source: Optional[str] = Query(None, description="数据源")
):
    """查询采集日志"""
    try:
        return data_viewer_service.get_collection_log(
            page=page,
            page_size=page_size,
            status=status,
            source=source
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/task-configs")
async def get_task_configs(
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
    enabled: Optional[bool] = Query(None, description="是否启用"),
    task_type: Optional[str] = Query(None, description="任务类型")
):
    """查询任务配置"""
    try:
        return data_viewer_service.get_task_configs(
            page=page,
            page_size=page_size,
            enabled=enabled,
            task_type=task_type
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/config")
async def get_system_config():
    """查询系统配置"""
    try:
        return data_viewer_service.get_system_config()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
