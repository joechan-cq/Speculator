"""
大模型适配器
"""
from .base import BaseLLMAdapter
from .openai_adapter import OpenAIAdapter

__all__ = ['BaseLLMAdapter', 'OpenAIAdapter']
