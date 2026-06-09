"""
LLM Client
LLM 客户端封装 - 支持 OpenAI 兼容接口
"""

import os
import logging
from pathlib import Path
from logging.handlers import TimedRotatingFileHandler
from typing import Any, Dict, List, Optional, AsyncGenerator
import asyncio
import aiohttp

logger = logging.getLogger(__name__)

# 专用 token 用量 logger（写入 logs/token_usage/token_usage.log）
_token_usage_logger: Optional[logging.Logger] = None


def _get_token_usage_logger() -> logging.Logger:
    global _token_usage_logger
    if _token_usage_logger is not None:
        return _token_usage_logger
    _token_usage_logger = logging.getLogger('token_usage')
    if not _token_usage_logger.handlers:
        log_dir = Path("logs/token_usage")
        log_dir.mkdir(parents=True, exist_ok=True)
        handler = TimedRotatingFileHandler(
            filename=log_dir / "token_usage.log",
            when='D', interval=1, backupCount=30, encoding='utf-8'
        )
        handler.setFormatter(logging.Formatter(
            fmt='[%(asctime)s.%(msecs)03d] %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        ))
        _token_usage_logger.addHandler(handler)
        _token_usage_logger.setLevel(logging.INFO)
        _token_usage_logger.propagate = False
    return _token_usage_logger


def log_token_usage(
    method: str,
    model: str,
    usage: Dict[str, int],
    session_id: Optional[str] = None,
    delta_prompt: Optional[int] = None,
    cumul_total: Optional[int] = None,
):
    prompt = usage.get("prompt_tokens", 0)
    completion = usage.get("completion_tokens", 0)
    total = usage.get("total_tokens", 0)
    session_part = f"session={session_id} | " if session_id else ""
    delta_part = ""
    if delta_prompt is not None and cumul_total is not None:
        delta_total = delta_prompt + completion
        delta_part = f" | delta_prompt={delta_prompt} | delta_total={delta_total} | cumul_total={cumul_total}"
    _get_token_usage_logger().info(
        f"{session_part}model={model} | method={method} | "
        f"prompt_tokens={prompt} | completion_tokens={completion} | total_tokens={total}{delta_part}"
    )

class LLMClient:
    """
    LLM 客户端
    
    支持 OpenAI 兼容接口，可用于：
    - OpenAI GPT
    - Claude
    - 本地部署的模型（如 vLLM、Ollama）
    - 其他兼容 OpenAI API 的服务
    """
    
    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: str = "https://api.openai.com/v1",
        model: str = "gpt-3.5-turbo",
        timeout: int = 180,
        max_tokens: int = 5000,
        temperature: float = 0.3,
        max_retries: int = 1
    ):
        """
        初始化 LLM 客户端
        
        Args:
            api_key: API Key（如果为 None，则从环境变量读取）
            base_url: API 基础 URL
            model: 模型名称
            timeout: 请求超时时间（秒）
            max_tokens: 最大生成 token 数
            temperature: 温度参数（0-2，越高越随机）
            max_retries: 最大重试次数
        """
        self.api_key = api_key or os.getenv("LLM_API_KEY")
        self.base_url = base_url
        self.model = model
        self.timeout = timeout
        self.max_tokens = max_tokens
        self.temperature = temperature
        self.max_retries = max_retries
        
        if not self.api_key:
            logger.warning("LLM_API_KEY 未设置，LLM 功能将不可用")
        
        self._session = None
        
        logger.info(f"LLMClient 初始化：model={model}, base_url={base_url}, timeout={timeout}s")
    
    async def _get_session(self):
        """获取异步会话"""
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        
        return self._session
    
    async def close(self):
        """关闭会话"""
        if self._session and not self._session.closed:
            await self._session.close()
    
    async def chat(
        self,
        messages: List[Dict[str, str]],
        system_prompt: Optional[str] = None,
        **kwargs
    ) -> str:
        """
        发送聊天请求
        
        Args:
            messages: 消息列表 [{"role": "user", "content": "..."}]
            system_prompt: 系统提示词
            **kwargs: 其他参数
        
        Returns:
            AI 回复的文本
        """
        if not self.api_key:
            return "错误：LLM_API_KEY 未配置"
        
        # 构建完整的消息列表
        all_messages = []
        if system_prompt:
            all_messages.append({"role": "system", "content": system_prompt})
        all_messages.extend(messages)
        
        # 合并参数
        params = {
            "model": self.model,
            "messages": all_messages,
            "max_tokens": kwargs.get("max_tokens", self.max_tokens),
            "temperature": kwargs.get("temperature", self.temperature),
            **kwargs
        }
        
        try:
            session = await self._get_session()
            
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
            
            url = f"{self.base_url}/chat/completions"
            
            logger.info(f"调用 LLM: {self.model}")
            
            async with session.post(url, json=params, headers=headers, timeout=aiohttp.ClientTimeout(total=self.timeout)) as response:
                if response.status != 200:
                    error_text = await response.text()
                    logger.error(f"LLM API 请求失败：{response.status} - {error_text}")
                    return f"错误：API 请求失败 ({response.status})"
                
                data = await response.json()
                
                if "choices" not in data or len(data["choices"]) == 0:
                    logger.error(f"LLM 返回数据格式异常：{data}")
                    return "错误：AI 返回数据格式异常"
                
                content = data["choices"][0]["message"]["content"]
                logger.info(f"LLM 调用成功，回复长度：{len(content)}")
                if "usage" in data:
                    log_token_usage("chat", self.model, data["usage"])
                return content
                
        except asyncio.TimeoutError:
            logger.error("LLM 请求超时")
            return "错误：请求超时，请重试"
        except Exception as e:
            logger.error(f"LLM 调用失败：{e}")
            return f"错误：{str(e)}"
    
    async def chat_stream(
        self,
        messages: List[Dict[str, str]],
        system_prompt: Optional[str] = None,
        **kwargs
    ) -> AsyncGenerator[str, None]:
        """
        发送流式聊天请求
        
        Args:
            messages: 消息列表
            system_prompt: 系统提示词
            **kwargs: 其他参数
        
        Yields:
            AI 回复的文本片段
        """
        if not self.api_key:
            yield "错误：LLM_API_KEY 未配置"
            return
        
        # 构建完整的消息列表
        all_messages = []
        if system_prompt:
            all_messages.append({"role": "system", "content": system_prompt})
        all_messages.extend(messages)
        
        # 合并参数
        params = {
            "model": self.model,
            "messages": all_messages,
            "max_tokens": kwargs.get("max_tokens", self.max_tokens),
            "temperature": kwargs.get("temperature", self.temperature),
            "stream": True,  # 启用流式
            **kwargs
        }
        
        try:
            session = await self._get_session()
            
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
            
            url = f"{self.base_url}/chat/completions"
            
            async with session.post(url, json=params, headers=headers, timeout=aiohttp.ClientTimeout(total=self.timeout)) as response:
                if response.status != 200:
                    error_text = await response.text()
                    logger.error(f"LLM API 请求失败：{response.status}")
                    yield f"错误：API 请求失败 ({response.status})"
                    return
                
                async for line in response.content:
                    line = line.decode('utf-8').strip()
                    if line.startswith('data: '):
                        data = line[6:]
                        if data == '[DONE]':
                            break
                        
                        try:
                            import json
                            chunk = json.loads(data)
                            if chunk["choices"] and len(chunk["choices"]) > 0:
                                delta = chunk["choices"][0]["delta"]
                                if "content" in delta:
                                    yield delta["content"]
                        except Exception as e:
                            logger.warning(f"解析流数据失败：{e}")
                            continue
                            
        except Exception as e:
            logger.error(f"流式调用失败：{e}")
            yield f"错误：{str(e)}"
    
    async def analyze_data(
        self,
        data: Dict[str, Any],
        prompt_template: str,
        system_prompt: Optional[str] = None
    ) -> str:
        """
        分析数据并生成报告
        
        Args:
            data: 数据字典
            prompt_template: Prompt 模板（使用 {key} 格式化）
            system_prompt: 系统提示词
        
        Returns:
            AI 生成的分析报告
        """
        try:
            # 格式化 Prompt
            user_prompt = prompt_template.format(**data)
            
            # 调用 LLM
            messages = [{"role": "user", "content": user_prompt}]
            result = await self.chat(messages, system_prompt=system_prompt)
            
            return result
            
        except Exception as e:
            logger.error(f"数据分析失败：{e}")
            return f"错误：{str(e)}"
    
    async def chat_with_tools(
        self,
        messages: List[Dict[str, str]],
        tools: List[Dict[str, Any]],
        system_prompt: Optional[str] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        发送带工具调用的聊天请求（Function Calling）
        
        Args:
            messages: 消息列表
            tools: 工具列表（JSON Schema 格式）
            system_prompt: 系统提示词
            **kwargs: 其他参数
        
        Returns:
            AI 响应（可能包含 tool_calls 或 content）
        """
        if not self.api_key:
            return {"content": "错误：LLM_API_KEY 未配置"}
        
        # 构建完整的消息列表
        all_messages = []
        if system_prompt:
            all_messages.append({"role": "system", "content": system_prompt})
        all_messages.extend(messages)
        
        # 合并参数
        params = {
            "model": self.model,
            "messages": all_messages,
            "max_tokens": kwargs.get("max_tokens", self.max_tokens),
            "temperature": kwargs.get("temperature", self.temperature),
            **kwargs
        }
        
        # 添加工具定义
        if tools:
            params["tools"] = tools
            params["tool_choice"] = "auto"  # 让 AI 自动决定是否调用工具
        
        # 重试机制
        last_error = None
        for attempt in range(self.max_retries + 1):
            try:
                session = await self._get_session()
                
                headers = {
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json"
                }
                
                url = f"{self.base_url}/chat/completions"
                
                logger.info(f"调用 LLM（带工具）: {self.model}, 工具数：{len(tools)}, 尝试：{attempt + 1}/{self.max_retries + 1}")
                
                async with session.post(url, json=params, headers=headers, timeout=aiohttp.ClientTimeout(total=self.timeout)) as response:
                    if response.status != 200:
                        error_text = await response.text()
                        logger.error(f"LLM API 请求失败：{response.status} - {error_text}")
                        if attempt < self.max_retries:
                            logger.info(f"等待 2 秒后重试...")
                            await asyncio.sleep(2)
                            continue
                        return {"content": f"错误：API 请求失败 ({response.status})"}
                    
                    data = await response.json()
                    
                    if "choices" not in data or len(data["choices"]) == 0:
                        logger.error(f"LLM 返回数据格式异常：{data}")
                        if attempt < self.max_retries:
                            await asyncio.sleep(2)
                            continue
                        return {"content": "错误：AI 返回数据格式异常"}
                    
                    choice = data["choices"][0]
                    message = choice["message"]
                    
                    usage = data.get("usage", {})

                    # 检查是否有工具调用
                    if "tool_calls" in message and message["tool_calls"]:
                        logger.info(f"LLM 返回工具调用：{len(message['tool_calls'])} 个")
                        return {
                            "tool_calls": message["tool_calls"],
                            "usage": usage,
                        }
                    else:
                        content = message.get("content", "")
                        logger.info(f"LLM 返回文本，长度：{len(content)}")
                        return {
                            "content": content,
                            "usage": usage,
                        }
                        
            except asyncio.TimeoutError as e:
                last_error = e
                logger.error(f"LLM 请求超时 (尝试 {attempt + 1}/{self.max_retries + 1})")
                if attempt < self.max_retries:
                    logger.info(f"等待 3 秒后重试...")
                    await asyncio.sleep(3)
                    continue
                return {"content": "错误：请求超时，请重试"}
            except Exception as e:
                last_error = e
                logger.error(f"LLM 调用失败 (尝试 {attempt + 1}/{self.max_retries + 1}): {e}")
                if attempt < self.max_retries:
                    await asyncio.sleep(2)
                    continue
                return {"content": f"错误：{str(e)}"}
        
        # 所有重试都失败
        return {"content": f"错误：多次重试后仍然失败 - {str(last_error)}"}
    
    def sync_chat(
        self,
        messages: List[Dict[str, str]],
        system_prompt: Optional[str] = None,
        **kwargs
    ) -> str:
        """
        同步聊天方法（用于非异步环境）
        
        Args:
            messages: 消息列表
            system_prompt: 系统提示词
            **kwargs: 其他参数
        
        Returns:
            AI 回复的文本
        """
        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
        
        return loop.run_until_complete(
            self.chat(messages, system_prompt=system_prompt, **kwargs)
        )
    
    def get_info(self) -> Dict[str, Any]:
        """获取客户端信息"""
        return {
            "model": self.model,
            "base_url": self.base_url,
            "max_tokens": self.max_tokens,
            "temperature": self.temperature,
            "api_key_configured": bool(self.api_key)
        }


# 全局 LLM 客户端实例
_global_llm: Optional[LLMClient] = None


def get_llm_client() -> LLMClient:
    """获取全局 LLM 客户端实例"""
    global _global_llm
    
    if _global_llm is None:
        _global_llm = LLMClient()
    
    return _global_llm


def set_llm_client(client: LLMClient):
    """设置全局 LLM 客户端实例"""
    global _global_llm
    _global_llm = client
