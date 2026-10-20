"""统一行情数据更新 Celery 任务（串行 kline → valuation → block_trade）。"""
from datetime import datetime

from celery import shared_task

from src.market_data.market_data_updater import update_all_market_data
from src.monitor.logger import services_logger as logger


@shared_task(
    bind=True,
    name="src.market_data.market_data_updater_task.update_all_market_data",
    max_retries=0,
    time_limit=5 * 3600,
    soft_time_limit=5 * 3600 - 60,
)
def update_all_market_data_task(self) -> dict:
    logger.info(f"[md_task] 启动统一行情数据更新 (celery_task_id={self.request.id})")
    start_ts = datetime.now()
    try:
        result = update_all_market_data()
        elapsed = (datetime.now() - start_ts).total_seconds()
        logger.info(f"[md_task] 完成: {result.get('step_statuses')}, 耗时 {elapsed:.1f}s")
        return result
    except Exception as e:
        logger.error(f"[md_task] 失败: {e}")
        raise
