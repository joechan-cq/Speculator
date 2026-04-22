"""
情绪分析结果模型
"""
from dataclasses import dataclass
from typing import List, Optional
from datetime import datetime


@dataclass
class SentimentResult:
    """情绪分析结果"""
    
    sentiment_label: str  # 情绪标签：正面/中性/负面
    sentiment_score: float  # 情绪得分：-1.0 到 1.0
    importance_score: float  # 重要性得分：0.0 到 1.0
    keywords: List[str]  # 关键词列表
    confidence: float = 1.0  # 置信度：0.0 到 1.0
    analysis_time: datetime = None  # 分析时间
    model_name: str = ""  # 使用的模型名称
    raw_response: str = ""  # 原始响应
    
    def __post_init__(self):
        """后处理：验证和规范化"""
        if self.analysis_time is None:
            self.analysis_time = datetime.now()
        
        # 验证分数范围
        self.sentiment_score = max(-1.0, min(1.0, self.sentiment_score))
        self.importance_score = max(0.0, min(1.0, self.importance_score))
        self.confidence = max(0.0, min(1.0, self.confidence))
        
        # 验证情绪标签
        valid_labels = ['正面', '中性', '负面']
        if self.sentiment_label not in valid_labels:
            # 尝试映射
            label_mapping = {
                'positive': '正面',
                'neutral': '中性',
                'negative': '负面',
                '正': '正面',
                '中': '中性',
                '负': '负面',
            }
            self.sentiment_label = label_mapping.get(
                self.sentiment_label.lower(), 
                '中性'
            )
    
    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            'sentiment_label': self.sentiment_label,
            'sentiment_score': round(self.sentiment_score, 4),
            'importance_score': round(self.importance_score, 4),
            'confidence': round(self.confidence, 4),
            'keywords': self.keywords,
            'analysis_time': self.analysis_time.isoformat() if self.analysis_time else None,
            'model_name': self.model_name,
        }
