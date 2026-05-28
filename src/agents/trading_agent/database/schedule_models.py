"""
调度任务数据库模型
"""
from sqlalchemy import Column, String, DateTime, Integer, Text, Boolean
from datetime import datetime, timezone
from src.storage.base import Base


class WakeupTask(Base):
    """唤醒任务模型"""
    
    __tablename__ = 'wakeup_tasks'
    
    # 基本信息
    task_id = Column(String, primary_key=True, comment='任务唯一 ID')
    symbol = Column(String, nullable=False, comment='交易标的')
    scheduled_time = Column(DateTime, nullable=False, comment='预定唤醒时间')
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), comment='创建时间')
    
    # 任务详情
    status = Column(String, nullable=False, default='pending', comment='任务状态')
    # pending: 待执行
    # executed: 已执行
    # cancelled: 已取消
    # failed: 执行失败
    
    # 唤醒参数
    wake_reason = Column(Text, comment='唤醒原因')
    market_condition = Column(Text, comment='市场条件')
    action_plan = Column(Text, comment='行动计划')
    
    # 关联信息
    related_decision_id = Column(String, comment='关联的决策 ID')
    session_info = Column(Text, comment='会话信息（JSON 格式）')
    
    def to_dict(self):
        """转换为字典"""
        import json
        session_info = None
        if self.session_info is not None:
            try:
                session_info = json.loads(str(self.session_info))
            except (TypeError, ValueError):
                session_info = self.session_info
        
        return {
            'task_id': self.task_id,
            'symbol': self.symbol,
            'scheduled_time': self.scheduled_time.isoformat() if self.scheduled_time is not None else None,
            'created_at': self.created_at.isoformat() if self.created_at is not None else None,
            'status': self.status,
            'wake_reason': self.wake_reason,
            'market_condition': self.market_condition,
            'action_plan': self.action_plan,
            'related_decision_id': self.related_decision_id,
            'session_info': session_info
        }
    
    def __repr__(self):
        return f"<WakeupTask(task_id={self.task_id}, symbol={self.symbol}, scheduled_time={self.scheduled_time}, status={self.status})>"