"""
微信 iLink Bot 绑定服务
管理扫码登录 → 等待首条消息 → 保存 user_id 的完整流程
"""
import asyncio
import base64
from enum import Enum
from typing import Optional, AsyncGenerator
from src.monitor.logger import get_logger

logger = get_logger("notifier")


class BindingState(str, Enum):
    IDLE            = "idle"
    QR_LOADING      = "qr_loading"
    QR_SHOWN        = "qr_shown"
    SCANNED         = "scanned"
    WAITING_MESSAGE = "waiting_message"
    BOUND           = "bound"
    ERROR           = "error"


class WeChatBindingService:
    """
    微信绑定流程状态机。
    前端通过 SSE 订阅 stream() 获取实时状态更新。
    """

    def __init__(self):
        self.state = BindingState.IDLE
        self.qr_base64: Optional[str] = None
        self.user_id: Optional[str] = None
        self.error_msg: Optional[str] = None
        self._bot = None
        self._binding_task: Optional[asyncio.Task] = None

    def _get_bot(self):
        from .wechat_bot import get_bot
        return get_bot()

    async def start(self) -> None:
        """启动绑定流程（后台运行）"""
        if self._binding_task and not self._binding_task.done():
            return
        self.state = BindingState.QR_LOADING
        self.qr_base64 = None
        self.user_id = None
        self.error_msg = None
        self._binding_task = asyncio.create_task(self._run_binding())

    async def _run_binding(self) -> None:
        try:
            from weixin_bot.api import fetch_qr_code, poll_qr_status
            from weixin_bot.auth import DEFAULT_BASE_URL, _save_credentials_sync, Credentials

            self.state = BindingState.QR_LOADING

            # 获取二维码内容（URL）
            qr = await fetch_qr_code(DEFAULT_BASE_URL)
            qr_content = qr.get("qrcode_img_content", "")
            logger.info(f"[WeChatBinding] 登录链接：{qr_content}")

            # 生成二维码图片
            qr_png = self._make_qr_png(qr_content)
            if qr_png:
                self.qr_base64 = qr_png
            self.state = BindingState.QR_SHOWN

            # 轮询扫码状态
            qrcode_token = qr.get("qrcode", "")
            while True:
                status = await poll_qr_status(DEFAULT_BASE_URL, qrcode_token)
                s = status.get("status", "")
                if s == "scaned":
                    self.state = BindingState.SCANNED
                elif s == "confirmed":
                    # 保存凭据
                    credentials = Credentials(
                        token=status["bot_token"],
                        base_url=status.get("baseurl") or DEFAULT_BASE_URL,
                        account_id=status["ilink_bot_id"],
                        user_id=status["ilink_user_id"],
                    )
                    await asyncio.to_thread(_save_credentials_sync, credentials, None)
                    self.state = BindingState.WAITING_MESSAGE
                    logger.info("[WeChatBinding] 扫码成功，等待用户发送消息...")
                    break
                elif s == "expired":
                    self.state = BindingState.ERROR
                    self.error_msg = "二维码已过期，请重新绑定"
                    return
                await asyncio.sleep(2)

            # 监听第一条消息获取 user_id
            bot = self._get_bot()
            user_id = await self._wait_first_message(bot)
            if user_id:
                self.user_id = user_id
                self.state = BindingState.BOUND
                await self._save_config(user_id)
                logger.info(f"[WeChatBinding] 绑定成功，user_id: {user_id}")
            else:
                self.state = BindingState.ERROR
                self.error_msg = "等待消息超时"

        except Exception as e:
            self.state = BindingState.ERROR
            self.error_msg = str(e)
            logger.error(f"[WeChatBinding] 绑定失败：{e}")


    def _make_qr_png(self, content: str) -> Optional[str]:
        """将文本/URL 生成 PNG 二维码，返回 base64 字符串"""
        import io
        try:
            import qrcode
            img = qrcode.make(content)
            buf = io.BytesIO()
            img.save(buf, 'PNG')
            return base64.b64encode(buf.getvalue()).decode()
        except Exception as e:
            logger.warning(f"[WeChatBinding] 生成二维码失败：{e}")
            return None

    async def _wait_first_message(self, bot, timeout: int = 120) -> Optional[str]:
        """等待用户发送第一条消息，返回 user_id"""
        future: asyncio.Future = asyncio.get_event_loop().create_future()

        @bot.on_message
        async def _handler(msg):
            if not future.done():
                future.set_result(msg.user_id)
                logger.info(f"[WeChatBinding] 收到消息，user_id: {msg.user_id}")
                # 回复提示
                try:
                    await bot.reply(msg, "✅ 绑定成功！交易通知将发送到此账号。")
                except Exception:
                    pass

        # 启动全局接收循环（不停止，后续发消息也需要它维持 context token）
        from .wechat_bot import ensure_polling
        await ensure_polling()

        try:
            return await asyncio.wait_for(future, timeout=timeout)
        except asyncio.TimeoutError:
            return None

    async def _save_config(self, user_id: str) -> None:
        try:
            from services.services.config_service import config_service
            config_service.update_batch({
                "notification.wechat.admin_user_id": user_id,
                "notification.wechat.enabled": True,
            })
            # 重新加载 config 单例，使前端 status 接口能读到最新值
            from config import reload_config
            reload_config()
            # 重置通知服务单例，使新配置生效
            import src.notifier.service as svc
            svc._service = None
        except Exception as e:
            logger.error(f"[WeChatBinding] 保存配置失败：{e}")

    async def stream(self) -> AsyncGenerator[dict, None]:
        """SSE 状态流，前端轮询直到 bound 或 error"""
        prev_state = None
        for _ in range(300):   # 最多轮询 5 分钟（300 × 1s）
            current = {
                "state": self.state,
                "qr_base64": self.qr_base64 if self.state == BindingState.QR_SHOWN else None,
                "user_id": self.user_id,
                "error": self.error_msg,
            }
            if current["state"] != prev_state or self.state in (BindingState.QR_SHOWN,):
                yield current
                prev_state = current["state"]

            if self.state in (BindingState.BOUND, BindingState.ERROR):
                break
            await asyncio.sleep(1)


# 全局单例
_binding_service: Optional[WeChatBindingService] = None


def get_wechat_binding_service() -> WeChatBindingService:
    global _binding_service
    if _binding_service is None:
        _binding_service = WeChatBindingService()
    return _binding_service
