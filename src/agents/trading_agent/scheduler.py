"""
唤醒任务写入器
TradingAgent 调用此模块将唤醒请求持久化到数据库，
实际执行由 WakeupService 负责（随系统启动常驻）。
"""
import json
import uuid
from datetime import datetime
from typing import Any, Dict, Optional

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from .database.schedule_models import WakeupTask

from src.monitor.logger import agent_logger as logger

DEFAULT_DB_URL = "sqlite:///data/trading_agent.sqlite"


class WakeupScheduler:
    """
    唤醒任务写入器

    只负责将唤醒请求写入数据库，不做任何调度或执行。
    到期触发由 WakeupService 完成。
    """

    def __init__(self, db_url: str = DEFAULT_DB_URL):
        self.engine = create_engine(db_url)
        self.SessionLocal = sessionmaker(bind=self.engine)

    def schedule_wakeup(
        self,
        symbol: str,
        scheduled_time: datetime,
        wake_reason: str = "",
        market_condition: str = "",
        action_plan: str = "",
        related_decision_id: Optional[str] = None,
        session_info: Optional[Dict[str, Any]] = None,
    ) -> str:
        """
        写入唤醒任务到数据库

        Args:
            symbol: 交易标的
            scheduled_time: 预定唤醒时间（带时区）
            wake_reason: 唤醒原因
            market_condition: 当前市场状况描述
            action_plan: 后续行动计划
            related_decision_id: 关联的决策 ID
            session_info: 当前会话信息（JSON 可序列化）

        Returns:
            task_id
        """
        task_id = f"wakeup_{uuid.uuid4().hex[:8]}"

        with self.SessionLocal() as session:
            # 写入前清除旧的 pending 任务，避免重复堆积
            # 但保留 post_market_summary（盘后总结）任务，不能被普通 WAKEUP 触发删除
            session.query(WakeupTask).filter(
                WakeupTask.status == "pending",
                WakeupTask.wake_reason != "post_market_summary",
            ).delete()

            task = WakeupTask(
                task_id=task_id,
                symbol=symbol,
                scheduled_time=scheduled_time,
                wake_reason=wake_reason,
                market_condition=market_condition,
                action_plan=action_plan,
                related_decision_id=related_decision_id,
                status="pending",
                session_info=json.dumps(session_info, ensure_ascii=False) if session_info else None,
            )
            session.add(task)
            session.commit()

        logger.info(f"唤醒任务已写入数据库: {task_id}, 时间: {scheduled_time}, 标的: {symbol}")
        return task_id

    def cancel_wakeup(self, task_id: str) -> bool:
        """取消待执行的唤醒任务（只能取消 pending 状态）"""
        try:
            with self.SessionLocal() as session:
                task = (
                    session.query(WakeupTask)
                    .filter(WakeupTask.task_id == task_id, WakeupTask.status == "pending")
                    .first()
                )
                if task:
                    task.status = "cancelled"  # type: ignore[assignment]
                    session.commit()
                    logger.info(f"唤醒任务已取消: {task_id}")
                    return True
                return False
        except Exception as e:
            logger.error(f"取消唤醒任务失败: {task_id}, {e}")
            return False

    def get_pending_tasks(self) -> list:
        """查询所有待执行的唤醒任务"""
        with self.SessionLocal() as session:
            tasks = (
                session.query(WakeupTask)
                .filter(WakeupTask.status == "pending")
                .order_by(WakeupTask.scheduled_time)
                .all()
            )
            return [t.to_dict() for t in tasks]
