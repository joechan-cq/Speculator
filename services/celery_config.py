"""
Celery 配置和任务调度
"""
import os
from celery import Celery
from celery.schedules import crontab
from pathlib import Path
import sys

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

# 从配置加载
from config import get_config
from src.monitor.logger import services_logger

config = get_config()

# Celery 配置
celery_app = Celery(
    'speculator',
    broker=f'redis://localhost:{config.ports.redis}/0',  # 使用 Redis 作为消息代理
    backend=f'redis://localhost:{config.ports.redis}/1',  # 使用 Redis 存储任务结果
    include=[
        'src.collector.collect_task_scheduler',  # 采集任务定义
        'src.sentiment.sentiment_task_scheduler',  # 情绪分析任务定义
    ]
)

# Celery 配置优化
celery_app.conf.update(
    # 时区配置
    timezone='Asia/Shanghai',
    enable_utc=True,
    
    # 任务序列化
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    
    # 任务确认
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    
    # 结果过期时间（秒）
    result_expires=3600,
    
    # 任务路由
    task_routes={
        'src.collector.collect_task_scheduler.*': {'queue': 'collector'},
        'src.sentiment.sentiment_task_scheduler.*': {'queue': 'sentiment'},
    },
    
    # Worker 配置
    worker_prefetch_multiplier=1,  # 每个 worker 一次只取一个任务
    worker_max_tasks_per_child=1000,  # 每个 worker 处理 1000 个任务后重启
    
    # 定时任务配置（Beat）
    beat_schedule={
        # 示例：每小时执行一次新闻采集（默认不启用，通过 API 动态控制）
        # 'collect-news-hourly': {
        #     'task': 'src.collector.collect_task_scheduler.collect_all_stocks',
        #     'schedule': 3600.0,  # 每 3600 秒
        # },
    },
)

# 不再自动发现 services.tasks 中的任务
# celery_app.autodiscover_tasks(['services.tasks'])


# Celery Worker 启动时注册心跳
from celery.signals import worker_ready
import threading

@worker_ready.connect
def worker_ready_handler(**kwargs):
    """Worker 就绪时执行"""
    import redis
    from datetime import datetime
    redis_client = redis.Redis(host='localhost', port=config.ports.redis, db=0, decode_responses=True)
    heartbeat_key = "system:heartbeat:celery"
    redis_client.set(heartbeat_key, datetime.now().isoformat(), ex=30)
    services_logger.info("Celery Worker 心跳已注册")
    
    # 启动后台线程定期更新心跳
    def update_heartbeat():
        import time
        while True:
            time.sleep(10)
            try:
                redis_client.set(heartbeat_key, datetime.now().isoformat(), ex=30)
            except Exception as e:
                services_logger.error(f"Celery 心跳更新失败：{e}")
    
    heartbeat_thread = threading.Thread(target=update_heartbeat, daemon=True)
    heartbeat_thread.start()


def get_celery_app():
    """获取 Celery 应用实例"""
    return celery_app
