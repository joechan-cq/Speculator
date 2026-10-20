"""估值数据更新 Celery 任务。"""
from datetime import datetime

from celery import shared_task

from src.market_data.valuation_updater import update_all_valuation
from src.monitor.logger import services_logger as logger


@shared_task(
    bind=True,
    name="src.market_data.valuation_updater_task.update_valuation",
    max_retries=0,
    time_limit=4 * 3600,
    soft_time_limit=4 * 3600 - 60,
)
def update_valuation(self, max_lookback_days: int = 750) -> dict:
    logger.info(f"[val_task] 启动 valuation 更新 (celery_task_id={self.request.id})")
    start_ts = datetime.now()
    try:
        result = update_all_valuation(max_lookback_days=max_lookback_days)
        elapsed = (datetime.now() - start_ts).total_seconds()
        logger.info(f"[val_task] 完成: {result}, 耗时 {elapsed:.1f}s")
        return result
    except Exception as e:
        logger.error(f"[val_task] 失败: {e}")
        raise
