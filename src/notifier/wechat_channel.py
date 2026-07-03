"""
微信通知渠道（基于 weixin-bot-sdk / iLink 协议）
"""
from .base import NotificationChannel
from src.monitor.logger import get_logger

logger = get_logger("notifier")


class WeChatChannel(NotificationChannel):
    """微信通知渠道"""

    def __init__(self, admin_user_id: str):
        self._admin_user_id = admin_user_id

    @property
    def name(self) -> str:
        return "wechat"

    async def send(self, message: str) -> bool:
        if not self._admin_user_id:
            logger.warning("[WeChatChannel] admin_user_id 未配置，跳过发送")
            return False
        try:
            from .wechat_bot import get_bot, ensure_polling
            await ensure_polling()   # 确保接收循环在跑，context token 保持有效
            bot = get_bot()
            await bot.send(self._admin_user_id, message)
            logger.info(f"[WeChatChannel] 消息已发送：{message[:50]}...")
            return True
        except Exception as e:
            logger.error(f"[WeChatChannel] 发送失败：{e}")
            return False
