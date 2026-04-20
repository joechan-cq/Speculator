"""
新闻采集服务
负责新闻采集的任务调度、状态管理和配置管理
"""
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any
from celery.schedules import crontab
import redis
import json

from .base_service import BaseService
from src.services.celery_config import celery_app
from src.services.tasks.collector_tasks import collect_all_stocks, get_task_status
from config import get_config

config = get_config()


class NewsCollectorService(BaseService):
    """新闻采集服务"""
    
    def __init__(self):
        super().__init__('collector')
        self._schedule_key = "service:collector:schedule"
        self._stats_key = "service:collector:stats"
        
        # 初始化状态
        self._init_status()
    
    def _init_status(self):
        """初始化服务状态"""
        status = self._get_status()
        if status.get('status') == 'unknown':
            self._save_status({
                'service': 'collector',
                'status': 'stopped',
                'started_at': None,
                'last_run': None,
                'next_run': None,
                'total_runs': 0,
                'total_errors': 0,
                'last_error': None,
                'schedule_enabled': False,
                'schedule_interval': config.collector.delay_between_requests,
                'stock_codes': [],
                'config': {
                    'batch_size': config.collector.batch_size,
                    'delay_between_requests': config.collector.delay_between_requests,
                    'max_retries': config.collector.max_retries
                }
            })
    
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
            status = self._get_status()
            
            if status.get('status') == 'running':
                return {
                    'success': False,
                    'message': '服务已在运行中'
                }
            
            # 更新状态
            self._save_status({
                **status,
                'status': 'running',
                'started_at': datetime.now().isoformat(),
                'stock_codes': stock_codes,
                'schedule_enabled': True
            })
            
            # 重新加载所有启用的采集任务到注册表
            from src.services.tasks.init_tasks import initialize_tasks
            initialize_tasks()
            print("✅ 已重新加载采集任务到注册表")
            
            # 如果立即执行，触发一次采集
            if immediate:
                self._trigger_collection(stock_codes)
            
            # 注册定时任务
            self._register_schedule(stock_codes)
            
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
            
            # 更新状态
            self._save_status({
                **status,
                'status': 'stopped',
                'schedule_enabled': False,
                'next_run': None
            })
            
            # 移除定时任务
            self._unregister_schedule()
            
            # 清除任务注册表中的所有采集任务
            from src.services.tasks.registry import task_registry
            from src.services.tasks.news_task import NewsCollectionTask
            
            # 获取所有采集任务的 ID
            task_ids_to_remove = [
                task.task_id for task in task_registry.get_all_tasks()
                if isinstance(task, NewsCollectionTask)
            ]
            
            # 从注册表中移除
            for task_id in task_ids_to_remove:
                task_registry.unregister(task_id)
            
            print(f"✅ 已从任务注册表中移除 {len(task_ids_to_remove)} 个采集任务")
            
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
            stock_codes: 股票代码列表（可选，为空则使用配置的列表）
            
        Returns:
            操作结果
        """
        try:
            # 如果没有指定股票列表，使用配置的列表
            if not stock_codes:
                status = self._get_status()
                stock_codes = status.get('stock_codes', [])
            
            if not stock_codes:
                return {
                    'success': False,
                    'message': '未指定股票代码列表'
                }
            
            # 触发采集任务
            result = self._trigger_collection(stock_codes)
            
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
        
        # 获取统计信息
        stats = self._get_stats()
        status['stats'] = stats
        
        return status
    
    def update_config(self, **kwargs) -> Dict[str, Any]:
        """
        更新服务配置
        
        Args:
            **kwargs: 配置项
            
        Returns:
            操作结果
        """
        try:
            status = self._get_status()
            
            # 更新配置
            if 'config' not in status:
                status['config'] = {}
            
            status['config'].update(kwargs)
            
            # 如果更新了间隔时间，重新注册定时任务
            if 'schedule_interval' in kwargs:
                stock_codes = status.get('stock_codes', [])
                if status.get('schedule_enabled'):
                    self._unregister_schedule()
                    self._register_schedule(stock_codes)
            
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
        获取任务状态
        
        Args:
            task_id: 任务 ID
            
        Returns:
            任务状态信息
        """
        return get_task_status(task_id)
    
    def _trigger_collection(self, stock_codes: List[str]) -> Dict[str, Any]:
        """触发采集任务"""
        # 异步执行任务
        task = collect_all_stocks.delay(stock_codes)
        
        # 更新最后运行时间
        status = self._get_status()
        status['last_run'] = datetime.now().isoformat()
        self._save_status(status)
        
        # 更新统计
        self._increment_stats('total_runs')
        
        return {
            'task_id': task.id,
            'status': 'pending'
        }
    
    def _register_schedule(self, stock_codes: List[str]):
        """注册定时任务"""
        # 这里使用 Celery Beat 的动态任务注册
        # 实际项目中可以使用 django-celery-beat 或 celery-beat 的 API
        # 简化实现：将定时任务信息存储到 Redis，由单独的 beat 进程读取
        
        interval = config.collector.delay_between_requests
        
        schedule_info = {
            'enabled': True,
            'interval': interval,
            'stock_codes': stock_codes,
            'next_run': (datetime.now() + timedelta(seconds=interval)).isoformat()
        }
        
        self.redis_client.setex(
            self._schedule_key,
            86400,
            json.dumps(schedule_info, ensure_ascii=False)
        )
        
        # 更新状态中的下次运行时间
        status = self._get_status()
        status['next_run'] = schedule_info['next_run']
        self._save_status(status)
    
    def _unregister_schedule(self):
        """移除定时任务"""
        self.redis_client.delete(self._schedule_key)
    
    def _get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        stats_data = self.redis_client.get(self._stats_key)
        if stats_data:
            return json.loads(stats_data)
        return {
            'total_runs': 0,
            'total_news_collected': 0,
            'last_24h_runs': 0,
            'last_24h_news': 0
        }
    
    def _increment_stats(self, key: str, value: int = 1):
        """更新统计信息"""
        stats = self._get_stats()
        
        if key in stats:
            stats[key] += value
        else:
            stats[key] = value
        
        self.redis_client.setex(
            self._stats_key,
            86400 * 7,  # 7 天过期
            json.dumps(stats, ensure_ascii=False)
        )
