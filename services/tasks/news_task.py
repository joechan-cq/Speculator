"""
新闻采集任务实现
"""
from datetime import datetime
from typing import Dict, Any, Optional, List
from services.tasks.base_task import BaseTask, TaskStatus
from src.collector.collector import NewsCollector
from src.collector.task_config_service import TaskConfigService
from services.tasks.registry import task_registry


class NewsCollectionTask(BaseTask):
    """新闻采集任务"""
    
    def __init__(
        self,
        task_id: str,
        config_id: int,
        name: str,
        task_type: str,  # stock/sector/market
        target_code: Optional[str] = None,
        target_name: Optional[str] = None,
        interval: int = 3600,
        enabled: bool = True,
        extra_params: Optional[Dict[str, Any]] = None,
        data_sources: Optional[List[str]] = None
    ):
        super().__init__(
            task_id=task_id,
            task_type=f'news_{task_type}',
            name=name,
            interval=interval,
            enabled=enabled,
            extra_params=extra_params
        )
        
        self.config_id = config_id  # 关联的任务配置 ID
        self.news_task_type = task_type  # stock/sector/market
        self.target_code = target_code
        self.target_name = target_name
        self.data_sources = data_sources or ['eastmoney']
    
    async def execute(self) -> Dict[str, Any]:
        """执行新闻采集"""
        try:
            self.mark_running()
            
            # 执行采集
            collector = NewsCollector()
            
            if self.news_task_type == 'stock':
                result = collector.collect_stock_news(
                    self.target_code, 
                    self.target_name,
                    sources=self.data_sources
                )
            elif self.news_task_type == 'sector':
                result = collector.collect_sector_news(
                    self.target_name,
                    sources=self.data_sources
                )
            elif self.news_task_type == 'market':
                result = collector.collect_market_news()
            else:
                raise ValueError(f"未知的任务类型：{self.news_task_type}")
            
            # 更新统计
            self._update_stats(result)
            
            # 标记成功
            self.mark_success(result)
            
            # 更新配置表
            self._update_config()
            
            return result
            
        except Exception as e:
            error_msg = str(e)
            self.mark_failed(error_msg)
            self._update_config()
            return {'error': error_msg}
    
    def _update_stats(self, result: Dict[str, Any]):
        """更新统计信息"""
        if result and 'inserted' in result:
            self.extra_params['total_news'] = self.extra_params.get('total_news', 0) + result['inserted']
    
    def _update_config(self):
        """更新任务配置表"""
        try:
            with TaskConfigService() as service:
                service.update_task_stats(
                    self.config_id,
                    success=(self.status != TaskStatus.FAILED),
                    news_count=self.last_result.get('inserted', 0) if self.last_result else 0
                )
        except Exception as e:
            # 忽略配置更新失败
            pass
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        data = super().to_dict()
        data.update({
            'config_id': self.config_id,
            'news_task_type': self.news_task_type,
            'target_code': self.target_code,
            'target_name': self.target_name,
            'data_sources': self.data_sources
        })
        return data


def create_news_task_from_config(config_id: int) -> NewsCollectionTask:
    """
    从任务配置创建新闻采集任务
    
    Args:
        config_id: 任务配置 ID
        
    Returns:
        NewsCollectionTask: 新闻采集任务实例
    """
    from datetime import datetime, timedelta
    
    with TaskConfigService() as service:
        config = service.get_task(config_id)
        if not config:
            raise ValueError(f"任务配置不存在：{config_id}")
        
        # 创建任务
        task = NewsCollectionTask(
            task_id=f'news_{config_id}',
            config_id=config_id,
            name=config.name,
            task_type=config.task_type,
            target_code=config.target_code,
            target_name=config.target_name,
            interval=config.collection_interval,
            enabled=config.enabled,
            extra_params=config.extra_params or {},
            data_sources=config.data_sources or ['eastmoney']
        )
        
        # 设置下次执行时间
        if config.next_run:
            # config.next_run 可能是 datetime 对象或字符串
            if isinstance(config.next_run, str):
                task.next_run_time = datetime.fromisoformat(config.next_run)
            else:
                task.next_run_time = config.next_run
        elif config.enabled and config.collection_interval > 0:
            # 如果没有 next_run 但任务已启用，设置为 interval 后
            task.next_run_time = datetime.now() + timedelta(seconds=config.collection_interval)
        
        # 注册任务
        task_registry.register(task)
        
        return task
