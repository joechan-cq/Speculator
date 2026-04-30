"""
Redis 任务队列管理（重构版 - SQLAlchemy ORM）

使用 Redis Set 管理已启用的任务，用于前端任务队列展示。
"""
import json
from typing import List, Dict, Set
from sqlalchemy import text, or_
from src.monitor.logger import services_logger
from src.storage.redis_client import get_redis_client
from src.storage.sqlalchemy_db import SQLAlchemyDatabase


class RedisTaskQueue:
    """Redis 任务队列管理"""
    
    def __init__(self):
        """
        初始化 Redis 连接
        """
        self.redis_client = get_redis_client(db=2)
        self.queue_key = "task:queue"
    
    def add_task(self, task_id: int, task_type: str) -> bool:
        """
        添加已启用的任务到队列
        
        Args:
            task_id: 任务 ID
            task_type: 任务类型（sentiment/collector/daily_report）
        
        Returns:
            是否成功
        """
        try:
            member = f"{task_type}:{task_id}"
            self.redis_client.sadd(self.queue_key, member)
            services_logger.info(f"任务已添加到队列：{member}")
            return True
        except Exception as e:
            services_logger.error(f"添加任务到队列失败：{e}")
            return False
    
    def remove_task(self, task_id: int, task_type: str) -> bool:
        """
        从队列移除任务
        
        Args:
            task_id: 任务 ID
            task_type: 任务类型
        
        Returns:
            是否成功
        """
        try:
            member = f"{task_type}:{task_id}"
            self.redis_client.srem(self.queue_key, member)
            services_logger.info(f"任务已从队列移除：{member}")
            return True
        except Exception as e:
            services_logger.error(f"从队列移除任务失败：{e}")
            return False
    
    def get_all_tasks(self) -> List[Dict[str, any]]:
        """
        获取所有已启用的任务
        
        Returns:
            任务列表，每个任务包含 task_id 和 task_type
        """
        try:
            members = self.redis_client.smembers(self.queue_key)
            tasks = []
            for member in members:
                if ':' in member:
                    task_type, task_id_str = member.split(':', 1)
                    tasks.append({
                        'task_id': int(task_id_str),
                        'task_type': task_type
                    })
            return tasks
        except Exception as e:
            services_logger.error(f"获取任务队列失败：{e}")
            return []
    
    def has_task(self, task_id: int, task_type: str) -> bool:
        """
        检查任务是否在队列中
        
        Args:
            task_id: 任务 ID
            task_type: 任务类型
        
        Returns:
            是否存在
        """
        try:
            member = f"{task_type}:{task_id}"
            return self.redis_client.sismember(self.queue_key, member) == 1
        except Exception as e:
            services_logger.error(f"检查任务是否存在失败：{e}")
            return False
    
    def clear(self) -> bool:
        """
        清空任务队列
        
        Returns:
            是否成功
        """
        try:
            self.redis_client.delete(self.queue_key)
            services_logger.info("任务队列已清空")
            return True
        except Exception as e:
            services_logger.error(f"清空任务队列失败：{e}")
            return False
    
    def sync_from_configs(self) -> Dict[str, Dict[str, int]]:
        """
        从所有任务配置表同步已启用任务到队列（使用 SQLAlchemy ORM）
        
        用于系统初始化时重建队列。
        
        Returns:
            同步结果统计
        """
        from config import get_config
        from src.storage.task import SentimentTaskConfig, CollectorTaskConfig, DailyReportConfig
        
        config = get_config()
        result = {
            'sentiment': {'added': 0, 'removed': 0},
            'collector': {'added': 0, 'removed': 0},
            'daily_report': {'added': 0, 'removed': 0}
        }
        
        try:
            db = SQLAlchemyDatabase(config.database.path)
            
            # 获取当前队列中的任务
            current_members = self.redis_client.smembers(self.queue_key)
            current_tasks = set()
            for member in current_members:
                if ':' in member:
                    task_type, task_id_str = member.split(':', 1)
                    current_tasks.add((task_type, int(task_id_str)))
            
            with db.session_scope() as session:
                # 1. 同步情绪分析任务
                sentiment_ids = {
                    task.id for task in session.query(SentimentTaskConfig.id).filter(
                        SentimentTaskConfig.enabled == True,
                        or_(
                            SentimentTaskConfig.is_deleted == False,
                            SentimentTaskConfig.is_deleted.is_(None)
                        )
                    ).all()
                }
                
                # 添加新增的
                for task_id in sentiment_ids:
                    if ('sentiment', task_id) not in current_tasks:
                        self.add_task(task_id, 'sentiment')
                        result['sentiment']['added'] += 1
                
                # 移除已禁用的
                for task_type, task_id in list(current_tasks):
                    if task_type == 'sentiment' and task_id not in sentiment_ids:
                        self.remove_task(task_id, 'sentiment')
                        result['sentiment']['removed'] += 1
                
                # 2. 同步采集任务
                collector_ids = {
                    task.id for task in session.query(CollectorTaskConfig.id).filter(
                        CollectorTaskConfig.enabled == True,
                        or_(
                            CollectorTaskConfig.is_deleted == False,
                            CollectorTaskConfig.is_deleted.is_(None)
                        )
                    ).all()
                }
                
                for task_id in collector_ids:
                    if ('collector', task_id) not in current_tasks:
                        self.add_task(task_id, 'collector')
                        result['collector']['added'] += 1
                
                for task_type, task_id in list(current_tasks):
                    if task_type == 'collector' and task_id not in collector_ids:
                        self.remove_task(task_id, 'collector')
                        result['collector']['removed'] += 1
                
                # 3. 同步日报任务
                daily_report_ids = {
                    task.id for task in session.query(DailyReportConfig.id).filter(
                        DailyReportConfig.enabled == True
                    ).all()
                }
                
                for task_id in daily_report_ids:
                    if ('daily_report', task_id) not in current_tasks:
                        self.add_task(task_id, 'daily_report')
                        result['daily_report']['added'] += 1
                
                for task_type, task_id in list(current_tasks):
                    if task_type == 'daily_report' and task_id not in daily_report_ids:
                        self.remove_task(task_id, 'daily_report')
                        result['daily_report']['removed'] += 1
            
            services_logger.info(f"任务队列同步完成：{result}")
            return result
            
        except Exception as e:
            services_logger.error(f"同步任务队列失败：{e}")
            import traceback
            traceback.print_exc()
            return result


# 全局单例
redis_task_queue = RedisTaskQueue()
