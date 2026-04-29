"""
新闻采集任务
继承自 BaseTask，实现新闻采集功能
"""
from typing import Dict, Any, List
from datetime import datetime, timedelta

from src.tasks.base_task import BaseTask, TaskType, TaskStatus
from src.monitor.logger import services_logger
from src.collector.collector import NewsCollector
from src.storage.database import Database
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
                        self.next_run_time = self.calculate_next_run_time()
                    else:
                        self.next_run_time = next_run_time
                except:
                    self.next_run_time = self.calculate_next_run_time()
            else:
                self.next_run_time = self.calculate_next_run_time()
    
    def _load_stats(self):
        """从数据库加载任务统计信息"""
        try:
            db = Database(config.database.path)
            query = """
                SELECT id, total_runs, success_runs, failed_runs, last_run, next_run
                FROM collector_task_config
                WHERE id = :id AND is_deleted = FALSE
            """
            cursor = db.execute(query, {'id': self.task_id})
            row = cursor.fetchone()
            
            if row:
                self.total_runs = row[1] or 0
                self.success_runs = row[2] or 0
                self.failed_runs = row[3] or 0
                if row[4]:
                    self.last_run_time = datetime.fromisoformat(row[4])
                if row[5] and self.cron_expression:
                    next_run_time = datetime.fromisoformat(row[5])
                    if next_run_time <= datetime.now():
                        self.next_run_time = self.calculate_next_run_time()
                    else:
                        self.next_run_time = next_run_time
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
                # 个股新闻采集
                if not self.target_code:
                    raise ValueError("个股采集需要指定目标代码")
                for source in self.sources:
                    result = collector.collect_stock_news(
                        stock_code=self.target_code,
                        sources=[source]
                    )
                    results[source] = result
            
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
        """更新任务统计信息到数据库"""
        try:
            db = Database(config.database.path)
            total_count = sum(r.get('count', 0) for r in results.values())
            
            # 更新下次执行时间
            next_run = None
            if self.cron_expression:
                next_run_time = self.calculate_next_run_time()
                next_run = next_run_time.isoformat() if next_run_time else None
                self.next_run_time = next_run_time
            
            query = """
                UPDATE collector_task_config
                SET total_runs = :total_runs,
                    success_runs = :success_runs,
                    failed_runs = :failed_runs,
                    last_run = :last_run,
                    next_run = :next_run,
                    total_collected = total_collected + :total_count
                WHERE id = :id
            """
            db.execute(query, {
                'id': self.task_id,
                'total_runs': self.total_runs,
                'success_runs': self.success_runs,
                'failed_runs': self.failed_runs,
                'last_run': self.last_run_time.isoformat() if self.last_run_time else None,
                'next_run': next_run,
                'total_count': total_count
            })
            db.commit()
        except Exception as e:
            services_logger.error(f"更新任务统计失败：{e}")
