"""
真正的 AI 股票分析 Agent
基于 ReAct 模式，让 AI 主动调用工具进行分析
支持 MCP (Model Context Protocol) 扩展
"""

from typing import Any, Optional, List
import logging

from ..base_analyst_agent import BaseAnalystAgent
from ..llm_client import LLMClient
from .prompts import AI_STOCK_ANALYST_PROMPT

logger = logging.getLogger(__name__)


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
    max_iterations_default = 10
    
    def __init__(
        self,
        llm_client: Optional[LLMClient] = None,
        max_iterations: Optional[int] = None,
        enable_cache: bool = True,
        enable_mcp: Optional[bool] = None,
        mcp_servers: Optional[List[str]] = None,
    ):
        """
        初始化 AI 股票分析 Agent
        
        Args:
            llm_client: LLM 客户端
            max_iterations: 最大迭代次数（默认 10）
            enable_cache: 是否启用缓存
            enable_mcp: 是否启用 MCP 工具
            mcp_servers: MCP Server 配置列表
        """
        # 如果没有指定 max_iterations，使用默认值
        if max_iterations is None:
            max_iterations = self.max_iterations_default
        
        super().__init__(
            llm_client=llm_client,
            max_iterations=max_iterations,
            enable_cache=enable_cache,
            enable_mcp=enable_mcp,
            mcp_servers=mcp_servers,
        )
    
    async def _run_async(self, task: str, system_message: str, **kwargs) -> Any:
        """
        异步运行股票分析任务
        
        Args:
            task: 任务描述（如 "分析贵州茅台 600519"）
            system_message: 系统提示词
            **kwargs: 其他参数
        
        Returns:
            执行结果
        """
        logger.info(f"开始股票分析任务：{task[:100]}...")
        
        # 可以在这里添加股票分析特定的预处理逻辑
        # 例如：提取股票代码、验证股票是否存在等
        
        # 调用父类执行
        result = await super()._run_async(task, system_message, **kwargs)
        
        logger.info("股票分析任务完成")
        return result
    
    def analyze(
        self,
        symbol: str,
        analysis_type: str = "ai",
        days: int = 60
    ) -> Any:
        """
        分析股票（同步方法）
        
        Args:
            symbol: 股票代码
            analysis_type: 分析类型 (basic/kline/full/ai)
            days: K 线天数
        
        Returns:
            AgentResult: 分析结果
        """
        # 构建任务描述
        task = f"分析股票 {symbol}，分析类型：{analysis_type}，使用最近 {days} 天的数据"
        
        # 使用父类的 run 方法执行
        return self.run(task)
