"""大宗交易"近一月活跃榜"更新 Celery 任务。"""
from datetime import datetime

from celery import shared_task

from src.market_data.block_trade_updater import update_block_trade_active
from src.monitor.logger import services_logger as logger


@shared_task(
    bind=True,
    name="src.market_data.block_trade_updater_task.update_block_trade",
    max_retries=0,
    time_limit=600,
)
def update_block_trade(self) -> dict:
    logger.info(f"[blk_task] 启动 block_trade 更新 (celery_task_id={self.request.id})")
    try:
        result = update_block_trade_active()
        logger.info(f"[blk_task] 完成: {result}")
        return result
    except Exception as e:
        logger.error(f"[blk_task] 失败: {e}")
        raise
