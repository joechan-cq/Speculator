# src/agents 模块

## 目录结构

```
src/agents/
├── base_agent.py                    # Agent 抽象基类
├── base_analyst_agent.py            # 分析类 Agent 基类（自动注册所有工具）
├── react_agent.py                   # ReAct 推理循环实现
├── base_tool.py                     # Tool 抽象基类 + 注册表
├── llm_client.py                    # LLM 客户端封装
│
├── tools/                           # 通用工具（BaseAnalystAgent 自动注册）
│   ├── market_data_tool.py          # 实时行情、K 线
│   ├── financial_data_tool.py       # 财务报表、指标
│   ├── industry_tool.py             # 行业数据、同业对比
│   ├── valuation_tool.py            # PE/PB 估值
│   ├── news_tool.py                 # 新闻查询、情绪分析
│   ├── news_api_tool.py             # 外部新闻 API
│   ├── common_tool.py               # 日期等通用工具
│   ├── kline_predictor_tool.py      # K 线趋势预测
│   └── android_control_tool.py      # Android 设备截图/控制（TradingAgent 专用）
│
├── mcp/                             # MCP 工具管理
│   ├── client.py                    # MCP 客户端
│   ├── mcp_config.py                # MCP 配置
│   ├── mcp_tool.py                  # MCP Tool 封装
│   ├── registry.py                  # MCP 工具注册表
│   ├── server_manager.py            # MCP Server 生命周期管理
│   └── tool_loader.py               # MCP 工具加载器
│
├── daily_report_agent/              # 日报 Agent
│   ├── ai_agent.py
│   └── prompts.py
│
├── stock_analyst_agent/             # 股票分析 Agent
│   ├── ai_agent.py
│   ├── models.py
│   └── prompts.py
│
├── trading_agent/                   # 自动化交易 Agent
│   ├── trading_agent.py             # 主 Agent（对话循环 + 决策拦截）
│   ├── risk_validator.py            # 风控校验
│   ├── trade_history_tool.py        # LLM 可调用的数据库工具
│   ├── scheduler.py                 # 唤醒任务写入器（WakeupScheduler）
│   ├── wakeup_service.py            # 唤醒任务执行服务（WakeupService）
│   ├── prompt.md                    # 系统提示词
│   └── database/                   # 数据库层（独立 SQLite：data/trading_agent.sqlite）
│       ├── models.py                # Decision / OrderStatus / PnlSnapshot / PnlPosition / KeyEvent
│       ├── schedule_models.py       # WakeupTask
│       ├── db_manager.py            # 写操作
│       ├── history_query.py         # 读操作
│       └── init_db.py               # 建表
│
└── skills/                          # Agent 技能定义
```

## 快速使用

### 日报 Agent

```python
from src.agents.daily_report_agent import DailyReportAgent

agent = DailyReportAgent()
result = await agent.run("生成今日 A 股市场日报")
```

### 股票分析 Agent

```python
from src.agents.stock_analyst_agent import AIStockAnalystAgent

agent = AIStockAnalystAgent()
result = await agent.run("分析贵州茅台 600519")
```

### 交易 Agent

```python
from src.agents.trading_agent import TradingAgent

agent = TradingAgent(llm_client=llm)
async for event in agent.analyze_and_trade(symbol="600519"):
    print(event)
```

### 启用 MCP 工具

```python
agent = DailyReportAgent(enable_mcp=True, mcp_servers=["duckduckgo"])
```

## 架构说明

详见 [AGENT_ARCHITECTURE.md](AGENT_ARCHITECTURE.md)。

交易 Agent 的完整设计见 [trading_agent/ARCHITECTURE.md](trading_agent/ARCHITECTURE.md)。
