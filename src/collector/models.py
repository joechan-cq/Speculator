"""
新闻数据模型
"""
import hashlib
import json
from dataclasses import dataclass, asdict
from datetime import datetime
from typing import Optional, List


@dataclass
class NewsItem:
    """新闻条目"""
    
    # 基础信息
    title: str                          # 新闻标题
    content: str                        # 新闻内容
    source: str                         # 文章来源
    url: str                            # 新闻链接
    publish_time: datetime              # 发布时间
    
    # 分类信息
    news_type: str                      # 新闻类型：stock/sector/market
    target_code: str                    # 目标代码
    target_name: str                    # 目标名称
    keywords: List[str] = None          # 关键词列表
    
    # 预留字段（暂时为空）
    summary: Optional[str] = None       # 摘要
    tags: Optional[List[str]] = None    # 标签
    sentiment_score: Optional[float] = None
    sentiment_label: Optional[str] = None
    importance_score: int = 0
    
    # 系统字段
    raw_data: Optional[dict] = None     # 原始数据
    checksum: Optional[str] = None      # 数据指纹
    
    def __post_init__(self):
        """初始化后处理"""
        if self.keywords is None:
            self.keywords = []
        if self.tags is None:
            self.tags = []
        
        # 自动生成 checksum
        if self.checksum is None:
            self.checksum = self._generate_checksum()
    
    def _generate_checksum(self) -> str:
        """生成数据指纹"""
        content = f"{self.title}{self.content}{self.url}"
        return hashlib.sha256(content.encode('utf-8')).hexdigest()
    
    def to_dict(self) -> dict:
        """转换为字典"""
        data = asdict(self)
        # 处理 datetime 对象
        if isinstance(self.publish_time, datetime):
            data['publish_time'] = self.publish_time.isoformat()
        return data
    
    @classmethod
    def from_akshare(cls, row: dict, news_type: str, target_code: str, target_name: str) -> 'NewsItem':
        """
        从 AKShare 数据创建 NewsItem
        
        Args:
            row: AKShare 返回的单条数据
            news_type: 新闻类型
            target_code: 目标代码
            target_name: 目标名称
            
        Returns:
            NewsItem: 新闻对象
        """
        # 提取关键词
        keywords_str = row.get('关键词', '')
        keywords = [keywords_str] if keywords_str else []
        
        # 处理发布时间
        publish_time = row.get('发布时间')
        if isinstance(publish_time, str):
            try:
                publish_time = datetime.fromisoformat(publish_time)
            except:
                publish_time = datetime.now()
        elif publish_time is None:
            publish_time = datetime.now()
        
        return cls(
            title=row.get('新闻标题', ''),
            content=row.get('新闻内容', ''),
            source=row.get('文章来源', ''),
            url=row.get('新闻链接', ''),
            publish_time=publish_time,
            news_type=news_type,
            target_code=target_code,
            target_name=target_name,
            keywords=keywords,
            raw_data=row
        )
