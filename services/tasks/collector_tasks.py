"""
新闻采集相关任务
"""
from datetime import datetime
from celery import shared_task
from celery.utils.log import get_task_logger
import redis
import json

from src.collector.collector import NewsCollector
from config import get_config

logger = get_task_logger(__name__)
config = get_config()

# Redis 连接（用于状态存储）
redis_client = redis.Redis(
    host='localhost',
    port=6379,
    db=2,
    decode_responses=True
)


@shared_task(bind=True, max_retries=3)
def collect_stock_news(self, stock_code: str):
    """
    采集单只股票新闻（异步任务）
    
    Args:
        stock_code: 股票代码
    """
    try:
        logger.info(f"开始采集股票 {stock_code} 的新闻")
        
        # 更新任务状态
        update_task_status(self.request.id, 'running', stock_code=stock_code)
        
        # 执行采集
        collector = NewsCollector(db_path=config.database.path)
        result = collector.collect_stock_news(stock_code)
        
        # 更新任务状态
        update_task_status(
            self.request.id, 
            'success', 
            stock_code=stock_code,
            news_count=len(result) if result else 0
        )
        
        logger.info(f"股票 {stock_code} 新闻采集完成：{len(result) if result else 0} 条")
        
        return {
            'status': 'success',
            'stock_code': stock_code,
            'news_count': len(result) if result else 0,
            'timestamp': datetime.now().isoformat()
        }
        
    except Exception as e:
        logger.error(f"采集股票 {stock_code} 新闻失败：{str(e)}")
        
        # 更新任务状态
        update_task_status(
            self.request.id, 
            'failed', 
            stock_code=stock_code,
            error=str(e)
        )
        
        # 重试
        raise self.retry(exc=e, countdown=60)  # 60 秒后重试


@shared_task(bind=True)
def collect_all_stocks(self, stock_codes: list):
    """
    批量采集多只股票新闻（异步任务）
    
    Args:
        stock_codes: 股票代码列表
    """
    try:
        logger.info(f"开始批量采集 {len(stock_codes)} 只股票的新闻")
        
        # 更新任务状态
        update_task_status(self.request.id, 'running', total_stocks=len(stock_codes))
        
        results = []
        for i, stock_code in enumerate(stock_codes, 1):
            logger.info(f"进度：{i}/{len(stock_codes)} - 采集 {stock_code}")
            
            # 调用单个股票采集任务
            result = collect_stock_news.delay(stock_code)
            results.append(result.get(timeout=300))  # 5 分钟超时
            
            # 避免请求过快
            if i < len(stock_codes):
                import time
                time.sleep(config.collector.delay_between_requests)
        
        # 更新任务状态
        update_task_status(
            self.request.id, 
            'success', 
            completed_stocks=len(results),
            total_news=sum(r.get('news_count', 0) for r in results)
        )
        
        logger.info(f"批量采集完成：共 {len(results)} 只股票")
        
        return {
            'status': 'success',
            'total_stocks': len(stock_codes),
            'completed_stocks': len(results),
            'total_news': sum(r.get('news_count', 0) for r in results),
            'timestamp': datetime.now().isoformat()
        }
        
    except Exception as e:
        logger.error(f"批量采集失败：{str(e)}")
        
        update_task_status(
            self.request.id, 
            'failed', 
            error=str(e)
        )
        
        raise self.retry(exc=e, countdown=120)


def update_task_status(task_id: str, status: str, **kwargs):
    """
    更新任务状态到 Redis
    
    Args:
        task_id: 任务 ID
        status: 状态 (running/success/failed)
        **kwargs: 其他状态信息
    """
    status_data = {
        'task_id': task_id,
        'status': status,
        'updated_at': datetime.now().isoformat(),
        **kwargs
    }
    
    # 存储到 Redis
    key = f"task:status:{task_id}"
    redis_client.setex(
        key, 
        3600,  # 1 小时后过期
        json.dumps(status_data, ensure_ascii=False)
    )
    
    # 发布状态更新事件（WebSocket 会订阅）
    redis_client.publish(
        'task_status_updates',
        json.dumps(status_data, ensure_ascii=False)
    )


def get_task_status(task_id: str) -> dict:
    """
    获取任务状态
    
    Args:
        task_id: 任务 ID
        
    Returns:
        任务状态信息
    """
    key = f"task:status:{task_id}"
    data = redis_client.get(key)
    
    if data:
        return json.loads(data)
    else:
        return {
            'task_id': task_id,
            'status': 'unknown',
            'message': '任务不存在或已过期'
        }
