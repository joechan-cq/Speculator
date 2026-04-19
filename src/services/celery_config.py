"""
Celery 配置和任务调度
"""
import os
from celery import Celery
from celery.schedules import crontab
from pathlib import Path
import sys

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

# 从配置加载
from config import get_config

config = get_config()

# Celery 配置
celery_app = Celery(
    'speculator',
    broker='redis://localhost:6379/0',  # 使用 Redis 作为消息代理
    backend='redis://localhost:6379/1',  # 使用 Redis 存储任务结果
    include=['src.services.tasks.collector_tasks']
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
        'src.services.tasks.collector_tasks.*': {'queue': 'collector'},
        'src.services.tasks.predictor_tasks.*': {'queue': 'predictor'},
    },
    
    # Worker 配置
    worker_prefetch_multiplier=1,  # 每个 worker 一次只取一个任务
    worker_max_tasks_per_child=1000,  # 每个 worker 处理 1000 个任务后重启
    
    # 定时任务配置（Beat）
    beat_schedule={
        # 示例：每小时执行一次新闻采集（默认不启用，通过 API 动态控制）
        # 'collect-news-hourly': {
        #     'task': 'src.services.tasks.collector_tasks.collect_all_stocks',
        #     'schedule': 3600.0,  # 每 3600 秒
        # },
    },
)

# 自动发现任务
celery_app.autodiscover_tasks(['src.services.tasks'])


def get_celery_app():
    """获取 Celery 应用实例"""
    return celery_app
