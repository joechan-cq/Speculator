"""
简单任务调度器
定期检查并执行到期的任务
"""
import asyncio
from datetime import datetime, timedelta
from typing import Dict, List
import logging

from src.services.tasks.registry import task_registry
from src.services.tasks.base_task import TaskStatus

logger = logging.getLogger(__name__)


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
        print(f"✅ 任务调度器已启动（检查间隔：{self.check_interval}秒）")
        logger.info(f"✅ 任务调度器已启动（检查间隔：{self.check_interval}秒）")
    
    async def stop(self):
        """停止调度器"""
        self.running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        logger.info("🛑 任务调度器已停止")
    
    async def _run(self):
        """调度器主循环"""
        while self.running:
            try:
                await self._check_and_execute_tasks()
                await asyncio.sleep(self.check_interval)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"❌ 调度器执行出错：{e}")
                await asyncio.sleep(self.check_interval)
    
    async def _check_and_execute_tasks(self):
        """检查并执行到期的任务"""
        now = datetime.now()
        
        # 获取所有启用的待执行任务
        all_tasks = task_registry.get_all_tasks()
        
        for task in all_tasks:
            if not task.enabled:
                continue
            
            if task.status == TaskStatus.RUNNING:
                # 任务正在执行，跳过
                continue
            
            # 检查是否到执行时间
            if task.next_run_time and task.next_run_time <= now:
                logger.info(f"🚀 任务 {task.name} 到期，开始执行")
                # 异步执行任务
                asyncio.create_task(self._execute_task(task))
    
    async def _execute_task(self, task):
        """执行单个任务"""
        try:
            await task.execute()
            logger.info(f"✅ 任务 {task.name} 执行完成")
        except Exception as e:
            logger.error(f"❌ 任务 {task.name} 执行失败：{e}")


# 全局调度器实例
scheduler = SimpleTaskScheduler(check_interval=10)
