"""
任务调度器
直接从 DB 查询到期任务，提交 Celery 执行，执行后更新 next_run。
不依赖内存注册表，启用/禁用/删除操作立即生效，状态永远与 DB 一致。
"""
import asyncio
import json
import time
from datetime import datetime
from typing import Optional, cast, Dict

from croniter import croniter
from sqlalchemy import update as sa_update

from src.storage.sqlalchemy_db import get_database
from src.storage.task import SentimentTaskConfig, CollectorTaskConfig, DailyReportConfig
from src.storage.redis_client import get_redis_client
from src.monitor.logger import services_logger
from config import get_config

redis_client = get_redis_client(db=2)


def _calc_next_run(cron_expr: str) -> Optional[datetime]:
    try:
        return croniter(cron_expr, datetime.now()).get_next(datetime)
    except Exception:
        return None


class SimpleTaskScheduler:
    """简单任务调度器"""

    def __init__(self, check_interval: int = 10):
        self.check_interval = check_interval
        self.running = False
        self._task: Optional[asyncio.Task] = None
        self._last_running_err: Dict[str, float] = {}

    async def start(self):
        self.running = True
        await self._reset_overdue_tasks()
        self._task = asyncio.create_task(self._run())
        services_logger.info(f"任务调度器已启动（检查间隔：{self.check_interval}秒）")

    async def _reset_overdue_tasks(self):
        """系统重启时将所有过期的 next_run 重置为下一个调度时间，避免启动即触发"""
        now = datetime.now()
        cfg = get_config()
        db = get_database(cfg.database.path)
        reset_count = 0
        with db.session_scope() as session:
            for task in session.query(SentimentTaskConfig).filter(
                SentimentTaskConfig.enabled == True,  # noqa: E712
                (SentimentTaskConfig.is_deleted == False) | (SentimentTaskConfig.is_deleted == None),  # noqa: E711,E712
                SentimentTaskConfig.cron_expression != None,  # noqa: E711
            ).all():
                if cast(Optional[datetime], task.next_run) is None or cast(datetime, task.next_run) <= now:
                    new_next_run = _calc_next_run(str(task.cron_expression))
                    session.execute(
                        sa_update(SentimentTaskConfig)
                        .where(SentimentTaskConfig.id == task.id)
                        .values(next_run=new_next_run)
                    )
                    reset_count += 1

            for task in session.query(CollectorTaskConfig).filter(
                CollectorTaskConfig.enabled == True,  # noqa: E712
                (CollectorTaskConfig.is_deleted == False) | (CollectorTaskConfig.is_deleted == None),  # noqa: E711,E712
                CollectorTaskConfig.cron_expression != None,  # noqa: E711
            ).all():
                if cast(Optional[datetime], task.next_run) is None or cast(datetime, task.next_run) <= now:
                    new_next_run = _calc_next_run(str(task.cron_expression))
                    session.execute(
                        sa_update(CollectorTaskConfig)
                        .where(CollectorTaskConfig.id == task.id)
                        .values(next_run=new_next_run, is_running=False)
                    )
                    reset_count += 1

            for task in session.query(DailyReportConfig).filter(
                DailyReportConfig.enabled == True,  # noqa: E712
                DailyReportConfig.cron_expression != None,  # noqa: E711
            ).all():
                if cast(Optional[datetime], task.next_run) is None or cast(datetime, task.next_run) <= now:
                    new_next_run = _calc_next_run(str(task.cron_expression))
                    session.execute(
                        sa_update(DailyReportConfig)
                        .where(DailyReportConfig.id == task.id)
                        .values(next_run=new_next_run)
                    )
                    reset_count += 1

            session.commit()

        if reset_count:
            services_logger.info(f"调度器启动：已重置 {reset_count} 个过期任务的下次执行时间")

    async def stop(self):
        services_logger.info("调度器 stop() 开始，设置 running=False")
        self.running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        services_logger.info("调度器 stop() 完成，_run task 已结束")

    async def _run(self):
        services_logger.debug(f"调度器 _run 启动，task id={id(asyncio.current_task())}")
        while self.running:
            try:
                await self._check_and_execute_tasks()
                await asyncio.sleep(self.check_interval)
            except asyncio.CancelledError:
                services_logger.info("调度器 _run 收到 CancelledError，正常退出")
                raise
            except Exception as e:
                import traceback
                services_logger.error(
                    f"调度器执行出错（running={self.running}）：{e}\n{traceback.format_exc()}"
                )
                if self.running:
                    await asyncio.sleep(self.check_interval)
        services_logger.info("调度器 _run while 循环正常结束（running=False）")

    def _is_task_running(self, task_id: int, task_type: str = "") -> bool:
        try:
            keys = [f"task:config:status:{task_id}"]
            if task_type:
                keys.append(f"task:status:{task_type}:{task_id}")
            else:
                keys.append(f"task:status:{task_id}")
            for key in keys:
                data = redis_client.get(key)
                if data and json.loads(str(data)).get('status') == 'running':
                    return True
        except Exception as e:
            # Redis 抖动时每 tick 每任务都会命中，节流：同种异常类型 60s 内只打一次 warning（带堆栈）。
            # key 只用 type(e).__name__，避免 str(e) 里混入 host/task_id 等导致节流失效和 dict 膨胀。
            _sig = type(e).__name__
            _now = time.monotonic()
            _last = self._last_running_err.get(_sig, 0.0)
            if _now - _last >= 60.0:
                self._last_running_err[_sig] = _now
                services_logger.warning(
                    f"[scheduler] _is_task_running 查询失败 task_id={task_id} type={task_type!r}: "
                    f"{_sig}: {e}",
                    exc_info=True,
                )
            else:
                services_logger.debug(
                    f"[scheduler] _is_task_running 失败(节流) task_id={task_id}: {_sig}: {e}"
                )
        return False

    async def _check_and_execute_tasks(self):
        if not self.running:
            return
        now = datetime.now()
        cfg = get_config()
        db = get_database(cfg.database.path)

        # Phase 1: update next_run in DB and collect tasks to submit.
        # MUST be done in its own session that commits BEFORE any _submit_* call.
        # Reason: _submit_* calls TaskConfigService which opens another session_scope on
        # the same scoped_session. Because scoped_session returns the same session per
        # thread, the inner session.close() would expunge all ORM objects from the outer
        # session, causing the task.next_run assignment to be silently lost.
        sentiment_to_submit = []
        collector_to_submit = []
        daily_to_submit = []

        with db.session_scope() as session:
            for task in session.query(SentimentTaskConfig).filter(
                SentimentTaskConfig.enabled == True,  # noqa: E712
                (SentimentTaskConfig.is_deleted == False) | (SentimentTaskConfig.is_deleted == None),  # noqa: E711,E712
                SentimentTaskConfig.cron_expression != None,  # noqa: E711
                SentimentTaskConfig.next_run != None,  # noqa: E711
                SentimentTaskConfig.next_run <= now,
            ).all():
                if self._is_task_running(task.id, "sentiment"):  # type: ignore[arg-type]
                    continue
                new_next_run = _calc_next_run(str(task.cron_expression))
                session.execute(
                    sa_update(SentimentTaskConfig)
                    .where(SentimentTaskConfig.id == task.id)
                    .values(next_run=new_next_run)
                    .execution_options(synchronize_session=False)
                )
                task.next_run = new_next_run  # type: ignore[assignment]
                session.expunge(task)  # detach before commit so attributes aren't expired
                sentiment_to_submit.append(task)

            for task in session.query(CollectorTaskConfig).filter(
                CollectorTaskConfig.enabled == True,  # noqa: E712
                (CollectorTaskConfig.is_deleted == False) | (CollectorTaskConfig.is_deleted == None),  # noqa: E711,E712
                CollectorTaskConfig.cron_expression != None,  # noqa: E711
                CollectorTaskConfig.next_run != None,  # noqa: E711
                CollectorTaskConfig.next_run <= now,
            ).all():
                if self._is_task_running(task.id, "collector"):  # type: ignore[arg-type]
                    continue
                new_next_run = _calc_next_run(str(task.cron_expression))
                session.execute(
                    sa_update(CollectorTaskConfig)
                    .where(CollectorTaskConfig.id == task.id)
                    .values(next_run=new_next_run)
                    .execution_options(synchronize_session=False)
                )
                task.next_run = new_next_run  # type: ignore[assignment]
                session.expunge(task)  # detach before commit so attributes aren't expired
                collector_to_submit.append(task)

            for task in session.query(DailyReportConfig).filter(
                DailyReportConfig.enabled == True,  # noqa: E712
                DailyReportConfig.cron_expression != None,  # noqa: E711
                DailyReportConfig.next_run != None,  # noqa: E711
                DailyReportConfig.next_run <= now,
            ).all():
                if self._is_task_running(task.id, "daily_report"):  # type: ignore[arg-type]
                    continue
                new_next_run = _calc_next_run(str(task.cron_expression))
                session.execute(
                    sa_update(DailyReportConfig)
                    .where(DailyReportConfig.id == task.id)
                    .values(next_run=new_next_run)
                    .execution_options(synchronize_session=False)
                )
                task.next_run = new_next_run  # type: ignore[assignment]
                session.expunge(task)  # detach before commit so attributes aren't expired
                daily_to_submit.append(task)

            session.commit()  # 在提交 Celery 之前确保 next_run 已写入 DB

        # Phase 2: submit to Celery using detached (attribute-cached) task objects.
        for task in sentiment_to_submit:
            self._submit_sentiment(task)
        for task in collector_to_submit:
            self._submit_collector(task)
        for task in daily_to_submit:
            self._submit_daily_report(task)

    def _submit_sentiment(self, task: SentimentTaskConfig) -> None:
        try:
            from typing import cast
            from src.sentiment.sentiment_task_scheduler import execute_sentiment_task
            celery_task = cast(type, execute_sentiment_task).apply_async(
                args=[task.id, task.name, task.time_range_hours, task.batch_size, task.cron_expression],
                queue='sentiment'
            )
            services_logger.info(
                f"调度器提交情绪分析任务：{task.name} (ID: {task.id}), Celery: {celery_task.id}"
            )
        except Exception as e:
            services_logger.error(f"提交情绪分析任务失败：{task.name} - {e}")

    def _submit_collector(self, task: CollectorTaskConfig) -> None:
        try:
            from src.collector.collect_task_scheduler import run_task_by_config
            run_task_by_config(task)
            services_logger.debug(f"调度器提交采集任务：{task.name} (ID: {task.id})")
        except Exception as e:
            services_logger.error(f"提交采集任务失败：{task.name} - {e}")

    def _submit_daily_report(self, task: DailyReportConfig) -> None:
        try:
            import json as _json
            from src.tasks.daily_report_task import DailyReportTask

            sectors = []
            stocks = []
            if task.sectors:  # type: ignore[truthy-function]
                try:
                    sectors = _json.loads(task.sectors) if isinstance(task.sectors, str) else task.sectors  # type: ignore[arg-type]
                except Exception as e:
                    services_logger.warning(
                        f"[scheduler] DailyReport task_id={task.id} sectors JSON 解析失败，将按空列表处理: "
                        f"{type(e).__name__}: {e} | 原值:{str(task.sectors)[:200]!r}"
                    )
            if task.stocks:  # type: ignore[truthy-function]
                try:
                    stocks = _json.loads(task.stocks) if isinstance(task.stocks, str) else task.stocks  # type: ignore[arg-type]
                except Exception as e:
                    services_logger.warning(
                        f"[scheduler] DailyReport task_id={task.id} stocks JSON 解析失败，将按空列表处理: "
                        f"{type(e).__name__}: {e} | 原值:{str(task.stocks)[:200]!r}"
                    )

            config_data = {
                'cron_expression': task.cron_expression,
                'sectors': sectors,
                'stocks': stocks,
                'kline_period': task.kline_period,
                'kline_pred_len': task.kline_pred_len,
            }
            task_instance = DailyReportTask(int(task.id), "daily_report", config_data, True)  # type: ignore[arg-type]
            asyncio.create_task(task_instance.execute())
            services_logger.debug(f"调度器提交日报任务 (ID: {task.id})")
        except Exception as e:
            services_logger.error(f"提交日报任务失败：{e}")


# 全局调度器实例
scheduler = SimpleTaskScheduler(check_interval=10)
