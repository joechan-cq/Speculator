"""
WebSocket 实时推送
"""
import json
import asyncio
from typing import List, Optional
from fastapi import WebSocket
import redis.asyncio as redis
from src.monitor.logger import services_logger


class ConnectionManager:
    """WebSocket 连接管理器"""
    
    def __init__(self):
        # 存储所有活跃的 WebSocket 连接
        self.active_connections: List[WebSocket] = []
        self._pubsub: Optional[redis.client.PubSub] = None  # type: ignore[attr-defined]
        self._pubsub_task: Optional[asyncio.Task] = None
    
    async def connect(self, websocket: WebSocket):
        """接受 WebSocket 连接"""
        await websocket.accept()
        self.active_connections.append(websocket)
        services_logger.info(f"WebSocket 连接已建立，当前连接数：{len(self.active_connections)}")
    
    def disconnect(self, websocket: WebSocket):
        """断开 WebSocket 连接"""
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
        services_logger.info(f"WebSocket 连接已断开，当前连接数：{len(self.active_connections)}")
    
    async def broadcast(self, message: dict):
        """广播消息给所有连接的客户端"""
        if self.active_connections:
            message_str = json.dumps(message, ensure_ascii=False)
            # 并行发送消息给所有连接
            await asyncio.gather(
                *[conn.send_text(message_str) for conn in self.active_connections],
                return_exceptions=True
            )
    
    async def start_listening(self):
        """开始监听 Redis 消息"""
        from config import get_config
        config = get_config()
        
        # 创建异步 Redis 客户端用于订阅
        self._pubsub = redis.Redis(  # type: ignore[assignment]
            host='localhost',
            port=config.ports.redis,
            db=2,
            decode_responses=True
        ).pubsub()
        
        if self._pubsub:
            await self._pubsub.subscribe('task_status_updates')
        
        services_logger.info("开始监听 Redis 消息队列...")
        
        # 启动后台任务监听消息
        self._pubsub_task = asyncio.create_task(self._listen_loop())
    
    async def _listen_loop(self):
        """监听 Redis 消息循环"""
        if not self._pubsub:
            return
        
        try:
            async for message in self._pubsub.listen():  # type: ignore[attr-defined]
                if message['type'] == 'message':
                    data = json.loads(message['data'])
                    services_logger.debug(f"收到任务状态更新：{data}")
                    await self.broadcast(data)
        except asyncio.CancelledError:
            services_logger.info("Redis 监听任务已取消")
        except Exception as e:
            services_logger.error(f"Redis 监听错误：{e}")
        finally:
            if self._pubsub:
                await self._pubsub.unsubscribe()
                await self._pubsub.close()
    
    async def stop_listening(self):
        """停止监听"""
        if self._pubsub_task:
            self._pubsub_task.cancel()
            try:
                await self._pubsub_task
            except asyncio.CancelledError:
                pass


# 全局连接管理器
manager = ConnectionManager()
