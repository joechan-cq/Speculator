"""
情绪分析 Celery 任务
将情绪分析任务从 asyncio 迁移到 Celery，实现进程级隔离
"""
from datetime import datetime, timedelta
from typing import Dict, Any, List
from celery import shared_task
from celery.utils.log import get_task_logger
import redis
import json

from src.sentiment.analyzer import SentimentAnalyzer
from src.storage.database import Database
from config import get_config
from src.monitor.logger import sentiment_logger

logger = get_task_logger(__name__)
config = get_config()

# Redis 连接（用于状态存储）
redis_client = redis.Redis(
    host='localhost',
    port=config.ports.redis,
    db=2,
    decode_responses=True
)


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
    
    redis_key = f"task:status:{task_id}"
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


def query_news_for_analysis(task_id: int, time_range_hours: int = 24) -> List[int]:
    """
    查询待分析的新闻 ID 列表
    
    Args:
        task_id: 任务 ID
        time_range_hours: 时间范围（小时）
        
    Returns:
        list: 新闻 ID 列表
    """
    db = Database(config.database.path)
    
    query = """
        SELECT id FROM news
        WHERE (sentiment_label IS NULL OR sentiment_label = '')
    """
    params = {}
    
    if time_range_hours and time_range_hours > 0:
        cutoff_time = datetime.now() - timedelta(hours=time_range_hours)
        query += " AND created_at >= :cutoff_time"
        params['cutoff_time'] = cutoff_time.isoformat()
    
    query += " ORDER BY created_at DESC"
    
    cursor = db.execute(query, params)
    news_ids = [row[0] for row in cursor.fetchall()]
    db.close()
    
    return news_ids


def execute_sentiment_analysis_core(
    task_id: int,
    task_name: str,
    news_ids: List[int],
    batch_size: int = 20
) -> Dict[str, Any]:
    """
    执行情绪分析核心逻辑
    
    Args:
        task_id: 任务 ID
        task_name: 任务名称
        news_ids: 新闻 ID 列表
        batch_size: 批次大小
        
    Returns:
        dict: 执行结果
    """
    try:
        sentiment_logger.info(f"[任务 {task_name}] 开始分析 {len(news_ids)} 条新闻的情绪")
        
        # 创建情绪分析器
        analyzer_config = {
            'api_key': config.llm.api_key,
            'model': config.llm.model,
            'base_url': config.llm.base_url
        }
        analyzer = SentimentAnalyzer.from_config(analyzer_config)
        
        db = Database(config.database.path)
        
        # 加载新闻对象
        news_items = _load_news_items(db, news_ids)
        
        if not news_items:
            db.close()
            return {
                'success': True,
                'total': 0,
                'analyzed': 0,
                'failed': 0
            }
        
        # 逐条分析并立即保存
        total = len(news_items)
        analyzed = 0
        failed = 0
        
        for idx, news_item in enumerate(news_items, 1):
            try:
                sentiment_logger.info(f"[任务 {task_name}] 分析进度：{idx}/{total}")
                
                # 分析单条新闻
                result = analyzer.analyze(news_item)
                
                # 立即保存到数据库
                _save_result_to_db(db, news_item.id, result)
                analyzed += 1
                
            except Exception as e:
                sentiment_logger.error(f"分析或保存失败（新闻 ID: {news_item.id}）: {e}")
                failed += 1
        
        db.close()
        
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


def _load_news_items(db, news_ids: List[int]):
    """
    从数据库加载新闻对象
    
    Args:
        db: 数据库连接
        news_ids: 新闻 ID 列表
        
    Returns:
        list: 新闻对象列表
    """
    if not news_ids:
        return []
    
    placeholders = ','.join(['?' for _ in news_ids])
    query = f"""
        SELECT id, title, content, source, url, publish_time, 
               news_type, target_code, keywords
        FROM news
        WHERE id IN ({placeholders})
    """
    cursor = db.execute(query, tuple(news_ids))
    
    news_items = []
    for row in cursor.fetchall():
        news_items.append(type('NewsItem', (), {
            'id': row[0],
            'title': row[1],
            'content': row[2] or '',
            'source': row[3] or '',
            'url': row[4],
            'publish_time': row[5],
            'news_type': row[6],
            'target_code': row[7],
            'keywords': row[8].split(',') if row[8] else []
        })())
    
    return news_items


def _save_result_to_db(db, news_id: int, result):
    """
    保存分析结果到数据库
    
    Args:
        db: 数据库连接
        news_id: 新闻 ID
        result: 情绪分析结果
    """
    sentiment_logger.info(
        f"保存分析结果：新闻 ID={news_id}, "
        f"label={result.sentiment_label}, score={result.sentiment_score}, "
        f"importance={result.importance_score}"
    )
    
    update_sql = """
        UPDATE news SET 
            sentiment_label = :sentiment_label,
            sentiment_score = :sentiment_score,
            importance_score = :importance_score,
            keywords = :keywords,
            updated_at = CURRENT_TIMESTAMP
        WHERE id = :news_id
    """
    
    cursor = db.execute(
        update_sql,
        {
            'sentiment_label': result.sentiment_label,
            'sentiment_score': round(result.sentiment_score, 4),
            'importance_score': round(result.importance_score, 4),
            'keywords': ','.join(result.keywords) if result.keywords else None,
            'news_id': news_id
        }
    )
    
    if cursor.rowcount == 0:
        sentiment_logger.warning(f"保存分析结果：新闻 ID={news_id} 未找到匹配的记录")
    else:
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
        db = Database(config.database.path)
        update_sql = """
            UPDATE sentiment_task_config
            SET next_run = :next_run,
                last_run = :last_run
            WHERE id = :id
        """
        db.execute(update_sql, {
            'next_run': next_run_time.isoformat(),
            'last_run': datetime.now().isoformat(),
            'id': task_id
        })
        db.close()
    except Exception as e:
        sentiment_logger.error(f"更新任务下次执行时间失败：{e}")


@shared_task(bind=True, max_retries=0)
def execute_sentiment_task(
    self,
    task_id: int,
    task_name: str,
    time_range_hours: int = 24,
    batch_size: int = 20,
    cron_expression: str = None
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
        news_ids = query_news_for_analysis(task_id, time_range_hours)
        
        if not news_ids:
            sentiment_logger.info(f"任务 {task_name}：没有待分析的新闻")
            update_sentiment_task_status(
                task_id,
                'success',
                total=0,
                analyzed=0,
                failed=0
            )
            update_task_next_run_time(task_id, schedule_interval)
            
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
            task_id,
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
        update_task_next_run_time(task_id, schedule_interval)
        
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
        update_task_next_run_time(task_id, schedule_interval)
        
        return {
            'status': 'failed',
            'task_id': task_id,
            'error': str(e),
            'timestamp': datetime.now().isoformat()
        }
