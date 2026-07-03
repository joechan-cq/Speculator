"""
通用任务基类
所有具体任务（新闻采集、情绪分析等）都应该继承此类
"""
from abc import ABC, abstractmethod
from datetime import datetime
from enum import Enum
from typing import Dict, Any, Optional
import json
import redis
from croniter import croniter
from src.monitor.logger import services_logger


class TaskType(str, Enum):
    """任务类型枚举"""
    COLLECTOR = "collector"      # 新闻采集
    SENTIMENT = "sentiment"      # 情绪分析
    DAILY_REPORT = "daily_report"  # 日报生成
    PREDICTOR = "predictor"      # 预测
    CUSTOM = "custom"            # 自定义


class TaskStatus(str, Enum):
    """任务状态枚举"""
    PENDING = "pending"  # 等待中
    RUNNING = "running"  # 运行中
    SUCCESS = "success"  # 成功
    FAILED = "failed"  # 失败


class BaseTask(ABC):
    """任务基类"""
    
    def __init__(
        self,
        task_id: int,
        name: str,
        task_type: TaskType,
        config: Dict[str, Any],
        enabled: bool = True
    ):
        self.task_id = task_id
        self.name = name
        self.task_type = task_type
        self.config = config
        self.enabled = enabled
        self.status = TaskStatus.PENDING
        self.next_run: Optional[datetime] = None
        self.last_run_time: Optional[datetime] = None
        self.total_runs = 0
        self.success_runs = 0
        self.failed_runs = 0
        self.cron_expression: Optional[str] = None  # Cron 表达式，用于定时任务
        self._cancel_flag = False  # 取消标志
        self._asyncio_task = None  # asyncio.Task 引用
    
    @abstractmethod
    async def execute(self) -> Dict[str, Any]:
        """
        执行任务（由子类实现）
        
        Returns:
            dict: 执行结果
        """
        pass
    
    def update_status(self, status: TaskStatus, **kwargs):
        """更新任务状态并同步到 Redis"""
        self.status = status
        self._sync_to_redis(**kwargs)
    
    def _sync_to_redis(self, **kwargs):
        """同步任务状态到 Redis"""
        try:
            import os
            from src.storage.redis_client import get_redis_client
            redis_client = get_redis_client(db=2)
            
            status_data = {
                'task_id': self.task_id,
                'task_type': self.task_type.value,
                'name': self.name,
                'status': self.status.value,
                'pid': os.getpid(),  # 记录进程 PID
                'updated_at': datetime.now().isoformat(),
                **kwargs
            }
            
            # 存储到 Redis（key 含 task_type 防止不同类型的同 ID 互相覆盖）
            key = f"task:status:{self.task_type.value}:{self.task_id}"
            redis_client.setex(
                key,
                3600,  # 1 小时后过期
                json.dumps(status_data, ensure_ascii=False, default=str)
            )
            
            # 发布状态更新事件（WebSocket 会订阅）
            redis_client.publish(
                'task_status_updates',
                json.dumps(status_data, ensure_ascii=False, default=str)
            )
            
            services_logger.debug(f"任务 {self.name} 状态已同步：{self.status.value}")
            
        except Exception as e:
            services_logger.error(f"同步任务状态到 Redis 失败：{e}")
    
    def __repr__(self):
        return f"{self.task_type.value}:{self.name}(id={self.task_id})"
    
    def mark_stopped(self):
        """标记任务为停止状态"""
        self.status = TaskStatus.PENDING
    
    def cancel(self):
        """取消正在执行的任务"""
        self._cancel_flag = True
        services_logger.debug(f"任务 {self.name} 已标记为取消")

        # 如果有 asyncio.Task 引用，尝试取消
        if self._asyncio_task and not self._asyncio_task.done():
            self._asyncio_task.cancel()
            services_logger.debug(f"任务 {self.name} asyncio.Task 已取消")
    
    def is_cancelled(self) -> bool:
        """检查任务是否被取消"""
        return self._cancel_flag
    
    def reset_cancel_flag(self):
        """重置取消标志（在任务开始前调用）"""
        self._cancel_flag = False
    
    def calculate_next_run_time(self, base_time: Optional[datetime] = None) -> Optional[datetime]:
        """
        根据 Cron 表达式计算下次执行时间
        
        Args:
            base_time: 基准时间，默认为当前时间
        
        Returns:
            下次执行时间，如果没有设置 cron_expression 则返回 None
        """
        if not self.cron_expression:
            return None
        
        try:
            if base_time is None:
                base_time = datetime.now()
            
            cron = croniter(self.cron_expression, base_time)
            next_time = cron.get_next(datetime)
            return next_time
        except Exception as e:
            services_logger.error(f"计算下次执行时间失败（{self.name}）：{e}")
            return None
    
    def to_dict(self) -> Dict[str, Any]:
        """将任务转换为字典"""
        return {
            'task_id': self.task_id,
            'name': self.name,
            'task_type': self.task_type.value,
            'status': self.status.value,
            'enabled': self.enabled,
            'cron_expression': self.cron_expression,  # Cron 表达式
            'next_run': self.next_run.isoformat() if self.next_run else None,
            'last_run_time': self.last_run_time.isoformat() if self.last_run_time else None,
            'total_runs': self.total_runs,
            'success_runs': self.success_runs,
            'failed_runs': self.failed_runs,
            'config': self.config
        }
