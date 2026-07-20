"""
当日备忘录工具 — 供 TradingAgent 在会话中主动记录跨会话观察
"""
from typing import Any, Dict

from src.agents.base_tool import BaseTool
from src.monitor.logger import agent_logger as logger


class DailyMemoTool(BaseTool):
    """
    当日备忘录工具。

    LLM 调用 write_memo 将关键判断、新闻摘要、待关注信号等写入数据库，
    后续当天（或次日）的会话在初始 prompt 中会自动注入这些备忘。
    """

    name = "daily_memo"

    tools = [
        (
            "write_memo",
            "将当前会话的关键判断、新闻摘要或待关注信号记录为备忘，后续会话自动读取",
            "write_memo",
            {
                "content": {
                    "type": "string",
                    "description": "备忘内容，建议包含时间背景和核心结论，如'09:20 早间新闻：半导体板块受出口管制影响，今日谨慎做多'",
                },
                "validity": {
                    "type": "string",
                    "enum": ["today", "today_and_tomorrow", "next_only"],
                    "description": "有效期：today=仅当日所有唤醒；today_and_tomorrow=当日及次日所有唤醒；next_only=仅下次唤醒注入一次后即失效（适合传递短期提醒，如 '30分钟后检查 000063 挂单是否成交'）",
                    "default": "today",
                },
            },
            {"success": "是否写入成功", "message": "结果说明"},
        ),
        (
            "delete_memo",
            "删除一条已失效或错误的备忘（如盘前预判被市场证伪，避免继续污染后续唤醒）；memo_id 从初始 prompt 的【当日备忘录】清单中获取",
            "delete_memo",
            {
                "memo_id": {
                    "type": "string",
                    "description": "要删除的备忘 ID（形如 'memo_20260720093015123456'），从初始 prompt 的备忘清单中读取",
                },
            },
            {"success": "是否删除成功", "message": "结果说明"},
        ),
    ]

    def __init__(self, db_manager=None):
        self.db_manager = db_manager
        super().__init__()

    def _initialize(self):
        logger.debug("DailyMemoTool 初始化完成")

    def write_memo(self, content: str, validity: str = "today") -> Dict[str, Any]:
        if not self.db_manager:
            return {"success": False, "message": "数据库未初始化"}
        if validity not in ("today", "today_and_tomorrow", "next_only"):
            validity = "today"
        ok = self.db_manager.insert_daily_memo(content=content, validity=validity)
        if ok:
            logger.info(f"[DailyMemoTool] 备忘已记录（有效期：{validity}）：{content[:60]}...")
            return {"success": True, "message": "备忘已记录"}
        return {"success": False, "message": "写入失败"}

    def delete_memo(self, memo_id: str) -> Dict[str, Any]:
        if not self.db_manager:
            return {"success": False, "message": "数据库未初始化"}
        if not memo_id:
            return {"success": False, "message": "memo_id 不能为空"}
        ok = self.db_manager.delete_daily_memo(memo_id)
        if ok:
            logger.info(f"[DailyMemoTool] 备忘已删除：{memo_id}")
            return {"success": True, "message": "备忘已删除"}
        return {"success": False, "message": "备忘不存在或删除失败"}
