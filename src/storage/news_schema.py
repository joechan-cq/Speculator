"""
新闻数据库表结构设计
"""

NEWS_SCHEMA = """
-- 新闻主表
CREATE TABLE IF NOT EXISTS news (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    
    -- 新闻基本信息
    title TEXT NOT NULL,                    -- 新闻标题
    content TEXT,                           -- 新闻内容
    source VARCHAR(50),                     -- 文章来源
    url TEXT UNIQUE,                        -- 新闻链接（唯一索引）
    publish_time DATETIME,                  -- 发布时间
    
    -- 分类信息
    news_type VARCHAR(20),                  -- 新闻类型：stock(个股), sector(板块), market(市场)
    target_code VARCHAR(20),                -- 目标代码（股票代码或板块名称）
    target_name VARCHAR(100),               -- 目标名称
    keywords TEXT,                          -- 关键词（JSON 数组）
    
    -- 预留字段（暂时为空）
    summary TEXT,                           -- 新闻摘要
    tags TEXT,                              -- 标签
    sentiment_score REAL,                   -- 情感得分（-1 到 1）
    sentiment_label VARCHAR(20),            -- 情感标签
    importance_score INTEGER DEFAULT 0,     -- 重要性评分（0-5）
    
    -- 系统字段
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,  -- 入库时间
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,  -- 更新时间
    raw_data TEXT,                          -- 原始数据（JSON 格式）
    checksum VARCHAR(64)                    -- 数据指纹（用于去重）
);

-- 创建索引
CREATE INDEX IF NOT EXISTS idx_news_type ON news (news_type);
CREATE INDEX IF NOT EXISTS idx_target_code ON news (target_code);
CREATE INDEX IF NOT EXISTS idx_publish_time ON news (publish_time);

-- 采集日志表
CREATE TABLE IF NOT EXISTS collection_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    
    -- 采集信息
    source VARCHAR(50) NOT NULL,            -- 数据源
    news_type VARCHAR(20),                  -- 新闻类型
    target_code VARCHAR(20),                -- 目标代码
    
    -- 采集结果
    total_count INTEGER DEFAULT 0,          -- 获取总数
    new_count INTEGER DEFAULT 0,            -- 新增数量
    duplicate_count INTEGER DEFAULT 0,      -- 去重数量
    error_count INTEGER DEFAULT 0,          -- 错误数量
    
    -- 时间信息
    start_time DATETIME,                    -- 开始时间
    end_time DATETIME,                      -- 结束时间
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    
    -- 状态
    status VARCHAR(20) DEFAULT 'success',   -- success/failed/partial
    error_message TEXT                      -- 错误信息
);

-- 配置表
CREATE TABLE IF NOT EXISTS config (
    key VARCHAR(100) PRIMARY KEY,
    value TEXT,
    description TEXT,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- 情绪分析任务配置表
CREATE TABLE IF NOT EXISTS sentiment_task_config (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    
    -- 任务基本信息
    name VARCHAR(100) NOT NULL,               -- 任务名称
    description TEXT,                         -- 任务描述
    task_type VARCHAR(20) DEFAULT 'manual',   -- 任务类型：manual(手动), scheduled(定时), trigger(触发式)
    
    -- 筛选条件
    news_type VARCHAR(20),                    -- 新闻类型：stock/sector/market（空表示全部）
    target_code VARCHAR(20),                  -- 目标代码（空表示不限）
    source VARCHAR(50),                       -- 新闻来源（空表示不限）
    time_range_hours INTEGER DEFAULT 24,      -- 时间范围（小时），0 表示不限
    batch_size INTEGER DEFAULT 20,            -- 每批次处理数量
    
    -- 执行条件
    condition_type VARCHAR(20) DEFAULT 'all', -- 执行条件：all(全部), unanalyzed(未分析), failed(失败)
    min_importance REAL,                      -- 最小重要性评分
    max_importance REAL,                      -- 最大重要性评分
    
    -- 调度配置（定时任务使用）
    cron_expression VARCHAR(50),              -- Cron 表达式（如：0 */2 * * * 表示每 2 小时）
    enabled BOOLEAN DEFAULT TRUE,             -- 是否启用
    
    -- 统计信息
    total_runs INTEGER DEFAULT 0,             -- 总运行次数
    success_runs INTEGER DEFAULT 0,           -- 成功次数
    failed_runs INTEGER DEFAULT 0,            -- 失败次数
    last_run DATETIME,                        -- 上次执行时间
    next_run DATETIME,                        -- 下次计划执行时间
    total_analyzed INTEGER DEFAULT 0,         -- 累计分析新闻数
    
    -- 系统字段
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    created_by VARCHAR(50),                   -- 创建者
    is_deleted BOOLEAN DEFAULT FALSE          -- 软删除标记
);

-- 情绪分析任务执行日志表
CREATE TABLE IF NOT EXISTS sentiment_task_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    
    -- 任务信息
    task_config_id INTEGER,                   -- 关联的任务配置 ID
    task_name VARCHAR(100),                   -- 任务名称（冗余字段，方便查询）
    
    -- 执行结果
    status VARCHAR(20) DEFAULT 'running',     -- running/success/failed
    total_news INTEGER DEFAULT 0,             -- 待分析新闻数
    analyzed_count INTEGER DEFAULT 0,         -- 成功分析数
    failed_count INTEGER DEFAULT 0,           -- 失败数
    error_message TEXT,                       -- 错误信息
    
    -- 时间信息
    start_time DATETIME,                      -- 开始时间
    end_time DATETIME,                        -- 结束时间
    duration_seconds REAL,                    -- 执行时长（秒）
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    
    FOREIGN KEY (task_config_id) REFERENCES sentiment_task_config(id) ON DELETE CASCADE
);

-- 插入默认配置
INSERT OR IGNORE INTO config (key, value, description) VALUES 
    ('version', '1.0.0', '数据库版本'),
    ('retention_days', '90', '新闻保留天数'),
    ('auto_cleanup', 'false', '是否自动清理过期新闻');
"""


def get_schema() -> str:
    """获取数据库 schema"""
    return NEWS_SCHEMA


def init_database(db) -> None:
    """
    初始化数据库
    
    Args:
        db: Database 实例
    """
    db.init_schema(get_schema())
