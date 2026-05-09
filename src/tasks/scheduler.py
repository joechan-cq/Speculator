"""
简单任务调度器
定期检查任务到期时间，通过 Celery 提交执行
"""
import asyncio
import json
from datetime import datetime
from typing import Optional, cast

from .registry import task_registry
from src.storage.redis_client import get_redis_client
from src.monitor.logger import services_logger

# Redis 连接
redis_client = get_redis_client(db=2)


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
        self._task: Optional[asyncio.Task] = None
    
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
    
    def _is_task_running(self, task_id: int) -> bool:
        """检查任务是否正在运行（从 Redis 读取）"""
        try:
            # 使用与采集任务调度器一致的 key 格式
            redis_key = f"task:config:status:{task_id}"
            redis_data = redis_client.get(redis_key)
            if redis_data:
                # 使用 cast 告诉类型检查器 Redis 返回的是字符串
                redis_data_str = cast(str, redis_data)
                status_info = json.loads(redis_data_str)
                # 只有 status 为 'running' 时才认为任务正在运行
                return status_info.get('status') == 'running'
        except Exception:
            pass
        return False
    
    async def _check_and_execute_tasks(self):
        """检查并执行到期的任务"""
        now = datetime.now()
        
        # 从注册表获取所有启用的任务
        all_tasks = task_registry.get_enabled_tasks()
        
        for task in all_tasks:
            # 跳过没有设置 Cron 表达式的任务（手动执行）
            if not task.cron_expression:
                continue
            
            # 检查是否到执行时间
            if not task.next_run or task.next_run > now:
                continue
            
            # 从 Redis 检查是否正在运行
            if self._is_task_running(task.task_id):
                continue
            
            # 提交到 Celery
            self._submit_to_celery(task)
    
    def _submit_to_celery(self, task):
        """将任务提交到 Celery"""
        try:
            if task.task_type.value == 'sentiment':
                from src.sentiment.sentiment_task_scheduler import execute_sentiment_task
                # 使用 cast 告诉类型检查器这是 Celery Task 对象
                task_cls = cast(type, execute_sentiment_task)
                celery_task = task_cls.apply_async(
                    args=[
                        task.task_id,
                        task.name,
                        task.time_range_hours,
                        task.batch_size,
                        task.cron_expression
                    ],
                    queue='sentiment'
                )
                services_logger.info(
                    f"调度器提交情绪分析任务到 Celery：{task.name} "
                    f"(ID: {task.task_id}), Celery Task ID: {celery_task.id}"
                )
            
            elif task.task_type.value == 'collector':
                from src.collector.collect_task_scheduler import run_task_by_config
                run_task_by_config(task)
                services_logger.info(
                    f"调度器提交采集任务到 Celery：{task.name} (ID: {task.task_id})"
                )
            
            else:
                services_logger.warning(f"未知的任务类型：{task.task_type.value}")
        
        except Exception as e:
            services_logger.error(f"提交任务到 Celery 失败：{task.name} - {e}")


# 全局调度器实例
scheduler = SimpleTaskScheduler(check_interval=10)
