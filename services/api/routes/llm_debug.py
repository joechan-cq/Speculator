"""
LLM & Tool 调试 API
用于前端调试页面，支持动态配置 LLM 和工具
"""
from fastapi import APIRouter
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
import json
import asyncio

router = APIRouter(prefix="/debug", tags=["debug"])

# 全局调试配置
_debug_config = {
    "llm_config": None,
    "enabled_tools": []
}


class DebugConfigRequest(BaseModel):
    llm_config: Dict[str, Any]
    enabled_tools: List[str]


class DebugChatRequest(BaseModel):
    messages: List[Dict[str, Any]]
    enabled_tools: Optional[List[str]] = []


@router.post("/config")
async def update_debug_config(req: DebugConfigRequest):
    """更新调试配置"""
    _debug_config["llm_config"] = req.llm_config.dict() if hasattr(req.llm_config, 'dict') else req.llm_config
    _debug_config["enabled_tools"] = req.enabled_tools
    return {"code": 200, "message": "配置已更新", "data": _debug_config}


@router.get("/config")
async def get_debug_config():
    """获取当前调试配置"""
    return {"code": 200, "data": _debug_config}


@router.get("/tools")
async def get_available_tools():
    """获取可用工具列表"""
    from src.agents.tools import (
        MarketDataTool, FinancialDataTool, IndustryTool, ValuationTool, NewsTool, AndroidControlTool
    )
    
    tools = [
        {"name": "market_data", "label": "行情数据", "description": "获取股票实时行情、K 线等"},
        {"name": "financial_data", "label": "财务数据", "description": "获取财务报表、指标等"},
        {"name": "industry", "label": "行业分析", "description": "获取行业板块数据"},
        {"name": "valuation", "label": "估值分析", "description": "PE/PB/DCF 估值计算"},
        {"name": "news", "label": "新闻查询", "description": "查询股票相关新闻"},
        {"name": "android_control", "label": "Android 控制", "description": "控制 Android 设备"},
    ]
    return {"code": 200, "data": tools}


@router.post("/chat")
async def debug_chat(req: DebugChatRequest):
    """调试对话（SSE 流式返回）"""
    from fastapi.responses import StreamingResponse
    
    async def generate():
        try:
            llm_config = _debug_config.get("llm_config")
            if not llm_config or not llm_config.get("api_key"):
                yield f"data: {json.dumps({'type': 'error', 'message': '请先在设置中配置 LLM API Key'}, ensure_ascii=False)}\n\n"
                return

            enabled_tool_names = req.enabled_tools or _debug_config.get("enabled_tools", [])
            
            # 构建工具列表
            tools = _build_tools(enabled_tool_names)
            
            # 构建完整消息（系统提示 + 对话历史）
            messages = [
                {"role": "system", "content": _build_system_prompt(tools)},
            ]
            messages.extend(req.messages)

            # 调用 LLM
            async for event in _call_llm(llm_config, messages, tools):
                yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"

        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'message': str(e)}, ensure_ascii=False)}\n\n"

    return StreamingResponse(generate(), media_type="text/event-stream")


def _build_tools(enabled_tool_names: List[str]):
    """构建工具实例列表"""
    from src.agents.tools import (
        MarketDataTool, FinancialDataTool, IndustryTool, ValuationTool, NewsTool, AndroidControlTool
    )
    
    tool_map = {
        "market_data": MarketDataTool(),
        "financial_data": FinancialDataTool(),
        "industry": IndustryTool(),
        "valuation": ValuationTool(),
        "news": NewsTool(),
        "android_control": AndroidControlTool(),
    }
    
    return [tool_map[name] for name in enabled_tool_names if name in tool_map]


def _build_system_prompt(tools):
    """构建系统提示"""
    prompt = """你是一个智能助手，可以使用工具来帮助用户完成任务。

工具使用规则：
- 当需要数据或执行操作时，调用相应工具
- 工具调用格式：{"tool": "工具名", "method": "方法名", "args": {参数}}
- 工具返回结果后，基于结果进行分析和回答
"""
    
    if tools:
        prompt += "\n可用工具：\n"
        for tool in tools:
            prompt += f"\n### {tool.name}\n"
            prompt += f"{tool.description}\n"
            if hasattr(tool, 'tools') and tool.tools:
                for t in tool.tools:
                    name, desc, impl, params, returns = t
                    prompt += f"- {name}: {desc}\n"
                    if params:
                        prompt += f"  参数: {params}\n"
    
    prompt += "\n请用中文回答，保持简洁专业。"
    return prompt


async def _call_llm(llm_config, messages, tools):
    """调用 LLM 并处理工具调用"""
    import httpx
    
    base_url = llm_config.get("base_url", "").rstrip("/")
    if not base_url:
        base_url = "https://api.siliconflow.cn/v1"
    
    api_key = llm_config.get("api_key", "")
    model = llm_config.get("model", "Qwen/Qwen2.5-7B-Instruct")
    temperature = llm_config.get("temperature", 0.1)
    max_tokens = llm_config.get("max_tokens", 500)
    
    # 构建工具定义（OpenAI 格式）
    tool_defs = []
    for tool in tools:
        if hasattr(tool, 'tools') and tool.tools:
            for t in tool.tools:
                name, desc, impl, params, returns = t
                tool_defs.append({
                    "type": "function",
                    "function": {
                        "name": f"{tool.name}.{impl}",
                        "description": desc,
                        "parameters": {
                            "type": "object",
                            "properties": params,
                            "required": list(params.keys())
                        }
                    }
                })

    max_iterations = 5
    for iteration in range(max_iterations):
        payload = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": True,
        }
        if tool_defs:
            payload["tools"] = tool_defs

        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }

        url = f"{base_url}/chat/completions"
        assistant_content = ""
        tool_calls_buffer = []

        async with httpx.AsyncClient(timeout=120) as client:
            async with client.stream("POST", url, json=payload, headers=headers) as response:
                if response.status_code != 200:
                    error_text = await response.aread()
                    yield {"type": "error", "message": f"LLM 请求失败: {response.status_code} {error_text.decode()}"}
                    return

                async for line in response.aiter_lines():
                    if line.startswith("data: "):
                        data_str = line[6:]
                        if data_str.strip() == "[DONE]":
                            break
                        try:
                            data = json.loads(data_str)
                            choice = data.get("choices", [{}])[0]
                            delta = choice.get("delta", {})

                            # 处理内容
                            if "content" in delta and delta["content"]:
                                content = delta["content"]
                                assistant_content += content
                                yield {"type": "content", "delta": content}

                            # 处理工具调用
                            if "tool_calls" in delta and delta["tool_calls"]:
                                for tc in delta["tool_calls"]:
                                    idx = tc.get("index", 0)
                                    if idx >= len(tool_calls_buffer):
                                        tool_calls_buffer.append({"name": "", "arguments": ""})
                                    
                                    func = tc.get("function", {})
                                    if func.get("name"):
                                        tool_calls_buffer[idx]["name"] += func["name"]
                                    if func.get("arguments"):
                                        tool_calls_buffer[idx]["arguments"] += func["arguments"]

                        except json.JSONDecodeError:
                            continue

        # 检查是否有工具调用
        if not tool_calls_buffer:
            yield {"type": "done"}
            return

        # 执行工具调用
        messages.append({"role": "assistant", "content": assistant_content})
        
        for tc in tool_calls_buffer:
            tool_name = tc.get("name", "")
            args_str = tc.get("arguments", "{}")
            
            try:
                args = json.loads(args_str) if args_str else {}
            except json.JSONDecodeError:
                args = {}

            # 解析 tool.method 格式
            if "." in tool_name:
                prefix, method = tool_name.split(".", 1)
            else:
                prefix, method = tool_name, tool_name

            yield {"type": "tool_call", "tool": tool_name, "arguments": args}

            # 查找对应工具并执行
            result = await _execute_tool(tools, prefix, method, args)
            
            yield {"type": "tool_result", "tool": tool_name, "success": "error" not in result, "result": result}
            
            messages.append({
                "role": "tool",
                "tool_call_id": tool_name,
                "content": json.dumps(result, ensure_ascii=False)
            })


async def _execute_tool(tools, tool_name, method, args):
    """执行工具调用（非阻塞）"""
    import asyncio
    import inspect
    
    tool_instance = None
    for t in tools:
        if t.name == tool_name:
            tool_instance = t
            break
    
    if not tool_instance:
        return {"error": f"未找到工具：{tool_name}"}
    
    methods = tool_instance.get_tool_methods()
    if method not in methods:
        return {"error": f"工具 {tool_name} 没有方法 {method}"}
    
    try:
        tool_func = methods[method]
        
        # 检查是否是异步函数
        if inspect.iscoroutinefunction(tool_func):
            # 异步方法，直接 await
            return await tool_func(**args)
        else:
            # 同步方法（如 ADB 操作、time.sleep 等），放到线程池执行避免阻塞事件循环
            # asyncio.to_thread 会在后台线程中执行，不阻塞其他请求
            return await asyncio.to_thread(tool_func, **args)
    except Exception as e:
        return {"error": str(e)}
