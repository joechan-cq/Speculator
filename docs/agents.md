# AI 智能体系统

## 继承体系

```
BaseAgent（抽象基类）
    └── ReActAgent（ReAct 循环实现）
            └── BaseAnalystAgent（自动注册分析工具）
                    ├── DailyReportAgent     — 市场日报生成
                    ├── AIStockAnalystAgent  — 个股深度分析
                    ├── StockRecommendAgent  — 多因子推荐选股
                    └── TradingAgent         — 自动化交易（扩展工具集）
```

---

## 各类说明

### BaseAgent
抽象接口，定义 `init()` / `add_tool()` / `run()` 三个方法。

### ReActAgent
实现标准 ReAct（Reason + Act）循环：
1. 调用 LLM，获取 `Thought` + `Action`
2. 执行对应工具，获得 `Observation`
3. 将结果追加到对话历史，进入下一轮
4. LLM 返回最终答案时终止

支持流式（`execute_stream()`）和非流式（`execute()`）两种模式。

### BaseAnalystAgent
继承 ReActAgent，在初始化时自动注册以下分析工具：

| 工具类 | 提供的方法 |
|--------|------|
| `MarketDataTool` | 实时行情、K 线、基本信息 |
| `FinancialDataTool` | 财务报表、盈利能力指标 |
| `IndustryTool` | 行业对比、行业 K 线 |
| `ValuationTool` | PE/PB/PEG 估值分析 |
| `CommonTool` | 当前日期、交易日判断 |
| `KlinePredictorTool` | Kronos 价格预测 |
| `SmartNewsTool` | 本地新闻（带情绪）+ API 兜底 |

---

## SmartNewsTool — 新闻工具

本地优先，当天无数据时自动回退到 API 采集。

| 方法 | 参数 | 说明 |
|------|------|------|
| `get_stock_news` | `symbol, hours=24, limit=20` | 个股新闻 |
| `get_sector_news` | `sector_name, hours=24, limit=20` | 板块新闻 |
| `get_market_news` | `hours=24, limit=20` | 市场全局新闻 |

返回格式（每条新闻）：
```json
{
  "title": "...",
  "publish_time": "2026-06-05 10:30:00",
  "content": "前 300 字...",
  "sentiment_label": "positive",   // 本地数据有此字段
  "sentiment_score": 0.75          // 本地数据有此字段
}
```
`has_sentiment: true` 表示数据来自本地（含情绪标签），`false` 表示来自 API 兜底（无情绪标签）。

---

## LLM 客户端

`LLMClient` 封装 OpenAI-compatible 调用，配置在系统设置中维护：

| 参数 | 说明 |
|------|------|
| `api_key` | LLM API Key |
| `base_url` | API 地址（兼容 SiliconFlow、DeepSeek、Ollama 等） |
| `model` | 模型名称 |
| `temperature` | 采样温度，默认 0.7 |
| `max_tokens` | 最大输出 token 数 |

---

## MCP 扩展工具

通过 Model Context Protocol（MCP）动态加载外部工具服务。

已支持：
- **DuckDuckGo 搜索**：`duckduckgo-mcp-server`，用于联网搜索最新信息

MCP 配置在系统设置中管理，前端可查看各 MCP Server 状态。

---

## Trading Agent

### 职责
在 Android 设备上实现可视化量化交易：截图 → 识别持仓 → 分析市场 → 决策 → 执行操作。

### 专有工具

在 `BaseAnalystAgent` 工具基础上增加：

| 工具 | 说明 |
|------|------|
| `AndroidAgentTool` | Flash 子 Agent 控制 Android（截图不进主 context） |
| `TradeHistoryTool` | 查询历史交易记录（`trading_agent.sqlite`） |
| `LonghuTool` | 龙虎榜日榜 / 单股明细 / 机构席位 |
| `CandidatePoolTool` | 候选池：龙虎榜 + 回购 + 连跌 |
| `StrategyScanTool` | 一键选股（五档：短持深度 / 深超卖T+2 / 深超卖T+1 / 短持标准 / 中持深值），候选 + 信号 + 一票否决 + 入场规则分类 |
| `DipbuyScanTool` | 7.3 抄底全主板本地扫描（cum20d<-15 + 大阳线 + PE<30，T-1 判定） |
| `DailyMemoTool` | 日内备忘录读写（跨会话上下文） |
| `SubmitDecisionTool` | 提交最终决策（BUY / SELL / CANCEL / WAKEUP） |

### 决策类型

| Action | 说明 |
|--------|------|
| `BUY` | 买入指定股票 |
| `SELL` | 卖出指定股票 |
| `CANCEL` | 撤销挂单 |
| `WAKEUP` | 注册定时唤醒任务并**立即终止当前会话**（所有会话终止均以此结束） |

### 风控规则（risk_validator.py）

| 规则 | 阈值 | 说明 |
|------|------|------|
| 止损线 | -5% | `profit_loss < -0.05` → 强制拒绝买入 |
| 最大仓位 | 30% | `position_ratio ≥ 0.30` → 拒绝买入 |
| 最低现金 | 10% | `cash_available / total_assets < 0.10` → 拒绝买入 |
| 日交易频率 | ≤2次 | 当日累计 ≥ 2 次 → 拒绝 BUY/SELL |

> **Fail-closed 原则**：`position_data` 字段缺失时（截图识别不完整），BUY 操作直接拒绝而非跳过，SELL 方向风险低则放行。`position_data` 整体为 `None` 时同样拒绝 BUY。

### 唤醒调度

Trading Agent 支持 `WAKEUP` 操作注册定时任务，在指定时间重新激活 Agent 分析特定股票。

调度数据存储在 `trading_agent.sqlite` 的 `schedule` 表，唤醒服务（`wakeup_service.py`）在 FastAPI 启动时作为后台任务运行。

### 数据库

Trading Agent 使用独立的 SQLite 文件 `data/trading_agent.sqlite`：

| 表 | 内容 |
|----|------|
| `trade_decisions` | 所有交易决策记录 |
| `trade_history` | 实际执行的买卖记录 |
| `wakeup_tasks` | 定时唤醒任务 |

---

## DailyReportAgent

生成每日市场报告，包含：
- 主要指数涨跌
- 市场资金面分析
- 热点板块与个股
- 整体情绪判断

调用链：ReAct 循环 → MarketDataTool + SmartNewsTool → 生成 Markdown 报告

---

## AIStockAnalystAgent

对指定股票进行深度分析报告，包含：
- 技术面（K 线形态、预测趋势）
- 基本面（财报、估值）
- 行业对比
- 新闻情绪
- 综合评级

---

## StockRecommendAgent

多因子推荐选股，输出 Top 3 推荐和市场研判。支持指定行业或全市场，可选排除科创板。

- 代码：`src/agents/stock_recommend_agent/`
- 接口：`services/api/routes/stock_recommend.py`（`/stock-recommend/industries`、`/stock-recommend/stream` 流式输出）
- 前端：`/stock-recommend` 页面

调用链：
1. 确定行业：
   - 行业模式：用指定行业，先看它的资金流排名
   - 全市场模式：先看大盘状态（下行趋势直接给观望建议），再取资金净流入排名第 1 的行业；过滤后没有候选才换排名第 2 的行业，**只分析这一个行业**
2. 取成分股，排除 ST、股价 < 2 元，按当日成交额降序取前 5 只
3. 每只候选股调用 K 线（近 5 日涨幅、均线回踩）、Kronos 预测、主力资金、融资融券、估值、新闻情绪
4. 按多因子打分（板块资金、主力资金、Kronos、行业内涨幅排名、估值、新闻），输出 Top 3

---

## 快速使用示例

```python
from src.agents.stock_analyst_agent import AIStockAnalystAgent

agent = AIStockAnalystAgent(
    api_key="your-key",
    base_url="https://api.siliconflow.cn/v1",
    model="Qwen/Qwen2.5-72B-Instruct"
)

result = await agent.run("分析贵州茅台（600519）的投资价值")
print(result)
```
