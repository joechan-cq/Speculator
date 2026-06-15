"""
交易 Agent
基于 BaseAnalystAgent，增加 Android 设备控制能力

用于：
- 股票分析与决策
- 通过 Android 设备控制执行交易操作
"""

from typing import Any, Dict, Optional, List, Callable, Awaitable
from pathlib import Path
import asyncio
import json
from datetime import datetime, timezone, timedelta

from ..base_analyst_agent import BaseAnalystAgent
from ..tools import AndroidControlTool
from ..llm_client import log_token_usage
from .risk_validator import RiskValidator
from .trade_history_tool import TradeHistoryTool
from .decision_tool import SubmitDecisionTool

from src.monitor.logger import agent_logger as logger


CST = timezone(timedelta(hours=8))


def is_trading_hours() -> bool:
    """判断当前时间是否在 A 股交易时段（北京时间 09:25-11:35 / 12:55-15:05，周一至周五）"""
    from datetime import time as dtime
    now = datetime.now(CST)
    if now.weekday() >= 5:
        return False
    t = now.time()
    return (dtime(9, 25) <= t <= dtime(11, 35)) or (dtime(12, 55) <= t <= dtime(15, 5))


def next_trading_open() -> datetime:
    """返回下一个 A 股开盘时间（09:25 CST），跳过已过的今日开盘和周末"""
    now = datetime.now(CST)
    candidate = now.replace(hour=9, minute=25, second=0, microsecond=0)
    if candidate <= now:
        candidate += timedelta(days=1)
    while candidate.weekday() >= 5:  # 跳过周六/周日
        candidate += timedelta(days=1)
    return candidate


def parse_llm_output(content: str) -> Dict[str, Any]:
    """
    解析 LLM 输出的 JSON 格式结果
    
    根据 prompt.md 中定义的 JSON 格式解析
    
    Args:
        content: LLM 输出的文本内容
        
    Returns:
        解析后的字典数据
    """
    result = {
        'action': None,
        'stock_code': None,
        'stock_name': None,
        'price': None,
        'volume': None,
        'reason': None,
        'confidence': None,
        'target_price': None,
        'stop_loss': None,
        'take_profit': None,
        'decision_id': None,
        'order_status': None,
        'continue': None,
        'next_step': None,
        'position_data': None,
        'next_check_time': None,  # WAKEUP 专用
        'market_condition': None,  # WAKEUP 专用
        'action_plan': None,       # WAKEUP 专用
        'raw_content': content
    }
    
    if not content:
        return result
    
    try:
        # 尝试直接解析 JSON
        data = json.loads(content)
        
        # 提取字段
        result['action'] = data.get('action')
        result['stock_code'] = data.get('stock_code')
        result['stock_name'] = data.get('stock_name')
        result['price'] = data.get('price')
        result['volume'] = data.get('volume')
        result['reason'] = data.get('reason')
        result['confidence'] = data.get('confidence')
        result['target_price'] = data.get('target_price')
        result['stop_loss'] = data.get('stop_loss')
        result['take_profit'] = data.get('take_profit')
        result['decision_id'] = data.get('decision_id')
        result['order_status'] = data.get('order_status')
        result['continue'] = data.get('continue')
        result['next_step'] = data.get('next_step')
        result['position_data'] = data.get('position_data')
        result['next_check_time'] = data.get('next_check_time')
        result['market_condition'] = data.get('market_condition')
        result['action_plan'] = data.get('action_plan')
        
        logger.info(f"解析 LLM 输出：action={result['action']}, stock={result['stock_code']} {result['stock_name']}")
        
    except json.JSONDecodeError:
        import re
        json_match = re.search(r'```json\s*(.+?)\s*```', content, re.DOTALL)
        if json_match:
            try:
                data = json.loads(json_match.group(1))
                result['action'] = data.get('action')
                result['stock_code'] = data.get('stock_code')
                result['stock_name'] = data.get('stock_name')
                result['price'] = data.get('price')
                result['volume'] = data.get('volume')
                result['reason'] = data.get('reason')
                result['confidence'] = data.get('confidence')
                result['target_price'] = data.get('target_price')
                result['stop_loss'] = data.get('stop_loss')
                result['take_profit'] = data.get('take_profit')
                result['decision_id'] = data.get('decision_id')
                result['order_status'] = data.get('order_status')
                result['continue'] = data.get('continue')
                result['next_step'] = data.get('next_step')
                result['position_data'] = data.get('position_data')
                result['next_check_time'] = data.get('next_check_time')
                result['market_condition'] = data.get('market_condition')
                result['action_plan'] = data.get('action_plan')
                logger.info(f"从代码块解析 JSON 成功：action={result['action']}")
            except Exception as e2:
                logger.error(f"从代码块解析 JSON 失败：{e2}")
        else:
            logger.warning(f"无法从内容中提取 JSON：{content[:200]}")
    
    return result


def load_system_prompt() -> str:
    """
    加载系统提示词
    
    Returns:
        系统提示词内容
    """
    prompt_path = Path(__file__).parent / "prompt.md"
    try:
        with open(prompt_path, 'r', encoding='utf-8') as f:
            content = f.read()
        logger.info(f"已加载系统提示词：{prompt_path}")
        return content
    except Exception as e:
        logger.warning(f"加载系统提示词失败：{e}，使用默认提示词")
        return """
你是一个专业的交易 Agent，具备以下能力：

1. **股票分析能力**
   - 获取和分析股票行情数据
   - 分析财务指标和估值
   - 分析行业趋势和竞争格局
   - 获取新闻和情绪分析
   - K 线预测和技术分析

2. **Android 设备控制能力**
   - 截取屏幕进行分析
   - 点击、滑动、输入文本
   - 发送系统按键
   - 控制交易 APP 执行交易操作

3. **交易决策能力**
   - 综合分析市场数据、财务数据、行业趋势
   - 生成买卖建议
   - 评估风险并给出置信度
   - 通过 Android 设备控制执行交易

**工作流程**：
1. 收集数据：使用各种工具获取股票相关数据
2. 分析数据：综合分析各项指标
3. 做出决策：生成买卖建议和置信度
4. 执行交易：通过 Android 设备控制执行交易操作
5. 验证结果：截图验证交易是否成功

**注意事项**：
- 交易操作前必须充分分析风险
- 关键操作需要用户确认
- 严格遵守止损和仓位控制规则
- 所有操作都要记录日志
"""


class TradingAgent(BaseAnalystAgent):
    """
    交易 Agent

    在 BaseAnalystAgent 的基础上增加了：
    - AndroidControlTool：用于控制 Android 设备执行交易操作
    - TradeHistoryTool：用于保存和查询交易记录
    - 单次对话完整流程（保持对话记忆）

    适用于：
    - 股票分析和决策
    - 自动化交易执行
    """

    name = "trading_agent"
    description = "交易 Agent，具备股票分析能力和 Android 设备控制能力，可以执行自动化交易"
    
    system_prompt = load_system_prompt()
    
    def __init__(
        self,
        llm_client: Optional[Any] = None,
        max_iterations: int = 50,  # 交易决策可能需要更多迭代
        enable_cache: bool = True,
        enable_mcp: Optional[bool] = None,
        mcp_servers: Optional[List[str]] = None,
        custom_tools: Optional[List[Any]] = None,
        enable_risk_control: bool = True,
    ):
        """
        初始化交易 Agent
        
        Args:
            llm_client: LLM 客户端
            max_iterations: 最大迭代次数
            enable_cache: 是否启用缓存
            enable_mcp: 是否启用 MCP 工具
            mcp_servers: MCP Server 配置列表
            custom_tools: 自定义工具列表
            enable_risk_control: 是否启用风控
        """
        # 合并自定义工具
        merged_tools = list(custom_tools) if custom_tools else []
        
        # 添加 AndroidControlTool
        try:
            android_tool = AndroidControlTool()
            merged_tools.append(android_tool)
            logger.info("✅ 已添加 AndroidControlTool 到 custom_tools")
        except Exception as e:
            logger.warning(f"添加 AndroidControlTool 失败：{e}")
        
        # 添加 TradeHistoryTool
        try:
            trade_history_tool = TradeHistoryTool()
            merged_tools.append(trade_history_tool)
            self.trade_history_tool = trade_history_tool
            logger.info("✅ 已添加 TradeHistoryTool 到 custom_tools")
        except Exception as e:
            logger.warning(f"添加 TradeHistoryTool 失败：{e}")
        
        super().__init__(
            llm_client=llm_client,
            max_iterations=max_iterations,
            enable_cache=enable_cache,
            enable_mcp=enable_mcp,
            mcp_servers=mcp_servers,
            custom_tools=merged_tools,
        )
        
        # 初始化风控校验器
        self.enable_risk_control = enable_risk_control
        self.risk_validator = None
        if enable_risk_control:
            try:
                from .database import TradingDBManager
                db_manager = TradingDBManager()
                self.risk_validator = RiskValidator(db_manager)
                logger.info("✅ 已初始化风控校验器")
            except Exception as e:
                logger.warning(f"初始化风控校验器失败：{e}")
        
        # 本次 session 内风控通过的交易次数（防止 LLM 漏写库时频率失控）
        self._session_trade_count = 0

        # 加载 skills 知识库（会在 _build_system_message 中注入）
        self.skills_knowledge = self._load_skills()
        
        # 初始化唤醒写入器（只写 DB，执行由 WakeupService 负责）
        self.wakeup_scheduler = None
        try:
            from .scheduler import WakeupScheduler
            self.wakeup_scheduler = WakeupScheduler()
            logger.info("✅ 已初始化 WakeupScheduler")
        except Exception as e:
            logger.warning(f"初始化 WakeupScheduler 失败：{e}")
        
        # 初始化决策工具（schema 注册 + 处理逻辑封装）
        self._decision_tool = SubmitDecisionTool(
            wakeup_scheduler=self.wakeup_scheduler,
            validate_risk_fn=self._validate_risk,
        )
        self.register_tool(
            name=SubmitDecisionTool.TOOL_NAME,
            description=SubmitDecisionTool.TOOL_DESCRIPTION,
            parameters=SubmitDecisionTool.SCHEMA,
            func=lambda **kwargs: kwargs,  # 占位；实际处理在主循环中拦截
        )
        logger.info("✅ 已注册 submit_decision 工具")

        logger.info(f"{self.name} 初始化完成")

    async def analyze_and_trade(
        self,
        symbol: str,
        **kwargs
    ):
        """
        分析股票并执行交易（流式）- 单次对话完整流程
        
        代码职责：
        1. 提供历史决策上下文
        2. 接收 LLM 决策并执行风控校验
        3. 将风控结果反馈给 LLM
        4. 处理 LLM 的数据库操作请求（通过 TradeHistoryTool）
        
        LLM 职责（定义在 prompt.md）：
        1. 分析数据并做出决策
        2. 通过 AndroidControlTool 执行交易
        3. 通过 TradeHistoryTool 保存结果到数据库
        
        Args:
            symbol: 股票代码
            action: 可选，指定操作（BUY/SELL）
            **kwargs: 其他参数
            
        Yields:
            分析过程中的事件（SSE 格式）
        """
        from .database import HistoryQuery

        try:
            if not is_trading_hours():
                yield {
                    "type": "warning",
                    "message": f"当前时间 {datetime.now().strftime('%H:%M')} 非 A 股交易时段（09:30-11:30 / 13:00-15:00），实际下单将被 APP 拒绝"
                }

            # 读取历史决策，供 LLM 参考
            yield {
                "type": "thinking",
                "message": "正在读取历史决策记录..."
            }
            
            wakeup_context = kwargs.get('wakeup_context')
            history_query = HistoryQuery()
            history_data = history_query.load_history_for_llm(recent_limit=10)
            logger.info(
                f"已加载历史记录：{len(history_data.get('recent_decisions', []))} 条决策，"
                f"{len(history_data.get('pending_orders', []))} 个待确认订单"
            )

            # 构建初始 prompt
            initial_prompt = self._build_initial_prompt(symbol, history_data, wakeup_context)
            
            yield {
                "type": "start",
                "message": f"开始分析股票 {symbol} 并准备交易（单次对话模式）"
            }
            
            # 执行交易循环（保持对话记忆）
            async for event in self._execute_trading_loop(
                initial_prompt, symbol,
                max_iterations=20,
                tool_call_budget=kwargs.get('tool_call_budget', 15),
            ):
                yield event
            
        except Exception as e:
            logger.error(f"交易执行失败：{e}")
            yield {
                "type": "end",
                "success": False,
                "message": f"交易执行失败：{str(e)}"
            }
    
    def _build_initial_prompt(
        self,
        symbol: str,
        history_data: Dict[str, Any],
        wakeup_context: Optional[Dict[str, Any]] = None,
    ) -> str:
        """
        构建初始 prompt

        Args:
            symbol: 股票代码
            history_data: 历史数据（从 HistoryQuery.load_history_for_llm 获取）
            wakeup_context: 本次唤醒的上下文（来自 WakeupTask，仅 WAKEUP 触发时有值）
        """
        prompt_parts = []

        # WAKEUP 上下文（有则置顶，让 LLM 第一眼就知道本次唤醒的背景）
        if wakeup_context:
            wake_lines = ["【本次唤醒背景】"]
            if wakeup_context.get('wake_reason'):
                wake_lines.append(f"- 唤醒原因：{wakeup_context['wake_reason']}")
            if wakeup_context.get('market_condition'):
                wake_lines.append(f"- 上次市场状况：{wakeup_context['market_condition']}")
            if wakeup_context.get('action_plan'):
                wake_lines.append(f"- 上次制定的行动计划：{wakeup_context['action_plan']}")
            prompt_parts.append("\n".join(wake_lines))

        # 待确认订单（紧跟唤醒背景，优先级最高）
        pending_orders = history_data.get('pending_orders', [])
        if pending_orders:
            orders_str = "\n".join([
                f"- {o['decision_id']} | {o['action']} {o['stock_code']} "
                f"委托{o.get('order_volume', '?')}股@{o.get('order_price', '市价')} "
                f"| 状态：{o['order_status']} | 已成{o.get('executed_volume', 0)}股"
                for o in pending_orders
            ])
            prompt_parts.append(f"⚠️ 待确认订单（启动后必须先截图核实）：\n{orders_str}")

        # 最近决策记录
        recent_decisions = history_data.get('recent_decisions', [])
        if recent_decisions:
            lines = []
            for d in recent_decisions:
                header = (
                    f"- [{d.get('timestamp', '')[:16]}] {d['action']} {d['stock_code']}"
                    f"{(' ' + str(d.get('volume', '')) + '股') if d.get('volume') else ''}"
                    f"{'@' + str(d.get('executed_price', '')) if d.get('executed_price') else ''}"
                    f" | {d['execution_status']}"
                )
                lines.append(header)
                if d.get('reason'):
                    lines.append(f"  原因：{d['reason']}")
            prompt_parts.append(f"历史决策（最近 {len(recent_decisions)} 条）：\n" + "\n".join(lines))

        # 今日统计
        today_summary = history_data.get('today_summary', {})
        if today_summary:
            summary_str = (
                f"今日统计：\n"
                f"- 买入：{today_summary.get('buy_count', 0)}，卖出：{today_summary.get('sell_count', 0)}"
            )
            prompt_parts.append(summary_str)

        # 盈亏趋势（最近几次全局快照）
        pnl_trend = history_data.get('pnl_trend', [])
        if pnl_trend:
            pnl_lines = []
            for s in pnl_trend:
                ts = s.get('timestamp', '')[:16]
                pnl_pct = s.get('total_pnl_pct')
                pnl_amt = s.get('total_pnl_amount')
                pct_str = f"{pnl_pct:+.2%}" if pnl_pct is not None else "N/A"
                amt_str = f"{pnl_amt:+.0f}" if pnl_amt is not None else ""
                pnl_lines.append(f"- [{ts}] 总浮盈：{pct_str}（{amt_str}元）")
            prompt_parts.append("盈亏趋势（最近快照）：\n" + "\n".join(pnl_lines))

        # 关键事件
        key_events = history_data.get('key_events', [])
        if key_events:
            events_str = "\n".join([
                f"- {e['event_type']}: {e['description']}"
                for e in key_events
            ])
            prompt_parts.append(f"关键事件：\n{events_str}")
        
        # 注入当前时间和下次开盘信息，供 LLM 判断是否需要立即 WAKEUP
        now_cst = datetime.now(CST)
        next_open = next_trading_open()
        minutes_to_open = int((next_open - now_cst).total_seconds() / 60)
        time_ctx = (
            f"当前时间：{now_cst.strftime('%Y-%m-%d %H:%M')} CST\n"
            f"下次开盘：{next_open.strftime('%Y-%m-%d %H:%M')} CST（距现在约 {minutes_to_open} 分钟）"
        )
        prompt_parts.insert(0, time_ctx)

        # 构建完整 prompt
        context_parts = "\n\n".join(prompt_parts)

        initial_prompt = f"""分析股票 {symbol} 并执行交易。

{context_parts}

请开始你的工作。"""
        
        logger.info(f"已构建初始 prompt，包含 {len(prompt_parts)} 个上下文部分")
        
        return initial_prompt
    
    async def _execute_trading_loop(
        self,
        initial_prompt: str,
        symbol: str,
        max_iterations: int = 50,
        tool_call_budget: int = 15,
    ):
        """
        自定义执行循环 - 保持对话记忆

        Args:
            initial_prompt: 初始 prompt
            symbol: 股票代码
            max_iterations: 最大迭代次数
            tool_call_budget: 最大工具调用次数（防止无限数据收集）

        Yields:
            分析过程中的事件（SSE 格式）
        """
        from ..react_agent import AgentMessage

        # 初始化对话（只初始化一次）
        system_message = self._build_system_message()  # 含 Skill.md A 股知识库
        tools_info = self._build_tools_info()
        if tools_info:
            system_message = f"{system_message}\n\n{tools_info}"

        self._messages = [
            AgentMessage(role="system", content=system_message),
            AgentMessage(role="user", content=initial_prompt)
        ]

        session_id = datetime.now().strftime("%Y%m%d%H%M%S%f")
        logger.info(f"已初始化对话，消息数：{len(self._messages)}，session_id：{session_id}")

        iteration = 0
        tool_calls_history = []
        errors = []
        consecutive_tool_errors = 0
        total_tool_calls = 0         # 本次 session 累计工具调用次数
        budget_warning_sent = False  # 80% 预算警告只发一次
        _prev_prompt = 0
        _cumul_prompt = 0
        _cumul_completion = 0

        while iteration < max_iterations:
            iteration += 1
            logger.info(f"\n{'='*50}")
            logger.info(f"第 {iteration} 轮对话开始")
            logger.info(f"{'='*50}")
            
            yield {
                "type": "iteration",
                "iteration": iteration,
                "message": f"第 {iteration} 轮决策"
            }

            # 发送给 LLM 前，将历史截图的 base64 图片数据移除，只保留最新一张
            self._strip_old_screenshot_images()

            # 流式 LLM 推理，收集思考内容
            thinking_content = ""
            response = None
            async for llm_event in self._call_llm_stream():
                if llm_event["type"] == "content_delta":
                    thinking_content += llm_event["delta"]
                elif llm_event["type"] == "llm_done":
                    response = llm_event["message"]
                    self._last_usage = llm_event.get("usage", {})

            _u = self._last_usage or {}
            if _u:
                _p = _u.get("prompt_tokens", 0)
                _c = _u.get("completion_tokens", 0)
                _delta_prompt = _p - _prev_prompt
                _prev_prompt = _p
                _cumul_prompt += _delta_prompt
                _cumul_completion += _c
                log_token_usage(
                    f"trading_iteration_{iteration}", self.llm_client.model, _u,
                    session_id=session_id,
                    delta_prompt=_delta_prompt,
                    cumul_total=_cumul_prompt + _cumul_completion,
                )

            if thinking_content.strip():
                logger.info(f"LLM 思考内容（第 {iteration} 轮）：\n{thinking_content[:500]}")
                yield {"type": "thinking", "message": thinking_content}

            if response is None:
                yield {"type": "error", "message": "LLM 未返回响应"}
                break

            # 处理响应
            if response.tool_calls:
                # submit_decision 优先拦截（决策专用，不占配额，即使预算耗尽也允许）
                decision_call = next(
                    (tc for tc in response.tool_calls
                     if tc["function"]["name"] == "submit_decision"),
                    None
                )
                if decision_call is not None:
                    self._messages.append(response)
                    session_ended = False
                    async for event in self._decision_tool.process(
                        decision_call, self._messages, symbol, iteration, tool_calls_history
                    ):
                        yield event
                        if event.get("type") == "end":
                            session_ended = True
                    if session_ended:
                        break
                    continue

                # 预算耗尽：丢弃含 tool_calls 的 assistant 消息（不加入历史，避免无对应 tool result）
                # 直接在上一条 user/tool 消息后注入警告，LLM 下轮必须调用 submit_decision
                if total_tool_calls >= tool_call_budget:
                    logger.warning(f"工具调用预算已耗尽（{total_tool_calls}/{tool_call_budget}），拦截工具调用")
                    budget_msg = (
                        f"⚠️ 系统提醒：本次会话工具调用次数已达上限（{tool_call_budget} 次）。"
                        f"你必须立即调用 submit_decision 输出决策（WAKEUP），不得再调用其他工具。"
                    )
                    self._messages.append(AgentMessage(role="user", content=budget_msg))
                    yield {"type": "warning", "message": budget_msg}
                    continue

                # 将 assistant 消息（含 tool_calls）追加到历史，保持对话格式完整
                self._messages.append(response)

                # 正常执行工具（行情、Android 控制、TradeHistoryTool）
                async for event in self._execute_tools(response.tool_calls):
                    yield event
                    if event.get('type') == 'error':
                        errors.append(event.get('message', ''))
                        consecutive_tool_errors += 1
                    elif event.get('type') == 'tool_call' and event.get('success'):
                        consecutive_tool_errors = 0
                        total_tool_calls += 1
                        tool_calls_history.append({
                            "tool": event['tool'],
                            "arguments": event['arguments']
                        })

                if consecutive_tool_errors >= 3:
                    logger.warning("连续 3 次工具调用失败，强制终止")
                    yield {
                        "type": "end",
                        "success": False,
                        "message": "连续 3 次工具调用失败，终止",
                        "metadata": {
                            "iterations": iteration,
                            "tools_used": len(tool_calls_history),
                            "errors": errors
                        }
                    }
                    break

                # 80% 预算警告：在 tool results 全部加入历史之后注入，不破坏消息格式
                if not budget_warning_sent and total_tool_calls >= int(tool_call_budget * 0.8):
                    budget_warning_sent = True
                    warn_msg = (
                        f"⚠️ 系统提醒：已使用 {total_tool_calls}/{tool_call_budget} 次工具调用。"
                        f"请根据已有信息尽快调用 submit_decision 提交决策，避免超出预算。"
                    )
                    self._messages.append(AgentMessage(role="user", content=warn_msg))
                    yield {"type": "warning", "message": warn_msg}

                continue

            if response.content:
                parsed = parse_llm_output(response.content)

                # 先将 assistant 消息加入历史，维持 user/assistant 交替格式
                self._messages.append(response)

                # LLM 输出纯文本推理（无 JSON 决策）
                if parsed['action'] is None:
                    consecutive_text_count = getattr(self, '_consecutive_text_count', 0) + 1
                    self._consecutive_text_count = consecutive_text_count
                    if consecutive_text_count >= 3:
                        self._consecutive_text_count = 0
                        feedback = "系统提醒：请调用 submit_decision 工具提交决策（WAKEUP / BUY / SELL / CANCEL），不要继续输出分析文本。"
                        self._messages.append(AgentMessage(role="user", content=feedback))
                        yield {"type": "warning", "message": feedback}
                    continue
                else:
                    self._consecutive_text_count = 0

                if parsed['action'] in ['BUY', 'SELL']:
                    risk_feedback = self._validate_risk(parsed, symbol, position_data=parsed.get('position_data'))
                    risk_passed = '风控结果：通过' in risk_feedback
                    self._messages.append(AgentMessage(role="user", content=risk_feedback))
                    yield {"type": "info" if risk_passed else "warning", "message": risk_feedback}
                    continue

                elif parsed['action'] == 'CANCEL':
                    feedback = "系统反馈：CANCEL 决策已允许，请执行撤单操作并通过 TradeHistoryTool 更新订单状态"
                    self._messages.append(AgentMessage(role="user", content=feedback))
                    yield {"type": "info", "message": "CANCEL 决策已允许"}
                    continue

                elif parsed['action'] == 'WAKEUP':
                    # 处理唤醒调度
                    next_check_time_str = parsed.get('next_check_time')
                    reason = parsed.get('reason', '')
                    market_condition = parsed.get('market_condition', '')
                    action_plan = parsed.get('action_plan', '')
                    
                    if not next_check_time_str:
                        feedback = "系统反馈：WAKEUP 动作缺少 next_check_time 参数，请重新输出"
                        self._messages.append(
                            AgentMessage(role="user", content=feedback)
                        )
                        
                        yield {
                            "type": "warning",
                            "message": feedback
                        }
                        continue
                    
                    # 解析时间字符串
                    try:
                        if next_check_time_str.endswith('Z'):
                            next_check_time = datetime.fromisoformat(next_check_time_str.replace('Z', '+00:00'))
                        else:
                            next_check_time = datetime.fromisoformat(next_check_time_str)
                        # 统一转为 CST 带时区
                        if next_check_time.tzinfo is None:
                            next_check_time = next_check_time.replace(tzinfo=CST)
                        else:
                            next_check_time = next_check_time.astimezone(CST)
                    except ValueError:
                        feedback = f"系统反馈：next_check_time 格式错误：{next_check_time_str}，请使用 ISO 格式，例如：2026-05-25T14:30:00+08:00"
                        self._messages.append(AgentMessage(role="user", content=feedback))
                        yield {"type": "warning", "message": feedback}
                        continue

                    # 校验时间范围：最短 5 分钟，最晚不超过下一个开盘时间
                    now_cst = datetime.now(CST)
                    min_time = now_cst + timedelta(minutes=5)
                    max_time = next_trading_open()

                    if next_check_time < min_time:
                        feedback = (
                            f"系统反馈：WAKEUP 时间过早（{next_check_time_str}），"
                            f"最早允许 {min_time.strftime('%Y-%m-%dT%H:%M:%S+08:00')}（5 分钟后）。请重新指定。"
                        )
                        self._messages.append(AgentMessage(role="user", content=feedback))
                        yield {"type": "warning", "message": feedback}
                        continue

                    if next_check_time > max_time:
                        max_time_str = max_time.strftime('%Y-%m-%dT%H:%M:%S+08:00')
                        feedback = (
                            f"系统反馈：WAKEUP 时间（{next_check_time_str}）超过下次开盘时间（{max_time_str}），"
                            f"醒来时市场已开盘，意义不大。请将时间调整至开盘前（建议 09:10-09:20）。"
                        )
                        self._messages.append(AgentMessage(role="user", content=feedback))
                        yield {"type": "warning", "message": feedback}
                        continue

                    # 检查唤醒调度器是否可用
                    if self.wakeup_scheduler:
                        try:
                            # 调度唤醒任务
                            task_id = self.wakeup_scheduler.schedule_wakeup(
                                symbol=symbol,
                                scheduled_time=next_check_time,
                                wake_reason=reason,
                                market_condition=market_condition,
                                action_plan=action_plan,
                            )
                            
                            feedback = f"系统反馈：WAKEUP 已调度（任务ID: {task_id}，下次检查: {next_check_time_str}）。会话即将关闭，请勿再输出任何内容。"
                        except Exception as e:
                            feedback = f"系统反馈：唤醒调度失败 - {str(e)}，请重试"
                            self._messages.append(
                                AgentMessage(role="user", content=feedback)
                            )
                            
                            yield {
                                "type": "warning",
                                "message": feedback
                            }
                            continue
                    else:
                        feedback = "系统反馈：唤醒调度器不可用，WAKEUP 未入库，但会话仍将关闭。"
                    
                    self._messages.append(
                        AgentMessage(role="user", content=feedback)
                    )
                    
                    yield {
                        "type": "info",
                        "message": f"WAKEUP 调度已记录: {next_check_time_str}"
                    }
                    
                    # 退出循环，结束当前会话
                    logger.info(f"✅ LLM 设置了下次唤醒时间 {next_check_time_str}，退出循环")
                    yield {
                        "type": "end",
                        "success": True,
                        "message": "WAKEUP 调度完成",
                        "metadata": {
                            "iterations": iteration,
                            "final_action": "WAKEUP",
                            "next_check_time": next_check_time_str,
                            "tools_used": len(tool_calls_history)
                        }
                    }
                    break
                
                else:
                    # 未知 action，反馈给 LLM
                    feedback = f"系统反馈：未知 action 类型 {parsed['action']}，请重新输出"
                    self._messages.append(
                        AgentMessage(role="user", content=feedback)
                    )
                    
                    yield {
                        "type": "warning",
                        "message": feedback
                    }
                    continue
        else:
            # 超过最大迭代次数（while 条件耗尽，break 不会触发此块）
            logger.warning(f"超过最大迭代次数 {max_iterations}")
            yield {
                "type": "end",
                "success": False,
                "message": f"超过最大迭代次数：{max_iterations}",
                "metadata": {
                    "iterations": iteration,
                    "tools_used": len(tool_calls_history),
                    "errors": errors
                }
            }
    
    async def _call_llm_stream(self, tools=None):
        """覆盖基类，强制 tool_choice='required'，避免 LLM 输出纯文字导致空转轮次"""
        from ..react_agent import AgentMessage
        messages = [msg.to_dict() for msg in self._messages]
        if tools is None:
            tools = self.get_available_tools()
        async for event in self.llm_client.chat_with_tools_stream(
            messages=messages, tools=tools, tool_choice="required"
        ):
            if event["type"] == "content_delta":
                yield event
            elif event["type"] == "result":
                usage = event.get("usage", {})
                self._last_usage = usage
                tool_calls = event.get("tool_calls")
                content = event.get("content", "")
                if tool_calls:
                    message = AgentMessage(role="assistant", tool_calls=tool_calls)
                else:
                    message = AgentMessage(role="assistant", content=content)
                yield {"type": "llm_done", "message": message, "usage": usage}

    def _strip_old_screenshot_images(self):
        """将历史截图消息中的 base64 图片数据移除，只保留最新截图的完整数据，节省 token"""
        screenshot_indices = [
            i for i, msg in enumerate(self._messages)
            if msg.role == "tool" and msg.name == "android_control_screenshot"
        ]
        for i in screenshot_indices[:-1]:
            msg = self._messages[i]
            try:
                content = json.loads(msg.content or "{}")
                if "screenshot_base64" in content:
                    content.pop("screenshot_base64")
                    msg.content = json.dumps(content, ensure_ascii=False)
            except Exception:
                pass

    async def _execute_tools(self, tool_calls):
        """
        执行工具调用

        Args:
            tool_calls: 工具调用列表
        
        Yields:
            事件（SSE 格式）
        """
        from ..react_agent import AgentMessage
        
        for tool_call in tool_calls:
            tool_name = tool_call["function"]["name"]
            arguments = json.loads(tool_call["function"]["arguments"])
            
            logger.info(f"调用工具：{tool_name}, 参数：{arguments}")
            
            try:
                if tool_name not in self._tools:
                    raise ValueError(f"未知工具：{tool_name}")
                
                tool = self._tools[tool_name]
                if asyncio.iscoroutinefunction(tool.func):
                    result = await tool.func(**arguments)
                else:
                    result = await asyncio.to_thread(tool.func, **arguments)

                # 将工具结果添加回消息
                self._messages.append(
                    AgentMessage(
                        role="tool",
                        content=json.dumps(result, ensure_ascii=False),
                        tool_call_id=tool_call["id"],
                        name=tool_name
                    )
                )
                
                logger.info(f"工具 {tool_name} 执行成功")
                
                yield {
                    "type": "tool_call",
                    "tool": tool_name,
                    "arguments": arguments,
                    "success": True
                }
                
            except Exception as e:
                error_msg = f"工具 {tool_name} 执行失败：{str(e)}"
                logger.error(error_msg)
                
                # 将错误返回给 LLM
                self._messages.append(
                    AgentMessage(
                        role="tool",
                        content=json.dumps({"error": error_msg}, ensure_ascii=False),
                        tool_call_id=tool_call["id"],
                        name=tool_name
                    )
                )
                
                yield {
                    "type": "error",
                    "tool": tool_name,
                    "message": error_msg
                }
    
    def _validate_risk(self, parsed: Dict[str, Any], symbol: str, position_data: Optional[Dict[str, Any]] = None) -> str:
        """
        执行风控校验并生成反馈
        
        Args:
            parsed: 解析后的决策数据
            symbol: 股票代码
            position_data: 持仓数据（由 LLM 通过截图获取并解析）
        
        Returns:
            风控反馈字符串
        """
        now = datetime.now()
        decision_id = f"{symbol}_{now.strftime('%Y%m%d%H%M%S')}{now.microsecond // 1000:03d}"
        
        if self.risk_validator is None:
            return (
                f"系统反馈：\n"
                f"- 决策类型：{parsed['action']}\n"
                f"- 风控结果：拒绝\n"
                f"- 拒绝原因：风控校验器未初始化"
            )
        
        # 从 session 计数 + 数据库取较大值，防止 LLM 漏写库时频率失控
        today_trades = self._session_trade_count
        if self.trade_history_tool and self.trade_history_tool.history_query:
            try:
                today_summary = self.trade_history_tool.history_query.get_today_summary()
                db_count = today_summary.get('buy_count', 0) + today_summary.get('sell_count', 0)
                today_trades = max(today_trades, db_count)
            except Exception as e:
                logger.warning(f"查询今日交易次数失败：{e}")
        
        validation_result = self.risk_validator.validate(
            action=parsed['action'],
            stock_code=parsed.get('stock_code', symbol.split('.')[0]),
            position_data=position_data,
            today_trades=today_trades,
            decision_id=decision_id
        )
        
        if validation_result['passed']:
            self._session_trade_count += 1
            # 风控通过后立即持久化决策，确保 reason 不丢失
            self._auto_save_decision(parsed, decision_id)
            feedback = (
                f"系统反馈：\n"
                f"- 决策类型：{parsed['action']}\n"
                f"- 风控结果：通过\n"
                f"- decision_id：{decision_id}\n"
                f"- 决策已自动记录，请通过 AndroidControlTool 执行交易，"
                f"然后调用 TradeHistoryTool.update_order 更新订单状态（成交价/成交量）"
            )
        else:
            feedback = (
                f"系统反馈：\n"
                f"- 决策类型：{parsed['action']}\n"
                f"- 风控结果：拒绝\n"
                f"- 拒绝原因：{validation_result.get('reject_reason', '未知')}\n"
                f"- 建议：调整策略后重新决策"
            )
        
        logger.info(f"风控校验结果：{'通过' if validation_result['passed'] else '拒绝'}")

        return feedback

    def _auto_save_decision(self, parsed: Dict[str, Any], decision_id: str) -> None:
        """风控通过后自动持久化决策记录，确保 reason 不依赖 LLM 二次传入"""
        if not self.trade_history_tool or not self.trade_history_tool.db_manager:
            return
        try:
            now = datetime.now()
            db = self.trade_history_tool.db_manager
            db.insert_decision({
                'decision_id': decision_id,
                'timestamp': now.isoformat(),
                'stock_code': parsed.get('stock_code', ''),
                'stock_name': parsed.get('stock_name', ''),
                'action': parsed['action'],
                'reason': parsed.get('reason') or '',
                'target_price': parsed.get('target_price'),
                'volume': parsed.get('volume'),
                'stop_loss': parsed.get('stop_loss'),
                'take_profit': parsed.get('take_profit'),
                'execution_status': 'pending',
            })
            db.insert_order_status({
                'order_id': decision_id,
                'decision_id': decision_id,
                'timestamp': now.isoformat(),
                'stock_code': parsed.get('stock_code', ''),
                'stock_name': parsed.get('stock_name', ''),
                'action': parsed['action'],
                'order_volume': parsed.get('volume') or 0,
                'order_price': parsed.get('target_price'),
                'order_status': 'pending',
            })
        except Exception as e:
            logger.warning(f"自动保存决策失败（不影响交易执行）：{e}")

    def _load_skills(self) -> str:
        """加载 trading_agent/skills/ 下所有 .md 文件。"""
        skills_path = Path(__file__).parent / "skills"
        knowledge = ""

        if skills_path.exists():
            for skill_file in sorted(skills_path.glob("*.md")):
                try:
                    with open(skill_file, 'r', encoding='utf-8') as f:
                        knowledge += f"\n# {skill_file.name}\n{f.read()}\n"
                    logger.info(f"已加载 skill：{skill_file.name}")
                except Exception as e:
                    logger.warning(f"加载 skill 失败：{skill_file.name}，{e}")

        return knowledge

    def _build_system_message(self) -> str:
        """在父类 system message 基础上追加 trading_agent/skills/ 知识库。"""
        msg = super()._build_system_message()
        if self.skills_knowledge:
            msg = f"{msg}\n\n{self.skills_knowledge}"
        return msg


def create_trading_agent(
    llm_client: Optional[Any] = None,
    max_iterations: int = 50,
    enable_cache: bool = True,
    enable_mcp: Optional[bool] = None,
    mcp_servers: Optional[List[str]] = None,
    custom_tools: Optional[List[Any]] = None,
    enable_risk_control: bool = True,
) -> TradingAgent:
    """
    创建交易 Agent 实例
    
    Args:
        llm_client: LLM 客户端
        max_iterations: 最大迭代次数
        enable_cache: 是否启用缓存
        enable_mcp: 是否启用 MCP 工具
        mcp_servers: MCP Server 配置列表
        custom_tools: 自定义工具列表
        enable_risk_control: 是否启用风控
    
    Returns:
        TradingAgent 实例
    """
    return TradingAgent(
        llm_client=llm_client,
        max_iterations=max_iterations,
        enable_cache=enable_cache,
        enable_mcp=enable_mcp,
        mcp_servers=mcp_servers,
        custom_tools=custom_tools,
        enable_risk_control=enable_risk_control,
    )
