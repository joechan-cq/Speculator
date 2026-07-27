"""
MCP Tool Loader - MCP 工具加载器

直接从 MCP Server 加载工具方法，不需要封装成 BaseTool
"""

from typing import Any, Dict, List, Callable, Optional

from .client import MCPClient
from .mcp_tool import MCPToolConfig

from src.monitor.logger import agent_logger as logger


class MCPToolInfo:
    """MCP 工具信息"""
    
    def __init__(
        self,
        name: str,
        description: str,
        call_method: Callable,
        input_schema: Dict[str, Any],
        server_name: str
    ):
        self.name = name
        self.description = description
        self.call_method = call_method
        self.input_schema = input_schema
        self.server_name = server_name
    
    def __repr__(self) -> str:
        return f"MCPToolInfo(name={self.name}, server={self.server_name})"


class MCPToolLoader:
    """
    MCP 工具加载器
    
    负责连接 MCP Server 并提取工具方法
    """
    
    def __init__(self):
        self._clients: Dict[str, MCPClient] = {}
        self._tools: Dict[str, MCPToolInfo] = {}
    
    async def load_from_server(
        self,
        server_name: str,
        config: MCPToolConfig
    ) -> List[MCPToolInfo]:
        """
        从 MCP Server 加载工具
        
        Args:
            server_name: Server 名称
            config: MCP Server 配置
            
        Returns:
            加载的工具列表
        """
        try:
            logger.info(f"🔌 正在连接 MCP Server: {server_name}")
            
            # 创建并连接 MCP 客户端
            client = MCPClient()
            
            # 根据连接类型连接
            if config.connection_type == "sse":
                success = await self._connect_sse(client, config)
            elif config.connection_type == "stdio":
                success = await self._connect_stdio(client, config)
            else:
                logger.error(f"不支持的连接类型：{config.connection_type}")
                return []
            
            if not success:
                logger.error(f"❌ MCP Server '{server_name}' 连接失败")
                return []
            
            # 保存客户端
            self._clients[server_name] = client
            
            # 获取工具列表（list_tools 不是异步方法）
            tools = client.list_tools()
            logger.info(f"✅ MCP Server '{server_name}' 连接成功，找到 {len(tools)} 个工具")
            
            # 转换为 MCPToolInfo
            tool_infos = []
            for tool in tools:
                tool_name = tool.get("name", "")
                if not tool_name:
                    continue
                
                # 创建工具调用方法（使用默认参数捕获当前 tool_name）
                async def call_tool(tool_name=tool_name, **kwargs):
                    result = await client.call_tool(server_name, tool_name, kwargs)
                    # CallToolResult 是 Pydantic 对象，需要转换为可序列化格式
                    if hasattr(result, 'model_dump'):
                        return result.model_dump()
                    return result
                
                tool_info = MCPToolInfo(
                    name=tool_name,
                    description=tool.get("description", ""),
                    call_method=call_tool,
                    input_schema=tool.get("input_schema", {}),
                    server_name=server_name
                )
                
                tool_infos.append(tool_info)
                self._tools[f"{server_name}_{tool_name}"] = tool_info
                logger.debug(f"  📦 加载工具：{tool_name}")
            
            return tool_infos
            
        except Exception as e:
            logger.error(f"❌ 加载 MCP Server '{server_name}' 失败：{e}")
            import traceback
            traceback.print_exc()
            return []
    
    async def _connect_sse(self, client: MCPClient, config: MCPToolConfig) -> bool:
        """连接 SSE 模式的 MCP Server"""
        try:
            url = config.connection_params.get("url", "")
            if not url:
                logger.error("SSE 连接缺少 URL 参数")
                return False
            
            await client.connect_sse(config.name, url)
            return True
        except Exception as e:
            logger.error(f"SSE 连接失败：{e}")
            return False
    
    async def _connect_stdio(self, client: MCPClient, config: MCPToolConfig) -> bool:
        """连接 stdio 模式的 MCP Server"""
        try:
            command = config.connection_params.get("command", "")
            args = config.connection_params.get("args", [])
            
            if not command:
                logger.error("stdio 连接缺少 command 参数")
                return False
            
            await client.connect_stdio(config.name, command, args)
            return True
        except Exception as e:
            logger.error(f"stdio 连接失败：{e}")
            return False
    
    def get_tool(self, tool_name: str) -> Optional[MCPToolInfo]:
        """获取工具信息"""
        return self._tools.get(tool_name)
    
    def get_all_tools(self) -> List[MCPToolInfo]:
        """获取所有工具"""
        return list(self._tools.values())
    
    async def cleanup(self):
        """清理所有连接"""
        logger.info(f"🧹 清理 {len(self._clients)} 个 MCP 连接...")
        
        for name, client in self._clients.items():
            try:
                await client.disconnect(name)
                logger.info(f"  ✅ 已关闭 MCP Server: {name}")
            except Exception as e:
                logger.error(f"  ❌ 关闭 MCP Server '{name}' 失败：{e}")
        
        self._clients.clear()
        self._tools.clear()


# 全局工具加载器实例
global_tool_loader = MCPToolLoader()
