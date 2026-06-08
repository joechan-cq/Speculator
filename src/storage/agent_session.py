"""
Agent 会话相关模型
"""
from sqlalchemy import Column, Integer, String, DateTime, Text, Index
from src.storage.base import Base


class AgentSessionLog(Base):
    """Agent 会话记录表（每个 session 一行，汇总信息）"""
    __tablename__ = 'agent_session_log'

    id = Column(Integer, primary_key=True, autoincrement=True)

    session_id = Column(String(50), nullable=False, unique=True, comment='会话 ID')
    agent_name = Column(String(100), comment='Agent 名称')
    initial_prompt = Column(Text, comment='初始提示词')
    status = Column(String(20), default='running', comment='状态：running/success/failed')

    created_at = Column(DateTime, comment='会话开始时间')
    ended_at = Column(DateTime, comment='会话结束时间')

    # 汇总统计（避免查列表时 join events）
    iterations = Column(Integer, default=0, comment='总迭代次数')
    tools_used = Column(Integer, default=0, comment='工具调用次数')

    # Token 用量
    prompt_tokens = Column(Integer, default=0, comment='累计输入 token 数')
    completion_tokens = Column(Integer, default=0, comment='累计输出 token 数')
    total_tokens = Column(Integer, default=0, comment='累计总 token 数')

    def to_dict(self):
        return {
            'id': self.id,
            'session_id': self.session_id,
            'agent_name': self.agent_name,
            'initial_prompt': self.initial_prompt,
            'status': self.status,
            'created_at': self.created_at.isoformat() if self.created_at is not None else None,
            'ended_at': self.ended_at.isoformat() if self.ended_at is not None else None,
            'iterations': self.iterations,
            'tools_used': self.tools_used,
            'prompt_tokens': self.prompt_tokens,
            'completion_tokens': self.completion_tokens,
            'total_tokens': self.total_tokens,
        }


class AgentSessionEvent(Base):
    """Agent 会话事件表（每个步骤一行，用于还原思考过程）"""
    __tablename__ = 'agent_session_event'

    id = Column(Integer, primary_key=True, autoincrement=True)

    session_id = Column(String(50), nullable=False, comment='所属会话 ID')
    iteration = Column(Integer, nullable=True, comment='所在迭代轮次，null 表示会话级事件')
    # event_type: user_input / tool_call / tool_result / ai_response / error
    event_type = Column(String(30), nullable=False, comment='事件类型')
    content = Column(Text, comment='事件内容（纯文本或 JSON）')
    created_at = Column(DateTime, comment='事件时间')

    __table_args__ = (
        Index('ix_agent_session_event_session_id', 'session_id'),
    )

    def to_dict(self):
        return {
            'id': self.id,
            'session_id': self.session_id,
            'iteration': self.iteration,
            'event_type': self.event_type,
            'content': self.content,
            'created_at': self.created_at.isoformat() if self.created_at is not None else None,
        }
