# 架构问题记录

> 记录时间：2026-05-27  
> 基于代码评审发现，按优先级排序

---

## P0 · 严重缺陷

### [ARCH-01] ReActAgent 工具调用只允许一轮 ✅ 已修复

**文件**：`src/agents/react_agent.py`, `src/agents/trading_agent/trading_agent.py`

**问题（原）**：
`has_tool_call` 标记在第一次工具调用后置为 `True`，本意是清空 tools 让 LLM 直接输出最终结果。由于 `tools_to_use if tools_to_use else None` 的逻辑漏洞（`[]` 是 falsy，最终仍传 `None` 进 `_call_llm`，再被转回完整工具列表），该标记实际是死代码，运行时工具仍可多轮调用。

但存在真实 bug：每次工具调用后，LLM 返回的 assistant 消息（含 `tool_calls` 字段）**未追加进 `_messages`**，导致后续轮次的上下文缺少 `assistant → tool` 的标准序列，发送给 API 的对话历史是畸形的。

**修复（2026-05-27）**：
- 删除 `has_tool_call` 死代码及相关 `tools_to_use` 赋值
- `execute()` 和 `execute_stream()` 中，在执行工具前先将 `response`（assistant 消息）追加进 `self._messages`
- `TradingAgent._execute_trading_loop()` 同样修复 assistant 消息追加

---

## P1 · 稳定性风险

### [ARCH-02] 工具函数同步调用阻塞事件循环

**文件**：`src/agents/react_agent.py:563`, `src/agents/trading_agent/trading_agent.py:678`

**问题**：
```python
result = tool.func(**arguments)  # 同步调用
```
Agent 框架本身是 async 的，但工具函数（AKShare 网络请求、数据库操作）以同步方式直接调用，会阻塞整个事件循环。在 FastAPI 高并发场景下影响所有接口响应。

**修复方向**：用 `asyncio.get_event_loop().run_in_executor(None, tool.func, **arguments)` 包装同步工具调用，或将高频工具函数改为 async。

---

### [ARCH-03] 同步/异步边界处理脆弱

**文件**：`src/agents/base_analyst_agent.py:221-242`, `src/agents/react_agent.py:908-936`

**问题**：`BaseAnalystAgent.run()` 用 `ThreadPoolExecutor` + `asyncio.run()` 兼容已有事件循环；`execute_sync()` 依赖 `nest_asyncio`。这套方案在 FastAPI 环境（本身就是 asyncio）下行为不稳定，且 `nest_asyncio` 会影响全局事件循环语义。

**修复方向**：明确约定 Agent 只暴露 async 接口，调用方统一用 `await`，删除同步包装器。`run()` 方法可以保留但内部用 `asyncio.create_task` 提交。

---

### [ARCH-04] 风控可靠性依赖 LLM 识图

**文件**：`src/agents/trading_agent/risk_validator.py:70-83`, `src/agents/trading_agent/trading_agent.py:750`

**问题**：止损/仓位/现金三项核心风控检查依赖 `position_data`，而该数据的来源链路是：
```
手机截图 → LLM 识别图像 → 解析成结构化数字 → 风控计算
```
任何一步出偏差（识别错误、格式不对、LLM 幻觉），风控就形同虚设，存在真实资金损失风险。当前 `position_data` 为 `None` 时，止损/仓位/现金三项检查全部跳过（直接返回 `passed: True`）。

**修复方向**：
1. `position_data` 为 `None` 时应默认**拒绝** BUY 决策，而不是跳过检查
2. 长期：通过券商 API（或读取本地持仓缓存）获取持仓数据，不依赖截图解析

---

### [ARCH-05] 两套唤醒调度机制并存，且未集成到主服务

**文件**：`src/agents/trading_agent/scheduler.py`, `src/agents/trading_agent/task_checker.py`

**问题**：
- `scheduler.py`：依赖 APScheduler，条件导入（`try/except ImportError`），有调度器时用它，没有时降级
- `task_checker.py`：手动轮询，需要独立进程运行，未集成到 `services/api/app.py` 的 startup 事件

两套机制逻辑独立，`task_checker.py` 需要手动启动，极易被遗漏导致唤醒任务永远不执行。

**修复方向**：统一选择一种方案。推荐将 `task_checker` 的轮询逻辑作为 `asyncio.create_task` 集成到 API 服务 startup，或将 APScheduler 设为必须依赖并统一初始化入口。

---

## P2 · 技术债

### [ARCH-06] 交易数据库路径硬编码，未走配置

**文件**：`src/agents/trading_agent/trading_agent.py:269`, `src/agents/trading_agent/scheduler.py:35`, `src/agents/trading_agent/task_checker.py:24`

**问题**：`data/trading_logs.sqlite` 在多处硬编码，没有读取 `config.yaml`。主数据库（`config.database.path: data/speculator.db`）和交易数据库是两个独立 SQLite，跨库聚合查询不便。

**修复方向**：在 `config.yaml` 增加 `trading.db_path`，统一从配置读取。长期可考虑合并到主数据库（不同 schema 前缀）。

---

### [ARCH-07] db_manager.py 错误处理用 print 而非 logger

**文件**：`src/agents/trading_agent/database/db_manager.py`（全文件）

**问题**：所有 `except` 块用 `print(f"xxx失败：{e}")` 输出，不走日志系统，生产环境中错误无法被日志轮转、告警系统捕获。

**修复方向**：替换为 `logger.error()`，与项目其他模块保持一致。

---

### [ARCH-08] BaseTool 工具声明格式脆弱

**文件**：`src/agents/base_tool.py` + 所有 `tools = [(...)]` 声明

**问题**：工具用五元组声明 `(name, desc, method_name, param_desc, return_desc)`，纯位置依赖，没有类型约束，字段顺序错误时只能在运行时发现。

**修复方向**：改用 dataclass 或 TypedDict 声明每个工具条目，增加静态类型检查支持。

---

### [ARCH-09] system_prompt 重复追加工具列表

**文件**：`src/agents/react_agent.py:509`, `src/agents/trading_agent/trading_agent.py:427`

**问题**：`_build_tools_info()` 在每次初始化时将工具列表文本追加到 system_prompt。工具越多，system prompt 越长，且信息与 function calling schema 重复（LLM 已通过 tools 参数知晓工具定义）。

**修复方向**：删除 `_build_tools_info()` 的追加逻辑，依赖 function calling 的标准 tools 字段即可。

---

## 已知但可接受的设计决策

- **两个 SQLite 文件**（speculator.db + trading_logs.sqlite）：目前数据量小，分离可接受，但需统一配置管理（见 ARCH-06）
- **qwen3.6-flash 单模型**：情绪分析和 Agent 决策用同一模型，成本低，可接受，但 Agent 决策 max_tokens=8000 与情绪分析 max_tokens=500 差异较大，需注意账单
- **SQLite 而非 PostgreSQL**：单机部署合理，后续如需多进程写入需注意 WAL 模式
