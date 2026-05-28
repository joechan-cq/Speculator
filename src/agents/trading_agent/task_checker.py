"""
唤醒任务调度器启动脚本
"""
import asyncio
import logging
from datetime import datetime, timedelta
import time
import argparse
from typing import Optional

from .database import TradingDBManager
from .database.schedule_models import WakeupTask
from .trading_agent import TradingAgent


def check_and_execute_pending_tasks(db_path: str = "data/trading_logs.sqlite", llm_client=None):
    """
    检查并执行待执行的唤醒任务
    """
    # 创建数据库会话
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy import create_engine
    
    engine = create_engine(f"sqlite:///{db_path}")
    SessionLocal = sessionmaker(bind=engine)
    
    with SessionLocal() as session:
        # 查询当前时间之前的所有待执行任务
        now = datetime.now()
        pending_tasks = session.query(WakeupTask).filter(
            WakeupTask.status == 'pending',
            WakeupTask.scheduled_time <= now
        ).all()
        
        for task in pending_tasks:
            print(f"执行唤醒任务: {task.task_id}, 标的: {task.symbol}")
            
            try:
                # 更新任务状态为执行中
                task.status = 'executed'  # type: ignore
                session.commit()
                
                # 创建新的交易代理实例并启动分析
                agent = TradingAgent(llm_client=llm_client)
                
                # 启动交易分析
                import asyncio
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                
                async def run_agent():
                    async for event in agent.analyze_and_trade(symbol=task.symbol):  # type: ignore
                        print(f"Wakeup task {task.task_id} event: {event}")
                
                loop.run_until_complete(run_agent())
                loop.close()
                
                print(f"唤醒任务执行完成: {task.task_id}")
                
            except Exception as e:
                print(f"唤醒任务执行失败: {task.task_id}, 错误: {e}")
                
                # 更新任务状态为失败
                task.status = 'failed'  # type: ignore
                session.commit()


def main():
    parser = argparse.ArgumentParser(description='唤醒任务调度器')
    parser.add_argument('--interval', type=int, default=60, help='检查间隔（秒）')
    parser.add_argument('--db-path', type=str, default='data/trading_logs.sqlite', help='数据库路径')
    
    args = parser.parse_args()
    
    print(f"启动唤醒任务调度器，检查间隔: {args.interval}秒")
    
    try:
        while True:
            print(f"[{datetime.now()}] 检查待执行的唤醒任务...")
            check_and_execute_pending_tasks(args.db_path)
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print("\n调度器已停止")


if __name__ == "__main__":
    main()