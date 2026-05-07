"""
系统管理 API - 服务状态检测和控制
调用 monitor 模块实现系统监控功能
"""
from fastapi import APIRouter, HTTPException, Body
from pydantic import BaseModel
from typing import Dict, Any, Optional

from src.monitor.system_monitor import (
    get_system_status,
    stop_service,
    start_service,
    update_heartbeat,
    health_check
)
from services.services.config_service import get_config_service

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


# ==================== MCP Server 状态管理 ====================

@router.get("/system/mcp/status")
async def get_mcp_servers_status():
    """获取所有 MCP Server 的运行状态"""
    try:
        from src.agents.mcp.server_manager import global_mcp_server_manager
        from config import get_config
        
        # 1. 获取配置
        config = get_config()
        mcp_config = config.mcp if hasattr(config, 'mcp') else None
        enabled = mcp_config.enabled if mcp_config else True
        
        # 2. 获取所有 Server 状态（从内存中）
        servers = global_mcp_server_manager.get_all_status()
        
        # 3. 统计运行中的数量
        running_count = sum(1 for s in servers if s['running'])
        
        return {
            'success': True,
            'enabled': enabled,
            'servers': servers,
            'running': running_count,
            'total': len(servers)
        }
        
    except Exception as e:
        from src.monitor.logger import services_logger
        services_logger.error(f"获取 MCP Server 状态失败：{e}")
        raise HTTPException(status_code=500, detail=f"获取状态失败：{str(e)}")


# ==================== 系统配置管理 ====================

class LLMConfigRequest(BaseModel):
    """大模型配置请求"""
    api_key: Optional[str] = None
    model: Optional[str] = None
    base_url: Optional[str] = None
    temperature: Optional[float] = None
    max_tokens: Optional[int] = None
    sentiment_prompt: Optional[str] = None


@router.get("/system/config")
async def get_system_config():
    """获取系统配置"""
    try:
        config_service = get_config_service()
        
        # 获取大模型配置
        llm_config = config_service.get_llm_config()
        
        # 隐藏 API 密钥（只显示前 8 位和后 4 位）
        api_key = llm_config.get('api_key', '')
        if api_key and len(api_key) > 12:
            llm_config['api_key_masked'] = f"{api_key[:8]}****{api_key[-4:]}"
        else:
            llm_config['api_key_masked'] = '未配置'
        
        return {
            'success': True,
            'config': {
                'llm': llm_config
            }
        }
    except Exception as e:
        logger.error(f"获取系统配置失败：{e}")
        raise HTTPException(status_code=500, detail=f"获取配置失败：{str(e)}")


@router.post("/system/config/llm")
async def update_llm_config(request: LLMConfigRequest):
    """
    更新大模型配置
    
    Args:
        request: LLM 配置请求
        
    Returns:
        Dict: 更新结果
    """
    try:
        config_service = get_config_service()
        
        # 转换为字典（只包含非 None 值）
        llm_config = {
            k: v for k, v in request.dict().items() 
            if v is not None and v != ''
        }
        
        if not llm_config:
            raise HTTPException(status_code=400, detail="没有提供要更新的配置项")
        
        # 更新配置
        success = config_service.update_llm_config(llm_config)
        
        if success:
            # 重新加载全局配置
            from config import reload_config
            reload_config()
            
            return {
                'success': True,
                'message': '大模型配置已更新',
                'updated_fields': list(llm_config.keys())
            }
        else:
            raise HTTPException(status_code=500, detail="更新配置失败")
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"更新大模型配置失败：{e}")
        raise HTTPException(status_code=500, detail=f"更新配置失败：{str(e)}")


@router.post("/system/config/reload")
async def reload_system_config():
    """重新加载系统配置"""
    try:
        from config import reload_config
        reload_config()
        
        return {
            'success': True,
            'message': '系统配置已重新加载'
        }
    except Exception as e:
        logger.error(f"重新加载配置失败：{e}")
        raise HTTPException(status_code=500, detail=f"重新加载配置失败：{str(e)}")


# 添加 logger
from src.monitor.logger import get_services_logger
logger = get_services_logger()
