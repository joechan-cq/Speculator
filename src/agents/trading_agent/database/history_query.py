# pyright: reportAttributeAccessIssue=false, reportOptionalMemberAccess=false
"""
交易历史记录查询
"""
from typing import List, Dict, Any
from datetime import datetime
from sqlalchemy import desc, case

from src.monitor.logger import agent_logger as logger

from src.storage.sqlalchemy_db import SQLAlchemyDatabase
from .models import Decision, RiskValidation, KeyEvent, OrderStatus, PnlSnapshot, PnlPosition

DEFAULT_DB_PATH = "data/trading_agent.sqlite"


class HistoryQuery:
    """历史记录查询类"""

    def __init__(self, db_path: str = DEFAULT_DB_PATH):
        self.db = SQLAlchemyDatabase(db_path)

    def get_recent_decisions(self, limit: int = 10) -> List[Dict[str, Any]]:
        try:
            with self.db.session_scope() as session:
                decisions = session.query(Decision).order_by(desc(Decision.timestamp)).limit(limit).all()
                return [d.to_dict() for d in decisions]
        except Exception as e:
            logger.error(f"查询最近决策失败：{e}")
            return []

    def get_pending_orders(self) -> List[Dict[str, Any]]:
        """查询所有未完结的订单（submitted / partial_filled）"""
        try:
            with self.db.session_scope() as session:
                orders = session.query(OrderStatus).filter(
                    OrderStatus.order_status.in_(["submitted", "partial_filled"])
                ).order_by(desc(OrderStatus.timestamp)).all()
                return [o.to_dict() for o in orders]
        except Exception as e:
            logger.error(f"查询待确认订单失败：{e}")
            return []

    def get_today_summary(self) -> Dict[str, Any]:
        """查询今日统计摘要"""
        from sqlalchemy import func
        try:
            with self.db.session_scope() as session:
                today = datetime.now().date()

                # 只统计实际执行的交易（排除 cancelled / pending / rejected）
                _executed = ('submitted', 'partial_filled', 'filled', 'completed', 'executed')
                stats = session.query(
                    func.count(Decision.decision_id).label('total_count'),
                    func.sum(case((Decision.action == 'BUY', 1), else_=0)).label('buy_count'),
                    func.sum(case((Decision.action == 'SELL', 1), else_=0)).label('sell_count'),
                ).filter(
                    func.date(Decision.timestamp) == today,
                    Decision.execution_status.in_(_executed),
                ).first()

                risk_stats = session.query(
                    func.count(RiskValidation.validation_id).label('total_validations'),
                    func.sum(case((RiskValidation.passed == 1, 1), else_=0)).label('passed_count'),
                    func.sum(case((RiskValidation.passed == 0, 1), else_=0)).label('rejected_count')
                ).join(
                    Decision, RiskValidation.decision_id == Decision.decision_id
                ).filter(
                    func.date(RiskValidation.timestamp) == today
                ).first()

                return {
                    'date': today.isoformat(),
                    'total_decisions': stats.total_count or 0,
                    'buy_count': stats.buy_count or 0,
                    'sell_count': stats.sell_count or 0,
                    'total_validations': risk_stats.total_validations or 0,
                    'passed_validations': risk_stats.passed_count or 0,
                    'rejected_validations': risk_stats.rejected_count or 0,
                }
        except Exception as e:
            logger.error(f"查询今日统计失败：{e}")
            return {}

    def get_pnl_trend(self, stock_code: str = "", limit: int = 10) -> List[Dict[str, Any]]:
        """
        查询盈亏变化趋势

        Args:
            stock_code: 若指定则返回该标的的逐快照盈亏明细；否则返回全局快照
            limit: 返回最近 N 条快照

        Returns:
            List[Dict]: 每个元素代表一个快照时间点的盈亏数据
        """
        try:
            with self.db.session_scope() as session:
                if stock_code:
                    rows = (
                        session.query(PnlPosition, PnlSnapshot.timestamp)
                        .join(PnlSnapshot, PnlPosition.snapshot_id == PnlSnapshot.snapshot_id)
                        .filter(PnlPosition.stock_code == stock_code)
                        .order_by(desc(PnlSnapshot.timestamp))
                        .limit(limit)
                        .all()
                    )
                    return [
                        {
                            'timestamp': ts.isoformat() if ts else None,
                            **pos.to_dict(),
                        }
                        for pos, ts in rows
                    ]
                else:
                    snapshots = (
                        session.query(PnlSnapshot)
                        .order_by(desc(PnlSnapshot.timestamp))
                        .limit(limit)
                        .all()
                    )
                    return [s.to_dict() for s in snapshots]
        except Exception as e:
            logger.error(f"查询盈亏趋势失败：{e}")
            return []

    def get_key_events(self, limit: int = 10) -> List[Dict[str, Any]]:
        try:
            with self.db.session_scope() as session:
                events = session.query(KeyEvent).order_by(desc(KeyEvent.timestamp)).limit(limit).all()
                return [e.to_dict() for e in events]
        except Exception as e:
            logger.error(f"查询关键事件失败：{e}")
            return []

    def load_history_for_llm(
        self,
        recent_limit: int = 10,
        events_limit: int = 5,
    ) -> Dict[str, Any]:
        """加载历史记录供 LLM 使用"""
        try:
            pending_orders = self.get_pending_orders()
            recent_decisions = self.get_recent_decisions(limit=recent_limit)
            today_summary = self.get_today_summary()
            pnl_trend = self.get_pnl_trend(limit=5)  # 最近 5 次全局盈亏快照
            key_events = self.get_key_events(events_limit)

            return {
                'pending_orders': pending_orders or [],
                'recent_decisions': recent_decisions or [],
                'today_summary': today_summary or {},
                'pnl_trend': pnl_trend or [],
                'key_events': key_events or [],
            }
        except Exception as e:
            logger.error(f"加载 LLM 历史记录失败：{e}")
            return {
                'pending_orders': [],
                'recent_decisions': [],
                'today_summary': {},
                'pnl_trend': [],
                'key_events': [],
            }

    def get_decisions_by_stock(self, stock_code: str, limit: int = 20) -> List[Dict[str, Any]]:
        try:
            with self.db.session_scope() as session:
                decisions = session.query(Decision).filter(
                    Decision.stock_code == stock_code
                ).order_by(desc(Decision.timestamp)).limit(limit).all()
                return [d.to_dict() for d in decisions]
        except Exception as e:
            logger.error(f"查询股票决策历史失败：{e}")
            return []

    def get_decisions_by_date_range(
        self,
        start_date: datetime,
        end_date: datetime
    ) -> List[Dict[str, Any]]:
        try:
            with self.db.session_scope() as session:
                decisions = session.query(Decision).filter(
                    Decision.timestamp >= start_date,
                    Decision.timestamp <= end_date
                ).order_by(desc(Decision.timestamp)).all()
                return [d.to_dict() for d in decisions]
        except Exception as e:
            logger.error(f"查询日期范围决策失败：{e}")
            return []

    def close(self):
        """关闭数据库连接"""
        self.db.close()
