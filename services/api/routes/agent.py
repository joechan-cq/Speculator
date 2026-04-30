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
        
        result = service.analyze_stock(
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


@router.post("/quick-query")
async def quick_query(symbol: str, use_ai: bool = True):
    """
    快速查询
    
    Args:
        symbol: 股票代码
        use_ai: 是否使用 AI
    
    Returns:
        查询结果
    """
    try:
        service = get_agent_service()
        
        result = service.quick_query(symbol=symbol, use_ai=use_ai)
        
        if result.get("success"):
            return {
                "code": 200,
                "message": "查询成功",
                "data": result
            }
        else:
            return {
                "code": 400,
                "message": "查询失败",
                "data": result
            }
            
    except Exception as e:
        logger.error(f"快速查询失败：{e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/summary/{symbol}")
async def get_summary(symbol: str, use_ai: bool = True):
    """
    获取摘要
    
    Args:
        symbol: 股票代码
        use_ai: 是否使用 AI
    
    Returns:
        摘要结果
    """
    try:
        service = get_agent_service()
        
        result = service.get_summary(symbol=symbol, use_ai=use_ai)
        
        if result.get("success"):
            return {
                "code": 200,
                "message": "获取成功",
                "data": {
                    "symbol": symbol,
                    "report": result["report"]
                }
            }
        else:
            return {
                "code": 400,
                "message": "获取失败",
                "data": result
            }
            
    except Exception as e:
        logger.error(f"获取摘要失败：{e}")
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


@router.get("/config")
async def get_llm_config():
    """
    获取 LLM 配置
    
    Returns:
        配置信息
    """
    try:
        service = get_agent_service()
        status = service.get_status()
        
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


@router.get("/models")
async def get_available_models():
    """
    获取可用的模型列表
    
    Returns:
        模型列表
    """
    models = [
        {"id": "gpt-4", "name": "GPT-4", "provider": "OpenAI"},
        {"id": "gpt-3.5-turbo", "name": "GPT-3.5 Turbo", "provider": "OpenAI"},
        {"id": "claude-3-sonnet", "name": "Claude 3 Sonnet", "provider": "Anthropic"},
        {"id": "claude-3-haiku", "name": "Claude 3 Haiku", "provider": "Anthropic"},
    ]
    
    return {
        "code": 200,
        "message": "获取成功",
        "data": models
    }
