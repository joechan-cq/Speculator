"""
Android Sub Agent
Flash 模型驱动的 Android 设备控制子 Agent

主 Agent (Pro) 将设备控制任务委托给本子 Agent，
本子 Agent 使用轻量级 Flash 模型自主执行截图/点击/输入等操作序列，
返回纯文字结果，截图 base64 不进入主 Agent 的 context，大幅降低 token 消耗。
"""

import asyncio
import inspect
import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..llm_client import LLMClient, log_token_usage
from ..tools.android_control_tool import AndroidControlTool
from src.monitor.logger import get_sub_agent_logger

logger = get_sub_agent_logger()


_SYSTEM_PROMPT_BASE = """你是手机 APP 的设备操作助手。你接收的是**业务级任务**（如"进入持仓页面并返回持仓数据"、"市价买入 000063 2600 股"），你需要自主拆解为具体的截图/点击/输入操作序列来完成。

## 工作方式
1. 先截图（ocr=true）确认当前页面，判断当前所在位置
2. 根据 OCR 结果定位目标元素，使用百分比坐标（0.0-1.0）执行操作
3. 操作后截图确认结果，必要时重试
4. 所有操作完成后，输出纯文字结果摘要，不再调用任何工具

## 强制规则（不可跳过）

### 输入框填写：必须三步走
每次向输入框填写内容，**无论输入框看起来是否为空**，都必须严格按以下顺序执行：
1. `tap` 点击输入框使其聚焦。因为截图的时机问题，未必能截图到光标，所以点击后不需要确认是否聚焦，直接输入即可。
2. `clear_input` 清空输入框中的原有内容
3. `input_text` 输入实际需要的内容
**禁止**在未执行 `clear_input` 的情况下直接 `input_text`，否则会在旧内容后追加导致数值错误。

## 其他注意事项
- 如果连续 3 次操作未实现目标，结束此次任务，输出 "失败" 结果
- 最多只能调用20次工具，超过后结束任务，输出 "失败" 结果

## 输出规范
完成所有操作后，输出纯文字摘要（不再调用工具）：
- 执行结果：成功 or 失败
- 完整数据：持仓、成交价、数量、订单状态等，**不要省略字段**
- 异常说明（如有）
"""


class AndroidSubAgent:
    """
    Flash 模型驱动的 Android 设备控制子 Agent。

    接收自然语言任务，自主执行一系列 Android 控制操作，
    返回纯文字结果，截图不传回主 Agent。
    """

    def __init__(
        self,
        parent_llm: LLMClient,
        flash_model: Optional[str] = None,
    ):
        """
        Args:
            parent_llm: 主 Agent 的 LLM 客户端，用于复用 base_url / api_key
            flash_model: Flash 模型名称，优先级：参数 > config_service > 环境变量 > parent_llm.model
        """
        cfg = self._load_config()
        model    = flash_model or cfg.get("model")    or os.getenv("ANDROID_AGENT_MODEL") or parent_llm.model
        api_key  = cfg.get("api_key")  or parent_llm.api_key
        base_url = cfg.get("base_url") or parent_llm.base_url
        self.llm_client = LLMClient(
            model=model,
            base_url=base_url,
            api_key=api_key,
            timeout=parent_llm.timeout,
            max_tokens=4000,   # UI 操作不需要长输出，固定上限降低成本
            temperature=parent_llm.temperature,
        )
        self._system_prompt = _SYSTEM_PROMPT_BASE + self._load_skills()
        self.android_tool = AndroidControlTool()
        self._tools: Dict[str, Dict[str, Any]] = {}
        self._build_tools()
        logger.info(f"AndroidSubAgent 初始化完成，模型：{model}")

    @staticmethod
    def _load_skills() -> str:
        """加载 sub_agent_skills/ 下所有 .md 文件，拼成知识库追加到 prompt。"""
        skills_dir = Path(__file__).parent / "sub_agent_skills"
        knowledge = ""
        if not skills_dir.exists():
            return knowledge
        for skill_file in sorted(skills_dir.glob("*.md")):
            try:
                knowledge += f"\n\n{skill_file.read_text(encoding='utf-8')}"
                logger.info(f"AndroidSubAgent 已加载 skill：{skill_file.name}")
            except Exception as e:
                logger.warning(f"AndroidSubAgent 加载 skill 失败：{skill_file.name}，{e}")
        return knowledge

    @staticmethod
    def _load_config() -> dict:
        """从 config_service 读取 android_agent_llm 配置，失败时返回空 dict。"""
        try:
            from services.services.config_service import config_service
            return config_service.get_android_agent_llm_config() or {}
        except Exception:
            return {}

    # ------------------------------------------------------------------
    # 工具注册
    # ------------------------------------------------------------------

    def _build_tools(self):
        """从 AndroidControlTool.tools 元数据构建 OpenAI function schema。"""
        type_map = {
            str: "string", int: "integer", float: "number",
            bool: "boolean", list: "array", dict: "object",
        }
        from ..base_tool import ToolDef
        for entry in self.android_tool.tools:
            if isinstance(entry, ToolDef):
                tool_name, tool_desc, method_name, param_desc = (
                    entry.name, entry.description, entry.method_name, entry.params
                )
            else:
                tool_name, tool_desc, method_name, param_desc, _ = entry
            full_name = f"android_control_{tool_name}"
            method = getattr(self.android_tool, method_name, None)
            if not method:
                continue

            sig = inspect.signature(method)
            parameters: Dict[str, Any] = {"type": "object", "properties": {}, "required": []}

            for pname, param in sig.parameters.items():
                if pname == "self":
                    continue
                ptype = type_map.get(param.annotation, "string")
                pinfo = param_desc.get(pname, {})
                if isinstance(pinfo, dict):
                    prop: Dict[str, Any] = {k: v for k, v in pinfo.items() if k != "default"}
                    if "type" not in prop:
                        prop["type"] = ptype
                    if "description" not in prop:
                        prop["description"] = pname
                else:
                    prop = {"type": ptype, "description": str(pinfo) or pname}
                parameters["properties"][pname] = prop
                if param.default == inspect.Parameter.empty:
                    parameters["required"].append(pname)

            self._tools[full_name] = {
                "schema": {
                    "type": "function",
                    "function": {
                        "name": full_name,
                        "description": tool_desc,
                        "parameters": parameters,
                    },
                },
                "func": method,
            }

    def _get_openai_tools(self) -> List[Dict]:
        return [t["schema"] for t in self._tools.values()]

    # ------------------------------------------------------------------
    # 工具执行
    # ------------------------------------------------------------------

    async def _call_tool(self, name: str, arguments_json: str) -> Dict[str, Any]:
        """执行工具。返回 {"content": <json 文本>, "image_b64": Optional[str]}。

        tool 消息的 content 字段必须是字符串，不能塞图片 block；
        所以截图 base64 从 tool result 里拆出来单独返回，
        由调用方作为独立的 user 消息（含 image_url block）追加到对话里。
        """
        try:
            args = json.loads(arguments_json)
            entry = self._tools.get(name)
            if not entry:
                return {"content": json.dumps({"error": f"未知工具: {name}"}, ensure_ascii=False), "image_b64": None}
            func = entry["func"]
            if asyncio.iscoroutinefunction(func):
                result = await func(**args)
            else:
                result = await asyncio.to_thread(func, **args)
            image_b64: Optional[str] = None
            if isinstance(result, dict):
                image_b64 = result.pop("screenshot_base64", None)
            return {"content": json.dumps(result, ensure_ascii=False), "image_b64": image_b64}
        except Exception as e:
            logger.error(f"[AndroidSubAgent] 工具 {name} 执行失败：{e}")
            return {"content": json.dumps({"error": str(e)}, ensure_ascii=False), "image_b64": None}

    # ------------------------------------------------------------------
    # OCR 滑窗：只保留最近 N 次截图的 ocr_results，历史全部替换成占位符
    # ------------------------------------------------------------------

    @staticmethod
    def _trim_ocr_history(messages: List[Dict], keep_latest: int = 3) -> None:
        """就地修改 messages：只保留最近 keep_latest 条 tool 消息里的 ocr_results。

        更早的 tool 消息若含 ocr_results，会被替换为 "[历史OCR已省略]"，
        其他字段（success/error/等元数据）保留，避免 LLM 判断历史操作是否成功时误判。
        """
        seen = 0
        for msg in reversed(messages):
            if msg.get("role") != "tool":
                continue
            content = msg.get("content")
            if not isinstance(content, str):
                continue
            try:
                obj = json.loads(content)
            except Exception:
                continue
            if not isinstance(obj, dict) or "ocr_results" not in obj:
                continue
            seen += 1
            if seen <= keep_latest:
                continue
            obj["ocr_results"] = "[历史OCR已省略]"
            msg["content"] = json.dumps(obj, ensure_ascii=False)

    @staticmethod
    def _trim_image_history(messages: List[Dict], keep_latest: int = 3) -> None:
        """就地修改 messages：只保留最近 keep_latest 条图片注入 user 消息里的截图 block。

        历史图片替换为纯文字占位符，避免 base64 堆积撑爆 context。
        识别方式：content 为 list 且包含 image_url block 的 user 消息。
        """
        seen = 0
        for msg in reversed(messages):
            if msg.get("role") != "user":
                continue
            content = msg.get("content")
            if not isinstance(content, list):
                continue
            if not any(isinstance(b, dict) and b.get("type") == "image_url" for b in content):
                continue
            seen += 1
            if seen <= keep_latest:
                continue
            text_label = next(
                (b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text"),
                "历史截图",
            )
            msg["content"] = f"{text_label} [历史截图已省略]"

    # ------------------------------------------------------------------
    # 主入口
    # ------------------------------------------------------------------

    async def execute(self, task: str, max_iterations: int = 20) -> str:
        """
        执行设备控制任务，返回纯文字结果。

        Args:
            task: 自然语言任务描述
            max_iterations: 最大迭代轮次

        Returns:
            任务执行结果的文字摘要（不含 base64 图片）
        """
        session_id = f"android_sub_{id(self)}"
        messages: List[Dict] = [
            {"role": "system", "content": self._system_prompt},
            {"role": "user", "content": task},
        ]
        tools = self._get_openai_tools()
        call_kwargs = {"extra_body": {"thinking": {"type": "enabled", "budget_tokens": 2000}}}
        logger.info(f"[AndroidSubAgent] 执行任务: {task}")

        for i in range(max_iterations):
            logger.debug(f"[AndroidSubAgent] 第 {i + 1} 轮")
            response = await self.llm_client.chat_with_tools(
                messages=messages, tools=tools, system_prompt=None, **call_kwargs
            )

            usage = response.get("usage", {})
            if usage:
                log_token_usage(
                    f"android_sub_iteration_{i + 1}",
                    self.llm_client.model,
                    usage,
                    session_id=session_id,
                )

            thinking = response.get("thinking", "")
            if thinking:
                logger.debug(f"[AndroidSubAgent] <thinking>\n{thinking}\n</thinking>")

            if "tool_calls" in response:
                messages.append({
                    "role": "assistant",
                    "content": None,
                    "tool_calls": response["tool_calls"],
                })
                for tc in response["tool_calls"]:
                    tool_name = tc["function"]["name"]
                    raw_args = tc["function"]["arguments"]
                    try:
                        args_obj = json.loads(raw_args)
                        # 截图 base64 太长，不打印
                        args_obj.pop("screenshot_base64", None)
                        args_display = json.dumps(args_obj, ensure_ascii=False)
                    except Exception:
                        args_display = raw_args
                    logger.info(f"[AndroidSubAgent] 工具调用: {tool_name}  参数: {args_display}")
                    call_result = await self._call_tool(tool_name, tc["function"]["arguments"])
                    result_content = call_result["content"]
                    image_b64 = call_result["image_b64"]
                    logger.info(f"[AndroidSubAgent] 工具结果: {tool_name}  {result_content}"
                                + (f"  [附截图 {len(image_b64)} chars]" if image_b64 else ""))
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tc["id"],
                        "name": tool_name,
                        "content": result_content,
                    })
                    if image_b64:
                        # 以独立 user 消息投喂图片给多模态模型（tool 消息的 content 不支持 image block）
                        messages.append({
                            "role": "user",
                            "content": [
                                {"type": "text", "text": f"[{tool_name} 截图]"},
                                {
                                    "type": "image_url",
                                    "image_url": {"url": f"data:image/jpeg;base64,{image_b64}"},
                                },
                            ],
                        })
                self._trim_ocr_history(messages, keep_latest=3)
                self._trim_image_history(messages, keep_latest=3)
            else:
                # LLM 输出纯文字 → 任务完成
                final = response.get("content", "") or "任务完成"
                logger.info(f"[AndroidSubAgent] 任务完成：\n{final}")
                return final

        return "任务执行超时（超过最大迭代次数）"
