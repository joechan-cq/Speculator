"""
Agent Service
Agent 服务层 - 封装 Agent 调用逻辑
"""

import asyncio
from typing import Any, Dict, Optional

from src.agents.stock_analyst_agent import AIStockAnalystAgent
from src.agents.llm_client import LLMClient
from services.services.config_service import get_config_service
from src.monitor.logger import get_services_logger

logger = get_services_logger()


class AgentService:
    """
    Agent 服务
    
    提供统一的接口供 API 调用
    """
    
    def __init__(self, llm_config: Optional[Dict[str, Any]] = None):
        """
        初始化 Agent 服务
        
        Args:
            llm_config: LLM 配置（如果为 None，从配置文件读取）
        """
        self.llm_config = llm_config or self._load_llm_config()
        self._agent: Optional[AIStockAnalystAgent] = None
        self._analyze_lock = asyncio.Lock()

        # 初始化 LLM 客户端
        self.llm_client = self._create_llm_client()

        logger.info("AgentService 初始化完成")
    
    def _load_llm_config(self) -> Dict[str, Any]:
        """从配置文件加载 AI Agent LLM 配置"""
        try:
            config_service = get_config_service()
            llm_config = config_service.get_agent_llm_config()
            
            logger.info(f"从配置文件加载 AI Agent LLM 配置：model={llm_config.get('model', 'unknown')}")
            
            return llm_config
        except Exception as e:
            logger.warning(f"从配置文件加载 AI Agent LLM 配置失败：{e}，使用默认配置")
            return {}
    
    def _create_llm_client(self) -> LLMClient:
        """创建 LLM 客户端"""
        return LLMClient(
            api_key=self.llm_config.get("api_key"),
            base_url=self.llm_config.get("base_url", "https://api.openai.com/v1"),
            model=self.llm_config.get("model", "gpt-3.5-turbo"),
            max_tokens=self.llm_config.get("max_tokens", 2000),
            temperature=self.llm_config.get("temperature", 0.7),
            timeout=self.llm_config.get("timeout", 300)  # 从配置读取，默认 300 秒
        )
    
    def _get_agent(self) -> AIStockAnalystAgent:
        """获取 Agent 实例"""
        if self._agent is None:
            self._agent = AIStockAnalystAgent(
                llm_client=self.llm_client,
                max_iterations=15,
                enable_cache=False
            )
        return self._agent
    
    def analyze_stock(
        self,
        symbol: str,
        analysis_type: str = "ai",
        days: int = 60
    ) -> Dict[str, Any]:
        """
        分析股票
        
        Args:
            symbol: 股票代码
            analysis_type: 分析类型 (basic/kline/full/ai)
            days: K 线天数
        
        Returns:
            分析结果字典
        """
        try:
            logger.info(f"分析股票：{symbol}, 类型：{analysis_type}")
            
            agent = self._get_agent()
            
            # 使用真正的 AI Agent 进行分析
            result = agent.analyze(
                symbol=symbol,
                analysis_type=analysis_type,
                days=days
            )
            
            # 转换为字典返回
            # 即使有部分错误，只要有报告内容就认为成功
            has_report = bool(result.content) and len(result.content.strip()) > 0
            
            response = {
                "success": has_report,  # 有报告内容就认为成功
                "symbol": symbol,
                "analysis_type": analysis_type,
                "report": result.content,
                "data": {
                    "tool_calls": result.tool_calls,  # 工具调用历史
                    "ai_generated": analysis_type == "ai"
                },
                "errors": result.errors,
                "ai_generated": analysis_type == "ai"  # 标记是否是 AI 生成的报告
            }
            
            logger.info(f"股票 {symbol} AI 分析完成，工具调用数：{len(result.tool_calls)}")
            return response

        except Exception as e:
            logger.error(f"分析股票 {symbol} 失败：{e}")
            return {
                "success": False,
                "symbol": symbol,
                "error": str(e)
            }

    async def analyze_stock_async(
        self,
        symbol: str,
        analysis_type: str = "ai",
        days: int = 60
    ) -> Dict[str, Any]:
        """
        异步分析股票（避免阻塞事件循环；asyncio.Lock 防止并发重入）

        Args:
            symbol: 股票代码
            analysis_type: 分析类型
            days: K 线天数

        Returns:
            分析结果字典
        """
        try:
            logger.info(f"异步分析股票：{symbol}, 类型：{analysis_type}")

            agent = self._get_agent()

            async with self._analyze_lock:
                result = await agent.analyze_async(symbol=symbol, days=days)

            has_report = bool(result.content) and len(result.content.strip()) > 0

            response = {
                "success": has_report,
                "symbol": symbol,
                "analysis_type": analysis_type,
                "report": result.content,
                "data": {
                    "tool_calls": result.tool_calls,
                    "ai_generated": analysis_type == "ai"
                },
                "errors": result.errors,
                "ai_generated": analysis_type == "ai"
            }

            logger.info(f"股票 {symbol} AI 分析完成，工具调用数：{len(result.tool_calls)}")
            return response

        except Exception as e:
            logger.error(f"异步分析股票 {symbol} 失败：{e}")
            return {
                "success": False,
                "symbol": symbol,
                "error": str(e)
            }

    def update_llm_config(self, llm_config: Dict[str, Any]):
        """
        更新 AI Agent LLM 配置（独立配置）
        
        Args:
            llm_config: LLM 配置字典
        """
        logger.info("更新 AI Agent LLM 配置")
        
        # 保存到配置文件（agent_llm 配置）
        try:
            config_service = get_config_service()
            config_service.update_agent_llm_config(llm_config)
            
            # 重新加载全局配置
            from config import reload_config
            reload_config()
            
            logger.info("AI Agent LLM 配置已保存到配置文件")
        except Exception as e:
            logger.error(f"保存 AI Agent LLM 配置到配置文件失败：{e}")
            raise
        
        # 更新内存中的配置
        self.llm_config = llm_config
        self.llm_client = self._create_llm_client()
        
        # 重置 Agent，使其使用新的 LLM 客户端
        self._agent = None
        
        logger.info("AI Agent LLM 配置更新完成")
    
    def get_status(self) -> Dict[str, Any]:
        """
        获取服务状态
        
        Returns:
            状态信息
        """
        llm_info = self.llm_client.get_info() if self.llm_client else {}
        
        return {
            "initialized": True,
            "llm_configured": llm_info.get("api_key_configured", False),
            "llm_model": llm_info.get("model", "unknown"),
            "agent_initialized": self._agent is not None
        }


# 全局服务实例
_agent_service: Optional[AgentService] = None


def get_agent_service() -> AgentService:
    """获取全局 Agent 服务实例"""
    global _agent_service
    
    if _agent_service is None:
        _agent_service = AgentService()
    
    return _agent_service


def init_agent_service(llm_config: Dict[str, Any]):
    """
    初始化 Agent 服务
    
    Args:
        llm_config: LLM 配置
    """
    global _agent_service
    _agent_service = AgentService(llm_config=llm_config)
    return _agent_service
