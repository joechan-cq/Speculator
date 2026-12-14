"""
采集任务调度器
支持三种类型的采集任务：个股、板块、市场
"""
from datetime import datetime
from celery import shared_task
import json
from typing import cast

from src.collector.collector import NewsCollector
from src.collector.collect_task_config_service import TaskConfigService
from src.storage.redis_client import get_redis_client
from config import get_config

from src.monitor.logger import collector_logger as logger
config = get_config()

# Redis 连接（用于状态存储）
redis_client = get_redis_client(db=2)


@shared_task(bind=True, max_retries=3)
def execute_stock_task(self, task_id: int, stock_code: str, stock_name: str = ''):
    """
    执行个股新闻采集任务
    
    Args:
        task_id: 任务配置 ID
        stock_code: 股票代码
        stock_name: 股票名称（可选）
    """
    try:
        logger.debug(f"开始执行个股采集任务：{task_id} - {stock_code}")
        
        # 获取任务配置
        service = TaskConfigService()
        with service:
            service.get_task(task_id)
        
        # 更新任务状态（包含 celery_task_id）
        update_task_status(task_id, 'running', celery_task_id=self.request.id)
        
        # 执行采集（只支持东方财富数据源）
        collector = NewsCollector(db_path=config.database.path)
        result = collector.collect_stock_news(stock_code, stock_name)
        
        # 更新统计
        with TaskConfigService() as service:
            service.update_task_stats(task_id, success=True, news_count=result.get('inserted', 0))
        
        # 更新任务状态
        update_task_status(
            task_id, 
            'success', 
            news_count=result.get('inserted', 0),
            total=result.get('total', 0)
        )
        
        logger.debug(f"个股采集任务完成：{task_id} - 新增 {result.get('inserted', 0)} 条")
        
        return {
            'status': 'success',
            'task_id': task_id,
            'news_count': result.get('inserted', 0),
            'timestamp': datetime.now().isoformat()
        }
        
    except Exception as e:
        logger.error(f"个股采集任务失败：{task_id} - {str(e)}")
        
        # 更新统计
        with TaskConfigService() as service:
            service.update_task_stats(task_id, success=False)
        
        # 更新任务状态
        update_task_status(task_id, 'failed', error=str(e))
        
        # 重试
        retry_count = self.request.retries
        if retry_count < self.max_retries:
            countdown = 60 * (retry_count + 1)  # 指数退避
            raise self.retry(exc=e, countdown=countdown)
        else:
            # 标记任务为禁用
            service = TaskConfigService()
            with service:
                service.disable_task(task_id)


@shared_task(bind=True, max_retries=3)
def execute_sector_task(self, task_id: int, sector_name: str):
    """
    执行板块新闻采集任务
    
    Args:
        task_id: 任务配置 ID
        sector_name: 板块名称
    """
    try:
        logger.debug(f"开始执行板块采集任务：{task_id} - {sector_name}")
        
        # 获取任务配置
        with TaskConfigService() as service:
            service.get_task(task_id)
        
        # 更新任务状态（包含 celery_task_id）
        update_task_status(task_id, 'running', celery_task_id=self.request.id)
        
        # 执行采集（只支持东方财富数据源）
        collector = NewsCollector(db_path=config.database.path)
        result = collector.collect_sector_news(sector_name)
        
        # 更新统计
        with TaskConfigService() as service:
            service.update_task_stats(task_id, success=True, news_count=result.get('inserted', 0))
        
        # 更新任务状态
        update_task_status(
            task_id, 
            'success', 
            news_count=result.get('inserted', 0),
            total=result.get('total', 0)
        )
        
        logger.debug(f"板块采集任务完成：{task_id} - 新增 {result.get('inserted', 0)} 条")
        
        return {
            'status': 'success',
            'task_id': task_id,
            'news_count': result.get('inserted', 0),
            'timestamp': datetime.now().isoformat()
        }
        
    except Exception as e:
        logger.error(f"板块采集任务失败：{task_id} - {str(e)}")
        
        # 更新统计
        with TaskConfigService() as service:
            service.update_task_stats(task_id, success=False)
        
        # 更新任务状态
        update_task_status(task_id, 'failed', error=str(e))
        
        # 重试
        retry_count = self.request.retries
        if retry_count < self.max_retries:
            countdown = 60 * (retry_count + 1)
            raise self.retry(exc=e, countdown=countdown)
        else:
            with TaskConfigService() as service:
                service.disable_task(task_id)


@shared_task(bind=True, max_retries=3)
def execute_announcement_task(self, task_id: int, date: str = ''):
    """
    执行交易所公告采集任务（全市场扫一遍当日公告）

    Args:
        task_id: 任务配置 ID
        date: 公告日期 YYYYMMDD，空则取今天
    """
    try:
        if not date:
            date = datetime.now().strftime('%Y%m%d')

        logger.debug(f"开始执行公告采集任务：{task_id} - date={date}")

        with TaskConfigService() as service:
            task_config = service.get_task(task_id)
            data_sources_val = getattr(task_config, 'data_sources', None) if task_config is not None else None
            source = (list(data_sources_val)[0] if data_sources_val else 'eastmoney')

        update_task_status(task_id, 'running', celery_task_id=self.request.id)

        collector = NewsCollector(db_path=config.database.path)
        result = collector.collect_announcements(date=date, source=source)

        with TaskConfigService() as service:
            service.update_task_stats(task_id, success=True, news_count=result.get('inserted', 0))

        update_task_status(
            task_id,
            'success',
            news_count=result.get('inserted', 0),
            total=result.get('total', 0)
        )

        logger.debug(f"公告采集任务完成：{task_id} - 新增 {result.get('inserted', 0)} 条")

        return {
            'status': 'success',
            'task_id': task_id,
            'news_count': result.get('inserted', 0),
            'timestamp': datetime.now().isoformat()
        }

    except Exception as e:
        logger.error(f"公告采集任务失败：{task_id} - {str(e)}")

        with TaskConfigService() as service:
            service.update_task_stats(task_id, success=False)

        update_task_status(task_id, 'failed', error=str(e))

        retry_count = self.request.retries
        if retry_count < self.max_retries:
            countdown = 60 * (retry_count + 1)
            raise self.retry(exc=e, countdown=countdown)
        else:
            with TaskConfigService() as service:
                service.disable_task(task_id)
            return {
                'status': 'failed',
                'task_id': task_id,
                'error': str(e),
                'timestamp': datetime.now().isoformat(),
            }


@shared_task(bind=True, max_retries=3)
def execute_market_task(self, task_id: int):
    """
    执行市场新闻采集任务
    
    Args:
        task_id: 任务配置 ID
    """
    from src.collector.collect_task_config_service import TaskConfigService

    try:
        logger.debug(f"开始执行市场采集任务：{task_id}")
        
        # 获取任务配置
        from src.collector.collect_task_config_service import TaskConfigService
        with TaskConfigService() as service:
            task_config = service.get_task(task_id)
            # 需要显式检查 task_config 是否为 None，并转换 data_sources 类型
            data_sources_val = getattr(task_config, 'data_sources', None) if task_config is not None else None
            if data_sources_val is not None:
                data_sources = list(data_sources_val)
            else:
                data_sources = ['caixin']
        
        # 更新任务状态（包含 celery_task_id）
        update_task_status(task_id, 'running', celery_task_id=self.request.id)
        
        # 执行采集
        collector = NewsCollector(db_path=config.database.path)
        result = collector.collect_market_news(sources=data_sources)
        
        # 更新统计
        with TaskConfigService() as service:
            service.update_task_stats(task_id, success=True, news_count=result.get('inserted', 0))
        
        # 更新任务状态
        update_task_status(
            task_id, 
            'success', 
            news_count=result.get('inserted', 0),
            total=result.get('total', 0)
        )
        
        logger.debug(f"市场采集任务完成：{task_id} - 新增 {result.get('inserted', 0)} 条")
        
        return {
            'status': 'success',
            'task_id': task_id,
            'news_count': result.get('inserted', 0),
            'timestamp': datetime.now().isoformat()
        }
        
    except Exception as e:
        logger.error(f"市场采集任务失败：{task_id} - {str(e)}")
        
        # 更新统计
        service = TaskConfigService()
        with service:
            service.update_task_stats(task_id, success=False)
        
        # 更新任务状态
        update_task_status(task_id, 'failed', error=str(e))
        
        # 重试
        retry_count = self.request.retries
        if retry_count < self.max_retries:
            countdown = 60 * (retry_count + 1)  # 指数退避
            raise self.retry(exc=e, countdown=countdown)
        else:
            # 标记任务为禁用
            with TaskConfigService() as service:
                service.disable_task(task_id)


def run_task_by_config(task_config):
    """
    根据任务配置执行任务
    
    Args:
        task_config: 任务配置对象（CollectorTaskConfig ORM 或 CollectorTask 对象）
    """
    
    # 兼容 CollectorTask 和 CollectorTaskConfig 两种对象
    if hasattr(task_config, 'task_id'):
        # CollectorTask 对象
        task_id = task_config.task_id
        task_type = task_config.target  # target 字段对应 task_type（stock/sector/market）
        target_code = getattr(task_config, 'target_code', '')
        target_name = getattr(task_config, 'target', '')
    else:
        # CollectorTaskConfig ORM 对象
        task_id = task_config.id
        task_type = task_config.task_type
        target_code = task_config.target_code
        target_name = task_config.target_name
    
    logger.debug(f"开始提交任务：{task_id} - 类型：{task_type}")
    
    try:
        # 标记为运行中
        service = TaskConfigService()
        with service:
            service.start_task(task_id)
        
        # 根据类型执行不同的任务
        if task_type == 'stock':
            _submit_stock_task(task_id, target_code, target_name)
        elif task_type == 'sector':
            _submit_sector_task(task_id, target_name)
        elif task_type == 'market':
            logger.debug(f"提交市场采集任务：{task_id}")
            _submit_market_task(task_id)
        elif task_type == 'announcement':
            logger.debug(f"提交公告采集任务：{task_id}")
            _submit_announcement_task(task_id)
        else:
            logger.error(f"未知的任务类型：{task_type}")
            return
        
        logger.debug(f"任务已提交：{task_id}")
        
    except Exception as e:
        logger.error(f"提交任务失败：{task_id} - {str(e)}", exc_info=True)
        with TaskConfigService() as service:
            service.stop_task(task_id)
        raise


def update_task_status(task_id: int, status: str, **kwargs):
    """
    更新任务状态到 Redis 和数据库
    
    Args:
        task_id: 任务配置 ID
        status: 状态 (running/success/failed)
        **kwargs: 其他状态信息
    """
    # 更新数据库中的 is_running 状态
    with TaskConfigService() as service:
        if status == 'running':
            service.start_task(task_id)
        elif status in ['success', 'failed']:
            service.stop_task(task_id)
    
    # 更新 Redis 中的状态信息
    status_data = {
        'config_id': task_id,
        'status': status,
        'updated_at': datetime.now().isoformat(),
        **kwargs
    }
    
    # 存储到 Redis
    key = f"task:config:status:{task_id}"
    redis_client.setex(
        key, 
        7200,  # 2 小时后过期
        json.dumps(status_data, ensure_ascii=False)
    )


def cancel_task_by_config(task_id: int):
    """
    取消正在执行的采集任务
    
    Args:
        task_id: 任务配置 ID
    """
    from services.celery_config import celery_app
    
    # 从 Redis 获取当前执行的任务 ID
    key = f"task:config:status:{task_id}"
    status_data = cast(str, redis_client.get(key))
    
    if not status_data:
        logger.warning(f"任务 {task_id} 没有运行中的 Celery 任务")
        return
    
    try:
        status_info = json.loads(status_data)
        celery_task_id = status_info.get('celery_task_id')
        
        if not celery_task_id:
            logger.warning(f"任务 {task_id} 没有关联的 Celery 任务 ID")
            return
        
        # 撤销 Celery 任务
        celery_app.control.revoke(celery_task_id, terminate=True)
        logger.debug(f"已取消任务 {task_id} 的 Celery 任务 {celery_task_id}")
        
        # 更新状态
        with TaskConfigService() as service:
            service.stop_task(task_id)
        
        # 更新 Redis 状态
        status_info['status'] = 'cancelled'
        status_info['updated_at'] = datetime.now().isoformat()
        redis_client.setex(
            key,
            7200,
            json.dumps(status_info, ensure_ascii=False)
        )
        
    except Exception as e:
        logger.error(f"取消任务 {task_id} 失败：{e}")
        raise
    
    # 发布状态更新事件
    redis_client.publish(
        'task_config_status_updates',
        json.dumps(status_data, ensure_ascii=False)
    )


def get_task_status(task_id: int) -> dict:
    """
    获取任务状态
    
    Args:
        task_id: 任务配置 ID
        
    Returns:
        dict: 任务状态信息
    """
    key = f"task:config:status:{task_id}"
    data = cast(str, redis_client.get(key))
    
    if data:
        return json.loads(data)
    return {'status': 'unknown', 'config_id': task_id}


def _submit_stock_task(task_id: int, target_code: str, target_name: str):
    """提交股票采集任务"""
    # 使用 cast 告诉类型检查器这是 Celery Task 对象
    task_cls = cast(type, execute_stock_task)
    task_cls.apply_async(
        args=[task_id, target_code, target_name],
        queue='collector'
    )


def _submit_sector_task(task_id: int, target_name: str):
    """提交板块采集任务"""
    task_cls = cast(type, execute_sector_task)
    task_cls.apply_async(
        args=[task_id, target_name],
        queue='collector'
    )


def _submit_market_task(task_id: int):
    """提交市场采集任务"""
    task_cls = cast(type, execute_market_task)
    task_cls.apply_async(
        args=[task_id],
        queue='collector'
    )


def _submit_announcement_task(task_id: int):
    """提交交易所公告采集任务"""
    task_cls = cast(type, execute_announcement_task)
    task_cls.apply_async(
        args=[task_id],
        queue='collector'
    )
