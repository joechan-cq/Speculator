"""
Base Tool
Tool 基类 - 所有工具的抽象基类
"""

from abc import ABC
from typing import Any, Dict, List, Tuple, Callable, Optional
import logging

logger = logging.getLogger(__name__)


class BaseTool(ABC):
    """Tool 基类"""
    
    # 工具名称（子类必须定义）
    name: str = "base_tool"
    
    # 工具描述（子类必须定义）
    description: str = "Base tool for all tools"
    
    # 工具参数定义（用于 LLM 理解如何调用）
    parameters: Dict[str, Any] = {}
    
    # 工具方法列表：[(工具名, 功能描述, 实现方法名, 参数说明, 返回说明), ...]
    # 例如：[
    #     (
    #         "quote",                              # 工具名
    #         "获取股票实时行情",                    # 功能描述
    #         "get_quote",                          # 实现方法名
    #         {"symbol": "股票代码"},                # 参数说明
    #         {"current_price": "当前价格", ...}     # 返回说明
    #     )
    # ]
    tools: List[Tuple[str, str, str, Dict[str, str], Dict[str, str]]] = []
    
    def __init__(self):
        """初始化工具"""
        self._initialized = False
        self._initialize()
        self._initialized = True
    
    def _initialize(self):
        """
        初始化钩子方法
        
        子类可以重写此方法进行额外的初始化操作
        例如：创建服务实例、加载配置等
        """
        pass
    
    def get_tool_methods(self) -> Dict[str, Callable]:
        """
        获取工具方法字典
        
        Returns:
            {方法名: 方法对象} 的字典
        """
        return {}
    
    def get_info(self) -> Dict[str, Any]:
        """
        获取工具信息
        
        Returns:
            工具信息字典
        """
        return {
            "name": self.name,
            "description": self.description,
            "parameters": self.parameters,
            "initialized": self._initialized,
            "tools": self.tools
        }
    
    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(name={self.name})"


class ToolRegistry:
    """
    Tool 注册表
    
    用于管理和注册所有可用的 Tools
    """
    
    _instance = None
    _tools: Dict[str, BaseTool] = {}
    
    def __new__(cls):
        """单例模式"""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def register(self, tool: BaseTool):
        """
        注册工具
        
        Args:
            tool: 工具实例
        """
        self._tools[tool.name] = tool
        logger.info(f"注册工具：{tool.name}")
    
    def unregister(self, tool_name: str):
        """
        注销工具
        
        Args:
            tool_name: 工具名称
        """
        if tool_name in self._tools:
            del self._tools[tool_name]
            logger.info(f"注销工具：{tool_name}")
    
    def get(self, tool_name: str) -> Optional[BaseTool]:
        """
        获取工具
        
        Args:
            tool_name: 工具名称
        
        Returns:
            工具实例，如果不存在则返回 None
        """
        return self._tools.get(tool_name)
    
    def get_all(self) -> Dict[str, BaseTool]:
        """
        获取所有工具
        
        Returns:
            所有工具的字典
        """
        return self._tools.copy()
    
    def list_tools(self) -> List[str]:
        """
        列出所有工具名称
        
        Returns:
            工具名称列表
        """
        return list(self._tools.keys())
    
    def clear(self):
        """清空所有注册的工具"""
        self._tools.clear()
        logger.info("清空所有工具注册")


# 全局工具注册表实例
global_tool_registry = ToolRegistry()
