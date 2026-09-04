"""
风控校验器
用于在交易前进行风险检查
"""
from typing import Dict, Any, Optional, List
from datetime import datetime

from src.monitor.logger import agent_logger as logger


class RiskValidator:
    """
    风控校验器
    
    提供以下检查：
    - 止损检查：亏损>10% 必须卖出
    - 仓位检查：单股>30% 禁止买入
    - 现金检查：现金<10% 禁止买入
    - 频率检查：单日>5 次 拒绝交易
    """
    
    # 风控阈值
    STOP_LOSS_THRESHOLD = -0.1  # 亏损 10% 必须卖出
    MAX_POSITION_RATIO = 0.30  # 单股最大仓位 30%
    MIN_CASH_RATIO = 0.10  # 最小现金比例 10%
    MAX_DAILY_TRADES = 6  # 单日最大交易次数
    MAX_STOCK_COUNT = 5   # 最多同时持有 5 只股票
    
    def __init__(self, db_manager=None):
        """
        初始化风控校验器
        
        Args:
            db_manager: 数据库管理器实例
        """
        self.db_manager = db_manager
    
    def validate(
        self,
        action: str,
        stock_code: str,
        position_data: Optional[Dict[str, Any]] = None,
        today_trades: int = 0,
        decision_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        综合风控校验
        
        Args:
            action: 操作类型（BUY/SELL/HOLD）
            stock_code: 股票代码
            position_data: 持仓数据（由 LLM 通过截图获取并解析）
            today_trades: 今日交易次数
            decision_id: 决策 ID
            
        Returns:
            Dict: 校验结果
        """
        result = {
            'passed': True,
            'stop_loss_check': True,
            'position_check': True,
            'cash_check': True,
            'frequency_check': True,
            'reject_reason': None,
            'forced_action': None,
        }
        
        # 止损检查
        if position_data:
            stop_loss_result = self.check_stop_loss(action, position_data)
            result['stop_loss_check'] = stop_loss_result['passed']
            if not stop_loss_result['passed']:
                result['passed'] = False
                result['reject_reason'] = stop_loss_result['reason']
                result['forced_action'] = 'SELL'  # 强制卖出
        
        # 持仓股票数量检查（仅买入时需要）
        if action == 'BUY' and position_data:
            stock_count_result = self.check_stock_count(stock_code, position_data)
            if not stock_count_result['passed']:
                result['passed'] = False
                result['reject_reason'] = stock_count_result['reason']

        # 仓位检查（仅买入时需要）
        if action == 'BUY' and position_data:
            position_result = self.check_position(position_data)
            result['position_check'] = position_result['passed']
            if not position_result['passed']:
                result['passed'] = False
                result['reject_reason'] = position_result['reason']
        
        # 现金检查（仅买入时需要）
        if action == 'BUY' and position_data:
            cash_result = self.check_cash(position_data)
            result['cash_check'] = cash_result['passed']
            if not cash_result['passed']:
                result['passed'] = False
                result['reject_reason'] = cash_result['reason']
        
        # 频率检查（仅交易时需要）
        if action in ['BUY', 'SELL']:
            frequency_result = self.check_frequency(today_trades)
            result['frequency_check'] = frequency_result['passed']
            if not frequency_result['passed']:
                result['passed'] = False
                result['reject_reason'] = frequency_result['reason']
        
        # 记录校验结果
        if self.db_manager and decision_id:
            self._save_validation(decision_id, action, stock_code, result)
        
        logger.info(f"风控校验完成 - 股票：{stock_code}, 操作：{action}, 结果：{'通过' if result['passed'] else '拒绝'}")
        
        return result
    
    def check_stop_loss(self, action: str, position: Dict[str, Any]) -> Dict[str, Any]:
        """
        止损检查

        Args:
            action: 操作类型
            position: 持仓信息

        Returns:
            Dict: 检查结果
        """
        # 只有持有仓位时才需要检查止损
        if not position:
            return {'passed': True}

        if 'profit_loss' not in position:
            if action == 'BUY':
                logger.warning("止损检查：BUY 操作 position_data 缺少 profit_loss，拒绝（无法确认无止损触发）")
                return {
                    'passed': False,
                    'reason': '截图识别不完整（缺少 profit_loss），无法确认是否触发止损，拒绝买入',
                }
            logger.warning("止损检查：position_data 缺少 profit_loss 字段，SELL 方向跳过")
            return {'passed': True}

        # SELL 方向本身就是止损操作，直接放行
        if action == 'SELL':
            return {'passed': True}

        profit_loss = float(position['profit_loss'])

        # 亏损超过阈值时，禁止继续买入
        if profit_loss < self.STOP_LOSS_THRESHOLD:
            return {
                'passed': False,
                'reason': f'亏损 {profit_loss:.2%} 超过止损线 {self.STOP_LOSS_THRESHOLD:.2%}，必须卖出',
            }

        return {'passed': True}

    def check_stock_count(self, stock_code: str, position: Dict[str, Any]) -> Dict[str, Any]:
        """持仓股票数量检查：不超过 MAX_STOCK_COUNT 只（依赖 LLM 传入的 position_count）"""
        if 'position_count' not in position:
            logger.warning("持仓数量检查：position_data 缺少 position_count 字段，拒绝买入")
            return {
                'passed': False,
                'reason': '截图识别不完整（缺少 position_count），无法确认持仓数量，拒绝买入',
            }
        try:
            count = int(position['position_count'])
        except (TypeError, ValueError):
            return {
                'passed': False,
                'reason': f'position_count 不是有效整数：{position.get("position_count")}',
            }
        # 已持有的票（加仓）不增加股票数量，跳过检查
        if position.get('stock_code') == stock_code:
            return {'passed': True}
        if count >= self.MAX_STOCK_COUNT:
            return {
                'passed': False,
                'reason': f'当前已持有 {count} 只股票，达到上限 {self.MAX_STOCK_COUNT} 只，禁止买入新标的',
            }
        return {'passed': True}

    def check_position(self, position: Dict[str, Any]) -> Dict[str, Any]:
        """
        仓位检查

        Args:
            position: 持仓信息

        Returns:
            Dict: 检查结果
        """
        if 'position_ratio' not in position:
            logger.warning("仓位检查：position_data 缺少 position_ratio 字段，拒绝买入")
            return {
                'passed': False,
                'reason': '截图识别不完整（缺少 position_ratio），无法确认仓位集中度，拒绝买入',
            }

        position_ratio = float(position['position_ratio'])

        # 如果仓位已超过阈值，禁止买入
        if position_ratio >= self.MAX_POSITION_RATIO:
            return {
                'passed': False,
                'reason': f'仓位 {position_ratio:.2%} 已达到上限 {self.MAX_POSITION_RATIO:.2%}，禁止买入',
            }

        return {'passed': True}
    
    def check_cash(self, position: Dict[str, Any]) -> Dict[str, Any]:
        """
        现金检查

        Args:
            position: 持仓信息

        Returns:
            Dict: 检查结果
        """
        if 'cash_available' not in position or 'total_assets' not in position:
            logger.warning("现金检查：position_data 缺少 cash_available/total_assets 字段，拒绝买入")
            return {
                'passed': False,
                'reason': '截图识别不完整（缺少资金数据），无法确认可用资金，拒绝买入',
            }

        cash_available = float(position['cash_available'])
        total_assets = float(position['total_assets'])

        if total_assets == 0:
            return {'passed': True}

        cash_ratio = cash_available / total_assets

        # 如果现金低于阈值，禁止买入
        if cash_ratio < self.MIN_CASH_RATIO:
            return {
                'passed': False,
                'reason': f'现金比例 {cash_ratio:.2%} 低于下限 {self.MIN_CASH_RATIO:.2%}，禁止买入',
            }

        return {'passed': True}
    
    def check_frequency(self, today_trades: int) -> Dict[str, Any]:
        """
        频率检查
        
        Args:
            today_trades: 今日交易次数
            
        Returns:
            Dict: 检查结果
        """
        if today_trades >= self.MAX_DAILY_TRADES:
            return {
                'passed': False,
                'reason': f'今日已交易 {today_trades} 次，达到上限 {self.MAX_DAILY_TRADES} 次',
            }
        
        return {'passed': True}
    
    def _save_validation(
        self,
        decision_id: str,
        action: str,
        stock_code: str,
        result: Dict[str, Any]
    ):
        """
        保存校验结果到数据库
        
        Args:
            decision_id: 决策 ID
            action: 操作类型
            stock_code: 股票代码
            result: 校验结果
        """
        if not self.db_manager:
            raise ValueError("数据库管理器未初始化")
        try:
            validation_data = {
                'validation_id': f'VAL_{decision_id}_{datetime.now().strftime("%Y%m%d%H%M%S")}',
                'decision_id': decision_id,
                'timestamp': datetime.now(),
                'stock_code': stock_code,
                'action': action,
                'passed': result['passed'],
                'stop_loss_check': result['stop_loss_check'],
                'position_check': result['position_check'],
                'cash_check': result['cash_check'],
                'frequency_check': result['frequency_check'],
                'reject_reason': result['reject_reason'],
                'forced_action': result['forced_action'],
            }
            
            self.db_manager.insert_validation(validation_data)
        except Exception as e:
            logger.error(f"保存风控校验结果失败：{e}")


def create_risk_validator(db_manager=None) -> RiskValidator:
    """
    创建风控校验器
    
    Args:
        db_manager: 数据库管理器实例
        
    Returns:
        RiskValidator 实例
    """
    return RiskValidator(db_manager)
