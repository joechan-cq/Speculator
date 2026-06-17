"""
Android Agent Tool
将 AndroidSubAgent 封装为主 Agent 可调用的工具

主 Agent 通过 android_agent_execute(task="...") 下达自然语言指令，
子 Agent (Flash 模型) 自主完成截图/点击/输入等操作，返回纯文字结果。
"""

from typing import Any, Dict, Optional

from ..base_tool import BaseTool
from ..llm_client import LLMClient
from .android_sub_agent import AndroidSubAgent
from src.monitor.logger import agent_logger as logger


class AndroidAgentTool(BaseTool):
    """
    Android 设备控制子 Agent 工具

    主 Agent 描述"要做什么"，子 Agent 决定"怎么做"。
    截图 base64 仅在子 Agent (Flash) 内部流转，不进入主 Agent (Pro) 的 context。
    """

    name = "android_agent"
    description = "将 Android 设备控制任务委托给 Flash 模型子 Agent 执行，返回纯文字结果摘要"

    tools = [
        (
            "execute",
            (
                "执行 Android 设备控制任务。子 Agent 自主完成截图识别、导航、点击、输入等操作序列，"
                "返回执行结果文字摘要。示例任务：'截图持仓页，返回持仓列表和可用资金' / "
                "'市价买入 000063 2600 股，截图确认成交'"
            ),
            "execute",
            {
                "task": {
                    "type": "string",
                    "description": "自然语言任务描述",
                },
            },
            {"result": "执行结果文字摘要"},
        ),
    ]

    def __init__(self, parent_llm: LLMClient, flash_model: Optional[str] = None):
        """
        Args:
            parent_llm: 主 Agent 的 LLM 客户端（复用 base_url/api_key）
            flash_model: Flash 模型名称（可选，未传则读环境变量 ANDROID_AGENT_MODEL）
        """
        self._sub_agent = AndroidSubAgent(parent_llm=parent_llm, flash_model=flash_model)
        super().__init__()

    def _initialize(self):
        logger.debug("AndroidAgentTool 初始化完成")

    async def execute(self, task: str) -> Dict[str, Any]:
        """
        将任务委托给 AndroidSubAgent 执行。

        Args:
            task: 自然语言任务描述

        Returns:
            {"result": "执行结果文字摘要"}
        """
        logger.debug(f"[AndroidAgentTool] 任务：{task[:80]}")
        result = await self._sub_agent.execute(task)
        logger.debug(f"[AndroidAgentTool] 完成：{result[:100]}")
        return {"result": result}
