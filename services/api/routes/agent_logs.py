"""
Agent 日志 API 路由
提供 Agent 日志查询、会话详情等功能
"""

from fastapi import APIRouter, HTTPException, Query
from typing import Optional, List, Any, Dict
from services.services.agent_log_service import agent_log_service

router = APIRouter(prefix="/agent-logs", tags=["Agent 日志"])


@router.get("/sessions", summary="获取 Agent 会话列表")
async def get_agent_sessions(
    date: Optional[str] = Query(None, description="日期（YYYY-MM-DD），不指定则返回所有")
) -> List[Dict[str, Any]]:
    """
    获取所有 Agent 会话列表
    
    Args:
        date: 日期（YYYY-MM-DD），不指定则返回所有
        
    Returns:
        会话列表，每个会话包含：
        - session_id: 会话 ID
        - start_time: 开始时间
        - end_time: 结束时间
        - input: 用户输入
        - iterations: 迭代次数
        - tools_used: 使用的工具数
        - has_error: 是否有错误
    """
    return agent_log_service.get_sessions(date=date)


@router.get("/sessions/{session_id}", summary="获取 Agent 会话详情")
async def get_agent_session_detail(session_id: str) -> Dict[str, Any]:
    """
    获取 Agent 会话详细信息
    
    Args:
        session_id: 会话 ID
        
    Returns:
        会话详细信息，包含完整的对话和工具调用记录
    """
    detail = agent_log_service.get_session_detail(session_id)
    
    if not detail:
        raise HTTPException(status_code=404, detail="会话不存在")
    
    return detail


@router.get("/stats", summary="获取 Agent 统计信息")
async def get_agent_stats() -> Dict[str, Any]:
    """
    获取 Agent 统计信息
    
    Returns:
        统计信息字典，包含：
        - total_sessions: 总会话数
        - total_tools_used: 总工具调用数
        - total_iterations: 总迭代次数
        - error_sessions: 错误会话数
        - success_rate: 成功率
        - avg_tools_per_session: 平均每会话工具数
        - avg_iterations_per_session: 平均每会话迭代数
        - daily_stats: 每日统计
    """
    return agent_log_service.get_stats()
