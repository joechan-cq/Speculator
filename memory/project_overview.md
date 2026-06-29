---
name: Speculator 项目概览
description: A股量化交易平台的架构、模块划分、技术栈和LLM配置
type: project
---

**项目名称**: Speculator - A股量化交易平台

**Why:** 整合新闻情绪分析、K线预测、AI Agent交易决策与Android自动化执行，实现A股量化交易全流程自动化。

**How to apply:** 理解各模块职责边界，新功能优先复用已有 BaseAnalystAgent/BaseTool 框架，数据获取走 AKShare。

## 技术栈
- 后端: Python + FastAPI + Celery + Redis + SQLite(SQLAlchemy)
- 前端: Vue 3 + Vite + Element Plus，端口 3088
- API Server: FastAPI，端口 8188
- LLM: 阿里云 DashScope（qwen3.6-flash），情绪分析 max_tokens=500，Agent max_tokens=8000
- 数据源: AKShare
- K线预测模型: Kronos (NeoQuasar/Kronos-small)

## 核心模块
- `src/market_data/` — 行情、K线、财务、行业、估值、资金流向（AKShare封装）
- `src/collector/` — 定时新闻采集任务
- `src/sentiment/` — LLM驱动的新闻情绪分析
- `src/predictor/` — Kronos模型K线预测
- `src/agents/` — AI Agent框架（基于ReAct）
  - `base_analyst_agent.py` — 共享工具基类（MarketData/Financial/Industry/Valuation/News/KlinePredictor/MCP）
  - `trading_agent/` — 自动化交易Agent（最近在重点开发）
  - `stock_analyst_agent/` — 定向股票分析
  - `daily_report_agent/` — 日报生成
- `src/executor/mobile_control/` — scrcpy Android设备控制，用于在手机APP上执行实际交易
- `services/api/` — FastAPI后端，含WebSocket实时推送

## Trading Agent 关键设计
- 单次对话保持完整LLM记忆（非多轮无记忆）
- Action类型: BUY/SELL/HOLD/CANCEL/WAKEUP/DONE
- 风控规则: 止损5%强制卖出、单股仓位≤30%、现金≥10%、单日≤2次交易（CANCEL不计）
- WAKEUP: LLM可调度未来唤醒时间，通过APScheduler或task_checker.py轮询实现
- TradeHistoryTool: LLM通过工具调用操作交易记录数据库
- 数据库: SQLite，trading_logs.sqlite，含 decisions/validations/wakeup_tasks 表

## MCP配置
- DuckDuckGo MCP Server 用于网络搜索，端口8555

## 前端页面路由
系统状态 / 新闻任务管理 / K线预测 / AI股票分析 / Trading Agent测试 / 日报管理 / LLM调试 / 数据查看 / 日志查看 / 系统设置
