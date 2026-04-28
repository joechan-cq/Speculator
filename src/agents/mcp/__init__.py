"""
MCP Client 集成 - 连接外部 MCP Server

提供统一的 MCP Client 接口，用于连接和调用外部 MCP Server
"""

from .client import MCPClient
from .server_manager import MCPServerManager

__all__ = ["MCPClient", "MCPServerManager"]
