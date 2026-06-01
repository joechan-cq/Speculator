"""
新闻采集任务实现（重构版 - SQLAlchemy ORM）
"""
from typing import Dict, Any
from datetime import datetime

from src.tasks.base_task import BaseTask, TaskType, TaskStatus
from src.monitor.logger import services_logger
from src.collector.collector import NewsCollector
from src.storage.sqlalchemy_db import get_database
from config import get_config

config = get_config()


class CollectorTask(BaseTask):
    """新闻采集任务"""
    
    def __init__(self, task_id: int, name: str, config_data: Dict[str, Any], enabled: bool = True):
        super().__init__(
            task_id=task_id,
            name=name,
            task_type=TaskType.COLLECTOR,
            config=config_data,
            enabled=enabled
        )
        
        # 任务特定配置
        self.target = config_data.get('target', 'market')
        self.target_code = config_data.get('target_code', '')
        self.sources = config_data.get('sources', ['eastmoney'])
        self.collect_interval = config_data.get('collect_interval', 1.0)
        self.cron_expression = config_data.get('cron_expression')  # Cron 表达式
        self.enabled = enabled
        
        # 设置下次执行时间
        if self.cron_expression:
            next_run = config_data.get('next_run')
            if next_run:
                try:
                    next_run_time = datetime.fromisoformat(next_run)
                    if next_run_time <= datetime.now():
                        self.next_run = self.calculate_next_run_time()
                    else:
                        self.next_run = next_run_time
                except:
                    self.next_run = self.calculate_next_run_time()
            else:
                self.next_run = self.calculate_next_run_time()
    
    def _load_stats(self):
        """从数据库加载任务统计信息（使用 SQLAlchemy ORM）"""
        try:
            db = get_database(config.database.path)
            
            with db.session_scope() as session:
                from src.storage.task import CollectorTaskConfig
                
                task = session.query(CollectorTaskConfig).filter(
                    CollectorTaskConfig.id == self.task_id,
                    CollectorTaskConfig.is_deleted == False
                ).first()
                
                if task:
                    self.total_runs = task.total_runs or 0
                    self.success_runs = task.success_runs or 0
                    self.failed_runs = task.failed_runs or 0
                    
                    # 处理 last_run 字段（SQLAlchemy Column[str] 类型）
                    last_run_val = task.last_run
                    if last_run_val is not None:
                        last_run_str = str(last_run_val)
                        self.last_run_time = datetime.fromisoformat(last_run_str)
                    
                    # 处理 next_run 字段（SQLAlchemy Column[str] 类型）
                    next_run_val = task.next_run
                    if next_run_val is not None and self.cron_expression:
                        next_run_str = str(next_run_val)
                        next_run_time = datetime.fromisoformat(next_run_str)
                        if next_run_time <= datetime.now():
                            self.next_run = self.calculate_next_run_time()
                        else:
                            self.next_run = next_run_time
        except Exception as e:
            services_logger.error(f"加载任务统计失败：{e}")
    
    async def execute(self) -> Dict[str, Any]:
        """执行新闻采集任务"""
        services_logger.info(f"开始执行新闻采集任务：{self.name} (ID: {self.task_id})")
        
        # 更新状态为运行中
        self.update_status(TaskStatus.RUNNING)
        self.last_run_time = datetime.now()
        
        try:
            # 创建采集器
            collector = NewsCollector()
            
            # 根据目标类型执行采集
            results = {}
            
            if self.target == 'market':
                # 市场新闻采集
                for source in self.sources:
                    result = collector.collect_market_news(
                        sources=[source]
                    )
                    results[source] = result
            elif self.target == 'stock':
                # 个股新闻采集（只支持东方财富）
                if not self.target_code:
                    raise ValueError("个股采集需要指定目标代码")
                result = collector.collect_stock_news(stock_code=self.target_code)
                results['eastmoney'] = result
            
            # 更新统计信息
            self._update_stats(results)
            
            # 更新状态
            success = all(r.get('total', 0) > 0 or r.get('success', False) for r in results.values())
            if success:
                self.update_status(TaskStatus.SUCCESS)
                self.total_runs += 1
                self.success_runs += 1
            else:
                self.update_status(TaskStatus.FAILED, error="部分采集失败")
                self.total_runs += 1
                self.failed_runs += 1
            
            return {
                'success': success,
                'results': results,
                'total_collected': sum(r.get('inserted', 0) for r in results.values())
            }
            
        except Exception as e:
            services_logger.error(f"新闻采集任务执行失败：{e}")
            self.update_status(TaskStatus.FAILED, error=str(e))
            self.total_runs += 1
            self.failed_runs += 1
            
            return {
                'success': False,
                'error': str(e)
            }
    
    def _update_stats(self, results: Dict[str, Any]):
        """更新任务统计信息到数据库（使用 SQLAlchemy ORM）"""
        try:
            total_count = sum(r.get('count', 0) for r in results.values())
            
            # 更新统计信息
            self.total_collected = (self.total_collected or 0) + total_count
            
            # 更新下次执行时间
            if self.cron_expression:
                self.next_run = self.calculate_next_run_time()
            
            # 同步统计数据到数据库
            db = get_database(config.database.path)
            from src.storage.task import CollectorTaskConfig
            with db.session_scope() as session:
                db_task = session.query(CollectorTaskConfig).filter(
                    CollectorTaskConfig.id == self.task_id
                ).first()
                if db_task is not None:
                    db_task.next_run = self.next_run  # type: ignore[assignment]
                    db_task.last_run = self.last_run_time  # type: ignore[assignment]
                    db_task.total_runs = self.total_runs  # type: ignore[assignment]
                    db_task.success_runs = self.success_runs  # type: ignore[assignment]
                    db_task.failed_runs = self.failed_runs  # type: ignore[assignment]
                    db_task.total_collected = self.total_collected or 0  # type: ignore[assignment]
        except Exception as e:
            services_logger.error(f"更新任务统计失败：{e}")
