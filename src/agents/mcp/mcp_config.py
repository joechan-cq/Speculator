"""
MCP 配置文件

集中管理所有 MCP Server 配置
"""

from typing import Dict, List, Any, Optional


# 默认 MCP Server 配置
DEFAULT_MCP_SERVERS: List[Dict[str, Any]] = [
    {
        "name": "duckduckgo",
        "description": "DuckDuckGo 搜索服务 - 提供网页搜索和内容抓取功能",
        "connection_type": "sse",
        "connection_params": {
            "url": "http://localhost:8000/sse"
        }
    }
]


# 可选的 MCP Server 配置示例
OPTIONAL_MCP_SERVERS: List[Dict[str, Any]] = [
    # 文件系统服务
    # {
    #     "name": "filesystem",
    #     "description": "文件系统服务 - 提供文件读写功能",
    #     "connection_type": "stdio",
    #     "connection_params": {
    #         "command": "npx",
    #         "args": ["-y", "@modelcontextprotocol/server-filesystem", "/tmp"]
    #     }
    # },
    
    # SQLite 数据库服务
    # {
    #     "name": "sqlite",
    #     "description": "SQLite 数据库服务 - 提供数据库查询功能",
    #     "connection_type": "stdio",
    #     "connection_params": {
    #         "command": "npx",
    #         "args": ["-y", "@modelcontextprotocol/server-sqlite"]
    #     }
    # },
    
    # 天气服务
    # {
    #     "name": "weather",
    #     "description": "天气查询服务",
    #     "connection_type": "stdio",
    #     "connection_params": {
    #         "command": "npx",
    #         "args": ["-y", "@modelcontextprotocol/server-weather"]
    #     }
    # },
    
    # GitHub 服务
    # {
    #     "name": "github",
    #     "description": "GitHub 服务 - 提供仓库查询、Issue 管理等功能",
    #     "connection_type": "stdio",
    #     "connection_params": {
    #         "command": "npx",
    #         "args": ["-y", "@modelcontextprotocol/server-github"]
    #     }
    # },
    
    # Google Drive 服务
    # {
    #     "name": "gdrive",
    #     "description": "Google Drive 服务 - 提供文件存储和检索功能",
    #     "connection_type": "stdio",
    #     "connection_params": {
    #         "command": "npx",
    #         "args": ["-y", "@modelcontextprotocol/server-gdrive"]
    #     }
    # }
]


def get_all_mcp_servers(include_optional: bool = False) -> List[Dict[str, Any]]:
    """
    获取所有 MCP Server 配置
    
    Args:
        include_optional: 是否包含可选的 MCP Server
    
    Returns:
        MCP Server 配置列表
    """
    if include_optional:
        return DEFAULT_MCP_SERVERS + OPTIONAL_MCP_SERVERS
    return DEFAULT_MCP_SERVERS.copy()


def get_mcp_server(name: str) -> Optional[Dict[str, Any]]:
    """
    获取指定名称的 MCP Server 配置
    
    Args:
        name: MCP Server 名称
    
    Returns:
        MCP Server 配置，如果不存在则返回 None
    """
    all_servers = get_all_mcp_servers(include_optional=True)
    for server in all_servers:
        if server["name"] == name:
            return server
    return None
