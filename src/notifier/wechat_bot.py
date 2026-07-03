"""
全局 WeixinBot 单例管理器
绑定服务和通知渠道共用同一个实例，确保 context token 持续有效
"""
import asyncio
from typing import Optional
from src.monitor.logger import get_logger

logger = get_logger("notifier")

_bot = None
_polling_task: Optional[asyncio.Task] = None


def get_bot():
    """获取全局 WeixinBot 单例"""
    global _bot
    if _bot is None:
        try:
            from weixin_bot import WeixinBot
            _bot = WeixinBot()
        except ImportError:
            raise RuntimeError("weixin-bot-sdk 未安装，请运行：pip install weixin-bot-sdk")
    return _bot


async def ensure_polling():
    """确保后台接收循环在运行（维持 context token 的新鲜度）"""
    global _polling_task
    if _polling_task is None or _polling_task.done():
        bot = get_bot()
        _polling_task = asyncio.create_task(_run_polling(bot))
        logger.info("[WeChatBot] 后台接收循环已启动")


async def _run_polling(bot):
    """后台轮询接收消息，保持 context token 有效"""
    try:
        await asyncio.to_thread(bot.run)
    except asyncio.CancelledError:
        pass
    except Exception as e:
        logger.warning(f"[WeChatBot] 接收循环异常：{e}")
