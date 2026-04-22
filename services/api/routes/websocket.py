"""
WebSocket 路由
提供 WebSocket 连接端点
"""
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query
from typing import Optional
from services.api.websocket_manager import ws_manager
from src.monitor.logger import services_logger
import json

router = APIRouter(tags=["WebSocket"])


@router.websocket("/ws")
async def websocket_endpoint(
    websocket: WebSocket,
    client_id: Optional[str] = Query(None, description="客户端 ID")
):
    """
    WebSocket 连接端点
    
    Args:
        websocket: WebSocket 连接
        client_id: 客户端 ID（可选，用于标识客户端）
    """
    # 生成客户端 ID（如果没有提供）
    import uuid
    connection_id = client_id or str(uuid.uuid4())
    
    await ws_manager.connect(websocket, connection_id)
    
    try:
        while True:
            # 接收客户端消息
            data = await websocket.receive_text()
            message = json.loads(data)
            
            # 处理不同类型的消息
            message_type = message.get('type')
            
            if message_type == 'subscribe':
                # 订阅频道
                channel = message.get('channel')
                if channel:
                    ws_manager.subscribe(connection_id, channel)
                    await ws_manager.send_personal_message({
                        'type': 'ack',
                        'action': 'subscribe',
                        'channel': channel,
                        'success': True
                    }, connection_id)
            
            elif message_type == 'unsubscribe':
                # 取消订阅频道
                channel = message.get('channel')
                if channel:
                    ws_manager.unsubscribe(connection_id, channel)
                    await ws_manager.send_personal_message({
                        'type': 'ack',
                        'action': 'unsubscribe',
                        'channel': channel,
                        'success': True
                    }, connection_id)
            
            elif message_type == 'ping':
                # 心跳检测
                await ws_manager.send_personal_message({
                    'type': 'pong',
                    'timestamp': message.get('timestamp')
                }, connection_id)
    
    except WebSocketDisconnect:
        ws_manager.disconnect(connection_id)
    except Exception as e:
        services_logger.error(f"WebSocket 错误：{e}")
        ws_manager.disconnect(connection_id)
