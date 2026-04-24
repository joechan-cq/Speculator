"""
新闻采集服务（API 适配层）
负责衔接前端 API 和下层 collector 模块
"""
from datetime import datetime
from typing import List, Optional, Dict, Any

from .base_service import BaseService
from src.collector.collect_task_config_service import TaskConfigService
from src.tasks.registry import task_registry
from src.tasks.collector_task import CollectorTask
from src.monitor.logger import services_logger


class NewsCollectorService(BaseService):
    """新闻采集服务（API 适配层）"""
    
    def __init__(self):
        super().__init__('collector')
    
    def start(self, stock_codes: List[str], immediate: bool = False) -> Dict[str, Any]:
        """
        启动新闻采集服务
        
        Args:
            stock_codes: 股票代码列表
            immediate: 是否立即执行一次采集
            
        Returns:
            操作结果
        """
        try:
            # 检查服务状态
            status = self._get_status()
            if status.get('status') == 'running':
                return {
                    'success': False,
                    'message': '服务已在运行中'
                }
            
            # 更新服务状态
            self._save_status({
                'service': 'collector',
                'status': 'running',
                'started_at': datetime.now().isoformat(),
                'stock_codes': stock_codes
            })
            
            # 任务注册表会自动从数据库加载任务，无需手动初始化
            services_logger.info("采集任务已从数据库加载到注册表")
            
            # 如果立即执行，触发采集（调用下层模块）
            if immediate:
                self._trigger_immediate_collection(stock_codes)
            
            return {
                'success': True,
                'message': f'新闻采集服务已启动，监控 {len(stock_codes)} 只股票',
                'stock_count': len(stock_codes),
                'immediate_executed': immediate
            }
            
        except Exception as e:
            return {
                'success': False,
                'message': f'启动失败：{str(e)}'
            }
    
    def stop(self) -> Dict[str, Any]:
        """
        停止新闻采集服务
        
        Returns:
            操作结果
        """
        try:
            status = self._get_status()
            if status.get('status') != 'running':
                return {
                    'success': False,
                    'message': '服务未运行'
                }
            
            # 更新服务状态
            self._save_status({
                'service': 'collector',
                'status': 'stopped',
                'started_at': None
            })
            
            # 调用下层模块：清除任务注册表
            task_ids_to_remove = [
                task.task_id for task in task_registry.get_all_tasks()
                if task.task_type.value == 'collector'
            ]
            
            for task_id in task_ids_to_remove:
                task_registry.unregister(f"collector:{task_id}")
            
            services_logger.info(f"已从任务注册表中移除 {len(task_ids_to_remove)} 个采集任务")
            
            return {
                'success': True,
                'message': '新闻采集服务已停止'
            }
            
        except Exception as e:
            return {
                'success': False,
                'message': f'停止失败：{str(e)}'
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
                status = self._get_status()
                stock_codes = status.get('stock_codes', [])
            
            if not stock_codes:
                return {
                    'success': False,
                    'message': '未指定股票代码列表'
                }
            
            # 调用下层模块：触发采集
            result = self._trigger_immediate_collection(stock_codes)
            
            return {
                'success': True,
                'message': f'已触发采集任务，监控 {len(stock_codes)} 只股票',
                'task_id': result.get('task_id'),
                'stock_count': len(stock_codes)
            }
            
        except Exception as e:
            return {
                'success': False,
                'message': f'采集失败：{str(e)}'
            }
    
    def get_status(self) -> Dict[str, Any]:
        """
        获取服务状态
        
        Returns:
            服务状态信息
        """
        status = self._get_status()
        
        # 计算运行时长
        if status.get('started_at'):
            started_at = datetime.fromisoformat(status['started_at'])
            uptime = datetime.now() - started_at
            status['uptime'] = str(uptime)
        
        # 获取任务统计（调用下层模块）
        status['task_stats'] = self._get_task_stats()
        
        return status
    
    def update_config(self, **kwargs) -> Dict[str, Any]:
        """
        更新服务配置（调用下层模块）
        
        Args:
            **kwargs: 配置项
            
        Returns:
            操作结果
        """
        try:
            # 这里应该调用 collector 模块的配置管理功能
            # 暂时只更新 Redis 中的配置
            config = self._get_status().get('config', {})
            config.update(kwargs)
            
            status = self._get_status()
            status['config'] = config
            self._save_status(status)
            
            return {
                'success': True,
                'message': '配置已更新'
            }
            
        except Exception as e:
            return {
                'success': False,
                'message': f'更新配置失败：{str(e)}'
            }
    
    def get_task_status(self, task_id: str) -> Dict[str, Any]:
        """
        获取任务状态（调用下层模块）
        
        Args:
            task_id: 任务 ID
            
        Returns:
            任务状态信息
        """
        from src.collector.collect_task_scheduler import get_task_status
        return get_task_status(task_id)
    
    def _trigger_immediate_collection(self, stock_codes: List[str]) -> Dict[str, Any]:
        """
        触发立即采集（调用下层模块）
        
        Args:
            stock_codes: 股票代码列表
            
        Returns:
            任务信息
        """
        # 创建采集任务并执行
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
        
        # 更新最后运行时间
        status = self._get_status()
        status['last_run'] = datetime.now().isoformat()
        self._save_status(status)
        
        return {
            'success': result.get('success', False),
            'message': result.get('message', '采集完成'),
            'status': 'completed'
        }
    
    def _get_task_stats(self) -> Dict[str, Any]:
        """
        获取任务统计（调用下层模块）
        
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
                'success_rate': self._calculate_success_rate(all_tasks)
            }
    
    def _calculate_success_rate(self, tasks) -> float:
        """计算成功率"""
        total_runs = sum(t.total_runs for t in tasks)
        if total_runs == 0:
            return 0.0
        
        success_runs = sum(t.success_runs for t in tasks)
        return round(success_runs / total_runs * 100, 2)
