"""
新闻采集模块
"""
from .collector import NewsCollector
from .news_models import NewsItem
from .storage import NewsStorage

__all__ = ['NewsCollector', 'NewsItem', 'NewsStorage']
