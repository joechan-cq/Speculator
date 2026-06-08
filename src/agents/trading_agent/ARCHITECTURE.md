# 自动化交易 Agent 架构

## 核心理念

单次对话，完整流程。一次 `analyze_and_trade()` 调用保持完整对话记忆，LLM 自主决策——代码只做三件事：风控拦截、数据库写入、系统反馈注入。

---

## 文件结构

```
trading_agent/
├── trading_agent.py       # 主 Agent：对话循环 + 决策拦截
├── risk_validator.py      # 风控校验（仓位/止损/频率/资金）
├── trade_history_tool.py  # LLM 可调用的数据库工具
├── scheduler.py           # WakeupScheduler：写入唤醒任务到 DB
├── wakeup_service.py      # WakeupService：轮询 DB，到期执行唤醒
├── prompt.md              # 系统提示词
└── database/
    ├── models.py          # ORM 模型
    ├── schedule_models.py # WakeupTask 模型
    ├── db_manager.py      # 写操作
    ├── history_query.py   # 读操作
    └── init_db.py         # 建表（trading_agent.sqlite）
```

数据库文件：`data/trading_agent.sqlite`（独立于系统主库）

---

## 启动流程

```
app.py startup
    ↓
wakeup_service.start()          # 后台轮询，每 30s 检查到期唤醒任务
    ↓
（等待用户/系统触发交易）
    ↓
agent.analyze_and_trade(symbol, wakeup_context)
    ↓
_build_initial_prompt()         # 读取历史记录，构建初始 prompt
    ↓
进入对话循环
```

---

## 对话循环

```
构建初始 prompt（历史决策 + 当前任务）
    ↓
┌─────────────────────────────────────────────┐
│  LLM 推理                                    │
│    ↓                                         │
│  ① 工具调用                                  │
│     → 执行工具，结果注入对话，继续            │
│                                              │
│  ② BUY / SELL 决策                           │
│     → 风控校验（RiskValidator）              │
│     → 通过：_auto_save_decision() 写库       │
│             注入"风控通过 + decision_id"反馈  │
│     → 拒绝：注入拒绝原因和建议，继续         │
│                                              │
│  ③ WAKEUP 决策                               │
│     → WakeupScheduler 写入 wakeup_tasks 表   │
│     → 注入"唤醒任务已安排"反馈，继续         │
│                                              │
│  ④ CANCEL / HOLD                             │
│     → 直接注入允许反馈，继续                 │
│                                              │
│  ⑤ DONE                                      │
│     → 退出循环                               │
└─────────────────────────────────────────────┘
```

---

## 数据库模型

| 表 | 模型 | 说明 |
|----|------|------|
| decisions | Decision | 交易决策主表（action/reason/stock_code/volume...） |
| order_statuses | OrderStatus | 订单状态（submitted/filled/cancelled...） |
| risk_validations | RiskValidation | 风控校验记录 |
| key_events | KeyEvent | 重要事件（关联 decision） |
| pnl_snapshots | PnlSnapshot | 持仓盈亏快照（与决策无关，时间序列） |
| pnl_positions | PnlPosition | 快照中每个持仓的明细 |
| wakeup_tasks | WakeupTask | 唤醒任务队列 |

### Decision 写入时机

风控通过时，系统自动调用 `_auto_save_decision()` 写入 Decision + OrderStatus（status=pending），LLM 交易完成后通过 `TradeHistoryTool.update_order()` 更新状态。**LLM 不需要调用 insert_decision。**

### PnlSnapshot

LLM 通过 `TradeHistoryTool.record_pnl_snapshot()` 在截图识别持仓页面后写入，与具体决策无关，用于盈亏趋势分析。

---

## TradeHistoryTool（LLM 可调用）

| 方法 | 说明 |
|------|------|
| `insert_decision` | 补录决策（通常不需要，系统自动写入） |
| `update_order` | 更新订单状态（交易确认后调用） |
| `record_pnl_snapshot` | 记录持仓盈亏快照（截图后调用） |
| `query_history` | 查询历史决策（mode: recent/today_summary/full） |
| `query_pnl_trend` | 查询盈亏趋势（按标的或全局） |

---

## 唤醒机制

```
LLM 输出 WAKEUP 决策
    ↓
WakeupScheduler.schedule_wakeup() 写入 wakeup_tasks 表
    ↓
（等待到期）
    ↓
WakeupService（后台轮询，30s 间隔）发现到期任务
    ↓
原子标记为 running，异步执行 TradingAgent.analyze_and_trade()
    ↓
执行完成 → 标记 executed；失败 → 标记 failed
```

---

## 历史记录读取

`history_query.load_history_for_llm()` 返回以下内容，注入初始 prompt：

| 字段 | 内容 |
|------|------|
| pending_orders | 未完成订单（submitted/partial_filled） |
| recent_decisions | 最近 N 条决策（含 reason） |
| today_summary | 今日交易汇总 |
| pnl_trend | 最近 N 条盈亏快照 |
| key_events | 近期关键事件 |

---

## 风控规则（RiskValidator）

| 规则 | 阈值 | Fail-closed |
|------|------|-------------|
| 止损线 | profit_loss < -5% | BUY 缺字段 → 拒绝；SELL 缺字段 → 放行 |
| 单股最大仓位 | position_ratio ≥ 30% | 缺字段 → 拒绝买入 |
| 最低现金比例 | cash/total < 10% | 缺字段 → 拒绝买入 |
| 日交易频率 | 当日 ≥ 2 次 | — |

所有持仓数据来源于 LLM 截图解析（`position_data`）。字段缺失时 BUY 操作 fail-closed 拒绝，SELL 方向风险低则放行。
