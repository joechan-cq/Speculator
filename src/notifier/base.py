"""
通知渠道抽象基类
"""
from abc import ABC, abstractmethod


class NotificationChannel(ABC):
    """通知渠道基类，所有渠道均实现此接口"""

    @abstractmethod
    async def send(self, message: str) -> bool:
        """
        发送通知消息。

        Args:
            message: 消息文本

        Returns:
            是否发送成功
        """

    @property
    @abstractmethod
    def name(self) -> str:
        """渠道名称"""
