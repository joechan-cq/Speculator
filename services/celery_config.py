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


def _build_beat_schedule() -> dict:
    """从 config.yaml 的 scheduler 段构建 beat_schedule；enabled=false 则返回空。"""
    md = config.get('scheduler.market_data_update', {}) or {}
    if not md.get('enabled', True):
        services_logger.info("[beat] market_data_update 已禁用，跳过定时注册")
        return {}
    hour = int(md.get('hour', 19))
    minute = int(md.get('minute', 0))
    services_logger.info(f"[beat] market_data_update 已注册：周一至周五 {hour:02d}:{minute:02d}")
    return {
        'market-data-daily-update': {
            'task': 'src.market_data.market_data_updater_task.update_all_market_data',
            'schedule': crontab(hour=hour, minute=minute, day_of_week='mon-fri'),
        },
    }


# Celery 配置
celery_app = Celery(
    'speculator',
    broker=f'redis://localhost:{config.ports.redis}/0',  # 使用 Redis 作为消息代理
    backend=f'redis://localhost:{config.ports.redis}/1',  # 使用 Redis 存储任务结果
    include=[
        'src.collector.collect_task_scheduler',  # 采集任务定义
        'src.sentiment.sentiment_task_scheduler',  # 情绪分析任务定义
        'src.market_data.kline_updater_task',  # K 线（单独触发用）
        'src.market_data.valuation_updater_task',  # 估值（单独触发用）
        'src.market_data.block_trade_updater_task',  # 大宗（单独触发用）
        'src.market_data.market_data_updater_task',  # 统一编排（Beat 用）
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
        'src.market_data.market_data_updater_task.*': {'queue': 'collector'},
        'src.market_data.kline_updater_task.*': {'queue': 'collector'},
        'src.market_data.valuation_updater_task.*': {'queue': 'collector'},
        'src.market_data.block_trade_updater_task.*': {'queue': 'collector'},
    },
    
    # Worker 配置
    worker_prefetch_multiplier=1,  # 每个 worker 一次只取一个任务
    worker_max_tasks_per_child=1000,  # 每个 worker 处理 1000 个任务后重启
    
    # 定时任务配置（Beat）——从 config.yaml 的 scheduler 段读取，支持前端修改+重启生效
    beat_schedule=_build_beat_schedule(),
)

# 不再自动发现 services.tasks 中的任务
# celery_app.autodiscover_tasks(['services.tasks'])


# Celery Worker 启动时注册心跳
from celery.signals import worker_ready
import threading

@worker_ready.connect
def worker_ready_handler(**kwargs):
    """Worker 就绪时执行"""
    from datetime import datetime
    from src.storage.redis_client import get_redis_client
    redis_client = get_redis_client(db=0)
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
