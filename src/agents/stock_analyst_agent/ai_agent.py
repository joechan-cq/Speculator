"""
真正的 AI 股票分析 Agent
基于 ReAct 模式，让 AI 主动调用工具进行分析
支持 MCP (Model Context Protocol) 扩展
"""

from typing import Any, Dict, Optional, List
import logging

from ..react_agent import ReActAgent, AgentResult
from ..tools import (
    MarketDataTool,
    FinancialDataTool,
    IndustryTool,
    ValuationTool,
    NewsTool,
    KlinePredictorTool
)
from ..mcp import MCPToolConfig, global_mcp_registry
from ..llm_client import LLMClient, get_llm_client
from .prompts import AI_STOCK_ANALYST_PROMPT

logger = logging.getLogger(__name__)


class AIStockAnalystAgent(ReActAgent):
  
    name = "ai_stock_analyst_agent"
    description = "AI 股票分析 Agent - 基于 ReAct 模式的智能股票分析"
    
    def __init__(
        self,
        llm_client: Optional[LLMClient] = None,
        max_iterations: int = 10,
        enable_cache: bool = True,
        enable_mcp: bool = True,
        mcp_servers: Optional[list] = None
    ):
        """
        初始化 AI 股票分析 Agent
        
        Args:
            llm_client: LLM 客户端
            max_iterations: 最大迭代次数
            enable_cache: 是否启用缓存
            enable_mcp: 是否启用 MCP 工具
            mcp_servers: MCP Server 配置列表
                - 如果为 None 或空列表，不启用任何 MCP Server
                - 如果有配置，使用自定义配置
                - 可以从 mcp_config 导入：from src.agents.mcp import mcp_config
        """
        self.enable_mcp = enable_mcp
        # 只有当用户明确提供配置时才使用
        self.mcp_servers_config = mcp_servers if mcp_servers else []
        super().__init__(
            llm_client=llm_client,
            max_iterations=max_iterations,
            enable_cache=enable_cache
        )
    
    def _initialize(self):
        """初始化：注册工具"""
        # 注册传统 Tools
        self._register_traditional_tools()
        
        # 注册 MCP 工具（如果启用）
        if self.enable_mcp:
            self._register_mcp_tools()
        
        logger.info(f"AIStockAnalystAgent 初始化完成，已注册工具：{list(self._tools.keys())}")
    
    def _register_traditional_tools(self):
        """注册传统 Tools"""
        # 注册 MarketDataTool
        market_tool = MarketDataTool(enable_cache=self.enable_cache)
        self.register_tool_from_base_tool(market_tool)
        
        # 注册 FinancialDataTool
        financial_tool = FinancialDataTool()
        self.register_tool_from_base_tool(financial_tool)
        
        # 注册 IndustryTool
        industry_tool = IndustryTool()
        self.register_tool_from_base_tool(industry_tool)
        
        # 注册 ValuationTool
        valuation_tool = ValuationTool()
        self.register_tool_from_base_tool(valuation_tool)
        
        # 注册 NewsTool
        news_tool = NewsTool()
        self.register_tool_from_base_tool(news_tool)
        
        # 注册 KlinePredictorTool
        kline_predictor_tool = KlinePredictorTool()
        self.register_tool_from_base_tool(kline_predictor_tool)
        
        logger.info("✅ 已注册传统 Tools")
    
    def _register_mcp_tools(self):
        """注册 MCP 工具"""
        try:
            # 如果用户没有配置 MCP Server，直接返回
            if not self.mcp_servers_config:
                logger.info("ℹ️  未配置 MCP Server，跳过 MCP 工具注册")
                return
            
            # 注册所有配置的 MCP Server
            for server_config in self.mcp_servers_config:
                if isinstance(server_config, dict):
                    config = MCPToolConfig(**server_config)
                else:
                    config = server_config
                
                global_mcp_registry.register(config)
            
            # 获取并注册 MCP 工具
            for config in self.mcp_servers_config:
                if isinstance(config, MCPToolConfig):
                    mcp_tool = global_mcp_registry.get_tool(config.name)
                else:
                    mcp_tool = global_mcp_registry.get_tool(config["name"])
                
                if mcp_tool and mcp_tool._connected:
                    # 注册 MCP 工具的所有方法
                    self._register_mcp_tool_methods(mcp_tool)
                    logger.info(f"✅ 已注册 MCP Server: {mcp_tool.config.name}")
                else:
                    logger.warning(f"⚠️  MCP Server 连接失败：{config.get('name', 'unknown') if isinstance(config, dict) else config.name}")
                
        except Exception as e:
            logger.error(f"❌ 注册 MCP 工具失败：{e}")
            logger.warning("⚠️  将继续使用传统 Tools")
    
    def _register_mcp_tool_methods(self, mcp_tool):
        """
        将 MCP 工具的方法注册到 Agent
        
        Args:
            mcp_tool: MCPTool 实例
        """
        # 获取工具方法字典
        tool_methods = mcp_tool.get_tool_methods()
        
        # 遍历 tools 列表，注册每个方法
        for tool_name, tool_desc, method_name, param_desc, return_desc in mcp_tool.tools:
            # 获取方法对象
            method = tool_methods.get(method_name)
            if not method:
                logger.warning(f"MCP 工具方法不存在：{method_name}")
                continue
            
            # 构建完整的工具名称
            full_tool_name = f"{mcp_tool.config.name}_{tool_name}"
            
            # 构建工具描述
            full_description = f"{tool_desc}\n\n参数说明:\n"
            for param, desc in param_desc.items():
                full_description += f"  - {param}: {desc}\n"
            
            # 构建参数 schema
            parameters = {
                "type": "object",
                "properties": {},
                "required": []
            }
            
            for param in param_desc.keys():
                parameters["properties"][param] = {
                    "type": "string",
                    "description": param_desc[param]
                }
                # 如果参数名包含"query"或"name"，设为必填
                if "query" in param.lower() or "name" in param.lower():
                    parameters["required"].append(param)
            
            # 注册工具
            self.register_tool(
                name=full_tool_name,
                description=full_description,
                parameters=parameters,
                func=method
            )
            
            logger.info(f"  ✅ MCP 工具：{full_tool_name}")
    
    def analyze(
        self,
        symbol: str,
        analysis_type: str = "ai",
        days: int = 60,
        user_question: Optional[str] = None
    ) -> AgentResult:
        """
        分析股票
        
        Args:
            symbol: 股票代码
            analysis_type: 分析类型（basic/kline/full/ai）
            days: K 线天数
            user_question: 用户自定义问题（可选）
        
        Returns:
            AgentResult: 分析结果
        """
        # 构建用户输入
        if user_question:
            user_input = user_question
        else:
            user_input = self._build_user_input(symbol, analysis_type, days)
        
        # 构建系统提示
        system_prompt = self._build_system_prompt()
        
        # 构建上下文
        context = {
            "symbol": symbol,
            "analysis_type": analysis_type,
            "days": days
        }
        
        logger.info(f"开始 AI 分析股票 {symbol}，问题：{user_input[:100]}...")
        
        # 执行 Agent（同步方式）
        result = self.execute_sync(
            user_input=user_input,
            system_prompt=system_prompt,
            context=context
        )
        
        logger.info(f"AI 分析完成，成功：{result.success}, 工具调用数：{len(result.tool_calls)}")
        
        return result
    
    async def analyze_stream(
        self,
        symbol: str,
        analysis_type: str = "ai",
        days: int = 60,
        user_question: Optional[str] = None
    ):
        """
        流式分析股票（异步生成器）
        
        Args:
            symbol: 股票代码
            analysis_type: 分析类型（basic/kline/full/ai）
            days: K 线天数
            user_question: 用户自定义问题（可选）
        
        Yields:
            事件字典
        """
        # 构建用户输入
        if user_question:
            user_input = user_question
        else:
            user_input = self._build_user_input(symbol, analysis_type, days)
        
        # 构建系统提示
        system_prompt = self._build_system_prompt()
        
        # 构建上下文
        context = {
            "symbol": symbol,
            "analysis_type": analysis_type,
            "days": days
        }
        
        logger.info(f"开始 AI 流式分析股票 {symbol}，问题：{user_input[:100]}...")
        
        # 流式执行 Agent
        async for event in self.execute_stream(
            user_input=user_input,
            system_prompt=system_prompt,
            context=context
        ):
            yield event
    
    def _build_user_input(
        self,
        symbol: str,
        analysis_type: str,
        days: int
    ) -> str:
        """
        构建用户输入
        
        Args:
            symbol: 股票代码
            analysis_type: 分析类型
            days: K 线天数
        
        Returns:
            用户输入文本
        """
        type_map = {
            "basic": "基础分析（行情和基本信息）",
            "kline": "K 线技术分析",
            "full": "完整分析（包括基础信息和 K 线）",
            "ai": "AI 智能分析"
        }
        
        analysis_desc = type_map.get(analysis_type, "分析")
        
        return f"""
请对股票 {symbol} 进行{analysis_desc}。

要求：
1. 使用可用的工具获取必要的信息
2. 基于获取的数据进行分析
3. 给出清晰的分析报告
4. 如果是 K 线分析，请使用最近{days}天的数据

请开始分析。
"""
    
    def _build_system_prompt(self) -> str:
        """
        构建系统提示（动态生成工具信息）
        
        Returns:
            系统提示词
        """
        # 动态生成工具信息
        tools_desc = self._build_tools_description()
        
        return f"""你是一位经验丰富的股票分析师，拥有 10 年以上的 A 股市场研究经验。

你的任务是：
1. 基于提供的数据进行客观、专业的分析
2. 给出清晰的投资建议
3. 提示潜在风险

{tools_desc}

分析原则：
- 数据驱动：基于事实和数据，不主观臆测
- 全面分析：从多个维度评估股票
- 风险提示：明确指出可能的风险因素
- 建议具体：给出可操作的投资建议

注意：
- 不要提供虚假或夸大的信息
- 不要承诺收益
- 提醒用户投资有风险
- 优先使用工具获取数据，而不是依赖已有知识
"""
    
    def _build_tools_description(self) -> str:
        """
        动态构建工具描述（基于实际注册的工具及其元数据）
        
        Returns:
            工具描述文本
        """
        if not self._tools:
            return "## 可用工具\n\n当前没有可用的工具。"
        
        tools_info = "## 可用工具\n\n你可以使用以下工具来获取股票数据（工具会自动调用，无需手动计算）：\n\n"
        
        for tool_name, tool_def in self._tools.items():
            tools_info += f"### {tool_name}\n"
            tools_info += f"**描述**: {tool_def.description}\n\n"
            
            # 从工具的 tools 元组中获取方法信息
            if hasattr(tool_def, 'tools') and tool_def.tools:
                tools_info += "**可用方法**:\n"
                for tool_method in tool_def.tools:
                    method_name, method_desc, impl_name, params, returns = tool_method
                    tools_info += f"- **{method_name}**: {method_desc}\n"
                    if params:
                        params_str = ", ".join([f"{k}: {v}" for k, v in params.items()])
                        tools_info += f"  - 参数: {params_str}\n"
                    if returns:
                        returns_str = ", ".join([f"{k}: {v}" for k, v in returns.items()])
                        tools_info += f"  - 返回: {returns_str}\n"
                tools_info += "\n"
            else:
                tools_info += "\n"
        
        tools_info += """工具使用方法：
- 当你需要数据时，直接调用相应工具
- 系统会自动执行工具调用并返回结果
- 基于工具返回的数据进行分析
- 如果数据不足，可以继续调用其他工具
"""
        
        return tools_info
    
    def quick_query(self, symbol: str) -> AgentResult:
        """
        快速查询股票
        
        Args:
            symbol: 股票代码
        
        Returns:
            AgentResult: 查询结果
        """
        return self.analyze(
            symbol=symbol,
            analysis_type="basic",
            user_question=f"请快速查询股票 {symbol} 的当前行情和基本信息"
        )
    
    def get_summary(self, symbol: str) -> AgentResult:
        """
        获取股票摘要
        
        Args:
            symbol: 股票代码
        
        Returns:
            AgentResult: 摘要结果
        """
        return self.analyze(
            symbol=symbol,
            analysis_type="full",
            user_question=f"请提供股票 {symbol} 的综合分析摘要"
        )


# 导出
__all__ = ["AIStockAnalystAgent"]
