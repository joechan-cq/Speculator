"""
Trade History Tool
交易历史工具 - LLM 可调用的数据库操作工具

用于：
- 插入决策记录
- 更新订单状态
- 查询历史决策
"""

from typing import Any, Dict, Optional
import logging
from datetime import datetime

from ..base_tool import BaseTool

logger = logging.getLogger(__name__)


class TradeHistoryTool(BaseTool):
    """
    交易历史工具
    
    提供以下功能：
    - insert_decision: 插入决策记录到数据库
    - update_order: 更新订单状态
    - query_history: 查询历史决策
    """
    
    name = "trade_history"
    description = "交易历史工具，用于保存和查询交易决策记录"
    
    # 工具方法列表：(工具名，功能描述，实现方法名，参数说明，返回说明)
    tools = [
        (
            "insert_decision",
            "插入决策记录到数据库（交易执行后调用）",
            "insert_decision",
            {
                "decision_id": "决策 ID（风控通过后系统提供）",
                "stock_code": "股票代码",
                "action": "操作类型（BUY/SELL）",
                "volume": "交易数量",
                "order_status": "订单状态（submitted/partial_filled/filled）",
                "price": "成交价（可选）",
                "reason": "交易理由（可选）"
            },
            {"success": "是否成功", "decision_id": "决策 ID", "message": "结果消息"}
        ),
        (
            "update_order",
            "更新订单状态（发现订单状态变化时调用）",
            "update_order",
            {
                "decision_id": "要更新的决策 ID",
                "order_status": "新订单状态（submitted/partial_filled/filled/cancelled/rejected）",
                "executed_volume": "已成交数量（可选）",
                "executed_price": "成交均价（可选）",
                "cancel_reason": "撤单原因（可选）"
            },
            {"success": "是否成功", "message": "结果消息"}
        ),
        (
            "query_history",
            "查询历史决策记录",
            "query_history",
            {
                "stock_code": "股票代码（可选，不传则查询所有）",
                "limit": "返回数量限制（默认 10）",
                "mode": "查询模式（recent/today_summary/historical_stats/full）"
            },
            {"decisions": "历史决策列表", "count": "返回数量", "summary": "今日统计", "stats": "历史统计"}
        ),
    ]
    
    def __init__(self, db_manager=None, history_query=None):
        """
        初始化工具
        
        Args:
            db_manager: 数据库管理器实例
            history_query: 历史记录查询实例
        """
        self.db_manager = db_manager
        self.history_query = history_query
        self._initialize()
    
    def _initialize(self):
        """初始化工具"""
        if self.db_manager is None:
            try:
                from .database import TradingDBManager
                self.db_manager = TradingDBManager()
                logger.info("TradeHistoryTool: 已初始化数据库管理器")
            except Exception as e:
                logger.warning(f"TradeHistoryTool: 初始化数据库管理器失败：{e}")
        
        if self.history_query is None:
            try:
                from .database import HistoryQuery
                self.history_query = HistoryQuery()
                logger.info("TradeHistoryTool: 已初始化历史记录查询")
            except Exception as e:
                logger.warning(f"TradeHistoryTool: 初始化历史记录查询失败：{e}")
        
        logger.info("TradeHistoryTool 初始化完成")
    

    def insert_decision(
        self,
        decision_id: str,
        stock_code: str,
        action: str,
        volume: int,
        order_status: str,
        price: Optional[float] = None,
        stock_name: str = "",
        reason: str = "",
        **kwargs
    ) -> Dict[str, Any]:
        """
        插入决策记录到数据库
        
        Args:
            decision_id: 决策 ID（风控通过后系统提供）
            stock_code: 股票代码
            action: 操作类型（BUY/SELL）
            volume: 交易数量
            order_status: 订单状态（submitted/partial_filled/filled）
            price: 成交价（可选）
            stock_name: 股票名称（可选）
            reason: 交易理由（可选）
            **kwargs: 其他参数（target_price, stop_loss, take_profit 等）
        
        Returns:
            包含操作结果的字典
        """
        if self.db_manager is None:
            return {
                "success": False,
                "message": "数据库管理器未初始化"
            }
        
        try:
            # 构建决策数据
            decision_data = {
                'decision_id': decision_id,
                'timestamp': datetime.now().isoformat(),
                'stock_code': stock_code,
                'stock_name': stock_name,
                'action': action,
                'reason': reason or f"{action} {stock_code} {volume}股",
                'confidence': kwargs.get('confidence', 0.7),
                'target_price': kwargs.get('target_price', price),
                'volume': volume,
                'stop_loss': kwargs.get('stop_loss'),
                'take_profit': kwargs.get('take_profit'),
                'market_snapshot': {},
                'signals': {},
                'execution_status': 'executed'
            }
            
            # 插入决策记录
            success = self.db_manager.insert_decision(decision_data)
            
            if success:
                # 创建订单状态记录
                order_data = {
                    'order_id': decision_id,
                    'decision_id': decision_id,
                    'timestamp': datetime.now().isoformat(),
                    'stock_code': stock_code,
                    'stock_name': stock_name,
                    'action': action,
                    'order_volume': volume,
                    'order_price': price,
                    'order_status': order_status
                }
                self.db_manager.insert_order_status(order_data)
                
                logger.info(f"TradeHistoryTool: 决策记录已保存 - {decision_id}")
                
                return {
                    "success": True,
                    "decision_id": decision_id,
                    "message": f"决策记录已保存：{decision_id}"
                }
            else:
                return {
                    "success": False,
                    "message": "插入决策记录失败"
                }
        
        except Exception as e:
            logger.error(f"TradeHistoryTool: 插入决策记录失败：{e}")
            return {
                "success": False,
                "message": f"插入失败：{str(e)}"
            }
    
    def update_order(
        self,
        decision_id: str,
        order_status: str,
        executed_volume: Optional[int] = None,
        executed_price: Optional[float] = None,
        cancel_reason: Optional[str] = None,
        reason: str = "",
        **kwargs
    ) -> Dict[str, Any]:
        """
        更新订单状态
        
        Args:
            decision_id: 要更新的决策 ID
            order_status: 新订单状态（submitted/partial_filled/filled/cancelled/rejected）
            executed_volume: 已成交数量（可选）
            executed_price: 成交均价（可选）
            cancel_reason: 撤单原因（可选）
            reason: 更新理由（可选）
            **kwargs: 其他参数
        
        Returns:
            包含操作结果的字典
        """
        if self.db_manager is None:
            return {
                "success": False,
                "message": "数据库管理器未初始化"
            }
        
        try:
            # 更新订单状态
            success = self.db_manager.update_order_status(
                order_id=decision_id,
                order_status=order_status,
                executed_volume=executed_volume,
                executed_price=executed_price,
                cancel_reason=cancel_reason
            )
            
            if success:
                # 同时更新决策执行状态
                execution_status_map = {
                    'submitted': 'executed',
                    'partial_filled': 'partial_filled',
                    'filled': 'completed',
                    'cancelled': 'cancelled',
                    'rejected': 'rejected'
                }
                execution_status = execution_status_map.get(order_status, order_status)
                
                self.db_manager.update_decision_status(
                    decision_id=decision_id,
                    execution_status=execution_status,
                    executed_price=executed_price,
                    notes=reason
                )
                
                logger.info(f"TradeHistoryTool: 订单状态已更新 - {decision_id} -> {order_status}")
                
                return {
                    "success": True,
                    "message": f"订单状态已更新：{order_status}"
                }
            else:
                return {
                    "success": False,
                    "message": f"未找到订单：{decision_id}"
                }
        
        except Exception as e:
            logger.error(f"TradeHistoryTool: 更新订单状态失败：{e}")
            return {
                "success": False,
                "message": f"更新失败：{str(e)}"
            }
    
    def query_history(
        self,
        stock_code: Optional[str] = None,
        limit: int = 10,
        mode: str = "recent",
        **kwargs
    ) -> Dict[str, Any]:
        """
        查询历史决策记录
        
        Args:
            stock_code: 股票代码（可选，不传则查询所有）
            limit: 返回数量限制（默认 10）
            mode: 查询模式（recent/today_summary/historical_stats/full）
            **kwargs: 其他参数
        
        Returns:
            包含历史决策列表的字典
        """
        if self.history_query is None:
            return {
                "decisions": [],
                "count": 0,
                "message": "历史记录查询未初始化"
            }
        
        try:
            if mode == "recent":
                if stock_code:
                    decisions = self.history_query.get_decisions_by_stock(stock_code, limit)
                else:
                    decisions = self.history_query.get_recent_decisions(limit)
                
                return {
                    "decisions": decisions,
                    "count": len(decisions)
                }
            
            elif mode == "today_summary":
                summary = self.history_query.get_today_summary()
                return {
                    "summary": summary
                }
            
            elif mode == "historical_stats":
                stats = self.history_query.get_historical_stats()
                return {
                    "stats": stats
                }
            
            elif mode == "full":
                full_history = self.history_query.load_history_for_llm(
                    recent_limit=limit,
                    events_limit=kwargs.get('events_limit', 5)
                )
                return full_history
            
            else:
                return {
                    "message": f"不支持的查询模式：{mode}"
                }
        
        except Exception as e:
            logger.error(f"TradeHistoryTool: 查询历史决策失败：{e}")
            return {
                "decisions": [],
                "count": 0,
                "message": f"查询失败：{str(e)}"
            }
    

