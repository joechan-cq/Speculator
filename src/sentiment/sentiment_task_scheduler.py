"""
情绪分析任务调度器（重构版 - SQLAlchemy ORM）
"""
from datetime import datetime, timedelta
from typing import List, Dict, Any
from sqlalchemy import or_
from celery import shared_task
from celery.utils.log import get_task_logger
import json

from src.sentiment.analyzer import SentimentAnalyzer
from src.storage.sqlalchemy_db import get_database
from src.storage.task import SentimentTaskConfig, News
from src.storage.redis_client import get_redis_client
from config import get_config
from src.monitor.logger import sentiment_logger

logger = get_task_logger(__name__)
config = get_config()

# Redis 连接（用于状态存储）
redis_client = get_redis_client(db=2)


def update_sentiment_task_status(task_id: int, status: str, **kwargs):
    """
    更新情绪分析任务状态到 Redis
    
    Args:
        task_id: 任务配置 ID
        status: 任务状态 (running/success/failed/pending)
        **kwargs: 额外状态数据
    """
    status_data = {
        'task_id': task_id,
        'task_type': 'sentiment',
        'status': status,
        'updated_at': datetime.now().isoformat(),
        **kwargs
    }
    
    # 使用统一的 key 格式
    redis_key = f"task:config:status:{task_id}"
    redis_client.setex(
        redis_key,
        3600,
        json.dumps(status_data, ensure_ascii=False, default=str)
    )
    
    # 发布状态更新事件
    redis_client.publish(
        'task_status_updates',
        json.dumps(status_data, ensure_ascii=False, default=str)
    )
    
    logger.info(f"情绪分析任务 {task_id} 状态更新：{status}")


def query_news_ids_for_analysis(time_range_hours: int = 24) -> List[int]:
    """
    查询待分析的新闻 ID 列表（使用 SQLAlchemy ORM）
    
    Args:
        time_range_hours: 时间范围（小时），0 表示不限
        
    Returns:
        list: 新闻 ID 列表
    """
    from sqlalchemy import and_
    
    db = get_database(config.database.path)
    
    with db.session_scope() as session:
        # 构建查询条件
        conditions = [
            or_(
                News.sentiment_label.is_(None),
                News.sentiment_label == ''
            )
        ]
        
        if time_range_hours and time_range_hours > 0:
            # 使用发布时间（publish_time）而不是入库时间（created_at）
            cutoff_time = datetime.now() - timedelta(hours=time_range_hours)
            conditions.append(News.publish_time >= cutoff_time)
        
        # 执行查询
        query = session.query(News.id).filter(and_(*conditions)).order_by(
            News.publish_time.desc()
        )
        
        results = query.all()
        news_ids = [row[0] for row in results]
    
    return news_ids


def execute_sentiment_analysis_core(
    task_name: str,
    news_ids: List[int],
    batch_size: int = 20
) -> Dict[str, Any]:
    """
    执行情绪分析核心逻辑（分批处理）
    
    Args:
        task_name: 任务名称
        news_ids: 待分析的新闻 ID 列表
        batch_size: 批次大小
        
    Returns:
        dict: 执行结果
    """
    try:
        sentiment_logger.info(f"[任务 {task_name}] 开始分析 {len(news_ids)} 条新闻的情绪，批次大小：{batch_size}")
        
        # 创建情绪分析器
        analyzer_config = {
            'api_key': config.llm.api_key,
            'model': config.llm.model,
            'base_url': config.llm.base_url
        }
        analyzer = SentimentAnalyzer.from_config(analyzer_config)
        
        # 分批处理
        total = len(news_ids)
        analyzed = 0
        failed = 0
        
        for i in range(0, total, batch_size):
            batch_news_ids = news_ids[i:i + batch_size]
            sentiment_logger.info(f"[任务 {task_name}] 处理批次 {i // batch_size + 1}/{(total + batch_size - 1) // batch_size}，共 {len(batch_news_ids)} 条新闻")
            
            # 加载当前批次的新闻对象
            news_items = _load_news_items(batch_news_ids)
            
            # 逐条分析并立即保存
            for news_item in news_items:
                try:
                    sentiment_logger.info(f"[任务 {task_name}] 分析进度：{analyzed + failed + 1}/{total}")
                    
                    # 分析单条新闻
                    result = analyzer.analyze(news_item)
                    
                    # 立即保存到数据库
                    _save_result_to_db(news_item.id, result)
                    analyzed += 1
                    
                except Exception as e:
                    sentiment_logger.error(f"分析或保存失败（新闻 ID: {news_item.id}）: {e}")
                    failed += 1
        
        return {
            'success': True,
            'total': total,
            'analyzed': analyzed,
            'failed': failed
        }
        
    except Exception as e:
        sentiment_logger.error(f"[任务 {task_name}] 情绪分析失败：{e}")
        return {
            'success': False,
            'error': str(e),
            'total': len(news_ids),
            'analyzed': 0,
            'failed': len(news_ids)
        }


def _load_news_items(news_ids: List[int]):
    """
    从数据库加载新闻对象（使用 SQLAlchemy ORM）
    
    Args:
        news_ids: 新闻 ID 列表
        
    Returns:
        list: 新闻对象列表
    """
    if not news_ids:
        return []
    
    db = get_database(config.database.path)
    
    with db.session_scope() as session:
        # 使用 ORM 查询新闻
        news_items = session.query(News).filter(News.id.in_(news_ids)).all()
        
        # 转换为简单对象
        result = []
        for news in news_items:
            news_obj = type('NewsItem', (), {
                'id': news.id,
                'title': news.title,
                'content': news.content or '',
                'source': news.source or '',
                'url': news.url or '',
                'publish_time': news.publish_time,
                'news_type': news.news_type,
                'target_code': news.target_code,
                'keywords': news.keywords.split(',') if news.keywords is not None else []
            })
            result.append(news_obj)
    
    return result


def _save_result_to_db(news_id: int, result):
    """
    保存分析结果到数据库（使用 SQLAlchemy ORM）
    
    Args:
        news_id: 新闻 ID
        result: 情绪分析结果
    """
    sentiment_logger.info(
        f"保存分析结果：新闻 ID={news_id}, "
        f"label={result.sentiment_label}, score={result.sentiment_score}, "
        f"importance={result.importance_score}"
    )
    
    db = get_database(config.database.path)
    
    with db.session_scope() as session:
        news = session.query(News).filter(News.id == news_id).first()
        
        if news:
            news.sentiment_label = result.sentiment_label
            news.sentiment_score = round(result.sentiment_score, 4)
            news.importance_score = round(result.importance_score, 4)
            news.keywords = ','.join(result.keywords) if result.keywords else ''  # type: ignore[assignment]
            news.updated_at = datetime.now()  # type: ignore[assignment]
            session.flush()
    
    sentiment_logger.info(f"保存分析结果成功：新闻 ID={news_id}")


def update_task_next_run_time(task_id: int, cron_expression: str):
    """
    更新任务下次执行时间
    
    Args:
        task_id: 任务 ID
        cron_expression: Cron 表达式
    """
    if not cron_expression:
        return
    
    try:
        from croniter import croniter
        cron = croniter(cron_expression, datetime.now())
        next_run_time = cron.get_next(datetime)
    except Exception as e:
        sentiment_logger.error(f"计算下次执行时间失败：{e}")
        return
    
    try:
        db = get_database(config.database.path)
        
        with db.session_scope() as session:
            task = session.query(SentimentTaskConfig).filter(
                SentimentTaskConfig.id == task_id
            ).first()
            
            if task:
                task.next_run = next_run_time  # type: ignore[assignment]
                task.last_run = datetime.now()  # type: ignore[assignment]
                session.flush()
                
                sentiment_logger.info(f"更新任务下次执行时间：ID={task_id}, next_run={next_run_time}")
    except Exception as e:
        sentiment_logger.error(f"更新任务下次执行时间失败：{e}")


@shared_task(bind=True, max_retries=0)
def execute_sentiment_task(
    self,
    task_id: int,
    task_name: str,
    time_range_hours: int = 24,
    batch_size: int = 20,
    cron_expression: str = ''
):
    """
    执行情绪分析任务（Celery 任务）
    
    Args:
        task_id: 任务配置 ID
        task_name: 任务名称
        time_range_hours: 时间范围（小时）
        batch_size: 批次大小
        cron_expression: Cron 表达式
    """
    try:
        sentiment_logger.info(f"开始执行情绪分析任务：{task_id} - {task_name}")
        
        # 更新任务状态为运行中（包含 celery_task_id）
        update_sentiment_task_status(
            task_id,
            'running',
            celery_task_id=self.request.id
        )
        
        # 查询待分析的新闻
        news_ids = query_news_ids_for_analysis(time_range_hours)
        
        if not news_ids:
            sentiment_logger.info(f"任务 {task_name}：没有待分析的新闻")
            update_sentiment_task_status(
                task_id,
                'success',
                total=0,
                analyzed=0,
                failed=0
            )
            update_task_next_run_time(task_id, cron_expression)
            
            return {
                'status': 'success',
                'task_id': task_id,
                'message': '没有待分析的新闻',
                'total': 0,
                'analyzed': 0,
                'failed': 0,
                'timestamp': datetime.now().isoformat()
            }
        
        sentiment_logger.info(f"任务 {task_name}：找到 {len(news_ids)} 条待分析新闻")
        
        # 执行分析
        result = execute_sentiment_analysis_core(
            task_name,
            news_ids,
            batch_size=batch_size
        )
        
        # 更新状态和统计
        if result.get('success'):
            update_sentiment_task_status(
                task_id,
                'success',
                total=result.get('total', 0),
                analyzed=result.get('analyzed', 0),
                failed=result.get('failed', 0)
            )
            
            sentiment_logger.info(
                f"任务 {task_name} 执行完成：总计 {result.get('total', 0)} 条，"
                f"成功 {result.get('analyzed', 0)} 条，失败 {result.get('failed', 0)} 条"
            )
        else:
            update_sentiment_task_status(
                task_id,
                'failed',
                error=result.get('error', '未知错误')
            )
        
        # 更新下次执行时间
        update_task_next_run_time(task_id, cron_expression)
        
        return {
            'status': 'success' if result.get('success') else 'failed',
            'task_id': task_id,
            'total': result.get('total', 0),
            'analyzed': result.get('analyzed', 0),
            'failed': result.get('failed', 0),
            'timestamp': datetime.now().isoformat()
        }
        
    except Exception as e:
        sentiment_logger.error(f"情绪分析任务失败：{task_id} - {str(e)}", exc_info=True)
        
        update_sentiment_task_status(task_id, 'failed', error=str(e))
        update_task_next_run_time(task_id, cron_expression)
        
        return {
            'status': 'failed',
            'task_id': task_id,
            'error': str(e),
            'timestamp': datetime.now().isoformat()
        }
