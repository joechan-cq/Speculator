"""
Base Tool
Tool 基类 - 所有工具的抽象基类
"""

from abc import ABC
from dataclasses import dataclass, field
from typing import Any, Dict, List, Tuple, Callable, Optional, Union

from src.monitor.logger import agent_logger as logger


@dataclass
class ToolDef:
    """
    工具定义（推荐替代 5-tuple）

    params 中每个值应为 JSON Schema property 对象，例如：
        {"symbol": {"type": "string", "description": "股票代码"}}
        {"days":   {"type": "integer", "description": "天数", "default": 60}}
        {"period": {"type": "string", "enum": ["daily", "weekly"], "description": "周期"}}

    有 "default" 键的参数视为可选，不加入 required 列表。
    """
    name: str
    description: str
    method_name: str
    params: Dict[str, Any] = field(default_factory=dict)
    returns: Dict[str, Any] = field(default_factory=dict)


class BaseTool(ABC):
    """Tool 基类"""

    name: str = "base_tool"
    description: str = "Base tool for all tools"
    parameters: Dict[str, Any] = {}

    # 工具声明：推荐使用 ToolDef，兼容旧格式 5-tuple
    tools: List[Union[ToolDef, Tuple]] = []

    def __init__(self):
        self._initialized = False
        self._initialize()
        self._initialized = True

    def _initialize(self):
        """初始化钩子，子类可重写"""
        pass

    def get_tool_methods(self) -> Dict[str, Callable]:
        """
        自动从 tools 列表生成方法映射，子类无需手动重写。
        兼容 ToolDef 和旧格式 5-tuple。
        """
        result = {}
        for entry in self.tools:
            method_name = entry.method_name if isinstance(entry, ToolDef) else entry[2]
            method = getattr(self, method_name, None)
            if method is not None:
                result[method_name] = method
            else:
                logger.warning(f"{self.__class__.__name__}: 工具方法 '{method_name}' 未找到")
        return result

    def to_openai_tools(self) -> List[Dict[str, Any]]:
        """返回 OpenAI function calling 格式的工具定义列表。

        params 中有 "default" 键的参数视为可选，不加入 required 列表。
        """
        result = []
        for entry in self.tools:
            if isinstance(entry, ToolDef):
                description = entry.description
                method_name = entry.method_name
                params = entry.params
            else:
                _, description, method_name, params, *_ = entry

            properties: Dict[str, Any] = {}
            required: List[str] = []
            for k, v in params.items():
                if isinstance(v, dict):
                    properties[k] = v
                    if "default" not in v:
                        required.append(k)
                else:
                    # 兼容旧格式：纯字符串描述，视为必填 string
                    properties[k] = {"type": "string", "description": str(v)}
                    required.append(k)

            result.append({
                "type": "function",
                "function": {
                    "name": f"{self.name}__{method_name}",
                    "description": description,
                    "parameters": {
                        "type": "object",
                        "properties": properties,
                        "required": required,
                    },
                },
            })
        return result

    def get_info(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "parameters": self.parameters,
            "initialized": self._initialized,
            "tools": self.tools,
        }

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(name={self.name})"


class ToolRegistry:
    """Tool 注册表（全局单例）"""

    _instance = None
    _tools: Dict[str, BaseTool] = {}

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def register(self, tool: BaseTool):
        self._tools[tool.name] = tool
        logger.debug(f"注册工具：{tool.name}")

    def unregister(self, tool_name: str):
        if tool_name in self._tools:
            del self._tools[tool_name]

    def get(self, tool_name: str) -> Optional[BaseTool]:
        return self._tools.get(tool_name)

    def get_all(self) -> Dict[str, BaseTool]:
        return self._tools.copy()

    def list_tools(self) -> List[str]:
        return list(self._tools.keys())

    def clear(self):
        self._tools.clear()


global_tool_registry = ToolRegistry()
