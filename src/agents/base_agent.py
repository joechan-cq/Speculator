"""
Base Agent
Agent 基类 - 所有智能体的抽象基类
"""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional
import logging

from .base_tool import BaseTool, ToolRegistry

logger = logging.getLogger(__name__)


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
        logger.info(f"Agent {self.name} 注册工具：{tool.name}")
    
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
    
    def call_tool(self, tool_name: str, **kwargs) -> Any:
        """
        调用工具
        
        Args:
            tool_name: 工具名称
            **kwargs: 工具参数
        
        Returns:
            工具执行结果
        """
        tool = self.get_tool(tool_name)
        if not tool:
            error_msg = f"工具 {tool_name} 未注册"
            logger.error(error_msg)
            return {"error": error_msg}
        
        try:
            logger.info(f"Agent {self.name} 调用工具 {tool_name}")
            result = tool.execute(**kwargs)
            logger.info(f"工具 {tool_name} 调用成功")
            return result
        except Exception as e:
            error_msg = f"工具 {tool_name} 调用失败：{e}"
            logger.error(error_msg)
            return {"error": error_msg}
    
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


class SimpleAgent(BaseAgent):
    """
    简单 Agent - 用于演示和测试
    
    这个 Agent 可以直接调用已注册的工具，不做额外的处理
    适合用于测试 Tools 的功能
    """
    
    name = "simple_agent"
    description = "一个简单的 Agent，用于演示工具调用"
    
    def execute(self, tool_name: str, action: str, **kwargs) -> Any:
        """
        执行工具调用
        
        Args:
            tool_name: 工具名称
            action: 工具动作
            **kwargs: 其他参数
        
        Returns:
            执行结果
        """
        # 构建参数
        params = {"action": action, **kwargs}
        
        # 调用工具
        result = self.call_tool(tool_name, **params)
        
        return result
    
    def query(self, tool_name: str, **kwargs) -> Any:
        """
        便捷查询方法
        
        Args:
            tool_name: 工具名称
            **kwargs: 查询参数
        
        Returns:
            查询结果
        """
        return self.execute(tool_name=tool_name, **kwargs)
