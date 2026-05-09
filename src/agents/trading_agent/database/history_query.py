# pyright: reportAttributeAccessIssue=false, reportOptionalMemberAccess=false
"""
交易历史记录查询
"""
from typing import List, Dict, Any
from datetime import datetime
from sqlalchemy import func, distinct, desc

from src.storage.sqlalchemy_db import SQLAlchemyDatabase
from .models import Decision, RiskValidation, KeyEvent


class HistoryQuery:
    """历史记录查询类"""
    
    def __init__(self, db_path: str = "data/trading_logs.sqlite"):
        """
        初始化历史记录查询
        
        Args:
            db_path: 数据库文件路径
        """
        self.db = SQLAlchemyDatabase(db_path)
    
    def get_recent_decisions(self, limit: int = 3) -> List[Dict[str, Any]]:
        """
        查询最近的决策记录
        
        Args:
            limit: 返回数量限制
            
        Returns:
            List[Dict]: 决策记录列表
        """
        try:
            with self.db.session_scope() as session:
                decisions = session.query(Decision).order_by(
                    desc(Decision.timestamp)
                ).limit(limit).all()
                
                return [d.to_dict() for d in decisions]
        except Exception as e:
            print(f"查询最近决策失败：{e}")
            return []
    
    def get_today_summary(self) -> Dict[str, Any]:
        """
        查询今日统计摘要
        
        Returns:
            Dict: 统计信息
        """
        try:
            with self.db.session_scope() as session:
                today = datetime.now().date()
                
                # 查询今日决策统计
                stats = session.query(
                    func.count(Decision.decision_id).label('total_count'),
                    func.sum(func.case((Decision.action == 'BUY', 1), else_=0)).label('buy_count'),
                    func.sum(func.case((Decision.action == 'SELL', 1), else_=0)).label('sell_count'),
                    func.sum(func.case((Decision.action == 'HOLD', 1), else_=0)).label('hold_count'),
                    func.avg(Decision.confidence).label('avg_confidence'),
                    func.avg(Decision.profit_loss).label('avg_profit_loss')
                ).filter(
                    func.date(Decision.timestamp) == today
                ).first()
                
                # 查询今日风控统计
                risk_stats = session.query(
                    func.count(RiskValidation.validation_id).label('total_validations'),
                    func.sum(func.case((RiskValidation.passed == 1, 1), else_=0)).label('passed_count'),
                    func.sum(func.case((RiskValidation.passed == 0, 1), else_=0)).label('rejected_count')
                ).join(
                    Decision, RiskValidation.decision_id == Decision.decision_id
                ).filter(
                    func.date(RiskValidation.timestamp) == today
                ).first()
                
                return {
                    'date': today.isoformat(),
                    'total_decisions': stats.total_count or 0,
                    'buy_count': stats.buy_count or 0,
                    'sell_count': stats.sell_count or 0,
                    'hold_count': stats.hold_count or 0,
                    'avg_confidence': float(stats.avg_confidence) if stats.avg_confidence else None,
                    'avg_profit_loss': float(stats.avg_profit_loss) if stats.avg_profit_loss else None,
                    'total_validations': risk_stats.total_validations or 0,
                    'passed_validations': risk_stats.passed_count or 0,
                    'rejected_validations': risk_stats.rejected_count or 0,
                }
        except Exception as e:
            print(f"查询今日统计失败：{e}")
            return {}
    
    def get_historical_stats(self) -> Dict[str, Any]:
        """
        查询历史表现统计
        
        Returns:
            Dict: 历史统计信息
        """
        try:
            with self.db.session_scope() as session:
                # 查询整体表现
                stats = session.query(
                    func.count(distinct(func.date(Decision.timestamp))).label('trading_days'),
                    func.count(Decision.decision_id).label('total_decisions'),
                    func.avg(Decision.profit_loss).label('avg_profit_loss'),
                    func.max(Decision.profit_loss).label('max_profit'),
                    func.min(Decision.profit_loss).label('min_loss'),
                    func.sum(func.case((Decision.profit_loss > 0, 1), else_=0)).label('win_count'),
                    func.sum(func.case((Decision.profit_loss <= 0, 1), else_=0)).label('loss_count')
                ).filter(
                    Decision.profit_loss != None
                ).first()
                
                # 计算胜率
                total_trades = (stats.win_count or 0) + (stats.loss_count or 0)
                win_rate = (stats.win_count or 0) / total_trades if total_trades > 0 else 0
                
                return {
                    'trading_days': stats.trading_days or 0,
                    'total_decisions': stats.total_decisions or 0,
                    'avg_profit_loss': float(stats.avg_profit_loss) if stats.avg_profit_loss else None,
                    'max_profit': float(stats.max_profit) if stats.max_profit else None,
                    'min_loss': float(stats.min_loss) if stats.min_loss else None,
                    'win_count': stats.win_count or 0,
                    'loss_count': stats.loss_count or 0,
                    'win_rate': win_rate,
                }
        except Exception as e:
            print(f"查询历史统计失败：{e}")
            return {}
    
    def get_key_events(self, limit: int = 10) -> List[Dict[str, Any]]:
        """
        查询关键事件
        
        Args:
            limit: 返回数量限制
            
        Returns:
            List[Dict]: 关键事件列表
        """
        try:
            with self.db.session_scope() as session:
                events = session.query(KeyEvent).order_by(
                    desc(KeyEvent.timestamp)
                ).limit(limit).all()
                
                return [e.to_dict() for e in events]
        except Exception as e:
            print(f"查询关键事件失败：{e}")
            return []
    
    def load_history_for_llm(self, recent_limit: int = 3, events_limit: int = 5) -> Dict[str, Any]:
        """
        加载历史记录供 LLM 使用
        
        Args:
            recent_limit: 最近决策数量
            events_limit: 关键事件数量
            
        Returns:
            Dict: LLM 上下文数据
        """
        try:
            # 查询最近决策
            recent_decisions = self.get_recent_decisions(recent_limit)
            
            # 查询今日统计
            today_summary = self.get_today_summary()
            
            # 查询历史表现
            historical_stats = self.get_historical_stats()
            
            # 查询关键事件
            key_events = self.get_key_events(events_limit)
            
            return {
                'recent_decisions': recent_decisions or [],
                'today_summary': today_summary or {},
                'historical_stats': historical_stats or {},
                'key_events': key_events or [],
            }
        except Exception as e:
            print(f"加载 LLM 历史记录失败：{e}")
            return {
                'recent_decisions': [],
                'today_summary': {},
                'historical_stats': {},
                'key_events': [],
            }
    
    def get_decisions_by_stock(self, stock_code: str, limit: int = 20) -> List[Dict[str, Any]]:
        """
        根据股票代码查询决策历史
        
        Args:
            stock_code: 股票代码
            limit: 返回数量限制
            
        Returns:
            List[Dict]: 决策记录列表
        """
        try:
            with self.db.session_scope() as session:
                decisions = session.query(Decision).filter(
                    Decision.stock_code == stock_code
                ).order_by(
                    desc(Decision.timestamp)
                ).limit(limit).all()
                
                return [d.to_dict() for d in decisions]
        except Exception as e:
            print(f"查询股票决策历史失败：{e}")
            return []
    
    def get_decisions_by_date_range(
        self,
        start_date: datetime,
        end_date: datetime
    ) -> List[Dict[str, Any]]:
        """
        根据日期范围查询决策
        
        Args:
            start_date: 开始日期
            end_date: 结束日期
            
        Returns:
            List[Dict]: 决策记录列表
        """
        try:
            with self.db.session_scope() as session:
                decisions = session.query(Decision).filter(
                    Decision.timestamp >= start_date,
                    Decision.timestamp <= end_date
                ).order_by(
                    desc(Decision.timestamp)
                ).all()
                
                return [d.to_dict() for d in decisions]
        except Exception as e:
            print(f"查询日期范围决策失败：{e}")
            return []
    
    def close(self):
        """关闭数据库连接"""
        self.db.close()
