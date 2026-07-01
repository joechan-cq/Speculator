"""
推荐选股 Agent
基于多因子评分，从候选池中筛选短线波段标的
"""
from typing import Optional, List

from ..base_analyst_agent import BaseAnalystAgent
from ..llm_client import LLMClient
from .prompts import STOCK_RECOMMEND_PROMPT

from src.monitor.logger import agent_logger as logger


class StockRecommendAgent(BaseAnalystAgent):
    """推荐选股 Agent"""

    name = "stock_recommend_agent"
    description = "多因子推荐选股 Agent，支持指定行业或全市场推荐"
    system_prompt = STOCK_RECOMMEND_PROMPT
    max_iterations_default = 30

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

    def _build_task(self, industry: str = "", exclude_kechuangban: bool = False) -> str:
        kechuangban_note = "**注意：排除科创板（代码以 688 开头的股票）。**\n\n" if exclude_kechuangban else ""

        per_stock_steps = """\
对每只候选股依次调用（控制在 8 只以内，优先选当日成交额 > 5000 万的）：
   a. `market_data_get_kline(symbol=..., period='daily', days=60)` — 获取60日K线，**一次调用同时用于**：
      - 计算近5日累计涨幅（若 > 15% 直接否决，追高风险）
      - 计算 MA5/MA10/MA20，判断当前价是否处于回踩均线企稳区间（优先选回踩均线而非当日领涨的股票）
   b. `kline_predictor_quick_predict(symbol=...)` — Kronos 量化预测（15分维度，down 直接否决；工具自行获取数据，无需重传K线）
   c. `market_data_get_main_force_flow(target_type='stock', symbol=...)` — 主力资金净流入（40分维度）
   d. `market_data_get_margin_data(symbol=...)` — 融资融券余额占比（否决条件：>8% 跳过）
   e. `valuation_get_metrics(symbol=...)` — PE/PB 估值分位（5分维度）
   f. `smart_news_get_stock_news(symbol=...)` — 近期新闻情绪（5分维度）"""

        if industry:
            return f"""{kechuangban_note}请对 **{industry}** 行业进行推荐选股分析。**严格按以下步骤执行，不得跳步或扩展到其他行业。**

步骤：
1. `market_data_get_sector_rank(rank_type='fund_flow')` — 确认 {industry} 行业的资金流向排名（板块资金25分维度）
2. `industry_get_industry_stocks(industry_name='{industry}')` — 获取全部成分股及各股当日 change_pct
3. 一票否决过滤：排除名称含 ST、股价 < 2 元。按当日成交额降序，**取前5只**作为最终候选股，不再扩展行业
4. 根据所有成分股的 change_pct 排序，计算每只候选股在行业内的涨幅百分位排名（行业内排名10分维度）
5. {per_stock_steps}
6. **完成上述工具调用后，立即打分并输出 Top 3 推荐及市场研判，不再调用任何工具。**"""
        else:
            return f"""{kechuangban_note}请进行**全市场**推荐选股分析。**严格按以下步骤执行，只允许分析1个行业，不得扩展。**

步骤：
1. `market_data_get_market_overview()` — 了解市场整体状态（含熊市判断），如当前为下行趋势则直接输出观望建议
2. `market_data_get_sector_rank(rank_type='fund_flow')` — 获取资金净流入排行，**记录排名第1和第2的行业名称备用**
3. `industry_get_industry_stocks(industry_name=<排名第1的行业>)` — 获取成分股
   - 若过滤后候选股 **< 1 只**，则改为调用 `industry_get_industry_stocks(industry_name=<排名第2的行业>)`
   - **只允许这一次换行业，之后不得再调用其他行业的成分股接口**
4. 一票否决过滤：排除名称含 ST、股价 < 2 元。按当日成交额降序，**取前5只**作为最终候选股
5. 根据所有成分股的 change_pct 排序，计算每只候选股在行业内的涨幅百分位排名（行业内排名10分维度）
6. {per_stock_steps}
7. **完成上述工具调用后，立即打分并输出 Top 3 推荐及市场研判，不再调用任何工具。**"""

    async def recommend_stream(self, industry: str = "", exclude_kechuangban: bool = False):
        """流式推荐选股"""
        task = self._build_task(industry=industry, exclude_kechuangban=exclude_kechuangban)
        system_message = self._build_system_message()
        logger.info(f"开始推荐选股，行业：{industry or '全市场'}，排除科创板：{exclude_kechuangban}")
        async for event in self.execute_stream(task, system_prompt=system_message):
            yield event
