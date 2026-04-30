"""
MCP Client - 用于连接外部 MCP Server

使用方式：
1. 连接到公共/第三方的 MCP Server
2. 调用外部 MCP 提供的工具
3. 作为本地 Tools 的扩展
"""
import asyncio
from typing import Any, Dict, List, Optional
from pathlib import Path
from contextlib import asynccontextmanager

from ...monitor.logger import get_agent_logger

logger = get_agent_logger()

try:
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
    from mcp.client.sse import sse_client
    MCP_AVAILABLE = True
except ImportError:
    MCP_AVAILABLE = False
    logger.warning("MCP 库未安装，MCP 功能将不可用")
    logger.warning("请安装：pip install mcp")


class SSEConnectionManager:
    """SSE 连接管理器 - 解决 anyio 任务组跨任务问题"""
    
    def __init__(self, url: str):
        self.url = url
        self._task = None
        self._read_stream = None
        self._write_stream = None
        self._session = None
        self._connected = False
        self._close_event = asyncio.Event()
    
    async def _connection_loop(self):
        """后台连接循环 - 在同一个任务中管理整个生命周期"""
        try:
            async with sse_client(url=self.url) as (read_stream, write_stream):
                self._read_stream = read_stream
                self._write_stream = write_stream
                
                async with ClientSession(read_stream, write_stream) as session:
                    self._session = session
                    await session.initialize()
                    
                    self._connected = True
                    
                    # 等待关闭信号
                    await self._close_event.wait()
        except Exception as e:
            logger.error(f"SSE 连接异常：{e}")
            self._connected = False
        finally:
            self._connected = False
    
    async def connect(self):
        """启动连接"""
        self._close_event.clear()
        self._task = asyncio.create_task(self._connection_loop())
        
        # 等待连接建立
        while not self._connected and not self._task.done():
            await asyncio.sleep(0.1)
        
        if not self._connected:
            raise RuntimeError("SSE 连接失败")
    
    async def disconnect(self):
        """关闭连接"""
        if self._close_event:
            self._close_event.set()
        
        if self._task:
            await self._task
    
    @property
    def is_connected(self):
        return self._connected
    
    @property
    def session(self):
        return self._session
    
    @property
    def read_stream(self):
        return self._read_stream
    
    @property
    def write_stream(self):
        return self._write_stream


class MCPClient:
    """
    MCP 客户端 - 连接外部 MCP Server
    
    支持的连接方式：
    1. stdio - 通过命令行启动的 MCP Server
    2. SSE - 通过 HTTP SSE 端点连接
    """
    
    def __init__(self):
        self.clients: Dict[str, Any] = {}  # MCP 客户端连接
        self.tools: Dict[str, Dict] = {}  # 可用的工具列表
    
    async def connect_stdio(self, name: str, command: str, args: List[str]):
        """
        通过 stdio 方式连接 MCP Server
        
        Args:
            name: 连接名称（用于标识）
            command: 启动命令（如 "npx", "python"）
            args: 命令参数
        
        示例：
            # 连接本地的 MCP Server
            await client.connect_stdio("local", "python", ["mcp_server.py"])
            
            # 连接 npx 安装的 MCP Server
            await client.connect_stdio("weather", "npx", ["-y", "@modelcontextprotocol/server-weather"])
        """
        if not MCP_AVAILABLE:
            logger.error("MCP 库未安装")
            return False
        
        try:
            logger.info(f"🔌 正在连接 MCP Server (stdio): {name}")
            logger.info(f"   命令：{command} {' '.join(args)}")
            
            # 创建客户端参数
            server_params = StdioServerParameters(
                command=command,
                args=args
            )
            
            # 创建并进入 stdio 上下文
            stdio_cm = stdio_client(server_params)
            read_stream, write_stream = await stdio_cm.__aenter__()
            
            # 创建会话
            session = ClientSession(read_stream, write_stream)
            await session.__aenter__()
            await session.initialize()
            
            # 获取工具列表
            tools_result = await session.list_tools()
            
            # 注册工具
            for tool in tools_result.tools:
                tool_key = f"{name}_{tool.name}"
                self.tools[tool_key] = {
                    "server": name,
                    "connection_type": "stdio",
                    "tool": tool,
                    "session": session,
                    "stdio_cm": stdio_cm,
                    "read_stream": read_stream,
                    "write_stream": write_stream
                }
                logger.info(f"  ✅ 工具：{tool.name} - {tool.description}")
            
            self.clients[name] = {
                "session": session,
                "stdio_cm": stdio_cm,
                "read_stream": read_stream,
                "write_stream": write_stream
            }
            
            logger.info(f"✅ MCP Server '{name}' 已连接，提供 {len(tools_result.tools)} 个工具")
            return True
            
        except Exception as e:
            logger.error(f"❌ 连接 MCP Server 失败：{name}, 错误：{e}")
            import traceback
            traceback.print_exc()
            return False
    
    async def connect_sse(self, name: str, url: str, timeout: int = 30):
        """
        通过 SSE 方式连接 MCP Server
        
        Args:
            name: 连接名称
            url: SSE 端点 URL
            timeout: 超时时间（秒）
        
        示例：
            # 连接远程 MCP Server
            await client.connect_sse("remote", "http://example.com:8000/sse")
        """
        if not MCP_AVAILABLE:
            logger.error("MCP 库未安装")
            return False
        
        try:
            logger.info(f"🔌 正在连接 MCP Server (SSE): {name}")
            logger.info(f"   URL: {url}")
            logger.info(f"   超时：{timeout}秒")
            
            # 创建连接管理器
            conn_manager = SSEConnectionManager(url=url)
            
            # 启动连接（带超时）
            await asyncio.wait_for(conn_manager.connect(), timeout=timeout)
            
            session = conn_manager.session
            
            logger.info("📋 正在获取工具列表...")
            tools_result = await session.list_tools()
            
            # 注册工具
            for tool in tools_result.tools:
                tool_key = f"{name}_{tool.name}"
                self.tools[tool_key] = {
                    "server": name,
                    "connection_type": "sse",
                    "tool": tool,
                    "session": session,
                    "conn_manager": conn_manager
                }
                logger.info(f"  ✅ 工具：{tool.name} - {tool.description}")
            
            self.clients[name] = {
                "session": session,
                "conn_manager": conn_manager,
                "connection_active": True
            }
            
            logger.info(f"✅ MCP Server '{name}' 已连接，提供 {len(tools_result.tools)} 个工具")
            return True
            
        except asyncio.TimeoutError:
            logger.error(f"❌ 连接超时（{timeout}秒）")
            return False
        except Exception as e:
            logger.error(f"❌ 连接 MCP Server 失败：{name}, 错误：{e}")
            import traceback
            traceback.print_exc()
            return False
    
    async def call_tool(
        self,
        server_name: str,
        tool_name: str,
        arguments: Dict[str, Any]
    ) -> Any:
        """
        调用 MCP 工具
        
        Args:
            server_name: MCP Server 名称
            tool_name: 工具名称
            arguments: 工具参数
        
        Returns:
            工具执行结果
        """
        # 检查连接是否存在
        if server_name not in self.clients:
            raise ValueError(f"MCP Server 未连接：{server_name}")
        
        client_info = self.clients[server_name]
        session = client_info.get("session")
        
        if session is None:
            raise ValueError(f"MCP Server 会话不存在：{server_name}")
        
        try:
            logger.info(f"🔧 调用 MCP 工具：{server_name}.{tool_name}")
            
            result = await session.call_tool(tool_name, arguments)
            
            logger.info(f"✅ MCP 工具调用成功：{tool_name}")
            return result
            
        except Exception as e:
            logger.error(f"❌ MCP 工具调用失败：{tool_name}, 错误：{e}")
            raise
    
    def list_tools(self) -> List[Dict]:
        """获取所有可用的 MCP 工具列表"""
        tools = []
        for tool_key, tool_info in self.tools.items():
            tools.append({
                "key": tool_key,
                "server": tool_info["server"],
                "name": tool_info["tool"].name,
                "description": tool_info["tool"].description,
                "input_schema": tool_info["tool"].inputSchema,
                "connection_type": tool_info["connection_type"]
            })
        return tools
    
    async def disconnect(self, name: str):
        """断开 MCP Server 连接"""
        if name in self.clients:
            client_info = self.clients[name]
            
            # 使用连接管理器关闭（优先）
            if "conn_manager" in client_info:
                try:
                    await client_info["conn_manager"].disconnect()
                except Exception as e:
                    logger.warning(f"关闭连接管理器时出错：{e}")
            else:
                # 兼容旧方式：手动关闭 session 和 transport
                if "session" in client_info:
                    try:
                        await client_info["session"].__aexit__(None, None, None)
                    except Exception as e:
                        logger.warning(f"关闭 session 时出错：{e}")
                
                if "stdio_cm" in client_info:
                    try:
                        await client_info["stdio_cm"].__aexit__(None, None, None)
                    except Exception as e:
                        logger.warning(f"关闭 stdio transport 时出错：{e}")
                elif "sse_cm" in client_info:
                    try:
                        await client_info["sse_cm"].__aexit__(None, None, None)
                    except Exception as e:
                        logger.warning(f"关闭 sse transport 时出错：{e}")
            
            del self.clients[name]
        
        # 清理工具
        keys_to_remove = [k for k in self.tools.keys() if k.startswith(f"{name}_")]
        for key in keys_to_remove:
            del self.tools[key]
        
        logger.info(f"🔌 MCP Server '{name}' 已断开")
    
    async def disconnect_all(self):
        """断开所有 MCP 连接"""
        for name in list(self.clients.keys()):
            await self.disconnect(name)
        
        logger.info("🔌 所有 MCP 连接已断开")
