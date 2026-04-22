"""
OpenAI 格式适配器
兼容 OpenAI、SiliconFlow、阿里云 DashScope 等支持 OpenAI 格式的 API
"""
import requests
from typing import Optional, List, Dict, Any
import logging

from .base import BaseLLMAdapter

logger = logging.getLogger(__name__)


class OpenAIAdapter(BaseLLMAdapter):
    """OpenAI 格式大模型适配器"""
    
    def __init__(
        self, 
        api_key: str, 
        model: str,
        base_url: str
    ):
        """
        初始化 OpenAI 适配器
        
        Args:
            api_key: API 密钥
            model: 模型名称
            base_url: API 基础 URL
                - OpenAI: https://api.openai.com/v1/chat/completions
                - SiliconFlow: https://api.siliconflow.cn/v1/chat/completions
                - 阿里云 DashScope: https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions
        """
        super().__init__(api_key, model, base_url)
    
    def _init_client(self):
        """初始化 HTTP 客户端"""
        # 使用 requests 库，不需要额外初始化
        pass
    
    def chat(self, messages: List[Dict[str, str]], **kwargs) -> str:
        """
        调用 OpenAI 格式聊天接口
        
        Args:
            messages: 消息列表
            **kwargs: 其他参数
                - temperature: 温度（默认 0.1，降低随机性）
                - max_tokens: 最大 token 数（默认 500）
                
        Returns:
            str: 模型响应内容
        """
        import json
        
        # 默认参数
        params = {
            'model': self.model,
            'messages': messages,
            'temperature': kwargs.get('temperature', 0.1),
            'max_tokens': kwargs.get('max_tokens', 500),
            'stream': False,
        }
        
        headers = {
            'Authorization': f'Bearer {self.api_key}',
            'Content-Type': 'application/json',
        }
        
        try:
            response = requests.post(
                self.base_url,
                headers=headers,
                json=params,
                timeout=30
            )
            
            # 检查响应状态
            response.raise_for_status()
            
            # 解析响应
            result = response.json()
            
            # 提取回复内容
            if 'choices' in result and len(result['choices']) > 0:
                content = result['choices'][0]['message']['content']
                logger.debug(f"OpenAI API 响应：{content[:100]}...")
                return content
            else:
                logger.error(f"OpenAI API 响应格式异常：{result}")
                raise ValueError("OpenAI API 响应格式异常")
                
        except requests.exceptions.RequestException as e:
            logger.error(f"OpenAI API 请求失败：{e}")
            raise Exception(f"OpenAI API 请求失败：{e}")
        except Exception as e:
            logger.error(f"OpenAI 调用失败：{e}")
            raise Exception(f"OpenAI 调用失败：{e}")
    
    def get_model_name(self) -> str:
        """获取模型名称"""
        return self.model
    
    def test_connection(self) -> bool:
        """测试连接"""
        try:
            test_messages = [{"role": "user", "content": "你好"}]
            response = self.chat(test_messages, max_tokens=10)
            return len(response) > 0
        except Exception as e:
            logger.error(f"OpenAI API 连接测试失败：{e}")
            return False
