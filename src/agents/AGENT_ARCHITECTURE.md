# Agent 继承结构说明

## 架构设计

```
ReActAgent (基类)
    ↓
BaseAnalystAgent (通用分析 Agent 基类)
    ↓
    ├── DailyReportAgent (日报 Agent)
    ├── AIStockAnalystAgent (股票分析 Agent)
    └── 自定义 Agent（如 IndustryAnalystAgent）
```

## BaseAnalystAgent 特性

### 共享能力

1. **统一的工具注册逻辑**
   - 自动注册所有常用工具（MarketData、FinancialData、Industry、Valuation、News 等）
   - 支持 MCP 工具注册
   - 支持自定义工具

2. **统一的 MCP 管理**
   - 支持启用/禁用 MCP
   - 支持配置 MCP Server 列表
   - 自动从配置文件加载 MCP 工具

3. **统一的执行流程**
   - 统一的 `run()` 方法接口
   - 自动构建系统提示词
   - 统一的日志记录

### 子类只需关注

1. **设置不同的提示词** - 定义 Agent 的角色和行为
2. **配置迭代次数** - 根据任务复杂度设置
3. **可选的自定义逻辑** - 如预处理、后处理等

## 使用示例

### 1. 使用现有的 Agent

```python
from src.agents.daily_report_agent import DailyReportAgent
from src.agents.stock_analyst_agent import AIStockAnalystAgent

# 创建日报 Agent
daily_agent = DailyReportAgent()
report = daily_agent.run("生成今日 A 股市场日报")

# 创建股票分析 Agent
stock_agent = AIStockAnalystAgent()
analysis = stock_agent.run("分析贵州茅台 600519")
```

### 2. 创建自定义 Agent

```python
from src.agents.base_analyst_agent import BaseAnalystAgent

# 定义自定义提示词
MY_CUSTOM_PROMPT = """
你是一个专业的量化分析师。
你的任务是基于技术面和基本面数据，给出客观的投资建议。
"""

class QuantAnalystAgent(BaseAnalystAgent):
    name = "quant_analyst_agent"
    description = "量化分析专家"
    system_prompt = MY_CUSTOM_PROMPT
    max_iterations_default = 12

# 使用
agent = QuantAnalystAgent()
result = agent.run("分析宁德时代 300750")
```

### 3. 配置 MCP

```python
# 启用 MCP，使用默认配置
agent = DailyReportAgent(enable_mcp=True)

# 启用 MCP，使用指定 Server
agent = DailyReportAgent(
    enable_mcp=True,
    mcp_servers=["duckduckgo", "custom_server"]
)

# 禁用 MCP
agent = DailyReportAgent(enable_mcp=False)
```

### 4. 自定义工具

```python
from src.agents.base_tool import BaseTool

class MyCustomTool(BaseTool):
    name = "my_custom_tool"
    description = "我的自定义工具"
    
    def execute(self, **kwargs):
        return "自定义工具执行结果"

# 使用自定义工具创建 Agent
custom_tool = MyCustomTool()
agent = DailyReportAgent(custom_tools=[custom_tool])
```

## 类属性说明

### BaseAnalystAgent 属性

| 属性 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `name` | str | - | Agent 名称 |
| `description` | str | - | Agent 描述 |
| `system_prompt` | str | - | 系统提示词（必须设置） |
| `enable_traditional_tools` | bool | True | 是否启用传统工具 |
| `enable_mcp` | bool | True | 是否启用 MCP 工具 |
| `mcp_servers_config` | List[str] | None | MCP Server 配置 |

### 初始化参数

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `llm_client` | LLMClient | None | LLM 客户端 |
| `max_iterations` | int | 15 | 最大迭代次数 |
| `enable_cache` | bool | True | 是否启用缓存 |
| `enable_mcp` | bool | None | 是否启用 MCP（覆盖类属性） |
| `mcp_servers` | List[str] | None | MCP Server 列表（覆盖类属性） |
| `custom_tools` | List | None | 自定义工具列表 |

## 扩展建议

### 可以创建的 Agent 类型

1. **行业分析 Agent** - 专注于行业层面分析
2. **量化分析 Agent** - 专注于量化策略和回测
3. **新闻分析 Agent** - 专注于新闻情绪分析
4. **估值分析 Agent** - 专注于估值建模
5. **技术分析 Agent** - 专注于技术指标分析
6. **投资组合 Agent** - 专注于投资组合优化

### 最佳实践

1. **提示词设计**
   - 明确 Agent 角色和任务
   - 列出关键分析维度
   - 强调注意事项（如不承诺收益）

2. **迭代次数设置**
   - 简单任务：5-10 次
   - 复杂任务：15-20 次
   - 深度分析：20+ 次

3. **工具配置**
   - 默认启用所有传统工具
   - 根据需要启用 MCP 工具
   - 自定义工具补充特殊能力

4. **错误处理**
   - 在 `_run()` 方法中添加预处理/后处理
   - 记录详细日志
   - 提供友好的错误提示

## 工具列表

### 传统工具（自动注册）

- `MarketDataTool` - 行情数据
- `FinancialDataTool` - 财务数据
- `IndustryTool` - 行业数据
- `ValuationTool` - 估值分析
- `NewsTool` - 新闻情绪
- `NewsAPITool` - 新闻 API
- `CommonTool` - 通用工具
- `KlinePredictorTool` - K 线预测

### MCP 工具（可选）

- DuckDuckGo Search - 网络搜索
- 其他 MCP Server 提供的工具

## 迁移指南

### 从旧版本迁移

如果你之前直接使用 `ReActAgent`，现在可以迁移到 `BaseAnalystAgent`：

**旧代码：**
```python
from src.agents.react_agent import ReActAgent

class MyAgent(ReActAgent):
    def _initialize(self):
        # 手动注册所有工具
        self.register_tool(...)
```

**新代码：**
```python
from src.agents.base_analyst_agent import BaseAnalystAgent

class MyAgent(BaseAnalystAgent):
    name = "my_agent"
    description = "我的 Agent"
    system_prompt = "你的提示词"
    # 工具自动注册，无需手动注册
```

### 优势

- ✅ 代码更简洁
- ✅ 工具自动注册
- ✅ 统一的接口
- ✅ 更容易维护
- ✅ 更容易扩展
