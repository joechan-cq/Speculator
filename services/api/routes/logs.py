"""
日志管理 API 路由
提供日志查询、清理等功能
"""
from fastapi import APIRouter, HTTPException, Query
from typing import Optional, List
from services.services.log_service import LogService

router = APIRouter(prefix="/logs", tags=["日志管理"])

log_service = LogService()


@router.get("/modules")
async def get_modules():
    """
    获取所有有日志的模块
    
    Returns:
        List[str]: 模块名称列表
    """
    return log_service.get_modules()


@router.get("/modules/{module_name}/dates")
async def get_log_dates(module_name: str):
    """
    获取指定模块的日志日期列表
    
    Args:
        module_name: 模块名称
        
    Returns:
        List[str]: 日期列表（YYYY-MM-DD 格式）
    """
    return log_service.get_log_dates(module_name)


@router.get("/content")
async def get_log_content(
    module: str = Query(..., description="模块名称"),
    date: Optional[str] = Query(None, description="日期（YYYY-MM-DD）"),
    level: Optional[str] = Query(None, description="日志级别过滤"),
    keyword: Optional[str] = Query(None, description="关键词过滤"),
    lines: int = Query(1000, description="返回行数", ge=1, le=5000),
    offset: int = Query(0, description="偏移量", ge=0)
):
    """
    获取日志内容
    
    Args:
        module: 模块名称
        date: 日期（YYYY-MM-DD 格式）
        level: 日志级别过滤（DEBUG/INFO/WARNING/ERROR/CRITICAL）
        keyword: 关键词过滤
        lines: 返回行数
        offset: 偏移量
        
    Returns:
        Dict: 日志内容和统计信息
    """
    result = log_service.get_log_content(
        module_name=module,
        date=date,
        level=level,
        keyword=keyword,
        lines=lines,
        offset=offset
    )
    
    if not result['success']:
        raise HTTPException(status_code=400, detail=result.get('error', '未知错误'))
    
    return result


@router.post("/clear")
async def clear_logs(
    module: Optional[str] = Query(None, description="模块名称，不指定则清理所有"),
    date: Optional[str] = Query(None, description="日期，不指定则清理该模块所有日志")
):
    """
    清理日志文件
    
    Args:
        module: 模块名称
        date: 日期
        
    Returns:
        Dict: 清理结果
    """
    result = log_service.clear_logs(module_name=module, date=date)
    
    if not result['success'] and result['errors']:
        raise HTTPException(status_code=500, detail=result['errors'])
    
    return result


@router.get("/stats")
async def get_log_stats():
    """
    获取日志统计信息
    
    Returns:
        Dict: 统计信息
    """
    return log_service.get_log_stats()
