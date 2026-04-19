"""
服务层 - 基础服务类
"""
from datetime import datetime
from typing import Optional, Dict, Any
import redis
import json
from abc import ABC, abstractmethod


class BaseService(ABC):
    """服务基类，提供通用的状态管理功能"""
    
    def __init__(self, service_name: str):
        self.service_name = service_name
        self.redis_client = redis.Redis(
            host='localhost',
            port=6379,
            db=3,
            decode_responses=True
        )
        self._status_key = f"service:{service_name}:status"
    
    def _save_status(self, status: Dict[str, Any]):
        """保存服务状态到 Redis"""
        status['updated_at'] = datetime.now().isoformat()
        self.redis_client.setex(
            self._status_key,
            86400,  # 24 小时过期
            json.dumps(status, ensure_ascii=False)
        )
        
        # 发布状态更新事件
        self.redis_client.publish(
            'service_status_updates',
            json.dumps({
                'service': self.service_name,
                **status
            }, ensure_ascii=False)
        )
    
    def _get_status(self) -> Dict[str, Any]:
        """从 Redis 获取服务状态"""
        data = self.redis_client.get(self._status_key)
        if data:
            return json.loads(data)
        return {
            'service': self.service_name,
            'status': 'unknown',
            'message': '服务状态不存在'
        }
