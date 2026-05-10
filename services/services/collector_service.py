"""
新闻采集服务（重构版）
移除 start/stop，改为应用启动时自动加载
"""
from typing import List, Optional, Dict, Any
from sqlalchemy import or_

from src.collector.collect_task_config_service import TaskConfigService
from src.storage.redis_task_queue import redis_task_queue
from src.storage.sqlalchemy_db import get_database
from src.storage.task import CollectorTaskConfig
from src.monitor.logger import services_logger
from config import get_config


class NewsCollectorService:
    """
    新闻采集服务
    
    职责：
    1. 提供采集状态查询
    2. 提供立即采集功能
    3. 提供任务统计信息
    
    注意：
    - 移除了 start/stop 方法
    - 任务在应用启动时自动加载到调度器
    - 前端通过任务启用/禁用状态来控制采集
    """
    
    def __init__(self):
        """初始化服务"""
        pass
    
    def get_status(self) -> Dict[str, Any]:
        """
        获取采集服务状态
        
        Returns:
            服务状态信息
        """
        # 从 Redis 队列获取已启用的采集任务
        enabled_registries = [
            r for r in redis_task_queue.get_all_tasks()
            if r['task_type'] == 'collector'
        ]
        
        enabled_count = len(enabled_registries)
        
        # 从 Redis 统计运行中的任务
        import json
        from src.storage.redis_client import get_redis_client
        redis_client = get_redis_client(db=2)
        running_count = 0
        for registry in enabled_registries:
            try:
                redis_key = f"task:status:{registry['task_id']}"
                redis_data = redis_client.get(redis_key)
                if redis_data:
                    redis_str = redis_data.decode('utf-8') if isinstance(redis_data, bytes) else str(redis_data)
                    status_info = json.loads(redis_str)
                    if status_info.get('status') == 'running':
                        running_count += 1
            except Exception:
                pass
        
        # 判断服务是否"运行中"（有启用的任务且在运行）
        is_running = enabled_count > 0 and running_count > 0
        
        # 获取统计信息
        task_stats = self._get_task_stats()
        
        return {
            'is_running': is_running,
            'enabled_tasks_count': enabled_count,
            'running_tasks_count': running_count,
            'total_tasks_count': enabled_count,
            'total_runs': task_stats['total_runs'],
            'total_collected': task_stats['total_collected'],
            'success_rate': task_stats['success_rate'],
            'last_run': task_stats.get('last_run'),
            'task_stats': task_stats
        }
    
    def collect_now(self, stock_codes: Optional[List[str]] = None) -> Dict[str, Any]:
        """
        立即执行一次新闻采集
        
        Args:
            stock_codes: 股票代码列表（可选）
            
        Returns:
            操作结果
        """
        try:
            if not stock_codes:
                # 如果没有指定，从 Redis 队列获取已启用的采集任务
                enabled_registries = [
                    r for r in redis_task_queue.get_all_tasks()
                    if r['task_type'] == 'collector'
                ]
                if not enabled_registries:
                    return {
                        'success': False,
                        'message': '没有启用的采集任务，请先在任务管理中启用任务'
                    }
                
                # 使用第一个任务的配置
                config = get_config()
                db = get_database(config.database.path)
                
                first_task_id = enabled_registries[0]['task_id']
                
                with db.session_scope() as session:
                    task = session.query(CollectorTaskConfig).filter(
                        CollectorTaskConfig.id == first_task_id,
                        or_(CollectorTaskConfig.is_deleted == False, CollectorTaskConfig.is_deleted.is_(None))
                    ).first()
                    
                    if task:
                        target_code = task.target_code
                        if isinstance(target_code, str) and target_code.strip():
                            stock_codes = [target_code]
                        else:
                            stock_codes = []
                    else:
                        stock_codes = []
            
            if not stock_codes:
                return {
                    'success': False,
                    'message': '未指定股票代码列表'
                }
            
            # 触发采集
            self._trigger_immediate_collection(stock_codes)
            
            return {
                'success': True,
                'message': f'已触发采集任务',
                'stock_count': len(stock_codes)
            }
            
        except Exception as e:
            return {
                'success': False,
                'message': f'采集失败：{str(e)}'
            }
    
    def get_task_status(self, task_id: str) -> Dict[str, Any]:
        """
        获取任务状态
        
        Args:
            task_id: 任务 ID
            
        Returns:
            任务状态信息
        """
        from src.collector.collect_task_scheduler import get_task_status
        return get_task_status(int(task_id))
    
    def _trigger_immediate_collection(self, stock_codes: List[str]) -> Dict[str, Any]:
        """
        触发立即采集（通过 Celery）
        
        Args:
            stock_codes: 股票代码列表
            
        Returns:
            任务信息
        """
        from src.collector.collect_task_scheduler import execute_stock_task
        from typing import cast
        
        # 提交到 Celery
        task_cls = cast(type, execute_stock_task)
        for stock_code in stock_codes:
            task_cls.apply_async(
                args=[0, stock_code, ''],
                queue='collector'
            )
        
        services_logger.info(f"已提交 {len(stock_codes)} 个股票的采集任务到 Celery")
        
        return {
            'success': True,
            'message': f'已提交 {len(stock_codes)} 个采集任务到 Celery 队列'
        }
    
    def _get_task_stats(self) -> Dict[str, Any]:
        """
        获取任务统计信息
        
        Returns:
            任务统计信息
        """
        with TaskConfigService() as service:
            all_tasks = service.get_all_tasks()
            
            return {
                'total_tasks': len(all_tasks),
                'enabled_tasks': len([t for t in all_tasks if t.enabled is True]),
                'total_runs': sum(t.total_runs for t in all_tasks),
                'total_collected': sum(t.total_collected for t in all_tasks),
                'success_rate': self._calculate_success_rate(all_tasks),
                'last_run': self._get_last_run_time(all_tasks)
            }
    
    def _calculate_success_rate(self, tasks) -> float:
        """计算成功率"""
        total_runs = sum(t.total_runs for t in tasks)
        if total_runs == 0:
            return 0.0
        
        success_runs = sum(t.success_runs for t in tasks)
        return round(success_runs / total_runs * 100, 2)
    
    def _get_last_run_time(self, tasks) -> Optional[str]:
        """获取最后运行时间"""
        last_run = None
        for task in tasks:
            if task.last_run:
                if last_run is None or task.last_run > last_run:
                    last_run = task.last_run
        return last_run.isoformat() if last_run else None
