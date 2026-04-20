"""
存储模块
提供数据库连接和新闻表结构管理
"""
from .database import Database
from .news_schema import get_schema, init_database
from .base import Base

__all__ = ['Database', 'get_schema', 'init_database', 'Base']
