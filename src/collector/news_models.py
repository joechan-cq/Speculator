"""
新闻数据模型
"""
from datetime import datetime
from typing import List, Optional, Dict, Any
import hashlib
import json


class NewsItem:
    """新闻数据项"""
    
    def __init__(
        self,
        title: str,
        content: str,
        source: str,
        url: str,
        publish_time: datetime,
        news_type: str = 'stock',
        target_code: str = '',
        target_name: str = '',
        keywords: Optional[List[str]] = None,
        summary: str = '',
        tags: Optional[List[str]] = None,
        sentiment_score: float = 0.0,
        sentiment_label: str = '',
        importance_score: float = 0.0,
        raw_data: Optional[Dict[str, Any]] = None,
        checksum: str = ''
    ):
        """
        初始化新闻项
        
        Args:
            title: 新闻标题
            content: 新闻内容
            source: 新闻来源
            url: 新闻链接
            publish_time: 发布时间
            news_type: 新闻类型 (stock/sector/market)
            target_code: 目标代码（股票代码/板块代码）
            target_name: 目标名称（股票名称/板块名称）
            keywords: 关键词列表
            summary: 新闻摘要
            tags: 标签列表
            sentiment_score: 情绪得分
            sentiment_label: 情绪标签
            importance_score: 重要性得分
            raw_data: 原始数据
            checksum: 数据校验和
        """
        self.title = title
        self.content = content
        self.source = source
        self.url = url
        self.publish_time = publish_time
        self.news_type = news_type
        self.target_code = target_code
        self.target_name = target_name
        self.keywords = keywords or []
        self.summary = summary
        self.tags = tags or []
        self.sentiment_score = sentiment_score
        self.sentiment_label = sentiment_label
        self.importance_score = importance_score
        self.raw_data = raw_data or {}
        # 用 url（唯一性强）或 title+publish_time 计算去重指纹
        if not checksum:
            key = self.url.strip() if self.url and self.url.strip() else (
                f"{self.title}|{self.publish_time.strftime('%Y%m%d%H%M%S') if self.publish_time else ''}"
            )
            checksum = hashlib.md5(key.encode('utf-8')).hexdigest()
        self.checksum = checksum
    
    @classmethod
    def from_akshare(cls, row: Dict[str, Any], news_type: str, 
                     target_code: str, target_name: str, source: str = 'eastmoney') -> 'NewsItem':
        """
        从 AKShare 数据创建 NewsItem
        
        Args:
            row: AKShare 返回的行数据
            news_type: 新闻类型
            target_code: 目标代码
            target_name: 目标名称
            source: 数据源
            
        Returns:
            NewsItem: 新闻项
        """
        keywords = []
        keyword_str = row.get('keyword', '') or row.get('关键词', '')
        if keyword_str:
            keywords = [k.strip() for k in keyword_str.split(';') if k.strip()]
        
        publish_time = row.get('date') or row.get('发布时间')
        if isinstance(publish_time, str):
            try:
                publish_time = datetime.strptime(publish_time, '%Y-%m-%d %H:%M:%S')
            except:
                publish_time = datetime.now()
        elif not isinstance(publish_time, datetime):
            publish_time = datetime.now()
        
        return cls(
            title=row.get('title', '') or row.get('新闻标题', ''),
            content=row.get('content', '') or row.get('新闻内容', ''),
            source=row.get('source', '') or row.get('文章来源', source),
            url=row.get('url', '') or row.get('新闻链接', ''),
            publish_time=publish_time,
            news_type=news_type,
            target_code=target_code,
            target_name=target_name,
            keywords=keywords
        )
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'title': self.title,
            'content': self.content,
            'source': self.source,
            'url': self.url,
            'publish_time': self.publish_time.strftime('%Y-%m-%d %H:%M:%S') if self.publish_time else None,
            'news_type': self.news_type,
            'target_code': self.target_code,
            'target_name': self.target_name,
            'keywords': json.dumps(self.keywords, ensure_ascii=False) if self.keywords else '[]'
        }
    
    def __repr__(self) -> str:
        return f"<NewsItem(title='{self.title}', type='{self.news_type}', target='{self.target_name}')>"
