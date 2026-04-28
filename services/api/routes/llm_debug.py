"""
LLM & Tool 调试 API
用于前端调试页面，支持动态配置 LLM 和工具
"""
from fastapi import APIRouter
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
import json
import sys
import logging

# 配置根 logger 输出到控制台（如果还没有 handler）
root_logger = logging.getLogger()
if not root_logger.handlers:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter(
        fmt='[%(asctime)s] [%(levelname)s] [%(name)s] - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    ))
    root_logger.addHandler(handler)
    root_logger.setLevel(logging.INFO)

logger = logging.getLogger("llm_debug")
logger.setLevel(logging.INFO)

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
        MarketDataTool, FinancialDataTool, IndustryTool, ValuationTool, NewsTool, AndroidControlTool, CommonTool, FreeSearchEngineTool
    )
    
    tools = [
        {"name": "common", "label": "通用工具", "description": "获取日期时间、数学计算等基础功能"},
        {"name": "free_search", "label": "免费搜索", "description": "无需 API Key，使用 DuckDuckGo 搜索网页"},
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
            logger.info("=" * 60)
            logger.info("🔧 [调试对话] 开始")
            logger.info("=" * 60)
            
            llm_config = _debug_config.get("llm_config")
            if not llm_config or not llm_config.get("api_key"):
                logger.warning("⚠️ 未配置 LLM API Key")
                yield f"data: {json.dumps({'type': 'error', 'message': '请先在设置中配置 LLM API Key'}, ensure_ascii=False)}\n\n"
                return

            enabled_tool_names = req.enabled_tools or _debug_config.get("enabled_tools", [])
            logger.info(f"📋 启用工具: {enabled_tool_names}")
            
            # 构建工具列表
            tools = _build_tools(enabled_tool_names)
            logger.info(f"🔨 已加载 {len(tools)} 个工具实例")
            
            # 构建完整消息（系统提示 + 对话历史）
            messages = [
                {"role": "system", "content": _build_system_prompt(tools)},
            ]
            messages.extend(req.messages)
            logger.info(f"💬 对话历史: {len(req.messages)} 条消息")

            # 调用 LLM
            async for event in _call_llm(llm_config, messages, tools):
                yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"

            logger.info("✅ [调试对话] 完成")
            logger.info("=" * 60)

        except Exception as e:
            logger.error(f"❌ [调试对话] 异常: {e}", exc_info=True)
            yield f"data: {json.dumps({'type': 'error', 'message': str(e)}, ensure_ascii=False)}\n\n"

    return StreamingResponse(generate(), media_type="text/event-stream")


def _build_tools(enabled_tool_names: List[str]):
    """构建工具实例列表"""
    from src.agents.tools import (
        MarketDataTool, FinancialDataTool, IndustryTool, ValuationTool, NewsTool, AndroidControlTool, CommonTool, FreeSearchEngineTool
    )
    
    tool_map = {
        "common": CommonTool(),
        "free_search": FreeSearchEngineTool(),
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
    
    logger.info(f"🤖 LLM 配置: model={model}, temperature={temperature}, max_tokens={max_tokens}")
    logger.info(f"🔗 Base URL: {base_url}")
    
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
    
    if tool_defs:
        logger.info(f"📦 工具定义: {[td['function']['name'] for td in tool_defs]}")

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

            # 解析 tool.method 格式
            if "." in tool_name:
                prefix, method = tool_name.split(".", 1)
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
            result = await _execute_tool(tools, prefix, method, args)
            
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


async def _execute_tool(tools, tool_name, method, args):
    """执行工具调用（非阻塞）"""
    import asyncio
    import inspect
    
    logger.info(f"    🔍 查找工具实例: {tool_name}")
    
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
