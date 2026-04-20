"""
任务初始化服务
在 API 启动时加载所有启用的任务
"""
from src.services.tasks.news_task import create_news_task_from_config
from src.collector.task_config_service import TaskConfigService
from src.services.tasks.registry import task_registry
import logging

logger = logging.getLogger(__name__)


def initialize_tasks():
    """
    初始化所有任务
    从数据库加载所有启用的任务配置，创建任务实例并注册
    """
    print("📋 开始初始化任务...")
    try:
        with TaskConfigService() as service:
            # 获取所有启用的任务
            tasks = service.list_tasks(enabled_only=True)
            print(f"📋 找到 {len(tasks)} 个启用的任务配置")
            
            count = 0
            for task_data in tasks:
                try:
                    # 创建新闻采集任务
                    task = create_news_task_from_config(task_data['id'])
                    count += 1
                    print(f"✅ 已加载任务：{task.name} (ID: {task.task_id})")
                except Exception as e:
                    print(f"❌ 加载任务 {task_data['id']} 失败：{e}")
                    import traceback
                    traceback.print_exc()
            
            print(f"📋 任务初始化完成，共加载 {count} 个任务")
            
    except Exception as e:
        print(f"❌ 任务初始化失败：{e}")
        import traceback
        traceback.print_exc()


def calculate_next_run_time(interval: int) -> str:
    """
    计算下次执行时间
    
    Args:
        interval: 间隔秒数
        
    Returns:
        str: ISO 格式的时间字符串
    """
    from datetime import datetime, timedelta
    next_run = datetime.now() + timedelta(seconds=interval)
    return next_run.isoformat()
