"""
Trade History Tool
交易历史工具 - LLM 可调用的数据库操作工具
"""

from typing import Any, Dict, List, Optional
from src.agents.tools._coerce import to_int, to_float
from datetime import datetime

from ..base_tool import BaseTool

from src.monitor.logger import agent_logger as logger


class TradeHistoryTool(BaseTool):
    """
    交易历史工具

    提供以下功能：
    - insert_decision: 插入决策记录
    - update_order: 更新订单状态
    - record_pnl_snapshot: 记录当前持仓盈亏快照
    - query_history: 查询历史决策
    - query_pnl_trend: 查询盈亏趋势
    """

    name = "trade_history"
    description = "交易历史工具，用于保存和查询交易决策记录及盈亏数据"

    tools = [
        (
            "insert_decision",
            "插入决策记录到数据库（交易执行后调用）",
            "insert_decision",
            {
                "decision_id": "决策 ID（风控通过后系统提供）",
                "stock_code": "股票代码",
                "action": "操作类型（BUY/SELL）",
                "volume": "交易数量",
                "order_status": "订单状态（submitted/partial_filled/filled）",
                "price": "成交价（可选）",
                "reason": "交易理由（可选）"
            },
            {"success": "是否成功", "decision_id": "决策 ID", "message": "结果消息"}
        ),
        (
            "update_order",
            "更新订单状态（发现订单状态变化时调用）",
            "update_order",
            {
                "decision_id": "要更新的决策 ID",
                "order_status": "新订单状态（submitted/partial_filled/filled/cancelled/rejected）",
                "executed_volume": "已成交数量（可选）",
                "executed_price": "成交均价（可选）",
                "cancel_reason": "撤单原因（可选）"
            },
            {"success": "是否成功", "message": "结果消息"}
        ),
        (
            "record_pnl_snapshot",
            "记录当前持仓盈亏快照（截图识别持仓页面后调用）",
            "record_pnl_snapshot",
            {
                "total_pnl_pct": "总浮盈比例，必须带 % 符号，如 '0.40%'、'+5.23%'、'-1.20%'",
                "total_pnl_amount": "总浮盈金额（元）",
                "total_market_value": "持仓总市值（元）",
                "cash_available": "可用资金（元）",
                "total_assets": "总资产（元）",
                "positions": "各持仓明细列表，每项包含 stock_code/stock_name/volume/cost_price/current_price/pnl_pct/pnl_amount；其中 pnl_pct 必须带 % 符号，如 '+2.35%'、'-0.80%'"
            },
            {"success": "是否成功", "snapshot_id": "快照 ID", "message": "结果消息"}
        ),
        (
            "query_history",
            "查询历史决策记录",
            "query_history",
            {
                "stock_code": "股票代码（可选，不传则查询所有）",
                "limit": "返回数量限制（默认 10）",
                "mode": "查询模式（recent/today_summary/full）"
            },
            {"decisions": "历史决策列表", "count": "返回数量", "summary": "今日统计"}
        ),
        (
            "query_pnl_trend",
            "查询盈亏变化趋势（可按标的或全局查询）",
            "query_pnl_trend",
            {
                "stock_code": "股票代码（可选，不传则查询全局趋势）",
                "limit": "返回最近 N 条快照（默认 10）"
            },
            {"trend": "盈亏趋势列表，按时间倒序", "count": "返回数量"}
        ),
        (
            "record_daily_summary",
            "记录每日盘后总结（盘后总结流程结束时调用，同一日期重复写入会覆盖）",
            "record_daily_summary",
            {
                "date": "总结日期，格式 YYYY-MM-DD",
                "daily_pnl_amount": "**当日**盈亏金额（元，仅当日增量。⚠️ 不是累计浮盈亏，也不要与 record_pnl_snapshot 的 total_pnl_amount 混淆）",
                "daily_pnl_pct": "**当日**盈亏百分比（仅当日增量），必须带 % 符号，如 '0.35%'、'-1.20%'",
                "total_assets": "收盘总资产",
                "position_count": "收盘持仓股票数（有效持仓，volume > 0）",
                "buy_count": "当日买入成交笔数",
                "sell_count": "当日卖出成交笔数",
                "position_summary": "持仓情况摘要（自由文本）",
                "trade_summary": "今日交易记录摘要（自由文本）",
                "reflection": "策略反思：哪些操作有效/无效，明日关注点（自由文本）"
            },
            {"success": "是否成功", "summary_id": "总结 ID", "message": "结果消息"}
        ),
        (
            "query_daily_summary",
            "查询每日盘后总结（指定 date 返回单日，否则按时间倒序返回最近 N 天）",
            "query_daily_summary",
            {
                "date": "总结日期 YYYY-MM-DD（可选，不传则返回最近多天）",
                "limit": "返回最近 N 天（默认 10）"
            },
            {"summaries": "总结列表", "count": "返回数量"}
        ),
    ]

    def __init__(self, db_manager=None, history_query=None):
        self.db_manager = db_manager
        self.history_query = history_query
        super().__init__()

    def _initialize(self):
        if self.db_manager is None:
            try:
                from .database import TradingDBManager
                self.db_manager = TradingDBManager()
                logger.debug("TradeHistoryTool: 已初始化数据库管理器")
            except Exception as e:
                logger.warning(f"TradeHistoryTool: 初始化数据库管理器失败：{e}")

        if self.history_query is None:
            try:
                from .database import HistoryQuery
                self.history_query = HistoryQuery()
                logger.debug("TradeHistoryTool: 已初始化历史记录查询")
            except Exception as e:
                logger.warning(f"TradeHistoryTool: 初始化历史记录查询失败：{e}")

        logger.debug("TradeHistoryTool 初始化完成")

    def insert_decision(
        self,
        decision_id: str,
        stock_code: str,
        action: str,
        volume: int,
        order_status: str,
        price: Optional[float] = None,
        stock_name: str = "",
        reason: str = "",
        **kwargs
    ) -> Dict[str, Any]:
        volume = to_int(volume) or volume
        price = to_float(price)
        if self.db_manager is None:
            return {"success": False, "message": "数据库管理器未初始化"}

        try:
            decision_data = {
                'decision_id': decision_id,
                'timestamp': datetime.now().isoformat(),
                'stock_code': stock_code,
                'stock_name': stock_name,
                'action': action,
                'reason': reason or f"{action} {stock_code} {volume}股",
                'target_price': kwargs.get('target_price', price),
                'volume': volume,
                'stop_loss': kwargs.get('stop_loss'),
                'take_profit': kwargs.get('take_profit'),
                'market_snapshot': {},
                'signals': {},
                'execution_status': 'executed'
            }

            success = self.db_manager.insert_decision(decision_data)

            if success:
                order_data = {
                    'order_id': decision_id,
                    'decision_id': decision_id,
                    'timestamp': datetime.now().isoformat(),
                    'stock_code': stock_code,
                    'stock_name': stock_name,
                    'action': action,
                    'order_volume': volume,
                    'order_price': price,
                    'order_status': order_status
                }
                self.db_manager.insert_order_status(order_data)
                logger.debug(f"TradeHistoryTool: 决策记录已保存 - {decision_id}")
                return {"success": True, "decision_id": decision_id, "message": f"决策记录已保存：{decision_id}"}
            else:
                return {"success": False, "message": "插入决策记录失败"}

        except Exception as e:
            logger.error(f"TradeHistoryTool: 插入决策记录失败：{e}")
            return {"success": False, "message": f"插入失败：{str(e)}"}

    def update_order(
        self,
        decision_id: str,
        order_status: str,
        executed_volume: Optional[int] = None,
        executed_price: Optional[float] = None,
        cancel_reason: Optional[str] = None,
        reason: str = "",
    ) -> Dict[str, Any]:
        executed_volume = to_int(executed_volume)
        executed_price = to_float(executed_price)
        if self.db_manager is None:
            return {"success": False, "message": "数据库管理器未初始化"}

        try:
            success = self.db_manager.update_order_status(
                order_id=decision_id,
                order_status=order_status,
                executed_volume=executed_volume,
                executed_price=executed_price,
                cancel_reason=cancel_reason
            )

            if success:
                execution_status_map = {
                    'submitted': 'executed',
                    'partial_filled': 'partial_filled',
                    'filled': 'completed',
                    'cancelled': 'cancelled',
                    'rejected': 'rejected'
                }
                self.db_manager.update_decision_status(
                    decision_id=decision_id,
                    execution_status=execution_status_map.get(order_status, order_status),
                    executed_price=executed_price,
                    notes=reason
                )
                logger.debug(f"TradeHistoryTool: 订单状态已更新 - {decision_id} -> {order_status}")
                return {"success": True, "message": f"订单状态已更新：{order_status}"}
            else:
                return {"success": False, "message": f"未找到订单：{decision_id}"}

        except Exception as e:
            logger.error(f"TradeHistoryTool: 更新订单状态失败：{e}")
            return {"success": False, "message": f"更新失败：{str(e)}"}

    def record_pnl_snapshot(
        self,
        total_pnl_pct: Optional[float] = None,
        total_pnl_amount: Optional[float] = None,
        total_market_value: Optional[float] = None,
        cash_available: Optional[float] = None,
        total_assets: Optional[float] = None,
        positions: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """记录持仓盈亏快照（截图识别后调用）"""
        if self.db_manager is None:
            return {"success": False, "message": "数据库管理器未初始化"}

        try:
            now = datetime.now()
            snapshot_id = f"pnl_{now.strftime('%Y%m%d%H%M%S')}{now.microsecond // 1000:03d}"

            total_pnl_pct       = to_float(total_pnl_pct)
            total_pnl_amount    = to_float(total_pnl_amount)
            total_market_value  = to_float(total_market_value)
            cash_available      = to_float(cash_available)
            total_assets        = to_float(total_assets)

            # LLM 有时会把 positions 序列化成 JSON 字符串传过来，需先反序列化
            if isinstance(positions, str):
                import json as _json
                try:
                    positions = _json.loads(positions)
                except Exception:
                    positions = []

            success = self.db_manager.insert_pnl_snapshot(
                snapshot_id=snapshot_id,
                timestamp=now,
                total_pnl_pct=total_pnl_pct,
                total_pnl_amount=total_pnl_amount,
                total_market_value=total_market_value,
                cash_available=cash_available,
                total_assets=total_assets,
                positions=positions or [],
            )

            if success:
                logger.debug(f"TradeHistoryTool: 盈亏快照已保存 - {snapshot_id}")
                return {"success": True, "snapshot_id": snapshot_id, "message": "盈亏快照已保存"}
            else:
                return {"success": False, "message": "保存盈亏快照失败"}

        except Exception as e:
            logger.error(f"TradeHistoryTool: 保存盈亏快照失败：{e}")
            return {"success": False, "message": f"保存失败：{str(e)}"}

    def query_history(
        self,
        stock_code: Optional[str] = None,
        limit: int = 10,
        mode: str = "recent",
    ) -> Dict[str, Any]:
        if self.history_query is None:
            return {"decisions": [], "count": 0, "message": "历史记录查询未初始化"}

        try:
            if mode == "recent":
                if stock_code:
                    decisions = self.history_query.get_decisions_by_stock(stock_code, limit)
                else:
                    decisions = self.history_query.get_recent_decisions(limit)
                return {"decisions": decisions, "count": len(decisions)}

            elif mode == "today_summary":
                return {"summary": self.history_query.get_today_summary()}

            elif mode == "full":
                return self.history_query.load_history_for_llm(recent_limit=limit)

            else:
                return {"message": f"不支持的查询模式：{mode}"}

        except Exception as e:
            logger.error(f"TradeHistoryTool: 查询历史决策失败：{e}")
            return {"decisions": [], "count": 0, "message": f"查询失败：{str(e)}"}

    def query_pnl_trend(
        self,
        stock_code: str = "",
        limit: int = 10,
    ) -> Dict[str, Any]:
        """查询盈亏变化趋势"""
        limit = to_int(limit) or limit
        if self.history_query is None:
            return {"trend": [], "count": 0, "message": "历史记录查询未初始化"}

        try:
            trend = self.history_query.get_pnl_trend(stock_code=stock_code, limit=limit)
            return {"trend": trend, "count": len(trend)}
        except Exception as e:
            logger.error(f"TradeHistoryTool: 查询盈亏趋势失败：{e}")
            return {"trend": [], "count": 0, "message": f"查询失败：{str(e)}"}

    def record_daily_summary(
        self,
        date: str,
        daily_pnl_amount: Optional[float] = None,
        daily_pnl_pct: Optional[float] = None,
        total_assets: Optional[float] = None,
        position_count: Optional[int] = None,
        buy_count: Optional[int] = None,
        sell_count: Optional[int] = None,
        position_summary: Optional[str] = None,
        trade_summary: Optional[str] = None,
        reflection: Optional[str] = None,
        # 兼容旧参数名（若 LLM 仍传 total_pnl_*，映射过去避免报错）
        total_pnl_amount: Optional[float] = None,
        total_pnl_pct: Optional[float] = None,
    ) -> Dict[str, Any]:
        """记录每日盘后总结（同一日期覆盖）

        注意：daily_pnl_amount / daily_pnl_pct 指**当日盈亏**（仅当日增量），
        不是累计浮盈亏。累计浮盈亏请用 record_pnl_snapshot 的 total_pnl_*。
        """
        # 兼容：旧参数名 total_pnl_* → 映射到 daily_pnl_*
        if daily_pnl_amount is None and total_pnl_amount is not None:
            daily_pnl_amount = total_pnl_amount
        if daily_pnl_pct is None and total_pnl_pct is not None:
            daily_pnl_pct = total_pnl_pct

        position_count = to_int(position_count)
        buy_count = to_int(buy_count)
        sell_count = to_int(sell_count)
        daily_pnl_amount = to_float(daily_pnl_amount)
        daily_pnl_pct = to_float(daily_pnl_pct)
        total_assets = to_float(total_assets)
        if self.db_manager is None:
            return {"success": False, "message": "数据库未初始化"}
        summary_id = f"summary_{date.replace('-', '')}"
        ok = self.db_manager.upsert_daily_summary({
            'summary_id': summary_id,
            'date': date,
            'timestamp': datetime.now(),
            'daily_pnl_amount': daily_pnl_amount,
            'daily_pnl_pct': daily_pnl_pct,
            'total_assets': total_assets,
            'position_count': position_count,
            'buy_count': buy_count,
            'sell_count': sell_count,
            'position_summary': position_summary,
            'trade_summary': trade_summary,
            'reflection': reflection,
        })
        if ok:
            logger.info(f"TradeHistoryTool: 每日总结已保存 - {summary_id}")
            import asyncio
            from src.notifier import get_notification_service

            notify_pnl_amount = daily_pnl_amount
            notify_pnl_pct = daily_pnl_pct
            notify_assets = total_assets

            try:
                loop = asyncio.get_running_loop()
                # 在已有 loop 的 async 上下文中（agent 主流程）
                loop.create_task(get_notification_service().send_daily_summary(
                    date=date,
                    daily_pnl_amount=notify_pnl_amount,
                    daily_pnl_pct=notify_pnl_pct,
                    total_assets=notify_assets,
                    position_summary=position_summary,
                    trade_summary=trade_summary,
                    reflection=reflection,
                    position_count=position_count,
                    buy_count=buy_count,
                    sell_count=sell_count,
                ))
            except RuntimeError:
                # 无运行中的 loop（如 Celery worker），同步执行
                asyncio.run(get_notification_service().send_daily_summary(
                    date=date,
                    daily_pnl_amount=notify_pnl_amount,
                    daily_pnl_pct=notify_pnl_pct,
                    total_assets=notify_assets,
                    position_summary=position_summary,
                    trade_summary=trade_summary,
                    reflection=reflection,
                    position_count=position_count,
                    buy_count=buy_count,
                    sell_count=sell_count,
                ))
            return {"success": True, "summary_id": summary_id, "message": "每日总结已保存"}
        return {"success": False, "message": "保存失败"}

    def query_daily_summary(
        self,
        date: Optional[str] = None,
        limit: int = 10,
    ) -> Dict[str, Any]:
        """查询每日盘后总结"""
        if self.db_manager is None:
            return {"summaries": [], "count": 0, "message": "数据库未初始化"}
        try:
            summaries = self.db_manager.query_daily_summary(date=date, limit=limit)
            return {"summaries": summaries, "count": len(summaries)}
        except Exception as e:
            logger.error(f"TradeHistoryTool: 查询每日总结失败：{e}")
            return {"summaries": [], "count": 0, "message": f"查询失败：{str(e)}"}
