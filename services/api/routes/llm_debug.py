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
    logger.debug("=" * 60)
    logger.debug("⚙️ [配置已更新]")
    logger.debug(f"📦 已选择工具：{len(req.enabled_tools)} 个")
    for tool_name in req.enabled_tools:
        logger.debug(f"   ✅ {tool_name}")
    
    if req.enabled_mcp_servers:
        logger.debug(f"🔌 已选择 MCP Server: {len(req.enabled_mcp_servers)} 个")
        for server in req.enabled_mcp_servers:
            server_name = server.get('name', 'unknown')
            logger.debug(f"   ✅ {server_name}")
    else:
        logger.debug("🔌 未选择 MCP Server")
    
    logger.debug("=" * 60)
    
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
            logger.debug("=" * 60)
            logger.debug("🔧 [调试对话] 开始")
            logger.debug("=" * 60)
            
            llm_config = _debug_config.get("llm_config")
            if not llm_config:
                yield f"data: {json.dumps({'type': 'error', 'message': '请先保存 LLM 配置'}, ensure_ascii=False)}\n\n"
                return

            enabled_tool_names = req.enabled_tools or _debug_config.get("enabled_tools", [])
            enabled_mcp_servers = req.enabled_mcp_servers or _debug_config.get("enabled_mcp_servers", [])
            logger.debug(f"📋 启用工具：{enabled_tool_names}")
            logger.debug(f"🔌 启用 MCP Server: {[s.get('name') for s in enabled_mcp_servers]}")
            
            # 构建工具列表
            tools, mcp_tool_infos = await _build_tools(enabled_tool_names, enabled_mcp_servers)
            logger.debug(f"🔨 已加载 {len(tools)} 个传统工具，{len(mcp_tool_infos) if mcp_tool_infos else 0} 个 MCP 工具")
            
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
            logger.error(f"❌ 加载 MCP Server 失败：{e}", exc_info=True)
    
    return tools, mcp_tool_infos


def _build_system_prompt(tools, mcp_tool_infos=None):
    """构建系统提示"""
    prompt = """你是一个智能助手，可以使用工具来帮助用户完成任务。

工具使用规则：
- 通过 function calling 调用工具，工具返回结果后基于结果进行分析和回答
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
            from src.agents.base_tool import ToolDef
            for entry in tool.tools:
                if isinstance(entry, ToolDef):
                    sub_name, desc, params = entry.name, entry.description, entry.params
                else:
                    sub_name, desc, _, params, *_ = entry
                params_parts = []
                for k, v in params.items():
                    if isinstance(v, dict):
                        p_type = v.get("type", "string")
                        p_desc = v.get("description", "")
                        optional = "default" in v
                        params_parts.append(f"{k} ({p_type}{'，可选' if optional else ''}): {p_desc}")
                    else:
                        params_parts.append(f"{k}: {v}")
                prompt += f"- {sub_name}: {desc}\n"
                if params_parts:
                    prompt += f"  参数：{', '.join(params_parts)}\n"
    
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
    """调用 LLM 并处理工具调用（基于 OpenAI SDK）"""
    from datetime import datetime
    from openai import AsyncOpenAI
    from src.agents.llm_client import log_token_usage

    session_id = datetime.now().strftime("%Y%m%d%H%M%S%f")

    api_key  = llm_config.get("api_key", "")
    base_url = llm_config.get("base_url", "").rstrip("/")
    model    = llm_config.get("model", "")

    if not api_key:
        yield {"type": "error", "message": "未配置 API Key，请先在设置中填写"}
        return
    if not base_url:
        yield {"type": "error", "message": "未配置 Base URL，请先在设置中填写"}
        return
    if not model:
        yield {"type": "error", "message": "未配置模型名称，请先在设置中填写"}
        return

    temperature = llm_config.get("temperature", 0.1)
    max_tokens  = llm_config.get("max_tokens", 500)

    logger.info(f"🤖 LLM 配置: model={model}, temperature={temperature}, max_tokens={max_tokens}")
    logger.info(f"🔗 Base URL: {base_url}")

    client = AsyncOpenAI(api_key=api_key, base_url=base_url, timeout=120)

    # 构建工具定义（OpenAI 格式）
    tool_defs = []
    for tool in tools:
        tool_defs.extend(tool.to_openai_tools())

    if tool_defs:
        logger.info(f"📦 工具定义：{[td['function']['name'] for td in tool_defs]}")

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
    failed_tool_retry_count: Dict[str, int] = {}

    for iteration in range(max_iterations):
        logger.info(f"\n{'='*40}")
        logger.info(f"🔄 第 {iteration + 1} 轮对话")
        logger.info(f"{'='*40}")

        create_kwargs: Dict[str, Any] = dict(
            model=model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            stream=True,
            stream_options={"include_usage": True},
        )
        if tool_defs:
            create_kwargs["tools"] = tool_defs

        assistant_content = ""
        # index -> {id, name, arguments}
        tool_calls_acc: Dict[int, Dict[str, str]] = {}
        usage: Dict[str, Any] = {}

        logger.info("📤 发送请求到 LLM...")
        try:
            stream = await client.chat.completions.create(**create_kwargs)
            async for chunk in stream:
                if chunk.usage:
                    usage = chunk.usage.model_dump()
                if not chunk.choices:
                    continue
                delta = chunk.choices[0].delta

                if delta.content:
                    assistant_content += delta.content
                    yield {"type": "content", "delta": delta.content}

                if delta.tool_calls:
                    for tc in delta.tool_calls:
                        idx = tc.index
                        if idx not in tool_calls_acc:
                            tool_calls_acc[idx] = {"id": "", "name": "", "arguments": ""}
                        if tc.id:
                            tool_calls_acc[idx]["id"] += tc.id
                        if tc.function:
                            if tc.function.name:
                                tool_calls_acc[idx]["name"] += tc.function.name
                            if tc.function.arguments:
                                tool_calls_acc[idx]["arguments"] += tc.function.arguments

        except Exception as e:
            logger.error(f"❌ LLM 请求失败: {e}")
            yield {"type": "error", "message": f"LLM 请求失败: {e}"}
            return

        if usage:
            log_token_usage(f"llm_debug_iteration_{iteration + 1}", model, usage, session_id=session_id)

        tool_calls_buffer = list(tool_calls_acc.values())

        if not tool_calls_buffer:
            logger.info("✅ LLM 返回最终答案，无工具调用")
            logger.info(f"📝 回答内容: {assistant_content[:200]}..." if len(assistant_content) > 200 else f"📝 回答内容: {assistant_content}")
            yield {"type": "done"}
            return

        # 执行工具调用
        logger.info(f"🔧 LLM 请求调用 {len(tool_calls_buffer)} 个工具:")
        messages.append({
            "role": "assistant",
            "content": assistant_content or None,
            "tool_calls": [
                {"id": tc["id"], "type": "function",
                 "function": {"name": tc["name"], "arguments": tc["arguments"]}}
                for tc in tool_calls_buffer
            ]
        })

        for tc in tool_calls_buffer:
            tool_name = tc.get("name", "")
            args_str  = tc.get("arguments", "{}")
            tool_call_id = tc.get("id", tool_name)

            try:
                args = json.loads(args_str) if args_str else {}
            except json.JSONDecodeError:
                args = {}

            # 解析 tool__method 格式
            if "__" in tool_name:
                prefix, method = tool_name.split("__", 1)
            else:
                prefix, method = tool_name, tool_name

            retry_count = failed_tool_retry_count.get(tool_name, 0)
            if retry_count >= 1:
                logger.warning(f"  ⛔ 工具 {tool_name} 已达到最大重试次数，跳过执行")
                yield {"type": "tool_blocked", "tool": tool_name, "message": f"工具 {tool_name} 已失败 {retry_count} 次，不再重试"}
                # 必须补一条 tool 响应，否则 assistant 消息里的 tool_call_id 悬空，下轮请求会报 400
                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call_id,
                    "content": json.dumps({"error": f"工具已达到最大重试次数，跳过执行"}, ensure_ascii=False)
                })
                continue

            logger.info(f"  ⚡ 调用工具: {tool_name}")
            logger.info(f"     参数: {json.dumps(args, ensure_ascii=False)}")
            yield {"type": "tool_call", "tool": tool_name, "arguments": args}

            result = await _execute_tool(tools, prefix, method, args, mcp_tool_infos)

            success = "error" not in result
            logger.info(f"  {'✅' if success else '❌'} 工具执行{'成功' if success else '失败'}")
            if success:
                result_display = {k: v for k, v in result.items() if k != 'screenshot_base64'}
                if 'screenshot_base64' in result:
                    result_display['screenshot_base64'] = '<base64 image data>'
                logger.info(f"     结果: {json.dumps(result_display, ensure_ascii=False)}")
                failed_tool_retry_count.pop(tool_name, None)
            else:
                logger.info(f"     错误: {result.get('error')}")
                failed_tool_retry_count[tool_name] = retry_count + 1
                logger.info(f"     📊 失败次数: {failed_tool_retry_count[tool_name]}/1")

            yield {"type": "tool_result", "tool": tool_name, "success": success, "result": result}

            if "screenshot_base64" in result:
                # 先满足 tool_call_id，再追加图片供 VLM 分析
                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call_id,
                    "content": json.dumps({k: v for k, v in result.items() if k != 'screenshot_base64'}, ensure_ascii=False)
                })
                messages.append({
                    "role": "user",
                    "content": [
                        {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{result['screenshot_base64']}"}},
                        {"type": "text", "text": "以上是截图内容，请分析当前屏幕状态。"}
                    ]
                })
            else:
                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call_id,
                    "content": json.dumps(result, ensure_ascii=False)
                })

            control_methods = ['tap', 'input_text', 'swipe', 'press_key', 'scroll']
            if success and method in control_methods:
                logger.info("  📸 控制操作完成，等待 2 秒后截图确认状态...")
                screenshot_result = await _execute_tool(tools, 'android_control', 'screenshot', {"delay": 2})

                if "screenshot_base64" in screenshot_result:
                    logger.info("  ✅ 截图确认成功")
                    messages.append({
                        "role": "user",
                        "content": [
                            {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{screenshot_result['screenshot_base64']}"}},
                            {"type": "text", "text": f"操作后的屏幕状态：{json.dumps({k: v for k, v in screenshot_result.items() if k != 'screenshot_base64'}, ensure_ascii=False)}"}
                        ]
                    })
                else:
                    logger.warning(f"  ⚠️ 截图确认失败：{screenshot_result.get('error')}")

    logger.warning(f"⚠️ 超过最大迭代次数（{max_iterations}），强制终止")
    yield {"type": "error", "message": f"超过最大迭代次数（{max_iterations}），请检查工具调用是否陷入循环"}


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
