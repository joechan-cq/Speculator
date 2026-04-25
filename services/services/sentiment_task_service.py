"""
情绪分析任务服务
"""
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
import logging
from src.storage.database import Database
from config import get_config

logger = logging.getLogger(__name__)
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
        db = Database(self.db_path)
        
        # 构建查询
        query = """
            SELECT id, name, description, task_type,
                   time_range_hours, batch_size, schedule_interval,
                   enabled, total_runs, success_runs, failed_runs,
                   last_run, next_run, total_analyzed,
                   created_at, updated_at, created_by, is_deleted
            FROM sentiment_task_config
            WHERE (is_deleted = FALSE OR is_deleted IS NULL)
        """
        params = {}
        
        if enabled is not None:
            query += " AND enabled = :enabled"
            params['enabled'] = enabled
        
        if task_type:
            query += " AND task_type = :task_type"
            params['task_type'] = task_type
        
        query += " ORDER BY created_at DESC"
        
        # 分页
        offset = (page - 1) * page_size
        query += " LIMIT :limit OFFSET :offset"
        params['limit'] = page_size
        params['offset'] = offset
        
        cursor = db.execute(query, params)
        rows = cursor.fetchall()
        
        # 获取总数
        count_query = """
            SELECT COUNT(*) FROM sentiment_task_config
            WHERE (is_deleted = FALSE OR is_deleted IS NULL)
        """
        count_cursor = db.execute(count_query, params)
        total = count_cursor.fetchone()[0]
        
        # 转换为字典列表
        configs = []
        for row in rows:
            configs.append(self._row_to_dict(row))
        
        return {
            'data': configs,
            'total': total,
            'page': page,
            'page_size': page_size
        }
    
    def get_task_config(self, task_id: int) -> Optional[Dict[str, Any]]:
        """获取单个任务配置"""
        db = Database(self.db_path)
        
        query = """
            SELECT id, name, description, task_type,
                   time_range_hours, batch_size, schedule_interval,
                   enabled, total_runs, success_runs, failed_runs,
                   last_run, next_run, total_analyzed,
                   created_at, updated_at, created_by, is_deleted
            FROM sentiment_task_config
            WHERE id = :id AND (is_deleted = FALSE OR is_deleted IS NULL)
        """
        cursor = db.execute(query, {'id': task_id})
        row = cursor.fetchone()
        
        if not row:
            return None
        
        return self._row_to_dict(row)
    
    def create_task_config(self, config_data: Dict[str, Any]) -> int:
        """
        创建任务配置
        
        Args:
            config_data: 配置数据
            
        Returns:
            int: 新建的配置 ID
        """
        db = Database(self.db_path)
        
        # 设置默认值
        now = datetime.now().isoformat()
        
        insert_sql = """
            INSERT INTO sentiment_task_config (
                name, description, task_type,
                time_range_hours, batch_size, schedule_interval,
                enabled, created_by
            ) VALUES (
                :name, :description, :task_type,
                :time_range_hours, :batch_size, :schedule_interval,
                :enabled, :created_by
            )
        """
        
        cursor = db.execute(insert_sql, {
            'name': config_data.get('name'),
            'description': config_data.get('description', ''),
            'task_type': config_data.get('task_type', 'manual'),
            'time_range_hours': config_data.get('time_range_hours', 24),
            'batch_size': config_data.get('batch_size', 20),
            'schedule_interval': config_data.get('schedule_interval', 0),
            'enabled': config_data.get('enabled', True),
            'created_by': config_data.get('created_by', 'system')
        })
        
        # 获取最后插入的 ID
        last_id_cursor = db.execute("SELECT last_insert_rowid()")
        task_id = last_id_cursor.fetchone()[0]
        
        logger.info(f"创建情绪分析任务配置：ID={task_id}, name={config_data.get('name')}")
        
        return task_id
    
    def update_task_config(self, task_id: int, config_data: Dict[str, Any]) -> bool:
        """更新任务配置"""
        db = Database(self.db_path)
        
        # 检查是否存在
        existing = self.get_task_config(task_id)
        if not existing:
            return False
        
        update_sql = """
            UPDATE sentiment_task_config SET
                name = :name,
                description = :description,
                task_type = :task_type,
                time_range_hours = :time_range_hours,
                batch_size = :batch_size,
                schedule_interval = :schedule_interval,
                enabled = :enabled,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = :id
        """
        
        db.execute(update_sql, {
            'id': task_id,
            'name': config_data.get('name', existing['name']),
            'description': config_data.get('description', existing['description']),
            'task_type': config_data.get('task_type', existing['task_type']),
            'time_range_hours': config_data.get('time_range_hours', existing['time_range_hours']),
            'batch_size': config_data.get('batch_size', existing['batch_size']),
            'schedule_interval': config_data.get('schedule_interval', existing.get('schedule_interval', 0)),
            'enabled': config_data.get('enabled', existing['enabled'])
        })
        
        logger.info(f"更新情绪分析任务配置：ID={task_id}")
        
        return True
    
    def delete_task_config(self, task_id: int) -> bool:
        """删除任务配置（软删除）"""
        db = Database(self.db_path)
        
        # 检查是否存在
        existing = self.get_task_config(task_id)
        if not existing:
            return False
        
        # 软删除
        update_sql = """
            UPDATE sentiment_task_config SET
                is_deleted = TRUE,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = :id
        """
        
        db.execute(update_sql, {'id': task_id})
        
        logger.info(f"删除情绪分析任务配置：ID={task_id}")
        
        return True
    
    def execute_task(self, task_id: int) -> Dict[str, Any]:
        """
        执行情绪分析任务
        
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
        db = Database(self.db_path)
        log_id = self._create_task_log(task_id, task_config['name'])
        
        try:
            # 创建任务实例并执行
            from src.tasks.sentiment_task import SentimentAnalysisTask
            
            task = SentimentAnalysisTask(
                task_id=task_id,
                name=task_config['name'],
                config_data=task_config,
                enabled=task_config.get('enabled', True)
            )
            
            # 执行任务（异步）
            import asyncio
            result = asyncio.run(task.execute())
            
            # 更新日志
            if result.get('success'):
                self._update_task_log(
                    log_id,
                    'success',
                    result.get('total', 0),
                    result.get('analyzed', 0),
                    result.get('failed', 0)
                )
                
                # 更新任务统计
                self._update_task_stats(task_id, result)
                
                return result
            else:
                self._update_task_log(
                    log_id,
                    'failed',
                    result.get('total', 0),
                    0,
                    0,
                    result.get('error', '未知错误')
                )
                
                return result
                
        except Exception as e:
            logger.error(f"执行情绪分析任务失败：{e}")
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
        db = Database(self.db_path)
        
        query = """
            SELECT * FROM sentiment_task_log
            WHERE 1=1
        """
        params = {}
        
        if task_config_id:
            query += " AND task_config_id = :task_config_id"
            params['task_config_id'] = task_config_id
        
        if status:
            query += " AND status = :status"
            params['status'] = status
        
        query += " ORDER BY created_at DESC"
        
        # 分页
        offset = (page - 1) * page_size
        query += " LIMIT :limit OFFSET :offset"
        params['limit'] = page_size
        params['offset'] = offset
        
        cursor = db.execute(query, params)
        rows = cursor.fetchall()
        
        # 获取总数
        count_query = """
            SELECT COUNT(*) FROM sentiment_task_log
            WHERE 1=1
        """
        if task_config_id:
            count_query += " AND task_config_id = :task_config_id"
        if status:
            count_query += " AND status = :status"
        
        count_cursor = db.execute(count_query, params)
        total = count_cursor.fetchone()[0]
        
        # 转换为字典列表
        logs = []
        for row in rows:
            logs.append(self._log_row_to_dict(row))
        
        return {
            'data': logs,
            'total': total,
            'page': page,
            'page_size': page_size
        }
    
    def _row_to_dict(self, row) -> Dict[str, Any]:
        """将行转换为字典"""
        # 检查是否包含 schedule_interval 字段（新 schema）
        has_schedule_interval = len(row) > 17
        
        if has_schedule_interval:
            # 新 schema（包含 schedule_interval）
            return {
                'id': row[0],
                'name': row[1],
                'description': row[2],
                'task_type': row[3],
                'time_range_hours': row[4],
                'batch_size': row[5],
                'schedule_interval': row[6],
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
        else:
            # 旧 schema（不包含 schedule_interval）
            return {
                'id': row[0],
                'name': row[1],
                'description': row[2],
                'task_type': row[3],
                'time_range_hours': row[4],
                'batch_size': row[5],
                'schedule_interval': 0,  # 默认值
                'enabled': bool(row[6]),
                'total_runs': row[7],
                'success_runs': row[8],
                'failed_runs': row[9],
                'last_run': row[10],
                'next_run': row[11],
                'total_analyzed': row[12],
                'created_at': row[13],
                'updated_at': row[14],
                'created_by': row[15],
                'is_deleted': bool(row[16])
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
        db = Database(self.db_path)
        
        # 构建查询条件 - 固定查询未分析的新闻
        query = """
            SELECT id FROM news
            WHERE (sentiment_label IS NULL OR sentiment_label = '')
        """
        params = {}
        
        # 时间范围
        if task_config['time_range_hours'] and task_config['time_range_hours'] > 0:
            cutoff_time = datetime.now() - timedelta(hours=task_config['time_range_hours'])
            query += " AND created_at >= :cutoff_time"
            params['cutoff_time'] = cutoff_time.isoformat()
        
        query += " ORDER BY created_at DESC"
        
        cursor = db.execute(query, params)
        return [row[0] for row in cursor.fetchall()]
    
    def _create_task_log(self, task_id: int, task_name: str) -> int:
        """创建任务执行日志"""
        db = Database(self.db_path)
        
        insert_sql = """
            INSERT INTO sentiment_task_log (
                task_config_id, task_name, status, start_time
            ) VALUES (
                :task_config_id, :task_name, 'running', :start_time
            )
        """
        
        now = datetime.now().isoformat()
        cursor = db.execute(insert_sql, {
            'task_config_id': task_id,
            'task_name': task_name,
            'start_time': now
        })
        
        last_id_cursor = db.execute("SELECT last_insert_rowid()")
        return last_id_cursor.fetchone()[0]
    
    def _update_task_log(
        self,
        log_id: int,
        status: str,
        total_news: int,
        analyzed_count: int,
        failed_count: int,
        error_message: Optional[str] = None
    ):
        """更新任务执行日志"""
        db = Database(self.db_path)
        
        end_time = datetime.now().isoformat()
        
        # 计算时长
        start_cursor = db.execute(
            "SELECT start_time FROM sentiment_task_log WHERE id = :id",
            {'id': log_id}
        )
        start_row = start_cursor.fetchone()
        if start_row:
            start_time = datetime.fromisoformat(start_row[0])
            end_time_dt = datetime.fromisoformat(end_time)
            duration = (end_time_dt - start_time).total_seconds()
        else:
            duration = 0
        
        update_sql = """
            UPDATE sentiment_task_log SET
                status = :status,
                total_news = :total_news,
                analyzed_count = :analyzed_count,
                failed_count = :failed_count,
                error_message = :error_message,
                end_time = :end_time,
                duration_seconds = :duration
            WHERE id = :id
        """
        
        db.execute(update_sql, {
            'id': log_id,
            'status': status,
            'total_news': total_news,
            'analyzed_count': analyzed_count,
            'failed_count': failed_count,
            'error_message': error_message,
            'end_time': end_time,
            'duration': duration
        })
    
    def _update_task_stats(self, task_id: int, result: Dict[str, Any]):
        """更新任务统计信息"""
        db = Database(self.db_path)
        
        update_sql = """
            UPDATE sentiment_task_config SET
                total_runs = total_runs + 1,
                success_runs = success_runs + 1,
                last_run = CURRENT_TIMESTAMP,
                total_analyzed = total_analyzed + :analyzed_count
            WHERE id = :id
        """
        
        db.execute(update_sql, {
            'id': task_id,
            'analyzed_count': result.get('analyzed', 0)
        })
