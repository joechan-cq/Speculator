"""
任务注册表
统一管理所有任务的注册、查找和执行
"""
import json
from typing import Dict, List, Optional, Type
from .base_task import BaseTask, TaskType, TaskStatus
from .sentiment_task import SentimentAnalysisTask
from .collector_task import CollectorTask
from .daily_report_task import DailyReportTask
from src.storage.database import Database
from config import get_config
from src.monitor.logger import services_logger

config = get_config()


class TaskRegistry:
    """任务注册表"""
    
    def __init__(self):
        self._tasks: Dict[int, BaseTask] = {}
        self._task_factories: Dict[TaskType, callable] = {}
        
        # 注册任务工厂
        self.register_factory(TaskType.SENTIMENT, self._create_sentiment_task)
        self.register_factory(TaskType.COLLECTOR, self._create_collector_task)
        self.register_factory(TaskType.CUSTOM, self._create_daily_report_task)
    
    def register_factory(self, task_type: TaskType, factory: callable):
        """注册任务工厂"""
        self._task_factories[task_type] = factory
        services_logger.info(f"已注册任务工厂：{task_type.value}")
    
    def _create_sentiment_task(self, task_id: int, name: str, config_data: dict, enabled: bool) -> BaseTask:
        """创建情绪分析任务"""
        return SentimentAnalysisTask(task_id, name, config_data, enabled)
    
    def _create_collector_task(self, task_id: int, name: str, config_data: dict, enabled: bool) -> BaseTask:
        """创建新闻采集任务"""
        return CollectorTask(task_id, name, config_data, enabled)
    
    def _create_daily_report_task(self, task_id: int, name: str, config_data: dict, enabled: bool) -> BaseTask:
        """创建日报生成任务"""
        return DailyReportTask(task_id, name, config_data, enabled)
    
    def load_tasks_from_db(self):
        """从数据库加载所有任务配置"""
        db = Database(config.database.path)
        
        # 加载情绪分析任务
        services_logger.info("开始加载情绪分析任务...")
        sentiment_query = """
            SELECT id, name, description, task_type,
                   time_range_hours, batch_size, cron_expression,
                   enabled, total_runs, success_runs, failed_runs,
                   last_run, next_run, total_analyzed,
                   created_at, updated_at, created_by, is_deleted
            FROM sentiment_task_config
            WHERE (is_deleted = FALSE OR is_deleted IS NULL) AND enabled = TRUE
        """
        
        cursor = db.execute(sentiment_query, {})
        rows = cursor.fetchall()
        services_logger.info(f"查询到 {len(rows)} 个启用的情绪分析任务")
        
        for row in rows:
            try:
                task_id = row[0]
                name = row[1]
                enabled = bool(row[7])  # enabled 现在是第 8 个字段（索引 7）
                
                config_data = {
                    'description': row[2],
                    'time_range_hours': row[4],
                    'batch_size': row[5],
                    'cron_expression': row[6],  # cron_expression 是第 7 个字段（索引 6）
                    'total_runs': row[8],
                    'success_runs': row[9],
                    'failed_runs': row[10],
                    'last_run': row[11],
                    'next_run': row[12],
                    'total_analyzed': row[13]
                }
                
                task = self._create_sentiment_task(task_id, name, config_data, enabled)
                task.total_runs = row[8] or 0
                task.success_runs = row[9] or 0
                task.failed_runs = row[10] or 0
                
                # 使用复合键：task_type:id
                task_key = f"sentiment:{task_id}"
                self._tasks[task_key] = task
                services_logger.info(f"加载情绪分析任务：{task}")
                
            except Exception as e:
                services_logger.error(f"加载情绪分析任务失败 (ID: {task_id}): {e}")
        
        # 加载新闻采集任务
        services_logger.info("开始加载新闻采集任务...")
        collector_query = """
            SELECT id, name, description, task_type, target, target_code,
                   data_sources, collection_interval, cron_expression,
                   enabled, total_runs, success_runs, failed_runs,
                   last_run, next_run, total_collected,
                   created_at, updated_at, created_by, is_deleted
            FROM collector_task_config
            WHERE (is_deleted = FALSE OR is_deleted IS NULL) AND enabled = TRUE
        """
        
        cursor = db.execute(collector_query, {})
        rows = cursor.fetchall()
        services_logger.info(f"查询到 {len(rows)} 个启用的新闻采集任务")
        
        for row in rows:
            try:
                task_id = row[0]
                name = row[1]
                enabled = bool(row[9])
                
                # 解析 data_sources（JSON 字符串转列表）
                sources = []
                if row[6]:
                    try:
                        sources = json.loads(row[6]) if isinstance(row[6], str) else row[6]
                    except:
                        sources = [row[6]] if row[6] else []
                
                config_data = {
                    'description': row[2],
                    'task_type': row[3],
                    'target': row[4],
                    'target_code': row[5],
                    'sources': sources,
                    'collection_interval': row[7],
                    'cron_expression': row[8],
                    'total_runs': row[10],
                    'success_runs': row[11],
                    'failed_runs': row[12],
                    'last_run': row[13],
                    'next_run': row[14],
                    'total_collected': row[15]
                }
                
                task = self._create_collector_task(task_id, name, config_data, enabled)
                task.total_runs = row[10]
                task.success_runs = row[11]
                task.failed_runs = row[12]
                
                # 使用复合键：task_type:id
                task_key = f"collector:{task_id}"
                self._tasks[task_key] = task
                services_logger.info(f"加载新闻采集任务：{task}")
                
            except Exception as e:
                services_logger.error(f"加载新闻采集任务失败 (ID: {task_id}): {e}")
                import traceback
                traceback.print_exc()
        
        # 加载日报任务
        services_logger.info("开始加载日报任务...")
        daily_report_query = """
            SELECT id, cron_expression, enabled, sectors, stocks,
                   kline_period, kline_pred_len,
                   total_runs, success_runs, failed_runs,
                   last_run, next_run,
                   created_at, updated_at
            FROM daily_report_config
            WHERE enabled = TRUE
        """
        
        cursor = db.execute(daily_report_query, {})
        rows = cursor.fetchall()
        services_logger.info(f"查询到 {len(rows)} 个启用的日报任务")
        
        for row in rows:
            try:
                task_id = row[0]
                enabled = bool(row[2])
                
                # 解析 sectors 和 stocks
                sectors = []
                stocks = []
                if row[3]:
                    try:
                        sectors = json.loads(row[3]) if isinstance(row[3], str) else row[3]
                    except:
                        sectors = []
                if row[4]:
                    try:
                        stocks = json.loads(row[4]) if isinstance(row[4], str) else row[4]
                    except:
                        stocks = []
                
                config_data = {
                    'cron_expression': row[1],
                    'sectors': sectors,
                    'stocks': stocks,
                    'kline_period': row[5],
                    'kline_pred_len': row[6],
                    'total_runs': row[7],
                    'success_runs': row[8],
                    'failed_runs': row[9],
                    'last_run': row[10],
                    'next_run': row[11],
                }
                
                task = self._create_daily_report_task(task_id, "daily_report", config_data, enabled)
                task.total_runs = row[7] or 0
                task.success_runs = row[8] or 0
                task.failed_runs = row[9] or 0
                
                # 使用复合键：task_type:id
                task_key = f"daily_report:{task_id}"
                self._tasks[task_key] = task
                services_logger.info(f"加载日报任务：{task}")
                
            except Exception as e:
                services_logger.error(f"加载日报任务失败 (ID: {task_id}): {e}")
    
    def get_task(self, task_id: int, task_type: str = None) -> Optional[BaseTask]:
        """获取任务实例
        
        Args:
            task_id: 任务 ID
            task_type: 任务类型（可选，如果指定则使用复合键查找）
        """
        if task_type:
            task_key = f"{task_type}:{task_id}"
            return self._tasks.get(task_key)
        else:
            # 兼容旧调用方式，遍历查找
            for task in self._tasks.values():
                if task.task_id == task_id:
                    return task
            return None
    
    def get_all_tasks(self) -> List[BaseTask]:
        """获取所有任务"""
        return list(self._tasks.values())
    
    def get_enabled_tasks(self) -> List[BaseTask]:
        """获取所有启用的任务"""
        return [task for task in self._tasks.values() if task.enabled]
    
    def get_sentiment_enabled_tasks(self) -> List[BaseTask]:
        """获取所有启用的情绪分析任务（用于 SimpleTaskScheduler 调度）"""
        return [task for task in self._tasks.values() if task.enabled and task.task_type == TaskType.SENTIMENT]
    
    def get_running_tasks(self) -> List[BaseTask]:
        """获取所有运行中的任务"""
        return [task for task in self._tasks.values() if task.status == TaskStatus.RUNNING]
    
    def get_pending_tasks(self) -> List[BaseTask]:
        """获取所有待执行的任务"""
        return [task for task in self._tasks.values() if task.status == TaskStatus.PENDING]
    
    def get_tasks_for_display(self) -> List[BaseTask]:
        """
        获取用于展示的任务列表
        规则：
        - 正在执行的任务：全部显示
        - 待执行的任务：每种类型只显示下一个
        """
        all_tasks = self.get_all_tasks()
        running_tasks = [t for t in all_tasks if t.status == TaskStatus.RUNNING]
        pending_tasks = [t for t in all_tasks if t.status == TaskStatus.PENDING]
        
        # 按任务类型分组，每种类型取一个
        from itertools import groupby
        pending_by_type = {}
        for task in sorted(pending_tasks, key=lambda t: t.task_type.value):
            if task.task_type.value not in pending_by_type:
                pending_by_type[task.task_type.value] = task
        
        # 合并结果
        return running_tasks + list(pending_by_type.values())
    
    def remove_task(self, task_id: int, task_type: str = None):
        """移除任务
        
        Args:
            task_id: 任务 ID
            task_type: 任务类型（可选，如果指定则使用复合键移除）
        """
        if task_type:
            task_key = f"{task_type}:{task_id}"
            if task_key in self._tasks:
                del self._tasks[task_key]
                services_logger.info(f"任务已从注册表移除：{task_key}")
        else:
            # 兼容旧调用方式，遍历查找并移除
            keys_to_remove = [k for k, t in self._tasks.items() if t.task_id == task_id]
            for key in keys_to_remove:
                del self._tasks[key]
                services_logger.info(f"任务已从注册表移除：{key}")
    
    def unregister(self, task_key: str):
        """通过键名移除任务（用于 API 删除操作）
        
        Args:
            task_key: 任务键名，如 "collector:1" 或 "sentiment:2"
        """
        if task_key in self._tasks:
            del self._tasks[task_key]
            services_logger.info(f"任务已从注册表移除：{task_key}")
        else:
            services_logger.warning(f"任务键不存在，无法移除：{task_key}")
    
    def reload_task(self, task_id: int):
        """重新加载单个任务（支持 sentiment、collector 和 daily_report 三种类型）"""
        db = Database(config.database.path)
        
        # 先尝试从 sentiment_task_config 加载
        sentiment_query = """
            SELECT id, name, description, task_type,
                   time_range_hours, batch_size, cron_expression,
                   enabled, next_run
            FROM sentiment_task_config
            WHERE id = :id AND (is_deleted = FALSE OR is_deleted IS NULL)
        """
        
        cursor = db.execute(sentiment_query, {'id': task_id})
        row = cursor.fetchone()
        
        if row:
            # 更新或创建 sentiment 任务
            config_data = {
                'description': row[2],
                'time_range_hours': row[4],
                'batch_size': row[5],
                'cron_expression': row[6],
                'next_run': row[8],
            }
            
            task = self._create_sentiment_task(row[0], row[1], config_data, bool(row[7]))
            task_key = f"sentiment:{task_id}"
            self._tasks[task_key] = task
            services_logger.info(f"任务已更新：{task_key}")
            db.close()
            return
        
        # 再尝试从 collector_task_config 加载
        collector_query = """
            SELECT id, name, description, task_type, target, target_code,
                   data_sources, collection_interval, cron_expression,
                   enabled, next_run
            FROM collector_task_config
            WHERE id = :id AND (is_deleted = FALSE OR is_deleted IS NULL)
        """
        
        cursor = db.execute(collector_query, {'id': task_id})
        row = cursor.fetchone()
        
        if row:
            # 更新或创建 collector 任务
            config_data = {
                'description': row[2],
                'task_type': row[3],
                'target': row[4],
                'target_code': row[5],
                'sources': row[6] if row[6] else [],
                'collection_interval': row[7],
                'cron_expression': row[8],
                'next_run': row[10],
            }
            
            task = self._create_collector_task(row[0], row[1], config_data, bool(row[9]))
            task_key = f"collector:{task_id}"
            self._tasks[task_key] = task
            services_logger.info(f"任务已更新：{task_key}")
            db.close()
            return
        
        # 最后尝试从 daily_report_config 加载
        daily_report_query = """
            SELECT id, cron_expression, enabled, sectors, stocks,
                   kline_period, kline_pred_len,
                   next_run
            FROM daily_report_config
            WHERE id = :id
        """
        
        cursor = db.execute(daily_report_query, {'id': task_id})
        row = cursor.fetchone()
        
        if row:
            # 解析 sectors 和 stocks
            sectors = []
            stocks = []
            if row[3]:
                try:
                    sectors = json.loads(row[3]) if isinstance(row[3], str) else row[3]
                except:
                    sectors = []
            if row[4]:
                try:
                    stocks = json.loads(row[4]) if isinstance(row[4], str) else row[4]
                except:
                    stocks = []
            
            # 更新或创建 daily_report 任务
            config_data = {
                'cron_expression': row[1],
                'sectors': sectors,
                'stocks': stocks,
                'kline_period': row[5],
                'kline_pred_len': row[6],
                'next_run': row[7],
            }
            
            task = self._create_daily_report_task(row[0], "daily_report", config_data, bool(row[2]))
            task_key = f"daily_report:{task_id}"
            self._tasks[task_key] = task
            services_logger.info(f"任务已更新：{task_key}")
            db.close()
            return
        
        # 任务不存在，从注册表中移除
        keys_to_remove = [k for k, t in self._tasks.items() if t.task_id == task_id]
        for key in keys_to_remove:
            del self._tasks[key]
            services_logger.info(f"任务已移除：{key}")
        
        db.close()


# 全局任务注册表实例
task_registry = TaskRegistry()
