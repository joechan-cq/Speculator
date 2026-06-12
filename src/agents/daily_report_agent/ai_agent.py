"""
日报 Agent 核心类
基于 ReAct 模式，自动调用工具生成 A 股市场日报
"""

from typing import Any, Dict, Optional, List

from ..base_analyst_agent import BaseAnalystAgent
from ..llm_client import LLMClient
from .prompts import DAILY_REPORT_PROMPT

from src.monitor.logger import agent_logger as logger


class DailyReportAgent(BaseAnalystAgent):
    """
    日报生成 Agent
    
    每天早上自动生成 A 股市场日报，包含：
    - 市场概览
    - 板块热点分析
    - 新闻与情绪分析
    - 重点关注标的分析
    - 大盘走势预判
    - 投资策略建议
    - 今日关注要点
    """
    
    name = "daily_report_agent"
    description = "A 股市场日报生成 Agent"
    system_prompt = DAILY_REPORT_PROMPT
    
    # 日报需要更多工具调用（多维度分析，工具调用次数较多）
    max_iterations_default = 30
    
    def __init__(
        self,
        llm_client: Optional[LLMClient] = None,
        max_iterations: Optional[int] = None,
        enable_cache: bool = True,
        enable_mcp: Optional[bool] = None,
        mcp_servers: Optional[List[str]] = None,
    ):
        """
        初始化日报 Agent
        
        Args:
            llm_client: LLM 客户端
            max_iterations: 最大迭代次数（日报需要更多工具调用，默认 20）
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
        异步运行日报生成任务
        
        Args:
            task: 任务描述（如 "生成今日 A 股市场日报"）
            system_message: 系统提示词
            **kwargs: 其他参数
        
        Returns:
            执行结果
        """
        logger.info("开始生成 A 股市场日报...")
        
        # 可以在这里添加日报特定的预处理逻辑
        # 例如：自动获取当前日期、市场状态等
        
        # 调用父类执行
        result = await super()._run_async(task, system_message, **kwargs)
        
        logger.info("A 股市场日报生成完成")
        return result
