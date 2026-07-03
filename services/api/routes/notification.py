"""
通知配置 API 路由
"""
import json
from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from src.monitor.logger import get_services_logger

logger = get_services_logger()

router = APIRouter(prefix="/notification", tags=["通知配置"])


@router.post("/wechat/bind/start")
async def start_wechat_binding():
    """启动微信绑定流程"""
    from src.notifier.wechat_binding import get_wechat_binding_service
    svc = get_wechat_binding_service()
    await svc.start()
    return {"code": 200, "message": "绑定流程已启动"}


@router.get("/wechat/bind/stream")
async def wechat_binding_stream():
    """SSE：绑定状态实时推送"""
    from src.notifier.wechat_binding import get_wechat_binding_service
    svc = get_wechat_binding_service()

    async def generate():
        async for event in svc.stream():
            yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive", "X-Accel-Buffering": "no"},
    )


@router.get("/wechat/status")
async def wechat_status():
    """获取当前微信绑定状态"""
    try:
        from config import get_config
        cfg = get_config()
        wechat = cfg.notification.wechat
        return {
            "code": 200,
            "data": {
                "enabled": wechat.enabled,
                "bound": bool(wechat.admin_user_id),
                "admin_user_id": wechat.admin_user_id,
            }
        }
    except Exception as e:
        return {"code": 500, "message": str(e)}


@router.post("/wechat/test")
async def send_test_message():
    """发送测试消息"""
    try:
        from src.notifier import get_notification_service
        await get_notification_service().send("🔔 这是一条来自 Speculator 的测试消息")
        return {"code": 200, "message": "测试消息已发送"}
    except Exception as e:
        return {"code": 500, "message": str(e)}


@router.post("/wechat/unbind")
async def unbind_wechat():
    """解绑微信"""
    try:
        from services.services.config_service import config_service
        config_service.update_batch({
            "notification.wechat.admin_user_id": "",
            "notification.wechat.enabled": False,
        })
        import src.notifier.service as svc
        svc._service = None
        return {"code": 200, "message": "已解绑"}
    except Exception as e:
        return {"code": 500, "message": str(e)}
