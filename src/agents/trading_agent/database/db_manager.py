# pyright: reportAssignmentType=false, reportAttributeAccessIssue=false
"""
交易数据库操作管理器
"""
from typing import Optional, List, Dict, Any
from datetime import datetime, timedelta, date as date_type
import json

from src.monitor.logger import agent_logger as logger

from src.storage.sqlalchemy_db import SQLAlchemyDatabase
from .models import Decision, RiskValidation, OrderStatus, PnlSnapshot, PnlPosition, DailySummary, DailyMemo
from src.agents.tools._coerce import to_float, strip_pct_float

DEFAULT_DB_PATH = "data/trading_agent.sqlite"


class TradingDBManager:
    """交易数据库操作管理器"""

    def __init__(self, db_path: str = DEFAULT_DB_PATH):
        self.db = SQLAlchemyDatabase(db_path)

    # ========== 决策相关操作 ==========

    def insert_decision(self, decision_data: Dict[str, Any]) -> bool:
        try:
            with self.db.session_scope() as session:
                # 幂等：decision_id 已存在则跳过（风控通过时系统已自动保存，LLM 再调用不应报错）
                existing = session.query(Decision).filter(
                    Decision.decision_id == decision_data['decision_id']
                ).first()
                if existing:
                    logger.debug(f"决策 {decision_data['decision_id']} 已存在，跳过重复插入")
                    return True
                decision = Decision(
                    decision_id=decision_data['decision_id'],
                    timestamp=datetime.fromisoformat(decision_data['timestamp']) if isinstance(decision_data['timestamp'], str) else decision_data['timestamp'],
                    stock_code=decision_data['stock_code'],
                    stock_name=decision_data['stock_name'],
                    action=decision_data['action'],
                    reason=decision_data['reason'],
                    target_price=decision_data.get('target_price'),
                    volume=decision_data.get('volume'),
                    stop_loss=decision_data.get('stop_loss'),
                    take_profit=decision_data.get('take_profit'),
                    market_snapshot=json.dumps(decision_data.get('market_snapshot', {})) if decision_data.get('market_snapshot') else None,
                    signals=json.dumps(decision_data.get('signals', {})) if decision_data.get('signals') else None,
                    execution_status=decision_data['execution_status']
                )
                session.add(decision)
            return True
        except Exception as e:
            logger.error(f"插入决策失败：{e}")
            return False

    def update_decision_status(
        self,
        decision_id: str,
        execution_status: str,
        executed_price: Optional[float] = None,
        executed_time: Optional[datetime] = None,
        notes: Optional[str] = None
    ) -> bool:
        try:
            with self.db.session_scope() as session:
                decision = session.query(Decision).filter(
                    Decision.decision_id == decision_id
                ).first()

                if decision:
                    decision.execution_status = execution_status
                    if executed_price is not None:
                        decision.executed_price = executed_price
                    if executed_time is not None:
                        decision.executed_time = executed_time
                    if notes is not None:
                        decision.notes = notes
                    return True
                return False
        except Exception as e:
            logger.error(f"更新决策状态失败：{e}")
            return False

    def get_decision_by_id(self, decision_id: str) -> Optional[Decision]:
        try:
            with self.db.session_scope() as session:
                return session.query(Decision).filter(
                    Decision.decision_id == decision_id
                ).first()
        except Exception as e:
            logger.error(f"查询决策失败：{e}")
            return None

    # ========== 风控校验相关操作 ==========

    def insert_validation(self, validation_data: Dict[str, Any]) -> bool:
        try:
            with self.db.session_scope() as session:
                validation = RiskValidation(
                    validation_id=validation_data['validation_id'],
                    decision_id=validation_data['decision_id'],
                    timestamp=datetime.fromisoformat(validation_data['timestamp']) if isinstance(validation_data['timestamp'], str) else validation_data['timestamp'],
                    stock_code=validation_data['stock_code'],
                    action=validation_data['action'],
                    passed=1 if validation_data['passed'] else 0,
                    stop_loss_check=1 if validation_data['stop_loss_check'] else 0,
                    position_check=1 if validation_data['position_check'] else 0,
                    cash_check=1 if validation_data['cash_check'] else 0,
                    frequency_check=1 if validation_data['frequency_check'] else 0,
                    reject_reason=validation_data.get('reject_reason'),
                    forced_action=json.dumps(validation_data.get('forced_action', {})) if validation_data.get('forced_action') else None,
                    input_data=json.dumps(validation_data.get('input_data', {})) if validation_data.get('input_data') else None
                )
                session.add(validation)
            return True
        except Exception as e:
            logger.error(f"插入风控校验失败：{e}")
            return False

    # ========== 盈亏快照相关操作 ==========

    def insert_pnl_snapshot(
        self,
        snapshot_id: str,
        timestamp: datetime,
        total_pnl_pct: Optional[float],
        total_pnl_amount: Optional[float],
        total_market_value: Optional[float],
        cash_available: Optional[float],
        total_assets: Optional[float],
        positions: List[Dict[str, Any]],
    ) -> bool:
        """
        插入一条盈亏快照（含各持仓明细）

        positions 列表每项：
          stock_code, stock_name, volume, cost_price, current_price,
          market_value, pnl_pct, pnl_amount
        """
        try:
            with self.db.session_scope() as session:
                snapshot = PnlSnapshot(
                    snapshot_id=snapshot_id,
                    timestamp=timestamp,
                    total_pnl_pct=total_pnl_pct,
                    total_pnl_amount=total_pnl_amount,
                    total_market_value=total_market_value,
                    cash_available=cash_available,
                    total_assets=total_assets,
                )
                session.add(snapshot)

                for i, pos in enumerate(positions):
                    # pnl_pct 可能带 % 后缀、千分位逗号、正号
                    pnl_pct = strip_pct_float(pos.get('pnl_pct'))

                    # market_value 为空时用 volume * current_price 补全
                    market_value = pos.get('market_value')
                    if market_value is None:
                        vol = pos.get('volume')
                        price = pos.get('current_price')
                        if vol is not None and price is not None:
                            market_value = float(vol) * float(price)

                    # pnl_amount / cost_price / current_price 也可能是字符串（含千分位逗号）
                    pnl_amount = to_float(pos.get('pnl_amount'))
                    cost_price = to_float(pos.get('cost_price'))
                    current_price = to_float(pos.get('current_price'))

                    position = PnlPosition(
                        id=f"{snapshot_id}_{i}",
                        snapshot_id=snapshot_id,
                        stock_code=pos['stock_code'],
                        stock_name=pos.get('stock_name', ''),
                        volume=pos.get('volume'),
                        cost_price=cost_price,
                        current_price=current_price,
                        market_value=market_value,
                        pnl_pct=pnl_pct,
                        pnl_amount=pnl_amount,
                    )
                    session.add(position)
            return True
        except Exception as e:
            logger.error(f"插入盈亏快照失败：{e}")
            return False


    # ========== 订单状态相关操作 ==========

    def insert_order_status(self, order_data: Dict[str, Any]) -> bool:
        try:
            with self.db.session_scope() as session:
                order = OrderStatus(
                    order_id=order_data['order_id'],
                    decision_id=order_data['decision_id'],
                    timestamp=datetime.fromisoformat(order_data['timestamp']) if isinstance(order_data['timestamp'], str) else order_data['timestamp'],
                    stock_code=order_data['stock_code'],
                    stock_name=order_data['stock_name'],
                    action=order_data['action'],
                    order_type=order_data.get('order_type', 'limit'),
                    order_volume=order_data['order_volume'],
                    order_price=order_data.get('order_price'),
                    executed_volume=order_data.get('executed_volume', 0),
                    executed_price=order_data.get('executed_price'),
                    executed_amount=order_data.get('executed_amount'),
                    order_status=order_data['order_status'],
                    exchange_order_id=order_data.get('exchange_order_id'),
                    reject_reason=order_data.get('reject_reason'),
                    cancel_reason=order_data.get('cancel_reason')
                )
                session.add(order)
            return True
        except Exception as e:
            logger.error(f"插入订单状态失败：{e}")
            return False

    def update_order_status(
        self,
        order_id: str,
        order_status: str,
        executed_volume: Optional[int] = None,
        executed_price: Optional[float] = None,
        executed_amount: Optional[float] = None,
        reject_reason: Optional[str] = None,
        cancel_reason: Optional[str] = None
    ) -> bool:
        try:
            with self.db.session_scope() as session:
                order = session.query(OrderStatus).filter(
                    OrderStatus.order_id == order_id
                ).first()

                if order:
                    order.order_status = order_status
                    if executed_volume is not None:
                        order.executed_volume = executed_volume
                    if executed_price is not None:
                        order.executed_price = executed_price
                    if executed_amount is not None:
                        order.executed_amount = executed_amount
                    if reject_reason is not None:
                        order.reject_reason = reject_reason
                    if cancel_reason is not None:
                        order.cancel_reason = cancel_reason
                    return True
                return False
        except Exception as e:
            logger.error(f"更新订单状态失败：{e}")
            return False

    def get_pending_orders(self, stock_code: Optional[str] = None) -> List[OrderStatus]:
        try:
            with self.db.session_scope() as session:
                query = session.query(OrderStatus).filter(
                    OrderStatus.order_status.in_(['submitted', 'partial_filled', 'pending_cancel'])
                )
                if stock_code:
                    query = query.filter(OrderStatus.stock_code == stock_code)
                return query.order_by(OrderStatus.timestamp.desc()).all()
        except Exception as e:
            logger.error(f"查询未成交订单失败：{e}")
            return []

    # ========== 删除操作 ==========

    def delete_decision(self, decision_id: str) -> bool:
        try:
            with self.db.session_scope() as session:
                decision = session.query(Decision).filter(
                    Decision.decision_id == decision_id
                ).first()
                if decision:
                    session.delete(decision)
                    return True
                return False
        except Exception as e:
            logger.error(f"删除决策失败：{e}")
            return False

    # ========== 每日盘后总结 ==========

    def upsert_daily_summary(self, data: Dict[str, Any]) -> bool:
        """写入或更新某天的盘后总结（同一日期重复写入会覆盖）"""
        try:
            date_str = data['date']  # YYYY-MM-DD
            summary_id = data.get('summary_id') or f"summary_{date_str.replace('-', '')}"
            ts = data.get('timestamp')
            if isinstance(ts, str):
                ts = datetime.fromisoformat(ts)
            ts = ts or datetime.now()

            with self.db.session_scope() as session:
                existing = session.query(DailySummary).filter(
                    DailySummary.date == date_str
                ).first()
                if existing:
                    # 覆盖更新
                    for field in (
                        'total_pnl_amount', 'total_pnl_pct', 'total_assets',
                        'position_count', 'buy_count', 'sell_count',
                        'position_summary', 'trade_summary', 'reflection',
                    ):
                        if field in data:
                            setattr(existing, field, data[field])
                    existing.timestamp = ts
                else:
                    summary = DailySummary(
                        summary_id=summary_id,
                        date=date_str,
                        timestamp=ts,
                        total_pnl_amount=data.get('total_pnl_amount'),
                        total_pnl_pct=data.get('total_pnl_pct'),
                        total_assets=data.get('total_assets'),
                        position_count=data.get('position_count'),
                        buy_count=data.get('buy_count'),
                        sell_count=data.get('sell_count'),
                        position_summary=data.get('position_summary'),
                        trade_summary=data.get('trade_summary'),
                        reflection=data.get('reflection'),
                    )
                    session.add(summary)
            return True
        except Exception as e:
            logger.error(f"写入每日总结失败：{e}")
            return False

    def query_daily_summary(
        self,
        date: Optional[str] = None,
        limit: int = 10,
    ) -> List[Dict[str, Any]]:
        """查询每日总结。指定 date 返回单日；否则按时间倒序返回最近 limit 条"""
        try:
            with self.db.session_scope() as session:
                q = session.query(DailySummary)
                if date:
                    q = q.filter(DailySummary.date == date)
                else:
                    q = q.order_by(DailySummary.date.desc()).limit(limit)
                return [s.to_dict() for s in q.all()]
        except Exception as e:
            logger.error(f"查询每日总结失败：{e}")
            return []

    # ========== 当日备忘录 ==========

    def insert_daily_memo(self, content: str, validity: str = 'today') -> bool:
        """写入一条备忘录"""
        try:
            now = datetime.now()
            trade_date = now.strftime('%Y%m%d')
            memo_id = f"memo_{now.strftime('%Y%m%d%H%M%S')}{now.microsecond:06d}"
            with self.db.session_scope() as session:
                session.add(DailyMemo(
                    memo_id=memo_id,
                    created_at=now,
                    trade_date=trade_date,
                    content=content,
                    validity=validity,
                ))
            return True
        except Exception as e:
            logger.error(f"写入备忘录失败：{e}")
            return False

    def delete_daily_memo(self, memo_id: str) -> bool:
        """按 memo_id 删除单条备忘"""
        try:
            with self.db.session_scope() as session:
                deleted = session.query(DailyMemo).filter(DailyMemo.memo_id == memo_id).delete(synchronize_session=False)
                return deleted > 0
        except Exception as e:
            logger.error(f"删除备忘录失败：{e}")
            return False

    def get_valid_memos(self) -> List[Dict[str, Any]]:
        """返回当前仍有效的所有备忘录（按创建时间升序）；
        next_only 类型的备忘在读取后立即从数据库删除，实现一次性消费"""
        try:
            today = date_type.today()
            # 上一个交易日（跳过周末），用于 today_and_tomorrow 跨周末场景
            prev = today - timedelta(days=1)
            while prev.weekday() >= 5:  # 5=Saturday, 6=Sunday
                prev -= timedelta(days=1)
            today_str = today.strftime('%Y%m%d')
            yesterday_str = prev.strftime('%Y%m%d')
            with self.db.session_scope() as session:
                rows = (
                    session.query(DailyMemo)
                    .filter(
                        (
                            (DailyMemo.validity == 'today') &
                            (DailyMemo.trade_date == today_str)
                        ) | (
                            (DailyMemo.validity == 'today_and_tomorrow') &
                            (DailyMemo.trade_date.in_([today_str, yesterday_str]))
                        ) | (
                            DailyMemo.validity == 'next_only'
                        )
                    )
                    .order_by(DailyMemo.created_at)
                    .all()
                )
                result = [r.to_dict() for r in rows]
                # next_only 类型读取后立即删除
                consumed_ids = [r.memo_id for r in rows if str(r.validity) == 'next_only']
                if consumed_ids:
                    session.query(DailyMemo).filter(DailyMemo.memo_id.in_(consumed_ids)).delete(synchronize_session=False)
                    logger.debug(f"[DailyMemo] 已消费 {len(consumed_ids)} 条 next_only 备忘")
                return result
        except Exception as e:
            logger.error(f"查询备忘录失败：{e}")
            return []

    def close(self):
        """关闭数据库连接"""
        self.db.close()
