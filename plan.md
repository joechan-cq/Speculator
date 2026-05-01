# 项目计划

## 已完成任务
- ✅ 检查并修复 src 目录下过时的代码注释
- ✅ 清理 executor 模块，删除 TradingAgent 和 TradingController 交易业务代码，保留 DeviceController 设备控制能力
- ✅ 1.1 封装 AndroidControlTool（懒加载连接模式）
- ✅ 创建 LLM & Tool 调试页面（前端 + 后端 API）
- ✅ MCP (Model Context Protocol) 集成与工具调用
- ✅ 完善 market_data 模块（新增市场概览、指数数据、情绪指标等）
- ✅ 完善 agents/tools 工具（新增 10+ 个投资分析工具）

---

## 日报系统数据支持

> 目标：根据日报提示词需求，完善市场数据模块和工具

### 已完成
- [x] **market_data 模块新增功能**
  - [x] market_overview.py：市场概览服务
    - get_main_indices()：主要指数实时行情
    - get_index_kline()：指数 K 线数据
    - get_market_sentiment()：市场情绪指标（涨跌家数、涨停跌停、北向资金）
    - get_market_breadth()：市场广度指标（ADL、创新高/新低、超买/超卖）
    - get_market_activity()：市场活跃度（成交量、成交额、换手率）
    - get_profit_effect()：赚钱效应（平均涨跌幅、上涨比例）
    - get_global_indices()：全球主要股指
    - get_commodity_prices()：大宗商品价格
    - get_exchange_rate()：人民币汇率
  
  - [x] industry_data.py 新增方法
    - get_industry_fund_flow_rank()：行业资金流排行榜
  
  - [x] __init__.py 新增便捷函数
    - get_market_overview()：获取完整市场概览
    - get_main_indices()：获取主要指数
    - get_index_kline()：获取指数 K 线
    - get_market_sentiment()：获取市场情绪
    - get_global_indices()：获取全球股指
    - get_commodity_prices()：获取大宗商品价格
    - get_exchange_rate()：获取汇率

- [x] **agents/tools 工具新增功能**
  - [x] market_data_tool.py 新增 10+ 个工具方法
    - market_overview：市场概览数据
    - index_quote：指数实时行情
    - index_kline：指数 K 线数据
    - market_sentiment：市场情绪指标
    - sector_rank：板块排行榜（领涨/领跌）
    - main_force_flow：主力资金流向
    - northbound_flow：北向资金数据
    - dragon_tiger_list：龙虎榜数据
    - valuation：股票估值指标
    - financial_indicators：财务指标
    - global_indices：全球股指和大宗商品

### 数据覆盖范围
✅ 市场概览（指数、情绪、广度、活跃度、赚钱效应）
✅ 板块热点分析（领涨/领跌板块、资金流向）
✅ 资金流向（主力、北向、龙虎榜）
✅ 估值分析（PE/PB、历史分位）
✅ 全球市场联动（外盘、期货、汇率、大宗商品）
✅ 财务指标（ROE、营收、净利润等）

---

## MCP 集成与工具调用

> 目标：集成 MCP 协议，支持通过 MCP Server 扩展工具能力

### 已完成
- [x] **MCP 核心架构**
  - MCPClient：支持 SSE 和 stdio 两种连接方式
  - MCPToolConfig：MCP Server 配置模型
  - MCPRegistry：MCP 工具注册中心
  - MCPToolLoader：MCP 工具加载器

- [x] **MCP Server 管理**
  - MCPServerManager：进程生命周期管理
  - 系统初始化时自动启动 MCP Server
  - 系统关闭时自动清理 MCP Server
  - 端口从 config.yaml 读取

- [x] **前端 MCP 状态显示**
  - 系统状态页面显示 MCP Server 运行状态
  - 支持刷新和查看详情
  - 进程状态和端口占用双重检测

- [x] **LLM 调试页面 MCP 集成**
  - 支持选择启用 MCP Server
  - 动态加载 MCP 工具到工具列表
  - 工具调用时正确区分传统工具和 MCP 工具
  - CallToolResult 正确序列化为 JSON

- [x] **MCP 工具调用修复**
  - 修复 Python 闭包问题（tool_name 变量捕获）
  - 修复 SSE 连接上下文管理问题
  - 修复 MCP Server 状态检测不准确问题
  - 修复管道阻塞导致进程异常问题

### 当前配置
- DuckDuckGo MCP Server（SSE 模式，端口 8555）
  - search：网页搜索工具
  - fetch_content：网页内容提取工具

---

## LLM & Tool 调试功能

> 目标：提供一个独立的调试页面，用于测试 LLM 模型和工具调用

### 已完成
- [x] 前端调试页面（聊天式交互界面）
- [x] LLM 配置面板（Base URL、API Key、模型、Temperature、Max Tokens）
- [x] 工具选择面板（勾选需要注入的工具）
- [x] 配置持久化（localStorage + 后端内存存储）
- [x] 后端 SSE 流式对话 API
- [x] 多轮工具调用支持（自动循环执行工具调用）
- [x] 路由和菜单集成
- [x] 支持多轮对话上下文保持
- [x] 支持上传截图进行 VLM 分析

---

## Android 设备自动化交易功能

> 目标：让 Agent 能够控制连接的 Android 设备，通过操作交易 APP 实现自动化交易

### Phase 1：基础能力封装

- [x] **1.1 封装 AndroidControlTool**
  - 继承 BaseTool 基类
  - 整合 DeviceController 的设备控制能力
  - 实现工具方法：observe(), tap(), input_text(), swipe(), press_key(), wait()
  - 添加设备连接状态管理

- [ ] **1.2 注册到 AI Agent**
  - AndroidControlTool 暂不注册到 AIStockAnalystAgent
  - 待交易执行 Agent 创建后，注册到交易 Agent
  - AIStockAnalystAgent 专注于股票分析，不包含设备控制能力

### Phase 2：交易流程自动化

- [ ] **2.1 定义交易流程状态机**
  - 定义标准交易流程：打开APP → 登录 → 进入交易页 → 输入代码 → 确认价格数量 → 提交 → 验证
  - 每个状态定义预期页面特征和下一步操作
  - 支持流程中断和恢复

- [ ] **2.2 实现操作确认机制**
  - 关键操作前 Agent 复述操作内容
  - 操作后截图验证页面变化
  - 不符合预期时自动重试或报错

- [ ] **2.3 异常处理机制**
  - 处理弹窗（登录过期、网络错误、确认对话框）
  - 处理页面加载延迟
  - 操作失败重试策略

### Phase 3：安全与优化

- [ ] **3.1 安全边界**
  - 单笔交易金额限制
  - 每日交易次数限制
  - 关键操作人工审核开关
  - 操作日志完整记录

- [ ] **3.2 UI 模板库**
  - 建立常见交易 APP 的页面模板
  - 固定按钮位置缓存（买入、卖出、确认等）
  - 支持多分辨率适配

- [ ] **3.3 性能优化**
  - 截图压缩和缓存
  - VLM 调用优化（减少不必要的分析）
  - 操作响应速度优化

### Phase 4：集成与测试

- [ ] **4.1 端到端测试**
  - 模拟完整交易流程
  - 测试异常场景处理
  - 验证安全性和准确性

- [ ] **4.2 与现有系统集成**
  - 与股票分析 Agent 联动
  - 根据分析结果自动触发交易
  - 交易结果反馈到分析系统

---

## 待讨论事项

- [ ] 交易策略与执行如何解耦？

---

## 日报 Agent 功能

> 目标：每天早上 8 点自动生成 A 股市场日报，包含市场分析、板块热点、新闻情绪、个股分析和投资策略

### 日报内容结构

1. **市场概览** - 主要指数、情绪指标、市场特征
2. **板块热点分析** - 领涨/领跌板块、板块轮动
3. **新闻与情绪分析** - 重大新闻、行业动态、情绪统计
4. **重点关注标的分析** - 用户自选股票分析、异动提醒
5. **大盘走势预判** - 技术面、资金面、今日展望
6. **投资策略建议** - 配置方向、操作策略、风险提示
7. **今日关注要点** - 重要事件、技术关键位、板块关注

### 技术实现

- [x] **1.1 创建 DailyReportAgent**
  - 继承 ReActAgent
  - 注册现有工具（NewsTool, MarketDataTool, IndustryTool, KlinePredictorTool）
  - AI 自主调用工具获取数据
  - 根据 Prompt 生成结构化日报

- [x] **1.2 编写日报 Prompt 模板**
  - 定义日报内容结构
  - 指导 LLM 生成专业分析

- [x] **1.3 创建 DailyReportTask**
  - 继承 BaseTask
  - 系统初始化时自动创建（单例，不需要新建）
  - 支持 Cron 表达式（默认每天 8 点）
  - 可启用/禁用

- [x] **1.4 数据库设计**
  - 创建 daily_report_config 表（存储配置）
  - 创建 daily_reports 表（存储日报内容）
  - 创建 daily_report_logs 表（记录执行日志）
    - 字段：id, task_id, status, start_time, end_time, error_message, tool_calls, created_at
    - 记录每次执行的开始/结束时间、状态、错误信息、工具调用情况

- [x] **1.5 API 接口**
  - 获取/更新配置
  - 启用/禁用任务
  - 获取日报列表
  - 获取单条日报详情
  - 手动触发生成日报

- [x] **1.6 前端配置页面**
  - 触发时间配置（Cron 表达式）
  - 关注板块配置
  - 关注股票配置
  - K 线预测参数
  - 启用/禁用开关

- [x] **1.7 前端日报列表页面**
  - 日报列表展示（按日期倒序）
  - 日报详情查看
  - Markdown 渲染