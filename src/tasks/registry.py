# pyright: reportAttributeAccessIssue=false, reportAssignmentType=false, reportCallIssue=false, reportArgumentType=false
"""
任务注册表
提供任务工厂方法，用于创建不同类型的任务实例。
"""
from typing import Dict, Callable, Any
from .base_task import BaseTask, TaskType
from .sentiment_task import SentimentAnalysisTask
from .collector_task import CollectorTask
from .daily_report_task import DailyReportTask
from src.monitor.logger import services_logger


class TaskRegistry:
    """任务注册表（仅保留工厂方法）"""

    def __init__(self):
        self._task_factories: Dict[TaskType, Callable] = {}

        self.register_factory(TaskType.SENTIMENT, self._create_sentiment_task)
        self.register_factory(TaskType.COLLECTOR, self._create_collector_task)
        self.register_factory(TaskType.CUSTOM, self._create_daily_report_task)

    def register_factory(self, task_type: TaskType, factory: Callable):
        """注册任务工厂"""
        self._task_factories[task_type] = factory
        services_logger.debug(f"已注册任务工厂：{task_type.value}")

    def _create_sentiment_task(self, task_id: int, name: str, config_data: Dict[str, Any], enabled: bool) -> BaseTask:
        return SentimentAnalysisTask(task_id, name, config_data, enabled)

    def _create_collector_task(self, task_id: int, name: str, config_data: Dict[str, Any], enabled: bool) -> BaseTask:
        return CollectorTask(task_id, name, config_data, enabled)

    def _create_daily_report_task(self, task_id: int, name: str, config_data: Dict[str, Any], enabled: bool) -> BaseTask:
        return DailyReportTask(task_id, name, config_data, enabled)


# 全局任务注册表实例
task_registry = TaskRegistry()
