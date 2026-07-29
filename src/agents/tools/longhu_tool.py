"""
Longhu Tool
龙虎榜工具 - 提供日榜、个股明细、机构席位三类查询

基于 src.market_data.longhu_data 封装
"""

from typing import Any, Dict

from ..base_tool import BaseTool
from ...market_data.longhu_data import LonghuDataService

from src.monitor.logger import agent_logger as logger


class LonghuTool(BaseTool):
    """
    龙虎榜工具

    子工具：
    - daily_board:         全市场龙虎榜（按日期）
    - stock_detail:        单股近 N 日龙虎榜明细（含席位）
    - institutional_seats: 机构席位成交明细（近 7 日内的机构专用席位买卖）
    """

    name = "longhu"
    description = (
        "龙虎榜数据（全市场日榜 / 单股上榜明细 / 机构席位成交明细），用于机构行为选股与决策验证。"
        "查询当日数据必为空，请查询 T-1 及之前的日期；盘前 / 夜间复盘可正常使用前一交易日数据。"
    )

    tools = [
        (
            "daily_board",
            "获取指定日期（或日期区间）的全市场龙虎榜，用于选股筛选。"
            "注意：查询当日通常返回空，请使用 T-1 及之前的日期。",
            "get_daily_board",
            {
                "date": {"type": "string", "description": "起始日期 YYYYMMDD，缺省=今日", "default": ""},
                "end_date": {"type": "string", "description": "结束日期 YYYYMMDD，缺省=与 date 相同", "default": ""},
            },
            {
                "count": "记录数",
                "data": "龙虎榜列表：代码/名称/上榜日/解读/龙虎榜净买额/买入额/卖出额/上榜后 1-10 日涨跌幅",
            },
        ),
        (
            "stock_detail",
            "获取单只股票近 N 日的龙虎榜明细，含买卖席位（用于验证'连续 N 日机构净买入'等规则）。"
            "注意：结果不含 T 日当天（当日龙虎榜要等 T 日 17:00 后才披露），有效窗口为 T-1 及之前。",
            "get_stock_detail",
            {
                "symbol": {"type": "string", "description": "股票代码，如 '000063'"},
                "days": {"type": "integer", "description": "回溯天数", "default": 30},
            },
            {
                "symbol": "股票代码",
                "count": "记录数",
                "data": "明细列表；每条含 _flag(买入/卖出)、席位名称、席位金额等",
            },
        ),
        (
            "institutional_seats",
            "获取机构席位成交明细（新浪数据），用于筛选'机构专用席位'实际净买入的标的。"
            "注意：数据依赖龙虎榜披露，T 日 17:00 前查询不会包含当日数据；默认返回近 7 天窗口。",
            "get_institutional_seats",
            {
                "start_date": {"type": "string", "description": "起始日期 YYYYMMDD，缺省=近 7 天", "default": ""},
                "end_date": {"type": "string", "description": "结束日期 YYYYMMDD，缺省=今日", "default": ""},
            },
            {
                "count": "记录数",
                "data": "机构席位明细：股票代码/简称/涨跌幅/机构买入总额/机构卖出总额/机构净买额/上榜日期",
            },
        ),
    ]

    def _initialize(self):
        self.service = LonghuDataService()

    def get_daily_board(self, date: str = "", end_date: str = "") -> Dict[str, Any]:
        try:
            data = self.service.get_daily_board(
                date=date or None,
                end_date=end_date or None,
            )
            return {"count": len(data), "data": data}
        except Exception as e:
            logger.error(f"龙虎榜日榜查询失败：{e}")
            return {"error": str(e), "count": 0, "data": []}

    def get_stock_detail(self, symbol: str, days: int = 30) -> Dict[str, Any]:
        try:
            data = self.service.get_stock_detail(symbol=symbol, days=days)
            return {"symbol": symbol, "count": len(data), "data": data}
        except Exception as e:
            logger.error(f"个股 {symbol} 龙虎榜明细查询失败：{e}")
            return {"symbol": symbol, "error": str(e), "count": 0, "data": []}

    def get_institutional_seats(
        self,
        start_date: str = "",
        end_date: str = "",
    ) -> Dict[str, Any]:
        try:
            data = self.service.get_institutional_seats(
                start_date=start_date or None,
                end_date=end_date or None,
            )
            return {"count": len(data), "data": data}
        except Exception as e:
            logger.error(f"机构席位明细查询失败：{e}")
            return {"error": str(e), "count": 0, "data": []}
