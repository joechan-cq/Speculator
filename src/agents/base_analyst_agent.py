"""
通用 AI Agent 基类
支持共享工具、MCP，子类只需设置不同的提示词

适用于：日报 Agent、股票分析 Agent、行业分析 Agent 等
"""

from typing import Any, Optional, List
import logging

from .react_agent import ReActAgent, AgentResult
from .base_tool import BaseTool
from .tools import (
    MarketDataTool,
    FinancialDataTool,
    IndustryTool,
    ValuationTool,
    NewsTool,
    NewsAPITool,
    CommonTool,
    KlinePredictorTool,
)
from .mcp.tool_loader import global_tool_loader
from .llm_client import LLMClient
from .skills import A_SHARE_KNOWLEDGE

logger = logging.getLogger(__name__)


class BaseAnalystAgent(ReActAgent):
    """
    通用分析 Agent 基类
    
    提供以下共享能力：
    - 统一的工具注册逻辑
    - 统一的 MCP 管理
    - 统一的执行流程
    - 子类只需提供不同的提示词
    """
    
    # 子类需要覆盖的属性
    name = "base_analyst_agent"
    description = "通用分析 Agent"
    system_prompt = ""  # 子类必须设置系统提示词
    
    # 工具配置（子类可以自定义）
    enable_traditional_tools = True
    enable_mcp = True
    mcp_servers_config: Optional[List[str]] = None

    # 是否将 A 股知识手册注入 system prompt（子类可覆盖为 False 关闭）
    enable_financial_skill = True
    
    def __init__(
        self,
        llm_client: Optional[LLMClient] = None,
        max_iterations: int = 15,
        enable_cache: bool = True,
        enable_mcp: Optional[bool] = None,
        mcp_servers: Optional[List[str]] = None,
        custom_tools: Optional[List[Any]] = None,
    ):
        """
        初始化通用分析 Agent
        
        Args:
            llm_client: LLM 客户端
            max_iterations: 最大迭代次数
            enable_cache: 是否启用缓存
            enable_mcp: 是否启用 MCP 工具（可选，覆盖类属性）
            mcp_servers: MCP Server 配置列表（可选，覆盖类属性）
            custom_tools: 自定义工具列表（可选）
        """
        # 处理可选参数
        if enable_mcp is not None:
            self.enable_mcp = enable_mcp
        
        if mcp_servers is not None:
            self.mcp_servers_config = mcp_servers
        
        self.custom_tools = custom_tools or []
        
        super().__init__(
            llm_client=llm_client,
            max_iterations=max_iterations,
            enable_cache=enable_cache,
        )
    
    def _initialize(self):
        """初始化：注册工具"""
        # 注册传统工具
        if self.enable_traditional_tools:
            self._register_traditional_tools()
        
        # 注册 MCP 工具
        if self.enable_mcp:
            self._register_mcp_tools()
        
        # 注册自定义工具
        if self.custom_tools:
            self._register_custom_tools()
        
        logger.info(f"{self.name} 初始化完成，已注册工具：{list(self._tools.keys())}")
    
    def _register_traditional_tools(self):
        """注册传统工具（所有分析 Agent 共享的工具集）"""
        tools_registered = []
        
        # MarketDataTool - 获取行情数据
        try:
            market_tool = MarketDataTool(enable_cache=self.enable_cache)
            self.register_tool_from_base_tool(market_tool)
            tools_registered.append("MarketDataTool")
        except Exception as e:
            logger.warning(f"注册 MarketDataTool 失败：{e}")
        
        # FinancialDataTool - 获取财务数据
        try:
            financial_tool = FinancialDataTool()
            self.register_tool_from_base_tool(financial_tool)
            tools_registered.append("FinancialDataTool")
        except Exception as e:
            logger.warning(f"注册 FinancialDataTool 失败：{e}")
        
        # IndustryTool - 获取行业数据
        try:
            industry_tool = IndustryTool()
            self.register_tool_from_base_tool(industry_tool)
            tools_registered.append("IndustryTool")
        except Exception as e:
            logger.warning(f"注册 IndustryTool 失败：{e}")
        
        # ValuationTool - 估值分析
        try:
            valuation_tool = ValuationTool()
            self.register_tool_from_base_tool(valuation_tool)
            tools_registered.append("ValuationTool")
        except Exception as e:
            logger.warning(f"注册 ValuationTool 失败：{e}")
        
        # NewsTool - 获取新闻和情绪分析
        try:
            news_tool = NewsTool()
            self.register_tool_from_base_tool(news_tool)
            tools_registered.append("NewsTool")
        except Exception as e:
            logger.warning(f"注册 NewsTool 失败：{e}")
        
        # NewsAPITool - 获取新闻 API 数据
        try:
            news_api_tool = NewsAPITool()
            self.register_tool_from_base_tool(news_api_tool)
            tools_registered.append("NewsAPITool")
        except Exception as e:
            logger.warning(f"注册 NewsAPITool 失败：{e}")
        
        # CommonTool - 通用工具（计算器、日期等）
        try:
            common_tool = CommonTool()
            self.register_tool_from_base_tool(common_tool)
            tools_registered.append("CommonTool")
        except Exception as e:
            logger.warning(f"注册 CommonTool 失败：{e}")
        
        # KlinePredictorTool - K 线预测
        try:
            kline_predictor_tool = KlinePredictorTool()
            self.register_tool_from_base_tool(kline_predictor_tool)
            tools_registered.append("KlinePredictorTool")
        except Exception as e:
            logger.warning(f"注册 KlinePredictorTool 失败：{e}")
        
        logger.info(f"✅ 已注册传统工具：{', '.join(tools_registered)}")
    
    def _register_mcp_tools(self):
        """从全局加载器注册 MCP 工具（由 startup 预先填充）"""
        try:
            tool_infos = global_tool_loader.get_all_tools()
            if tool_infos:
                for tool_info in tool_infos:
                    self.register_mcp_tool(
                        name=tool_info.name,
                        description=tool_info.description,
                        input_schema=tool_info.input_schema,
                        func=tool_info.call_method,
                    )
                logger.info(f"✅ 已注册 MCP 工具：{[t.name for t in tool_infos]}")
            else:
                logger.info("ℹ️ 没有可用的 MCP 工具（startup 尚未连接或无配置）")
        except Exception as e:
            logger.warning(f"注册 MCP 工具失败：{e}")
    
    def _register_custom_tools(self):
        """注册自定义工具"""
        try:
            for tool in self.custom_tools:
                if isinstance(tool, BaseTool):
                    self.register_tool_from_base_tool(tool)
                elif hasattr(tool, "name") and hasattr(tool, "execute"):
                    # 简单的工具对象
                    self.register_tool_from_base_tool(tool)
            
            logger.info(f"✅ 已注册自定义工具：{len(self.custom_tools)} 个")
        except Exception as e:
            logger.warning(f"注册自定义工具失败：{e}")
    
    def _build_system_message(self) -> str:
        """构建最终的 system message（基础 prompt + 可选金融技能）"""
        msg = self.system_prompt.strip()
        if self.enable_financial_skill:
            msg = f"{msg}\n\n{A_SHARE_KNOWLEDGE}"
        return msg

    def run(self, task: str, **kwargs) -> AgentResult:
        """
        运行 Agent（统一执行流程）

        Args:
            task: 任务描述
            **kwargs: 其他参数

        Returns:
            AgentResult: 执行结果
        """
        logger.info(f"{self.name} 开始执行任务：{task[:100]}...")

        # 构建系统提示词（含金融技能）
        system_message = self._build_system_message()
        
        # 检测是否已经在事件循环中
        import asyncio
        try:
            asyncio.get_running_loop()
            # 如果在运行中的事件循环中，在新线程中运行
            import concurrent.futures
            
            def run_in_thread():
                # 在新线程中创建新的事件循环
                new_loop = asyncio.new_event_loop()
                asyncio.set_event_loop(new_loop)
                try:
                    return new_loop.run_until_complete(self._run_async(task, system_message=system_message, **kwargs))
                finally:
                    new_loop.close()
            
            with concurrent.futures.ThreadPoolExecutor() as executor:
                future = executor.submit(run_in_thread)
                result = future.result()
                
        except RuntimeError:
            # 没有运行中的事件循环，可以使用 asyncio.run()
            result = asyncio.run(self._run_async(task, system_message=system_message, **kwargs))
        
        logger.info(f"{self.name} 任务执行完成")
        return result
    
    async def run_async(self, task: str, **kwargs) -> AgentResult:
        """
        异步运行 Agent（推荐在异步环境中使用）

        Args:
            task: 任务描述
            **kwargs: 其他参数

        Returns:
            AgentResult: 执行结果
        """
        logger.info(f"{self.name} 开始执行任务：{task[:100]}...")

        # 构建系统提示词（含金融技能）
        system_message = self._build_system_message()
        
        # 执行
        result = await self._run_async(task, system_message=system_message, **kwargs)
        
        logger.info(f"{self.name} 任务执行完成")
        return result
    
    async def _run_async(self, task: str, system_message: str, **kwargs) -> AgentResult:
        """
        异步执行逻辑（调用父类 ReActAgent 的 execute 方法）
        
        子类可以覆盖此方法来自定义执行流程
        """
        # ReActAgent.execute() 使用 system_prompt 参数名
        return await self.execute(task, system_prompt=system_message, **kwargs)
    
    async def analyze_stream(
        self,
        symbol: str,
        analysis_type: str = "ai",
        days: int = 60
    ):
        """
        流式分析股票（异步生成器）
        
        Args:
            symbol: 股票代码
            analysis_type: 分析类型 (basic/kline/full/ai)
            days: K 线天数
        
        Yields:
            分析过程中的事件（SSE 格式）
        """
        try:
            # 发送开始事件
            yield {
                "type": "start",
                "message": f"开始分析股票 {symbol}，分析类型：{analysis_type}"
            }
            
            # 构建任务描述
            task = f"分析股票 {symbol}，分析类型：{analysis_type}，使用最近 {days} 天的数据"
            
            # 发送工具调用开始事件
            yield {
                "type": "thinking",
                "message": "正在调用工具收集数据..."
            }
            
            # 执行分析
            result = await self.run_async(task)

            yield {
                "type": "end",
                "success": result.success if hasattr(result, 'success') else True,
                "content": result.content if hasattr(result, 'content') else str(result),
                "message": "分析完成",
                "metadata": {
                    "tool_calls": len(result.tool_calls) if hasattr(result, 'tool_calls') else 0
                }
            }
            
        except Exception as e:
            logger.error(f"流式分析失败：{e}")
            yield {
                "type": "end",
                "success": False,
                "content": "",
                "errors": [str(e)],
                "message": f"分析失败：{str(e)}"
            }
