"""
Trading Agent API Routes
REST 接口 + 视频 WebSocket + 日志 WebSocket
"""
import asyncio
import json

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query
from pydantic import BaseModel  # kept for ConnectRequest

from services.services.trading_service import get_trading_service
from src.monitor.logger import services_logger

router = APIRouter(prefix="/trading", tags=["Trading Agent"])


class ConnectRequest(BaseModel):
    serial: str


# ------------------------------------------------------------------
# Device
# ------------------------------------------------------------------

@router.get("/devices")
async def list_devices():
    service = get_trading_service()
    return {"success": True, "devices": service.list_devices()}


@router.post("/device/connect")
async def connect_device(req: ConnectRequest):
    service = get_trading_service()
    result = await service.connect_device(req.serial)
    return result


@router.post("/device/disconnect")
async def disconnect_device():
    service = get_trading_service()
    service.disconnect_device()
    return {"success": True}


# ------------------------------------------------------------------
# Status / Service lifecycle
# ------------------------------------------------------------------

@router.get("/status")
async def get_status():
    service = get_trading_service()
    return {"success": True, "data": service.get_status()}


@router.post("/start")
async def start_trading():
    service = get_trading_service()
    result = await service.start_trading()
    return result


@router.post("/stop")
async def stop_trading():
    service = get_trading_service()
    await service.stop_trading()
    return {"success": True}


# ------------------------------------------------------------------
# Logs
# ------------------------------------------------------------------

@router.get("/logs")
async def get_logs():
    service = get_trading_service()
    return {"success": True, "logs": service.get_logs()}


@router.delete("/history")
async def clear_history(scope: str = Query("logs", description="logs | decisions | all")):
    service = get_trading_service()
    result = service.clear_history(scope)
    return result


@router.post("/reset")
async def reset_agent():
    """重置 Agent 所有状态：清空全部决策、订单、盈亏快照、唤醒任务及日志"""
    service = get_trading_service()
    result = service.clear_history("all")
    return result


# ------------------------------------------------------------------
# Video WebSocket — forwards raw H.264 NAL bytes from scrcpy
# ------------------------------------------------------------------

@router.websocket("/video")
async def video_ws(websocket: WebSocket):
    await websocket.accept()
    service = get_trading_service()
    queue: asyncio.Queue = asyncio.Queue(maxsize=60)

    got_keyframe = False

    def on_frame_sync(data: bytes) -> None:
        nonlocal got_keyframe
        if not got_keyframe:
            # Wait for a fresh keyframe — data starts with SPS (NAL type 7) when config is prepended
            is_key = len(data) > 4 and data[0:4] == b'\x00\x00\x00\x01' and (data[4] & 0x1f) in (5, 7)
            if not is_key:
                return
            got_keyframe = True
        try:
            queue.put_nowait(data)
        except asyncio.QueueFull:
            # If queue is full, drop oldest frame to make room for keyframe
            try:
                queue.get_nowait()
                queue.put_nowait(data)
            except Exception:
                pass

    err_msg: list = []

    def on_stream_error_sync(msg: str) -> None:
        err_msg.clear()
        err_msg.append(msg)
        try:
            queue.put_nowait(None)  # sentinel: triggers error notification in recv loop
        except asyncio.QueueFull:
            pass

    service.add_video_callback(on_frame_sync)
    service.add_video_error_callback(on_stream_error_sync)
    services_logger.info("视频 WebSocket 已连接")

    # Send metadata so frontend can configure decoder with correct dimensions
    meta = json.dumps({
        "type": "meta",
        "width": service._video_width,
        "height": service._video_height,
    })
    await websocket.send_text(meta)

    try:
        while True:
            data = await queue.get()
            if data is None:
                await websocket.send_text(json.dumps({
                    "type": "error",
                    "message": err_msg[0] if err_msg else "视频流已断开",
                }, ensure_ascii=False))
                break
            await websocket.send_bytes(data)
    except WebSocketDisconnect:
        pass
    except Exception as e:
        services_logger.error(f"视频 WebSocket 错误：{e}")
    finally:
        service.remove_video_callback(on_frame_sync)
        service.remove_video_error_callback(on_stream_error_sync)
        services_logger.info("视频 WebSocket 已断开")


# ------------------------------------------------------------------
# Log stream WebSocket — sends existing logs then live updates
# ------------------------------------------------------------------

@router.websocket("/logs/stream")
async def logs_stream_ws(websocket: WebSocket):
    await websocket.accept()
    service = get_trading_service()
    queue: asyncio.Queue = asyncio.Queue(maxsize=200)

    # push existing logs first
    for log in service.get_logs():
        await websocket.send_text(json.dumps(log, ensure_ascii=False))

    async def on_log(log: dict) -> None:
        try:
            queue.put_nowait(log)
        except asyncio.QueueFull:
            pass

    service.add_log_callback(on_log)
    services_logger.info("日志流 WebSocket 已连接")
    try:
        while True:
            log = await queue.get()
            await websocket.send_text(json.dumps(log, ensure_ascii=False))
    except WebSocketDisconnect:
        pass
    except Exception as e:
        services_logger.error(f"日志流 WebSocket 错误：{e}")
    finally:
        service.remove_log_callback(on_log)
        services_logger.info("日志流 WebSocket 已断开")
