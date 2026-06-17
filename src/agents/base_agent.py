"""
Base Agent
Agent 基类 - 所有智能体的抽象基类
"""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

from .base_tool import BaseTool, ToolRegistry

from src.monitor.logger import agent_logger as logger


class BaseAgent(ABC):
    """Agent 基类"""
    
    # Agent 名称（子类必须定义）
    name: str = "base_agent"
    
    # Agent 描述（子类必须定义）
    description: str = "Base agent for all agents"
    
    def __init__(self):
        """初始化 Agent"""
        self._initialized = False
        self._tools: Dict[str, BaseTool] = {}
        self._tool_registry = ToolRegistry()
        self._initialize()
        self._initialized = True
    
    def _initialize(self):
        """
        初始化钩子方法
        
        子类可以重写此方法进行额外的初始化操作
        例如：加载模型、初始化配置等
        """
        pass
    
    @abstractmethod
    def execute(self, **kwargs) -> Any:
        """
        执行 Agent 任务
        
        Args:
            **kwargs: 执行参数
        
        Returns:
            执行结果
        """
        pass
    
    def register_tool(self, tool: BaseTool):
        """
        注册工具到 Agent
        
        Args:
            tool: 工具实例
        """
        self._tools[tool.name] = tool
        logger.debug(f"Agent {self.name} 注册工具：{tool.name}")
    
    def register_tools(self, tools: List[BaseTool]):
        """
        批量注册工具
        
        Args:
            tools: 工具列表
        """
        for tool in tools:
            self.register_tool(tool)
        logger.info(f"Agent {self.name} 批量注册 {len(tools)} 个工具")
    
    def get_tool(self, tool_name: str) -> Optional[BaseTool]:
        """
        获取已注册的工具
        
        Args:
            tool_name: 工具名称
        
        Returns:
            工具实例，如果不存在则返回 None
        """
        return self._tools.get(tool_name)
    
    def list_tools(self) -> List[str]:
        """
        列出所有已注册的工具
        
        Returns:
            工具名称列表
        """
        return list(self._tools.keys())
    
    def get_info(self) -> Dict[str, Any]:
        """
        获取 Agent 信息
        
        Returns:
            Agent 信息字典
        """
        return {
            "name": self.name,
            "description": self.description,
            "tools": self.list_tools(),
            "initialized": self._initialized
        }
    
    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(name={self.name}, tools={self.list_tools()})"
