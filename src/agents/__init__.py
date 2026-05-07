"""
Agents Module
智能体模块 - 提供各种 AI 智能体功能

模块结构:
├── base_agent.py          # Agent 基类
├── base_tool.py           # Tool 基类
├── tools/                 # 共享 Tools 目录
│   ├── market_data_tool.py      # 行情数据工具 ✅ 已实现
│   ├── financial_data_tool.py   # 财务数据工具
│   ├── news_tool.py             # 新闻查询工具
│   ├── industry_tool.py         # 行业分析工具
│   ├── valuation_tool.py        # 估值分析工具
│   └── android_control_tool.py  # Android 设备控制工具
└── stock_analyst_agent/     # 股票分析 Agent ✅ 已实现
    ├── ai_agent.py          # AI 股票分析 Agent
    ├── prompts.py
    └── models.py

版本：0.1.0
"""

__version__ = "0.1.0"

# 导出核心类
from .base_tool import BaseTool, ToolRegistry, global_tool_registry
from .base_agent import BaseAgent
from .tools import (
    MarketDataTool, NewsTool, NewsAPITool, FinancialDataTool, 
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
    "NewsTool",
    "NewsAPITool",
    "FinancialDataTool",
    "IndustryTool",
    "ValuationTool",
    "AndroidControlTool",
    
    # Agents
    "AIStockAnalystAgent",
    "TradingAgent",
    "create_trading_agent",
]
