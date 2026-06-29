"""
LLM Client
LLM 客户端封装 - 基于 OpenAI SDK
"""

import os
from typing import Any, Dict, List, Optional, AsyncGenerator
import asyncio

import openai
from openai import AsyncOpenAI

from src.monitor.logger import agent_logger as logger, token_usage_logger as _token_usage_logger


def _get_token_usage_logger():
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
    LLM 客户端（基于 OpenAI SDK）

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
        max_retries: int = 1,
    ):
        self.api_key = api_key or os.getenv("LLM_API_KEY")
        self.base_url = base_url
        self.model = model
        self.timeout = timeout
        self.max_tokens = max_tokens
        self.temperature = temperature
        self.max_retries = max_retries

        self._client: Optional[AsyncOpenAI] = None

        if not self.api_key:
            logger.warning("LLM_API_KEY 未设置，LLM 功能将不可用")

        logger.debug(f"LLMClient 初始化：model={model}, base_url={base_url}, timeout={timeout}s")

    def _get_client(self) -> AsyncOpenAI:
        if self._client is None:
            self._client = AsyncOpenAI(
                api_key=self.api_key,
                base_url=self.base_url,
                timeout=float(self.timeout),
                max_retries=self.max_retries,
            )
        return self._client

    async def close(self):
        if self._client:
            await self._client.close()
            self._client = None

    async def chat(
        self,
        messages: List[Dict[str, str]],
        system_prompt: Optional[str] = None,
        **kwargs,
    ) -> str:
        if not self.api_key:
            return "错误：LLM_API_KEY 未配置"

        all_messages = []
        if system_prompt:
            all_messages.append({"role": "system", "content": system_prompt})
        all_messages.extend(messages)

        try:
            client = self._get_client()
            logger.debug(f"调用 LLM: {self.model}")
            response = await client.chat.completions.create(
                model=kwargs.get("model", self.model),
                messages=all_messages,
                max_tokens=kwargs.get("max_tokens", self.max_tokens),
                temperature=kwargs.get("temperature", self.temperature),
            )
            content = response.choices[0].message.content or ""
            logger.debug(f"LLM 调用成功，回复长度：{len(content)}")
            if response.usage:
                log_token_usage("chat", self.model, response.usage.model_dump())
            return content

        except openai.APITimeoutError:
            logger.error("LLM 请求超时")
            return "错误：请求超时，请重试"
        except Exception as e:
            logger.error(f"LLM 调用失败：{e}")
            return f"错误：{str(e)}"

    async def chat_stream(
        self,
        messages: List[Dict[str, str]],
        system_prompt: Optional[str] = None,
        **kwargs,
    ) -> AsyncGenerator[str, None]:
        if not self.api_key:
            yield "错误：LLM_API_KEY 未配置"
            return

        all_messages = []
        if system_prompt:
            all_messages.append({"role": "system", "content": system_prompt})
        all_messages.extend(messages)

        try:
            client = self._get_client()
            stream = await client.chat.completions.create(
                model=kwargs.get("model", self.model),
                messages=all_messages,
                max_tokens=kwargs.get("max_tokens", self.max_tokens),
                temperature=kwargs.get("temperature", self.temperature),
                stream=True,
            )
            async for chunk in stream:
                if not chunk.choices:
                    continue
                content = chunk.choices[0].delta.content
                if content:
                    yield content

        except Exception as e:
            logger.error(f"流式调用失败：{e}")
            yield f"错误：{str(e)}"

    async def analyze_data(
        self,
        data: Dict[str, Any],
        prompt_template: str,
        system_prompt: Optional[str] = None,
    ) -> str:
        try:
            user_prompt = prompt_template.format(**data)
            messages = [{"role": "user", "content": user_prompt}]
            return await self.chat(messages, system_prompt=system_prompt)
        except Exception as e:
            logger.error(f"数据分析失败：{e}")
            return f"错误：{str(e)}"

    async def chat_with_tools(
        self,
        messages: List[Dict[str, str]],
        tools: List[Dict[str, Any]],
        system_prompt: Optional[str] = None,
        **kwargs,
    ) -> Dict[str, Any]:
        """
        发送带工具调用的聊天请求（Function Calling）

        Returns:
            {"tool_calls": [...], "usage": {...}}  或
            {"content": "...", "usage": {...}}
        """
        if not self.api_key:
            return {"content": "错误：LLM_API_KEY 未配置"}

        all_messages = []
        if system_prompt:
            all_messages.append({"role": "system", "content": system_prompt})
        all_messages.extend(messages)

        create_kwargs: Dict[str, Any] = dict(
            model=kwargs.get("model", self.model),
            messages=all_messages,
            max_tokens=kwargs.get("max_tokens", self.max_tokens),
            temperature=kwargs.get("temperature", self.temperature),
        )
        if tools:
            create_kwargs["tools"] = tools
            create_kwargs["tool_choice"] = "auto"
        if "extra_body" in kwargs:
            create_kwargs["extra_body"] = kwargs["extra_body"]

        try:
            client = self._get_client()
            logger.debug(f"调用 LLM（带工具）: {self.model}, 工具数：{len(tools)}")
            response = await client.chat.completions.create(**create_kwargs)

            message = response.choices[0].message
            usage = response.usage.model_dump() if response.usage else {}

            thinking = getattr(message, 'reasoning_content', None) or ""

            if message.tool_calls:
                logger.debug(f"LLM 返回工具调用：{len(message.tool_calls)} 个")
                tool_calls = [
                    {
                        "id": tc.id,
                        "type": tc.type,
                        "function": {
                            "name": tc.function.name,
                            "arguments": tc.function.arguments,
                        },
                    }
                    for tc in message.tool_calls
                ]
                return {"tool_calls": tool_calls, "usage": usage, "thinking": thinking}
            else:
                content = message.content or ""
                logger.debug(f"LLM 返回文本，长度：{len(content)}")
                return {"content": content, "usage": usage, "thinking": thinking}

        except openai.APITimeoutError:
            logger.error("LLM 请求超时")
            return {"content": "错误：请求超时，请重试"}
        except Exception as e:
            logger.error(f"LLM 调用失败：{e}")
            return {"content": f"错误：{str(e)}"}

    async def chat_with_tools_stream(
        self,
        messages: List[Dict[str, str]],
        tools: List[Dict[str, Any]],
        system_prompt: Optional[str] = None,
        **kwargs,
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        流式发送带工具调用的聊天请求

        Yields:
            {"type": "content_delta", "delta": "..."}  — 文本片段（LLM 思考过程）
            {"type": "result", "tool_calls": [...] | None, "content": "...", "usage": {...}}  — 最终结果
        """
        if not self.api_key:
            yield {"type": "result", "content": "错误：LLM_API_KEY 未配置", "tool_calls": None, "usage": {}}
            return

        all_messages = []
        if system_prompt:
            all_messages.append({"role": "system", "content": system_prompt})
        all_messages.extend(messages)

        create_kwargs: Dict[str, Any] = dict(
            model=kwargs.get("model", self.model),
            messages=all_messages,
            max_tokens=kwargs.get("max_tokens", self.max_tokens),
            temperature=kwargs.get("temperature", self.temperature),
            stream=True,
            stream_options={"include_usage": True},
        )
        if tools:
            create_kwargs["tools"] = tools
            create_kwargs["tool_choice"] = kwargs.get("tool_choice", "auto")

        try:
            client = self._get_client()
            logger.debug(f"调用 LLM（流式带工具）: {self.model}, 工具数：{len(tools)}")

            content_parts: List[str] = []
            reasoning_parts: List[str] = []
            tool_calls_acc: Dict[int, Dict[str, Any]] = {}
            usage: Dict[str, Any] = {}

            stream = await client.chat.completions.create(**create_kwargs)
            async for chunk in stream:
                if hasattr(chunk, 'usage') and chunk.usage:
                    usage = chunk.usage.model_dump()

                if not chunk.choices:
                    continue

                delta = chunk.choices[0].delta

                # reasoning_content（thinking 模式下的思考过程）
                rc = getattr(delta, 'reasoning_content', None)
                if rc:
                    reasoning_parts.append(rc)

                if delta.content:
                    content_parts.append(delta.content)
                    yield {"type": "content_delta", "delta": delta.content}

                if delta.tool_calls:
                    for tc in delta.tool_calls:
                        idx = tc.index
                        if idx not in tool_calls_acc:
                            tool_calls_acc[idx] = {
                                "id": "",
                                "type": "function",
                                "function": {"name": "", "arguments": ""}
                            }
                        acc = tool_calls_acc[idx]
                        if tc.id:
                            acc["id"] = tc.id
                        if tc.function:
                            if tc.function.name:
                                acc["function"]["name"] += tc.function.name
                            if tc.function.arguments:
                                acc["function"]["arguments"] += tc.function.arguments

            full_content = "".join(content_parts)
            full_reasoning = "".join(reasoning_parts) or None
            if tool_calls_acc:
                tool_calls = [tool_calls_acc[i] for i in sorted(tool_calls_acc.keys())]
                logger.debug(f"LLM 流式返回工具调用：{len(tool_calls)} 个")
                yield {"type": "result", "tool_calls": tool_calls, "content": full_content, "reasoning_content": full_reasoning, "usage": usage}
            else:
                logger.debug(f"LLM 流式返回文本，长度：{len(full_content)}")
                yield {"type": "result", "tool_calls": None, "content": full_content, "reasoning_content": full_reasoning, "usage": usage}

        except openai.APITimeoutError:
            logger.error("LLM 流式请求超时")
            yield {"type": "result", "content": "错误：请求超时，请重试", "tool_calls": None, "usage": {}}
        except Exception as e:
            logger.error(f"LLM 流式调用失败：{e}")
            yield {"type": "result", "content": f"错误：{str(e)}", "tool_calls": None, "usage": {}}

    def sync_chat(
        self,
        messages: List[Dict[str, str]],
        system_prompt: Optional[str] = None,
        **kwargs,
    ) -> str:
        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
        return loop.run_until_complete(
            self.chat(messages, system_prompt=system_prompt, **kwargs)
        )

    def get_info(self) -> Dict[str, Any]:
        return {
            "model": self.model,
            "base_url": self.base_url,
            "max_tokens": self.max_tokens,
            "temperature": self.temperature,
            "api_key_configured": bool(self.api_key),
        }


# 全局 LLM 客户端实例
_global_llm: Optional[LLMClient] = None


def get_llm_client() -> LLMClient:
    global _global_llm
    if _global_llm is None:
        _global_llm = LLMClient()
    return _global_llm


def set_llm_client(client: LLMClient):
    global _global_llm
    _global_llm = client
