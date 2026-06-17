"""
MCP Registry - MCP 工具注册表

用于管理和注册所有 MCP Server 配置
"""

from typing import Dict, List, Optional

from .mcp_tool import MCPTool, MCPToolConfig

from src.monitor.logger import agent_logger as logger


class MCPRegistry:
    """
    MCP 注册表
    
    用于管理和注册所有 MCP Server 配置
    """
    
    _instance = None
    _configs: Dict[str, MCPToolConfig] = {}
    _tools: Dict[str, MCPTool] = {}
    
    def __new__(cls):
        """单例模式"""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def register(self, config: MCPToolConfig):
        """
        注册 MCP Server 配置
        
        Args:
            config: MCP 工具配置
        """
        self._configs[config.name] = config
        logger.debug(f"注册 MCP Server 配置：{config.name} (type={config.connection_type})")
    
    def unregister(self, name: str):
        """
        注销 MCP Server 配置
        
        Args:
            name: MCP Server 名称
        """
        if name in self._configs:
            del self._configs[name]
            logger.debug(f"注销 MCP Server 配置：{name}")
        
        if name in self._tools:
            del self._tools[name]
            logger.debug(f"注销 MCP 工具：{name}")
    
    def get_config(self, name: str) -> Optional[MCPToolConfig]:
        """
        获取 MCP Server 配置
        
        Args:
            name: MCP Server 名称
        
        Returns:
            MCP 工具配置，如果不存在则返回 None
        """
        return self._configs.get(name)
    
    def get_tool(self, name: str) -> Optional[MCPTool]:
        """
        获取或创建 MCP 工具
        
        Args:
            name: MCP Server 名称
        
        Returns:
            MCP 工具实例，如果不存在则返回 None
        """
        # 如果已经创建过，直接返回
        if name in self._tools:
            return self._tools[name]
        
        # 获取配置
        config = self.get_config(name)
        if not config:
            logger.warning(f"MCP Server 配置不存在：{name}")
            return None
        
        # 创建工具
        try:
            tool = MCPTool(config)
            self._tools[name] = tool
            logger.debug(f"创建 MCP 工具：{name}")
            return tool
        except Exception as e:
            logger.error(f"创建 MCP 工具失败：{name}, 错误：{e}")
            return None
    
    def get_all_configs(self) -> Dict[str, MCPToolConfig]:
        """
        获取所有 MCP Server 配置
        
        Returns:
            所有配置的字典
        """
        return self._configs.copy()
    
    def get_all_tools(self) -> Dict[str, MCPTool]:
        """
        获取所有已创建的 MCP 工具
        
        Returns:
            所有工具的字典
        """
        return self._tools.copy()
    
    def list_configs(self) -> List[str]:
        """
        列出所有 MCP Server 配置名称
        
        Returns:
            配置名称列表
        """
        return list(self._configs.keys())
    
    def list_tools(self) -> List[str]:
        """
        列出所有已创建的 MCP 工具名称
        
        Returns:
            工具名称列表
        """
        return list(self._tools.keys())
    
    def clear(self):
        """清空所有注册的配置和工具"""
        self._configs.clear()
        self._tools.clear()
        logger.info("清空所有 MCP 注册")


# 全局 MCP 注册表实例
global_mcp_registry = MCPRegistry()
