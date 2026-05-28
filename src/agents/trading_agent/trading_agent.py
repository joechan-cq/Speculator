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
import logging
import json
from datetime import datetime

from ..base_analyst_agent import BaseAnalystAgent
from ..tools import AndroidControlTool
from .risk_validator import RiskValidator
from .trade_history_tool import TradeHistoryTool

logger = logging.getLogger(__name__)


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
        
    except json.JSONDecodeError as e:
        logger.warning(f"JSON 解析失败：{e}，尝试从文本中提取")
        # 如果直接解析失败，尝试从文本中提取 JSON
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
            logger.error(f"无法从内容中提取 JSON：{content[:200]}")
    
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
        
        # 加载 skills 知识库
        self.skills_knowledge = self._load_skills()
        
        # 初始化唤醒调度器
        self.wakeup_scheduler = None
        try:
            from .scheduler import WakeupScheduler
            from .database import TradingDBManager
            db_manager = TradingDBManager()
            # 获取数据库路径用于调度器
            self.wakeup_scheduler = WakeupScheduler(
                db_url=f"sqlite:///data/trading_logs.sqlite",  # 直接使用默认路径
                llm_client=llm_client
            )
        except ImportError:
            logger.warning("WakeupScheduler 未安装或不可用")
        except Exception as e:
            logger.warning(f"初始化唤醒调度器失败：{e}")
        
        logger.info(f"{self.name} 初始化完成")
    
    async def analyze_and_trade(
        self,
        symbol: str,
        action: Optional[str] = None,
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
            action: 可选，指定操作（BUY/SELL/HOLD）
            **kwargs: 其他参数
            
        Yields:
            分析过程中的事件（SSE 格式）
        """
        from .database import HistoryQuery
        
        try:
            # 读取历史决策，供 LLM 参考
            yield {
                "type": "thinking",
                "message": "正在读取历史决策记录..."
            }
            
            history_query = HistoryQuery()
            history_data = history_query.load_history_for_llm(recent_limit=30)
            logger.info(f"已加载历史记录：{len(history_data.get('recent_decisions', []))} 条决策")
            
            # 构建初始 prompt
            initial_prompt = self._build_initial_prompt(symbol, history_data)
            
            yield {
                "type": "start",
                "message": f"开始分析股票 {symbol} 并准备交易（单次对话模式）"
            }
            
            # 执行交易循环（保持对话记忆）
            async for event in self._execute_trading_loop(initial_prompt, symbol, 50):
                yield event
            
        except Exception as e:
            logger.error(f"交易执行失败：{e}")
            yield {
                "type": "end",
                "success": False,
                "message": f"交易执行失败：{str(e)}"
            }
    
    def _build_initial_prompt(self, symbol: str, history_data: Dict[str, Any]) -> str:
        """
        构建初始 prompt（系统提示词 + 历史决策上下文）
        
        Args:
            symbol: 股票代码
            history_data: 历史数据（从 HistoryQuery.load_history_for_llm 获取）
        
        Returns:
            初始 prompt 字符串
        """
        prompt_parts = []
        
        # 历史决策
        recent_decisions = history_data.get('recent_decisions', [])
        if recent_decisions:
            history_str = "\n".join([
                f"- {d['decision_id']}: {d['action']} {d['stock_code']} {d.get('volume', '')}股 (状态：{d['execution_status']})"
                for d in recent_decisions[-10:]  # 只显示最近 10 条
            ])
            prompt_parts.append(f"历史决策：\n{history_str}")
        
        # 今日统计
        today_summary = history_data.get('today_summary', {})
        if today_summary:
            summary_str = (
                f"今日统计：\n"
                f"- 总决策数：{today_summary.get('total_decisions', 0)}\n"
                f"- 买入：{today_summary.get('buy_count', 0)}，卖出：{today_summary.get('sell_count', 0)}\n"
                f"- 平均置信度：{today_summary.get('avg_confidence', 'N/A')}"
            )
            prompt_parts.append(summary_str)
        
        # 历史表现
        historical_stats = history_data.get('historical_stats', {})
        if historical_stats:
            stats_str = (
                f"历史表现：\n"
                f"- 交易天数：{historical_stats.get('trading_days', 0)}\n"
                f"- 总决策数：{historical_stats.get('total_decisions', 0)}\n"
                f"- 胜率：{historical_stats.get('win_rate', 0):.2%}"
            )
            prompt_parts.append(stats_str)
        
        # 关键事件
        key_events = history_data.get('key_events', [])
        if key_events:
            events_str = "\n".join([
                f"- {e['event_type']}: {e['description']}"
                for e in key_events[-5:]
            ])
            prompt_parts.append(f"关键事件：\n{events_str}")
        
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
        max_iterations: int = 50
    ):
        """
        自定义执行循环 - 保持对话记忆
        
        Args:
            initial_prompt: 初始 prompt
            symbol: 股票代码
            max_iterations: 最大迭代次数
        
        Yields:
            分析过程中的事件（SSE 格式）
        """
        from ..react_agent import AgentMessage
        
        # 初始化对话（只初始化一次）
        system_message = self.system_prompt.strip()
        tools_info = self._build_tools_info()
        if tools_info:
            system_message = f"{system_message}\n\n{tools_info}"
        
        self._messages = [
            AgentMessage(role="system", content=system_message),
            AgentMessage(role="user", content=initial_prompt)
        ]
        
        logger.info(f"已初始化对话，消息数：{len(self._messages)}")
        
        iteration = 0
        tool_calls_history = []
        errors = []
        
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
            
            yield {
                "type": "thinking",
                "message": "LLM 正在分析并给出决策..."
            }
            
            # LLM 推理（可能调用工具）
            response = await self._call_llm()
            
            # 处理响应
            if response.tool_calls:
                # 将 assistant 消息（含 tool_calls）追加到历史，保持对话格式完整
                self._messages.append(response)
                # 正常执行工具（行情、Android 控制、TradeHistoryTool）
                async for event in self._execute_tools(response.tool_calls):
                    yield event
                    if event.get('type') == 'error':
                        errors.append(event.get('message', ''))
                    elif event.get('type') == 'tool_call' and event.get('success'):
                        # 记录成功的工具调用
                        tool_calls_history.append({
                            "tool": event['tool'],
                            "arguments": event['arguments']
                        })
                continue
            
            if response.content:
                # 尝试解析决策
                parsed = parse_llm_output(response.content)
                
                if parsed['action'] == 'DONE' or parsed.get('continue') == False:
                    logger.info("✅ LLM 认为当前不需要更多决策，退出循环")
                    yield {
                        "type": "end",
                        "success": True,
                        "message": "决策完成",
                        "metadata": {
                            "iterations": iteration,
                            "final_action": "DONE",
                            "tools_used": len(tool_calls_history)
                        }
                    }
                    break
                
                elif parsed['action'] in ['BUY', 'SELL']:
                    # 执行风控
                    risk_feedback = self._validate_risk(parsed, symbol, position_data=parsed.get('position_data'))
                    risk_passed = '风控结果：通过' in risk_feedback
                    
                    # 注入系统反馈到对话
                    self._messages.append(
                        AgentMessage(role="user", content=risk_feedback)
                    )
                    
                    yield {
                        "type": "info" if risk_passed else "warning",
                        "message": risk_feedback
                    }
                    continue
                
                elif parsed['action'] == 'CANCEL':
                    # CANCEL 不计入交易次数限制，但可以提醒
                    feedback = "系统反馈：CANCEL 决策已允许，请执行撤单操作并通过 TradeHistoryTool 更新订单状态"
                    self._messages.append(
                        AgentMessage(role="user", content=feedback)
                    )
                    
                    yield {
                        "type": "info",
                        "message": "CANCEL 决策已允许"
                    }
                    continue
                
                elif parsed['action'] in ['HOLD']:
                    # HOLD 不需要特殊处理，LLM 继续
                    feedback = f"系统反馈：HOLD 决策已记录，reason={parsed.get('reason', '')}"
                    self._messages.append(
                        AgentMessage(role="user", content=feedback)
                    )
                    
                    yield {
                        "type": "info",
                        "message": "HOLD 决策已记录"
                    }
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
                    from datetime import datetime
                    try:
                        # 支持 ISO 格式时间字符串
                        if next_check_time_str.endswith('+08:00'):
                            next_check_time = datetime.fromisoformat(next_check_time_str.replace('Z', '+00:00'))
                        elif next_check_time_str.endswith('Z'):
                            next_check_time = datetime.fromisoformat(next_check_time_str.replace('Z', '+00:00'))
                        else:
                            next_check_time = datetime.fromisoformat(next_check_time_str)
                    except ValueError:
                        feedback = f"系统反馈：WAKEUP 动作的 next_check_time 格式错误：{next_check_time_str}，请使用 ISO 格式，例如：2026-05-25T14:30:00+08:00"
                        self._messages.append(
                            AgentMessage(role="user", content=feedback)
                        )
                        
                        yield {
                            "type": "warning",
                            "message": feedback
                        }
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
                                 related_decision_id=None,  # 可以关联到当前决策ID
                                 session_info={'messages': [msg.to_dict() for msg in self._messages]}  # 保存当前会话信息
                             )
                            
                            feedback = f"系统反馈：已收到唤醒调度请求 - 下次检查时间: {next_check_time_str}, 原因: {reason}, 任务ID: {task_id}"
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
                        feedback = "系统反馈：唤醒调度器不可用，无法设置唤醒任务"
                    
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
        
        # 超过最大迭代次数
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
        decision_id = f"{symbol}_{datetime.now().strftime('%Y%m%d%H%M%S')}"
        
        if self.risk_validator is None:
            return (
                f"系统反馈：\n"
                f"- 决策类型：{parsed['action']}\n"
                f"- 风控结果：拒绝\n"
                f"- 拒绝原因：风控校验器未初始化"
            )
        
        # 从数据库查询今日交易次数
        today_trades = 0
        if self.trade_history_tool and self.trade_history_tool.history_query:
            try:
                today_summary = self.trade_history_tool.history_query.get_today_summary()
                today_trades = today_summary.get('buy_count', 0) + today_summary.get('sell_count', 0)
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
            feedback = (
                f"系统反馈：\n"
                f"- 决策类型：{parsed['action']}\n"
                f"- 风控结果：通过\n"
                f"- decision_id：{decision_id}\n"
                f"- 请通过 AndroidControlTool 执行交易，然后使用 TradeHistoryTool 保存结果"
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
    
    def _load_skills(self) -> str:
        """
        加载 skills 知识库
        
        Returns:
            知识库内容字符串
        """
        skills_path = Path(__file__).parent / "skills"
        knowledge = ""
        
        if skills_path.exists():
            for skill_file in skills_path.glob("*.md"):
                try:
                    with open(skill_file, 'r', encoding='utf-8') as f:
                        knowledge += f"\n# {skill_file.name}\n{f.read()}\n"
                    logger.info(f"已加载 skills 知识库：{skill_file.name}")
                except Exception as e:
                    logger.warning(f"加载 skills 知识库失败：{skill_file.name}，{e}")
        
        return knowledge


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
