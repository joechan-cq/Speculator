"""
微信指令分发器
注册格式：@register("关键词") async def cmd_xxx() -> str
"""
from typing import Callable, Optional
from src.monitor.logger import get_logger

logger = get_logger("notifier")

_COMMANDS: dict[str, Callable] = {}


def register(keyword: str):
    """注册指令装饰器"""
    def decorator(fn: Callable):
        _COMMANDS[keyword] = fn
        return fn
    return decorator


async def dispatch(text: str) -> Optional[str]:
    """匹配指令并执行，返回回复内容；无匹配返回 None"""
    text = text.strip()
    fn = _COMMANDS.get(text)
    if fn is None:
        return None
    try:
        return await fn()
    except Exception as e:
        logger.error(f"[WeChatCommand] 指令 '{text}' 执行失败：{e}")
        return f"❌ 指令执行失败：{e}"


# ──────────────────────────────────────────────
# 内置指令
# ──────────────────────────────────────────────

@register("帮助")
async def cmd_help() -> str:
    cmds = "\n".join(f"• {k}" for k in _COMMANDS)
    return f"📖 可用指令：\n{cmds}"


@register("计划唤醒任务")
async def cmd_wakeup_tasks() -> str:
    try:
        from src.agents.trading_agent.database.schedule_models import WakeupTask
        from src.agents.trading_agent.database import TradingDBManager
        from datetime import datetime

        db = TradingDBManager()
        with db.db.session_scope() as session:
            tasks = (
                session.query(WakeupTask)
                .filter(WakeupTask.status == "pending")
                .order_by(WakeupTask.scheduled_time)
                .all()
            )
            if not tasks:
                return "📭 当前没有计划中的唤醒任务"

            lines = [f"📅 计划唤醒任务（{len(tasks)} 条）"]
            now = datetime.now()
            for t in tasks:
                scheduled = t.scheduled_time
                if scheduled is None:
                    diff, time_str = 0, "—"
                else:
                    try:
                        diff = max(0, int((scheduled - now).total_seconds() / 60))
                        time_str = scheduled.strftime('%m-%d %H:%M')
                    except Exception:
                        diff, time_str = 0, "—"
                symbol = t.symbol or "—"
                reason = (t.wake_reason or "")[:20]
                lines.append(f"• {time_str}（{diff}分后）{symbol} {reason}")
            return "\n".join(lines)
    except Exception as e:
        return f"❌ 查询失败：{e}"


@register("持仓")
async def cmd_positions() -> str:
    try:
        from src.agents.trading_agent.database import HistoryQuery, TradingDBManager
        from src.agents.trading_agent.database.models import PnlPosition

        snapshots = HistoryQuery().get_pnl_trend(limit=1)
        if not snapshots:
            return "📭 暂无持仓快照"

        s = snapshots[0]
        snapshot_id = s.get('snapshot_id', '')
        total_assets = s.get('total_assets')
        cash = s.get('cash_available')
        pnl_pct = s.get('total_pnl_pct')
        pnl_amt = s.get('total_pnl_amount')

        def fmt_pct(v):
            if v is None:
                return "N/A"
            return f"{v:+.2f}%" if abs(v) > 1 else f"{v:+.2%}"

        pnl_str = f"{pnl_amt:+.0f}元（{fmt_pct(pnl_pct)}）" if pnl_amt is not None else "N/A"
        assets_str = f"¥{total_assets:,.0f}" if total_assets else "N/A"
        cash_str = f"¥{cash:,.0f}" if cash else "N/A"

        db = TradingDBManager()
        with db.db.session_scope() as session:
            rows = session.query(PnlPosition).filter(
                PnlPosition.snapshot_id == snapshot_id,
                PnlPosition.volume > 0
            ).all()
            positions = [r.to_dict() for r in rows]

        ts = str(s.get('timestamp') or '')[:16]
        lines = [
            f"📋 持仓快照 {ts}",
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
        return "\n".join(lines)
    except Exception as e:
        return f"❌ 查询失败：{e}"
