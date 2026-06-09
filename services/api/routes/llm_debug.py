"""
LLM & Tool 调试 API
用于前端调试页面，支持动态配置 LLM 和工具
"""
from fastapi import APIRouter
from pydantic import BaseModel
from typing import List, Optional, Dict, Any, AsyncGenerator
import json

from src.monitor.logger import get_services_logger

# 使用统一的 logger
logger = get_services_logger()

router = APIRouter(prefix="/debug", tags=["debug"])

# 全局调试配置
_debug_config = {
    "llm_config": None,
    "enabled_tools": [],
    "enabled_mcp_servers": []
}


class DebugConfigRequest(BaseModel):
    llm_config: Dict[str, Any]
    enabled_tools: List[str]
    enabled_mcp_servers: Optional[List[Dict[str, Any]]] = []


class DebugChatRequest(BaseModel):
    messages: List[Dict[str, Any]]
    enabled_tools: Optional[List[str]] = []
    enabled_mcp_servers: Optional[List[Dict[str, Any]]] = []


@router.post("/config")
async def update_debug_config(req: DebugConfigRequest):
    """更新调试配置"""
    _debug_config["llm_config"] = req.llm_config if isinstance(req.llm_config, dict) else req.llm_config.model_dump()
    _debug_config["enabled_tools"] = req.enabled_tools
    _debug_config["enabled_mcp_servers"] = req.enabled_mcp_servers or []
    
    # 显示配置选择信息
    logger.info("=" * 60)
    logger.info("⚙️ [配置已更新]")
    logger.info(f"📦 已选择工具：{len(req.enabled_tools)} 个")
    for tool_name in req.enabled_tools:
        logger.info(f"   ✅ {tool_name}")
    
    if req.enabled_mcp_servers:
        logger.info(f"🔌 已选择 MCP Server: {len(req.enabled_mcp_servers)} 个")
        for server in req.enabled_mcp_servers:
            server_name = server.get('name', 'unknown')
            logger.info(f"   ✅ {server_name}")
    else:
        logger.info("🔌 未选择 MCP Server")
    
    logger.info("=" * 60)
    
    return {"code": 200, "message": "配置已更新", "data": _debug_config}


@router.get("/config")
async def get_debug_config():
    """获取当前调试配置"""
    return {"code": 200, "data": _debug_config}


@router.get("/tools")
async def get_available_tools():
    """获取可用工具列表"""
    from src.agents.base_tool import global_tool_registry
    from src.agents.tools import (
        MarketDataTool, FinancialDataTool, IndustryTool, ValuationTool, SmartNewsTool, AndroidControlTool, CommonTool, KlinePredictorTool
    )

    # 注册所有工具到全局注册表
    tool_instances = [
        CommonTool(),
        MarketDataTool(),
        FinancialDataTool(),
        IndustryTool(),
        ValuationTool(),
        SmartNewsTool(),
        AndroidControlTool(),
        KlinePredictorTool(),
    ]
    
    # 注册并获取工具信息
    tools_info = []
    for tool in tool_instances:
        global_tool_registry.register(tool)
        tools_info.append({
            "name": tool.name,
            "label": _get_tool_label(tool.name),
            "description": tool.description
        })
    
    return {"code": 200, "data": tools_info}


def _get_tool_label(tool_name: str) -> str:
    """获取工具中文标签"""
    label_map = {
        "common": "通用工具",
        "market_data": "行情数据",
        "financial_data": "财务数据",
        "industry": "行业分析",
        "valuation": "估值分析",
        "news": "新闻查询",
        "android_control": "Android 控制",
        "kline_predictor": "K 线预测",
    }
    return label_map.get(tool_name, tool_name)


@router.get("/mcp-servers")
async def get_available_mcp_servers():
    """获取可用的 MCP Server 列表"""
    from config import get_config
    
    config = get_config()
    mcp_config = config.mcp if hasattr(config, 'mcp') else None
    
    if not mcp_config or not mcp_config.enabled:
        return {"code": 200, "data": [], "message": "MCP 功能未启用"}
    
    servers_info = []
    for server_name, server_config in mcp_config.servers.items():
        # 判断连接类型：如果有 port 且 command 包含 transport 参数，则是 SSE
        connection_type = "sse" if server_config.port else "stdio"
        
        servers_info.append({
            "name": server_name,
            "label": _get_mcp_server_label(server_name),
            "description": _get_mcp_server_description(server_name),
            "connection_type": connection_type,
            "command": server_config.command,
            "port": server_config.port,
            "enabled": server_config.enabled
        })
    
    return {"code": 200, "data": servers_info}


def _get_mcp_server_label(server_name: str) -> str:
    """获取 MCP Server 中文标签"""
    label_map = {
        "duckduckgo": "DuckDuckGo 搜索",
    }
    return label_map.get(server_name, server_name)


def _get_mcp_server_description(server_name: str) -> str:
    """获取 MCP Server 描述"""
    desc_map = {
        "duckduckgo": "使用 DuckDuckGo 进行网页搜索，无需 API Key",
    }
    return desc_map.get(server_name, "MCP Server")


@router.post("/chat")
async def debug_chat(req: DebugChatRequest):
    """调试对话（SSE 流式返回）"""
    from fastapi.responses import StreamingResponse
    
    async def generate():
        try:
            logger.info("=" * 60)
            logger.info("🔧 [调试对话] 开始")
            logger.info("=" * 60)
            
            llm_config = _debug_config.get("llm_config")
            if not llm_config or not llm_config.get("api_key"):
                logger.warning("⚠️ 未配置 LLM API Key")
                yield f"data: {json.dumps({'type': 'error', 'message': '请先在设置中配置 LLM API Key'}, ensure_ascii=False)}\n\n"
                return

            enabled_tool_names = req.enabled_tools or _debug_config.get("enabled_tools", [])
            enabled_mcp_servers = req.enabled_mcp_servers or _debug_config.get("enabled_mcp_servers", [])
            logger.info(f"📋 启用工具：{enabled_tool_names}")
            logger.info(f"🔌 启用 MCP Server: {[s.get('name') for s in enabled_mcp_servers]}")
            
            # 构建工具列表
            tools, mcp_tool_infos = await _build_tools(enabled_tool_names, enabled_mcp_servers)
            logger.info(f"🔨 已加载 {len(tools)} 个传统工具，{len(mcp_tool_infos) if mcp_tool_infos else 0} 个 MCP 工具")
            
            # 构建完整消息（系统提示 + 对话历史）
            messages = [
                {"role": "system", "content": _build_system_prompt(tools, mcp_tool_infos)},
            ]
            messages.extend(req.messages)
            logger.info(f"💬 对话历史: {len(req.messages)} 条消息")

            # 调用 LLM
            async for event in _call_llm(llm_config, messages, tools, mcp_tool_infos):
                yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"

            logger.info("✅ [调试对话] 完成")
            logger.info("=" * 60)

        except Exception as e:
            logger.error(f"❌ [调试对话] 异常: {e}", exc_info=True)
            yield f"data: {json.dumps({'type': 'error', 'message': str(e)}, ensure_ascii=False)}\n\n"

    return StreamingResponse(generate(), media_type="text/event-stream")


async def _build_tools(enabled_tool_names: List[str], enabled_mcp_servers: List[Dict[str, Any]] = []):
    """构建工具实例列表"""
    from src.agents.tools import (
        MarketDataTool, FinancialDataTool, IndustryTool, ValuationTool, SmartNewsTool, AndroidControlTool, CommonTool, KlinePredictorTool
    )
    from src.agents.mcp import MCPToolConfig
    from src.agents.mcp.tool_loader import MCPToolLoader

    tool_map = {
        "common": CommonTool(),
        "market_data": MarketDataTool(),
        "financial_data": FinancialDataTool(),
        "industry": IndustryTool(),
        "valuation": ValuationTool(),
        "news": SmartNewsTool(),
        "android_control": AndroidControlTool(),
        "kline_predictor": KlinePredictorTool(),
    }
    
    # 传统工具
    tools = [tool_map[name] for name in enabled_tool_names if name in tool_map]
    
    # MCP 工具：直接连接并提取工具方法
    mcp_loader = MCPToolLoader()
    mcp_tool_infos = []
    
    for server_config in enabled_mcp_servers:
        if not server_config.get('enabled', True):
            continue
        
        try:
            # 过滤掉不需要的字段，只保留 MCPToolConfig 需要的
            config_dict = {
                'name': server_config.get('name'),
                'description': server_config.get('description', ''),
                'connection_type': server_config.get('connection_type', 'sse'),  # 优先使用传入的 connection_type
                'connection_params': server_config.get('connection_params', {})
            }
            
            # 如果没有 connection_params，根据 connection_type 构建
            if not config_dict['connection_params']:
                if config_dict['connection_type'] == 'stdio' and server_config.get('command'):
                    config_dict['connection_params'] = {
                        'command': server_config.get('command'),
                        'args': server_config.get('args', [])
                    }
                elif config_dict['connection_type'] == 'sse' and server_config.get('port'):
                    # SSE 端点通常在 /sse 路径
                    config_dict['connection_params'] = {
                        'url': f"http://localhost:{server_config.get('port')}/sse"
                    }
            
            mcp_config = MCPToolConfig(**config_dict)
            tool_infos = await mcp_loader.load_from_server(mcp_config.name, mcp_config)
            mcp_tool_infos.extend(tool_infos)
            
            if tool_infos:
                logger.info(f"✅ 加载 MCP Server '{mcp_config.name}': {len(tool_infos)} 个工具")
            else:
                logger.warning(f"⚠️  MCP Server '{mcp_config.name}' 未找到工具")
                
        except Exception as e:
            logger.error(f"❌ 加载 MCP Server 失败：{e}")
            import traceback
            traceback.print_exc()
    
    # 保存 MCP loader 到全局，供后续工具调用使用
    global _mcp_loader
    _mcp_loader = mcp_loader
    
    return tools, mcp_tool_infos


def _build_system_prompt(tools, mcp_tool_infos=None):
    """构建系统提示"""
    prompt = """你是一个智能助手，可以使用工具来帮助用户完成任务。

工具使用规则：
- 工具调用格式：{"tool": "工具名", "method": "方法名", "args": {参数}}
- 工具返回结果后，基于结果进行分析和回答
- **重要：如果某个工具执行失败，最多重试 1 次。如果重试后仍然失败，停止调用该工具并告知用户失败原因**
- **避免无限循环：不要反复调用同一个失败的工具**
- **操作后必须确认：每次执行控制类操作（如点击、输入、滑动）后，必须调用 screenshot 工具确认手机状态是否符合预期**
- **不要重复操作：如果截图显示目标已达成，立即停止操作并告知用户**
- **高效执行：截图 → 分析 → 操作 → 截图确认，最多 2 轮完成简单任务**

重要原则：
- **你不知道实时信息**：如当前日期、时间、天气、股票价格、新闻等，**必须调用工具获取**
- **不要编造数据**：对于需要实时数据的问题，不要根据自己的知识回答，要调用工具
- **只在需要实时数据或专业数据时调用工具**：如股票行情、财务数据、新闻等
- **理解用户意图**：根据问题类型选择合适的工具，不要滥用工具

特别注意：
- **如果你没有合适的工具获取`实时`信息，应该诚实告知用户你不知道**
"""
    
    # 传统工具
    if tools:
        prompt += "\n\n=== 传统工具 ===\n"
        for tool in tools:
            prompt += f"\n### {tool.name}\n"
            prompt += f"{tool.description}\n"
            if hasattr(tool, 'tools') and tool.tools:
                for t in tool.tools:
                    name, desc, _, params, _ = t  # type: ignore[assignment]
                    prompt += f"- {name}: {desc}\n"
                    if params:
                        prompt += f"  参数：{params}\n"
    
    # MCP 工具
    if mcp_tool_infos:
        prompt += "\n\n=== MCP 工具 ===\n"
        for tool_info in mcp_tool_infos:
            params_desc = []
            for param_name, param_schema in tool_info.input_schema.get("properties", {}).items():
                param_type = param_schema.get("type", "string")
                param_desc = param_schema.get("description", "")
                params_desc.append(f"{param_name} ({param_type}): {param_desc}")
            
            prompt += f"\n### {tool_info.name}\n"
            prompt += f"{tool_info.description}\n"
            if params_desc:
                prompt += f"  参数：{', '.join(params_desc)}\n"
    
    prompt += "\n\n请用中文回答，保持简洁专业。"
    return prompt


async def _call_llm(llm_config, messages, tools, mcp_tool_infos=None) -> AsyncGenerator[Dict[str, Any], None]:
    """调用 LLM 并处理工具调用"""
    import httpx
    from datetime import datetime
    from src.agents.llm_client import log_token_usage

    session_id = datetime.now().strftime("%Y%m%d%H%M%S%f")

    base_url = llm_config.get("base_url", "").rstrip("/")
    if not base_url:
        base_url = "https://api.siliconflow.cn/v1"

    api_key = llm_config.get("api_key", "")
    model = llm_config.get("model", "Qwen/Qwen2.5-7B-Instruct")
    temperature = llm_config.get("temperature", 0.1)
    max_tokens = llm_config.get("max_tokens", 500)
    
    logger.info(f"🤖 LLM 配置: model={model}, temperature={temperature}, max_tokens={max_tokens}")
    logger.info(f"🔗 Base URL: {base_url}")
    
    # 构建工具定义（OpenAI 格式）
    tool_defs = []
    for tool in tools:
        if hasattr(tool, 'tools') and tool.tools:
            for t in tool.tools:
                _, desc, impl, params, _ = t  # type: ignore[assignment]
                tool_defs.append({
                    "type": "function",
                    "function": {
                        "name": f"{tool.name}__{impl}",
                        "description": desc,
                        "parameters": {
                            "type": "object",
                            "properties": params,
                            "required": list(params.keys())
                        }
                    }
                })
    
    if tool_defs:
        logger.info(f"📦 工具定义：{[td['function']['name'] for td in tool_defs]}")
    
    # 添加 MCP 工具定义
    if mcp_tool_infos:
        for tool_info in mcp_tool_infos:
            tool_defs.append({
                "type": "function",
                "function": {
                    "name": tool_info.name,
                    "description": tool_info.description,
                    "parameters": {
                        "type": "object",
                        "properties": tool_info.input_schema.get("properties", {}),
                        "required": tool_info.input_schema.get("required", [])
                    }
                }
            })
        logger.info(f"🔌 MCP 工具定义：{[ti.name for ti in mcp_tool_infos]}")

    max_iterations = 5
    failed_tool_retry_count = {}  # 记录失败工具的重试次数
    
    for iteration in range(max_iterations):
        logger.info(f"\n{'='*40}")
        logger.info(f"🔄 第 {iteration + 1} 轮对话")
        logger.info(f"{'='*40}")
        
        payload = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": True,
            "stream_options": {"include_usage": True},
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
        _usage: Dict[str, Any] = {}

        logger.info(f"📤 发送请求到 LLM...")
        async with httpx.AsyncClient(timeout=120) as client:
            async with client.stream("POST", url, json=payload, headers=headers) as response:
                if response.status_code != 200:
                    error_text = await response.aread()
                    logger.error(f"❌ LLM 请求失败: {response.status_code} {error_text.decode()}")
                    yield {"type": "error", "message": f"LLM 请求失败: {response.status_code} {error_text.decode()}"}
                    return

                async for line in response.aiter_lines():
                    if line.startswith("data: "):
                        data_str = line[6:]
                        if data_str.strip() == "[DONE]":
                            break
                        try:
                            data = json.loads(data_str)
                            if data.get("usage"):
                                _usage = data["usage"]
                            choices = data.get("choices", [])
                            if not choices:
                                continue
                            choice = choices[0]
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
                                        tool_calls_buffer.append({
                                            "name": "",
                                            "arguments": "",
                                            "_last_args": ""  # 记录上一次的 arguments 用于增量计算
                                        })
                                    
                                    func = tc.get("function", {})
                                    if func.get("name"):
                                        tool_calls_buffer[idx]["name"] += func["name"]
                                    if func.get("arguments"):
                                        new_args = func["arguments"]
                                        last_args = tool_calls_buffer[idx].get("_last_args", "")
                                        
                                        # 处理增量：如果新值包含旧值，只追加增量部分
                                        if new_args.startswith(last_args):
                                            increment = new_args[len(last_args):]
                                            tool_calls_buffer[idx]["arguments"] += increment
                                        else:
                                            # 如果不匹配，直接追加（兼容真正的增量模式）
                                            tool_calls_buffer[idx]["arguments"] += new_args
                                        
                                        tool_calls_buffer[idx]["_last_args"] = new_args

                        except json.JSONDecodeError:
                            continue

        # 记录本轮 token 用量
        if _usage:
            log_token_usage(f"llm_debug_iteration_{iteration + 1}", model, _usage, session_id=session_id)

        # 检查是否有工具调用
        if not tool_calls_buffer:
            logger.info("✅ LLM 返回最终答案，无工具调用")
            logger.info(f"📝 回答内容: {assistant_content[:200]}..." if len(assistant_content) > 200 else f"📝 回答内容: {assistant_content}")
            yield {"type": "done"}
            return

        # 执行工具调用
        logger.info(f"🔧 LLM 请求调用 {len(tool_calls_buffer)} 个工具:")
        messages.append({"role": "assistant", "content": assistant_content})
        
        for tc in tool_calls_buffer:
            tool_name = tc.get("name", "")
            args_str = tc.get("arguments", "{}")
            
            try:
                args = json.loads(args_str) if args_str else {}
            except json.JSONDecodeError:
                args = {}

            # 解析 tool__method 格式（双下划线分隔，避免点号被 API 拒绝）
            if "__" in tool_name:
                prefix, method = tool_name.split("__", 1)
            else:
                prefix, method = tool_name, tool_name

            # 检查工具失败重试次数
            retry_count = failed_tool_retry_count.get(tool_name, 0)
            if retry_count >= 1:
                logger.warning(f"  ⛔ 工具 {tool_name} 已达到最大重试次数，跳过执行")
                yield {
                    "type": "tool_blocked", 
                    "tool": tool_name, 
                    "message": f"工具 {tool_name} 已失败 {retry_count} 次，不再重试"
                }
                # 添加系统提示阻止继续调用
                messages.append({
                    "role": "system",
                    "content": f"⚠️ 工具 {tool_name} 已失败 {retry_count} 次，请不要再次调用该工具。请基于已有信息回答用户。"
                })
                continue

            logger.info(f"  ⚡ 调用工具: {tool_name}")
            logger.info(f"     参数: {json.dumps(args, ensure_ascii=False)}")
            yield {"type": "tool_call", "tool": tool_name, "arguments": args}

            # 查找对应工具并执行
            result = await _execute_tool(tools, prefix, method, args, mcp_tool_infos)
            
            success = "error" not in result
            logger.info(f"  {'✅' if success else '❌'} 工具执行{'成功' if success else '失败'}")
            if success:
                # 不打印完整的 base64 数据
                result_display = {k: v for k, v in result.items() if k != 'screenshot_base64'}
                if 'screenshot_base64' in result:
                    result_display['screenshot_base64'] = '<base64 image data>'
                logger.info(f"     结果: {json.dumps(result_display, ensure_ascii=False)}")
                # 成功后重置重试计数
                failed_tool_retry_count.pop(tool_name, None)
            else:
                logger.info(f"     错误: {result.get('error')}")
                # 记录失败次数
                failed_tool_retry_count[tool_name] = retry_count + 1
                logger.info(f"     📊 失败次数: {failed_tool_retry_count[tool_name]}/1")
            
            yield {"type": "tool_result", "tool": tool_name, "success": success, "result": result}
            
            # 构建工具结果消息
            # 如果包含截图数据，转换为多模态格式供 VLM 分析
            if "screenshot_base64" in result:
                tool_message = {
                    "role": "user",
                    "content": [
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/png;base64,{result['screenshot_base64']}"
                            }
                        },
                        {
                            "type": "text",
                            "text": f"这是截图结果：{json.dumps({k: v for k, v in result.items() if k != 'screenshot_base64'}, ensure_ascii=False)}"
                        }
                    ]
                }
            else:
                tool_message = {
                    "role": "tool",
                    "tool_call_id": tool_name,
                    "content": json.dumps(result, ensure_ascii=False)
                }
            
            messages.append(tool_message)
            
            # 控制类操作成功后，自动截图确认操作结果
            control_methods = ['tap', 'input_text', 'swipe', 'press_key', 'scroll']
            if success and method in control_methods:
                logger.info(f"  📸 控制操作完成，等待 2 秒后截图确认状态...")
                # 等待 2 秒让页面动画完成后再截图
                screenshot_result = await _execute_tool(tools, 'android_control', 'screenshot', {"delay": 2})
                
                if "screenshot_base64" in screenshot_result:
                    logger.info(f"  ✅ 截图确认成功")
                    screenshot_message = {
                        "role": "user",
                        "content": [
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/png;base64,{screenshot_result['screenshot_base64']}"
                                }
                            },
                            {
                                "type": "text",
                                "text": f"操作后的屏幕状态：{json.dumps({k: v for k, v in screenshot_result.items() if k != 'screenshot_base64'}, ensure_ascii=False)}"
                            }
                        ]
                    }
                    messages.append(screenshot_message)
                else:
                    logger.warning(f"  ⚠️ 截图确认失败：{screenshot_result.get('error')}")


async def _execute_tool(tools, tool_name, method, args, mcp_tool_infos=None):
    """执行工具调用（非阻塞）"""
    import asyncio
    import inspect
    
    # 1. 先尝试作为 MCP 工具执行
    if mcp_tool_infos:
        for tool_info in mcp_tool_infos:
            if tool_info.name == tool_name:
                try:
                    logger.info(f"    🔌 执行 MCP 工具：{tool_name}")
                    result = await tool_info.call_method(**args)
                    
                    # 将 MCP 的 CallToolResult 转换为字典
                    if hasattr(result, 'content'):
                        # CallToolResult 对象，提取 content
                        result_data = {
                            "content": [
                                {"type": c.type, "text": c.text} if hasattr(c, 'text') else {"type": c.type, "data": c.data}
                                for c in result.content
                            ]
                        }
                    elif isinstance(result, dict):
                        result_data = result
                    else:
                        result_data = {"result": str(result)}
                    
                    return {"success": True, "result": result_data}
                except Exception as e:
                    logger.error(f"    ❌ MCP 工具执行失败：{e}")
                    return {"success": False, "error": str(e)}
    
    # 2. 作为传统工具执行
    logger.info(f"    🔍 查找工具实例：{tool_name}")
    
    tool_instance = None
    for t in tools:
        if t.name == tool_name:
            tool_instance = t
            break
    
    if not tool_instance:
        logger.warning(f"    ⚠️ 未找到工具: {tool_name}")
        return {"error": f"未找到工具：{tool_name}"}
    
    methods = tool_instance.get_tool_methods()
    if method not in methods:
        logger.warning(f"    ⚠️ 工具 {tool_name} 没有方法 {method}")
        return {"error": f"工具 {tool_name} 没有方法 {method}"}
    
    try:
        tool_func = methods[method]
        
        # 检查是否是异步函数
        if inspect.iscoroutinefunction(tool_func):
            logger.info(f"    🔄 异步执行: {tool_name}.{method}")
            return await tool_func(**args)
        else:
            logger.info(f"    🔄 同步执行（线程池）: {tool_name}.{method}")
            return await asyncio.to_thread(tool_func, **args)
    except Exception as e:
        logger.error(f"    ❌ 工具执行异常: {e}", exc_info=True)
        return {"error": str(e)}
