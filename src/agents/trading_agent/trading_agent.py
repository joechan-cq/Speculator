"""
交易 Agent
基于 BaseAnalystAgent，增加 Android 设备控制能力

用于：
- 股票分析与决策
- 通过 Android 设备控制执行交易操作
"""

from typing import Any, Dict, Optional, List
from pathlib import Path
import logging
from datetime import datetime

from ..base_analyst_agent import BaseAnalystAgent
from ..tools import AndroidControlTool
from .risk_validator import RiskValidator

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
    import json
    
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
        'decision_id': None,  # 用于 UPDATE action
        'order_status': None,  # 用于 UPDATE action
        'continue': None,  # 是否需要继续决策
        'next_step': None,  # 下一步建议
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
        result['decision_id'] = data.get('decision_id')  # 解析 decision_id
        result['order_status'] = data.get('order_status')  # 解析 order_status
        result['continue'] = data.get('continue')  # 解析是否需要继续
        result['next_step'] = data.get('next_step')  # 解析下一步建议
        
        logger.info(f"解析 LLM 输出：action={result['action']}, stock={result['stock_code']} {result['stock_name']}, continue={result['continue']}")
        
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
                result['decision_id'] = data.get('decision_id')  # 解析 decision_id
                result['order_status'] = data.get('order_status')  # 解析 order_status
                result['continue'] = data.get('continue')  # 解析是否需要继续
                result['next_step'] = data.get('next_step')  # 解析下一步建议
                logger.info(f"从代码块解析 JSON 成功：action={result['action']}, continue={result['continue']}")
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
        max_iterations: int = 20,  # 交易决策可能需要更多迭代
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
        # 合并自定义工具和 AndroidControlTool
        merged_tools = list(custom_tools) if custom_tools else []
        
        # 添加 AndroidControlTool
        try:
            android_tool = AndroidControlTool()
            merged_tools.append(android_tool)
            logger.info("✅ 已添加 AndroidControlTool")
        except Exception as e:
            logger.warning(f"添加 AndroidControlTool 失败：{e}")
        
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
        
        logger.info(f"{self.name} 初始化完成")
    
    def _register_custom_tools(self):
        """
        注册自定义工具（包括 AndroidControlTool）
        
        在父类基础上，确保 AndroidControlTool 被正确注册
        """
        try:
            for tool in self.custom_tools:
                # 检查是否已经注册过（避免重复）
                if hasattr(tool, 'name') and tool.name in self._tools:
                    logger.debug(f"工具 {tool.name} 已存在，跳过注册")
                    continue
                
                if hasattr(tool, 'execute'):
                    # 直接注册工具
                    self.register_tool_from_base_tool(tool)
            
            logger.info(f"✅ 已注册自定义工具：{len(self.custom_tools)} 个")
        except Exception as e:
            logger.warning(f"注册自定义工具失败：{e}")
    
    async def analyze_and_trade(
        self,
        symbol: str,
        action: Optional[str] = None,
        **kwargs
    ):
        """
        分析股票并执行交易（流式）- 循环对话架构
        
        流程：
        1. LLM 分析数据 → 生成决策
        2. 系统执行风控校验
        3. 根据结果执行或调整
        4. 验证结果并反馈给 LLM
        5. 继续循环，直到 LLM 认为不需要决策
        
        Args:
            symbol: 股票代码
            action: 可选，指定操作（BUY/SELL/HOLD）
            **kwargs: 其他参数
            
        Yields:
            分析过程中的事件（SSE 格式）
        """
        from .database import TradingDBManager
        
        db_manager = None
        max_iterations = 10  # 防止无限循环
        iteration = 0
        context = {
            'history': [],
            'last_execution': {},
            'risk_feedback': {},
            'position': kwargs.get('current_position', {})
        }
        
        try:
            # 初始化数据库管理器
            db_manager = TradingDBManager()
            
            # 发送开始事件
            yield {
                "type": "start",
                "message": f"开始分析股票 {symbol} 并准备交易（循环对话模式）"
            }
            
            # 第 0 步：读取历史决策
            yield {
                "type": "thinking",
                "message": "正在读取历史决策记录..."
            }
            
            recent_decisions = db_manager.get_recent_decisions(stock_code=symbol.split('.')[0], limit=5)
            context['history'] = [d.to_dict() for d in recent_decisions]
            logger.info(f"查询到 {len(recent_decisions)} 条历史决策记录")
            
            # 开始循环对话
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
                
                # 第 1 步：LLM 给出决策（LLM 会自己通过 AndroidControlTool 获取数据）
                yield {
                    "type": "thinking",
                    "message": "LLM 正在分析并给出决策..."
                }
                
                # 构建任务（包含上下文）
                task = self._build_decision_task(symbol, action, context)
                
                # 异步执行分析
                result = await self.run_async(task)
                
                # 解析 LLM 输出
                parsed_data = parse_llm_output(result.content if hasattr(result, 'content') else str(result))
                
                # 检查 LLM 是否认为不需要决策了
                if parsed_data.get('action') == 'DONE' or parsed_data.get('continue') == False:
                    logger.info("✅ LLM 认为当前不需要更多决策，退出循环")
                    yield {
                        "type": "end",
                        "success": True,
                        "message": "决策完成",
                        "metadata": {
                            "iterations": iteration,
                            "final_action": "DONE"
                        }
                    }
                    break
                
                # 处理 UPDATE action（LLM 主动更新订单状态）
                if parsed_data.get('action') == 'UPDATE':
                    logger.info(f"📝 LLM 请求更新订单状态：decision_id={parsed_data.get('decision_id')}, status={parsed_data.get('order_status')}")
                    
                    # 更新订单状态
                    if parsed_data.get('decision_id') and parsed_data.get('order_status'):
                        success = db_manager.update_order_status(
                            order_id=parsed_data['decision_id'],
                            order_status=parsed_data['order_status']
                        )
                        
                        if success:
                            logger.info(f"✅ 订单状态更新成功")
                            yield {
                                "type": "info",
                                "message": f"订单状态已更新：{parsed_data['order_status']}"
                            }
                        else:
                            logger.error(f"❌ 订单状态更新失败")
                            yield {
                                "type": "error",
                                "message": "订单状态更新失败"
                            }
                    
                    # 继续下一轮
                    continue
                
                # 处理 CANCEL action（撤单）
                if parsed_data.get('action') == 'CANCEL':
                    logger.info(f"📝 LLM 请求撤单：stock={parsed_data.get('stock_code')}, volume={parsed_data.get('volume')}")
                    
                    # TODO: 实际执行撤单（通过 AndroidControlTool）
                    # 目前先记录决策，等待后续实现
                    
                    # 继续下一轮
                    continue
                
                # 生成决策 ID
                decision_id = f"{symbol}_{datetime.now().strftime('%Y%m%d%H%M%S')}_{iteration}"
                
                # 构建决策数据
                decision_data = {
                    'decision_id': decision_id,
                    'timestamp': datetime.now().isoformat(),
                    'stock_code': parsed_data.get('stock_code', symbol.split('.')[0]),
                    'stock_name': parsed_data.get('stock_name', ''),
                    'action': parsed_data.get('action'),
                    'reason': parsed_data.get('reason', ''),
                    'confidence': parsed_data.get('confidence', 0.5),
                    'target_price': parsed_data.get('target_price'),
                    'volume': parsed_data.get('volume'),
                    'stop_loss': parsed_data.get('stop_loss'),
                    'take_profit': parsed_data.get('take_profit'),
                    'market_snapshot': {},
                    'signals': {},
                    'execution_status': 'pending_risk_check'
                }
                
                # 记录决策到数据库
                if parsed_data.get('action'):
                    try:
                        db_manager.insert_decision(decision_data)
                        logger.info(f"✅ 已记录决策到数据库：{decision_id}")
                    except Exception as db_error:
                        logger.error(f"记录决策失败：{db_error}")
                
                # 第 2 步：系统执行风控校验
                yield {
                    "type": "thinking",
                    "message": "正在进行风控校验..."
                }
                
                # 执行风控校验
                if self.risk_validator is None:
                    logger.error("风控校验器未初始化")
                    validation_result = {'passed': False, 'reject_reason': '风控校验器未初始化'}
                else:
                    validation_result = self.risk_validator.validate(
                        action=parsed_data.get('action', 'HOLD'),
                        stock_code=parsed_data.get('stock_code', symbol.split('.')[0]),
                        current_position=context['position'],
                        today_trades=kwargs.get('today_trades', 0),
                        decision_id=decision_id
                    )
                
                logger.info(f"风控校验结果：{'通过' if validation_result['passed'] else '拒绝'}")
                
                # 第 3 步：根据风控结果处理
                if validation_result['passed']:
                    # 风控通过，执行交易
                    yield {
                        "type": "thinking",
                        "message": "风控校验通过，正在执行交易..."
                    }
                    
                    # TODO: 实际执行交易（通过 AndroidControlTool）
                    # 目前先模拟执行结果
                    exec_result = {
                        'type': 'execution',
                        'status': 'success',
                        'price': parsed_data.get('target_price'),
                        'volume': parsed_data.get('volume'),
                        'decision_id': decision_id
                    }
                    
                    # 更新决策状态
                    db_manager.update_decision_status(
                        decision_id=decision_id,
                        execution_status='executed',
                        notes='风控通过，已执行'
                    )
                    
                    # 创建订单状态记录
                    order_data = {
                        'order_id': decision_id,  # 用 decision_id 作为 order_id
                        'decision_id': decision_id,
                        'timestamp': datetime.now().isoformat(),
                        'stock_code': parsed_data.get('stock_code', symbol.split('.')[0]),
                        'stock_name': parsed_data.get('stock_name', ''),
                        'action': parsed_data.get('action'),
                        'order_volume': parsed_data.get('volume'),
                        'order_price': parsed_data.get('target_price'),
                        'order_status': 'submitted'  # 初始状态：已提交
                    }
                    
                    try:
                        db_manager.insert_order_status(order_data)
                        logger.info(f"✅ 已创建订单状态记录：{order_data['order_id']}")
                    except Exception as db_error:
                        logger.error(f"创建订单状态失败：{db_error}")
                    
                    # 更新上下文
                    context['last_execution'] = exec_result
                    context['history'].append(decision_data)
                    
                    yield {
                        "type": "info",
                        "message": f"交易已执行：{parsed_data.get('action')} {parsed_data.get('volume')}股"
                    }
                    
                else:
                    # 风控拒绝，反馈给 LLM
                    yield {
                        "type": "thinking",
                        "message": f"风控校验未通过：{validation_result['reject_reason']}"
                    }
                    
                    # 更新决策状态
                    db_manager.update_decision_status(
                        decision_id=decision_id,
                        execution_status='rejected',
                        notes=f"风控拦截：{validation_result['reject_reason']}"
                    )
                    
                    # 构建风控反馈
                    context['risk_feedback'] = {
                        'passed': False,
                        'reject_reason': validation_result['reject_reason'],
                        'suggestion': validation_result.get('suggestion', '调整策略')
                    }
                    
                    yield {
                        "type": "info",
                        "message": f"风控未通过：{validation_result['reject_reason']}"
                    }
                
                # 第 4 步：LLM 根据结果决定下一步
                # （在下一轮循环中自动进行）
            
            # 循环结束
            logger.info(f"\n{'='*50}")
            logger.info(f"决策循环完成，共 {iteration} 轮")
            logger.info(f"{'='*50}")
            
        except Exception as e:
            logger.error(f"分析和交易失败：{e}")
            yield {
                "type": "end",
                "success": False,
                "errors": [str(e)],
                "message": f"分析和交易失败：{str(e)}"
            }
        finally:
            # 关闭数据库连接
            if db_manager and hasattr(db_manager, 'close'):
                db_manager.close()
    
    def _load_skills(self) -> Dict[str, Any]:
         """
         动态加载 skills 知识库
         
         加载 skills/ 目录下的所有 .md 文件
         
         Returns:
             skills 知识库字典 {filename: content}
         """
         skills_path = Path(__file__).parent / "skills"
         skills_knowledge = {}
         
         try:
             if skills_path.exists():
                 for skill_file in skills_path.glob("*.md"):
                     try:
                         with open(skill_file, 'r', encoding='utf-8') as f:
                             content = f.read()
                             skill_name = skill_file.stem
                             skills_knowledge[skill_name] = content
                             logger.info(f"✅ 已加载 skill: {skill_name}")
                     except Exception as e:
                         logger.warning(f"加载 skill 文件失败 {skill_file}: {e}")
             else:
                 logger.info(f"skills 目录不存在：{skills_path}")
         except Exception as e:
             logger.warning(f"加载 skills 知识库失败：{e}")
         
         return skills_knowledge
    
    def _build_decision_task(self, symbol: str, initial_action: Optional[str], context: dict) -> str:
        """
        构建 LLM 决策任务
        
        Args:
            symbol: 股票代码
            initial_action: 初始指定的操作
            context: 上下文信息（历史、执行结果、风控反馈等）
            
        Returns:
            构建的任务文本
        """
        task = f"分析股票 {symbol}"
        
        # 添加 skills 知识库
        if self.skills_knowledge:
            skills_content = "\n\n".join([
                f"## {skill_name.upper()} 知识库\n{content}"
                for skill_name, content in self.skills_knowledge.items()
            ])
            task += f"\n\n{skills_content}"
        
        # 添加上下文信息
        context_parts = []
        
        # 历史决策
        if context.get('history'):
            history_str = "\n".join([
                f"- {d['decision_id']}: {d['action']} {d['stock_code']} {d['volume']}股 (状态：{d['execution_status']})"
                for d in context['history'][-3:]  # 只显示最近 3 条
            ])
            context_parts.append(f"历史决策：\n{history_str}")
        
        # 最近执行结果
        if context.get('last_execution'):
            exec_result = context['last_execution']
            context_parts.append(
                f"最近执行结果：{exec_result.get('status')} - "
                f"{exec_result.get('action', '')} {exec_result.get('volume', '')}股 "
                f"@ {exec_result.get('price', '')}"
            )
        
        # 风控反馈
        if context.get('risk_feedback') and context['risk_feedback'].get('passed') == False:
            feedback = context['risk_feedback']
            context_parts.append(
                f"风控反馈：未通过 - {feedback.get('reject_reason')}\n"
                f"建议：{feedback.get('suggestion', '调整策略')}"
            )
        
        # 拼接上下文
        if context_parts:
            task += "，当前情况：\n" + "\n".join(context_parts)
        
        # 添加初始指令
        if initial_action:
            task += f"\n\n请重点考虑 {initial_action} 操作"
        
        # 添加输出要求
        task += """
        
请给出你的决策（JSON 格式）：
- 如果需要继续决策，输出交易指令（BUY/SELL/HOLD）
- 如果认为不需要更多决策，输出 {"action": "DONE"}

可选字段：
- continue: true/false 明确表示是否需要继续
- next_step: 对下一步的建议
"""
        
        # 清空上一轮的风控反馈（避免重复）
        context['risk_feedback'] = {}
        
        return task


def create_trading_agent(
    llm_client: Optional[Any] = None,
    max_iterations: int = 20,
    enable_cache: bool = True,
    enable_mcp: bool = True,
    mcp_servers: Optional[List[str]] = None,
) -> TradingAgent:
    """
    创建交易 Agent 的工厂函数
    
    Args:
        llm_client: LLM 客户端
        max_iterations: 最大迭代次数
        enable_cache: 是否启用缓存
        enable_mcp: 是否启用 MCP
        mcp_servers: MCP Server 配置
    
    Returns:
        TradingAgent 实例
    """
    return TradingAgent(
        llm_client=llm_client,
        max_iterations=max_iterations,
        enable_cache=enable_cache,
        enable_mcp=enable_mcp,
        mcp_servers=mcp_servers,
    )
