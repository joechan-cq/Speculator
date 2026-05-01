"""
日报生成任务实现（重构版 - SQLAlchemy ORM）
"""
from datetime import datetime
from typing import Dict, Any
from sqlalchemy import text
from src.tasks.base_task import BaseTask, TaskType, TaskStatus
from src.agents.daily_report_agent import DailyReportAgent
from src.agents.llm_client import LLMClient
from src.storage.sqlalchemy_db import get_database
from config import get_config
from src.monitor.logger import services_logger

config = get_config()


class DailyReportTask(BaseTask):
    """日报生成任务"""
    
    def __init__(self, task_id: int, name: str, config_data: Dict[str, Any], enabled: bool = True):
        super().__init__(
            task_id=task_id,
            name=name,
            task_type=TaskType.CUSTOM,
            config=config_data,
            enabled=enabled
        )
        
        # 任务特定配置
        self.sectors = config_data.get('sectors', ["沪深 A 股", "创业板"])
        self.stocks = config_data.get('stocks', [])
        self.kline_period = config_data.get('kline_period', 'daily')
        self.kline_pred_len = config_data.get('kline_pred_len', 7)
        self.cron_expression = config_data.get('cron_expression', '0 8 * * *')
        
        # 设置下次执行时间
        next_run = config_data.get('next_run')
        if next_run:
            try:
                next_run_time = datetime.fromisoformat(next_run)
                if next_run_time <= datetime.now():
                    self.next_run_time = self.calculate_next_run_time()
                else:
                    self.next_run_time = next_run_time
            except:
                self.next_run_time = self.calculate_next_run_time()
        else:
            self.next_run_time = self.calculate_next_run_time()
    
    async def execute(self) -> Dict[str, Any]:
        """
        执行日报生成任务
        
        Returns:
            dict: 执行结果
        """
        services_logger.info(f"开始执行日报生成任务：{self.name} (ID: {self.task_id})")
        
        # 重置取消标志
        self.reset_cancel_flag()
        
        # 更新状态为运行中
        self.update_status(TaskStatus.RUNNING)
        self.last_run_time = datetime.now()
        
        start_time = datetime.now()
        
        try:
            # 检查是否被取消
            if self.is_cancelled():
                services_logger.info(f"任务 {self.name} 已被取消")
                self.update_status(TaskStatus.PENDING)
                return {
                    'success': False,
                    'message': '任务已取消'
                }
            
            # 从配置文件加载 LLM 配置
            try:
                from services.services.config_service import get_config_service
                config_service = get_config_service()
                llm_config = config_service.get_agent_llm_config()
                
                # 创建 LLM 客户端
                llm_client = LLMClient(
                    api_key=llm_config.get('api_key'),
                    base_url=llm_config.get('base_url', 'https://api.openai.com/v1'),
                    model=llm_config.get('model', 'gpt-3.5-turbo'),
                    max_tokens=llm_config.get('max_tokens', 2000),
                    temperature=llm_config.get('temperature', 0.7),
                    timeout=300
                )
                
                services_logger.info(f"日报任务 LLM 配置加载成功：model={llm_config.get('model', 'unknown')}")
            except Exception as e:
                services_logger.error(f"加载 LLM 配置失败：{e}")
                self.update_status(TaskStatus.FAILED, error=f"LLM 配置加载失败：{str(e)}")
                return {
                    'success': False,
                    'error': f'LLM 配置加载失败：{str(e)}'
                }
            
            # 初始化日报 Agent
            agent = DailyReportAgent(
                llm_client=llm_client,
                max_iterations=20,
                enable_cache=True
            )
            
            # 生成日报
            services_logger.info(f"开始生成日报，关注板块：{self.sectors}，关注股票：{self.stocks}")
            
            result = agent.generate_report(
                report_date=datetime.now().strftime("%Y-%m-%d"),
                sectors=self.sectors,
                stocks=self.stocks,
                kline_period=self.kline_period,
                kline_pred_len=self.kline_pred_len
            )
            
            # 检查是否被取消
            if self.is_cancelled():
                services_logger.info(f"任务 {self.name} 在执行过程中被取消")
                self.update_status(TaskStatus.PENDING)
                return {
                    'success': False,
                    'message': '任务已取消'
                }
            
            # 保存日报到数据库
            if result.success:
                self._save_report_to_db(result.content)
                
                end_time = datetime.now()
                duration = (end_time - start_time).total_seconds()
                
                # 更新状态
                self.update_status(
                    TaskStatus.SUCCESS,
                    content_length=len(result.content),
                    tool_calls=len(result.tool_calls),
                    duration=duration
                )
                
                self.total_runs += 1
                self.success_runs += 1
                
                # 更新下次执行时间
                self._update_next_run_time()
                
                services_logger.info(
                    f"任务 {self.name} 执行完成：内容长度 {len(result.content)} 字符，"
                    f"工具调用 {len(result.tool_calls)} 次，耗时 {duration:.2f} 秒"
                )
                
                return {
                    'success': True,
                    'content_length': len(result.content),
                    'tool_calls': len(result.tool_calls),
                    'duration': duration
                }
            else:
                error_msg = result.errors[0] if result.errors else '未知错误'
                
                end_time = datetime.now()
                duration = (end_time - start_time).total_seconds()
                
                # 记录失败日志
                self._save_error_log(error_msg)
                
                self.update_status(
                    TaskStatus.FAILED,
                    error=error_msg,
                    duration=duration
                )
                
                self.total_runs += 1
                self.failed_runs += 1
                
                # 即使失败也更新下次执行时间
                self._update_next_run_time()
                
                services_logger.error(f"任务 {self.name} 执行失败：{error_msg}")
                
                return {
                    'success': False,
                    'error': error_msg,
                    'duration': duration
                }
            
        except Exception as e:
            services_logger.error(f"任务 {self.name} 执行异常：{e}")
            
            end_time = datetime.now()
            duration = (end_time - start_time).total_seconds()
            
            # 记录失败日志
            self._save_error_log(str(e))
            
            self.update_status(TaskStatus.FAILED, error=str(e), duration=duration)
            
            # 即使异常也更新下次执行时间
            self._update_next_run_time()
            
            return {
                'success': False,
                'error': str(e),
                'duration': duration
            }
    
    def _save_report_to_db(self, content: str):
        """
        保存日报到数据库（使用 SQLAlchemy ORM）
        
        Args:
            content: 日报内容
        """
        try:
            import json
            from src.storage.task import DailyReport
            
            db = get_database(config.database.path)
            
            with db.session_scope() as session:
                report = DailyReport(
                    report_date=datetime.now().strftime("%Y-%m-%d"),
                    content=content,
                    generated_at=datetime.now(),
                    config_snapshot=json.dumps({
                        'sectors': self.sectors,
                        'stocks': self.stocks,
                        'kline_period': self.kline_period,
                        'kline_pred_len': self.kline_pred_len
                    }, ensure_ascii=False),
                    status='success'
                )
                session.add(report)
                session.flush()
            
            services_logger.info(f"日报已保存到数据库")
            
        except Exception as e:
            services_logger.error(f"保存日报到数据库失败：{e}")
            raise
    
    def _save_error_log(self, error_message: str):
        """
        保存错误日志到数据库（使用 SQLAlchemy ORM）
        
        Args:
            error_message: 错误信息
        """
        try:
            from src.storage.task import DailyReportLog
            
            db = get_database(config.database.path)
            
            with db.session_scope() as session:
                log = DailyReportLog(
                    task_id=str(self.task_id),
                    status='failed',
                    start_time=self.last_run_time if self.last_run_time else None,
                    end_time=datetime.now(),
                    error_message=error_message,
                    created_at=datetime.now()
                )
                session.add(log)
                session.flush()
            
        except Exception as e:
            services_logger.error(f"保存错误日志失败：{e}")
    
    def _update_next_run_time(self):
        """更新下次执行时间并持久化到数据库（使用 SQLAlchemy ORM）"""
        if self.cron_expression:
            self.next_run_time = self.calculate_next_run_time()
            
            # 持久化到数据库
            try:
                db = get_database(config.database.path)
                
                with db.session_scope() as session:
                    from src.storage.task import DailyReportConfig
                    
                    task = session.query(DailyReportConfig).filter(
                        DailyReportConfig.id == self.task_id
                    ).first()
                    
                    if task:
                        task.next_run = self.next_run_time
                        task.last_run = self.last_run_time
                        task.total_runs = self.total_runs
                        task.success_runs = self.success_runs
                        task.failed_runs = self.failed_runs
                        session.flush()
            except Exception as e:
                services_logger.error(f"更新任务下次执行时间失败：{e}")
