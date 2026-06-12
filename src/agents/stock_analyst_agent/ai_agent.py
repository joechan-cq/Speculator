"""
真正的 AI 股票分析 Agent
基于 ReAct 模式，让 AI 主动调用工具进行分析
支持 MCP (Model Context Protocol) 扩展
"""

from typing import Any, Optional, List

from ..base_analyst_agent import BaseAnalystAgent
from ..llm_client import LLMClient
from .prompts import AI_STOCK_ANALYST_PROMPT

from src.monitor.logger import agent_logger as logger


class AIStockAnalystAgent(BaseAnalystAgent):
    """
    AI 股票分析 Agent

    基于 ReAct 模式的智能股票分析，支持：
    - 个股深度分析
    - 财务指标分析
    - 估值分析
    - 技术面分析
    - 新闻情绪分析
    - 投资策略建议
    """

    name = "ai_stock_analyst_agent"
    description = "AI 股票分析 Agent - 基于 ReAct 模式的智能股票分析"
    system_prompt = AI_STOCK_ANALYST_PROMPT

    # 股票分析默认迭代次数
    max_iterations_default = 15

    def __init__(
        self,
        llm_client: Optional[LLMClient] = None,
        max_iterations: Optional[int] = None,
        enable_cache: bool = True,
        enable_mcp: Optional[bool] = None,
        mcp_servers: Optional[List[str]] = None,
    ):
        if max_iterations is None:
            max_iterations = self.max_iterations_default

        super().__init__(
            llm_client=llm_client,
            max_iterations=max_iterations,
            enable_cache=enable_cache,
            enable_mcp=enable_mcp,
            mcp_servers=mcp_servers,
        )

    def _build_task(self, symbol: str, days: int = 60) -> str:
        """构建任务描述：指定标的 + 工具调用顺序（框架和格式由 system prompt 定义）"""
        return f"""对股票 {symbol} 进行完整的五维深度分析，使用最近 {days} 天数据。

请依次调用以下工具，全部完成后再生成报告：
1. get_stock_quote    — 实时行情（价格/PE/PB/市值）
2. get_financial_report — 近 4 季度财务数据（营收/净利润/ROE）
3. get_valuation      — PE/PB 历史分位
4. get_kline          — 最近 {days} 日 K 线
5. predict_kline      — Kronos 模型预测未来 30 日走势
6. get_money_flow     — 主力资金净流向（超大单+大单）
7. get_margin_data    — 融资融券数据
8. get_stock_news     — 近期新闻和情绪分析

所有工具调用完成后，按系统提示词中的格式生成完整分析报告。"""

    async def analyze_async(
        self,
        symbol: str,
        days: int = 60
    ) -> Any:
        """
        异步分析股票（推荐在异步环境中调用）

        Args:
            symbol: 股票代码
            days: K 线天数

        Returns:
            AgentResult
        """
        task = self._build_task(symbol, days)
        return await self.run_async(task)

    def analyze(
        self,
        symbol: str,
        days: int = 60
    ) -> Any:
        """分析股票（同步方法，内部使用 _build_task 构建丰富任务描述）"""
        task = self._build_task(symbol, days)
        return self.run(task)

    async def analyze_stream(
        self,
        symbol: str,
        analysis_type: str = "ai",
        days: int = 60
    ):
        """
        流式分析股票（真正的逐步流式输出）

        Yields:
            事件字典（type: start/thinking/tool_call/tool_result/thought/end/error）
        """
        task = self._build_task(symbol, days)
        system_message = self._build_system_message()

        try:
            async for event in self.execute_stream(task, system_prompt=system_message):
                yield event
        except Exception as e:
            logger.error(f"流式分析失败：{e}")
            yield {
                "type": "end",
                "success": False,
                "content": "",
                "errors": [str(e)],
                "message": f"分析失败：{str(e)}"
            }
