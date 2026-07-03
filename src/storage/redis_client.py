"""
Redis 客户端单例管理

提供全局统一的 Redis 客户端实例，避免重复创建连接
"""
import redis
import sys
from typing import Optional, cast
from src.monitor.logger import services_logger
from config import get_config


class RedisClientManager:
    """Redis 客户端管理器（单例模式）"""
    
    _instance: Optional['RedisClientManager'] = None
    _clients: dict = {}
    
    def __init__(self):
        """初始化时加载配置"""
        self.config = get_config()
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def get_client(self, db: int = 0, decode_responses: bool = True) -> redis.Redis:
        """
        获取指定数据库的 Redis 客户端
        
        Args:
            db: Redis 数据库编号（0-15）
            decode_responses: 是否自动解码响应
        
        Returns:
            Redis 客户端实例
        """
        cache_key = f"db_{db}"
        
        if cache_key not in self._clients:
            try:
                use_resp2 = sys.platform == 'win32'
                client = redis.Redis(
                    host='localhost',
                    port=self.config.ports.redis,
                    db=db,
                    decode_responses=decode_responses,
                    socket_connect_timeout=5,
                    socket_timeout=5,
                    retry_on_timeout=True,
                    protocol=2 if use_resp2 else 3
                )
                # 测试连接
                client.ping()
                self._clients[cache_key] = client
                services_logger.debug(f"Redis 客户端已创建：db={db}, port={self.config.ports.redis}")
            except redis.ConnectionError as e:
                services_logger.error(f"Redis 连接失败：{e}")
                raise
            except Exception as e:
                services_logger.error(f"创建 Redis 客户端失败：{e}")
                raise
        
        return self._clients[cache_key]
    
    def close_all(self):
        """关闭所有 Redis 连接"""
        for db_key, client in self._clients.items():
            try:
                client.close()
                services_logger.debug(f"Redis 客户端已关闭：{db_key}")
            except Exception as e:
                services_logger.warning(f"关闭 Redis 客户端失败：{db_key} - {e}")
        self._clients.clear()
    
    def ping(self, db: int = 0) -> bool:
        """
        测试 Redis 连接
        
        Args:
            db: Redis 数据库编号
        
        Returns:
            是否连接成功
        """
        try:
            client = self.get_client(db=db)
            return cast(bool, client.ping())
        except Exception:
            return False


# 全局单例
redis_manager = RedisClientManager()


def get_redis_client(db: int = 0, decode_responses: bool = True) -> redis.Redis:
    """
    获取 Redis 客户端的便捷函数
    
    Args:
        db: Redis 数据库编号（0-15）
        decode_responses: 是否自动解码响应
    
    Returns:
        Redis 客户端实例
    
    Example:
        >>> from src.storage.redis_client import get_redis_client
        >>> client = get_redis_client(db=2)
        >>> client.set('key', 'value')
    """
    return redis_manager.get_client(db=db, decode_responses=decode_responses)
