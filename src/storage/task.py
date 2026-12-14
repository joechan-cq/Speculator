"""
任务模型定义

包含所有任务相关的 SQLAlchemy ORM 模型：
1. SentimentTaskConfig - 情绪分析任务配置
2. SentimentTaskLog - 情绪分析任务执行日志
3. CollectorTaskConfig - 新闻采集任务配置
4. DailyReportConfig - 日报任务配置
5. DailyReport - 日报内容
6. DailyReportLog - 日报执行日志
7. News - 新闻数据表
"""
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, Float, JSON, ForeignKey, Index
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from src.storage.base import Base


class News(Base):
    """新闻数据表"""
    __tablename__ = 'news'
    __table_args__ = (
        Index('idx_news_type', 'news_type'),
        Index('idx_target_code', 'target_code'),
        Index('idx_publish_time', 'publish_time'),
        Index('idx_news_category_importance_publish', 'news_category', 'importance_level', 'publish_time'),
        Index('idx_news_announcement_type', 'announcement_type'),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    
    # 新闻基本信息
    title = Column(Text, nullable=False, comment='新闻标题')
    content = Column(Text, comment='新闻内容')
    source = Column(String(50), comment='文章来源')
    url = Column(Text, comment='新闻链接')
    publish_time = Column(DateTime, comment='发布时间')
    
    # 分类信息
    news_type = Column(String(20), comment='新闻类型：stock(个股), sector(板块), market(市场)')
    target_code = Column(String(20), comment='目标代码（股票代码或板块名称）')
    target_name = Column(String(100), comment='目标名称')
    keywords = Column(Text, comment='关键词（逗号分隔）')
    
    # 预留字段
    summary = Column(Text, comment='新闻摘要')
    tags = Column(Text, comment='标签')
    sentiment_score = Column(Float, comment='情感得分（-1 到 1，LLM 打）')
    sentiment_label = Column(String(20), comment='情感标签（LLM 打）')
    importance_score = Column(Float, default=0, comment='重要性评分 0-5（LLM 打，浮点）')

    # 公告专用字段（news_category='announcement' 时使用）
    announcement_type = Column(String(50), comment='公告细分类型（如"业绩预告"/"回购进展情况"）')
    importance_level = Column(Integer, default=1, server_default='1', comment='规则重要性档位：1=低/2=中/3=高（与 importance_score 物理分开）')
    news_category = Column(String(20), default='regular', server_default='regular', comment='大类：regular(新闻)/announcement(公告)')
    
    # 系统字段
    created_at = Column(DateTime, server_default=func.now(), comment='入库时间')
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now(), comment='更新时间')
    raw_data = Column(Text, comment='原始数据（JSON 格式）')
    checksum = Column(String(100), comment='数据校验和')
    
    def to_dict(self):
        """转换为字典"""
        return {
            'id': self.id,
            'title': self.title,
            'content': self.content,
            'source': self.source,
            'url': self.url,
            'publish_time': self.publish_time.isoformat() if self.publish_time is not None else None,
            'news_type': self.news_type,
            'target_code': self.target_code,
            'target_name': self.target_name,
            'keywords': self.keywords,
            'summary': self.summary,
            'tags': self.tags,
            'sentiment_score': self.sentiment_score,
            'sentiment_label': self.sentiment_label,
            'importance_score': self.importance_score,
            'announcement_type': self.announcement_type,
            'importance_level': self.importance_level,
            'news_category': self.news_category,
            'created_at': self.created_at.isoformat() if self.created_at is not None else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at is not None else None,
            'raw_data': self.raw_data,
            'checksum': self.checksum
        }


class SentimentTaskConfig(Base):
    """情绪分析任务配置表"""
    __tablename__ = 'sentiment_task_config'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    
    # 任务基本信息
    name = Column(String(100), nullable=False, comment='任务名称')
    description = Column(Text, comment='任务描述')
    task_type = Column(String(20), default='manual', comment='任务类型：manual(手动)/scheduled(定时)/trigger(触发式)')
    
    # 筛选条件
    news_type = Column(String(20), comment='新闻类型：stock/sector/market（空表示全部）')
    target_code = Column(String(20), comment='目标代码（空表示不限）')
    source = Column(String(50), comment='新闻来源（空表示不限）')
    time_range_hours = Column(Integer, default=24, comment='时间范围（小时），0 表示不限')
    batch_size = Column(Integer, default=20, comment='每批次处理数量')
    
    # 执行条件
    condition_type = Column(String(20), default='all', comment='执行条件：all(全部)/unanalyzed(未分析)/failed(失败)')
    min_importance = Column(Float, comment='最小重要性评分')
    max_importance = Column(Float, comment='最大重要性评分')
    
    # 调度配置（定时任务使用）
    cron_expression = Column(String(50), comment='Cron 表达式（如：0 */2 * * * 表示每 2 小时）')
    enabled = Column(Boolean, default=True, comment='是否启用')
    
    # 统计信息
    total_runs = Column(Integer, default=0, comment='总运行次数')
    success_runs = Column(Integer, default=0, comment='成功次数')
    failed_runs = Column(Integer, default=0, comment='失败次数')
    last_run = Column(DateTime, comment='上次执行时间')
    next_run = Column(DateTime, comment='下次计划执行时间')
    total_analyzed = Column(Integer, default=0, comment='累计分析新闻数')
    
    # 系统字段
    created_at = Column(DateTime, server_default=func.now(), comment='创建时间')
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now(), comment='更新时间')
    created_by = Column(String(50), comment='创建者')
    is_deleted = Column(Boolean, default=False, comment='软删除标记')
    
    # 关联日志
    logs = relationship("SentimentTaskLog", back_populates="task_config", cascade="all, delete-orphan")
    
    def to_dict(self):
        """转换为字典"""
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'task_type': self.task_type,
            'news_type': self.news_type,
            'target_code': self.target_code,
            'source': self.source,
            'time_range_hours': self.time_range_hours,
            'batch_size': self.batch_size,
            'condition_type': self.condition_type,
            'min_importance': self.min_importance,
            'max_importance': self.max_importance,
            'cron_expression': self.cron_expression,
            'enabled': self.enabled,
            'total_runs': self.total_runs,
            'success_runs': self.success_runs,
            'failed_runs': self.failed_runs,
            'last_run': self.last_run.isoformat() if self.last_run is not None else None,
            'next_run': self.next_run.isoformat() if self.next_run is not None else None,
            'total_analyzed': self.total_analyzed,
            'created_at': self.created_at.isoformat() if self.created_at is not None else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at is not None else None,
            'created_by': self.created_by,
            'is_deleted': self.is_deleted
        }


class SentimentTaskLog(Base):
    """情绪分析任务执行日志表"""
    __tablename__ = 'sentiment_task_log'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    
    # 任务信息
    task_config_id = Column(Integer, ForeignKey('sentiment_task_config.id', ondelete='CASCADE'), comment='关联的任务配置 ID')
    task_name = Column(String(100), comment='任务名称（冗余字段，方便查询）')
    
    # 执行结果
    status = Column(String(20), default='running', comment='running/success/failed')
    total_news = Column(Integer, default=0, comment='待分析新闻数')
    analyzed_count = Column(Integer, default=0, comment='成功分析数')
    failed_count = Column(Integer, default=0, comment='失败数')
    error_message = Column(Text, comment='错误信息')
    
    # 时间信息
    start_time = Column(DateTime, comment='开始时间')
    end_time = Column(DateTime, comment='结束时间')
    duration_seconds = Column(Float, comment='执行时长（秒）')
    created_at = Column(DateTime, server_default=func.now(), comment='创建时间')
    
    # 关联任务配置
    task_config = relationship("SentimentTaskConfig", back_populates="logs")
    
    def to_dict(self):
        """转换为字典"""
        return {
            'id': self.id,
            'task_config_id': self.task_config_id,
            'task_name': self.task_name,
            'status': self.status,
            'total_news': self.total_news,
            'analyzed_count': self.analyzed_count,
            'failed_count': self.failed_count,
            'error_message': self.error_message,
            'start_time': self.start_time.isoformat() if self.start_time is not None else None,
            'end_time': self.end_time.isoformat() if self.end_time is not None else None,
            'duration_seconds': self.duration_seconds,
            'created_at': self.created_at.isoformat() if self.created_at is not None else None
        }


class CollectorTaskConfig(Base):
    """新闻采集任务配置表"""
    __tablename__ = 'collector_task_config'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    
    # 任务基本信息
    name = Column(String(100), nullable=False, comment='任务名称')
    description = Column(Text, comment='任务描述')
    task_type = Column(String(20), default='market', comment='任务类型：market(市场)/stock(个股)/sector(板块)')
    
    # 任务参数
    target = Column(String(50), default='market', comment='目标类型：market/stock/sector')
    target_code = Column(String(100), comment='目标代码（股票代码/板块名称，market 类型为空）')
    target_name = Column(String(100), comment='目标名称')
    
    # 采集参数
    data_sources = Column(JSON, default=list, comment='数据源列表，如 ["eastmoney", "sina", "ths"]')
    retry_times = Column(Integer, default=3, comment='重试次数')
    retry_interval = Column(Integer, default=60, comment='重试间隔（秒）')
    
    # 任务状态
    enabled = Column(Boolean, default=True, comment='是否启用')
    is_running = Column(Boolean, default=False, comment='是否正在运行')
    
    # 调度信息
    cron_expression = Column(String(50), comment='Cron 表达式（如：0 */2 * * * 表示每 2 小时）')
    last_run = Column(DateTime, comment='最后运行时间')
    next_run = Column(DateTime, comment='下次运行时间')
    schedule_id = Column(String(100), comment='定时任务 ID')
    
    # 统计信息
    total_runs = Column(Integer, default=0, comment='总运行次数')
    success_runs = Column(Integer, default=0, comment='成功次数')
    failed_runs = Column(Integer, default=0, comment='失败次数')
    total_collected = Column(Integer, default=0, comment='采集新闻总数')
    
    # 系统字段
    created_at = Column(DateTime, server_default=func.now(), comment='创建时间')
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now(), comment='更新时间')
    created_by = Column(String(50), comment='创建者')
    is_deleted = Column(Boolean, default=False, comment='软删除标记')
    
    # 扩展字段
    extra_params = Column(JSON, default=dict, comment='扩展参数')
    
    def to_dict(self):
        """转换为字典"""
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'task_type': self.task_type,
            'target': self.target,
            'target_code': self.target_code,
            'target_name': self.target_name,
            'data_sources': self.data_sources or [],
            'retry_times': self.retry_times,
            'retry_interval': self.retry_interval,
            'cron_expression': self.cron_expression,
            'enabled': self.enabled,
            'is_running': self.is_running,
            'last_run': self.last_run.isoformat() if self.last_run is not None else None,
            'next_run': self.next_run.isoformat() if self.next_run is not None else None,
            'total_runs': self.total_runs,
            'success_runs': self.success_runs,
            'failed_runs': self.failed_runs,
            'total_collected': self.total_collected,
            'created_at': self.created_at.isoformat() if self.created_at is not None else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at is not None else None,
            'created_by': self.created_by,
            'is_deleted': self.is_deleted,
            'extra_params': self.extra_params or {}
        }


class DailyReportConfig(Base):
    """日报任务配置表"""
    __tablename__ = 'daily_report_config'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    
    # 调度配置
    cron_expression = Column(String(50), default='0 8 * * *', comment='Cron 表达式')
    enabled = Column(Boolean, default=True, comment='是否启用')
    
    # 内容配置
    sectors = Column(JSON, default=list, comment='关注板块列表')
    stocks = Column(JSON, default=list, comment='关注股票列表')
    kline_period = Column(String(20), default='daily', comment='K 线周期')
    kline_pred_len = Column(Integer, default=7, comment='K 线预测长度')
    
    # 统计信息
    total_runs = Column(Integer, default=0, comment='总运行次数')
    success_runs = Column(Integer, default=0, comment='成功次数')
    failed_runs = Column(Integer, default=0, comment='失败次数')
    last_run = Column(DateTime, comment='上次执行时间')
    next_run = Column(DateTime, comment='下次计划执行时间')
    
    # 系统字段
    created_at = Column(DateTime, server_default=func.now(), comment='创建时间')
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now(), comment='更新时间')
    
    def to_dict(self):
        """转换为字典"""
        return {
            'id': self.id,
            'cron_expression': self.cron_expression,
            'enabled': self.enabled,
            'sectors': self.sectors or [],
            'stocks': self.stocks or [],
            'kline_period': self.kline_period,
            'kline_pred_len': self.kline_pred_len,
            'total_runs': self.total_runs,
            'success_runs': self.success_runs,
            'failed_runs': self.failed_runs,
            'last_run': self.last_run.isoformat() if self.last_run is not None else None,
            'next_run': self.next_run.isoformat() if self.next_run is not None else None,
            'created_at': self.created_at.isoformat() if self.created_at is not None else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at is not None else None
        }


class DailyReport(Base):
    """日报内容表"""
    __tablename__ = 'daily_reports'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    
    # 日报信息
    report_date = Column(String(20), nullable=False, comment='报告日期')
    content = Column(Text, nullable=False, comment='日报内容')
    generated_at = Column(DateTime, server_default=func.now(), comment='生成时间')
    config_snapshot = Column(JSON, comment='生成时的配置快照')
    status = Column(String(20), default='success', comment='状态：success/failed')
    
    def to_dict(self):
        """转换为字典"""
        return {
            'id': self.id,
            'report_date': self.report_date,
            'content': self.content,
            'generated_at': self.generated_at.isoformat() if self.generated_at is not None else None,
            'config_snapshot': self.config_snapshot,
            'status': self.status
        }


class DailyReportLog(Base):
    """日报执行日志表"""
    __tablename__ = 'daily_report_logs'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    
    # 任务信息
    task_id = Column(String(50), comment='任务 ID')
    status = Column(String(20), default='running', comment='状态：running/success/failed')
    
    # 执行信息
    start_time = Column(DateTime, comment='开始时间')
    end_time = Column(DateTime, comment='结束时间')
    error_message = Column(Text, comment='错误信息')
    tool_calls = Column(JSON, comment='工具调用情况')
    
    # 系统字段
    created_at = Column(DateTime, server_default=func.now(), comment='创建时间')
    
    def to_dict(self):
        """转换为字典"""
        return {
            'id': self.id,
            'task_id': self.task_id,
            'status': self.status,
            'start_time': self.start_time.isoformat() if self.start_time is not None else None,
            'end_time': self.end_time.isoformat() if self.end_time is not None else None,
            'error_message': self.error_message,
            'tool_calls': self.tool_calls,
            'created_at': self.created_at.isoformat() if self.created_at is not None else None
        }
