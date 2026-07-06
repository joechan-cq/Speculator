"""
全局 WeixinBot 单例管理器
绑定服务和通知渠道共用同一个实例，确保 context token 持续有效
"""
import asyncio
import json
from pathlib import Path
from typing import Optional
from src.monitor.logger import get_logger

logger = get_logger("notifier")

_bot = None
_polling_task: Optional[asyncio.Task] = None

# context token 持久化路径（与数据库文件同目录）
_TOKEN_PATH = Path(__file__).parent.parent.parent / "data" / "wechat_context_tokens.json"


def _load_context_tokens() -> dict:
    """从磁盘加载已持久化的 context tokens"""
    try:
        if _TOKEN_PATH.exists():
            return json.loads(_TOKEN_PATH.read_text(encoding="utf-8"))
    except Exception:
        pass
    return {}


def _save_context_token(user_id: str, token: str) -> None:
    """将 context token 持久化到磁盘"""
    try:
        tokens = _load_context_tokens()
        tokens[user_id] = token
        _TOKEN_PATH.parent.mkdir(parents=True, exist_ok=True)
        _TOKEN_PATH.write_text(json.dumps(tokens, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception as e:
        logger.warning(f"[WeChatBot] 持久化 context token 失败：{e}")


def _restore_context_tokens(bot) -> None:
    """将磁盘上的 context tokens 恢复到 bot 实例内存中"""
    tokens = _load_context_tokens()
    if not tokens:
        return
    for user_id, token in tokens.items():
        bot._context_tokens[user_id] = token
    logger.info(f"[WeChatBot] 已恢复 {len(tokens)} 个 context token")


def get_bot():
    """获取全局 WeixinBot 单例"""
    global _bot
    if _bot is None:
        try:
            from weixin_bot import WeixinBot
            _bot = WeixinBot()
            # 恢复持久化的 context tokens，避免重启后第一次发送失败
            _restore_context_tokens(_bot)
        except ImportError:
            raise RuntimeError("weixin-bot-sdk 未安装，请运行：pip install weixin-bot-sdk")
    return _bot


async def ensure_polling():
    """确保后台接收循环在运行（维持 context token 的新鲜度）"""
    global _polling_task
    if _polling_task is None or _polling_task.done():
        bot = get_bot()
        # 注册消息 handler，收到消息时持久化 context token
        @bot.on_message
        async def _persist_token(msg):
            if msg._context_token:
                _save_context_token(msg.user_id, msg._context_token)
                logger.debug(f"[WeChatBot] context token 已更新：{msg.user_id}")
                await bot.reply(msg, "✅ 已更新 context token，通知功能已激活")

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
