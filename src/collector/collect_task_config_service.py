"""
任务配置管理服务
"""
from datetime import datetime
from typing import List, Optional, Dict, Any, Type
from sqlalchemy import select
from croniter import croniter

from src.storage.task import CollectorTaskConfig
from src.storage.sqlalchemy_db import get_database
from config import get_config


class TaskConfigService:
    """任务配置管理服务"""
    
    def __init__(self):
        """
        初始化服务
        
        Args:
            db_path: 数据库路径
        """
        config = get_config()
        self.db = get_database(config.database.path)
        self._init_tables()
    
    @staticmethod
    def calculate_next_run(cron_expression: str, base_time: datetime | None = None) -> Optional[datetime]:
        """
        根据 Cron 表达式计算下次执行时间
        
        Args:
            cron_expression: Cron 表达式
            base_time: 基准时间，默认当前时间
            
        Returns:
            下次执行时间，无法解析时返回 None
        """
        if not cron_expression:
            return None
        
        try:
            base = base_time or datetime.now()
            cron = croniter(cron_expression, base)
            return cron.get_next(datetime)
        except Exception:
            return None
    
    def _init_tables(self):
        """初始化表结构"""
        self.db.init_tables()
    
    def create_task(self, task_data: Dict[str, Any]) -> CollectorTaskConfig:
        """
        创建任务配置
        
        Args:
            task_data: 任务数据
            
        Returns:
            CollectorTaskConfig: 创建的任务配置
        """
        with self.db.session_scope() as session:
            task = CollectorTaskConfig(**task_data)
            session.add(task)
            session.commit()
            session.refresh(task)
            # 在 session 内返回前，确保所有属性都已加载
            session.expunge(task)
            return task
    
    def update_task(self, task_id: int, update_data: Dict[str, Any]) -> Optional[CollectorTaskConfig]:
        """
        更新任务配置
        
        Args:
            task_id: 任务 ID
            update_data: 更新数据
            
        Returns:
            CollectorTaskConfig: 更新后的任务配置，不存在则返回 None
        """
        with self.db.session_scope() as session:
            task = session.query(CollectorTaskConfig).filter(CollectorTaskConfig.id == task_id).first()
            if not task:
                return None
            
            for key, value in update_data.items():
                if hasattr(task, key):
                    setattr(task, key, value)
            
            session.commit()
            session.refresh(task)
            session.expunge(task)
            return task
    
    def delete_task(self, task_id: int) -> bool:
        """
        删除任务配置
        
        Args:
            task_id: 任务 ID
            
        Returns:
            bool: 是否删除成功
        """
        with self.db.session_scope() as session:
            task = session.query(CollectorTaskConfig).filter(CollectorTaskConfig.id == task_id).first()
            if not task:
                return False
            
            session.delete(task)
            session.commit()
            return True
    
    def get_task(self, task_id: int) -> Optional[CollectorTaskConfig]:
        """
        获取任务配置
        
        Args:
            task_id: 任务 ID
            
        Returns:
            CollectorTaskConfig: 任务配置，不存在则返回 None
        """
        session = self.db.get_session()
        return session.query(CollectorTaskConfig).filter(CollectorTaskConfig.id == task_id).first()
    
    def get_all_tasks(self, enabled_only: bool = False) -> List[CollectorTaskConfig]:
        """
        获取所有任务配置
        
        Args:
            enabled_only: 是否只获取启用的任务
            
        Returns:
            List[CollectorTaskConfig]: 任务配置列表
        """
        session = self.db.get_session()
        query = select(CollectorTaskConfig)
        if enabled_only:
            query = query.where(CollectorTaskConfig.enabled == True)
        return list(session.execute(query).scalars().all())
    
    def list_tasks(self, enabled_only: bool = False) -> List[Dict[str, Any]]:
        """
        获取任务配置列表（字典格式）
        
        Args:
            enabled_only: 是否只获取启用的任务
            
        Returns:
            List[Dict]: 任务配置字典列表
        """
        tasks = self.get_all_tasks(enabled_only=enabled_only)
        return [task.to_dict() for task in tasks]
    
    def get_tasks_by_type(self, task_type: str) -> List[CollectorTaskConfig]:
        """
        按类型获取任务
        
        Args:
            task_type: 任务类型（stock/sector/market）
            
        Returns:
            List[CollectorTaskConfig]: 任务配置列表
        """
        session = self.db.get_session()
        return session.query(CollectorTaskConfig).filter(CollectorTaskConfig.task_type == task_type).all()
    
    def enable_task(self, task_id: int) -> Optional[CollectorTaskConfig]:
        """启用任务"""
        return self.update_task(task_id, {'enabled': True})
    
    def disable_task(self, task_id: int) -> Optional[CollectorTaskConfig]:
        """禁用任务"""
        return self.update_task(task_id, {'enabled': False, 'is_running': False})
    
    def start_task(self, task_id: int) -> Optional[CollectorTaskConfig]:
        """标记任务为运行中"""
        return self.update_task(task_id, {'is_running': True})
    
    def stop_task(self, task_id: int) -> Optional[CollectorTaskConfig]:
        """标记任务为停止"""
        return self.update_task(task_id, {'is_running': False})
    
    def update_task_stats(self, task_id: int, success: bool, news_count: int = 0) -> Optional[CollectorTaskConfig]:
        """
        更新任务统计信息
        
        Args:
            task_id: 任务 ID
            success: 是否成功
            news_count: 采集的新闻数量
            
        Returns:
            CollectorTaskConfig: 更新后的任务配置
        """
        with self.db.session_scope() as session:
            task = session.query(CollectorTaskConfig).filter(CollectorTaskConfig.id == task_id).first()
            if not task:
                return None
            
            # 使用 SQLAlchemy 的增量更新方式
            task.total_runs = (task.total_runs or 0) + 1  # type: ignore[assignment]
            if success:
                task.success_runs = (task.success_runs or 0) + 1  # type: ignore[assignment]
                task.total_collected = (task.total_collected or 0) + news_count  # type: ignore[assignment]
            else:
                task.failed_runs = (task.failed_runs or 0) + 1  # type: ignore[assignment]
            
            task.last_run = datetime.now()  # type: ignore[assignment]
            # 根据 Cron 表达式计算下次执行时间
            # 需要将 Column 类型转换为 str
            cron_expr = str(task.cron_expression) if task.cron_expression is not None else None
            task.next_run = self.calculate_next_run(cron_expr) if cron_expr else None  # type: ignore[assignment]
            
            session.commit()
            session.refresh(task)
            session.expunge(task)
            return task
    
    def get_running_tasks(self) -> List[CollectorTaskConfig]:
        """获取所有运行中的任务"""
        session = self.db.get_session()
        return session.query(CollectorTaskConfig).filter(
            CollectorTaskConfig.enabled == True,
            CollectorTaskConfig.is_running == True
        ).all()
    
    def get_due_tasks(self) -> List[CollectorTaskConfig]:
        """获取需要执行的任务（下次运行时间已到）"""
        now = datetime.now()
        session = self.db.get_session()
        return session.query(CollectorTaskConfig).filter(
            CollectorTaskConfig.enabled == True,
            CollectorTaskConfig.is_running == True,
            (CollectorTaskConfig.next_run == None) | (CollectorTaskConfig.next_run <= now)
        ).all()
    
    def close(self):
        """释放当前线程的 scoped_session（不 dispose 共享的单例引擎）"""
        self.db.SessionLocal.remove()
    
    def __enter__(self) -> 'TaskConfigService':
        """上下文管理器入口"""
        return self
    
    def __exit__(self, exc_type: Optional[Type[BaseException]], exc_val: Optional[BaseException], exc_tb: Optional[Any]) -> None:
        """上下文管理器出口"""
        self.close()
