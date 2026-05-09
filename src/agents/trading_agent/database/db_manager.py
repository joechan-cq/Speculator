# pyright: reportAssignmentType=false, reportAttributeAccessIssue=false
"""
交易数据库操作管理器
"""
from typing import Optional, List, Dict, Any
from datetime import datetime
import json

from src.storage.sqlalchemy_db import SQLAlchemyDatabase
from .models import Decision, RiskValidation, PositionSnapshot, KeyEvent, OrderStatus


class TradingDBManager:
    """交易数据库操作管理器"""
    
    def __init__(self, db_path: str = "data/trading_logs.sqlite"):
        """
        初始化数据库管理器
        
        Args:
            db_path: 数据库文件路径
        """
        self.db = SQLAlchemyDatabase(db_path)
    
    # ========== 决策相关操作 ==========
    
    def insert_decision(self, decision_data: Dict[str, Any]) -> bool:
        """
        插入决策记录
        
        Args:
            decision_data: 决策数据字典
            
        Returns:
            bool: 是否成功插入
        """
        try:
            with self.db.session_scope() as session:
                decision = Decision(
                    decision_id=decision_data['decision_id'],
                    timestamp=datetime.fromisoformat(decision_data['timestamp']) if isinstance(decision_data['timestamp'], str) else decision_data['timestamp'],
                    stock_code=decision_data['stock_code'],
                    stock_name=decision_data['stock_name'],
                    action=decision_data['action'],
                    reason=decision_data['reason'],
                    confidence=decision_data['confidence'],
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
            print(f"插入决策失败：{e}")
            return False
    
    def update_decision_status(
        self,
        decision_id: str,
        execution_status: str,
        executed_price: Optional[float] = None,
        executed_time: Optional[datetime] = None,
        profit_loss: Optional[float] = None,
        profit_loss_amount: Optional[float] = None,
        notes: Optional[str] = None
    ) -> bool:
        """
        更新决策执行状态
        
        Args:
            decision_id: 决策 ID
            execution_status: 执行状态
            executed_price: 实际成交价
            executed_time: 实际执行时间
            profit_loss: 盈亏比例
            profit_loss_amount: 盈亏金额
            notes: 备注
            
        Returns:
            bool: 是否成功更新
        """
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
                    if profit_loss is not None:
                        decision.profit_loss = profit_loss
                    if profit_loss_amount is not None:
                        decision.profit_loss_amount = profit_loss_amount
                    if notes is not None:
                        decision.notes = notes
                    return True
                return False
        except Exception as e:
            print(f"更新决策状态失败：{e}")
            return False
    
    def get_decision_by_id(self, decision_id: str) -> Optional[Decision]:
        """
        根据 ID 查询决策
        
        Args:
            decision_id: 决策 ID
            
        Returns:
            Decision: 决策对象，不存在则返回 None
        """
        try:
            with self.db.session_scope() as session:
                return session.query(Decision).filter(
                    Decision.decision_id == decision_id
                ).first()
        except Exception as e:
            print(f"查询决策失败：{e}")
            return None
    
    # ========== 风控校验相关操作 ==========
    
    def insert_validation(self, validation_data: Dict[str, Any]) -> bool:
        """
        插入风控校验记录
        
        Args:
            validation_data: 校验数据字典
            
        Returns:
            bool: 是否成功插入
        """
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
            print(f"插入风控校验失败：{e}")
            return False
    
    def get_validation_by_decision_id(self, decision_id: str) -> Optional[RiskValidation]:
        """
        根据决策 ID 查询风控校验
        
        Args:
            decision_id: 决策 ID
            
        Returns:
            RiskValidation: 风控校验对象，不存在则返回 None
        """
        try:
            with self.db.session_scope() as session:
                return session.query(RiskValidation).filter(
                    RiskValidation.decision_id == decision_id
                ).first()
        except Exception as e:
            print(f"查询风控校验失败：{e}")
            return None
    
    # ========== 持仓快照相关操作 ==========
    
    def insert_snapshot(self, snapshot_data: Dict[str, Any]) -> bool:
        """
        插入持仓快照记录
        
        Args:
            snapshot_data: 快照数据字典
            
        Returns:
            bool: 是否成功插入
        """
        try:
            with self.db.session_scope() as session:
                snapshot = PositionSnapshot(
                    snapshot_id=snapshot_data['snapshot_id'],
                    timestamp=datetime.fromisoformat(snapshot_data['timestamp']) if isinstance(snapshot_data['timestamp'], str) else snapshot_data['timestamp'],
                    decision_id=snapshot_data['decision_id'],
                    stock_code=snapshot_data['stock_code'],
                    stock_name=snapshot_data['stock_name'],
                    volume=snapshot_data['volume'],
                    cost_price=snapshot_data['cost_price'],
                    current_price=snapshot_data['current_price'],
                    market_value=snapshot_data['market_value'],
                    profit_loss=snapshot_data['profit_loss'],
                    profit_loss_amount=snapshot_data['profit_loss_amount'],
                    cash_available=snapshot_data['cash_available'],
                    total_assets=snapshot_data['total_assets'],
                    position_ratio=snapshot_data['position_ratio']
                )
                session.add(snapshot)
            return True
        except Exception as e:
            print(f"插入持仓快照失败：{e}")
            return False
    
    def get_snapshots_by_date(self, date: Any) -> List[PositionSnapshot]:
        """
        根据日期查询持仓快照
        
        Args:
            date: 日期（datetime 或 date 对象）
            
        Returns:
            List[PositionSnapshot]: 持仓快照列表
        """
        try:
            # 处理 date 对象
            if not hasattr(date, 'replace'):
                # 如果是 date 对象，转换为 datetime
                from datetime import datetime as dt
                start_date = dt.combine(date, dt.min.time())
                end_date = dt.combine(date, dt.max.time())
            else:
                start_date = date.replace(hour=0, minute=0, second=0, microsecond=0)
                end_date = date.replace(hour=23, minute=59, second=59, microsecond=999999)
            
            with self.db.session_scope() as session:
                return session.query(PositionSnapshot).filter(
                    PositionSnapshot.timestamp >= start_date,
                    PositionSnapshot.timestamp <= end_date
                ).all()
        except Exception as e:
            print(f"查询持仓快照失败：{e}")
            return []
    
    # ========== 关键事件相关操作 ==========
    
    def insert_event(self, event_data: Dict[str, Any]) -> bool:
        """
        插入关键事件记录
        
        Args:
            event_data: 事件数据字典
            
        Returns:
            bool: 是否成功插入
        """
        try:
            with self.db.session_scope() as session:
                event = KeyEvent(
                    event_id=event_data['event_id'],
                    timestamp=datetime.fromisoformat(event_data['timestamp']) if isinstance(event_data['timestamp'], str) else event_data['timestamp'],
                    event_type=event_data['event_type'],
                    severity=event_data['severity'],
                    stock_code=event_data['stock_code'],
                    description=event_data['description'],
                    decision_id=event_data['decision_id'],
                    details=json.dumps(event_data.get('details', {})) if event_data.get('details') else None,
                    action_taken=event_data['action_taken'],
                    follow_up=event_data.get('follow_up')
                )
                session.add(event)
            return True
        except Exception as e:
            print(f"插入关键事件失败：{e}")
            return False
    
    def get_events_by_type(self, event_type: str, limit: int = 10) -> List[KeyEvent]:
        """
        根据事件类型查询事件
        
        Args:
            event_type: 事件类型
            limit: 返回数量限制
            
        Returns:
            List[KeyEvent]: 事件列表
        """
        try:
            with self.db.session_scope() as session:
                return session.query(KeyEvent).filter(
                    KeyEvent.event_type == event_type
                ).order_by(KeyEvent.timestamp.desc()).limit(limit).all()
        except Exception as e:
            print(f"查询关键事件失败：{e}")
            return []
    
    # ========== 历史记录查询与更新 ==========
    
    def get_recent_decisions(
        self,
        stock_code: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 20
    ) -> List[Decision]:
        """
        查询最近的决策记录（供 LLM 参考）
        
        Args:
            stock_code: 股票代码（可选，过滤特定股票）
            status: 执行状态（可选）
            limit: 返回数量限制
            
        Returns:
            List[Decision]: 决策记录列表
        """
        try:
            with self.db.session_scope() as session:
                query = session.query(Decision)
                
                if stock_code:
                    query = query.filter(Decision.stock_code == stock_code)
                
                if status:
                    query = query.filter(Decision.execution_status == status)
                
                return query.order_by(Decision.timestamp.desc()).limit(limit).all()
        except Exception as e:
            print(f"查询历史决策失败：{e}")
            return []
    
    # ========== 订单状态相关操作 ==========
    
    def insert_order_status(self, order_data: Dict[str, Any]) -> bool:
        """
        插入订单状态记录
        
        Args:
            order_data: 订单数据字典
                {
                    'order_id': 'ORD_xxx',
                    'decision_id': 'DEC_xxx',
                    'stock_code': '600519',
                    'stock_name': '贵州茅台',
                    'action': 'BUY',
                    'order_volume': 100,
                    'order_price': 1680.50,
                    'order_status': 'submitted',
                    ...
                }
            
        Returns:
            bool: 是否成功插入
        """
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
            print(f"插入订单状态失败：{e}")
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
        """
        更新订单状态
        
        Args:
            order_id: 订单 ID
            order_status: 新状态
            executed_volume: 成交数量
            executed_price: 成交均价
            executed_amount: 成交金额
            reject_reason: 拒单原因
            cancel_reason: 撤单原因
            
        Returns:
            bool: 是否成功更新
        """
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
            print(f"更新订单状态失败：{e}")
            return False
    
    def get_order_by_decision_id(self, decision_id: str) -> Optional[OrderStatus]:
        """
        根据决策 ID 查询订单状态
        
        Args:
            decision_id: 决策 ID
            
        Returns:
            OrderStatus: 订单状态对象，不存在则返回 None
        """
        try:
            with self.db.session_scope() as session:
                return session.query(OrderStatus).filter(
                    OrderStatus.decision_id == decision_id
                ).first()
        except Exception as e:
            print(f"查询订单状态失败：{e}")
            return None
    
    def get_pending_orders(self, stock_code: Optional[str] = None) -> List[OrderStatus]:
        """
        查询未成交的订单（订单状态为 submitted 或 partial_filled）
        
        Args:
            stock_code: 股票代码（可选）
            
        Returns:
            List[OrderStatus]: 未成交订单列表
        """
        try:
            with self.db.session_scope() as session:
                query = session.query(OrderStatus).filter(
                    OrderStatus.order_status.in_(['submitted', 'partial_filled', 'pending_cancel'])
                )
                
                if stock_code:
                    query = query.filter(OrderStatus.stock_code == stock_code)
                
                return query.order_by(OrderStatus.timestamp.desc()).all()
        except Exception as e:
            print(f"查询未成交订单失败：{e}")
            return []
    
    # ========== 删除操作 ==========
    
    def delete_decision(self, decision_id: str) -> bool:
        """
        删除决策记录（级联删除关联的风控校验、持仓快照、关键事件）
        
        Args:
            decision_id: 决策 ID
            
        Returns:
            bool: 是否成功删除
        """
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
            print(f"删除决策失败：{e}")
            return False
    
    def delete_old_decisions(self, days: int = 90) -> int:
        """
        删除指定天数之前的决策记录
        
        Args:
            days: 保留的天数（默认 90 天）
            
        Returns:
            int: 删除的记录数
        """
        try:
            from datetime import timedelta
            cutoff_date = datetime.now() - timedelta(days=days)
            
            with self.db.session_scope() as session:
                count = session.query(Decision).filter(
                    Decision.timestamp < cutoff_date
                ).delete(synchronize_session=False)
                
                print(f"已删除 {count} 条 {days} 天前的决策记录")
                return count
        except Exception as e:
            print(f"删除旧决策失败：{e}")
            return 0
    
    def close(self):
        """关闭数据库连接"""
        self.db.close()
