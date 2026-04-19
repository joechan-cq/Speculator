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
