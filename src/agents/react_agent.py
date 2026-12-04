"""
ReAct Agent - 真正的 AI Agent 基类
支持 Function Calling 和自主工具调用
"""

from typing import Any, Dict, List, Optional, Callable
from dataclasses import dataclass, field
from datetime import datetime
import json
import time
import traceback
from abc import ABC

import asyncio

from .base_agent import BaseTool
from .base_tool import ToolDef
from .llm_client import LLMClient, get_llm_client, log_token_usage
from .session_log import create_session_log, finish_session_log, add_session_event
from ..monitor.logger import get_agent_logger

from src.monitor.logger import agent_logger as logger
agent_logger = get_agent_logger()


def _strip_none(obj: Any) -> Any:
    """递归移除 dict/list 中值为 None 的字段，减少发送给 LLM 的 token 数量。"""
    if isinstance(obj, dict):
        return {k: _strip_none(v) for k, v in obj.items() if v is not None}
    if isinstance(obj, list):
        return [_strip_none(item) for item in obj]
    return obj


@dataclass
class ToolDefinition:
    """工具定义"""
    
    name: str
    """工具名称"""
    
    description: str
    """工具描述（AI 通过这个描述理解何时使用工具）"""
    
    parameters: Dict[str, Any]
    """参数 schema（JSON Schema 格式）"""
    
    func: Callable
    """实际执行的函数"""
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典（用于发送给 LLM）"""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters
            }
        }


@dataclass
class AgentMessage:
    """Agent 消息"""

    role: str  # "user", "assistant", "tool", "system"
    content: Optional[str] = None
    tool_calls: Optional[List[Dict[str, Any]]] = None
    tool_call_id: Optional[str] = None
    name: Optional[str] = None
    reasoning_content: Optional[str] = None  # thinking 模式下的推理内容，tool call 时需回传

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        msg: Dict[str, Any] = {"role": self.role}
        if self.content is not None:
            msg["content"] = self.content
        if self.tool_calls is not None:
            msg["tool_calls"] = self.tool_calls
        if self.tool_call_id is not None:
            msg["tool_call_id"] = self.tool_call_id
        if self.name is not None:
            msg["name"] = self.name
        if self.reasoning_content is not None:
            msg["reasoning_content"] = self.reasoning_content
        return msg


@dataclass
class AgentResult:
    """Agent 执行结果"""
    
    success: bool
    """是否成功"""
    
    content: str
    """最终输出内容"""
    
    tool_calls: List[Dict[str, Any]] = field(default_factory=list)
    """执行的工具调用历史"""
    
    errors: Optional[List[str]] = None
    """错误列表"""
    
    metadata: Dict[str, Any] = field(default_factory=dict)
    """元数据"""
    
    created_at: datetime = field(default_factory=datetime.now)
    """创建时间"""
    
    def has_error(self) -> bool:
        """是否有错误"""
        return bool(self.errors)
    
    def get_error_message(self) -> str:
        """获取错误消息"""
        if not self.errors:
            return ""
        return "; ".join(self.errors)


class ReActAgent(ABC):
    """
    ReAct Agent 基类
    
    ReAct = Reasoning + Acting
    - Reasoning: LLM 思考下一步该做什么
    - Acting: 调用工具执行动作
    
    执行流程：
    1. 接收用户输入
    2. LLM 分析是否需要调用工具
    3. 如果需要，执行工具调用
    4. 将工具结果返回给 LLM
    5. 重复 2-4，直到 LLM 认为不需要工具
    6. 返回最终结果
    """
    
    name: str = "react_agent"
    description: str = "ReAct Agent"
    
    def __init__(
        self,
        llm_client: Optional[LLMClient] = None,
        max_iterations: int = 10,
        enable_cache: bool = True
    ):
        """
        初始化 ReAct Agent
        
        Args:
            llm_client: LLM 客户端
            max_iterations: 最大迭代次数（防止无限循环）
            enable_cache: 是否启用缓存
        """
        self.llm_client = llm_client or get_llm_client()
        self.max_iterations = max_iterations
        self.enable_cache = enable_cache
        
        # 工具注册表
        self._tools: Dict[str, ToolDefinition] = {}
        
        # 消息历史
        self._messages: List[AgentMessage] = []
        
        # 初始化
        self._initialize()
        
        logger.debug(f"{self.name} 初始化完成")
    
    def _initialize(self):
        """初始化钩子方法，子类可以重写"""
        pass
    
    def register_tool(
        self,
        name: str,
        description: str,
        parameters: Dict[str, Any],
        func: Callable
    ):
        """
        注册工具
        
        Args:
            name: 工具名称
            description: 工具描述（AI 理解用途）
            parameters: JSON Schema 格式的参数定义
            func: 实际执行的函数
        """
        tool_def = ToolDefinition(
            name=name,
            description=description,
            parameters=parameters,
            func=func
        )
        self._tools[name] = tool_def
        logger.debug(f"注册工具：{name}")

    def register_tool_from_base_tool(self, base_tool: BaseTool):
        """
        从 BaseTool 注册工具（基于 tools 列表显式声明）
        
        Args:
            base_tool: BaseTool 实例
        """
        import inspect
        
        # 获取工具名称和描述
        tool_name_prefix = base_tool.name
        
        # 获取工具方法字典
        tool_methods = base_tool.get_tool_methods()
        
        # 遍历 tools 列表（兼容 ToolDef 和旧格式 5-tuple）
        for entry in base_tool.tools:
            if isinstance(entry, ToolDef):
                tool_name = entry.name
                tool_desc = entry.description
                method_name = entry.method_name
                param_desc = entry.params
                return_desc = entry.returns
            else:
                tool_name, tool_desc, method_name, param_desc, return_desc = entry

            # 获取方法对象
            method = tool_methods.get(method_name)
            if not method:
                logger.warning(f"工具 {tool_name_prefix}.{tool_name} 的方法 {method_name} 未找到")
                continue

            # 构建工具名称：prefix_toolname
            full_tool_name = f"{tool_name_prefix}_{tool_name}"

            # 获取方法签名
            sig = inspect.signature(method)

            # 构建参数 schema
            parameters = {
                "type": "object",
                "properties": {},
                "required": []
            }

            for param_name, param in sig.parameters.items():
                if param_name == 'self':
                    continue

                param_type = "string"
                if param.annotation != inspect.Parameter.empty:
                    type_map = {
                        str: "string",
                        int: "integer",
                        float: "number",
                        bool: "boolean",
                        list: "array",
                        dict: "object"
                    }
                    param_type = type_map.get(param.annotation, "string")

                is_required = param.default == inspect.Parameter.empty
                param_info = param_desc.get(param_name, f"{param_name} 参数")
                if isinstance(param_info, dict):
                    # 将 param_info 中所有字段（enum、items、default 等）完整合并进 schema
                    prop: Dict[str, Any] = {k: v for k, v in param_info.items() if k != "default"}
                    # 如果 schema 中没有 type，使用 Python 类型注解推断的类型
                    if "type" not in prop:
                        prop["type"] = param_type
                    if "description" not in prop:
                        prop["description"] = f"{param_name} 参数"
                    # 如果 schema 中声明了 type，以 schema 为准（覆盖注解推断）
                    param_type = prop["type"]
                else:
                    prop = {
                        "type": param_type,
                        "description": str(param_info)
                    }

                parameters["properties"][param_name] = prop

                if is_required:
                    parameters["required"].append(param_name)
            
            # 构建完整描述（功能描述 + 返回说明）
            full_description = tool_desc
            if return_desc:
                returns_text = "；返回字段：" + ", ".join([f"{k}({v})" for k, v in return_desc.items()])
                full_description += returns_text
            
            # 注册工具
            self.register_tool(
                name=full_tool_name,
                description=full_description,
                parameters=parameters,
                func=method
            )
    
    def register_mcp_tool(
        self,
        name: str,
        description: str,
        input_schema: Dict[str, Any],
        func: Callable
    ):
        """
        注册 MCP (Model Context Protocol) 工具
        
        Args:
            name: 工具名称
            description: 工具描述
            input_schema: MCP 格式的输入 schema
            func: 实际执行的函数
        """
        # MCP 工具通常使用标准的 JSON Schema 格式
        parameters = {
            "type": "object",
            "properties": input_schema.get("properties", {}),
            "required": input_schema.get("required", [])
        }
        
        # 添加额外的 schema 信息
        if "additionalProperties" in input_schema:
            parameters["additionalProperties"] = input_schema["additionalProperties"]
        
        tool_def = ToolDefinition(
            name=name,
            description=description,
            parameters=parameters,
            func=func
        )
        self._tools[name] = tool_def
        logger.debug(f"注册 MCP 工具：{name}")

    def register_mcp_tools_from_server(self, mcp_server_tools: List[Dict[str, Any]]):
        """
        从 MCP Server 批量注册工具
        
        Args:
            mcp_server_tools: MCP Server 返回的工具列表
        """
        for tool_info in mcp_server_tools:
            tool_name = tool_info.get("name")
            tool_description = tool_info.get("description", "")
            input_schema = tool_info.get("inputSchema", {})
            
            # MCP 工具需要绑定实际的执行函数
            # 这里假设有一个通用的 MCP 调用函数
            if "mcp_call_func" in tool_info and tool_name is not None:
                self.register_mcp_tool(
                    name=tool_name,
                    description=tool_description,
                    input_schema=input_schema,
                    func=tool_info["mcp_call_func"]
                )
            else:
                logger.warning(f"MCP 工具 {tool_name} 缺少执行函数，跳过注册")
    
    async def _register_mcp_from_config_async(self, mcp_name: str):
        """
        从配置文件加载并注册指定名称的 MCP 工具（异步版本）
        
        Args:
            mcp_name: MCP Server 名称
        
        Returns:
            是否成功
        """
        try:
            from config import get_config
            config = get_config()
            
            # 检查 MCP 是否启用
            if not (hasattr(config, 'mcp') and config.mcp.enabled):
                logger.warning(f"MCP 功能未启用，跳过注册 {mcp_name}")
                return False
            
            # 检查是否有 servers 配置
            if not hasattr(config.mcp, 'servers'):
                logger.warning(f"没有配置 MCP Servers，跳过注册 {mcp_name}")
                return False
            
            servers = config.mcp.servers
            
            # 检查指定的 MCP 是否存在
            if mcp_name not in servers:
                logger.warning(f"MCP Server '{mcp_name}' 未在配置文件中找到")
                return False
            
            server_config = servers[mcp_name]
            
            # 检查是否启用
            if not (hasattr(server_config, 'enabled') and server_config.enabled):
                logger.warning(f"MCP Server '{mcp_name}' 未启用，跳过注册")
                return False
            
            # 从配置创建 MCPToolConfig
            from .mcp import MCPToolConfig
            
            # 构建连接参数
            port = getattr(server_config, 'port', None)
            command = getattr(server_config, 'command', None)
            
            connection_params = {}
            if port:
                connection_params = {"url": f"http://localhost:{port}/sse"}
            elif command:
                connection_params = {"command": command, "args": getattr(server_config, 'args', [])}
            
            mcp_config = MCPToolConfig(
                name=mcp_name,
                description=f"MCP Server: {mcp_name}",
                connection_type="sse" if port else "stdio",
                connection_params=connection_params
            )
            
            # 使用 MCPToolLoader 加载工具
            from .mcp.tool_loader import MCPToolLoader
            
            loader = MCPToolLoader()
            
            # 异步加载工具
            tool_infos = await loader.load_from_server(mcp_name, mcp_config)
            
            if not tool_infos:
                logger.warning(f"MCP Server '{mcp_name}' 没有加载到任何工具")
                return False
            
            # 注册每个工具方法
            for tool_info in tool_infos:
                # 将 MCP 工具方法注册到工具字典中
                tool_def = ToolDefinition(
                    name=tool_info.name,
                    description=tool_info.description,
                    parameters=tool_info.input_schema,
                    func=tool_info.call_method
                )
                
                self._tools[tool_info.name] = tool_def
                logger.debug(f"✅ 已注册 MCP 工具：{tool_info.name} (来自 {mcp_name})")
            
            # 保存 loader 以便后续清理
            if not hasattr(self, '_mcp_loaders'):
                self._mcp_loaders = []
            self._mcp_loaders.append(loader)
            
            return True
            
        except Exception as e:
            logger.error(f"MCP 工具 {mcp_name} 注册失败：{e}")
            import traceback
            traceback.print_exc()
            return False
    
    def register_mcp_from_config(self, mcp_name: str):
        """
        从配置文件加载并注册指定名称的 MCP 工具（同步包装器）
        
        Args:
            mcp_name: MCP Server 名称（需要在 config.yaml 的 mcp.servers 中配置）
        
        Example:
            # 注册 duckduckgo MCP 工具
            self.register_mcp_from_config("duckduckgo")
        """
        try:
            # 尝试获取当前事件循环
            import asyncio
            loop = asyncio.get_event_loop()
            
            # 检查事件循环是否正在运行
            if loop.is_running():
                # 事件循环正在运行，使用异步方式
                logger.warning(f"事件循环正在运行，MCP 工具 {mcp_name} 将在异步环境中注册")
                # 返回一个协程对象，由调用者决定如何执行
                return self._register_mcp_from_config_async(mcp_name)
            else:
                # 事件循环未运行，使用同步方式
                return loop.run_until_complete(self._register_mcp_from_config_async(mcp_name))
        except RuntimeError:
            # 没有事件循环，创建一个新的
            import asyncio
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            return loop.run_until_complete(self._register_mcp_from_config_async(mcp_name))
    
    def get_available_tools(self) -> List[Dict[str, Any]]:
        """获取可用的工具列表（用于发送给 LLM）"""
        return [tool.to_dict() for tool in self._tools.values()]
    
    def _build_tools_info(self) -> str:
        """
        构建工具信息文本（用于 system prompt）
        
        Returns:
            工具信息文本
        """
        if not self._tools:
            return ""
        
        tools_info = "## 可用工具\n\n"
        tools_info += "你可以调用以下工具来获取信息或执行操作：\n\n"
        
        for i, tool in enumerate(self._tools.values(), 1):
            tools_info += f"{i}. **{tool.name}**: {tool.description}\n"
        
        tools_info += "\n**使用说明**：当你需要获取数据或执行操作时，直接调用相应工具即可。系统会自动执行并返回结果。\n"
        
        return tools_info
    
    async def execute(
        self,
        user_input: str,
        system_prompt: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None
    ) -> AgentResult:
        """
        执行 Agent
        
        Args:
            user_input: 用户输入
            system_prompt: 系统提示词
            context: 上下文信息
        
        Returns:
            AgentResult: 执行结果
        """
        # 生成会话 ID
        session_id = datetime.now().strftime("%Y%m%d%H%M%S%f")

        logger.info(f"开始执行 Agent: {user_input[:100]}...")
        agent_logger.info(f"[SESSION {session_id}] Agent 执行开始 | 输入：{user_input[:200]}")

        create_session_log(session_id, self.name, user_input)
        add_session_event(session_id, "user_input", user_input)

        # 初始化消息历史
        self._messages = []
        
        # 添加系统提示（如果有）
        if system_prompt:
            # 动态添加工具列表信息
            tools_info = self._build_tools_info()
            if tools_info:
                system_prompt = f"{system_prompt}\n\n{tools_info}"
            
            self._messages.append(AgentMessage(role="system", content=system_prompt))
            agent_logger.debug(f"[SESSION {session_id}] 系统提示：{system_prompt[:500]}...")
        
        # 添加上下文信息（如果有）
        if context:
            context_str = json.dumps(context, ensure_ascii=False)
            self._messages.append(
                AgentMessage(role="system", content=f"以下是相关上下文信息：\n{context_str}")
            )
            agent_logger.debug(f"[SESSION {session_id}] 上下文：{context_str}")
        
        # 添加用户输入
        self._messages.append(AgentMessage(role="user", content=user_input))
        agent_logger.info(f"[SESSION {session_id}] [USER] {user_input}")
        
        # 执行 ReAct 循环
        iteration = 0
        tool_calls_history = []
        errors = []
        _prev_prompt = 0
        _cumul_prompt = 0
        _cumul_completion = 0

        while iteration < self.max_iterations:
            iteration += 1
            logger.debug(f"ReAct 迭代 {iteration}/{self.max_iterations}")
            agent_logger.info(f"[SESSION {session_id}] [ITERATION {iteration}] 开始第 {iteration} 轮推理")

            agent_logger.debug(f"[SESSION {session_id}] [ITERATION {iteration}] 调用 LLM...")
            response = await self._call_llm()
            _u = getattr(self, "_last_usage", {})
            if _u:
                _p = _u.get("prompt_tokens", 0)
                _c = _u.get("completion_tokens", 0)
                _delta_prompt = _p - _prev_prompt
                _prev_prompt = _p
                _cumul_prompt += _delta_prompt
                _cumul_completion += _c
                log_token_usage(f"agent_iteration_{iteration}", self.llm_client.model, _u,
                                session_id=session_id, delta_prompt=_delta_prompt,
                                cumul_total=_cumul_prompt + _cumul_completion)

            # 检查是否有工具调用
            if response.tool_calls:
                agent_logger.info(f"[SESSION {session_id}] [ITERATION {iteration}] LLM 决定调用 {len(response.tool_calls)} 个工具")

                # 将 assistant 消息（含 tool_calls）追加到历史，保持对话格式完整
                self._messages.append(response)

                # 执行工具调用
                for tool_call in response.tool_calls:
                    tool_name = tool_call["function"]["name"]
                    arguments = json.loads(tool_call["function"]["arguments"])

                    logger.debug(f"调用工具：{tool_name}, 参数：{arguments}")
                    agent_logger.info(f"[SESSION {session_id}] [TOOL CALL] 调用工具：{tool_name} | 参数：{json.dumps(arguments, ensure_ascii=False)}")
                    add_session_event(session_id, "tool_call",
                                      json.dumps({"tool": tool_name, "arguments": arguments}, ensure_ascii=False),
                                      iteration=iteration)

                    # 执行工具
                    _tool_start = time.monotonic()
                    try:
                        if tool_name not in self._tools:
                            raise ValueError(f"未知工具：{tool_name}")

                        tool = self._tools[tool_name]
                        if asyncio.iscoroutinefunction(tool.func):
                            result = await tool.func(**arguments)
                        else:
                            result = await asyncio.to_thread(tool.func, **arguments)
                        result = _strip_none(result)

                        # 记录工具调用
                        tool_calls_history.append({
                            "tool": tool_name,
                            "arguments": arguments,
                            "result": result,
                            "success": True
                        })

                        # 确保 result 可序列化（MCP 返回的 Pydantic 对象需转换）
                        if not isinstance(result, (dict, list, str, int, float, bool, type(None))):
                            if hasattr(result, "model_dump"):
                                result = result.model_dump()
                            else:
                                result = str(result)
                        _result_str = json.dumps(result, ensure_ascii=False)
                        agent_logger.info(f"[SESSION {session_id}] [TOOL RESULT] 工具 {tool_name} 执行成功 | 结果长度：{len(_result_str)} 字符")
                        agent_logger.debug(f"[SESSION {session_id}] [TOOL RESULT] 结果：{_result_str[:500]}...")
                        add_session_event(session_id, "tool_result",
                                          json.dumps({"tool": tool_name, "success": True, "result": _result_str[:3000]}, ensure_ascii=False),
                                          iteration=iteration)

                        # 将工具结果添加回消息
                        self._messages.append(
                            AgentMessage(
                                role="tool",
                                content=_result_str,
                                tool_call_id=tool_call["id"],
                                name=tool_name
                            )
                        )

                    except Exception as e:
                        _elapsed = time.monotonic() - _tool_start
                        try:
                            _args_str = json.dumps(arguments, ensure_ascii=False, default=repr)[:500]
                        except Exception:
                            _args_str = repr(arguments)[:500]
                        _tb = traceback.format_exc()
                        error_msg = f"工具 {tool_name} 执行失败：{type(e).__name__}: {str(e)}"
                        logger.error(
                            f"[SESSION {session_id}] [TOOL ERROR] {tool_name} | "
                            f"耗时:{_elapsed:.2f}s | 入参:{_args_str} | "
                            f"异常:{type(e).__name__}: {e}",
                            exc_info=True,
                        )
                        errors.append(error_msg)
                        agent_logger.error(
                            f"[SESSION {session_id}] [TOOL ERROR] 工具 {tool_name} 执行失败 | "
                            f"耗时:{_elapsed:.2f}s | 入参:{_args_str} | "
                            f"异常类型:{type(e).__name__} | 错误:{str(e)}\n{_tb}"
                        )
                        add_session_event(session_id, "tool_result",
                                          json.dumps({"tool": tool_name, "success": False, "error": error_msg}, ensure_ascii=False),
                                          iteration=iteration)

                        # 将错误返回给 LLM
                        self._messages.append(
                            AgentMessage(
                                role="tool",
                                content=json.dumps({"error": error_msg}, ensure_ascii=False),
                                tool_call_id=tool_call["id"],
                                name=tool_name
                            )
                        )

                # 继续下一轮迭代，让 LLM 基于工具结果继续分析
                agent_logger.info(f"[SESSION {session_id}] [ITERATION {iteration}] 工具调用完成，继续下一轮推理")
                continue
            else:
                # 没有工具调用，LLM 返回了最终结果
                logger.debug("LLM 返回最终结果")
                agent_logger.info(f"[SESSION {session_id}] [ITERATION {iteration}] LLM 返回最终结果，无工具调用")
                agent_logger.info(f"[SESSION {session_id}] [AI RESPONSE] {response.content[:500] if response.content else '无内容'}...")
                add_session_event(session_id, "ai_response", response.content or "", iteration=iteration)

                agent_logger.info(f"[SESSION {session_id}] Agent 执行完成 | 总迭代：{iteration}, 工具调用：{len(tool_calls_history)}, 错误：{len(errors)}")

                finish_session_log(session_id, "success", _cumul_prompt, _cumul_completion, _cumul_prompt + _cumul_completion,
                                   iterations=iteration, tools_used=len(tool_calls_history))
                return AgentResult(
                    success=True,
                    content=response.content or "",
                    tool_calls=tool_calls_history,
                    errors=errors if errors else None,
                    metadata={
                        "iterations": iteration,
                        "tools_used": len(tool_calls_history)
                    }
                )

        # 超过最大迭代次数
        logger.warning(f"超过最大迭代次数 {self.max_iterations}")
        agent_logger.error(f"[SESSION {session_id}] Agent 执行失败 | 原因：超过最大迭代次数 {self.max_iterations} | 总工具调用：{len(tool_calls_history)}")

        finish_session_log(session_id, "failed", _cumul_prompt, _cumul_completion, _cumul_prompt + _cumul_completion,
                           iterations=iteration, tools_used=len(tool_calls_history))
        return AgentResult(
            success=False,
            content="分析过程超过最大迭代次数，未能完成",
            tool_calls=tool_calls_history,
            errors=[f"超过最大迭代次数：{self.max_iterations}"],
            metadata={
                "iterations": iteration,
                "tools_used": len(tool_calls_history)
            }
        )
    
    async def _call_llm(self, tools: Optional[List[Dict[str, Any]]] = None) -> AgentMessage:
        """
        调用 LLM
        
        Args:
            tools: 工具列表（如果为 None，则使用已注册的工具）
        
        Returns:
            AgentMessage: LLM 响应
        """
        # 转换消息格式
        messages = [msg.to_dict() for msg in self._messages]
        
        # 获取可用工具
        if tools is None:
            tools = self.get_available_tools()
        
        # 调用 LLM
        response = await self.llm_client.chat_with_tools(
            messages=messages,
            tools=tools
        )
        
        # 保存本次 usage 供调用方读取
        self._last_usage: Dict[str, int] = response.get("usage", {})

        # 解析响应
        if "tool_calls" in response:
            return AgentMessage(
                role="assistant",
                tool_calls=response["tool_calls"]
            )
        else:
            return AgentMessage(
                role="assistant",
                content=response.get("content", "")
            )

    async def _call_llm_stream(self, tools: Optional[List[Dict[str, Any]]] = None):
        """
        流式调用 LLM

        Yields:
            {"type": "content_delta", "delta": "..."}  — 文本片段
            {"type": "llm_done", "message": AgentMessage, "usage": {...}}  — 完成
        """
        messages = [msg.to_dict() for msg in self._messages]
        if tools is None:
            tools = self.get_available_tools()

        async for event in self.llm_client.chat_with_tools_stream(messages=messages, tools=tools):
            if event["type"] == "content_delta":
                yield event
            elif event["type"] == "result":
                usage = event.get("usage", {})
                self._last_usage = usage
                tool_calls = event.get("tool_calls")
                content = event.get("content", "")
                reasoning_content = event.get("reasoning_content")
                if tool_calls:
                    # reasoning_content 必须随 tool_calls 消息带回，否则 thinking 模式下上下文断裂
                    message = AgentMessage(
                        role="assistant",
                        tool_calls=tool_calls,
                        reasoning_content=reasoning_content,
                    )
                else:
                    message = AgentMessage(role="assistant", content=content)
                yield {"type": "llm_done", "message": message, "usage": usage}

    async def execute_stream(
        self,
        user_input: str,
        system_prompt: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None
    ):
        """
        流式执行 Agent（异步生成器）
        
        Args:
            user_input: 用户输入
            system_prompt: 系统提示词
            context: 上下文信息
        
        Yields:
            事件字典，包含：
            - type: 事件类型 (start/thinking/tool_call/tool_result/thought/end/error)
            - data: 事件数据
        """
        # 生成会话 ID
        session_id = datetime.now().strftime("%Y%m%d%H%M%S%f")

        logger.info(f"开始执行 Agent（流式）: {user_input[:100]}...")
        agent_logger.info(f"[SESSION {session_id}] Agent 执行开始 | 输入：{user_input[:200]}")

        create_session_log(session_id, self.name, user_input)
        add_session_event(session_id, "user_input", user_input)

        # 发送开始事件
        yield {
            "type": "start",
            "session_id": session_id,
            "input": user_input
        }

        # 初始化消息历史
        self._messages = []
        
        # 添加系统提示（如果有）
        if system_prompt:
            # 动态添加工具列表信息
            tools_info = self._build_tools_info()
            if tools_info:
                system_prompt = f"{system_prompt}\n\n{tools_info}"
            
            self._messages.append(AgentMessage(role="system", content=system_prompt))
            agent_logger.debug(f"[SESSION {session_id}] 系统提示：{system_prompt[:500]}...")
        
        # 添加上下文信息（如果有）
        if context:
            context_str = json.dumps(context, ensure_ascii=False)
            self._messages.append(
                AgentMessage(role="system", content=f"以下是相关上下文信息：\n{context_str}")
            )
            agent_logger.debug(f"[SESSION {session_id}] 上下文：{context_str}")
        
        # 添加用户输入
        self._messages.append(AgentMessage(role="user", content=user_input))
        agent_logger.info(f"[SESSION {session_id}] [USER] {user_input}")
        
        # 执行 ReAct 循环
        iteration = 0
        tool_calls_history = []
        errors = []
        final_content = ""
        _prev_prompt = 0
        _cumul_prompt = 0
        _cumul_completion = 0

        while iteration < self.max_iterations:
            iteration += 1
            logger.debug(f"ReAct 迭代 {iteration}/{self.max_iterations}")
            agent_logger.info(f"[SESSION {session_id}] [ITERATION {iteration}] 开始第 {iteration} 轮推理")

            # 发送思考事件
            yield {
                "type": "thinking",
                "iteration": iteration,
                "message": f"开始第 {iteration} 轮推理..."
            }

            agent_logger.debug(f"[SESSION {session_id}] [ITERATION {iteration}] 调用 LLM...")
            response = await self._call_llm()
            _u = getattr(self, "_last_usage", {})
            if _u:
                _p = _u.get("prompt_tokens", 0)
                _c = _u.get("completion_tokens", 0)
                _delta_prompt = _p - _prev_prompt
                _prev_prompt = _p
                _cumul_prompt += _delta_prompt
                _cumul_completion += _c
                log_token_usage(f"agent_iteration_{iteration}", self.llm_client.model, _u,
                                session_id=session_id, delta_prompt=_delta_prompt,
                                cumul_total=_cumul_prompt + _cumul_completion)

            # 检查是否有工具调用
            if response.tool_calls:
                agent_logger.info(f"[SESSION {session_id}] [ITERATION {iteration}] LLM 决定调用 {len(response.tool_calls)} 个工具")

                # 将 assistant 消息（含 tool_calls）追加到历史，保持对话格式完整
                self._messages.append(response)

                # 发送工具调用事件
                for tool_call in response.tool_calls:
                    tool_name = tool_call["function"]["name"]
                    arguments = json.loads(tool_call["function"]["arguments"])

                    logger.debug(f"调用工具：{tool_name}, 参数：{arguments}")
                    agent_logger.info(f"[SESSION {session_id}] [TOOL CALL] 调用工具：{tool_name} | 参数：{json.dumps(arguments, ensure_ascii=False)}")
                    add_session_event(session_id, "tool_call",
                                      json.dumps({"tool": tool_name, "arguments": arguments}, ensure_ascii=False),
                                      iteration=iteration)

                    # 发送工具调用事件
                    yield {
                        "type": "tool_call",
                        "tool": tool_name,
                        "arguments": arguments,
                        "iteration": iteration
                    }

                    # 执行工具调用
                    _tool_start = time.monotonic()
                    try:
                        if tool_name not in self._tools:
                            raise ValueError(f"未知工具：{tool_name}")

                        tool = self._tools[tool_name]
                        if asyncio.iscoroutinefunction(tool.func):
                            result = await tool.func(**arguments)
                        else:
                            result = await asyncio.to_thread(tool.func, **arguments)
                        result = _strip_none(result)
                        result_str = json.dumps(result, ensure_ascii=False)

                        # 发送工具结果事件
                        agent_logger.info(f"[SESSION {session_id}] [TOOL RESULT] 工具 {tool_name} 执行成功 | 结果长度：{len(result_str)}")
                        add_session_event(session_id, "tool_result",
                                          json.dumps({"tool": tool_name, "success": True, "result": result_str[:3000]}, ensure_ascii=False),
                                          iteration=iteration)
                        yield {
                            "type": "tool_result",
                            "tool": tool_name,
                            "success": True,
                            "result": result_str,
                            "iteration": iteration
                        }

                        # 添加到历史记录
                        tool_calls_history.append({
                            "tool": tool_name,
                            "arguments": arguments,
                            "result": result,
                            "success": True
                        })

                        # 添加到消息历史
                        self._messages.append(
                            AgentMessage(
                                role="tool",
                                content=result_str,
                                tool_call_id=tool_call["id"],
                                name=tool_name
                            )
                        )

                    except Exception as e:
                        _elapsed = time.monotonic() - _tool_start
                        try:
                            _args_str = json.dumps(arguments, ensure_ascii=False, default=repr)[:500]
                        except Exception:
                            _args_str = repr(arguments)[:500]
                        _tb = traceback.format_exc()
                        error_msg = f"工具 {tool_name} 执行失败：{type(e).__name__}: {str(e)}"
                        logger.error(
                            f"[SESSION {session_id}] [TOOL ERROR] {tool_name} | "
                            f"耗时:{_elapsed:.2f}s | 入参:{_args_str} | "
                            f"异常:{type(e).__name__}: {e}",
                            exc_info=True,
                        )
                        agent_logger.error(
                            f"[SESSION {session_id}] [TOOL ERROR] 工具 {tool_name} 执行失败 | "
                            f"耗时:{_elapsed:.2f}s | 入参:{_args_str} | "
                            f"异常类型:{type(e).__name__} | 错误:{str(e)}\n{_tb}"
                        )
                        add_session_event(session_id, "tool_result",
                                          json.dumps({"tool": tool_name, "success": False, "error": error_msg}, ensure_ascii=False),
                                          iteration=iteration)

                        yield {
                            "type": "tool_result",
                            "tool": tool_name,
                            "success": False,
                            "error": error_msg,
                            "iteration": iteration
                        }

                        errors.append(error_msg)
                        tool_calls_history.append({
                            "tool": tool_name,
                            "arguments": arguments,
                            "result": None,
                            "success": False
                        })

                        self._messages.append(
                            AgentMessage(
                                role="tool",
                                content=json.dumps({"error": error_msg}, ensure_ascii=False),
                                tool_call_id=tool_call["id"],
                                name=tool_name
                            )
                        )

                # 继续下一轮迭代，让 LLM 基于工具结果继续分析
                agent_logger.info(f"[SESSION {session_id}] [ITERATION {iteration}] 工具调用完成，继续下一轮推理")
                continue
            else:
                # 没有工具调用，LLM 返回了最终结果
                logger.debug("LLM 返回最终结果")
                agent_logger.info(f"[SESSION {session_id}] [ITERATION {iteration}] LLM 返回最终结果，无工具调用")
                agent_logger.info(f"[SESSION {session_id}] [AI RESPONSE] {response.content[:500] if response.content else '无内容'}...")

                final_content = response.content or ""
                add_session_event(session_id, "ai_response", final_content, iteration=iteration)

                # 发送思考事件
                yield {
                    "type": "thought",
                    "content": final_content[:1000] if len(final_content) > 1000 else final_content,
                    "iteration": iteration
                }

                agent_logger.info(f"[SESSION {session_id}] Agent 执行完成 | 总迭代：{iteration}, 工具调用：{len(tool_calls_history)}, 错误：{len(errors)}")

                finish_session_log(session_id, "success", _cumul_prompt, _cumul_completion, _cumul_prompt + _cumul_completion,
                                   iterations=iteration, tools_used=len(tool_calls_history))
                # 发送结束事件
                yield {
                    "type": "end",
                    "success": True,
                    "content": final_content,
                    "iterations": iteration,
                    "tools_used": len(tool_calls_history),
                    "tool_calls": tool_calls_history,
                    "errors": errors if errors else None
                }

                return

        # 超过最大迭代次数
        logger.warning(f"超过最大迭代次数 {self.max_iterations}")
        agent_logger.error(f"[SESSION {session_id}] Agent 执行失败 | 原因：超过最大迭代次数 {self.max_iterations} | 总工具调用：{len(tool_calls_history)}")

        finish_session_log(session_id, "failed", _cumul_prompt, _cumul_completion, _cumul_prompt + _cumul_completion,
                           iterations=iteration, tools_used=len(tool_calls_history))
        # 发送错误事件
        yield {
            "type": "error",
            "message": f"超过最大迭代次数：{self.max_iterations}",
            "iterations": iteration,
            "tools_used": len(tool_calls_history),
            "tool_calls": tool_calls_history
        }
    
    def execute_sync(
        self,
        user_input: str,
        system_prompt: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None
    ) -> AgentResult:
        """
        同步执行 Agent
        
        Args:
            user_input: 用户输入
            system_prompt: 系统提示词
            context: 上下文信息
        
        Returns:
            AgentResult: 执行结果
        """
        import asyncio
        import nest_asyncio
        
        # 尝试应用 nest_asyncio 以支持在已运行的事件循环中运行
        try:
            nest_asyncio.apply()
        except Exception:
            pass  # 如果已经应用过，忽略
        
        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
        
        # 检查事件循环是否已经在运行
        if loop.is_running():
            # 如果已经在运行，使用异步方式
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as executor:
                future = executor.submit(
                    asyncio.run,
                    self.execute(user_input, system_prompt, context)
                )
                return future.result()
        else:
            return loop.run_until_complete(
                self.execute(user_input, system_prompt, context)
            )
