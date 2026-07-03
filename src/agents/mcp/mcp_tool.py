"""
MCP Tool - MCP 工具封装器

将 MCP Server 提供的工具封装成 BaseTool 格式，方便集成到 Agent 中
"""

from typing import Any, Dict, List, Callable, Optional

from ..base_tool import BaseTool
from .client import MCPClient

from src.monitor.logger import agent_logger as logger


class MCPToolConfig:
    """MCP 工具配置"""
    
    def __init__(
        self,
        name: str,
        description: str,
        connection_type: str = "sse",
        connection_params: Optional[Dict[str, Any]] = None
    ):
        """
        MCP 工具配置
        
        Args:
            name: MCP Server 名称
            description: MCP Server 描述
            connection_type: 连接方式 (stdio/sse)
            connection_params: 连接参数
                - stdio: {"command": "xxx", "args": [...]}
                - sse: {"url": "http://..."}
        """
        self.name = name
        self.description = description
        self.connection_type = connection_type
        self.connection_params = connection_params or {}
    
    def __repr__(self) -> str:
        return f"MCPToolConfig(name={self.name}, type={self.connection_type})"


class MCPTool(BaseTool):
    """
    MCP 工具封装器
    
    将外部 MCP Server 提供的工具封装成 BaseTool 格式
    """
    
    name = "mcp"
    description = "MCP 工具集 - 动态加载外部 MCP Server 提供的工具"
    
    # 工具方法列表会在初始化时动态生成
    tools: List[Any] = []
    
    def __init__(self, config: MCPToolConfig):
        """
        初始化 MCP 工具
        
        Args:
            config: MCP 工具配置
        """
        self.config = config
        self.mcp_client = MCPClient()
        self._connected = False
        self._mcp_tools: List[Dict[str, Any]] = []
        self._tool_methods: Dict[str, Callable] = {}
        
        super().__init__()
    
    def _initialize(self):
        """初始化：连接 MCP Server 并加载工具"""
        try:
            logger.debug(f"正在连接 MCP Server: {self.config.name}")
            
            # 根据连接类型连接
            if self.config.connection_type == "sse":
                success = self._connect_sse()
            elif self.config.connection_type == "stdio":
                success = self._connect_stdio()
            else:
                logger.error(f"不支持的连接类型：{self.config.connection_type}")
                success = False
            
            if success:
                self._connected = True
                self._load_tools()
                logger.debug(f"MCP Server '{self.config.name}' 连接成功，加载 {len(self._mcp_tools)} 个工具")
            else:
                logger.error(f"MCP Server '{self.config.name}' 连接失败")
                
        except Exception as e:
            logger.error(f"MCP Server 初始化失败：{e}")
            import traceback
            traceback.print_exc()
    
    def _connect_sse(self) -> bool:
        """通过 SSE 连接 MCP Server"""
        import asyncio
        
        async def connect():
            return await self.mcp_client.connect_sse(
                name=self.config.name,
                url=self.config.connection_params.get("url", "")
            )
        
        return asyncio.run(connect())
    
    def _connect_stdio(self) -> bool:
        """通过 stdio 连接 MCP Server"""
        import asyncio
        
        async def connect():
            return await self.mcp_client.connect_stdio(
                name=self.config.name,
                command=self.config.connection_params.get("command", ""),
                args=self.config.connection_params.get("args", [])
            )
        
        return asyncio.run(connect())
    
    def _load_tools(self):
        """加载 MCP Server 提供的工具"""
        # 获取所有工具
        all_tools = self.mcp_client.list_tools()
        
        # 过滤出当前 Server 的工具
        server_tools = [t for t in all_tools if t["server"] == self.config.name]
        
        # 构建 tools 列表和工具方法字典
        self.tools = []
        self._tool_methods = {}
        
        for tool_info in server_tools:
            tool_name = tool_info["name"]
            tool_desc = tool_info["description"]
            tool_key = tool_info["key"]
            
            # 构建参数说明
            input_schema = tool_info.get("input_schema", {})
            params_desc = self._extract_params_description(input_schema)
            
            # 构建返回说明
            return_desc = {"result": "执行结果"}
            
            # 添加到 tools 列表
            method_name = f"call_{tool_name}"
            self.tools.append((
                tool_name,
                tool_desc,
                method_name,
                params_desc,
                return_desc
            ))
            
            # 创建工具方法
            self._tool_methods[method_name] = self._create_tool_method(tool_key)
        
        self._mcp_tools = server_tools
    
    def _extract_params_description(self, input_schema: Dict) -> Dict[str, str]:
        """从 JSON Schema 提取参数说明"""
        params_desc = {}
        
        properties = input_schema.get("properties", {})
        required = input_schema.get("required", [])
        
        for param_name, param_info in properties.items():
            param_type = param_info.get("type", "string")
            param_desc = param_info.get("description", "")
            default = param_info.get("default", "必填" if param_name in required else "可选")
            
            params_desc[param_name] = f"{param_type}: {param_desc} (默认：{default})"
        
        return params_desc
    
    def _create_tool_method(self, tool_key: str) -> Callable:
        """创建工具调用方法"""
        async def call_method(**kwargs):
            """调用 MCP 工具"""
            try:
                # 提取 server_name 和 tool_name
                parts = tool_key.split("_", 1)
                if len(parts) != 2:
                    raise ValueError(f"无效的工具 key: {tool_key}")
                
                server_name, tool_name = parts
                
                logger.debug(f"调用 MCP 工具：{server_name}.{tool_name}, 参数：{kwargs}")
                
                result = await self.mcp_client.call_tool(
                    server_name=server_name,
                    tool_name=tool_name,
                    arguments=kwargs
                )

                logger.debug(f"MCP 工具调用成功：{tool_name}")

                # CallToolResult 是 Pydantic 对象，转为可序列化结构
                if hasattr(result, "content"):
                    texts = []
                    for item in result.content:
                        if hasattr(item, "text"):
                            texts.append(item.text)
                        elif hasattr(item, "model_dump"):
                            texts.append(item.model_dump())
                        else:
                            texts.append(str(item))
                    return {"result": texts, "is_error": getattr(result, "isError", False)}

                # 兜底：Pydantic 模型转 dict，再不行转字符串
                if hasattr(result, "model_dump"):
                    return result.model_dump()
                if hasattr(result, "__dict__"):
                    return result.__dict__
                return {"result": str(result)}
                
            except Exception as e:
                logger.error(f"MCP 工具调用失败：{tool_key}, 错误：{e}")
                raise
        
        return call_method
    
    def get_tool_methods(self) -> Dict[str, Callable]:
        """获取工具方法字典"""
        return self._tool_methods
    
    def get_info(self) -> Dict[str, Any]:
        """获取工具信息"""
        info = super().get_info()
        info.update({
            "mcp_server": self.config.name,
            "connection_type": self.config.connection_type,
            "connected": self._connected,
            "mcp_tools_count": len(self._mcp_tools)
        })
        return info
    
    def __repr__(self) -> str:
        return f"MCPTool(name={self.config.name}, connected={self._connected}, tools={len(self._mcp_tools)})"
