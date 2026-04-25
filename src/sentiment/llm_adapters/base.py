"""
大模型适配器基类
"""
from abc import ABC, abstractmethod
from typing import Optional, List, Dict, Any
import logging

from src.monitor.logger import sentiment_logger

logger = sentiment_logger.logger


class BaseLLMAdapter(ABC):
    """大模型适配器基类"""
    
    def __init__(self, api_key: str, model: str, base_url: Optional[str] = None):
        """
        初始化适配器
        
        Args:
            api_key: API 密钥
            model: 模型名称
            base_url: API 基础 URL（可选）
        """
        self.api_key = api_key
        self.model = model
        self.base_url = base_url
        self.client = None
        self._init_client()
    
    @abstractmethod
    def _init_client(self):
        """初始化客户端"""
        pass
    
    @abstractmethod
    def chat(self, messages: List[Dict[str, str]], **kwargs) -> str:
        """
        聊天接口
        
        Args:
            messages: 消息列表，格式：[{"role": "user", "content": "你好"}]
            **kwargs: 其他参数（temperature, max_tokens 等）
            
        Returns:
            str: 模型响应内容
        """
        pass
    
    def chat_with_json(self, messages: List[Dict[str, str]], **kwargs) -> Dict[str, Any]:
        """
        聊天接口（JSON 格式响应）
        
        Args:
            messages: 消息列表
            **kwargs: 其他参数
            
        Returns:
            Dict: 解析后的 JSON 数据
        """
        import json
        
        # 添加 JSON 格式要求
        system_message = {
            "role": "system",
            "content": "请严格按照 JSON 格式返回结果，不要包含任何额外说明。"
        }
        
        if messages and messages[0].get('role') == 'system':
            messages[0]['content'] += '\n\n请严格按照 JSON 格式返回结果，不要包含任何额外说明。'
        else:
            messages = [system_message] + messages
        
        # 记录请求内容
        logger.info(f"LLM JSON 请求 - 模型: {self.model}")
        for msg in messages:
            role = msg.get('role', 'unknown')
            content = msg.get('content', '')
            logger.info(f"  [{role}]: {content[:500]}{'...' if len(content) > 500 else ''}")
        
        response = self.chat(messages, **kwargs)
        
        # 记录原始响应
        logger.info(f"LLM 原始响应: {response[:500]}{'...' if len(response) > 500 else ''}")
        
        # 尝试解析 JSON
        try:
            # 清理响应，提取 JSON 部分
            cleaned = response.strip()
            if cleaned.startswith('```json'):
                cleaned = cleaned[7:]
            if cleaned.endswith('```'):
                cleaned = cleaned[:-3]
            cleaned = cleaned.strip()
            
            result = json.loads(cleaned)
            logger.info(f"JSON 解析成功: {json.dumps(result, ensure_ascii=False)[:200]}")
            return result
        except Exception as e:
            logger.error(f"解析 JSON 失败：{e}, 响应内容：{response}")
            raise ValueError(f"模型返回格式错误：{response}")
    
    def get_model_name(self) -> str:
        """获取模型名称"""
        return self.model
