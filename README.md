# Speculator

基于 AI 的 A 股量化交易平台，整合新闻情绪分析、K 线预测、Agent 决策与 Android 设备自动化交易。

## 快速开始

```bash
# 安装 Python 依赖
pip install -r requirements.txt

# 安装前端依赖
cd frontend && npm install && cd ..

# 启动所有服务（需要 Redis 已运行）
./scripts/start-all.sh      # macOS/Linux
./scripts/win-start-all.ps1 # Windows
```

访问地址：
- **前端管理界面**：http://localhost:3088
- **API 文档**：http://localhost:8188/docs

详细安装步骤见 [QUICKSTART.md](QUICKSTART.md)

---

## 功能模块

| 模块 | 说明 |
|------|------|
| 新闻采集 | 定时采集个股/板块/市场新闻，支持任务配置管理 |
| 情绪分析 | 调用 LLM 对新闻打情绪标签（正面/中性/负面）和评分 |
| 市场数据 | 统一封装 AKShare，支持 K 线/财报/行业/资金流等数据 |
| 行情数据仓 | 本地 parquet 分层存储 kline/valuation/block_trade，盘后 Celery Beat 自动落地 |
| K 线预测 | 基于 Kronos 时序模型预测未来价格走势 |
| AI 智能体 | ReAct 框架，支持日报生成、个股分析、自动交易三种 Agent |
| 自动交易 | 通过 ADB 控制 Android 设备实现可视化交易操作 |
| 系统监控 | 实时监控服务状态、任务队列、CPU/内存/磁盘 |
| 定时任务 | Celery Beat 调度盘后行情更新，前端可配置时间/开关（热重启 Beat 生效）|
| Web 管理 | Vue 3 前端，管理所有模块的启停、配置与数据查看 |

---

## 交易策略

详见 [`src/agents/trading_agent/skills/a_share_strategy.md`](src/agents/trading_agent/skills/a_share_strategy.md)

---

## 回测结果

数据范围 **20240805 → 20261023**（536 交易日 ≈ 27 个月），覆盖 2024Q3 底到 2026Q3 高位震荡。

### 当前策略表现（close→close 死持口径）

#### 钻石（n=444）

| 窗口 | 胜率 | 平均收益 | 盈亏比 |
|---|---|---|---|
| T+5 | 50.7% | +1.27% | 1.59 |
| **T+10** | **56.8%** | **+2.99%** | **1.66** |

#### 短持 RSI<26 + PB≤60 护栏（n=673）

| 窗口 | 胜率 | 平均收益 | 盈亏比 |
|---|---|---|---|
| T+3 | 59.1% | +0.79% | 1.40 |
| **T+5** | **61.5%** | **+1.38%** | **1.57** |
| **G 阶梯退出**（甜区 1-5% 持 T+5）| 56.2% | +1.11% | **1.87** |

#### 避险（大盘悲观兜底，白名单 3 只，T+20 + -8% 止损）

| 优先级 | 标的 | n | 胜率 | 平均收益 | 盈亏比 |
|---|---|---|---|---|---|
| **#1** | 603993 洛阳钼业 | 78 | 56.4% | **+4.30%** | **1.82** |
| #2 | 601899 紫金矿业 | 91 | 52.7% | +2.99% | 1.72 |
| #3 | 000975 银泰黄金 | 76 | 48.7% | +2.59% | 1.76 |

#### 抄底 B（cum20d<-15 + 大阳线 + PE<30，T-1 判定，剔 2025Q2）

| 窗口 | n | 胜率 | 平均收益 | 盈亏比 |
|---|---|---|---|---|
| T+5 | 914 | 55.9% | +1.42% | 1.48 |
| **T+10** | **914** | **60.7%** | **+2.69%** | **1.63** |

> 2025Q2（4-6 月）V 型反弹是一次性单边事件，WR 99% 严重污染全样本。剔除后 T+10 仍稳定正收益，证明策略有普适性。全样本 T+10 WR 74%、收益 +4.1% —— 遇到类似市场环境时实战收益会显著高于剔后值。

### 实战预估
- 月均 ~41 笔，日均 ~2 笔
- 钻石触发：~30% 的日子（日均 0.86 只）
- 短持触发：~47% 的日子（日均 1.22 只）
- 避险触发：大盘悲观时（rise_ratio<20% 或沪指 5 日累跌>3%）
- 抄底触发：主策略无标的时兜底（全主板扫，<5s），命中率 ~5-10% 交易日

---

## 文档目录

- [系统架构](docs/architecture.md) — 模块结构、技术栈、数据流
- [AI 智能体](docs/agents.md) — Agent 框架、工具列表、交易 Agent 详解
- [API 参考](docs/api.md) — REST 接口与 WebSocket 事件
- [开发指南](docs/development.md) — 前后端开发环境配置
- [配置参考](config/README.md) — config.yaml 所有配置项说明
- [A 股策略](src/agents/trading_agent/skills/a_share_strategy.md) — 完整交易策略文档

---

## 技术栈

**后端**：Python 3.11 · FastAPI · Celery · Redis · SQLAlchemy · SQLite · ruamel.yaml

**前端**：Vue 3 · Vite · Tailwind CSS v4 · Radix Vue

**AI/ML**：OpenAI-compatible LLM API · Kronos 时序模型 · AKShare

**数据**：AKShare · Tushare（历史资金流）· 东财 `stock_value_em`（估值）

---

## 免责声明

本项目仅供学习研究，不构成任何投资建议。自动化交易存在资金损失风险，请在模拟盘充分测试后使用。回测结果不代表未来收益。请遵守 AKShare、Tushare 等数据源的使用条款。
