"""
全局 WeixinBot 单例管理器
绑定服务和通知渠道共用同一个实例，确保 context token 持续有效
"""
import asyncio
import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional
from src.monitor.logger import get_logger

logger = get_logger("notifier")

_bot = None
_polling_task: Optional[asyncio.Task] = None
_expiry_check_task: Optional[asyncio.Task] = None
_binding_future: Optional[asyncio.Future] = None  # 绑定流程等待第一条消息时设置
_handler_registered = False  # 确保 on_message handler 只注册一次


def set_binding_future(fut: asyncio.Future) -> None:
    global _binding_future
    _binding_future = fut


def clear_binding_future() -> None:
    global _binding_future
    _binding_future = None

# context token 持久化路径（与数据库文件同目录）
_TOKEN_PATH = Path(__file__).parent.parent.parent / "data" / "wechat_context_tokens.json"

# context token 提醒阈值：超过此时长未更新则发提醒（单位：小时）
_REMIND_HOURS = 2


def _load_context_tokens() -> dict:
    """从磁盘加载已持久化的 context tokens，格式：{user_id: {token, updated_at}}"""
    try:
        if _TOKEN_PATH.exists():
            return json.loads(_TOKEN_PATH.read_text(encoding="utf-8"))
    except Exception as e:
        logger.warning(
            f"[WeChatBot] 加载 context tokens 失败，将按空字典处理（已有 token 本轮会丢失）: "
            f"{type(e).__name__}: {e} | path={_TOKEN_PATH}",
            exc_info=True,
        )
    return {}


def _save_context_token(user_id: str, token: str) -> None:
    """将 context token 及更新时间持久化到磁盘"""
    try:
        tokens = _load_context_tokens()
        tokens[user_id] = {
            "token": token,
            "updated_at": datetime.now().isoformat(),
        }
        _TOKEN_PATH.parent.mkdir(parents=True, exist_ok=True)
        _TOKEN_PATH.write_text(json.dumps(tokens, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception as e:
        logger.warning(f"[WeChatBot] 持久化 context token 失败：{e}")


def _restore_context_tokens(bot) -> None:
    """将磁盘上的 context tokens 恢复到 bot 实例内存中"""
    tokens = _load_context_tokens()
    if not tokens:
        return
    count = 0
    for user_id, val in tokens.items():
        # 兼容旧格式（直接存 token 字符串）
        token = val["token"] if isinstance(val, dict) else val
        bot._context_tokens[user_id] = token
        count += 1
    logger.info(f"[WeChatBot] 已恢复 {count} 个 context token")


def get_bot():
    """获取全局 WeixinBot 单例"""
    global _bot
    if _bot is None:
        try:
            from weixin_bot import WeixinBot
            _bot = WeixinBot()
            _restore_context_tokens(_bot)
        except ImportError:
            raise RuntimeError("weixin-bot-sdk 未安装，请运行：pip install weixin-bot-sdk")
    return _bot


async def ensure_polling():
    """确保后台接收循环和过期检查任务在运行"""
    global _polling_task, _expiry_check_task, _handler_registered

    bot = get_bot()

    # handler 只注册一次，与 polling task 生命周期无关
    if not _handler_registered:
        @bot.on_message
        async def _persist_token(msg):
            if msg._context_token:
                _save_context_token(msg.user_id, msg._context_token)
                logger.debug(f"[WeChatBot] context token 已更新：{msg.user_id}")

            # 绑定流程：等待第一条消息
            if _binding_future is not None and not _binding_future.done():
                _binding_future.set_result(msg.user_id)
                await bot.reply(msg, "✅ 绑定成功！交易通知将发送到此账号。\n发送「帮助」查看可用指令。")
                return

            # 指令分发
            from .wechat_commands import dispatch
            response = await dispatch(msg.text or "")
            if response:
                await bot.reply(msg, response)
                return

            # 非指令消息，静默更新 token
            logger.debug(f"[WeChatBot] 收到非指令消息，token 已更新")

        _handler_registered = True
        logger.info("[WeChatBot] on_message handler 已注册")

    if _polling_task is None or _polling_task.done():
        _polling_task = asyncio.create_task(_run_polling(bot))
        logger.info("[WeChatBot] 后台接收循环已启动")

    if _expiry_check_task is None or _expiry_check_task.done():
        _expiry_check_task = asyncio.create_task(_run_expiry_check())
        logger.info("[WeChatBot] context token 过期检查已启动")


async def _run_expiry_check():
    """每小时检查一次 context token 是否快过期，提前提醒用户"""
    while True:
        await asyncio.sleep(3600)  # 每小时检查一次
        try:
            tokens = _load_context_tokens()
            now = datetime.now()
            for user_id, val in tokens.items():
                if not isinstance(val, dict) or "updated_at" not in val:
                    continue
                updated_at = datetime.fromisoformat(val["updated_at"])
                hours_old = (now - updated_at).total_seconds() / 3600
                if hours_old >= _REMIND_HOURS:
                    logger.warning(f"[WeChatBot] user {user_id} context token 已 {hours_old:.1f} 小时未更新，发送提醒")
                    try:
                        from src.notifier import get_notification_service
                        await get_notification_service().send(
                            f"⚠️ 微信通知 token 已 {int(hours_old)} 小时未刷新，"
                            f"请向此账号发送任意消息以继续接收交易通知"
                        )
                    except Exception as e:
                        logger.warning(f"[WeChatBot] 发送过期提醒失败：{e}")
        except Exception as e:
            logger.warning(f"[WeChatBot] 过期检查异常：{e}")


async def shutdown() -> None:
    """服务关闭时调用，取消所有后台任务并断开 bot 连接"""
    global _polling_task, _expiry_check_task, _bot, _handler_registered

    # 先调 stop()，通知 bot 内部线程退出轮询循环
    if _bot is not None:
        try:
            _bot.stop()
        except Exception as e:
            logger.warning(f"[WeChatBot] bot.stop() 异常：{e}")

    for task in [_polling_task, _expiry_check_task]:
        if task and not task.done():
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
            except Exception as e:
                logger.warning(
                    f"[WeChatBot] 关闭后台任务 {task!r} 时异常：{type(e).__name__}: {e}",
                    exc_info=True,
                )

    _bot = None
    _polling_task = None
    _expiry_check_task = None
    _handler_registered = False
    logger.info("[WeChatBot] 已关闭")


async def _run_polling(bot):
    """后台轮询接收消息，保持 context token 有效"""
    try:
        await asyncio.to_thread(bot.run)
    except asyncio.CancelledError:
        # task 被取消时确保底层线程也退出
        try:
            bot.stop()
        except Exception as e:
            logger.warning(f"[WeChatBot] 取消时 bot.stop() 异常：{type(e).__name__}: {e}")
    except Exception as e:
        logger.warning(f"[WeChatBot] 接收循环异常：{e}")
