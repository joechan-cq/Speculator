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

from ..base_analyst_agent import BaseAnalystAgent
from ..tools import AndroidControlTool
from .risk_validator import RiskValidator

logger = logging.getLogger(__name__)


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
        分析股票并执行交易（流式）
        
        Args:
            symbol: 股票代码
            action: 可选，指定操作（BUY/SELL/HOLD）
            **kwargs: 其他参数
        
        Yields:
            分析过程中的事件（SSE 格式）
        """
        try:
            # 发送开始事件
            yield {
                "type": "start",
                "message": f"开始分析股票 {symbol} 并准备交易"
            }
            
            # 构建任务描述
            if action:
                task = f"分析股票 {symbol}，并执行 {action} 操作"
            else:
                task = f"分析股票 {symbol}，给出买卖建议并执行交易"
            
            # 发送工具调用开始事件
            yield {
                "type": "thinking",
                "message": "正在分析数据并制定交易策略..."
            }
            
            # 异步执行分析和交易
            result = await self.run_async(task)
            
            # 如果启用了风控且有交易操作，进行风控校验
            if self.enable_risk_control and self.risk_validator and action in ['BUY', 'SELL']:
                yield {
                    "type": "thinking",
                    "message": "正在进行风控校验..."
                }
                
                # 获取当前持仓信息（从数据库或工具）
                current_position = kwargs.get('current_position', {})
                today_trades = kwargs.get('today_trades', 0)
                
                # 执行风控校验
                validation_result = self.risk_validator.validate(
                    action=action,
                    stock_code=symbol,
                    current_position=current_position,
                    today_trades=today_trades,
                    decision_id=kwargs.get('decision_id')
                )
                
                if not validation_result['passed']:
                    logger.warning(f"风控校验未通过：{validation_result['reject_reason']}")
                    yield {
                        "type": "end",
                        "success": False,
                        "content": f"风控校验未通过：{validation_result['reject_reason']}",
                        "message": "交易被风控拦截",
                        "metadata": {
                            "validation_result": validation_result,
                        }
                    }
                    return
                
                # 如果有强制操作，覆盖原操作
                if validation_result.get('forced_action'):
                    action = validation_result['forced_action']
                    logger.info(f"风控强制修改操作为：{action}")
            
            # 发送结束事件
            yield {
                "type": "end",
                "success": result.success if hasattr(result, 'success') else True,
                "content": result.content if hasattr(result, 'content') else str(result),
                "message": "分析和交易完成",
                "metadata": {
                    "tool_calls": len(result.tool_calls) if hasattr(result, 'tool_calls') else 0,
                    "iterations": result.iterations if hasattr(result, 'iterations') else 0
                }
            }
            
        except Exception as e:
            logger.error(f"分析和交易失败：{e}")
            yield {
                "type": "end",
                "success": False,
                "content": "",
                "errors": [str(e)],
                "message": f"分析和交易失败：{str(e)}"
            }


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
