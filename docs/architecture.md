# 系统架构

## 整体结构

```
Speculator/
├── src/                    # 核心业务模块
│   ├── market_data/        # 市场数据
│   ├── collector/          # 新闻采集
│   ├── sentiment/          # 情绪分析
│   ├── predictor/          # K 线预测
│   ├── agents/             # AI 智能体
│   ├── executor/           # 执行层（Android 控制）
│   ├── monitor/            # 系统监控 & 日志
│   ├── storage/            # 数据持久化
│   └── tasks/              # Celery 后台任务
├── services/               # FastAPI 服务层
│   ├── api/                # REST API + WebSocket
│   └── services/           # 业务逻辑层
├── frontend/               # Vue 3 前端
├── config/                 # 配置文件
├── Kronos/                 # K 线预测模型（git submodule）
└── data/                   # 数据库 & 缓存
    ├── speculator.db       # 主数据库（SQLite）
    └── trading_agent.sqlite # 交易决策数据库（SQLite）
```

---

## 技术栈

### 后端
| 组件 | 技术 | 用途 |
|------|------|------|
| Web 框架 | FastAPI 0.109 | REST API + WebSocket |
| 任务队列 | Celery 5.3 | 后台异步任务 |
| 消息代理 | Redis 6.0+ | Celery broker + 结果后端 |
| ORM | SQLAlchemy 2.0 | 数据库操作 |
| 数据库 | SQLite | 持久化存储 |
| 调度 | croniter + APScheduler | 定时任务 |

### 前端
| 组件 | 技术 | 用途 |
|------|------|------|
| 框架 | Vue 3 | 单页应用 |
| 构建 | Vite 5 | 开发服务器 & 打包 |
| 样式 | Tailwind CSS v4 | 工具类样式 |
| 组件库 | Radix Vue | 无样式 UI 原语 |
| 路由 | Vue Router 4 | 客户端路由 |
| 状态 | Pinia | 全局状态管理 |
| 图表 | ECharts | K 线图表 |

### AI / 数据
| 组件 | 技术 | 用途 |
|------|------|------|
| LLM | OpenAI-compatible API | Agent 决策 & 情绪分析 |
| K 线预测 | Kronos（PyTorch） | 价格趋势预测 |
| 市场数据 | AKShare | 中国股市数据 |
| Android | ADB + Scrcpy | 设备控制 |
| MCP | Model Context Protocol | 工具扩展（如网页搜索） |

---

## 核心模块说明

### market_data — 市场数据
统一的市场数据访问层，封装 AKShare，对外提供类型安全的接口。

支持数据类型：
- 实时行情 & K 线（分钟/日/周/月）
- 财务报表（资产负债表、利润表、现金流）
- 估值指标（PE、PB、PEG）
- 行业对比数据
- 资金流向

内置分级缓存（内存 + 磁盘），按数据类型设置不同 TTL，实时行情 60s，财报数据 7 天。

---

### collector — 新闻采集
定时采集个股/板块/市场三类新闻。

核心组件：
- `collector.py` — 采集逻辑，对接 AKShare 新闻接口
- `collect_task_config_service.py` — 任务配置 CRUD
- `collect_task_scheduler.py` — Celery 定时任务调度
- `storage.py` — 新闻入库（去重、批量写入）

任务配置存储在主数据库，支持通过前端管理界面增删改查。

---

### sentiment — 情绪分析
对新闻文本调用 LLM 进行情绪标注。

输出字段：
- `sentiment_label`：正面 / 中性 / 负面
- `sentiment_score`：-1.0 ～ +1.0
- `importance_score`：0.0 ～ 1.0（新闻重要性）
- `keywords`：关键词列表

采用 Adapter 模式支持不同 LLM 提供商（SiliconFlow、OpenAI、Anthropic）。情绪分析作为 Celery 异步任务运行，采集完成后自动触发。

---

### predictor — K 线预测
基于 Kronos 时序模型，输入历史 K 线数据，输出未来价格预测。

配置参数：
- `model_name`：`NeoQuasar/Kronos-small`（默认）/ `Kronos-small` / `Kronos-base`
- `max_context`：2048（最大历史输入长度）
- `default_pred_len`：30（默认预测天数）

Kronos 为 git submodule，需单独克隆（见 QUICKSTART.md）。

---

### agents — AI 智能体

详细文档见 [agents.md](agents.md)。

---

### executor/mobile_control — Android 控制
通过 Scrcpy 协议控制 Android 设备，供 Trading Agent 使用。

能力：
- 截图（返回 PIL Image）
- 触摸操作（点击、滑动）
- 文字输入

两层 API：
- `ScrcpyClient` — 底层协议实现
- `DeviceController` — 高层封装，供 Agent 工具调用

---

### tasks — 后台任务

Celery 任务定义：

| 任务 | 说明 | 触发方式 |
|------|------|------|
| `collector_task` | 执行新闻采集 | 定时 / 手动 |
| `sentiment_task` | 对新闻做情绪分析 | 采集完成后自动触发 |
| `daily_report_task` | 生成市场日报 | 定时 / 手动 |

所有任务支持 `task_acks_late=True`，保证任务在 worker 异常退出后重新排队。

---

## 数据流

```
AKShare / 新闻 API
        ↓
    collector  ─────────────→  speculator.db（新闻表）
        ↓                              ↓
  sentiment_task               sentiment_task
        ↓                              ↓
  LLM 情绪分析  ────────────→  更新情绪字段

    market_data
        ↓
    Agent 工具层
        ↓
  TradingAgent ←── Android 截图
        ↓
  风控校验（risk_validator）
        ↓
  AndroidControlTool → ADB → 手机操作
        ↓
  trading_agent.sqlite（决策记录）
```

---

## 服务端口

| 服务 | 端口 | 配置项 |
|------|------|------|
| 前端开发服务器 | 3088 | `ports.frontend` |
| FastAPI | 8188 | `ports.api` |
| Redis | 6379 | `ports.redis` |
| Celery Flower（可选） | 5556 | `ports.flower` |

---

## 已知技术限制

### 工具函数阻塞事件循环
Agent 工具调用（AKShare 网络请求、数据库操作）以同步方式运行，会阻塞 FastAPI 的 asyncio 事件循环。在高并发场景下影响接口响应。改进方向：使用 `run_in_executor` 包装同步工具。

### 风控依赖 LLM 图像识别
Trading Agent 的止损/仓位/现金检查依赖截图 → LLM 解析 → 结构化数字的链路。当 `position_data` 为 `None` 时，风控检查直接跳过（而非拒绝），存在资金损失风险。正式使用前应通过券商 API 获取持仓数据作为替代。

### 两套唤醒调度机制
`scheduler.py`（APScheduler）和 `task_checker.py`（手动轮询）并存，`task_checker` 需手动启动，有被遗漏的风险。

### 交易数据库路径硬编码
`data/trading_agent.sqlite` 路径在多处硬编码，未读取 `config.yaml`。
