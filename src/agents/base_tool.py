"""
Base Tool
Tool 基类 - 所有工具的抽象基类
"""

from abc import ABC, abstractmethod
from typing import Any, Dict, Optional, List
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
    
    def execute(self, **kwargs) -> Any:
        """
        执行工具（可选实现）
        
        如果使用静态方法模式，可以不实现此方法
        如果使用 action 分发模式，需要实现此方法
        
        Args:
            **kwargs: 执行参数
        
        Returns:
            执行结果
        """
        raise NotImplementedError("子类需要实现 execute 方法或直接使用静态方法")
    
    def validate_params(self, **kwargs) -> bool:
        """
        验证参数
        
        Args:
            **kwargs: 待验证的参数
        
        Returns:
            参数是否有效
        """
        # 默认实现：总是返回 True
        # 子类可以根据需要实现具体的验证逻辑
        return True
    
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
            "initialized": self._initialized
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
