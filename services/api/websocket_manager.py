"""
WebSocket 连接管理器
管理所有 WebSocket 连接，支持消息广播
"""
from fastapi import WebSocket
from typing import Dict, Optional, Set
from datetime import datetime
from src.monitor.logger import services_logger


class ConnectionManager:
    """WebSocket 连接管理器（单例模式）"""
    
    _instance: Optional['ConnectionManager'] = None
    active_connections: Dict[str, WebSocket]
    subscriptions: Dict[str, Set[str]]
    
    def __new__(cls) -> 'ConnectionManager':
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance.active_connections = {}
            cls._instance.subscriptions = {}
        return cls._instance
    
    def __init__(self) -> None:
        """初始化方法（仅用于类型检查）"""
        pass
    
    async def connect(self, websocket: WebSocket, connection_id: str):
        """
        接受 WebSocket 连接
        
        Args:
            websocket: WebSocket 连接
            connection_id: 连接 ID（用于标识客户端）
        """
        await websocket.accept()
        self.active_connections[connection_id] = websocket
        self.subscriptions[connection_id] = set()
        services_logger.info(f"WebSocket 连接已建立：{connection_id}")
    
    def disconnect(self, connection_id: str):
        """
        断开 WebSocket 连接
        
        Args:
            connection_id: 连接 ID
        """
        if connection_id in self.active_connections:
            del self.active_connections[connection_id]
        if connection_id in self.subscriptions:
            del self.subscriptions[connection_id]
        services_logger.info(f"WebSocket 连接已断开：{connection_id}")
    
    def subscribe(self, connection_id: str, channel: str):
        """
        订阅频道
        
        Args:
            connection_id: 连接 ID
            channel: 频道名称
        """
        if connection_id in self.subscriptions:
            self.subscriptions[connection_id].add(channel)
            services_logger.info(f"{connection_id} 订阅频道：{channel}")
    
    def unsubscribe(self, connection_id: str, channel: str):
        """
        取消订阅频道
        
        Args:
            connection_id: 连接 ID
            channel: 频道名称
        """
        if connection_id in self.subscriptions:
            self.subscriptions[connection_id].discard(channel)
    
    async def send_personal_message(self, message: dict, connection_id: str):
        """
        发送个人消息
        
        Args:
            message: 消息内容（字典）
            connection_id: 连接 ID
        """
        if connection_id in self.active_connections:
            websocket = self.active_connections[connection_id]
            try:
                await websocket.send_json(message)
            except Exception as e:
                services_logger.error(f"发送消息失败：{e}")
                self.disconnect(connection_id)
    
    async def broadcast(self, message: dict, channel: Optional[str] = None):
        """
        广播消息
        
        Args:
            message: 消息内容（字典）
            channel: 频道名称（如果指定，只发送给订阅该频道的连接）
        """
        if not channel:
            # 广播给所有连接
            for connection_id in list(self.active_connections.keys()):
                await self.send_personal_message(message, connection_id)
        else:
            # 只广播给订阅该频道的连接
            for connection_id, subs in self.subscriptions.items():
                if channel in subs:
                    await self.send_personal_message(message, connection_id)
    
    async def broadcast_event(self, event_type: str, data: dict, channel: Optional[str] = None):
        """
        广播事件（封装好的消息格式）
        
        Args:
            event_type: 事件类型
            data: 事件数据
            channel: 频道名称
        """
        message = {
            'type': 'event',
            'event': event_type,
            'data': data,
            'timestamp': datetime.now().isoformat()
        }
        await self.broadcast(message, channel)


# 全局 WebSocket 管理器实例
ws_manager = ConnectionManager()
