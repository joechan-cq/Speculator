"""
情绪分析任务实现（重构版 - SQLAlchemy ORM）
"""
from datetime import datetime, timedelta
from typing import Dict, Any, List
from sqlalchemy import and_, or_
from src.tasks.base_task import BaseTask, TaskType, TaskStatus
from src.sentiment.analyzer import SentimentAnalyzer
from src.storage.sqlalchemy_db import get_database
from config import get_config
from src.monitor.logger import sentiment_logger

config = get_config()


class SentimentAnalysisTask(BaseTask):
    """情绪分析任务"""
    
    def __init__(self, task_id: int, name: str, config_data: Dict[str, Any], enabled: bool = True):
        super().__init__(
            task_id=task_id,
            name=name,
            task_type=TaskType.SENTIMENT,
            config=config_data,
            enabled=enabled
        )
        
        # 任务特定配置
        self.time_range_hours = config_data.get('time_range_hours', 24)
        self.batch_size = config_data.get('batch_size', 20)
        self.cron_expression = config_data.get('cron_expression')  # Cron 表达式
        
        # 设置下次执行时间
        if self.cron_expression:
            # 如果数据库中有 next_run，则使用它；否则根据 cron 计算
            next_run = config_data.get('next_run')
            if next_run:
                try:
                    next_run_time = datetime.fromisoformat(next_run)
                    # 如果 next_run 是过去的时间，说明是系统重启，重新计算
                    if next_run_time <= datetime.now():
                        self.next_run = self.calculate_next_run_time()
                    else:
                        self.next_run = next_run_time
                except:
                    self.next_run = self.calculate_next_run_time()
            else:
                self.next_run = self.calculate_next_run_time()
    
    async def execute(self) -> Dict[str, Any]:
        """
        执行情绪分析任务
        
        Returns:
            dict: 执行结果统计
        """
        sentiment_logger.info(f"开始执行情绪分析任务：{self.name} (ID: {self.task_id})")
        
        # 重置取消标志
        self.reset_cancel_flag()
        
        # 更新状态为运行中
        self.update_status(TaskStatus.RUNNING)
        self.last_run_time = datetime.now()
        
        try:
            # 查询待分析的新闻
            news_ids = self.query_news_ids_for_analysis()
            
            # 检查是否被取消
            if self.is_cancelled():
                sentiment_logger.info(f"任务 {self.name} 已被取消")
                self.update_status(TaskStatus.PENDING)
                return {
                    'success': False,
                    'message': '任务已取消',
                    'total': 0,
                    'analyzed': 0,
                    'failed': 0
                }
            
            if not news_ids:
                sentiment_logger.info(f"任务 {self.name}：没有待分析的新闻")
                self.update_status(TaskStatus.SUCCESS, total=0, analyzed=0, failed=0)
                self.total_runs += 1
                
                # 更新下次执行时间
                self._update_next_run_time()
                
                return {
                    'success': True,
                    'message': '没有待分析的新闻',
                    'total': 0,
                    'analyzed': 0,
                    'failed': 0
                }
            
            sentiment_logger.info(f"任务 {self.name}：找到 {len(news_ids)} 条待分析新闻")
            
            # 执行分析（使用 to_thread 避免阻塞事件循环）
            import asyncio
            result = await asyncio.to_thread(self._execute_sentiment_analysis, news_ids)
            
            # 检查是否被取消
            if self.is_cancelled():
                sentiment_logger.info(f"任务 {self.name} 在执行过程中被取消")
                self.update_status(TaskStatus.PENDING)
                return {
                    'success': False,
                    'message': '任务已取消',
                    'total': result.get('total', 0),
                    'analyzed': result.get('analyzed', 0),
                    'failed': result.get('failed', 0)
                }
            
            # 更新状态
            if result.get('success'):
                self.update_status(
                    TaskStatus.SUCCESS,
                    total=result.get('total', 0),
                    analyzed=result.get('analyzed', 0),
                    failed=result.get('failed', 0)
                )
                self.total_runs += 1
                self.success_runs += 1
                
                # 更新下次执行时间
                self._update_next_run_time()
                
                sentiment_logger.info(
                    f"任务 {self.name} 执行完成：总计 {result.get('total', 0)} 条，"
                    f"成功 {result.get('analyzed', 0)} 条，失败 {result.get('failed', 0)} 条"
                )
            else:
                self.update_status(
                    TaskStatus.FAILED,
                    error=result.get('error', '未知错误')
                )
                
                # 即使失败也更新下次执行时间
                self._update_next_run_time()
            
            return result
            
        except Exception as e:
            sentiment_logger.error(f"任务 {self.name} 执行失败：{e}")
            self.update_status(TaskStatus.FAILED, error=str(e))
            
            # 即使异常也更新下次执行时间
            self._update_next_run_time()
            
            return {
                'success': False,
                'error': str(e)
            }
    
    def query_news_ids_for_analysis(self) -> List[int]:
        """
        查询待分析的新闻 ID 列表（使用 SQLAlchemy ORM）
        
        Returns:
            list: 新闻 ID 列表
        """
        db = get_database(config.database.path)
        
        with db.session_scope() as session:
            from src.storage.task import News
            
            # 构建查询条件 - 固定查询未分析的新闻
            conditions = [
                or_(
                    News.sentiment_label.is_(None),
                    News.sentiment_label == ''
                )
            ]
            
            # 时间范围（按新闻发布时间，而非入库时间）
            if self.time_range_hours and self.time_range_hours > 0:
                cutoff_time = datetime.now() - timedelta(hours=self.time_range_hours)
                conditions.append(News.publish_time >= cutoff_time)

            # 执行查询
            query = session.query(News.id).filter(and_(*conditions)).order_by(
                News.publish_time.desc()
            )
            
            results = query.all()
            return [row[0] for row in results]
    
    def _execute_sentiment_analysis(self, news_ids: List[int]) -> Dict[str, Any]:
        """
        执行情绪分析
        
        Args:
            news_ids: 新闻 ID 列表
            
        Returns:
            dict: 执行结果
        """
        try:
            sentiment_logger.debug(f"开始分析 {len(news_ids)} 条新闻的情绪")
            
            # 创建情绪分析器
            analyzer_config = {
                'api_key': config.llm.api_key,
                'model': config.llm.model,
                'base_url': config.llm.base_url
            }
            analyzer = SentimentAnalyzer.from_config(analyzer_config)
            
            # 加载新闻对象
            news_items = self._load_news_items(news_ids)
            
            if not news_items:
                return {
                    'success': True,
                    'total': 0,
                    'analyzed': 0,
                    'failed': 0
                }
            
            # 批量分析
            results = analyzer.batch_analyze(news_items, batch_size=self.batch_size)
            
            # 检查是否被取消
            if self.is_cancelled():
                sentiment_logger.info(f"任务 {self.name} 在分析过程中被取消")
                return {
                    'success': False,
                    'message': '任务已取消',
                    'total': len(news_items),
                    'analyzed': 0,
                    'failed': len(news_items)
                }
            
            # 保存结果
            total = len(news_items)
            analyzed = 0
            failed = total - len(results)
            
            for news_item, result in results:
                # 检查是否被取消
                if self.is_cancelled():
                    sentiment_logger.info(f"任务 {self.name} 在保存结果时被取消")
                    return {
                        'success': False,
                        'message': '任务已取消',
                        'total': total,
                        'analyzed': analyzed,
                        'failed': failed
                    }
                
                try:
                    self._save_result_to_db(news_item.id, result)
                    analyzed += 1
                except Exception as e:
                    sentiment_logger.error(f"保存分析结果失败（新闻 ID: {news_item.id}）: {e}")
                    failed += 1
            
            return {
                'success': True,
                'total': total,
                'analyzed': analyzed,
                'failed': failed
            }
            
        except Exception as e:
            sentiment_logger.error(f"情绪分析任务失败：{e}")
            return {
                'success': False,
                'error': str(e),
                'total': len(news_ids),
                'analyzed': 0,
                'failed': len(news_ids)
            }
    
    def _load_news_items(self, news_ids: List[int]):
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
            from src.storage.task import News
            
            # 使用 ORM 查询
            news_items_db = session.query(News).filter(
                News.id.in_(news_ids)
            ).all()
            
            # 转换为简单对象
            news_items = []
            for news in news_items_db:
                # 处理 keywords 字段（SQLAlchemy Column[str] 类型）
                keywords_val = news.keywords
                keywords_list = keywords_val.split(',') if keywords_val is not None else []
                
                news_items.append(type('NewsItem', (), {
                    'id': news.id,
                    'title': news.title,
                    'content': news.content or '',
                    'source': news.source or '',
                    'url': news.url,
                    'publish_time': news.publish_time,
                    'news_type': news.news_type,
                    'target_code': news.target_code,
                    'keywords': keywords_list
                })())
        
        return news_items
    
    def _save_result_to_db(self, news_id: int, result):
        """
        保存分析结果到数据库（使用 SQLAlchemy ORM）
        
        Args:
            news_id: 新闻 ID
            result: 情绪分析结果
        """
        db = get_database(config.database.path)
        
        with db.session_scope() as session:
            from src.storage.task import News
            
            news = session.query(News).filter(News.id == news_id).first()
            
            if news:
                news.sentiment_label = result.sentiment_label
                news.sentiment_score = round(result.sentiment_score, 4)
                news.importance_score = round(result.importance_score, 4)
                news.keywords = ','.join(result.keywords) if result.keywords else ''  # type: ignore[assignment]
                news.updated_at = datetime.now()  # type: ignore[assignment]
                session.flush()
    
    def _update_next_run_time(self):
        """更新下次执行时间并持久化到数据库"""
        if self.cron_expression:
            self.next_run = self.calculate_next_run_time()
            
            # 同步到数据库
            db = get_database(config.database.path)
            from src.storage.task import SentimentTaskConfig
            with db.session_scope() as session:
                db_task = session.query(SentimentTaskConfig).filter(
                    SentimentTaskConfig.id == self.task_id
                ).first()
                if db_task is not None:
                    db_task.next_run = self.next_run  # type: ignore[assignment]
                    db_task.last_run = self.last_run_time  # type: ignore[assignment]
                    db_task.total_runs = self.total_runs  # type: ignore[assignment]
                    db_task.success_runs = self.success_runs  # type: ignore[assignment]
                    db_task.failed_runs = self.failed_runs  # type: ignore[assignment]
                    db_task.total_analyzed = self.total_analyzed if hasattr(self, 'total_analyzed') else 0  # type: ignore[assignment]
