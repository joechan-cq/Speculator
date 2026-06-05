"""
Agents Module
智能体模块 - 提供各种 AI 智能体功能

版本：0.1.0
"""

__version__ = "0.1.0"

# 导出核心类
from .base_tool import BaseTool, ToolRegistry, global_tool_registry
from .base_agent import BaseAgent
from .tools import (
    MarketDataTool, SmartNewsTool, FinancialDataTool,
    IndustryTool, ValuationTool, AndroidControlTool
)
from .stock_analyst_agent import AIStockAnalystAgent
from .trading_agent import TradingAgent, create_trading_agent

__all__ = [
    # 基类
    "BaseTool",
    "BaseAgent",
    "ToolRegistry",
    "global_tool_registry",

    # Tools
    "MarketDataTool",
    "SmartNewsTool",
    "FinancialDataTool",
    "IndustryTool",
    "ValuationTool",
    "AndroidControlTool",

    # Agents
    "AIStockAnalystAgent",
    "TradingAgent",
    "create_trading_agent",
]
