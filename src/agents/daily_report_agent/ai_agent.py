"""
日报 Agent 核心类
基于 ReAct 模式，自动调用工具生成 A 股市场日报
"""

from typing import Any, Dict, Optional, List
import logging

from ..react_agent import ReActAgent, AgentResult
from ..tools import (
    MarketDataTool,
    IndustryTool,
    NewsTool,
    KlinePredictorTool
)
from ..llm_client import LLMClient, get_llm_client
from .prompts import DAILY_REPORT_PROMPT

logger = logging.getLogger(__name__)


class DailyReportAgent(ReActAgent):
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
    
    def __init__(
        self,
        llm_client: Optional[LLMClient] = None,
        max_iterations: int = 20,
        enable_cache: bool = True
    ):
        """
        初始化日报 Agent
        
        Args:
            llm_client: LLM 客户端
            max_iterations: 最大迭代次数（日报需要更多工具调用）
            enable_cache: 是否启用缓存
        """
        super().__init__(
            llm_client=llm_client,
            max_iterations=max_iterations,
            enable_cache=enable_cache
        )
    
    def _initialize(self):
        """初始化：注册工具"""
        self._register_tools()
        logger.info(f"DailyReportAgent 初始化完成，已注册工具：{list(self._tools.keys())}")
    
    def _register_tools(self):
        """注册所需工具"""
        # 注册 MarketDataTool - 获取大盘指数、个股行情
        market_tool = MarketDataTool(enable_cache=self.enable_cache)
        self.register_tool_from_base_tool(market_tool)
        
        # 注册 IndustryTool - 获取板块数据
        industry_tool = IndustryTool()
        self.register_tool_from_base_tool(industry_tool)
        
        # 注册 NewsTool - 获取新闻和情绪分析
        news_tool = NewsTool()
        self.register_tool_from_base_tool(news_tool)
        
        # 注册 KlinePredictorTool - K 线预测
        kline_predictor_tool = KlinePredictorTool()
        self.register_tool_from_base_tool(kline_predictor_tool)
        
        logger.info("✅ 已注册日报所需工具")
    
    def generate_report(
        self,
        report_date: Optional[str] = None,
        sectors: Optional[List[str]] = None,
        stocks: Optional[List[str]] = None,
        kline_period: str = "daily",
        kline_pred_len: int = 7
    ) -> AgentResult:
        """
        生成日报
        
        Args:
            report_date: 报告日期（YYYY-MM-DD），默认为今天
            sectors: 关注的板块列表
            stocks: 关注的股票列表
            kline_period: K 线周期（daily/weekly/monthly）
            kline_pred_len: K 线预测长度
            
        Returns:
            AgentResult: 生成的日报内容
        """
        from datetime import datetime
        
        # 默认日期为今天
        if not report_date:
            report_date = datetime.now().strftime("%Y-%m-%d")
        
        # 默认板块和股票
        if not sectors:
            sectors = ["沪深 A 股", "创业板"]
        if not stocks:
            stocks = []
        
        # 构建用户输入
        user_input = self._build_user_input(
            report_date=report_date,
            sectors=sectors,
            stocks=stocks,
            kline_period=kline_period,
            kline_pred_len=kline_pred_len
        )
        
        # 构建系统提示
        system_prompt = self._build_system_prompt()
        
        # 构建上下文
        context = {
            "report_date": report_date,
            "sectors": sectors,
            "stocks": stocks,
            "kline_period": kline_period,
            "kline_pred_len": kline_pred_len
        }
        
        logger.info(f"开始生成 {report_date} 的日报，关注板块：{sectors}，关注股票：{stocks}")
        
        # 执行 Agent（同步方式）
        result = self.execute_sync(
            user_input=user_input,
            system_prompt=system_prompt,
            context=context
        )
        
        logger.info(f"日报生成完成，成功：{result.success}, 工具调用数：{len(result.tool_calls)}")
        
        return result
    
    async def generate_report_stream(
        self,
        report_date: Optional[str] = None,
        sectors: Optional[List[str]] = None,
        stocks: Optional[List[str]] = None,
        kline_period: str = "daily",
        kline_pred_len: int = 7
    ):
        """
        流式生成日报（异步生成器）
        
        Args:
            report_date: 报告日期
            sectors: 关注的板块列表
            stocks: 关注的股票列表
            kline_period: K 线周期
            kline_pred_len: K 线预测长度
            
        Yields:
            事件字典
        """
        from datetime import datetime
        
        # 默认日期为今天
        if not report_date:
            report_date = datetime.now().strftime("%Y-%m-%d")
        
        # 默认板块和股票
        if not sectors:
            sectors = ["沪深 A 股", "创业板"]
        if not stocks:
            stocks = []
        
        # 构建用户输入
        user_input = self._build_user_input(
            report_date=report_date,
            sectors=sectors,
            stocks=stocks,
            kline_period=kline_period,
            kline_pred_len=kline_pred_len
        )
        
        # 构建系统提示
        system_prompt = self._build_system_prompt()
        
        # 构建上下文
        context = {
            "report_date": report_date,
            "sectors": sectors,
            "stocks": stocks,
            "kline_period": kline_period,
            "kline_pred_len": kline_pred_len
        }
        
        logger.info(f"开始流式生成 {report_date} 的日报")
        
        # 流式执行 Agent
        async for event in self.execute_stream(
            user_input=user_input,
            system_prompt=system_prompt,
            context=context
        ):
            yield event
    
    def _build_user_input(
        self,
        report_date: str,
        sectors: List[str],
        stocks: List[str],
        kline_period: str,
        kline_pred_len: int
    ) -> str:
        """
        构建用户输入
        
        Args:
            report_date: 报告日期
            sectors: 关注板块
            stocks: 关注股票
            kline_period: K 线周期
            kline_pred_len: K 线预测长度
            
        Returns:
            用户输入文本
        """
        sectors_str = "、".join(sectors) if sectors else "主要板块"
        stocks_str = "、".join(stocks) if stocks else "无特定股票"
        
        return f"""
请生成 {report_date} 的 A 股市场日报。

要求：
1. 关注板块：{sectors_str}
2. 重点关注股票：{stocks_str}
3. K 线预测参数：周期={kline_period}，预测长度={kline_pred_len}
4. 按照日报模板生成完整的分析报告
5. 对所有部分都要进行深度分析，不能仅仅是数据罗列

请开始生成日报。
"""
    
    def _build_system_prompt(self) -> str:
        """
        构建系统提示
        
        Returns:
            系统提示词
        """
        # 动态生成工具信息
        tools_desc = self._build_tools_description()
        
        return f"""你是一位资深的 A 股市场分析师，拥有 15 年以上的市场研究经验。

你的任务是：
每天早上 8 点自动生成 A 股市场日报，为投资者提供全面的市场分析和投资建议。

日报内容要求：
1. **数据准确**：所有数据必须来自工具调用，不得编造
2. **分析深入**：不仅罗列数据，更要分析背后的逻辑
3. **观点明确**：给出明确的投资建议和风险提示
4. **结构清晰**：按照标准模板组织内容

{tools_desc}

分析原则：
- 数据驱动：基于事实和数据，不主观臆测
- 全面分析：从技术面、资金面、消息面多维度分析
- 风险提示：明确指出可能的风险因素
- 建议具体：给出可操作的投资建议
- 客观中立：不偏不倚，客观分析市场

注意：
- 不要提供虚假或夸大的信息
- 不要承诺收益
- 提醒用户投资有风险
- 优先使用工具获取数据，而不是依赖已有知识
- 日报末尾必须添加免责声明
"""
    
    def _build_tools_description(self) -> str:
        """
        动态构建工具描述
        
        Returns:
            工具描述文本
        """
        if not self._tools:
            return "## 可用工具\n\n当前没有可用的工具。"
        
        tools_info = "## 可用工具\n\n你可以使用以下工具来获取市场数据（工具会自动调用，无需手动计算）：\n\n"
        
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
                        tools_info += f"  - 参数：{params_str}\n"
                    if returns:
                        returns_str = ", ".join([f"{k}: {v}" for k, v in returns.items()])
                        tools_info += f"  - 返回：{returns_str}\n"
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


# 导出
__all__ = ["DailyReportAgent"]
