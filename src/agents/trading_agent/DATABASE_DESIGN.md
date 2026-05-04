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

**实现方式**：
- 使用 SQLAlchemy ORM（而非原生 SQL）
- 继承 `src/storage/base.py` 的 `Base` 类
- 使用 `SQLAlchemyDatabase` 管理会话

---

### ORM 模型设计

#### 1. 交易决策模型 (Decision)

**用途**: 记录每次交易决策的完整信息

```python
from sqlalchemy import Column, String, Integer, Real, DateTime, Text, ForeignKey
from sqlalchemy.orm import relationship
from datetime import datetime
import json
from src.storage.base import Base


class Decision(Base):
    __tablename__ = 'decisions'
    
    # 基本信息
    decision_id = Column(String, primary_key=True)  # 决策唯一 ID
    timestamp = Column(DateTime, nullable=False)  # 决策时间
    stock_code = Column(String, nullable=False)  # 股票代码
    stock_name = Column(String, nullable=False)  # 股票名称
    action = Column(String, nullable=False)  # 操作类型：BUY/SELL/HOLD
    
    # 决策详情
    reason = Column(Text, nullable=False)  # 决策理由
    confidence = Column(Real, nullable=False)  # 置信度 (0.5-0.9)
    target_price = Column(Real)  # 目标价格
    volume = Column(Integer)  # 交易数量
    stop_loss = Column(Real)  # 止损价
    take_profit = Column(Real)  # 止盈价
    
    # 上下文数据（JSON 字符串）
    market_snapshot = Column(Text)  # JSON: 决策时市场快照
    signals = Column(Text)  # JSON: 各策略信号
    
    # 执行状态
    execution_status = Column(String, nullable=False)  # pending/executed/rejected/forced
    executed_price = Column(Real)  # 实际成交价
    executed_time = Column(DateTime)  # 实际执行时间
    profit_loss = Column(Real)  # 盈亏比例（平仓后）
    profit_loss_amount = Column(Real)  # 盈亏金额
    notes = Column(Text)  # 备注
    
    # 审计字段
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关联关系
    validations = relationship("RiskValidation", back_populates="decision")
    snapshots = relationship("PositionSnapshot", back_populates="decision")
    events = relationship("KeyEvent", back_populates="decision")
    
    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            'decision_id': self.decision_id,
            'timestamp': self.timestamp.isoformat(),
            'stock_code': self.stock_code,
            'stock_name': self.stock_name,
            'action': self.action,
            'reason': self.reason,
            'confidence': self.confidence,
            'execution_status': self.execution_status,
            'executed_price': self.executed_price,
            'profit_loss': self.profit_loss,
        }
```

**字段说明**：

| 字段名 | 类型 | 必填 | 说明 | 示例 |
|--------|------|------|------|------|
| `decision_id` | String | ✅ | 决策唯一 ID | `20260503_143000_001` |
| `timestamp` | DateTime | ✅ | 决策时间 | `2026-05-03 14:30:00` |
| `stock_code` | String | ✅ | 股票代码 | `600519` |
| `stock_name` | String | ✅ | 股票名称 | `贵州茅台` |
| `action` | String | ✅ | 操作类型 | `BUY` / `SELL` / `HOLD` |
| `reason` | Text | ✅ | 决策理由 | `多头趋势 + 资金流入` |
| `confidence` | Real | ✅ | 置信度 | `0.75` |
| `execution_status` | String | ✅ | 执行状态 | `pending` / `executed` |
| `executed_price` | Real | ❌ | 实际成交价 | `1800.5` |
| `profit_loss` | Real | ❌ | 盈亏比例 | `+2.3%` |

---

#### 2. 风控校验模型 (RiskValidation)

**用途**: 记录每次风控校验的详细结果

```python
class RiskValidation(Base):
    __tablename__ = 'risk_validations'
    
    # 基本信息
    validation_id = Column(String, primary_key=True)  # 校验唯一 ID
    decision_id = Column(String, ForeignKey('decisions.decision_id'), nullable=False)
    timestamp = Column(DateTime, nullable=False)  # 校验时间
    stock_code = Column(String, nullable=False)  # 股票代码
    action = Column(String, nullable=False)  # 原决策操作
    
    # 校验结果
    passed = Column(Integer, nullable=False)  # 是否通过 (1/0)
    stop_loss_check = Column(Integer, nullable=False)  # 止损检查结果
    position_check = Column(Integer, nullable=False)  # 仓位检查结果
    cash_check = Column(Integer, nullable=False)  # 现金检查结果
    frequency_check = Column(Integer, nullable=False)  # 频率检查结果
    
    # 详细信息
    reject_reason = Column(Text)  # 拒绝原因
    forced_action = Column(Text)  # JSON: 强制动作
    input_data = Column(Text)  # JSON: 校验输入数据摘要
    
    # 审计字段
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # 关联关系
    decision = relationship("Decision", back_populates="validations")
```

**字段说明**：

| 字段名 | 类型 | 必填 | 说明 | 示例 |
|--------|------|------|------|------|
| `validation_id` | String | ✅ | 校验唯一 ID | `VAL_20260503_143000_001` |
| `decision_id` | String | ✅ | 关联决策 ID | `20260503_143000_001` |
| `passed` | Integer | ✅ | 是否通过 | `1` / `0` |
| `stop_loss_check` | Integer | ✅ | 止损检查 | `1`（未触发） |
| `reject_reason` | Text | ❌ | 拒绝原因 | `仓位过重：55.5% > 30%` |
| `forced_action` | Text | ❌ | JSON: 强制动作 | `{"action": "SELL"}` |

---

#### 3. 持仓快照模型 (PositionSnapshot)

**用途**: 记录每次决策时的持仓状态

```python
class PositionSnapshot(Base):
    __tablename__ = 'positions_snapshots'
    
    # 基本信息
    snapshot_id = Column(String, primary_key=True)  # 快照唯一 ID
    timestamp = Column(DateTime, nullable=False)  # 快照时间
    decision_id = Column(String, ForeignKey('decisions.decision_id'), nullable=False)
    stock_code = Column(String, nullable=False)  # 股票代码
    stock_name = Column(String, nullable=False)  # 股票名称
    
    # 持仓数据
    volume = Column(Integer, nullable=False)  # 持仓数量
    cost_price = Column(Real, nullable=False)  # 成本价
    current_price = Column(Real, nullable=False)  # 当前价
    market_value = Column(Real, nullable=False)  # 市值
    profit_loss = Column(Real, nullable=False)  # 盈亏比例
    profit_loss_amount = Column(Real, nullable=False)  # 盈亏金额
    
    # 资金数据
    cash_available = Column(Real, nullable=False)  # 可用资金
    total_assets = Column(Real, nullable=False)  # 总资产
    position_ratio = Column(Real, nullable=False)  # 仓位占比
    
    # 关联关系
    decision = relationship("Decision", back_populates="snapshots")
```

**字段说明**：

| 字段名 | 类型 | 必填 | 说明 | 示例 |
|--------|------|------|------|------|
| `snapshot_id` | String | ✅ | 快照唯一 ID | `POS_20260503_093000` |
| `timestamp` | DateTime | ✅ | 快照时间 | `2026-05-03 09:30:00` |
| `volume` | Integer | ✅ | 持仓数量 | `100` |
| `cost_price` | Real | ✅ | 成本价 | `1750.0` |
| `current_price` | Real | ✅ | 当前价 | `1800.5` |
| `profit_loss` | Real | ✅ | 盈亏比例 | `+2.89%` |
| `position_ratio` | Real | ✅ | 仓位占比 | `47.3%` |

---

#### 4. 关键事件模型 (KeyEvent)

**用途**: 记录重要事件（永久保留）

```python
class KeyEvent(Base):
    __tablename__ = 'key_events'
    
    # 基本信息
    event_id = Column(String, primary_key=True)  # 事件唯一 ID
    timestamp = Column(DateTime, nullable=False)  # 事件时间
    event_type = Column(String, nullable=False)  # 事件类型
    severity = Column(String, nullable=False)  # 严重程度
    stock_code = Column(String, nullable=False)  # 股票代码
    description = Column(Text, nullable=False)  # 事件描述
    decision_id = Column(String, ForeignKey('decisions.decision_id'), nullable=False)
    
    # 详细信息
    details = Column(Text)  # JSON: 事件详情
    action_taken = Column(Text, nullable=False)  # 采取的行动
    follow_up = Column(Text)  # 后续跟踪
    
    # 关联关系
    decision = relationship("Decision", back_populates="events")
```

**字段说明**：

| 字段名 | 类型 | 必填 | 说明 | 示例 |
|--------|------|------|------|------|
| `event_id` | String | ✅ | 事件唯一 ID | `EVT_20260503_143000` |
| `event_type` | String | ✅ | 事件类型 | `STOP_LOSS` / `RISK_REJECT` |
| `severity` | String | ✅ | 严重程度 | `LOW` / `MEDIUM` / `HIGH` |
| `description` | Text | ✅ | 事件描述 | `触发止损规则，强制卖出` |
| `action_taken` | Text | ✅ | 采取的行动 | `强制卖出 100 股` |

---

## 🔍 数据库操作示例

### 使用方式

```python
from src.storage.sqlalchemy_db import SQLAlchemyDatabase
from src.agents.trading_agent.database.models import Decision, RiskValidation
from datetime import datetime
import json

# 获取数据库实例
db = SQLAlchemyDatabase('data/trading_logs.sqlite')
```

### 插入决策记录

```python
with db.session_scope() as session:
    # 创建决策对象
    decision = Decision(
        decision_id='20260503_143000_001',
        timestamp=datetime.now(),
        stock_code='600519',
        stock_name='贵州茅台',
        action='BUY',
        reason='多头趋势 + 资金流入 + 估值合理',
        confidence=0.75,
        target_price=1850.0,
        volume=100,
        stop_loss=1800.0,
        take_profit=1900.0,
        market_snapshot=json.dumps({'MA5': 1820, 'MA20': 1780}),
        signals=json.dumps({'trend': 'BUY', 'mean_reversion': 'HOLD'}),
        execution_status='pending'
    )
    
    # 添加到会话
    session.add(decision)
    # 提交由上下文管理器自动处理
```

### 更新执行状态

```python
with db.session_scope() as session:
    # 查询决策
    decision = session.query(Decision).filter(
        Decision.decision_id == '20260503_143000_001'
    ).first()
    
    if decision:
        # 更新状态
        decision.execution_status = 'executed'
        decision.executed_price = 1800.5
        decision.executed_time = datetime.now()
        # 提交由上下文管理器自动处理
```

### 查询历史记录（供 LLM 加载）

```python
from sqlalchemy import func, distinct

with db.session_scope() as session:
    # 查询最近 3 次决策（完整）
    recent_decisions = session.query(Decision).order_by(
        Decision.timestamp.desc()
    ).limit(3).all()
    
    # 查询今日统计
    today_stats = session.query(
        func.count(Decision.decision_id).label('total'),
        func.sum(func.case((Decision.action == 'BUY', 1), else_=0)).label('buy_count'),
        func.sum(func.case((Decision.action == 'SELL', 1), else_=0)).label('sell_count'),
        func.avg(Decision.profit_loss).label('avg_profit_loss')
    ).filter(
        func.date(Decision.timestamp) == datetime.now().date()
    ).first()
    
    # 查询历史表现
    history_stats = session.query(
        func.count(func.distinct(func.date(Decision.timestamp))).label('trading_days'),
        func.avg(Decision.profit_loss).label('avg_profit_loss'),
        func.max(Decision.profit_loss).label('max_profit'),
        func.min(Decision.profit_loss).label('min_loss')
    ).filter(
        Decision.profit_loss != None
    ).first()
```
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
