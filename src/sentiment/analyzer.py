"""
情绪分析器核心实现
"""
from typing import List, Dict, Any, Optional
import logging
from datetime import datetime

from .models import SentimentResult
from .llm_adapters.base import BaseLLMAdapter
from .llm_adapters.openai_adapter import OpenAIAdapter

logger = logging.getLogger(__name__)


# 默认情绪分析 Prompt 模板（如果配置中没有提供）
DEFAULT_SENTIMENT_PROMPT = """你是一位专业的财经新闻分析师。请对以下新闻进行情绪分析：

【新闻标题】
{title}

【新闻内容】
{content}

【新闻来源】
{source}

请从以下维度进行分析：

1. **情绪标签**（三选一）：
   - 正面：利好消息，可能推动股价/市场上涨
   - 中性：客观报道，无明显倾向
   - 负面：利空消息，可能导致股价/市场下跌

2. **情绪得分**（-1.0 到 1.0）：
   - -1.0：极度负面
   - 0.0：完全中性
   - 1.0：极度正面
   请根据情绪强度给出精确分数

3. **重要性得分**（0.0 到 1.0）：
   综合考虑：
   - 影响范围（公司/行业/宏观经济）
   - 时效性（历史/预期/实时）
   - 来源权威性（自媒体/一般媒体/权威媒体/官方）
   - 内容深度（快讯/一般报道/深度分析）

4. **关键词**（3-5 个）：
   提取新闻的核心关键词

请严格按以下 JSON 格式返回：
{{
  "sentiment_label": "正面/中性/负面",
  "sentiment_score": 0.75,
  "importance_score": 0.68,
  "keywords": ["关键词 1", "关键词 2", "关键词 3"]
}}
"""


class SentimentAnalyzer:
    """情绪分析器"""
    
    def __init__(self, llm_adapter: Optional[BaseLLMAdapter] = None, prompt_template: str = None):
        """
        初始化情绪分析器
        
        Args:
            llm_adapter: 大模型适配器（可选，默认使用 OpenAI 格式适配器）
            prompt_template: 情绪分析 Prompt 模板（可选，默认使用内置模板）
        """
        self.llm = llm_adapter
        # 使用提供的 Prompt 或默认模板
        self.prompt_template = prompt_template if prompt_template else DEFAULT_SENTIMENT_PROMPT
    
    @classmethod
    def from_config(cls, config: Dict[str, Any]) -> 'SentimentAnalyzer':
        """
        从配置创建分析器
        
        Args:
            config: 配置字典
                - api_key: API 密钥
                - model: 模型名称
                - base_url: API 基础 URL
                - sentiment_prompt: 情绪分析 Prompt 模板（可选）
                
        Returns:
            SentimentAnalyzer: 情绪分析器实例
        """
        api_key = config.get('api_key', '')
        model = config.get('model', '')
        base_url = config.get('base_url', '')
        sentiment_prompt = config.get('sentiment_prompt', '')
        
        if not api_key:
            raise ValueError("API 密钥不能为空")
        
        if not model:
            raise ValueError("模型名称不能为空")
        
        if not base_url:
            raise ValueError("API 基础 URL 不能为空")
        
        # 使用 OpenAI 格式适配器（兼容任意 OpenAI 格式 API）
        llm_adapter = OpenAIAdapter(api_key=api_key, model=model, base_url=base_url)
        
        return cls(llm_adapter, sentiment_prompt)
    
    def analyze(self, news_item: Any) -> SentimentResult:
        """
        分析单条新闻的情绪
        
        Args:
            news_item: 新闻对象（NewsItem）
            
        Returns:
            SentimentResult: 情绪分析结果
        """
        try:
            # 构建 Prompt
            prompt = self._build_prompt(news_item)
            
            # 调用大模型
            messages = [{"role": "user", "content": prompt}]
            response = self.llm.chat_with_json(messages)
            
            # 解析结果
            result = self._parse_response(response, news_item)
            
            logger.info(
                f"情绪分析完成：{news_item.title[:30]}... -> "
                f"{result.sentiment_label} ({result.sentiment_score})"
            )
            
            return result
            
        except Exception as e:
            logger.error(f"情绪分析失败：{e}")
            # 返回默认中性结果
            return SentimentResult(
                sentiment_label='中性',
                sentiment_score=0.0,
                importance_score=0.5,
                keywords=[],
                model_name=self.llm.get_model_name() if self.llm else 'unknown'
            )
    
    def batch_analyze(
        self, 
        news_items: List[Any], 
        batch_size: int = 10
    ) -> List[SentimentResult]:
        """
        批量分析新闻情绪
        
        Args:
            news_items: 新闻对象列表
            batch_size: 批次大小（默认 10）
            
        Returns:
            List[SentimentResult]: 情绪分析结果列表
        """
        results = []
        total = len(news_items)
        
        logger.info(f"开始批量情绪分析：共 {total} 条新闻，批次大小 {batch_size}")
        
        for i in range(0, total, batch_size):
            batch = news_items[i:i + batch_size]
            logger.info(f"处理批次 {i//batch_size + 1}/{(total + batch_size - 1)//batch_size}")
            
            for news_item in batch:
                try:
                    result = self.analyze(news_item)
                    results.append(result)
                except Exception as e:
                    logger.error(f"分析新闻失败：{news_item.title[:30]}... - {e}")
                    # 添加默认结果
                    results.append(SentimentResult(
                        sentiment_label='中性',
                        sentiment_score=0.0,
                        importance_score=0.5,
                        keywords=[],
                        model_name=self.llm.get_model_name() if self.llm else 'unknown'
                    ))
        
        logger.info(f"批量情绪分析完成：成功 {len(results)}/{total} 条")
        return results
    
    def _build_prompt(self, news_item: Any) -> str:
        """
        构建分析 Prompt
        
        Args:
            news_item: 新闻对象
            
        Returns:
            str: 完整的 Prompt
        """
        # 提取新闻信息
        title = getattr(news_item, 'title', '')
        content = getattr(news_item, 'content', '')
        source = getattr(news_item, 'source', '')
        
        # 如果内容太长，截断（保留关键信息）
        if len(content) > 2000:
            content = content[:2000] + "..."
        
        # 填充模板
        prompt = self.prompt_template.format(
            title=title,
            content=content,
            source=source
        )
        
        return prompt
    
    def _parse_response(
        self, 
        response: Dict[str, Any], 
        news_item: Any
    ) -> SentimentResult:
        """
        解析模型响应
        
        Args:
            response: 模型返回的 JSON 数据
            news_item: 原始新闻对象
            
        Returns:
            SentimentResult: 情绪分析结果
        """
        # 提取字段
        sentiment_label = response.get('sentiment_label', '中性')
        sentiment_score = response.get('sentiment_score', 0.0)
        importance_score = response.get('importance_score', 0.5)
        keywords = response.get('keywords', [])
        
        # 创建结果对象
        result = SentimentResult(
            sentiment_label=sentiment_label,
            sentiment_score=float(sentiment_score),
            importance_score=float(importance_score),
            keywords=keywords if isinstance(keywords, list) else [],
            model_name=self.llm.get_model_name(),
            raw_response=str(response)
        )
        
        return result
    
    def test_connection(self) -> bool:
        """测试大模型连接"""
        if not self.llm:
            return False
        
        try:
            test_prompt = "请用一句话回答：1+1 等于几？"
            messages = [{"role": "user", "content": test_prompt}]
            response = self.llm.chat(messages, max_tokens=10)
            return len(response) > 0
        except Exception as e:
            logger.error(f"连接测试失败：{e}")
            return False
