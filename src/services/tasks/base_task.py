"""
通用任务基类
定义任务的通用接口和属性
"""
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Optional, Dict, Any
from enum import Enum


class TaskStatus(Enum):
    """任务状态枚举"""
    PENDING = 'pending'  # 等待执行
    RUNNING = 'running'  # 执行中
    SUCCESS = 'success'  # 执行成功
    FAILED = 'failed'  # 执行失败
    STOPPED = 'stopped'  # 已停止


class BaseTask(ABC):
    """任务基类"""
    
    def __init__(
        self,
        task_id: str,
        task_type: str,
        name: str,
        description: str = '',
        interval: int = 3600,  # 执行间隔（秒）
        enabled: bool = True,
        extra_params: Optional[Dict[str, Any]] = None
    ):
        """
        初始化任务
        
        Args:
            task_id: 任务 ID
            task_type: 任务类型（如：news_collector, sentiment_analysis）
            name: 任务名称
            description: 任务描述
            interval: 执行间隔（秒），0 表示只执行一次
            enabled: 是否启用
            extra_params: 额外参数
        """
        self.task_id = task_id
        self.task_type = task_type
        self.name = name
        self.description = description
        self.interval = interval
        self.enabled = enabled
        self.extra_params = extra_params or {}
        
        # 任务状态
        self.status = TaskStatus.PENDING
        self.start_time: Optional[datetime] = None  # 当前执行开始时间
        self.next_run_time: Optional[datetime] = None  # 下次执行时间
        self.last_run_time: Optional[datetime] = None  # 上次执行时间
        self.last_result: Optional[Dict[str, Any]] = None  # 上次执行结果
        
        # 统计信息
        self.total_runs = 0
        self.success_runs = 0
        self.failed_runs = 0
    
    @abstractmethod
    async def execute(self) -> Dict[str, Any]:
        """
        执行任务（由子类实现）
        
        Returns:
            Dict: 执行结果
        """
        pass
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'task_id': self.task_id,
            'task_type': self.task_type,
            'name': self.name,
            'description': self.description,
            'interval': self.interval,
            'enabled': self.enabled,
            'status': self.status.value,
            'start_time': self.start_time.isoformat() if self.start_time else None,
            'next_run_time': self.next_run_time.isoformat() if self.next_run_time else None,
            'last_run_time': self.last_run_time.isoformat() if self.last_run_time else None,
            'total_runs': self.total_runs,
            'success_runs': self.success_runs,
            'failed_runs': self.failed_runs,
            'last_result': self.last_result,
            'extra_params': self.extra_params
        }
    
    def mark_running(self):
        """标记为运行中"""
        self.status = TaskStatus.RUNNING
        self.start_time = datetime.now()
        self.last_run_time = self.start_time
    
    def mark_success(self, result: Optional[Dict[str, Any]] = None):
        """标记为成功"""
        self.status = TaskStatus.PENDING
        self.start_time = None
        self.last_result = result
        self.total_runs += 1
        self.success_runs += 1
        
        # 计算下次执行时间
        if self.interval > 0:
            from datetime import timedelta
            self.next_run_time = datetime.now() + timedelta(seconds=self.interval)
        else:
            self.next_run_time = None
    
    def mark_failed(self, error: str):
        """标记为失败"""
        self.status = TaskStatus.FAILED
        self.start_time = None
        self.last_result = {'error': error}
        self.total_runs += 1
        self.failed_runs += 1
        
        # 计算下次执行时间
        if self.interval > 0:
            from datetime import timedelta
            self.next_run_time = datetime.now() + timedelta(seconds=self.interval)
        else:
            self.next_run_time = None
    
    def mark_stopped(self):
        """标记为停止"""
        self.status = TaskStatus.STOPPED
        self.start_time = None
        self.next_run_time = None
    
    def mark_pending(self):
        """标记为待执行"""
        self.status = TaskStatus.PENDING
        self.start_time = None
