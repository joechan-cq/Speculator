# 交易操作记录数据库设计

## 📝 设计理念

### 存储方案选择

**从 Markdown 表格改为 SQLite 数据库**，原因：

- ✅ **需要频繁更新**：执行状态、盈亏数据需要实时更新
- ✅ **便于 LLM 查询**：支持 SQL 查询，方便 LLM 获取统计信息
- ✅ **支持复杂查询**：聚合、过滤、排序等操作
- ✅ **数据完整性**：外键约束、事务支持
- ✅ **易于备份**：单文件，易管理

### 核心思路

- ✅ 每次唤醒使用**新会话**（避免上下文膨胀）
- ✅ 持久化**所有交易操作记录**（SQLite 数据库）
- ✅ 下次启动时**加载历史记录**到上下文
- ✅ 实现**可追溯性**和**决策连续性**

---

## 💾 数据库设计

### 数据库文件

**位置**: `data/trading_logs.sqlite`

**特点**：
- 单文件，易备份
- 无需额外服务
- 支持 SQL 查询
- 支持事务
- 支持 JSON 字段

---

### 数据表结构

#### 1. 交易决策表 (decisions)

**用途**: 记录每次交易决策的完整信息

```sql
CREATE TABLE decisions (
    -- 基本信息
    decision_id TEXT PRIMARY KEY,          -- 决策唯一 ID（时间戳 + 序号）
    timestamp DATETIME NOT NULL,           -- 决策时间
    stock_code TEXT NOT NULL,              -- 股票代码
    stock_name TEXT NOT NULL,              -- 股票名称
    action TEXT NOT NULL,                  -- 操作类型：BUY/SELL/HOLD
    
    -- 决策详情
    reason TEXT NOT NULL,                  -- 决策理由
    confidence REAL NOT NULL,              -- 置信度 (0.5-0.9)
    target_price REAL,                     -- 目标价格
    volume INTEGER,                        -- 交易数量
    stop_loss REAL,                        -- 止损价
    take_profit REAL,                      -- 止盈价
    
    -- 上下文数据
    market_snapshot TEXT,                  -- JSON: 决策时市场快照
    signals TEXT,                          -- JSON: 各策略信号
    
    -- 执行状态
    execution_status TEXT NOT NULL,        -- pending/executed/rejected/forced
    executed_price REAL,                   -- 实际成交价
    executed_time DATETIME,                -- 实际执行时间
    profit_loss REAL,                      -- 盈亏比例（平仓后）
    profit_loss_amount REAL,               -- 盈亏金额
    notes TEXT,                            -- 备注
    
    -- 审计字段
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- 索引
CREATE INDEX idx_timestamp ON decisions(timestamp);
CREATE INDEX idx_stock_code ON decisions(stock_code);
CREATE INDEX idx_execution_status ON decisions(execution_status);
```

**字段说明**：

| 字段名 | 类型 | 必填 | 说明 | 示例 |
|--------|------|------|------|------|
| `decision_id` | TEXT | ✅ | 决策唯一 ID | `20260503_143000_001` |
| `timestamp` | DATETIME | ✅ | 决策时间 | `2026-05-03 14:30:00` |
| `stock_code` | TEXT | ✅ | 股票代码 | `600519` |
| `stock_name` | TEXT | ✅ | 股票名称 | `贵州茅台` |
| `action` | TEXT | ✅ | 操作类型 | `BUY` / `SELL` / `HOLD` |
| `reason` | TEXT | ✅ | 决策理由 | `多头趋势 + 资金流入` |
| `confidence` | REAL | ✅ | 置信度 | `0.75` |
| `execution_status` | TEXT | ✅ | 执行状态 | `pending` / `executed` |
| `executed_price` | REAL | ❌ | 实际成交价 | `1800.5` |
| `profit_loss` | REAL | ❌ | 盈亏比例 | `+2.3%` |

---

#### 2. 风控校验表 (risk_validations)

**用途**: 记录每次风控校验的详细结果

```sql
CREATE TABLE risk_validations (
    -- 基本信息
    validation_id TEXT PRIMARY KEY,        -- 校验唯一 ID
    decision_id TEXT NOT NULL,             -- 关联决策 ID（外键）
    timestamp DATETIME NOT NULL,           -- 校验时间
    stock_code TEXT NOT NULL,              -- 股票代码
    action TEXT NOT NULL,                  -- 原决策操作
    
    -- 校验结果
    passed BOOLEAN NOT NULL,               -- 是否通过
    stop_loss_check BOOLEAN NOT NULL,      -- 止损检查结果
    position_check BOOLEAN NOT NULL,       -- 仓位检查结果
    cash_check BOOLEAN NOT NULL,           -- 现金检查结果
    frequency_check BOOLEAN NOT NULL,      -- 频率检查结果
    
    -- 详细信息
    reject_reason TEXT,                    -- 拒绝原因
    forced_action TEXT,                    -- JSON: 强制动作
    input_data TEXT,                       -- JSON: 校验输入数据摘要
    
    -- 审计字段
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    
    FOREIGN KEY (decision_id) REFERENCES decisions(decision_id)
);

-- 索引
CREATE INDEX idx_decision_id ON risk_validations(decision_id);
CREATE INDEX idx_timestamp ON risk_validations(timestamp);
```

**字段说明**：

| 字段名 | 类型 | 必填 | 说明 | 示例 |
|--------|------|------|------|------|
| `validation_id` | TEXT | ✅ | 校验唯一 ID | `VAL_20260503_143000_001` |
| `decision_id` | TEXT | ✅ | 关联决策 ID | `20260503_143000_001` |
| `passed` | BOOLEAN | ✅ | 是否通过 | `true` / `false` |
| `stop_loss_check` | BOOLEAN | ✅ | 止损检查 | `true`（未触发） |
| `reject_reason` | TEXT | ❌ | 拒绝原因 | `仓位过重：55.5% > 30%` |
| `forced_action` | TEXT | ❌ | JSON: 强制动作 | `{"action": "SELL"}` |

---

#### 3. 持仓快照表 (positions_snapshots)

**用途**: 记录每次决策时的持仓状态

```sql
CREATE TABLE positions_snapshots (
    -- 基本信息
    snapshot_id TEXT PRIMARY KEY,          -- 快照唯一 ID
    timestamp DATETIME NOT NULL,           -- 快照时间
    decision_id TEXT NOT NULL,             -- 关联决策 ID（外键）
    stock_code TEXT NOT NULL,              -- 股票代码
    stock_name TEXT NOT NULL,              -- 股票名称
    
    -- 持仓数据
    volume INTEGER NOT NULL,               -- 持仓数量
    cost_price REAL NOT NULL,              -- 成本价
    current_price REAL NOT NULL,           -- 当前价
    market_value REAL NOT NULL,            -- 市值
    profit_loss REAL NOT NULL,             -- 盈亏比例
    profit_loss_amount REAL NOT NULL,      -- 盈亏金额
    
    -- 资金数据
    cash_available REAL NOT NULL,          -- 可用资金
    total_assets REAL NOT NULL,            -- 总资产
    position_ratio REAL NOT NULL,          -- 仓位占比
    
    FOREIGN KEY (decision_id) REFERENCES decisions(decision_id)
);

-- 索引
CREATE INDEX idx_timestamp ON positions_snapshots(timestamp);
CREATE INDEX idx_stock_code ON positions_snapshots(stock_code);
```

**字段说明**：

| 字段名 | 类型 | 必填 | 说明 | 示例 |
|--------|------|------|------|------|
| `snapshot_id` | TEXT | ✅ | 快照唯一 ID | `POS_20260503_093000` |
| `timestamp` | DATETIME | ✅ | 快照时间 | `2026-05-03 09:30:00` |
| `volume` | INTEGER | ✅ | 持仓数量 | `100` |
| `cost_price` | REAL | ✅ | 成本价 | `1750.0` |
| `current_price` | REAL | ✅ | 当前价 | `1800.5` |
| `profit_loss` | REAL | ✅ | 盈亏比例 | `+2.89%` |
| `position_ratio` | REAL | ✅ | 仓位占比 | `47.3%` |

---

#### 4. 关键事件表 (key_events)

**用途**: 记录重要事件（永久保留）

```sql
CREATE TABLE key_events (
    -- 基本信息
    event_id TEXT PRIMARY KEY,             -- 事件唯一 ID
    timestamp DATETIME NOT NULL,           -- 事件时间
    event_type TEXT NOT NULL,              -- 事件类型
    severity TEXT NOT NULL,                -- 严重程度
    stock_code TEXT NOT NULL,              -- 股票代码
    description TEXT NOT NULL,             -- 事件描述
    decision_id TEXT NOT NULL,             -- 关联决策 ID（外键）
    
    -- 详细信息
    details TEXT,                          -- JSON: 事件详情
    action_taken TEXT NOT NULL,            -- 采取的行动
    follow_up TEXT,                        -- 后续跟踪
    
    FOREIGN KEY (decision_id) REFERENCES decisions(decision_id)
);

-- 索引
CREATE INDEX idx_event_type ON key_events(event_type);
CREATE INDEX idx_timestamp ON key_events(timestamp);
```

**字段说明**：

| 字段名 | 类型 | 必填 | 说明 | 示例 |
|--------|------|------|------|------|
| `event_id` | TEXT | ✅ | 事件唯一 ID | `EVT_20260503_143000` |
| `event_type` | TEXT | ✅ | 事件类型 | `STOP_LOSS` / `RISK_REJECT` |
| `severity` | TEXT | ✅ | 严重程度 | `LOW` / `MEDIUM` / `HIGH` |
| `description` | TEXT | ✅ | 事件描述 | `触发止损规则，强制卖出` |
| `action_taken` | TEXT | ✅ | 采取的行动 | `强制卖出 100 股` |

---

## 🔍 数据库操作示例

### 插入决策记录

```python
import sqlite3
from datetime import datetime
import json

conn = sqlite3.connect('data/trading_logs.sqlite')
cursor = conn.cursor()

# 插入决策
cursor.execute('''
    INSERT INTO decisions (
        decision_id, timestamp, stock_code, stock_name, action,
        reason, confidence, target_price, volume, stop_loss,
        take_profit, market_snapshot, signals, execution_status
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
''', (
    '20260503_143000_001',
    datetime.now(),
    '600519',
    '贵州茅台',
    'BUY',
    '多头趋势 + 资金流入 + 估值合理',
    0.75,
    1850.0,
    100,
    1800.0,
    1900.0,
    json.dumps({'MA5': 1820, 'MA20': 1780}),
    json.dumps({'trend': 'BUY', 'mean_reversion': 'HOLD'}),
    'pending'
))

conn.commit()
```

### 更新执行状态

```python
# 执行完成后更新
cursor.execute('''
    UPDATE decisions
    SET execution_status = ?,
        executed_price = ?,
        executed_time = ?,
        updated_at = ?
    WHERE decision_id = ?
''', (
    'executed',
    1800.5,
    datetime.now(),
    datetime.now(),
    '20260503_143000_001'
))

conn.commit()
```

### 查询历史记录（供 LLM 加载）

```python
# 查询最近 3 次决策（完整）
cursor.execute('''
    SELECT decision_id, timestamp, stock_code, action, reason,
           confidence, execution_status, executed_price, profit_loss
    FROM decisions
    ORDER BY timestamp DESC
    LIMIT 3
''')
recent_decisions = cursor.fetchall()

# 查询今日统计
cursor.execute('''
    SELECT 
        COUNT(*) as total,
        SUM(CASE WHEN action = 'BUY' THEN 1 ELSE 0 END) as buy_count,
        SUM(CASE WHEN action = 'SELL' THEN 1 ELSE 0 END) as sell_count,
        AVG(profit_loss) as avg_profit_loss
    FROM decisions
    WHERE DATE(timestamp) = DATE('now')
''')
today_stats = cursor.fetchone()

# 查询历史表现
cursor.execute('''
    SELECT 
        COUNT(DISTINCT DATE(timestamp)) as trading_days,
        AVG(profit_loss) as avg_profit_loss,
        MAX(profit_loss) as max_profit,
        MIN(profit_loss) as min_loss
    FROM decisions
    WHERE profit_loss IS NOT NULL
''')
history_stats = cursor.fetchone()
```

### 查询关键事件

```python
# 查询最近 5 条关键事件
cursor.execute('''
    SELECT timestamp, event_type, stock_code, description, severity
    FROM key_events
    ORDER BY timestamp DESC
    LIMIT 5
''')
recent_events = cursor.fetchall()
```

---

## 📊 LLM 历史记录加载策略

### 分级加载规则

**最近 3 次决策** → 完整加载
```sql
SELECT * FROM decisions ORDER BY timestamp DESC LIMIT 3
```

**最近 10 次决策** → 摘要加载
```sql
SELECT decision_id, timestamp, stock_code, action, executed_price, profit_loss
FROM decisions ORDER BY timestamp DESC LIMIT 10
```

**历史统计** → 聚合查询
```sql
SELECT 
    COUNT(DISTINCT DATE(timestamp)) as trading_days,
    AVG(profit_loss) as avg_profit,
    COUNT(CASE WHEN profit_loss > 0 THEN 1 END) * 1.0 / COUNT(*) as win_rate
FROM decisions
WHERE profit_loss IS NOT NULL
```

---

### LLM 上下文注入示例

```python
def load_history_for_llm(conn) -> dict:
    """加载历史记录供 LLM 使用"""
    
    cursor = conn.cursor()
    
    # 最近 3 次决策（完整）
    cursor.execute('''
        SELECT decision_id, timestamp, stock_code, stock_name, action,
               reason, confidence, executed_price, profit_loss
        FROM decisions
        ORDER BY timestamp DESC
        LIMIT 3
    ''')
    recent = cursor.fetchall()
    
    # 今日统计
    cursor.execute('''
        SELECT 
            COUNT(*) as total,
            SUM(CASE WHEN action = 'BUY' THEN 1 ELSE 0 END) as buy_count,
            SUM(CASE WHEN action = 'SELL' THEN 1 ELSE 0 END) as sell_count,
            AVG(profit_loss) as avg_profit
        FROM decisions
        WHERE DATE(timestamp) = DATE('now')
    ''')
    today = cursor.fetchone()
    
    # 历史表现
    cursor.execute('''
        SELECT 
            COUNT(DISTINCT DATE(timestamp)) as days,
            AVG(profit_loss) as avg_profit,
            MAX(profit_loss) as max_profit,
            MIN(profit_loss) as min_loss
        FROM decisions
    ''')
    history = cursor.fetchone()
    
    # 关键事件
    cursor.execute('''
        SELECT timestamp, stock_code, description
        FROM key_events
        ORDER BY timestamp DESC
        LIMIT 5
    ''')
    events = cursor.fetchall()
    
    return {
        'recent_decisions': recent,
        'today_summary': today,
        'historical_performance': history,
        'key_events': events
    }
```

**注入到 LLM 上下文**：

```markdown
## 历史操作记录

### 最近 3 次决策
| 时间 | 股票 | 操作 | 理由 | 置信度 | 结果 |
|------|------|------|------|--------|------|
| 14:30 | 贵州茅台 | SELL | 趋势转弱 | 0.70 | 已执行，-0.6% |
| 10:00 | 宁德时代 | HOLD | 趋势不明 | 0.60 | 观望 |
| 09:30 | 贵州茅台 | BUY | 多头趋势 | 0.75 | 已执行，+2.3% |

### 今日统计
- 决策次数：8 次
- 买入/卖出/观望：3/2/3
- 平均盈亏：+3.5%

### 历史表现
- 交易天数：15 天
- 胜率：65%
- 平均盈利：+1.8%
- 最大回撤：-3.2%

### 关键事件
- 2026-05-03 14:30 - 贵州茅台 - 触发止损强制卖出
- 2026-05-02 10:00 - 宁德时代 - 风控拒绝买入（仓位超限）
```

---

## 🗄️ 数据库初始化

```python
def init_database(db_path: str = 'data/trading_logs.sqlite'):
    """初始化数据库表结构"""
    
    import sqlite3
    from pathlib import Path
    
    # 确保数据目录存在
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # 创建决策表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS decisions (
            decision_id TEXT PRIMARY KEY,
            timestamp DATETIME NOT NULL,
            stock_code TEXT NOT NULL,
            stock_name TEXT NOT NULL,
            action TEXT NOT NULL,
            reason TEXT NOT NULL,
            confidence REAL NOT NULL,
            target_price REAL,
            volume INTEGER,
            stop_loss REAL,
            take_profit REAL,
            market_snapshot TEXT,
            signals TEXT,
            execution_status TEXT NOT NULL,
            executed_price REAL,
            executed_time DATETIME,
            profit_loss REAL,
            profit_loss_amount REAL,
            notes TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # 创建风控校验表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS risk_validations (
            validation_id TEXT PRIMARY KEY,
            decision_id TEXT NOT NULL,
            timestamp DATETIME NOT NULL,
            stock_code TEXT NOT NULL,
            action TEXT NOT NULL,
            passed BOOLEAN NOT NULL,
            stop_loss_check BOOLEAN NOT NULL,
            position_check BOOLEAN NOT NULL,
            cash_check BOOLEAN NOT NULL,
            frequency_check BOOLEAN NOT NULL,
            reject_reason TEXT,
            forced_action TEXT,
            input_data TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (decision_id) REFERENCES decisions(decision_id)
        )
    ''')
    
    # 创建持仓快照表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS positions_snapshots (
            snapshot_id TEXT PRIMARY KEY,
            timestamp DATETIME NOT NULL,
            decision_id TEXT NOT NULL,
            stock_code TEXT NOT NULL,
            stock_name TEXT NOT NULL,
            volume INTEGER NOT NULL,
            cost_price REAL NOT NULL,
            current_price REAL NOT NULL,
            market_value REAL NOT NULL,
            profit_loss REAL NOT NULL,
            profit_loss_amount REAL NOT NULL,
            cash_available REAL NOT NULL,
            total_assets REAL NOT NULL,
            position_ratio REAL NOT NULL,
            FOREIGN KEY (decision_id) REFERENCES decisions(decision_id)
        )
    ''')
    
    # 创建关键事件表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS key_events (
            event_id TEXT PRIMARY KEY,
            timestamp DATETIME NOT NULL,
            event_type TEXT NOT NULL,
            severity TEXT NOT NULL,
            stock_code TEXT NOT NULL,
            description TEXT NOT NULL,
            decision_id TEXT NOT NULL,
            details TEXT,
            action_taken TEXT NOT NULL,
            follow_up TEXT,
            FOREIGN KEY (decision_id) REFERENCES decisions(decision_id)
        )
    ''')
    
    # 创建索引
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_timestamp ON decisions(timestamp)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_stock_code ON decisions(stock_code)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_execution_status ON decisions(execution_status)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_decision_id ON risk_validations(decision_id)')
    
    conn.commit()
    conn.close()
    
    print(f"数据库初始化完成：{db_path}")
```

---

## 📋 总结

### 数据库 vs Markdown 表格

| 特性 | SQLite 数据库 | Markdown 表格 |
|------|--------------|--------------|
| **更新便利性** | ✅ 支持 UPDATE，方便 | ❌ 需要重写整个文件 |
| **查询能力** | ✅ 支持 SQL，强大 | ❌ 只能顺序读取 |
| **聚合统计** | ✅ 支持 GROUP BY、AVG 等 | ❌ 需要手动计算 |
| **数据完整性** | ✅ 外键约束、事务 | ❌ 无约束 |
| **并发访问** | ✅ 支持读写锁 | ❌ 文件锁 |
| **备份管理** | ✅ 单文件 | ❌ 多文件 |
| **人类可读** | ⚠️ 需要工具查看 | ✅ 直接阅读 |

### 结论

**SQLite 数据库**更适合本场景，因为：
1. ✅ 需要频繁更新执行状态和盈亏数据
2. ✅ LLM 需要查询统计信息（胜率、平均盈利等）
3. ✅ 需要复杂查询（按日期、按股票、按状态）
4. ✅ 需要数据完整性和事务支持
