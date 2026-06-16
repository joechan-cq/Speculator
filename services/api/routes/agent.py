"""
Agent API Routes
AI Agent API 路由
"""

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import Any, Dict, Optional
import json

from services.services.agent_service import get_agent_service, init_agent_service
from src.monitor.logger import get_services_logger

logger = get_services_logger()

router = APIRouter(prefix="/agent", tags=["AI Agent"])


class AnalysisRequest(BaseModel):
    """分析请求"""
    symbol: str
    analysis_type: str = "ai"
    days: int = 60
    use_ai: bool = True


class LLMConfigRequest(BaseModel):
    """LLM 配置请求"""
    api_key: Optional[str] = None
    base_url: str = "https://api.openai.com/v1"
    model: str = "gpt-3.5-turbo"
    max_tokens: int = 2000
    temperature: float = 0.7
    timeout: int = 300


_AGENT_CONFIG_GETTERS = {
    'stock-analyst':  'get_stock_analyst_llm_config',
    'daily-report':   'get_daily_report_llm_config',
    'trading-agent':  'get_trading_agent_llm_config',
    'android-agent':  'get_android_agent_llm_config',
}
_AGENT_CONFIG_SETTERS = {
    'stock-analyst':  'update_stock_analyst_llm_config',
    'daily-report':   'update_daily_report_llm_config',
    'trading-agent':  'update_trading_agent_llm_config',
    'android-agent':  'update_android_agent_llm_config',
}


@router.post("/analyze")
async def analyze_stock(request: AnalysisRequest):
    """
    分析股票
    
    Args:
        request: 分析请求
    
    Returns:
        分析结果
    """
    try:
        service = get_agent_service()

        result = await service.analyze_stock_async(
            symbol=request.symbol,
            analysis_type=request.analysis_type,
            days=request.days
        )

        # 总是返回 200，让前端接收结果（即使有部分错误）
        # 前端可以根据 result.success 和 result.errors 判断
        return {
            "code": 200,
            "message": "分析完成",
            "data": result
        }

    except Exception as e:
        logger.error(f"分析股票失败：{e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/analyze/stream")
async def analyze_stock_stream(request: AnalysisRequest):
    """
    流式分析股票（SSE）
    
    Args:
        request: 分析请求
    
    Returns:
        SSE 流
    """
    try:
        service = get_agent_service()
        
        # 获取 Agent 实例
        agent = service._get_agent()
        
        async def generate():
            """生成 SSE 事件"""
            try:
                async for event in agent.analyze_stream(
                    symbol=request.symbol,
                    analysis_type=request.analysis_type,
                    days=request.days
                ):
                    # 转换为 SSE 格式
                    yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
            except Exception as e:
                logger.error(f"流式分析失败：{e}")
                # 发送错误事件
                yield f"data: {json.dumps({'type': 'error', 'message': str(e)}, ensure_ascii=False)}\n\n"
        
        return StreamingResponse(
            generate(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no"  # 禁用 Nginx 缓冲
            }
        )
            
    except Exception as e:
        logger.error(f"流式分析失败：{e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/config/llm")
async def update_llm_config(config: LLMConfigRequest):
    """
    更新 LLM 配置
    
    Args:
        config: LLM 配置
    
    Returns:
        配置结果
    """
    try:
        service = get_agent_service()
        
        # 更新配置
        service.update_llm_config({
            "api_key": config.api_key,
            "base_url": config.base_url,
            "model": config.model,
            "max_tokens": config.max_tokens,
            "temperature": config.temperature
        })
        
        return {
            "code": 200,
            "message": "配置更新成功",
            "data": {
                "model": config.model,
                "base_url": config.base_url,
                "configured": bool(config.api_key)
            }
        }
            
    except Exception as e:
        logger.error(f"更新 LLM 配置失败：{e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/config/{agent_type}")
async def get_agent_type_config(agent_type: str):
    """
    获取指定 Agent 的 LLM 配置

    agent_type: stock-analyst | daily-report | trading-agent
    """
    if agent_type not in _AGENT_CONFIG_GETTERS:
        raise HTTPException(status_code=404, detail=f"未知 agent 类型：{agent_type}")
    try:
        from services.services.config_service import get_config_service
        config_service = get_config_service()
        cfg = getattr(config_service, _AGENT_CONFIG_GETTERS[agent_type])()
        return {"code": 200, "message": "获取成功", "data": cfg}
    except Exception as e:
        logger.error(f"获取 {agent_type} LLM 配置失败：{e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/config/{agent_type}/llm")
async def update_agent_type_config(agent_type: str, config: LLMConfigRequest):
    """
    更新指定 Agent 的 LLM 配置

    agent_type: stock-analyst | daily-report | trading-agent
    """
    if agent_type not in _AGENT_CONFIG_SETTERS:
        raise HTTPException(status_code=404, detail=f"未知 agent 类型：{agent_type}")
    try:
        from services.services.config_service import get_config_service
        config_service = get_config_service()
        getattr(config_service, _AGENT_CONFIG_SETTERS[agent_type])({
            "api_key": config.api_key,
            "base_url": config.base_url,
            "model": config.model,
            "max_tokens": config.max_tokens,
            "temperature": config.temperature,
            "timeout": config.timeout,
        })
        return {
            "code": 200,
            "message": "配置更新成功",
            "data": {"model": config.model, "configured": bool(config.api_key)},
        }
    except Exception as e:
        logger.error(f"更新 {agent_type} LLM 配置失败：{e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/config")
async def get_llm_config():
    """
    获取 LLM 配置
    
    Returns:
        配置信息
    """
    try:
        # 从配置服务获取配置
        from services.services.config_service import get_config_service
        config_service = get_config_service()
        config = config_service.get_agent_llm_config()
        
        return {
            "code": 200,
            "message": "获取成功",
            "data": {
                "api_key": config.get('api_key', ''),
                "model": config.get('model', 'gpt-3.5-turbo'),
                "base_url": config.get('base_url', 'https://api.openai.com/v1'),
                "temperature": config.get('temperature', 0.7),
                "max_tokens": config.get('max_tokens', 2000),
            }
        }
            
    except Exception as e:
        logger.error(f"获取 LLM 配置失败：{e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/status")
async def get_status():
    """
    获取 Agent 服务状态
    
    Returns:
        状态信息
    """
    try:
        service = get_agent_service()
        status = service.get_status()
        
        return {
            "code": 200,
            "message": "获取成功",
            "data": status
        }
            
    except Exception as e:
        logger.error(f"获取状态失败：{e}")
        raise HTTPException(status_code=500, detail=str(e))
