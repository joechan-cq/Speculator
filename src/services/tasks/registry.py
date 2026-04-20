"""
任务注册中心
管理所有类型的任务实例
"""
from typing import Dict, List, Optional, Type
from datetime import datetime
from src.services.tasks.base_task import BaseTask, TaskStatus


class TaskRegistry:
    """任务注册中心（单例模式）"""
    
    _instance: Optional['TaskRegistry'] = None
    _tasks: Dict[str, BaseTask] = {}
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def register(self, task: BaseTask):
        """
        注册任务
        
        Args:
            task: 任务实例
        """
        self._tasks[task.task_id] = task
    
    def unregister(self, task_id: str):
        """
        注销任务
        
        Args:
            task_id: 任务 ID
        """
        if task_id in self._tasks:
            del self._tasks[task_id]
    
    def get_task(self, task_id: str) -> Optional[BaseTask]:
        """
        获取任务
        
        Args:
            task_id: 任务 ID
            
        Returns:
            BaseTask: 任务实例
        """
        return self._tasks.get(task_id)
    
    def get_all_tasks(self) -> List[BaseTask]:
        """获取所有任务"""
        return list(self._tasks.values())
    
    def get_running_tasks(self) -> List[BaseTask]:
        """获取正在执行的任务"""
        return [
            task for task in self._tasks.values()
            if task.status == TaskStatus.RUNNING
        ]
    
    def get_pending_tasks(self) -> List[BaseTask]:
        """获取待执行的任务（已启用且有下次执行时间）"""
        return [
            task for task in self._tasks.values()
            if task.enabled and task.status == TaskStatus.PENDING and task.next_run_time is not None
        ]
    
    def get_tasks_for_display(self) -> List[BaseTask]:
        """
        获取用于展示的任务列表
        
        规则：
        1. 正在执行的任务：显示当前执行的任务
        2. 待执行的任务：每种类型只显示下一个要执行的任务
        3. 按时间排序：正在执行的任务优先，然后是待执行的任务
        
        Returns:
            List[BaseTask]: 用于展示的任务列表
        """
        result = []
        
        # 1. 添加正在执行的任务
        running_tasks = self.get_running_tasks()
        result.extend(running_tasks)
        
        # 2. 按类型分组待执行的任务
        pending_by_type: Dict[str, List[BaseTask]] = {}
        for task in self.get_pending_tasks():
            task_type = task.task_type
            if task_type not in pending_by_type:
                pending_by_type[task_type] = []
            pending_by_type[task_type].append(task)
        
        # 3. 每种类型只取最近的一个
        for task_type, tasks in pending_by_type.items():
            # 按下次执行时间排序，取最早的
            tasks.sort(key=lambda t: t.next_run_time or datetime.max)
            if tasks:
                result.append(tasks[0])
        
        # 4. 按时间排序
        def sort_key(task):
            if task.status == TaskStatus.RUNNING:
                # 正在执行的任务按开始时间排序
                return (0, task.start_time or datetime.max)
            else:
                # 待执行的任务按下次执行时间排序
                return (1, task.next_run_time or datetime.max)
        
        result.sort(key=sort_key)
        
        return result
    
    def clear(self):
        """清空所有任务"""
        self._tasks.clear()


# 全局任务注册中心实例
task_registry = TaskRegistry()
