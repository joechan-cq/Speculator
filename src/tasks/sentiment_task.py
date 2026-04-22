"""
情绪分析任务实现
"""
from datetime import datetime, timedelta
from typing import Dict, Any, List
from src.tasks.base_task import BaseTask, TaskType, TaskStatus
from src.sentiment.analyzer import SentimentAnalyzer
from src.storage.database import Database
from config import get_config
from src.monitor.logger import services_logger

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
        self.schedule_interval = config_data.get('schedule_interval', 0)  # 调度间隔（小时），0 表示手动执行
        
        # 设置下次执行时间
        if self.schedule_interval and self.schedule_interval > 0:
            self.next_run_time = datetime.now() + timedelta(hours=self.schedule_interval)
    
    async def execute(self) -> Dict[str, Any]:
        """
        执行情绪分析任务
        
        Returns:
            dict: 执行结果统计
        """
        services_logger.info(f"开始执行情绪分析任务：{self.name} (ID: {self.task_id})")
        
        # 更新状态为运行中
        self.update_status(TaskStatus.RUNNING)
        self.last_run_time = datetime.now()
        
        try:
            # 查询待分析的新闻
            news_ids = self._query_news_for_analysis()
            
            if not news_ids:
                services_logger.info(f"任务 {self.name}：没有待分析的新闻")
                self.update_status(TaskStatus.SUCCESS, total=0, analyzed=0, failed=0)
                self.total_runs += 1
                return {
                    'success': True,
                    'message': '没有待分析的新闻',
                    'total': 0,
                    'analyzed': 0,
                    'failed': 0
                }
            
            services_logger.info(f"任务 {self.name}：找到 {len(news_ids)} 条待分析新闻")
            
            # 执行分析
            result = self._execute_sentiment_analysis(news_ids)
            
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
                
                services_logger.info(
                    f"任务 {self.name} 执行完成：总计 {result.get('total', 0)} 条，"
                    f"成功 {result.get('analyzed', 0)} 条，失败 {result.get('failed', 0)} 条"
                )
            else:
                self.update_status(
                    TaskStatus.FAILED,
                    error=result.get('error', '未知错误')
                )
            
            return result
            
        except Exception as e:
            services_logger.error(f"任务 {self.name} 执行失败：{e}")
            self.update_status(TaskStatus.FAILED, error=str(e))
            return {
                'success': False,
                'error': str(e)
            }
    
    def _query_news_for_analysis(self) -> List[int]:
        """
        查询待分析的新闻 ID 列表
        
        Returns:
            list: 新闻 ID 列表
        """
        db = Database(config.database.path)
        
        # 构建查询条件 - 固定查询未分析的新闻
        query = """
            SELECT id FROM news
            WHERE (sentiment_label IS NULL OR sentiment_label = '')
        """
        params = {}
        
        # 时间范围
        if self.time_range_hours and self.time_range_hours > 0:
            cutoff_time = datetime.now() - timedelta(hours=self.time_range_hours)
            query += " AND created_at >= :cutoff_time"
            params['cutoff_time'] = cutoff_time.isoformat()
        
        query += " ORDER BY created_at DESC"
        
        cursor = db.execute(query, params)
        return [row[0] for row in cursor.fetchall()]
    
    def _execute_sentiment_analysis(self, news_ids: List[int]) -> Dict[str, Any]:
        """
        执行情绪分析
        
        Args:
            news_ids: 新闻 ID 列表
            
        Returns:
            dict: 执行结果
        """
        try:
            services_logger.info(f"开始分析 {len(news_ids)} 条新闻的情绪")
            
            # 创建情绪分析器
            analyzer_config = {
                'api_key': config.llm.api_key,
                'model': config.llm.model,
                'base_url': config.llm.base_url
            }
            analyzer = SentimentAnalyzer.from_config(analyzer_config)
            
            db = Database(config.database.path)
            
            # 加载新闻对象
            news_items = self._load_news_items(db, news_ids)
            
            if not news_items:
                return {
                    'success': True,
                    'total': 0,
                    'analyzed': 0,
                    'failed': 0
                }
            
            # 批量分析
            results = analyzer.batch_analyze(news_items, batch_size=self.batch_size)
            
            # 保存结果
            total = len(news_items)
            analyzed = 0
            failed = 0
            
            for news_item, result in zip(news_items, results):
                try:
                    self._save_result_to_db(db, news_item.id, result)
                    analyzed += 1
                except Exception as e:
                    services_logger.error(f"保存分析结果失败（新闻 ID: {news_item.id}）: {e}")
                    failed += 1
            
            db.close()
            
            return {
                'success': True,
                'total': total,
                'analyzed': analyzed,
                'failed': failed
            }
            
        except Exception as e:
            services_logger.error(f"情绪分析任务失败：{e}")
            return {
                'success': False,
                'error': str(e),
                'total': len(news_ids),
                'analyzed': 0,
                'failed': len(news_ids)
            }
    
    def _load_news_items(self, db, news_ids: List[int]):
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
        
        query = """
            SELECT id, title, content, source, url, publish_time, 
                   news_type, target_code, keywords
            FROM news
            WHERE id IN :news_ids
        """
        cursor = db.execute(query, {'news_ids': tuple(news_ids)})
        
        # 转换为简单对象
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
    
    def _save_result_to_db(self, db, news_id: int, result):
        """
        保存分析结果到数据库
        
        Args:
            db: 数据库连接
            news_id: 新闻 ID
            result: 情绪分析结果
        """
        from src.sentiment.models import SentimentResult
        
        update_sql = """
            UPDATE news SET 
                sentiment_label = :sentiment_label,
                sentiment_score = :sentiment_score,
                importance_score = :importance_score,
                keywords = :keywords,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = :news_id
        """
        
        db.execute(
            update_sql,
            {
                'sentiment_label': result.sentiment_label,
                'sentiment_score': round(result.sentiment_score, 4),
                'importance_score': round(result.importance_score, 4),
                'keywords': ','.join(result.keywords) if result.keywords else None,
                'news_id': news_id
            }
        )
        db.commit()
    
    def calculate_next_run_time(self) -> datetime:
        """计算下次运行时间（如果是定时任务）"""
        # 目前只支持手动执行，定时任务逻辑可以在未来扩展
        return None
