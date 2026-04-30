"""
情绪分析任务服务
"""
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
from sqlalchemy import func, or_
from src.storage.sqlalchemy_db import SQLAlchemyDatabase
from src.storage.task import SentimentTaskConfig, SentimentTaskLog
from src.monitor.logger import get_services_logger
from config import get_config

logger = get_services_logger()
config = get_config()


class SentimentTaskService:
    """情绪分析任务服务"""
    
    def __init__(self):
        self.db_path = config.database.path
    
    def get_task_configs(
        self,
        enabled: Optional[bool] = None,
        task_type: Optional[str] = None,
        page: int = 1,
        page_size: int = 20
    ) -> Dict[str, Any]:
        """
        获取任务配置列表
        
        Args:
            enabled: 筛选启用/禁用状态
            task_type: 任务类型
            page: 页码
            page_size: 每页数量
            
        Returns:
            dict: {data: [...], total: int}
        """
        db = SQLAlchemyDatabase(self.db_path)
        
        with db.session_scope() as session:
            # 构建查询
            query = session.query(SentimentTaskConfig).filter(
                or_(SentimentTaskConfig.is_deleted == False, SentimentTaskConfig.is_deleted == None)
            )
            
            if enabled is not None:
                query = query.filter(SentimentTaskConfig.enabled == enabled)
            
            if task_type:
                query = query.filter(SentimentTaskConfig.task_type == task_type)
            
            # 获取总数
            total = query.count()
            
            # 分页和排序
            offset = (page - 1) * page_size
            configs = query.order_by(SentimentTaskConfig.created_at.desc()).offset(offset).limit(page_size).all()
            
            # 转换为字典列表
            configs_data = [config.to_dict() for config in configs]
        
        return {
            'data': configs_data,
            'total': total,
            'page': page,
            'page_size': page_size
        }
    
    def get_task_config(self, task_id: int) -> Optional[Dict[str, Any]]:
        """获取单个任务配置"""
        db = SQLAlchemyDatabase(self.db_path)
        
        with db.session_scope() as session:
            task = session.query(SentimentTaskConfig).filter(
                SentimentTaskConfig.id == task_id,
                or_(SentimentTaskConfig.is_deleted == False, SentimentTaskConfig.is_deleted == None)
            ).first()
            
            if not task:
                return None
            
            return task.to_dict()
    
    def create_task_config(self, config_data: Dict[str, Any]) -> int:
        """
        创建任务配置
        
        Args:
            config_data: 配置数据
            
        Returns:
            int: 新建的配置 ID
        """
        db = SQLAlchemyDatabase(self.db_path)
        
        with db.session_scope() as session:
            # 创建新任务配置
            task = SentimentTaskConfig(
                name=config_data.get('name'),
                description=config_data.get('description', ''),
                task_type=config_data.get('task_type', 'manual'),
                time_range_hours=config_data.get('time_range_hours', 24),
                batch_size=config_data.get('batch_size', 20),
                cron_expression=config_data.get('cron_expression'),
                enabled=config_data.get('enabled', True),
                next_run=config_data.get('next_run'),
                created_by=config_data.get('created_by', 'system')
            )
            
            session.add(task)
            session.flush()  # 获取生成的 ID
            
            task_id = task.id
        
        logger.info(f"创建情绪分析任务配置：ID={task_id}, name={config_data.get('name')}")
        
        return task_id
    
    def update_task_config(self, task_id: int, config_data: Dict[str, Any]) -> bool:
        """更新任务配置"""
        db = SQLAlchemyDatabase(self.db_path)
        
        with db.session_scope() as session:
            # 检查是否存在
            task = session.query(SentimentTaskConfig).filter(
                SentimentTaskConfig.id == task_id,
                or_(SentimentTaskConfig.is_deleted == False, SentimentTaskConfig.is_deleted == None)
            ).first()
            
            if not task:
                return False
            
            # 更新字段
            if 'name' in config_data:
                task.name = config_data['name']
            if 'description' in config_data:
                task.description = config_data['description']
            if 'task_type' in config_data:
                task.task_type = config_data['task_type']
            if 'time_range_hours' in config_data:
                task.time_range_hours = config_data['time_range_hours']
            if 'batch_size' in config_data:
                task.batch_size = config_data['batch_size']
            if 'cron_expression' in config_data:
                task.cron_expression = config_data['cron_expression']
            if 'enabled' in config_data:
                task.enabled = config_data['enabled']
            if 'next_run' in config_data:
                task.next_run = config_data['next_run']
            
            # updated_at 会自动更新（如果模型配置了）
            session.flush()
        
        logger.info(f"更新情绪分析任务配置：ID={task_id}")
        
        return True
    
    def delete_task_config(self, task_id: int) -> bool:
        """删除任务配置（软删除）"""
        db = SQLAlchemyDatabase(self.db_path)
        
        with db.session_scope() as session:
            # 检查是否存在
            task = session.query(SentimentTaskConfig).filter(
                SentimentTaskConfig.id == task_id,
                or_(SentimentTaskConfig.is_deleted == False, SentimentTaskConfig.is_deleted == None)
            ).first()
            
            if not task:
                return False
            
            # 软删除
            task.is_deleted = True
            session.flush()
        
        logger.info(f"删除情绪分析任务配置：ID={task_id}")
        
        return True
    
    def execute_task(self, task_id: int) -> Dict[str, Any]:
        """
        执行情绪分析任务（通过 Celery）
        
        Args:
            task_id: 任务配置 ID
            
        Returns:
            dict: 执行结果
        """
        # 获取任务配置
        task_config = self.get_task_config(task_id)
        if not task_config:
            return {
                'success': False,
                'error': '任务配置不存在'
            }
        
        # 创建日志记录
        log_id = self._create_task_log(task_id, task_config['name'])
        
        try:
            # 提交到 Celery
            from src.sentiment.sentiment_task_scheduler import execute_sentiment_task
            celery_task = execute_sentiment_task.apply_async(
                args=[
                    task_id,
                    task_config['name'],
                    task_config.get('time_range_hours', 24),
                    task_config.get('batch_size', 20),
                    task_config.get('cron_expression')
                ],
                queue='sentiment'
            )
            
            logger.info(
                f"情绪分析任务已提交到 Celery：{task_id} - {task_config['name']}, "
                f"Celery Task ID: {celery_task.id}"
            )
            
            return {
                'success': True,
                'message': '任务已提交到 Celery 队列',
                'celery_task_id': celery_task.id
            }
                
        except Exception as e:
            logger.error(f"提交情绪分析任务失败：{e}")
            self._update_task_log(log_id, 'failed', 0, 0, 0, str(e))
            
            return {
                'success': False,
                'error': str(e)
            }
    
    def get_task_logs(
        self,
        task_config_id: Optional[int] = None,
        status: Optional[str] = None,
        page: int = 1,
        page_size: int = 20
    ) -> Dict[str, Any]:
        """获取任务执行日志"""
        db = SQLAlchemyDatabase(self.db_path)
        
        with db.session_scope() as session:
            # 构建查询
            query = session.query(SentimentTaskLog)
            
            if task_config_id:
                query = query.filter(SentimentTaskLog.task_config_id == task_config_id)
            
            if status:
                query = query.filter(SentimentTaskLog.status == status)
            
            # 获取总数
            total = query.count()
            
            # 分页和排序
            offset = (page - 1) * page_size
            logs = query.order_by(SentimentTaskLog.created_at.desc()).offset(offset).limit(page_size).all()
            
            # 转换为字典列表
            logs_data = [log.to_dict() for log in logs]
        
        return {
            'data': logs_data,
            'total': total,
            'page': page,
            'page_size': page_size
        }
    
    def _row_to_dict(self, row) -> Dict[str, Any]:
        """将行转换为字典"""
        return {
            'id': row[0],
            'name': row[1],
            'description': row[2],
            'task_type': row[3],
            'time_range_hours': row[4],
            'batch_size': row[5],
            'cron_expression': row[6],
            'enabled': bool(row[7]),
            'total_runs': row[8],
            'success_runs': row[9],
            'failed_runs': row[10],
            'last_run': row[11],
            'next_run': row[12],
            'total_analyzed': row[13],
            'created_at': row[14],
            'updated_at': row[15],
            'created_by': row[16],
            'is_deleted': bool(row[17])
        }
    
    def _log_row_to_dict(self, row) -> Dict[str, Any]:
        """将日志行转换为字典"""
        return {
            'id': row[0],
            'task_config_id': row[1],
            'task_name': row[2],
            'status': row[3],
            'total_news': row[4],
            'analyzed_count': row[5],
            'failed_count': row[6],
            'error_message': row[7],
            'start_time': row[8],
            'end_time': row[9],
            'duration_seconds': row[10],
            'created_at': row[11]
        }
    
    def _query_news_for_analysis(self, task_config: Dict[str, Any]) -> List[int]:
        """
        查询待分析的新闻 ID 列表
        
        Args:
            task_config: 任务配置
            
        Returns:
            list: 新闻 ID 列表
        """
        from src.storage.news import News
        db = SQLAlchemyDatabase(self.db_path)
        
        with db.session_scope() as session:
            # 构建查询条件 - 固定查询未分析的新闻
            query = session.query(News.id).filter(
                or_(News.sentiment_label.is_(None), News.sentiment_label == '')
            )
            
            # 时间范围
            if task_config.get('time_range_hours') and task_config['time_range_hours'] > 0:
                cutoff_time = datetime.now() - timedelta(hours=task_config['time_range_hours'])
                query = query.filter(News.created_at >= cutoff_time)
            
            news_ids = [row[0] for row in query.order_by(News.created_at.desc()).all()]
        
        return news_ids
    
    def _create_task_log(self, task_id: int, task_name: str) -> int:
        """创建任务执行日志"""
        db = SQLAlchemyDatabase(self.db_path)
        
        with db.session_scope() as session:
            log = SentimentTaskLog(
                task_config_id=task_id,
                task_name=task_name,
                status='running',
                start_time=datetime.now()
            )
            
            session.add(log)
            session.flush()
            
            return log.id
    
    def _update_task_log(
        self,
        log_id: int,
        status: str,
        total_news: int,
        analyzed_count: int,
        failed_count: int,
        error_message: str = None
    ):
        """更新任务执行日志"""
        db = SQLAlchemyDatabase(self.db_path)
        
        with db.session_scope() as session:
            log = session.query(SentimentTaskLog).filter(
                SentimentTaskLog.id == log_id
            ).first()
            
            if not log:
                return
            
            end_time = datetime.now()
            
            # 计算时长
            if log.start_time:
                start_time = log.start_time
                if isinstance(start_time, str):
                    start_time = datetime.fromisoformat(start_time)
                duration = (end_time - start_time).total_seconds()
            else:
                duration = 0
            
            log.status = status
            log.total_news = total_news
            log.analyzed_count = analyzed_count
            log.failed_count = failed_count
            log.error_message = error_message
            log.end_time = end_time
            log.duration_seconds = duration
            
            session.flush()
    
    def _update_task_stats(self, task_id: int, result: Dict[str, Any]):
        """更新任务统计信息"""
        db = SQLAlchemyDatabase(self.db_path)
        
        with db.session_scope() as session:
            task = session.query(SentimentTaskConfig).filter(
                SentimentTaskConfig.id == task_id
            ).first()
            
            if not task:
                return
            
            # 更新统计信息
            task.total_runs = (task.total_runs or 0) + 1
            task.success_runs = (task.success_runs or 0) + 1
            task.last_run = datetime.now()
            task.total_analyzed = (task.total_analyzed or 0) + result.get('analyzed', 0)
            
            session.flush()
