"""
情绪分析模块
提供对财经新闻的情绪分析功能
"""
from .analyzer import SentimentAnalyzer
from .models import SentimentResult

__all__ = ['SentimentAnalyzer', 'SentimentResult']
