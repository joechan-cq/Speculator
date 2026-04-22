"""
大模型适配器基类
"""
from abc import ABC, abstractmethod
from typing import Optional, List, Dict, Any
import logging

logger = logging.getLogger(__name__)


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
        
        response = self.chat(messages, **kwargs)
        
        # 尝试解析 JSON
        try:
            # 清理响应，提取 JSON 部分
            response = response.strip()
            if response.startswith('```json'):
                response = response[7:]
            if response.endswith('```'):
                response = response[:-3]
            response = response.strip()
            
            return json.loads(response)
        except Exception as e:
            logger.error(f"解析 JSON 失败：{e}, 响应内容：{response}")
            raise ValueError(f"模型返回格式错误：{response}")
    
    def get_model_name(self) -> str:
        """获取模型名称"""
        return self.model
