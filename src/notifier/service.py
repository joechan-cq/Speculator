"""
通知服务 — 统一管理所有通知渠道
"""
import asyncio
from typing import List, Optional
from .base import NotificationChannel
from src.monitor.logger import get_logger

logger = get_logger("notifier")


class NotificationService:
    """
    统一通知服务。

    使用方式：
        await notification_service.send("消息内容")

    后续新增渠道只需调用 add_channel() 注册即可。
    """

    def __init__(self):
        self._channels: List[NotificationChannel] = []

    def add_channel(self, channel: NotificationChannel):
        self._channels.append(channel)
        logger.info(f"[NotificationService] 注册渠道：{channel.name}")

    async def send(self, message: str) -> None:
        """向所有已启用渠道发送消息，单个渠道失败不影响其他渠道。"""
        if not self._channels:
            return
        tasks = [channel.send(message) for channel in self._channels]
        await asyncio.gather(*tasks, return_exceptions=True)

    async def send_trade_decision(
        self,
        action: str,
        stock_code: str,
        stock_name: str,
        volume: int,
        price: Optional[float],
        reason: str,
        decision_id: str,
    ) -> None:
        """发送交易决策通知"""
        price_str = f"¥{price:.2f}" if price else "市价"
        msg = (
            f"📊 交易决策通知\n"
            f"方向：{'🟢 买入' if action == 'BUY' else '🔴 卖出'}\n"
            f"标的：{stock_name}（{stock_code}）\n"
            f"数量：{volume} 股\n"
            f"价格：{price_str}\n"
            f"理由：{reason}\n"
            f"决策ID：{decision_id}"
        )
        await self.send(msg)

    async def send_daily_summary(
        self,
        date: str,
        total_pnl_amount: Optional[float],
        total_pnl_pct: Optional[float],
        total_assets: Optional[float],
        position_summary: Optional[str],
        trade_summary: Optional[str],
        reflection: Optional[str],
    ) -> None:
        """发送盘后总结通知"""
        pnl_str = f"{total_pnl_amount:+.0f}元（{total_pnl_pct:+.2%}）" if total_pnl_amount is not None and total_pnl_pct is not None else "N/A"
        assets_str = f"¥{total_assets:,.0f}" if total_assets else "N/A"
        msg = (
            f"📈 盘后总结 {date}\n"
            f"今日盈亏：{pnl_str}\n"
            f"总资产：{assets_str}\n"
        )
        if position_summary:
            msg += f"\n持仓：{position_summary[:200]}"
        if trade_summary:
            msg += f"\n交易：{trade_summary[:200]}"
        if reflection:
            msg += f"\n反思：{reflection[:200]}"
        await self.send(msg)


# 全局单例
_service: Optional[NotificationService] = None


def get_notification_service() -> NotificationService:
    global _service
    if _service is None:
        _service = NotificationService()
        _init_channels(_service)
    return _service


def _init_channels(service: NotificationService) -> None:
    """根据配置初始化渠道"""
    try:
        from config import get_config
        cfg = get_config()
        wechat_cfg = cfg.notification.wechat
        if wechat_cfg.enabled and wechat_cfg.admin_user_id:
            from .wechat_channel import WeChatChannel
            service.add_channel(WeChatChannel(admin_user_id=wechat_cfg.admin_user_id))
    except Exception as e:
        logger.warning(f"[NotificationService] 初始化渠道失败：{e}")
