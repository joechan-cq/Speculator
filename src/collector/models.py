"""
任务配置模型
"""
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, JSON
from sqlalchemy.sql import func
from src.storage.base import Base


class TaskConfig(Base):
    """采集任务配置表"""
    __tablename__ = 'task_configs'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    
    # 任务基本信息
    name = Column(String(100), nullable=False, comment='任务名称')
    task_type = Column(String(20), nullable=False, comment='任务类型：stock/sector/market')
    description = Column(String(500), comment='任务描述')
    
    # 任务参数
    target_code = Column(String(100), comment='目标代码（股票代码/板块名称）')
    target_name = Column(String(100), comment='目标名称')
    
    # 采集参数
    collection_interval = Column(Integer, default=3600, comment='采集间隔（秒）')
    retry_times = Column(Integer, default=3, comment='重试次数')
    retry_interval = Column(Integer, default=60, comment='重试间隔（秒）')
    
    # 任务状态
    enabled = Column(Boolean, default=True, comment='是否启用')
    is_running = Column(Boolean, default=False, comment='是否正在运行')
    
    # 调度信息
    last_run = Column(DateTime, comment='最后运行时间')
    next_run = Column(DateTime, comment='下次运行时间')
    schedule_id = Column(String(100), comment='定时任务 ID（Celery Beat）')
    
    # 统计信息
    total_runs = Column(Integer, default=0, comment='总运行次数')
    success_runs = Column(Integer, default=0, comment='成功次数')
    failed_runs = Column(Integer, default=0, comment='失败次数')
    total_news = Column(Integer, default=0, comment='采集新闻总数')
    
    # 元数据
    created_at = Column(DateTime, server_default=func.now(), comment='创建时间')
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now(), comment='更新时间')
    created_by = Column(String(50), comment='创建者')
    
    # 数据源配置
    data_sources = Column(JSON, default=list, comment='数据源列表，如 ["eastmoney", "sina", "ths"]')
    
    # 扩展字段（JSON 格式存储额外参数）
    extra_params = Column(JSON, default=dict, comment='扩展参数')
    
    def to_dict(self):
        """转换为字典"""
        return {
            'id': self.id,
            'name': self.name,
            'task_type': self.task_type,
            'description': self.description,
            'target_code': self.target_code,
            'target_name': self.target_name,
            'collection_interval': self.collection_interval,
            'retry_times': self.retry_times,
            'retry_interval': self.retry_interval,
            'enabled': self.enabled,
            'is_running': self.is_running,
            'last_run': self.last_run.isoformat() if self.last_run else None,
            'next_run': self.next_run.isoformat() if self.next_run else None,
            'total_runs': self.total_runs,
            'success_runs': self.success_runs,
            'failed_runs': self.failed_runs,
            'total_news': self.total_news,
            'data_sources': self.data_sources or [],
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
            'extra_params': self.extra_params or {}
        }
