"""
Trading Agent API Routes
REST 接口 + 视频 WebSocket + 日志 WebSocket
"""
import asyncio
import json

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query
from pydantic import BaseModel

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
    # disconnect_device() is blocking (joins video thread); run in thread pool
    await asyncio.to_thread(service.disconnect_device)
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
async def clear_history(scope: str = Query("logs",
                                           description="logs | decisions | all")):
    service = get_trading_service()
    result = service.clear_history(scope)
    return result


@router.get("/db/{table}")
async def query_trading_db(
    table: str,
    limit: int = Query(50, ge=1, le=1000),
    offset: int = Query(0, ge=0),
):
    """查询 trading agent 数据库指定表"""
    ALLOWED_TABLES = {
        "decisions", "order_statuses", "pnl_snapshots",
        "pnl_positions", "wakeup_tasks", "risk_validations", "daily_summaries",
    }
    if table not in ALLOWED_TABLES:
        from fastapi import HTTPException
        raise HTTPException(status_code=400, detail=f"不支持的表名：{table}")
    try:
        from sqlalchemy import create_engine, text
        engine = create_engine("sqlite:///data/trading_agent.sqlite")
        with engine.connect() as conn:
            total = conn.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar()
            rows = conn.execute(
                text(f"SELECT * FROM {table} ORDER BY rowid DESC LIMIT :l OFFSET :o"),
                {"l": limit, "o": offset}
            ).mappings().all()
        return {"table": table, "total": total, "rows": [dict(r) for r in rows]}
    except Exception as e:
        return {"table": table, "total": 0, "rows": [], "error": str(e)}


@router.delete("/wakeup/{task_id}")
async def delete_wakeup_task(task_id: str):
    """取消并删除指定唤醒任务"""
    service = get_trading_service()
    result = service.cancel_wakeup_task(task_id)
    return result


@router.post("/reset")
async def reset_agent():
    service = get_trading_service()
    result = service.clear_history("all")
    return result


# ------------------------------------------------------------------
# Video WebSocket
#
# Protocol (server → client):
#   Text: {"type": "meta",   "width": N, "height": N}   — sent on open
#   Text: {"type": "ping"}                               — keepalive every 5s
#   Text: {"type": "error",  "message": "..."}          — stream error
#   Bytes: raw H.264 Annex-B data                       — video frames
#
# The frontend should ignore unknown message types. If the server sends
# {"type": "error"} the client should treat the device as disconnected.
# ------------------------------------------------------------------

@router.websocket("/video")
async def video_ws(websocket: WebSocket):
    await websocket.accept()
    service = get_trading_service()

    # Queue used to pass data from video thread → event loop → WebSocket.
    # None is a sentinel that means "stream error, close with error message".
    queue: asyncio.Queue = asyncio.Queue(maxsize=60)
    error_message: list = []   # holds the error string when sentinel arrives

    # Track whether we have received a keyframe yet; drop frames until then
    # so the decoder always starts from a clean state.
    got_keyframe = False

    def on_frame(data: bytes) -> None:
        """Called in the event loop via call_soon_threadsafe."""
        nonlocal got_keyframe
        if not got_keyframe:
            # Wait for a keyframe before sending anything.
            # The combined SPS+PPS+IDR packet starts with the SPS start code.
            if not _is_keyframe_start(data):
                return
            got_keyframe = True
        try:
            queue.put_nowait(data)
        except asyncio.QueueFull:
            # Drop oldest non-keyframe to make room; always accept keyframes
            try:
                queue.get_nowait()
                queue.put_nowait(data)
            except Exception:
                pass

    def on_error(msg: str) -> None:
        """Called in the event loop via call_soon_threadsafe."""
        error_message.clear()
        error_message.append(msg)
        try:
            queue.put_nowait(None)  # sentinel
        except asyncio.QueueFull:
            pass

    service.add_video_callback(on_frame)
    service.add_video_error_callback(on_error)
    services_logger.info("视频 WebSocket 已连接")

    # Send stream metadata so the frontend can configure WebCodecs
    await websocket.send_text(json.dumps({
        "type": "meta",
        "width": service._video_width,
        "height": service._video_height,
    }))

    try:
        while True:
            # Use a timeout so we can send periodic pings even when there are
            # no video frames (e.g. static screen).  The ping also lets us
            # detect a dead WebSocket connection without waiting for a frame.
            try:
                item = await asyncio.wait_for(queue.get(), timeout=5.0)
            except asyncio.TimeoutError:
                # Send ping to check if the client is still alive
                try:
                    await websocket.send_text(json.dumps({"type": "ping"}))
                except Exception:
                    break  # client disconnected
                continue

            if item is None:
                # Stream error sentinel — notify client then close
                await websocket.send_text(json.dumps({
                    "type": "error",
                    "message": error_message[0] if error_message else "视频流已断开",
                }, ensure_ascii=False))
                break

            await websocket.send_bytes(item)

    except WebSocketDisconnect:
        pass
    except Exception as e:
        services_logger.error(f"视频 WebSocket 错误：{e}")
    finally:
        service.remove_video_callback(on_frame)
        service.remove_video_error_callback(on_error)
        services_logger.info("视频 WebSocket 已断开")


def _is_keyframe_start(data: bytes) -> bool:
    """Return True if data starts with SPS (NAL type 7) or IDR (NAL type 5)
    preceded by a 3- or 4-byte Annex-B start code."""
    if len(data) < 5:
        return False
    # 4-byte start code: 00 00 00 01
    if data[:4] == b"\x00\x00\x00\x01":
        nal_type = data[4] & 0x1F
        return nal_type in (5, 7)
    # 3-byte start code: 00 00 01
    if data[:3] == b"\x00\x00\x01":
        nal_type = data[3] & 0x1F
        return nal_type in (5, 7)
    return False


# ------------------------------------------------------------------
# Log stream WebSocket — sends existing logs then live updates
# ------------------------------------------------------------------

@router.websocket("/logs/stream")
async def logs_stream_ws(websocket: WebSocket):
    await websocket.accept()
    service = get_trading_service()
    queue: asyncio.Queue = asyncio.Queue(maxsize=200)

    # Push existing logs first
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
            try:
                log = await asyncio.wait_for(queue.get(), timeout=30.0)
                await websocket.send_text(json.dumps(log, ensure_ascii=False))
            except asyncio.TimeoutError:
                # Keepalive — verify the client is still connected
                try:
                    await websocket.send_text(json.dumps({"type": "ping"}))
                except Exception:
                    break
    except WebSocketDisconnect:
        pass
    except Exception as e:
        services_logger.error(f"日志流 WebSocket 错误：{e}")
    finally:
        service.remove_log_callback(on_log)
        services_logger.info("日志流 WebSocket 已断开")
