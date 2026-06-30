"""
推荐选股 Service
"""
from typing import Optional, AsyncGenerator

from src.agents.stock_recommend_agent import StockRecommendAgent
from src.agents.llm_client import LLMClient
from src.monitor.logger import get_services_logger

logger = get_services_logger()


class StockRecommendService:
    def _get_agent(self) -> StockRecommendAgent:
        try:
            from services.services.config_service import get_config_service
            cfg = get_config_service().get_stock_analyst_llm_config() or {}
        except Exception:
            cfg = {}
        llm_client = LLMClient(
            api_key=cfg.get("api_key"),
            base_url=cfg.get("base_url", "https://api.openai.com/v1"),
            model=cfg.get("model", "gpt-3.5-turbo"),
            max_tokens=cfg.get("max_tokens", 4000),
            temperature=cfg.get("temperature", 0.7),
            timeout=cfg.get("timeout", 300),
        )
        return StockRecommendAgent(llm_client=llm_client)

    async def recommend_stream(
        self,
        industry: str = "",
        exclude_kechuangban: bool = False,
    ) -> AsyncGenerator:
        agent = self._get_agent()
        async for event in agent.recommend_stream(
            industry=industry,
            exclude_kechuangban=exclude_kechuangban,
        ):
            yield event


_service_instance: Optional[StockRecommendService] = None


def get_stock_recommend_service() -> StockRecommendService:
    global _service_instance
    if _service_instance is None:
        _service_instance = StockRecommendService()
    return _service_instance
