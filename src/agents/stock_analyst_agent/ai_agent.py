"""
真正的 AI 股票分析 Agent
基于 ReAct 模式，让 AI 主动调用工具进行分析
"""

from typing import Any, Dict, Optional
import logging

from ..react_agent import ReActAgent, AgentResult
from ..tools import MarketDataTool
from ..llm_client import LLMClient, get_llm_client
from .prompts import AI_STOCK_ANALYST_PROMPT

logger = logging.getLogger(__name__)


class AIStockAnalystAgent(ReActAgent):
    """
    AI 股票分析 Agent（真正的 Agent）
    
    特点：
    - AI 自主决定调用哪些工具
    - AI 根据工具返回结果决定下一步行动
    - 支持多轮推理和分析
    
    可用工具：
    - market_data_quote: 获取实时行情
    - market_data_info: 获取基本信息
    - market_data_kline: 获取 K 线数据
    """
    
    name = "ai_stock_analyst_agent"
    description = "AI 股票分析 Agent - 基于 ReAct 模式的智能股票分析"
    
    def __init__(
        self,
        llm_client: Optional[LLMClient] = None,
        max_iterations: int = 10,
        enable_cache: bool = True
    ):
        """
        初始化 AI 股票分析 Agent
        
        Args:
            llm_client: LLM 客户端
            max_iterations: 最大迭代次数
            enable_cache: 是否启用缓存
        """
        super().__init__(
            llm_client=llm_client,
            max_iterations=max_iterations,
            enable_cache=enable_cache
        )
    
    def _initialize(self):
        """初始化：注册工具"""
        # 注册 MarketDataTool
        market_tool = MarketDataTool(enable_cache=self.enable_cache)
        self.register_tool_from_base_tool(market_tool)
        
        logger.info(f"AIStockAnalystAgent 初始化完成，已注册工具：{list(self._tools.keys())}")
    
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
        构建系统提示
        
        Returns:
            系统提示词
        """
        return AI_STOCK_ANALYST_PROMPT
    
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
