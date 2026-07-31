"""
wakeup_service.py — 交易 Agent 唤醒后台服务
随系统启动常驻，定期轮询 wakeup_tasks 表，到期时驱动 TradingAgent 执行。

集成方式：
    app.py startup  → wakeup_service.start()
    app.py shutdown → await wakeup_service.stop()
"""
import asyncio
from datetime import datetime
from typing import Any, Optional

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from .database.schedule_models import WakeupTask

from src.monitor.logger import agent_logger as logger

DEFAULT_DB_URL = "sqlite:///data/trading_agent.sqlite"
DEFAULT_POLL_INTERVAL = 30  # 秒，无需更短——唤醒时间精度是分钟级


class WakeupService:
    """
    唤醒服务

    职责：
    - 定期（默认 30s）轮询 wakeup_tasks 表
    - 发现到期的 pending 任务 → 原子标记为 running → 异步执行
    - 执行完成 → 标记为 executed；失败 → 标记为 failed

    由 app.py 在系统启动时创建单例并 start()，关闭时 stop()。
    """

    def __init__(
        self,
        db_url: str = DEFAULT_DB_URL,
        poll_interval: int = DEFAULT_POLL_INTERVAL,
        llm_client: Optional[Any] = None,
    ):
        self.db_url = db_url
        self.poll_interval = poll_interval
        self.llm_client = llm_client
        self.engine = create_engine(db_url)
        self.SessionLocal = sessionmaker(bind=self.engine)
        self._task: Optional[asyncio.Task] = None
        self._running = False

    # ------------------------------------------------------------------
    # 生命周期
    # ------------------------------------------------------------------

    def start(self) -> None:
        """启动后台轮询（必须在 asyncio 事件循环中调用）"""
        if self._running:
            logger.warning("WakeupService 已在运行中，跳过重复启动")
            return
        self._cleanup_stale_tasks()
        self._running = True
        self._task = asyncio.create_task(self._poll_loop())
        logger.info(f"WakeupService 已启动（轮询间隔 {self.poll_interval}s）")

    def _cleanup_stale_tasks(self) -> None:
        """启动时清理过期/遗留任务：
        - scheduled_time 已过去的 pending/running 任务直接删除（避免堆积执行）
        - running 状态任务视为进程崩溃遗留，也一并删除
        """
        now = datetime.now()
        with self.SessionLocal() as session:
            stale = session.query(WakeupTask).filter(
                WakeupTask.status.in_(["pending", "running"]),
                WakeupTask.scheduled_time < now,
            ).all()
            count = len(stale)
            for task in stale:
                session.delete(task)
            session.commit()
        if count > 0:
            logger.info(f"WakeupService: 启动时清理了 {count} 个过期任务")

    async def stop(self) -> None:
        """优雅停止服务"""
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        logger.info("WakeupService 已停止")

    # ------------------------------------------------------------------
    # 轮询主循环
    # ------------------------------------------------------------------

    async def _poll_loop(self) -> None:
        while self._running:
            try:
                await self._check_and_execute()
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"WakeupService 轮询异常: {e}")
            await asyncio.sleep(self.poll_interval)

    def _ensure_daily_summary_scheduled(self) -> None:
        """每天盘后固定价格交易结束后 (15:35) 注入一次盘后总结任务，幂等，跳过周末。"""
        now = datetime.now()
        if now.weekday() >= 5:
            return
        target = now.replace(hour=15, minute=35, second=0, microsecond=0)
        if now >= target:
            return
        task_id = f"daily_summary_{now.strftime('%Y%m%d')}"
        with self.SessionLocal() as session:
            exists = session.query(WakeupTask).filter(WakeupTask.task_id == task_id).first()
            if not exists:
                session.add(WakeupTask(
                    task_id=task_id,
                    symbol="",
                    scheduled_time=target,
                    wake_reason="post_market_summary",
                    status="pending",
                ))
                session.commit()
                logger.info(f"已注入今日盘后总结任务: {target}")

    def _ensure_pre_market_scheduled(self) -> None:
        """每天开盘前 (09:15) 注入一次盘前分析任务，幂等，跳过周末。"""
        from datetime import timedelta
        now = datetime.now()
        if now.weekday() >= 5:
            return
        target = now.replace(hour=9, minute=15, second=0, microsecond=0)
        if now >= target:
            return
        task_id = f"pre_market_{now.strftime('%Y%m%d')}"
        window = timedelta(minutes=2)
        with self.SessionLocal() as session:
            # 已有同 task_id 的任务，直接跳过
            exists = session.query(WakeupTask).filter(WakeupTask.task_id == task_id).first()
            if exists:
                return
            # 目标时间 ±2 分钟内已有其他 pending 任务（如 LLM 手动设置的 9:15 唤醒），跳过创建
            conflict = session.query(WakeupTask).filter(
                WakeupTask.status == "pending",
                WakeupTask.scheduled_time >= target - window,
                WakeupTask.scheduled_time <= target + window,
            ).first()
            if conflict is not None:
                return
            session.add(WakeupTask(
                task_id=task_id,
                symbol="",
                scheduled_time=target,
                wake_reason="pre_market_analysis",
                status="pending",
            ))
            session.commit()
            logger.info(f"已注入今日盘前分析任务: {target}")

    async def _check_and_execute(self) -> None:
        """
        查询到期任务并原子 claim，防止重复执行。

        SQLite 在同一个事务内串行写入，read-then-update 是安全的
        （单进程场景）。
        """
        self._ensure_daily_summary_scheduled()
        self._ensure_pre_market_scheduled()
        now = datetime.now()

        with self.SessionLocal() as session:
            due_tasks = (
                session.query(WakeupTask)
                .filter(
                    WakeupTask.status == "pending",
                    WakeupTask.scheduled_time <= now,
                )
                .all()
            )

            if not due_tasks:
                return

            # 在同一事务内标记为 running，防止下轮重复领取
            tasks_to_run = []
            for task in due_tasks:
                task.status = "running"  # type: ignore[assignment]
                tasks_to_run.append({
                    "task_id": task.task_id,
                    "symbol": task.symbol,
                    "wake_reason": task.wake_reason or "",
                    "market_condition": task.market_condition or "",
                    "action_plan": task.action_plan or "",
                })
            session.commit()

        logger.info(f"WakeupService: 发现 {len(tasks_to_run)} 个到期任务")
        for task_info in tasks_to_run:
            asyncio.create_task(self._execute_task(task_info))

    # ------------------------------------------------------------------
    # 任务执行
    # ------------------------------------------------------------------

    async def _execute_task(self, task_info: dict) -> None:
        """执行单个唤醒任务，将完整 wakeup 上下文传入 agent"""
        task_id = task_info["task_id"]
        symbol = task_info["symbol"]
        wake_reason = task_info.get("wake_reason", "")
        logger.info(f"WakeupService: 执行任务 {task_id}，标的 {symbol}")

        # 发送微信通知（执行时只告知启动，不重复原因）
        try:
            from src.notifier import get_notification_service
            now_str = datetime.now().strftime('%m-%d %H:%M')
            asyncio.create_task(get_notification_service().send(
                f"⏰ Agent 已启动 {now_str}"
            ))
        except Exception:
            pass

        # 接入 TradingService 的日志推送，让前端 WebSocket 能看到执行日志
        try:
            from services.services.trading_service import get_trading_service
            trading_service = get_trading_service()
        except Exception:
            trading_service = None

        def push(log: dict) -> None:
            if trading_service:
                trading_service._push_log(log)

        try:
            from .trading_agent import TradingAgent
            agent = TradingAgent(llm_client=self.llm_client)
            async for event in agent.analyze_and_trade(
                symbol=symbol,
                wakeup_context=task_info,
            ):
                # 转发给前端
                if trading_service:
                    log_entry = trading_service._event_to_log(event)
                    if log_entry:
                        push(log_entry)

            self._set_status(task_id, "executed")
            logger.info(f"WakeupService: 任务 {task_id} 执行完成")
            push({
                "time": datetime.now().isoformat(),
                "type": "system",
                "message": "Agent 执行完成",
            })

        except Exception as e:
            logger.error(f"WakeupService: 任务 {task_id} 执行失败: {e}")
            self._set_status(task_id, "failed")
            push({
                "time": datetime.now().isoformat(),
                "type": "error",
                "message": f"WakeupService 执行失败：{e}",
            })
        finally:
            # 无论成功/失败，都发送本次会话结束通知（含持仓快照 + 下次唤醒时间）
            asyncio.create_task(self._notify_position_summary())

    async def _notify_position_summary(self) -> None:
        """查询最新持仓快照并发送微信通知"""
        try:
            from src.agents.trading_agent.database import HistoryQuery, TradingDBManager
            from src.agents.trading_agent.database.models import PnlPosition
            from src.notifier import get_notification_service

            snapshots = HistoryQuery().get_pnl_trend(limit=1)
            if not snapshots:
                return

            s = snapshots[0]
            snapshot_id = s.get('snapshot_id', '')
            now_str = datetime.now().strftime('%m-%d %H:%M')
            total_assets = s.get('total_assets')
            cash = s.get('cash_available')
            pnl_pct = s.get('total_pnl_pct')
            pnl_amt = s.get('total_pnl_amount')

            # 查该快照的持仓明细
            db = TradingDBManager()
            positions = []
            with db.db.session_scope() as session:
                rows = session.query(PnlPosition).filter(
                    PnlPosition.snapshot_id == snapshot_id,
                    PnlPosition.volume > 0
                ).all()
                positions = [r.to_dict() for r in rows]

            def fmt_pct(v) -> str:
                if v is None:
                    return "N/A"
                return f"{(v * 100):+.2f}%"

            pnl_str = f"{pnl_amt:+.0f}元（{fmt_pct(pnl_pct)}）" if pnl_amt is not None else "N/A"
            assets_str = f"¥{total_assets:,.0f}" if total_assets else "N/A"
            cash_str = f"¥{cash:,.0f}" if cash else "N/A"

            lines = [
                f"📋 持仓快照 {now_str}",
                f"总资产：{assets_str}  可用：{cash_str}",
                f"总浮盈亏：{pnl_str}",
            ]

            if positions:
                lines.append("─" * 16)
                for p in positions:
                    code = p.get('stock_code', '')
                    name = p.get('stock_name', '')
                    vol = p.get('volume', 0)
                    pp = p.get('pnl_pct')
                    pa = p.get('pnl_amount')
                    pp_str = fmt_pct(pp) if pp is not None else ""
                    pa_str = f"{pa:+.0f}元" if pa is not None else ""
                    lines.append(f"{name}({code}) {vol}股  {pp_str} {pa_str}")
            else:
                lines.append("当前空仓")

            # 附上下次唤醒时间
            lines.append("─" * 16)
            next_wake = self._get_next_pending_wakeup()
            if next_wake:
                lines.append(f"⏭️ 下次唤醒：{next_wake.strftime('%m-%d %H:%M')}")
            else:
                lines.append("⏭️ 下次唤醒：（无排期）")

            await get_notification_service().send("\n".join(lines))
        except Exception as e:
            logger.warning(f"[WakeupService] 持仓通知发送失败：{e}")

    def _get_next_pending_wakeup(self) -> Optional[datetime]:
        """查询数据库中最近一个 pending 状态的 wakeup task 的 scheduled_time"""
        try:
            with self.SessionLocal() as session:
                row = (
                    session.query(WakeupTask)
                    .filter(WakeupTask.status == "pending")
                    .order_by(WakeupTask.scheduled_time.asc())
                    .first()
                )
                return row.scheduled_time if row else None  # type: ignore[return-value]
        except Exception as e:
            logger.warning(f"[WakeupService] 查询下次唤醒时间失败：{e}")
            return None

    def _set_status(self, task_id: str, status: str) -> None:
        try:
            with self.SessionLocal() as session:
                task = session.query(WakeupTask).filter(WakeupTask.task_id == task_id).first()
                if task:
                    task.status = status  # type: ignore[assignment]
                    task.executed_at = datetime.now()  # type: ignore[assignment]
                    session.commit()
        except Exception as e:
            logger.error(f"WakeupService: 更新任务状态失败 {task_id} → {status}: {e}")


# 全局单例，由 app.py 初始化
wakeup_service = WakeupService()
