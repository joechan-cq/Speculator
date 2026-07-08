"""
Submit Decision Tool
交易决策提交工具 - LLM 通过此工具提交最终决策，替代消息正文中的 JSON 输出
"""

import json
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Dict, List

from src.monitor.logger import agent_logger as logger

CST = timezone(timedelta(hours=8))


class SubmitDecisionTool:
    """
    submit_decision 工具封装

    LLM 完成分析后调用此工具提交决策（BUY / SELL / WAKEUP / CANCEL）。
    工具在主循环中被拦截，不走普通 _execute_tools 路径，不占用工具调用配额。

    依赖（通过构造函数注入）：
    - wakeup_scheduler: WakeupScheduler 实例，用于调度唤醒任务
    - validate_risk_fn: TradingAgent._validate_risk 方法，用于风控校验
    """

    TOOL_NAME = "submit_decision"

    TOOL_DESCRIPTION = (
        "提交最终交易决策。完成分析后必须调用此工具提交决策，"
        "禁止在消息正文中输出 JSON 决策。"
    )

    SCHEMA: Dict[str, Any] = {
        "type": "object",
        "properties": {
            "action": {
                "type": "string",
                "enum": ["BUY", "SELL", "WAKEUP", "CANCEL"],
                "description": "决策类型：BUY=买入，SELL=卖出，WAKEUP=设置唤醒并结束会话，CANCEL=撤单"
            },
            "reason": {
                "type": "string",
                "description": "决策理由（必需）"
            },
            "stock_code": {
                "type": "string",
                "description": "股票代码，BUY/SELL/CANCEL 时必需"
            },
            "stock_name": {
                "type": "string",
                "description": "股票名称"
            },
            "price": {
                "type": "number",
                "description": "价格（限价单时填写，市价单留空）"
            },
            "volume": {
                "type": "integer",
                "description": "数量（股），BUY/SELL 时必需"
            },
            "confidence": {
                "type": "number",
                "description": "置信度（0.5–0.9）"
            },
            "target_price": {
                "type": "number",
                "description": "目标价格"
            },
            "stop_loss": {
                "type": "number",
                "description": "止损价格"
            },
            "take_profit": {
                "type": "number",
                "description": "止盈价格"
            },
            "position_data": {
                "type": "string",
                "description": (
                    "持仓数据 JSON 字符串，用于风控校验。"
                    "字段：stock_code, position_volume, cost_price, "
                    "profit_loss（如 -0.03），position_ratio（如 0.28），"
                    "cash_available, total_assets, "
                    "position_count（**有效**持仓股票数量，即 position_volume > 0 的股票数；"
                    "当日清仓的股票在持仓页仍会显示但 volume=0，不计入此数）"
                )
            },
            "next_check_time": {
                "type": "string",
                "description": "WAKEUP 时必需。ISO 8601 格式，如 2026-05-25T14:30:00+08:00"
            },
            "market_condition": {
                "type": "string",
                "description": "WAKEUP 时可选。当前市场状况描述"
            },
            "action_plan": {
                "type": "string",
                "description": "WAKEUP 时可选。下次唤醒时的行动计划"
            }
        },
        "required": ["action", "reason"]
    }

    def __init__(self, wakeup_scheduler: Any, validate_risk_fn: Callable):
        self.wakeup_scheduler = wakeup_scheduler
        self._validate_risk = validate_risk_fn

    @staticmethod
    def _parse_args(decision_call: Dict[str, Any]) -> Dict[str, Any]:
        """从 tool_call 中提取并整理 parsed 字典"""
        args = json.loads(decision_call["function"]["arguments"])
        parsed: Dict[str, Any] = {
            'action':           args.get('action'),
            'stock_code':       args.get('stock_code'),
            'stock_name':       args.get('stock_name'),
            'price':            args.get('price'),
            'volume':           args.get('volume'),
            'reason':           args.get('reason', ''),
            'confidence':       args.get('confidence'),
            'target_price':     args.get('target_price'),
            'stop_loss':        args.get('stop_loss'),
            'take_profit':      args.get('take_profit'),
            'next_check_time':  args.get('next_check_time'),
            'market_condition': args.get('market_condition'),
            'action_plan':      args.get('action_plan'),
            'position_data':    None,
            'decision_id':      None,
            'raw_content':      json.dumps(args, ensure_ascii=False),
        }
        if args.get('position_data'):
            try:
                parsed['position_data'] = json.loads(args['position_data'])
            except Exception:
                pass
        return parsed

    async def process(
        self,
        decision_call: Dict[str, Any],
        messages: List[Any],
        symbol: str,
        iteration: int,
        tool_calls_history: list,
    ):
        """
        处理 submit_decision 工具调用（async generator）

        yield 各类事件；若决策终止会话，最后 yield end 事件。
        工具结果追加至 messages 以维持 OpenAI 消息格式。
        """
        from ..react_agent import AgentMessage

        parsed = self._parse_args(decision_call)
        action = parsed['action']
        tool_result = ""
        end_event = None

        if action in ['BUY', 'SELL']:
            risk_feedback = self._validate_risk(parsed, symbol, position_data=parsed.get('position_data'))
            risk_passed = '风控结果：通过' in risk_feedback
            tool_result = risk_feedback
            yield {"type": "info" if risk_passed else "warning", "message": risk_feedback}

            if risk_passed:
                import asyncio
                from src.notifier import get_notification_service
                decision_id = risk_feedback.split('decision_id：')[-1].split('\n')[0].strip() if 'decision_id：' in risk_feedback else ""
                coro = get_notification_service().send_trade_decision(
                    action=action,
                    stock_code=parsed.get('stock_code', ''),
                    stock_name=parsed.get('stock_name', ''),
                    volume=parsed.get('volume', 0),
                    price=parsed.get('price') or parsed.get('target_price'),
                    reason=parsed.get('reason', ''),
                    decision_id=decision_id,
                )
                try:
                    loop = asyncio.get_running_loop()
                    loop.create_task(coro)
                except RuntimeError:
                    asyncio.run(coro)

        elif action == 'CANCEL':
            tool_result = "系统反馈：CANCEL 决策已允许，请执行撤单操作并通过 TradeHistoryTool 更新订单状态"
            yield {"type": "info", "message": "CANCEL 决策已允许"}

        elif action == 'WAKEUP':
            next_check_time_str: str = parsed.get('next_check_time', '')
            reason = parsed.get('reason', '')
            market_condition = parsed.get('market_condition', '')
            action_plan = parsed.get('action_plan', '')

            if not next_check_time_str:
                tool_result = "系统反馈：WAKEUP 缺少 next_check_time，请重新调用 submit_decision"
                yield {"type": "warning", "message": tool_result}
            else:
                try:
                    if next_check_time_str.endswith('Z'):
                        next_check_time = datetime.fromisoformat(next_check_time_str.replace('Z', '+00:00'))
                    else:
                        next_check_time = datetime.fromisoformat(next_check_time_str)
                    if next_check_time.tzinfo is None:
                        next_check_time = next_check_time.replace(tzinfo=CST)
                    else:
                        next_check_time = next_check_time.astimezone(CST)

                    now_cst = datetime.now(CST)
                    min_time = now_cst + timedelta(minutes=5)

                    if next_check_time < min_time:
                        tool_result = (
                            f"系统反馈：WAKEUP 时间过早（{next_check_time_str}），"
                            f"最早允许 {min_time.strftime('%Y-%m-%dT%H:%M:%S+08:00')}（5 分钟后）。"
                            f"请重新调用 submit_decision。"
                        )
                        yield {"type": "warning", "message": tool_result}

                    elif self.wakeup_scheduler:
                        try:
                            task_id = self.wakeup_scheduler.schedule_wakeup(
                                symbol=symbol,
                                scheduled_time=next_check_time,
                                wake_reason=reason,
                                market_condition=market_condition,
                                action_plan=action_plan,
                            )
                            tool_result = (
                                f"系统反馈：WAKEUP 已调度（任务ID: {task_id}，"
                                f"下次检查: {next_check_time_str}）。会话即将关闭。"
                            )
                            yield {"type": "info", "message": f"WAKEUP 调度已记录: {next_check_time_str}"}

                            # 发送微信通知（创建时带上标的和原因）
                            import asyncio
                            from src.notifier import get_notification_service
                            next_check_cst = next_check_time.strftime('%m-%d %H:%M')
                            coro = get_notification_service().send(
                                f"💤 已设置唤醒\n"
                                f"下次回检：{next_check_cst}\n"
                                f"标的：{symbol or '—'}\n"
                                f"原因：{reason}"
                            )
                            try:
                                loop = asyncio.get_running_loop()
                                loop.create_task(coro)
                            except RuntimeError:
                                asyncio.run(coro)
                            end_event = {
                                "type": "end",
                                "success": True,
                                "message": "WAKEUP 调度完成",
                                "metadata": {
                                    "iterations": iteration,
                                    "final_action": "WAKEUP",
                                    "next_check_time": next_check_time_str,
                                    "tools_used": len(tool_calls_history),
                                }
                            }
                        except Exception as e:
                            tool_result = f"系统反馈：唤醒调度失败 - {str(e)}，请重试"
                            yield {"type": "warning", "message": tool_result}

                    else:
                        tool_result = "系统反馈：唤醒调度器不可用，WAKEUP 未入库，但会话仍将关闭。"
                        yield {"type": "info", "message": "WAKEUP（调度器不可用）"}
                        end_event = {
                            "type": "end",
                            "success": True,
                            "message": "WAKEUP 完成（无调度器）",
                            "metadata": {
                                "iterations": iteration,
                                "final_action": "WAKEUP",
                                "next_check_time": next_check_time_str,
                                "tools_used": len(tool_calls_history),
                            }
                        }

                except ValueError:
                    tool_result = (
                        f"系统反馈：next_check_time 格式错误：{next_check_time_str}，"
                        f"请使用 ISO 格式，例如：2026-05-25T14:30:00+08:00"
                    )
                    yield {"type": "warning", "message": tool_result}

        else:
            tool_result = f"系统反馈：未知 action 类型 {action}，请重新调用 submit_decision"
            yield {"type": "warning", "message": tool_result}

        # 将工具结果写入历史（维持 OpenAI 消息格式）
        messages.append(AgentMessage(
            role="tool",
            tool_call_id=decision_call["id"],
            name=self.TOOL_NAME,
            content=tool_result,
        ))

        if end_event is not None:
            logger.info("✅ submit_decision WAKEUP 已调度，结束会话")
            yield end_event
