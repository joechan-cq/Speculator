"""
情绪分析 API 路由（重构版 - SQLAlchemy ORM）
"""
import asyncio
from fastapi import APIRouter, HTTPException, Query
from typing import List, Optional
from pydantic import BaseModel, Field
from sqlalchemy import func
from datetime import datetime, timedelta

from src.sentiment.sentiment_task_scheduler import execute_sentiment_analysis_core
from src.storage.sqlalchemy_db import get_database
from src.storage.task import News
from config import get_config
from src.monitor.logger import services_logger

config = get_config()
router = APIRouter(prefix="/sentiment", tags=["情绪分析"])


class SentimentAnalyzeRequest(BaseModel):
    """情绪分析请求"""
    news_ids: List[int] = Field(..., description="待分析的新闻 ID 列表")
    batch_size: int = Field(10, description="每批处理数量", ge=1, le=50)


class SentimentAnalyzeLatestRequest(BaseModel):
    """分析最新新闻请求"""
    hours: int = Field(24, description="分析最近多少小时内的新闻", ge=1, le=720)
    batch_size: int = Field(10, description="每批处理数量", ge=1, le=50)
    news_type: Optional[str] = Field(None, description="新闻类型（stock/sector/market）")


class SentimentRetryRequest(BaseModel):
    """重试失败分析请求"""
    limit: int = Field(100, description="最多重试多少条", ge=1, le=1000)


@router.post("/analyze")
async def analyze_sentiment(request: SentimentAnalyzeRequest):
    """
    批量分析新闻情绪（同步执行，适用于少量新闻）
    
    Args:
        request: 分析请求
        
    Returns:
        Dict: 分析结果统计
    """
    services_logger.info(f"收到情绪分析请求：{len(request.news_ids)} 条新闻")
    
    try:
        result = await asyncio.to_thread(
            execute_sentiment_analysis_core,
            'API 手动分析',
            request.news_ids,
            request.batch_size
        )
        
        return {
            'success': result.get('success', False),
            'message': result.get('message', '分析完成'),
            'total': result.get('total', len(request.news_ids)),
            'analyzed': result.get('analyzed', 0),
            'failed': result.get('failed', 0)
        }
        
    except Exception as e:
        services_logger.error(f"情绪分析失败：{e}")
        raise HTTPException(status_code=500, detail=f"分析失败：{str(e)}")


@router.post("/analyze/latest")
async def analyze_latest_sentiment(request: SentimentAnalyzeLatestRequest):
    """
    分析最近 N 小时内的新闻情绪
    
    Args:
        request: 分析请求
        
    Returns:
        Dict: 分析结果统计
    """
    services_logger.info(f"收到分析最新新闻请求：最近 {request.hours} 小时")
    
    try:
        # 查询待分析的新闻（DB 查询，扔到线程池避免阻塞事件循环）
        from src.sentiment.sentiment_task_scheduler import query_news_ids_for_analysis
        news_ids = await asyncio.to_thread(query_news_ids_for_analysis, request.hours)

        if not news_ids:
            return {
                'success': True,
                'message': '没有待分析的新闻',
                'hours': request.hours,
                'total': 0,
                'analyzed': 0,
                'failed': 0
            }

        result = await asyncio.to_thread(
            execute_sentiment_analysis_core,
            '分析最新新闻',
            news_ids,
            request.batch_size
        )
        
        return {
            'success': result.get('success', False),
            'message': result.get('message', '分析完成'),
            'hours': request.hours,
            'total': result.get('total', 0),
            'analyzed': result.get('analyzed', 0),
            'failed': result.get('failed', 0)
        }
        
    except Exception as e:
        services_logger.error(f"分析最新新闻失败：{e}")
        raise HTTPException(status_code=500, detail=f"分析失败：{str(e)}")


@router.post("/retry")
async def retry_failed_sentiment(request: SentimentRetryRequest):
    """
    重试分析失败的情绪分析
    
    Args:
        request: 重试请求
        
    Returns:
        Dict: 重试结果统计
    """
    services_logger.info(f"收到重试失败分析请求：最多 {request.limit} 条")
    
    try:
        # TODO: 需要实现失败重试逻辑
        # 当前简化处理：直接返回成功
        return {
            'success': True,
            'message': '重试功能待实现',
            'limit': request.limit
        }
        
    except Exception as e:
        services_logger.error(f"重试失败：{e}")
        raise HTTPException(status_code=500, detail=f"重试失败：{str(e)}")


@router.get("/stats")
async def get_sentiment_stats(
    news_type: Optional[str] = Query(None, description="新闻类型"),
    days: int = Query(7, description="统计最近多少天", ge=1, le=30)
):
    """
    获取情绪分析统计信息（使用 SQLAlchemy ORM）
    
    Args:
        news_type: 新闻类型
        days: 统计最近多少天
        
    Returns:
        Dict: 统计信息
    """
    try:
        db = get_database(config.database.path)
        
        cutoff_date = datetime.now() - timedelta(days=days)
        
        with db.session_scope() as session:
            # 构建查询条件
            query = session.query(
                News.sentiment_label,
                func.count(News.id).label('count'),
                func.avg(News.sentiment_score).label('avg_score'),
                func.avg(News.importance_score).label('avg_importance')
            ).filter(
                News.created_at >= cutoff_date,
                News.sentiment_label.isnot(None)
            )
            
            # 添加新闻类型筛选
            if news_type:
                query = query.filter(News.news_type == news_type)
            
            # 按情绪标签分组
            query = query.group_by(News.sentiment_label)
            
            results = query.all()
            
            # 构建统计信息
            total_count = sum(r.count for r in results)  # type: ignore[misc]
            stats = {
                'total': total_count,
                'by_label': {},
                'overall_avg_sentiment': 0.0,
                'overall_avg_importance': 0.0,
                'period_days': days
            }
            
            # 计算总体平均
            total_weighted_sentiment = 0.0
            total_weighted_importance = 0.0
            
            for row in results:
                stats['by_label'][str(row.sentiment_label)] = {
                    'count': row.count,
                    'avg_sentiment_score': float(row.avg_score) if row.avg_score else 0.0,
                    'avg_importance_score': float(row.avg_importance) if row.avg_importance else 0.0
                }
                
                if row.avg_score is not None:
                    total_weighted_sentiment += float(row.avg_score) * row.count  # type: ignore[operator]
                if row.avg_importance is not None:
                    total_weighted_importance += float(row.avg_importance) * row.count  # type: ignore[operator]
            
            if stats['total'] > 0:
                stats['overall_avg_sentiment'] = round(
                    total_weighted_sentiment / stats['total'], 4
                )
                stats['overall_avg_importance'] = round(
                    total_weighted_importance / stats['total'], 4
                )
            
            return stats
        
    except Exception as e:
        services_logger.error(f"获取情绪统计失败：{e}")
        raise HTTPException(status_code=500, detail=f"获取统计失败：{str(e)}")


@router.get("/news/{news_id}")
async def get_news_sentiment(news_id: int):
    """
    获取单条新闻的情绪分析结果（使用 SQLAlchemy ORM）
    
    Args:
        news_id: 新闻 ID
        
    Returns:
        Dict: 情绪分析结果
    """
    try:
        db = get_database(config.database.path)
        
        with db.session_scope() as session:
            news = session.query(News).filter(News.id == news_id).first()
            
            if not news:
                raise HTTPException(status_code=404, detail="新闻不存在")
            
            # 检查是否已分析
            sentiment_label_value = str(news.sentiment_label) if news.sentiment_label is not None else ''
            if sentiment_label_value == '':
                return {
                    'success': False,
                    'message': '该新闻尚未进行情绪分析',
                    'news_id': news_id
                }
            
            return {
                'success': True,
                'news_id': news_id,
                'title': news.title,
                'sentiment': {
                    'label': news.sentiment_label,
                    'score': news.sentiment_score,
                    'importance': news.importance_score,
                    'keywords': news.keywords.split(',') if news.keywords is not None else []
                }
            }
        
    except HTTPException:
        raise
    except Exception as e:
        services_logger.error(f"获取新闻情绪分析结果失败：{e}")
        raise HTTPException(status_code=500, detail=f"获取结果失败：{str(e)}")


@router.get("/task/status/{task_id}")
async def get_task_status(task_id: str):
    """
    查询情绪分析任务状态
    
    Args:
        task_id: 任务 ID
        
    Returns:
        Dict: 任务状态
    """
    try:
        from celery.result import AsyncResult
        from services.celery_config import celery_app
        
        task_result = AsyncResult(task_id, app=celery_app)
        
        return {
            'task_id': task_id,
            'status': task_result.status,
            'ready': task_result.ready(),
            'result': task_result.result if task_result.ready() else None
        }
        
    except Exception as e:
        services_logger.error(f"查询任务状态失败：{e}")
        raise HTTPException(status_code=500, detail=f"查询状态失败：{str(e)}")
