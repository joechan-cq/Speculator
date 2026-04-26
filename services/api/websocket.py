"""
WebSocket 实时推送
"""
import json
import asyncio
from typing import List
from fastapi import WebSocket, WebSocketDisconnect
import redis.asyncio as redis
from services.services.collector_service import NewsCollectorService
from src.monitor.logger import services_logger

# Redis 客户端（异步）
redis_client = redis.Redis(
    host='localhost',
    port=6379,
    db=2,
    decode_responses=True
)


class ConnectionManager:
    """WebSocket 连接管理器"""
    
    def __init__(self):
        # 存储所有活跃的 WebSocket 连接
        self.active_connections: List[WebSocket] = []
    
    async def connect(self, websocket: WebSocket):
        """接受 WebSocket 连接"""
        await websocket.accept()
        self.active_connections.append(websocket)
        services_logger.info(f"新的 WebSocket 连接，当前连接数：{len(self.active_connections)}")
    
    def disconnect(self, websocket: WebSocket):
        """断开 WebSocket 连接"""
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
        services_logger.info(f"WebSocket 连接断开，当前连接数：{len(self.active_connections)}")
    
    async def broadcast(self, message: dict):
        """广播消息给所有连接的客户端"""
        if not self.active_connections:
            return
        
        message_json = json.dumps(message, ensure_ascii=False)
        
        # 发送给所有连接
        disconnected = []
        for connection in self.active_connections:
            try:
                await connection.send_text(message_json)
            except Exception as e:
                # 记录失败的连接
                disconnected.append(connection)
        
        # 清理失败的连接
        for connection in disconnected:
            self.disconnect(connection)
    
    async def send_personal(self, websocket: WebSocket, message: dict):
        """发送个人消息"""
        message_json = json.dumps(message, ensure_ascii=False)
        await websocket.send_text(message_json)


# 全局连接管理器
manager = ConnectionManager()


async def websocket_endpoint(websocket: WebSocket):
    """
    WebSocket 端点
    客户端连接后会持续接收服务状态更新
    """
    await manager.connect(websocket)
    
    try:
        # 保持连接
        while True:
            # 等待接收消息（心跳等）
            data = await websocket.receive_text()
            
            # 如果是心跳包，回复
            if data == "ping":
                await manager.send_personal(websocket, {"type": "pong"})
    
    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception as e:
        services_logger.error(f"WebSocket 错误：{e}")
        manager.disconnect(websocket)


async def redis_pubsub_listener():
    """
    Redis 发布订阅监听器
    监听服务和任务状态更新，并广播给所有 WebSocket 客户端
    """
    pubsub = redis_client.pubsub()
    
    # 订阅频道
    await pubsub.psubscribe(
        'service_status_updates',
        'task_status_updates'
    )
    
    services_logger.info("Redis 发布订阅监听器已启动")
    
    try:
        async for message in pubsub.listen():
            if message['type'] == 'pmessage':
                channel = message['channel']
                data = message['data']
                
                # 解析消息
                try:
                    message_data = json.loads(data)
                    
                    # 广播给所有 WebSocket 客户端
                    await manager.broadcast({
                        'type': 'event',
                        'event': 'task_status_changed',
                        'channel': 'tasks',
                        'data': message_data
                    })
                    
                except json.JSONDecodeError:
                    services_logger.error(f"JSON 解析错误：{data}")
    
    except Exception as e:
        services_logger.error(f"Redis 监听错误：{e}")
    finally:
        await pubsub.unsubscribe()
        await pubsub.close()
