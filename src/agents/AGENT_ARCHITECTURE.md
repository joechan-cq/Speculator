# Agent 继承结构

## 类层次

```
BaseAgent (src/agents/base_agent.py)
    └── ReActAgent (src/agents/react_agent.py)
            └── BaseAnalystAgent (src/agents/base_analyst_agent.py)
                    ├── DailyReportAgent  (src/agents/daily_report_agent/)
                    ├── AIStockAnalystAgent (src/agents/stock_analyst_agent/)
                    └── TradingAgent      (src/agents/trading_agent/)
```

## BaseAnalystAgent

所有分析类 Agent 的基类，负责：
- 注册通用工具（MarketData、FinancialData、Industry、Valuation、News、NewsAPI、Common、KlinePredictor）
- 管理 MCP 工具加载（可选，按配置启用）
- 提供统一的 `run()` 异步入口

子类只需设置：
- `name` / `description` — Agent 标识
- `system_prompt` — 角色提示词
- `max_iterations_default` — 最大推理轮次（可选）

## TradingAgent

继承 `BaseAnalystAgent`，额外特性：
- 额外注册 `AndroidControlTool`（设备截图/点击/输入）和 `TradeHistoryTool`（数据库读写）
- 通过 `analyze_and_trade(symbol, wakeup_context)` 异步入口启动单次完整对话
- 代码层拦截 LLM 的 JSON 输出：
  - `BUY / SELL` → 触发 `RiskValidator` 风控，风控通过后自动调用 `_auto_save_decision()` 写库
  - `WAKEUP` → 调用 `WakeupScheduler` 将唤醒任务写入数据库
  - `CANCEL / HOLD / DONE` → 直接反馈或终止循环
- 系统提示词来自 `prompt.md`，通过 `load_system_prompt()` 加载

## 工具列表

### 分析工具（BaseAnalystAgent 自动注册）

| 工具 | 文件 | 功能 |
|------|------|------|
| MarketDataTool | tools/market_data_tool.py | 实时行情、K 线 |
| FinancialDataTool | tools/financial_data_tool.py | 财务报表、指标 |
| IndustryTool | tools/industry_tool.py | 行业数据、同业对比 |
| ValuationTool | tools/valuation_tool.py | PE/PB 估值 |
| NewsTool | tools/news_tool.py | 新闻查询、情绪分析 |
| NewsAPITool | tools/news_api_tool.py | 外部新闻 API |
| CommonTool | tools/common_tool.py | 日期、通用工具 |
| KlinePredictorTool | tools/kline_predictor_tool.py | K 线趋势预测 |

### TradingAgent 专用工具

| 工具 | 文件 | 功能 |
|------|------|------|
| AndroidControlTool | tools/android_control_tool.py | 设备截图/控制 |
| TradeHistoryTool | trading_agent/trade_history_tool.py | 写入/查询交易历史、盈亏快照 |

### MCP 工具（可选）

通过 `src/agents/mcp/` 管理，支持 DuckDuckGo 搜索等外部 MCP Server。

## 创建自定义 Agent

```python
from src.agents.base_analyst_agent import BaseAnalystAgent

class MyAgent(BaseAnalystAgent):
    name = "my_agent"
    description = "自定义 Agent"
    system_prompt = "你是..."
    max_iterations_default = 15

agent = MyAgent()
result = await agent.run("分析 600519")
```
