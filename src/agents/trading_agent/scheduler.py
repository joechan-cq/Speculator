"""
唤醒任务调度器
"""
import asyncio
import logging
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
from sqlalchemy.orm import sessionmaker
from sqlalchemy import create_engine, and_
import uuid
import json

from .database.schedule_models import WakeupTask
from .trading_agent import TradingAgent

# 延迟导入 APScheduler，因为可能未安装
try:
    from apscheduler.schedulers.asyncio import AsyncIOScheduler  # type: ignore
    from apscheduler.triggers.date import DateTrigger  # type: ignore
    HAS_APSCHEDULER = True
except ImportError:
    HAS_APSCHEDULER = False
    AsyncIOScheduler = None
    DateTrigger = None

logger = logging.getLogger(__name__)


class WakeupScheduler:
    """唤醒任务调度器"""
    
    def __init__(self, db_url: str, llm_client: Any):
        self.db_url = db_url
        self.llm_client = llm_client
        self.engine = create_engine(db_url)
        self.SessionLocal = sessionmaker(bind=self.engine)
        
        if HAS_APSCHEDULER:
            self.scheduler = AsyncIOScheduler()  # type: ignore
            # 启动调度器
            self.scheduler.start()
        else:
            self.scheduler = None
            logger.warning("APScheduler 未安装，唤醒功能受限。请运行: pip install apscheduler")
    
    def schedule_wakeup(self, 
                       symbol: str, 
                       scheduled_time: datetime, 
                       wake_reason: str = "", 
                       market_condition: str = "",
                       action_plan: str = "",
                       related_decision_id: Optional[str] = None,
                       session_info: Optional[Dict[str, Any]] = None) -> str:
        """
        调度唤醒任务
        
        Args:
            symbol: 交易标的
            scheduled_time: 预定唤醒时间
            wake_reason: 唤醒原因
            market_condition: 市场条件
            action_plan: 行动计划
            related_decision_id: 关联的决策ID
            session_info: 会话信息
            
        Returns:
            任务ID
        """
        task_id = f"wakeup_{uuid.uuid4().hex[:8]}"
        
        # 保存任务到数据库
        with self.SessionLocal() as session:
            task = WakeupTask(
                task_id=task_id,
                symbol=symbol,
                scheduled_time=scheduled_time,
                wake_reason=wake_reason,
                market_condition=market_condition,
                action_plan=action_plan,
                related_decision_id=related_decision_id,
                status='pending'  # type: ignore
            )
            
            if session_info:
                task.session_info = json.dumps(session_info)  # type: ignore
            
            session.add(task)
            session.commit()
        
        # 如果有调度器，则添加到调度器
        if self.scheduler:
            # 添加到调度器
            self.scheduler.add_job(  # type: ignore
                self._execute_wakeup,
                trigger=DateTrigger(run_date=scheduled_time),  # type: ignore
                id=task_id,
                kwargs={
                    'task_id': task_id,
                    'symbol': symbol
                }
            )
        else:
            # 如果没有调度器，可以通过外部机制定期检查
            logger.warning(f"APScheduler 未安装，任务 {task_id} 将通过外部机制调度")
        
        logger.info(f"已调度唤醒任务: {task_id}, 时间: {scheduled_time}, 标的: {symbol}")
        return task_id
    
    async def _execute_wakeup(self, task_id: str, symbol: str):
        """
        执行唤醒任务
        """
        logger.info(f"开始执行唤醒任务: {task_id}")
        
        # 更新任务状态为执行中
        with self.SessionLocal() as session:
            task = session.query(WakeupTask).filter(WakeupTask.task_id == task_id).first()
            if not task:
                logger.error(f"找不到唤醒任务: {task_id}")
                return
            
            # 更新状态
            task.status = 'executed'  # type: ignore
            session.commit()
        
        try:
            # 创建新的交易代理实例并启动分析
            agent = TradingAgent(
                llm_client=self.llm_client
            )
            
            # 启动交易分析（异步运行）
            async for event in agent.analyze_and_trade(symbol=symbol):
                logger.debug(f"Wakeup task {task_id} event: {event}")
            
            logger.info(f"唤醒任务执行完成: {task_id}")
            
        except Exception as e:
            logger.error(f"唤醒任务执行失败: {task_id}, 错误: {e}")
            
            # 更新任务状态为失败
            with self.SessionLocal() as session:
                task = session.query(WakeupTask).filter(WakeupTask.task_id == task_id).first()
                if task:
                    task.status = 'failed'  # type: ignore
                    session.commit()
    
    def cancel_wakeup(self, task_id: str) -> bool:
        """
        取消唤醒任务
        
        Args:
            task_id: 任务ID
            
        Returns:
            是否成功取消
        """
        try:
            # 从调度器中移除任务
            if self.scheduler:
                self.scheduler.remove_job(task_id)
            
            # 更新数据库中的任务状态
            with self.SessionLocal() as session:
                task = session.query(WakeupTask).filter(WakeupTask.task_id == task_id).first()
                if task:
                    task.status = 'cancelled'  # type: ignore
                    session.commit()
                    return True
                return False
        
        except Exception as e:
            logger.error(f"取消唤醒任务失败: {task_id}, 错误: {e}")
            return False
    
    def get_pending_tasks(self) -> list:
        """
        获取待执行的任务列表
        """
        with self.SessionLocal() as session:
            tasks = session.query(WakeupTask).filter(
                WakeupTask.status == 'pending',  # type: ignore
                WakeupTask.scheduled_time > datetime.now()
            ).order_by(WakeupTask.scheduled_time).all()  # type: ignore
            
            return [task.to_dict() for task in tasks]
    
    def shutdown(self):
        """关闭调度器"""
        if self.scheduler:
            self.scheduler.shutdown()