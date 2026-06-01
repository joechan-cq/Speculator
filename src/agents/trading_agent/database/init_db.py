"""
数据库初始化脚本
"""
import sys
from pathlib import Path

# 添加项目根目录到 Python 路径
project_root = Path(__file__).parent.parent.parent.parent.parent
sys.path.insert(0, str(project_root))

from src.storage.sqlalchemy_db import SQLAlchemyDatabase


def init_database(db_path: str = "data/trading_agent.sqlite") -> bool:
    """
    初始化数据库表结构
    
    Args:
        db_path: 数据库文件路径
        
    Returns:
        bool: 是否成功初始化
    """
    try:
        print(f"开始初始化数据库：{db_path}")
        
        # 确保数据目录存在
        db_file = Path(db_path)
        db_file.parent.mkdir(parents=True, exist_ok=True)
        
        # 创建数据库实例
        db = SQLAlchemyDatabase(db_path)
        
        # 初始化表结构
        db.init_tables()
        
        print(f"数据库初始化成功：{db_path}")
        print("创建的数据表:")
        print("  - decisions (交易决策表)")
        print("  - risk_validations (风控校验表)")
        print("  - order_statuses (订单状态表)")
        print("  - pnl_snapshots (盈亏快照表)")
        print("  - pnl_positions (持仓盈亏明细表)")
        print("  - key_events (关键事件表)")
        print("  - wakeup_tasks (唤醒任务表)")
        
        return True
    except Exception as e:
        print(f"数据库初始化失败：{e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    # 默认初始化
    success = init_database()
    sys.exit(0 if success else 1)
