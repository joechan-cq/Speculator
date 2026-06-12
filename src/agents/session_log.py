"""
Agent 会话日志 - 写入数据库
"""
from datetime import datetime

from src.monitor.logger import agent_logger as logger


def create_session_log(session_id: str, agent_name: str, initial_prompt: str):
    """会话开始时插入 running 行"""
    try:
        from src.storage.sqlalchemy_db import get_database
        from src.storage.agent_session import AgentSessionLog
        db = get_database()
        with db.session_scope() as session:
            session.add(AgentSessionLog(
                session_id=session_id,
                agent_name=agent_name,
                initial_prompt=initial_prompt[:2000],
                status='running',
                created_at=datetime.now(),
            ))
    except Exception as e:
        logger.error(f"create_session_log failed session={session_id}: {e}")


def finish_session_log(
    session_id: str,
    status: str,
    prompt_tokens: int,
    completion_tokens: int,
    total_tokens: int,
    iterations: int = 0,
    tools_used: int = 0,
):
    """会话结束时更新状态、token 用量和汇总统计"""
    try:
        from sqlalchemy import update as sa_update
        from src.storage.sqlalchemy_db import get_database
        from src.storage.agent_session import AgentSessionLog
        db = get_database()
        with db.session_scope() as session:
            session.execute(
                sa_update(AgentSessionLog)
                .where(AgentSessionLog.session_id == session_id)
                .values(
                    status=status,
                    ended_at=datetime.now(),
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    total_tokens=total_tokens,
                    iterations=iterations,
                    tools_used=tools_used,
                )
            )
    except Exception as e:
        logger.error(f"finish_session_log failed session={session_id}: {e}")


def add_session_event(
    session_id: str,
    event_type: str,
    content: str,
    iteration: int | None = None,
):
    """记录会话中的单个步骤事件"""
    try:
        from src.storage.sqlalchemy_db import get_database
        from src.storage.agent_session import AgentSessionEvent
        db = get_database()
        with db.session_scope() as session:
            session.add(AgentSessionEvent(
                session_id=session_id,
                iteration=iteration,
                event_type=event_type,
                content=content[:10000] if content else content,
                created_at=datetime.now(),
            ))
    except Exception as e:
        logger.error(f"add_session_event failed session={session_id} type={event_type}: {e}")
