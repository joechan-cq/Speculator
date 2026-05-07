"""
存储模块
提供数据库连接和表结构管理
"""
from .database import Database
from .news_schema import get_schema, init_database
from .base import Base
from .task import SentimentTaskConfig, SentimentTaskLog, CollectorTaskConfig

__all__ = [
    'Database',
    'get_schema',
    'init_database',
    'Base',
    'SentimentTaskConfig',
    'SentimentTaskLog',
    'CollectorTaskConfig'
]
