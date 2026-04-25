"""
简单任务调度器
定期检查并执行到期的任务
"""
import asyncio
from datetime import datetime, timedelta
from typing import Dict, List

from .registry import task_registry
from .base_task import TaskStatus
from src.monitor.logger import services_logger


class SimpleTaskScheduler:
    """简单任务调度器"""
    
    def __init__(self, check_interval: int = 10):
        """
        初始化调度器
        
        Args:
            check_interval: 检查间隔（秒）
        """
        self.check_interval = check_interval
        self.running = False
        self._task: asyncio.Task = None
    
    async def start(self):
        """启动调度器"""
        self.running = True
        self._task = asyncio.create_task(self._run())
        services_logger.info(f"任务调度器已启动（检查间隔：{self.check_interval}秒）")
    
    async def stop(self):
        """停止调度器"""
        self.running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        services_logger.info("任务调度器已停止")
    
    async def _run(self):
        """调度器主循环"""
        while self.running:
            try:
                await self._check_and_execute_tasks()
                await asyncio.sleep(self.check_interval)
            except asyncio.CancelledError:
                break
            except Exception as e:
                services_logger.error(f"调度器执行出错：{e}")
                await asyncio.sleep(self.check_interval)
    
    async def _check_and_execute_tasks(self):
        """检查并执行到期的任务"""
        now = datetime.now()
        
        # 从注册表获取所有启用的任务（包括采集和情绪分析）
        all_tasks = task_registry.get_enabled_tasks()
        
        for task in all_tasks:
            if task.status == TaskStatus.RUNNING:
                # 任务正在执行，跳过
                continue
            
            # 跳过没有设置调度间隔的任务（手动执行）
            if not task.schedule_interval or task.schedule_interval <= 0:
                continue
            
            # 检查是否到执行时间（如果有设置 next_run_time）
            if task.next_run_time and task.next_run_time <= now:
                services_logger.info(f"任务 {task.name} 到期，开始执行")
                # 异步执行任务
                asyncio.create_task(self._execute_task(task))
    
    async def _execute_task(self, task):
        """执行单个任务"""
        try:
            await task.execute()
            services_logger.info(f"任务 {task.name} 执行完成")
            
            # 更新下次执行时间
            if task.schedule_interval and task.schedule_interval > 0:
                task.next_run_time = datetime.now() + timedelta(seconds=task.schedule_interval)
        except Exception as e:
            services_logger.error(f"任务 {task.name} 执行失败：{e}")


# 全局调度器实例
scheduler = SimpleTaskScheduler(check_interval=10)
