"""
新闻采集服务（重构版）
移除 start/stop，改为应用启动时自动加载
"""
from datetime import datetime
from typing import List, Optional, Dict, Any

from src.collector.collect_task_config_service import TaskConfigService
from src.tasks.registry import task_registry
from src.monitor.logger import services_logger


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
        # 从任务注册表获取状态
        all_tasks = task_registry.get_all_tasks()
        collector_tasks = [
            t for t in all_tasks 
            if t.task_type.value == 'collector'
        ]
        
        enabled_tasks = [t for t in collector_tasks if t.enabled]
        running_tasks = [t for t in collector_tasks if t.status.value == 'running']
        
        # 判断服务是否"运行中"（有启用的任务且在运行）
        is_running = len(enabled_tasks) > 0 and len(running_tasks) > 0
        
        # 获取统计信息
        task_stats = self._get_task_stats()
        
        return {
            'is_running': is_running,
            'enabled_tasks_count': len(enabled_tasks),
            'running_tasks_count': len(running_tasks),
            'total_tasks_count': len(collector_tasks),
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
                # 如果没有指定，从启用的任务中获取
                enabled_tasks = [
                    t for t in task_registry.get_all_tasks()
                    if t.task_type.value == 'collector' and t.enabled
                ]
                if not enabled_tasks:
                    return {
                        'success': False,
                        'message': '没有启用的采集任务，请先在任务管理中启用任务'
                    }
                
                # 使用第一个任务的配置
                first_task = enabled_tasks[0]
                stock_codes = [first_task.target_code] if first_task.target_code else []
            
            if not stock_codes:
                return {
                    'success': False,
                    'message': '未指定股票代码列表'
                }
            
            # 触发采集
            result = self._trigger_immediate_collection(stock_codes)
            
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
        return get_task_status(task_id)
    
    def _trigger_immediate_collection(self, stock_codes: List[str]) -> Dict[str, Any]:
        """
        触发立即采集
        
        Args:
            stock_codes: 股票代码列表
            
        Returns:
            任务信息
        """
        from src.tasks.collector_task import CollectorTask
        
        task = CollectorTask(
            task_id=0,  # 临时任务 ID
            name='临时采集任务',
            config_data={
                'target': 'stock',
                'target_code': stock_codes[0] if stock_codes else '',
                'sources': ['eastmoney'],
                'collect_interval': 1.0
            },
            enabled=True
        )
        
        # 执行任务（异步）
        import asyncio
        result = asyncio.run(task.execute())
        
        return {
            'success': result.get('success', False),
            'message': result.get('message', '采集完成')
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
                'enabled_tasks': len([t for t in all_tasks if t.enabled]),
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
