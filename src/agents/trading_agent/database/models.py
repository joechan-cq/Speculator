# pyright: reportAttributeAccessIssue=false, reportAssignmentType=false, reportCallIssue=false
"""
交易数据库 ORM 模型
"""
from typing import Dict, Any
from sqlalchemy import Column, String, Integer, Float, DateTime, Text, ForeignKey
from sqlalchemy.orm import relationship
from datetime import datetime, timezone
from src.storage.base import Base


class Decision(Base):
    """交易决策模型"""

    __tablename__ = 'decisions'

    # 基本信息
    decision_id = Column(String, primary_key=True, comment='决策唯一 ID')
    timestamp = Column(DateTime, nullable=False, comment='决策时间')
    stock_code = Column(String, nullable=False, comment='股票代码')
    stock_name = Column(String, nullable=False, comment='股票名称')
    action = Column(String, nullable=False, comment='操作类型：BUY/SELL')

    # 决策详情
    reason = Column(Text, nullable=False, comment='决策理由')
    target_price = Column(Float, comment='目标价格')
    volume = Column(Integer, comment='交易数量')
    stop_loss = Column(Float, comment='止损价')
    take_profit = Column(Float, comment='止盈价')

    # 上下文数据（JSON 字符串）
    market_snapshot = Column(Text, comment='决策时市场快照')
    signals = Column(Text, comment='各策略信号')

    # 执行状态
    execution_status = Column(String, nullable=False, comment='执行状态')
    executed_price = Column(Float, comment='实际成交价')
    executed_time = Column(DateTime, comment='实际执行时间')
    notes = Column(Text, comment='备注')

    # 审计字段
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), comment='创建时间')
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), comment='更新时间')

    # 关联关系
    validations = relationship("RiskValidation", back_populates="decision", cascade="all, delete-orphan")
    order_statuses = relationship("OrderStatus", back_populates="decision", cascade="all, delete-orphan")

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        import json
        return {
            'decision_id': self.decision_id,
            'timestamp': self.timestamp.isoformat() if self.timestamp is not None else None,
            'stock_code': self.stock_code,
            'stock_name': self.stock_name,
            'action': self.action,
            'reason': self.reason,
            'target_price': self.target_price,
            'volume': self.volume,
            'stop_loss': self.stop_loss,
            'take_profit': self.take_profit,
            'market_snapshot': json.loads(self.market_snapshot) if self.market_snapshot is not None else None,  # type: ignore[arg-type]
            'signals': json.loads(self.signals) if self.signals is not None else None,  # type: ignore[arg-type]
            'execution_status': self.execution_status,
            'executed_price': self.executed_price,
            'executed_time': self.executed_time.isoformat() if self.executed_time is not None else None,
            'notes': self.notes,
            'created_at': self.created_at.isoformat() if self.created_at is not None else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at is not None else None,
        }

    def __repr__(self):
        return f"<Decision(id={self.decision_id}, stock={self.stock_name}, action={self.action})>"


class RiskValidation(Base):
    """风控校验模型"""
    
    __tablename__ = 'risk_validations'
    
    # 基本信息
    validation_id = Column(String, primary_key=True, comment='校验唯一 ID')
    decision_id = Column(String, ForeignKey('decisions.decision_id'), nullable=False, comment='关联决策 ID')
    timestamp = Column(DateTime, nullable=False, comment='校验时间')
    stock_code = Column(String, nullable=False, comment='股票代码')
    action = Column(String, nullable=False, comment='原决策操作')
    
    # 校验结果
    passed = Column(Integer, nullable=False, comment='是否通过 (1/0)')
    stop_loss_check = Column(Integer, nullable=False, comment='止损检查结果')
    position_check = Column(Integer, nullable=False, comment='仓位检查结果')
    cash_check = Column(Integer, nullable=False, comment='现金检查结果')
    frequency_check = Column(Integer, nullable=False, comment='频率检查结果')
    
    # 详细信息
    reject_reason = Column(Text, comment='拒绝原因')
    forced_action = Column(Text, comment='强制动作')
    input_data = Column(Text, comment='校验输入数据摘要')
    
    # 审计字段
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), comment='创建时间')
    
    # 关联关系
    decision = relationship("Decision", back_populates="validations")
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'validation_id': self.validation_id,
            'decision_id': self.decision_id,
            'timestamp': self.timestamp.isoformat() if self.timestamp is not None else None,
            'stock_code': self.stock_code,
            'action': self.action,
            'passed': bool(self.passed),
            'stop_loss_check': bool(self.stop_loss_check),
            'position_check': bool(self.position_check),
            'cash_check': bool(self.cash_check),
            'frequency_check': bool(self.frequency_check),
            'reject_reason': self.reject_reason,
            'forced_action': self.forced_action,
            'input_data': self.input_data,
            'created_at': self.created_at.isoformat() if self.created_at is not None else None,
        }
    
    def __repr__(self):
        return f"<RiskValidation(id={self.validation_id}, passed={self.passed})>"


class PnlSnapshot(Base):
    """盈亏快照（LLM 定期截图后写入，与具体决策无关）"""

    __tablename__ = 'pnl_snapshots'

    snapshot_id = Column(String, primary_key=True, comment='快照唯一 ID')
    timestamp = Column(DateTime, nullable=False, comment='快照时间')

    # 全局盈亏
    total_pnl_pct = Column(Float, comment='总浮盈比例')
    total_pnl_amount = Column(Float, comment='总浮盈金额')
    total_market_value = Column(Float, comment='持仓总市值')
    cash_available = Column(Float, comment='可用资金')
    total_assets = Column(Float, comment='总资产')

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), comment='创建时间')

    positions = relationship("PnlPosition", back_populates="snapshot", cascade="all, delete-orphan")

    def to_dict(self) -> Dict[str, Any]:
        return {
            'snapshot_id': self.snapshot_id,
            'timestamp': self.timestamp.isoformat() if self.timestamp is not None else None,
            'total_pnl_pct': self.total_pnl_pct,
            'total_pnl_amount': self.total_pnl_amount,
            'total_market_value': self.total_market_value,
            'cash_available': self.cash_available,
            'total_assets': self.total_assets,
        }

    def __repr__(self):
        return f"<PnlSnapshot(id={self.snapshot_id}, total_pnl={self.total_pnl_pct})>"


class PnlPosition(Base):
    """盈亏快照中每个持仓的明细"""

    __tablename__ = 'pnl_positions'

    id = Column(String, primary_key=True, comment='明细唯一 ID')
    snapshot_id = Column(String, ForeignKey('pnl_snapshots.snapshot_id'), nullable=False, comment='所属快照 ID')
    stock_code = Column(String, nullable=False, comment='股票代码')
    stock_name = Column(String, comment='股票名称')
    volume = Column(Integer, comment='持仓数量')
    cost_price = Column(Float, comment='成本价')
    current_price = Column(Float, comment='当前价')
    market_value = Column(Float, comment='市值')
    pnl_pct = Column(Float, comment='浮盈比例')
    pnl_amount = Column(Float, comment='浮盈金额')

    snapshot = relationship("PnlSnapshot", back_populates="positions")

    def to_dict(self) -> Dict[str, Any]:
        return {
            'stock_code': self.stock_code,
            'stock_name': self.stock_name,
            'volume': self.volume,
            'cost_price': self.cost_price,
            'current_price': self.current_price,
            'market_value': self.market_value,
            'pnl_pct': self.pnl_pct,
            'pnl_amount': self.pnl_amount,
        }

    def __repr__(self):
        return f"<PnlPosition(stock={self.stock_code}, pnl={self.pnl_pct})>"


class DailySummary(Base):
    """每日盘后总结模型"""

    __tablename__ = 'daily_summaries'

    summary_id = Column(String, primary_key=True, comment='总结唯一 ID，如 summary_20260625')
    date = Column(String, nullable=False, unique=True, index=True, comment='总结日期 YYYY-MM-DD')
    timestamp = Column(DateTime, nullable=False, comment='生成时间')

    # 当日核心数据
    daily_pnl_amount = Column(Float, comment='当日盈亏金额（元，仅当日增量，不是累计浮盈亏）')
    daily_pnl_pct = Column(Float, comment='当日盈亏百分比（仅当日增量），如 0.0035')
    total_assets = Column(Float, comment='收盘总资产')
    position_count = Column(Integer, comment='收盘持仓股票数（有效持仓，volume > 0）')
    buy_count = Column(Integer, comment='当日买入成交笔数')
    sell_count = Column(Integer, comment='当日卖出成交笔数')

    # 自由文本字段
    position_summary = Column(Text, comment='持仓情况摘要')
    trade_summary = Column(Text, comment='今日交易记录摘要')
    reflection = Column(Text, comment='策略反思（哪些有效/无效，明日关注点）')

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), comment='创建时间')

    def to_dict(self) -> Dict[str, Any]:
        return {
            'summary_id': self.summary_id,
            'date': self.date,
            'timestamp': self.timestamp.isoformat() if self.timestamp is not None else None,
            'daily_pnl_amount': self.daily_pnl_amount,
            'daily_pnl_pct': self.daily_pnl_pct,
            'total_assets': self.total_assets,
            'position_count': self.position_count,
            'buy_count': self.buy_count,
            'sell_count': self.sell_count,
            'position_summary': self.position_summary,
            'trade_summary': self.trade_summary,
            'reflection': self.reflection,
            'created_at': self.created_at.isoformat() if self.created_at is not None else None,
        }


class DailyMemo(Base):
    """当日备忘录 — LLM 在会话中主动记录的跨会话观察和判断"""

    __tablename__ = 'daily_memos'

    memo_id    = Column(String,   primary_key=True, comment='备忘录唯一 ID')
    created_at = Column(DateTime, nullable=False,   comment='记录时间')
    trade_date = Column(String,   nullable=False, index=True, comment='交易日 YYYYMMDD')
    content    = Column(Text,     nullable=False,   comment='备忘内容')
    # 'today'：仅当日有效；'today_and_tomorrow'：当日及次日均有效；'next_only'：仅下次唤醒注入一次后即消费
    validity   = Column(String,   nullable=False, default='today', comment='有效期类型')

    def to_dict(self) -> Dict[str, Any]:
        return {
            'memo_id':    self.memo_id,
            'created_at': self.created_at.isoformat() if self.created_at is not None else None,
            'trade_date': self.trade_date,
            'content':    self.content,
            'validity':   self.validity,
        }


class OrderStatus(Base):
    """订单状态模型（记录决策产生的实际订单状态）"""
    
    __tablename__ = 'order_statuses'
    
    # 基本信息
    order_id = Column(String, primary_key=True, comment='订单唯一 ID（系统生成）')
    decision_id = Column(String, ForeignKey('decisions.decision_id'), nullable=False, comment='关联决策 ID')
    timestamp = Column(DateTime, nullable=False, comment='创建时间')
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), comment='更新时间')
    
    # 订单信息
    stock_code = Column(String, nullable=False, comment='股票代码')
    stock_name = Column(String, nullable=False, comment='股票名称')
    action = Column(String, nullable=False, comment='操作类型：BUY/SELL')
    order_type = Column(String, nullable=False, default='limit', comment='订单类型：limit/market')
    
    # 委托数据
    order_volume = Column(Integer, nullable=False, comment='委托数量')
    order_price = Column(Float, comment='委托价格（市价单为 None）')
    
    # 成交数据
    executed_volume = Column(Integer, default=0, comment='成交数量')
    executed_price = Column(Float, comment='成交均价')
    executed_amount = Column(Float, comment='成交金额')
    
    # 订单状态
    order_status = Column(String, nullable=False, default='submitted', comment='订单状态')
    # submitted: 已提交（已报）
    # filled: 完全成交
    # partial_filled: 部分成交
    # cancelled: 已撤销
    # rejected: 订单被拒（废单）
    # pending_cancel: 待撤单（已报未成，正在撤单）
    
    # 交易所返回
    exchange_order_id = Column(String, comment='交易所订单编号')
    reject_reason = Column(Text, comment='拒单原因')
    cancel_reason = Column(Text, comment='撤单原因')
    
    # 关联关系
    decision = relationship("Decision", back_populates="order_statuses")
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'order_id': self.order_id,
            'decision_id': self.decision_id,
            'timestamp': self.timestamp.isoformat() if self.timestamp is not None else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at is not None else None,
            'stock_code': self.stock_code,
            'stock_name': self.stock_name,
            'action': self.action,
            'order_type': self.order_type,
            'order_volume': self.order_volume,
            'order_price': self.order_price,
            'executed_volume': self.executed_volume,
            'executed_price': self.executed_price,
            'executed_amount': self.executed_amount,
            'order_status': self.order_status,
            'exchange_order_id': self.exchange_order_id,
            'reject_reason': self.reject_reason,
            'cancel_reason': self.cancel_reason,
        }
    
    def __repr__(self):
        return f"<OrderStatus(id={self.order_id}, stock={self.stock_name}, status={self.order_status})>"
