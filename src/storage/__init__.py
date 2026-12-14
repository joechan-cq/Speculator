"""
存储模块
提供数据库连接和表结构管理

注意：schema 现在由 SQLAlchemy ORM（src/storage/task.py 等）+ Alembic（migrations/）
统一管理，news_schema.py 里的原始 SQL 已废弃，不再从这里 re-export。
"""
from .database import Database
from .base import Base
from .task import SentimentTaskConfig, SentimentTaskLog, CollectorTaskConfig

__all__ = [
    'Database',
    'Base',
    'SentimentTaskConfig',
    'SentimentTaskLog',
    'CollectorTaskConfig'
]
