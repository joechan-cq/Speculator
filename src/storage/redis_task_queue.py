"""
Redis 任务队列管理（重构版 - SQLAlchemy ORM）

使用 Redis Set 管理已启用的任务，用于前端任务队列展示。
"""
import json
from typing import List, Dict, Any, cast
from sqlalchemy import or_
from src.monitor.logger import services_logger
from src.storage.redis_client import get_redis_client
from src.storage.sqlalchemy_db import get_database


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
            services_logger.debug(f"任务已添加到队列：{member}")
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
            services_logger.debug(f"任务已从队列移除：{member}")
            return True
        except Exception as e:
            services_logger.error(f"从队列移除任务失败：{e}")
            return False
    
    def get_all_tasks(self) -> List[Dict[str, Any]]:
        """
        获取所有已启用的任务
        
        Returns:
            任务列表，每个任务包含 task_id 和 task_type
        """
        try:
            # smembers 返回 Set，但类型定义是 Union[Awaitable[Set], Set]
            members = cast(set, self.redis_client.smembers(self.queue_key))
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
            services_logger.debug("任务队列已清空")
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
            db = get_database(config.database.path)
            
            # 获取当前队列中的任务
            current_members = cast(set, self.redis_client.smembers(self.queue_key))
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
            
            # 4. 清理所有已禁用任务的 Redis 状态（防止残留 running 状态）
            self._cleanup_stale_task_status(db, sentiment_ids, collector_ids, daily_report_ids)
            
            services_logger.debug(f"任务队列同步完成：{result}")
            return result
            
        except Exception as e:
            services_logger.error(f"同步任务队列失败：{e}")
            import traceback
            traceback.print_exc()
            return result
    
    def _cleanup_stale_task_status(self, db, active_sentiment_ids: set, active_collector_ids: set, active_daily_report_ids: set):
        """
        清理所有已禁用/不存在任务的 Redis 状态
        
        防止任务被强制退出后 Redis 中仍保留 running 状态
        
        Args:
            db: 数据库实例
            active_sentiment_ids: 启用的情绪分析任务 ID 集合
            active_collector_ids: 启用的采集任务 ID 集合
            active_daily_report_ids: 启用的日报任务 ID 集合
        """
        try:
            from src.storage.task import SentimentTaskConfig, CollectorTaskConfig, DailyReportConfig
            
            with db.session_scope() as session:
                # 获取所有已禁用的任务 ID
                disabled_sentiment_ids = {
                    task.id for task in session.query(SentimentTaskConfig.id).filter(
                        SentimentTaskConfig.enabled == False
                    ).all()
                }
                disabled_collector_ids = {
                    task.id for task in session.query(CollectorTaskConfig.id).filter(
                        CollectorTaskConfig.enabled == False
                    ).all()
                }
                disabled_daily_report_ids = {
                    task.id for task in session.query(DailyReportConfig.id).filter(
                        DailyReportConfig.enabled == False
                    ).all()
                }
            
            # 清理已禁用任务的状态
            for task_id in disabled_sentiment_ids:
                redis_key = f"task:status:{task_id}"
                if self.redis_client.exists(redis_key):
                    self.redis_client.delete(redis_key)
                    services_logger.debug(f"清理残留任务状态：{redis_key}")
            
            for task_id in disabled_collector_ids:
                redis_key = f"task:status:{task_id}"
                if self.redis_client.exists(redis_key):
                    self.redis_client.delete(redis_key)
                    services_logger.debug(f"清理残留任务状态：{redis_key}")
            
            for task_id in disabled_daily_report_ids:
                redis_key = f"task:status:{task_id}"
                if self.redis_client.exists(redis_key):
                    self.redis_client.delete(redis_key)
                    services_logger.debug(f"清理残留任务状态：{redis_key}")
            
            # 清理不存在任务的状态（数据库中被删除的任务）
            all_task_keys = cast(list, self.redis_client.keys("task:status:*"))
            for key in all_task_keys:
                key_str = key.decode('utf-8') if isinstance(key, bytes) else key
                # 提取任务 ID
                parts = key_str.split(':')
                if len(parts) == 3:
                    try:
                        task_id = int(parts[2])
                        task_type = parts[1]
                        
                        # 检查该任务是否还存在
                        if task_type == 'sentiment' and task_id not in active_sentiment_ids and task_id not in disabled_sentiment_ids:
                            self.redis_client.delete(key)
                            services_logger.debug(f"清理不存在任务状态：{key_str}")
                        elif task_type == 'collector' and task_id not in active_collector_ids and task_id not in disabled_collector_ids:
                            self.redis_client.delete(key)
                            services_logger.debug(f"清理不存在任务状态：{key_str}")
                        elif task_type == 'daily_report' and task_id not in active_daily_report_ids and task_id not in disabled_daily_report_ids:
                            self.redis_client.delete(key)
                            services_logger.debug(f"清理不存在任务状态：{key_str}")
                    except (ValueError, IndexError):
                        continue
            
            # 检查 running 状态的任务，验证进程是否真的存在
            self._verify_running_tasks()
            
            services_logger.debug("已完成残留任务状态清理")
            
        except Exception as e:
            services_logger.error(f"清理残留任务状态失败：{e}")
    
    def _verify_running_tasks(self):
        """
        验证所有 running 状态的任务，检查对应进程是否真的存在
        
        如果进程不存在，说明是残留状态，需要清理
        """
        try:
            import psutil
            
            all_task_keys = cast(list, self.redis_client.keys("task:status:*"))
            for key in all_task_keys:
                key_str = key.decode('utf-8') if isinstance(key, bytes) else key
                
                try:
                    redis_data = cast(str, self.redis_client.get(key))
                    if not redis_data:
                        continue
                    
                    status_info = json.loads(redis_data)
                    
                    # 只检查 running 状态的任务
                    if status_info.get('status') != 'running':
                        continue
                    
                    # 获取进程 ID
                    pid = status_info.get('pid')
                    if not pid:
                        # 没有进程 ID，可能是旧数据，清理
                        self.redis_client.delete(key)
                        services_logger.warning(f"清理无进程 ID 的 running 状态：{key_str}")
                        continue
                    
                    # 检查进程是否存在
                    pid = int(pid)
                    if not psutil.pid_exists(pid):
                        # 进程不存在，清理残留状态
                        self.redis_client.delete(key)
                        services_logger.warning(f"清理进程不存在的 running 状态：{key_str} (PID={pid})")
                    else:
                        # 进程存在，验证是否是当前 Python 进程的子进程
                        try:
                            process = psutil.Process(pid)
                            # 检查是否是 Python 进程
                            if 'python' not in process.name().lower():
                                self.redis_client.delete(key)
                                services_logger.warning(f"清理非 Python 进程的 running 状态：{key_str} (PID={pid})")
                            else:
                                services_logger.debug(f"验证通过：任务正在运行 {key_str} (PID={pid})")
                        except (psutil.NoSuchProcess, psutil.AccessDenied):
                            # 无法访问进程信息，清理
                            self.redis_client.delete(key)
                            services_logger.warning(f"清理无法访问的进程：{key_str} (PID={pid})")
                
                except json.JSONDecodeError:
                    # JSON 解析失败，清理
                    self.redis_client.delete(key)
                    services_logger.warning(f"清理 JSON 格式错误的状态：{key_str}")
                except Exception as e:
                    services_logger.error(f"验证任务状态失败 {key_str}: {e}")
            
            services_logger.debug("已完成 running 任务进程验证")
            
        except Exception as e:
            services_logger.error(f"验证 running 任务失败：{e}")


# 全局单例
redis_task_queue = RedisTaskQueue()
