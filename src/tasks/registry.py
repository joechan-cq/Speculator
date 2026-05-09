# pyright: reportAttributeAccessIssue=false, reportAssignmentType=false, reportCallIssue=false, reportArgumentType=false
"""
任务注册表（重构版 - SQLAlchemy ORM）
统一管理所有任务的注册、查找和执行
"""
import json
from datetime import datetime
from typing import Dict, List, Optional, Callable, Any
from sqlalchemy import or_
from .base_task import BaseTask, TaskType, TaskStatus
from .sentiment_task import SentimentAnalysisTask
from .collector_task import CollectorTask
from .daily_report_task import DailyReportTask
from src.storage.sqlalchemy_db import get_database
from src.storage.task import SentimentTaskConfig, CollectorTaskConfig, DailyReportConfig
from config import get_config
from src.monitor.logger import services_logger

config = get_config()


class TaskRegistry:
    """任务注册表"""
    
    def __init__(self):
        self._tasks: Dict[str, BaseTask] = {}
        self._task_factories: Dict[TaskType, Callable] = {}
        
        # 注册任务工厂
        self.register_factory(TaskType.SENTIMENT, self._create_sentiment_task)
        self.register_factory(TaskType.COLLECTOR, self._create_collector_task)
        self.register_factory(TaskType.CUSTOM, self._create_daily_report_task)
    
    def register_factory(self, task_type: TaskType, factory: Callable):
        """注册任务工厂"""
        self._task_factories[task_type] = factory
        services_logger.info(f"已注册任务工厂：{task_type.value}")
    
    def _create_sentiment_task(self, task_id: int, name: str, config_data: Dict[str, Any], enabled: bool) -> BaseTask:
        """创建情绪分析任务"""
        return SentimentAnalysisTask(task_id, name, config_data, enabled)
    
    def _create_collector_task(self, task_id: int, name: str, config_data: Dict[str, Any], enabled: bool) -> BaseTask:
        """创建新闻采集任务"""
        return CollectorTask(task_id, name, config_data, enabled)
    
    def _create_daily_report_task(self, task_id: int, name: str, config_data: Dict[str, Any], enabled: bool) -> BaseTask:
        """创建日报生成任务"""
        return DailyReportTask(task_id, name, config_data, enabled)
    
    def sync_task_to_db(self, task: BaseTask, task_type: str) -> bool:
        """
        将任务实例的数据同步到数据库
        
        Args:
            task: 任务实例
            task_type: 任务类型 (sentiment/collector/daily_report)
        
        Returns:
            是否同步成功
        """
        try:
            db = get_database(config.database.path)
            
            with db.session_scope() as session:
                if task_type == 'sentiment':
                    db_task = session.query(SentimentTaskConfig).filter(
                        SentimentTaskConfig.id == task.task_id
                    ).first()
                    if db_task is not None:
                        db_task.next_run = task.next_run  # type: ignore[assignment]
                        db_task.last_run = task.last_run_time  # type: ignore[assignment]
                        db_task.total_runs = task.total_runs  # type: ignore[assignment]
                        db_task.success_runs = task.success_runs  # type: ignore[assignment]
                        db_task.failed_runs = task.failed_runs  # type: ignore[assignment]
                        db_task.total_analyzed = task.total_analyzed if hasattr(task, 'total_analyzed') else 0  # type: ignore[assignment]
                        
                elif task_type == 'collector':
                    db_task = session.query(CollectorTaskConfig).filter(
                        CollectorTaskConfig.id == task.task_id
                    ).first()
                    if db_task is not None:
                        db_task.next_run = task.next_run  # type: ignore[assignment]
                        db_task.last_run = task.last_run_time  # type: ignore[assignment]
                        db_task.total_runs = task.total_runs  # type: ignore[assignment]
                        db_task.success_runs = task.success_runs  # type: ignore[assignment]
                        db_task.failed_runs = task.failed_runs  # type: ignore[assignment]
                        db_task.total_collected = task.total_collected if hasattr(task, 'total_collected') else 0  # type: ignore[assignment]
                        
                elif task_type == 'daily_report':
                    db_task = session.query(DailyReportConfig).filter(
                        DailyReportConfig.id == task.task_id
                    ).first()
                    if db_task is not None:
                        db_task.next_run = task.next_run  # type: ignore[assignment]
                        db_task.last_run = task.last_run_time  # type: ignore[assignment]
                        db_task.total_runs = task.total_runs  # type: ignore[assignment]
                        db_task.success_runs = task.success_runs  # type: ignore[assignment]
                        db_task.failed_runs = task.failed_runs  # type: ignore[assignment]
                
                session.flush()
                services_logger.debug(f"任务 {task_type}:{task.task_id} 数据已同步到数据库")
                return True
                
        except Exception as e:
            services_logger.error(f"同步任务数据到数据库失败：{e}")
            return False
    
    def load_tasks_from_db(self):
        """从数据库加载所有任务配置（使用 SQLAlchemy ORM）"""
        db = get_database(config.database.path)
        
        # 加载情绪分析任务
        services_logger.info("开始加载情绪分析任务...")
        
        with db.session_scope() as session:
            sentiment_tasks = session.query(SentimentTaskConfig).filter(
                or_(
                    SentimentTaskConfig.is_deleted == False,  # type: ignore[comparison-overlap]
                    SentimentTaskConfig.is_deleted == None  # type: ignore[comparison-overlap]
                ),
                SentimentTaskConfig.enabled == True  # type: ignore[comparison-overlap]
            ).all()
            
            services_logger.info(f"查询到 {len(sentiment_tasks)} 个启用的情绪分析任务")
            
            for task in sentiment_tasks:
                try:
                    config_data = {
                        'description': task.description,
                        'time_range_hours': task.time_range_hours,
                        'batch_size': task.batch_size,
                        'cron_expression': task.cron_expression,
                        'total_runs': task.total_runs or 0,
                        'success_runs': task.success_runs or 0,
                        'failed_runs': task.failed_runs or 0,
                        'last_run': task.last_run,
                        'next_run': task.next_run,
                        'total_analyzed': task.total_analyzed or 0
                    }
                    
                    task_instance = self._create_sentiment_task(
                        task.id, 
                        task.name, 
                        config_data, 
                        task.enabled
                    )
                    task_instance.total_runs = task.total_runs or 0
                    task_instance.success_runs = task.success_runs or 0
                    task_instance.failed_runs = task.failed_runs or 0
                    
                    # 设置下次执行时间，如果是过去时间则重新计算
                    if task.next_run is not None:
                        try:
                            next_run_dt = task.next_run if isinstance(task.next_run, datetime) else datetime.fromisoformat(task.next_run)
                            if next_run_dt <= datetime.now():  # type: ignore[operator]
                                # 是过去时间，重新计算
                                task_instance.next_run = task_instance.calculate_next_run_time()
                                # 同步更新数据库
                                task.next_run = task_instance.next_run
                                services_logger.info(f"情绪分析任务 {task.id} 下次执行时间为过去时间，已重新计算：{task_instance.next_run}")
                            else:
                                task_instance.next_run = next_run_dt
                        except Exception as e:
                            services_logger.error(f"情绪分析任务 {task.id} 解析 next_run 失败：{e}")
                            task_instance.next_run = task_instance.calculate_next_run_time()
                            task.next_run = task_instance.next_run
                    else:
                        task_instance.next_run = task_instance.calculate_next_run_time()
                        task.next_run = task_instance.next_run
                    
                    task_instance.cron_expression = task.cron_expression  # 设置 Cron 表达式
                    
                    # 使用复合键：task_type:id
                    task_key = f"sentiment:{task.id}"
                    self._tasks[task_key] = task_instance
                    
                    # 同步到数据库
                    self.sync_task_to_db(task_instance, 'sentiment')
                    
                    services_logger.info(f"加载情绪分析任务：{task}")
                    
                except Exception as e:
                    services_logger.error(f"加载情绪分析任务失败 (ID: {task.id}): {e}")
        
        # 加载新闻采集任务
        services_logger.info("开始加载新闻采集任务...")
        
        with db.session_scope() as session:
            collector_tasks = session.query(CollectorTaskConfig).filter(
                or_(
                    CollectorTaskConfig.is_deleted == False,  # type: ignore[comparison-overlap]
                    CollectorTaskConfig.is_deleted == None  # type: ignore[comparison-overlap]
                ),
                CollectorTaskConfig.enabled == True  # type: ignore[comparison-overlap]
            ).all()
            
            services_logger.info(f"查询到 {len(collector_tasks)} 个启用的新闻采集任务")
            
            for task in collector_tasks:
                try:
                    # 解析 data_sources（JSON 字符串转列表）
                    sources = []
                    if task.data_sources is not None:
                        try:
                            sources = json.loads(task.data_sources) if isinstance(task.data_sources, str) else task.data_sources
                        except:
                            sources = [task.data_sources] if task.data_sources is not None else []
                    
                    config_data = {
                        'description': task.description,
                        'task_type': task.task_type,
                        'target': task.target,
                        'target_code': task.target_code,
                        'sources': sources,
                        'cron_expression': task.cron_expression,
                        'total_runs': task.total_runs or 0,
                        'success_runs': task.success_runs or 0,
                        'failed_runs': task.failed_runs or 0,
                        'last_run': task.last_run,
                        'next_run': task.next_run,
                        'total_collected': task.total_collected or 0
                    }
                    
                    task_instance = self._create_collector_task(
                        task.id, 
                        task.name, 
                        config_data, 
                        task.enabled
                    )
                    task_instance.total_runs = task.total_runs or 0
                    task_instance.success_runs = task.success_runs or 0
                    task_instance.failed_runs = task.failed_runs or 0
                    
                    # 设置下次执行时间，如果是过去时间则重新计算
                    if task.next_run is not None:
                        try:
                            next_run_dt = task.next_run if isinstance(task.next_run, datetime) else datetime.fromisoformat(task.next_run)
                            if next_run_dt <= datetime.now():  # type: ignore[operator]
                                # 是过去时间，重新计算
                                task_instance.next_run = task_instance.calculate_next_run_time()
                                # 同步更新数据库
                                task.next_run = task_instance.next_run
                                services_logger.info(f"采集任务 {task.id} 下次执行时间为过去时间，已重新计算：{task_instance.next_run}")
                            else:
                                task_instance.next_run = next_run_dt
                        except Exception as e:
                            services_logger.error(f"采集任务 {task.id} 解析 next_run 失败：{e}")
                            task_instance.next_run = task_instance.calculate_next_run_time()
                            task.next_run = task_instance.next_run
                    else:
                        task_instance.next_run = task_instance.calculate_next_run_time()
                        task.next_run = task_instance.next_run
                    
                    task_instance.cron_expression = task.cron_expression  # 设置 Cron 表达式
                    
                    # 使用复合键：task_type:id
                    task_key = f"collector:{task.id}"
                    self._tasks[task_key] = task_instance
                    
                    # 同步到数据库
                    self.sync_task_to_db(task_instance, 'collector')
                    
                    services_logger.info(f"加载新闻采集任务：{task}")
                    
                except Exception as e:
                    services_logger.error(f"加载新闻采集任务失败 (ID: {task.id}): {e}")
                    import traceback
                    traceback.print_exc()
        
        # 加载日报任务
        services_logger.info("开始加载日报任务...")
        
        with db.session_scope() as session:
            daily_report_tasks = session.query(DailyReportConfig).filter(
                DailyReportConfig.enabled == True  # type: ignore[comparison-overlap]
            ).all()
            
            services_logger.info(f"查询到 {len(daily_report_tasks)} 个启用的日报任务")
            
            for task in daily_report_tasks:
                try:
                    # 解析 sectors 和 stocks
                    sectors = []
                    stocks = []
                    if task.sectors is not None:
                        try:
                            sectors = json.loads(task.sectors) if isinstance(task.sectors, str) else task.sectors
                        except:
                            sectors = []
                    if task.stocks is not None:
                        try:
                            stocks = json.loads(task.stocks) if isinstance(task.stocks, str) else task.stocks
                        except:
                            stocks = []
                    
                    config_data = {
                        'cron_expression': task.cron_expression,
                        'sectors': sectors,
                        'stocks': stocks,
                        'kline_period': task.kline_period,
                        'kline_pred_len': task.kline_pred_len,
                        'total_runs': task.total_runs or 0,
                        'success_runs': task.success_runs or 0,
                        'failed_runs': task.failed_runs or 0,
                        'last_run': task.last_run,
                        'next_run': task.next_run,
                    }
                    
                    task_instance = self._create_daily_report_task(
                        task.id, 
                        "daily_report", 
                        config_data, 
                        task.enabled
                    )
                    task_instance.total_runs = task.total_runs or 0
                    task_instance.success_runs = task.success_runs or 0
                    task_instance.failed_runs = task.failed_runs or 0
                    
                    # 设置下次执行时间，如果是过去时间则重新计算
                    if task.next_run is not None:
                        try:
                            next_run_dt = task.next_run if isinstance(task.next_run, datetime) else datetime.fromisoformat(task.next_run)
                            if next_run_dt <= datetime.now():  # type: ignore[operator]
                                # 是过去时间，重新计算
                                task_instance.next_run = task_instance.calculate_next_run_time()
                                # 同步更新数据库
                                task.next_run = task_instance.next_run
                                services_logger.info(f"日报任务 {task.id} 下次执行时间为过去时间，已重新计算：{task_instance.next_run}")
                            else:
                                task_instance.next_run = next_run_dt
                        except Exception as e:
                            services_logger.error(f"日报任务 {task.id} 解析 next_run 失败：{e}")
                            task_instance.next_run = task_instance.calculate_next_run_time()
                            task.next_run = task_instance.next_run
                    else:
                        task_instance.next_run = task_instance.calculate_next_run_time()
                        task.next_run = task_instance.next_run
                    
                    task_instance.cron_expression = task.cron_expression  # 设置 Cron 表达式
                    
                    # 使用复合键：task_type:id
                    task_key = f"daily_report:{task.id}"
                    self._tasks[task_key] = task_instance
                    
                    # 同步到数据库
                    self.sync_task_to_db(task_instance, 'daily_report')
                    
                    services_logger.info(f"加载日报任务：{task}")
                    
                except Exception as e:
                    services_logger.error(f"加载日报任务失败 (ID: {task.id}): {e}")
    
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
        db = get_database(config.database.path)
        
        with db.session_scope() as session:
            # 先尝试从 sentiment_task_config 加载
            sentiment_task = session.query(SentimentTaskConfig).filter(
                SentimentTaskConfig.id == task_id,
                or_(
                    SentimentTaskConfig.is_deleted == False,
                    SentimentTaskConfig.is_deleted == None
                )
            ).first()
            
            if sentiment_task:
                # 更新或创建 sentiment 任务
                config_data = {
                    'description': sentiment_task.description,
                    'time_range_hours': sentiment_task.time_range_hours,
                    'batch_size': sentiment_task.batch_size,
                    'cron_expression': sentiment_task.cron_expression,
                    'next_run': sentiment_task.next_run,
                }
                
                task = self._create_sentiment_task(
                    sentiment_task.id, 
                    sentiment_task.name, 
                    config_data, 
                    sentiment_task.enabled
                )
                task_key = f"sentiment:{task_id}"
                self._tasks[task_key] = task
                services_logger.info(f"任务已更新：{task_key}")
                return
            
            # 再尝试从 collector_task_config 加载
            collector_task = session.query(CollectorTaskConfig).filter(
                CollectorTaskConfig.id == task_id,
                or_(
                    CollectorTaskConfig.is_deleted == False,
                    CollectorTaskConfig.is_deleted == None
                )
            ).first()
            
            if collector_task:
                # 更新或创建 collector 任务
                config_data = {
                    'description': collector_task.description,
                    'task_type': collector_task.task_type,
                    'target': collector_task.target,
                    'target_code': collector_task.target_code,
                    'sources': collector_task.data_sources if collector_task.data_sources is not None else [],
                    'cron_expression': collector_task.cron_expression,
                    'next_run': collector_task.next_run,
                }
                
                task = self._create_collector_task(
                    collector_task.id, 
                    collector_task.name, 
                    config_data, 
                    collector_task.enabled
                )
                task_key = f"collector:{task_id}"
                self._tasks[task_key] = task
                services_logger.info(f"任务已更新：{task_key}")
                return
            
            # 最后尝试从 daily_report_config 加载
            daily_report_task = session.query(DailyReportConfig).filter(
                DailyReportConfig.id == task_id
            ).first()
            
            if daily_report_task is not None:
                # 解析 sectors 和 stocks
                sectors = []
                stocks = []
                if daily_report_task.sectors is not None:
                    try:
                        sectors = json.loads(daily_report_task.sectors) if isinstance(daily_report_task.sectors, str) else daily_report_task.sectors
                    except:
                        sectors = []
                if daily_report_task.stocks is not None:
                    try:
                        stocks = json.loads(daily_report_task.stocks) if isinstance(daily_report_task.stocks, str) else daily_report_task.stocks
                    except:
                        stocks = []
                
                # 更新或创建 daily_report 任务
                config_data = {
                    'cron_expression': daily_report_task.cron_expression,
                    'sectors': sectors,
                    'stocks': stocks,
                    'kline_period': daily_report_task.kline_period,
                    'kline_pred_len': daily_report_task.kline_pred_len,
                    'next_run': daily_report_task.next_run,
                }
                
                task = self._create_daily_report_task(
                    daily_report_task.id, 
                    "daily_report", 
                    config_data, 
                    daily_report_task.enabled
                )
                task_key = f"daily_report:{task_id}"
                self._tasks[task_key] = task
                services_logger.info(f"任务已更新：{task_key}")
                return
        
        # 任务不存在，从注册表中移除
        keys_to_remove = [k for k, t in self._tasks.items() if t.task_id == task_id]
        for key in keys_to_remove:
            del self._tasks[key]
            services_logger.info(f"任务已移除：{key}")


# 全局任务注册表实例
task_registry = TaskRegistry()
