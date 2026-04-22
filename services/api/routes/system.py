"""
系统管理 API - 服务状态检测和控制
调用 monitor 模块实现系统监控功能
"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Dict, Any

from src.monitor.system_monitor import (
    get_system_status,
    stop_service,
    start_service,
    update_heartbeat,
    health_check
)

router = APIRouter()


class ServiceControl(BaseModel):
    """服务控制请求"""
    action: str  # start, stop, restart


@router.get("/system/status")
async def get_system_status_api():
    """获取所有服务状态（调用 monitor 模块）"""
    return get_system_status()


@router.post("/system/control")
async def control_service(service: str, control: ServiceControl):
    """控制服务（启动/停止/重启）（调用 monitor 模块）"""
    
    if service not in ['api', 'celery']:
        raise HTTPException(status_code=400, detail="不支持的服务类型")
    
    action = control.action
    
    if action == 'stop':
        return await stop_service(service)
    elif action == 'start':
        return await start_service(service)
    elif action == 'restart':
        await stop_service(service)
        import asyncio
        await asyncio.sleep(2)  # 等待 2 秒
        return await start_service(service)
    else:
        raise HTTPException(status_code=400, detail="不支持的操作")


@router.post("/system/heartbeat")
async def register_heartbeat(service: str):
    """服务注册心跳（调用 monitor 模块）"""
    if service not in ['api', 'celery']:
        raise HTTPException(status_code=400, detail="不支持的服务类型")
    
    update_heartbeat(service)
    from datetime import datetime
    return {
        'success': True,
        'message': f'{service} 心跳已注册',
        'timestamp': datetime.now().isoformat()
    }


@router.get("/system/health")
async def health_check_api():
    """健康检查（调用 monitor 模块）"""
    return health_check()
