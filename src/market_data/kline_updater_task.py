"""K 线数据更新 Celery 任务。

接入平台既有的 Celery + Beat 调度框架，供 `services/celery_config.py` 的
`beat_schedule` 定时调用。也可以手动调用：

    celery -A services.celery_config.celery_app call \
      src.market_data.kline_updater_task.update_kline

"""
from datetime import datetime

from celery import shared_task

from src.market_data.kline_updater import update_all_kline
from src.monitor.logger import services_logger as logger


@shared_task(
    bind=True,
    name="src.market_data.kline_updater_task.update_kline",
    max_retries=0,
    time_limit=4 * 3600,  # 4 小时上限（首次全量约 2.5h）
    soft_time_limit=4 * 3600 - 60,
)
def update_kline(self, max_lookback_days: int = 30) -> dict:
    """
    触发全市场 K 线增量/初始化更新。

    - 日常增量：几分钟内完成
    - 隔日恢复：按缺口自动补齐（上限 max_lookback_days 天）
    - 全新：拉近 30 天，约 2.5 小时

    Returns:
        {ok, skip, empty, fail, total, target_date} 统计
    """
    logger.info(f"[kline_task] 启动 K 线更新 (celery_task_id={self.request.id})")
    start_ts = datetime.now()
    try:
        result = update_all_kline(max_lookback_days=max_lookback_days)
        elapsed = (datetime.now() - start_ts).total_seconds()
        logger.info(f"[kline_task] 完成: {result}, 耗时 {elapsed:.1f}s")
        return result
    except Exception as e:
        logger.error(f"[kline_task] 失败: {e}")
        raise
