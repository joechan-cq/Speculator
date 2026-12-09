# Speculator

基于 AI 的 A 股量化交易平台，整合新闻情绪分析、K 线预测、Agent 决策与 Android 设备自动化交易。

> [!IMPORTANT]
> **关于这个项目**
>
> - 🙋 **我不是专业的金融人士**，没有金融从业背景，项目里的策略、指标和结论都来自 AI。
> - 🤖 **本项目是 Vibe Coding 的产物**，绝大部分代码由 AI 辅助生成，未经过专业的代码审计与金融验证。
> - 🎯 **本项目纯粹出于个人兴趣**，不以盈利为目的，不提供任何形式的投资服务。

## 免责声明

本项目仅供学习研究，不构成任何投资建议。自动化交易存在资金损失风险。回测结果不代表未来收益。请遵守 AKShare、Tushare 等数据源的使用条款。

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

数据范围 **20230807 → 20261125**（800 交易日 ≈ 40 个月），覆盖 2023Q3 熊市尾段、2024Q2 底、2025 牛市、2026 高位震荡。kline 走后复权（hfq）。

### 回测口径（无前瞻偏差）

- **信号基于 D-1**：决策日 D（即生产的"今天"）的所有信号、veto、估值、资金流、板块、大宗数据都取自 **D-1 收盘后的快照**。生产在每日 10:45 扫股，此时 D 日尚未成形，只能用 D-1 之前的数据，回测与之对齐。
- **买入价 = D 日 open**：10:45 扫中后挂单，最接近的可执行价是开盘价。
- **卖出价 = D+N 日 open**：T+N 死持，次日开盘卖出。
- **前瞻收益 r_N = (D+N open − D open) / D open × 100%**。
- **股息率口径**：`dv_ttm`（滚动 12 个月股息率）+ 5% 门槛。

### 策略体系（五档优先级 + 兜底）

主策略 `strategy_scan` 按**五档优先级**填充 **每日最多 3 只** 仓位名额（同股多档归属时保留高优先级）。候选池分两个独立通道：**主池**（#1/#4/#5 用）~85 只 + **深跌池**（#2/#3 用）~50 只。

| 优先级 | 策略 | 口径 | 排序 | 持仓窗口 | 候选池 |
|---|---|---|---|---|---|
| **#1** | 短持深度 | s_val≥1 & s_div≥1 & s_rsi≥1 + rsi14<26 + pb_pct≤60 + **s_block≠1** | rsi14 升序 | T+3-T+5 阶梯 | 主池 |
| **#2** | 深超卖+累跌 | RSI≤25 + 20日累跌≤-20% + PE分位≤30 + 阴线放量 + **s_block≠1** | 累跌深度升序 | **T+2 死持** | **深跌池** |
| **#3** | 深超卖+主力 | RSI≤25 + 20日累跌≤-15% + PE分位≤30 + 主力5日净流入>0 + **s_block≠1** | 主力5日净流入降序 | **T+1 死持** | **深跌池** |
| **#4** | 短持标准 | s_val≥1 & s_div≥1 & s_rsi≥1 + 26≤rsi14<30 + pb_pct≤60 + **s_block≠1** | **PE 分位升序** | T+3-T+5 阶梯 | 主池 |
| **#5** | 中持深值 | s_div≥1 + pe_pct<10 + 26≤rsi14<35（不要求 PB，**不剔 s_block**）| **PE 分位升序** | **T+5-T+10 阶梯** | 主池 |

**主池 (85 只)**：中证红利 40 + 红利低波 10 + 回购 20 + 连跌 10 + 齐跌 10（覆盖"高股息+价值+温和超卖"）
**深跌池 (50 只)**：lxxd+ljqd 合并按 20 日累跌幅排序 top 50（独立通道，和主池重叠低）

主策略五档均空时走兜底：**7.4 避险（农行/建行/工行/长电 4 只）** → **7.3 抄底 B（连跌熊市禁用）** → WAKEUP。

---

### 全时段表现（open→open，D-1 信号基）

| 策略 | n | T+3 WR / AVG | T+5 WR / AVG | T+10 WR / AVG | T+10 PL |
|---|---|---|---|---|---|
| **#1 短持深度** | 402 | 54.2% / +1.08% | 59.0% / +1.75% | **62.9%** / **+4.93%** | **3.04** 🏆 |
| **#4 短持标准** | 435 | 52.9% / +0.42% | 54.9% / +1.10% | **61.3%** / +3.05% | 1.81 |
| **#5 中持深值** | 1479 | 52.7% / +0.32% | 54.3% / +0.84% | 56.3% / +2.31% | 1.80 |
| 抄底 B（兜底）| 1799 | 54.0% / +0.91% | 58.5% / +1.62% | 59.7% / +2.69% | 1.39 |
| 避险（T+20，4 只合计）| 3196 | — | — | **64.2%** / +2.02% | **1.57** |

### 2 周滑动窗口稳定性（**WR>50% 窗口占比**）

| 策略 | T+3 | T+5 | T+10 |
|---|---|---|---|
| **#1 短持深度** | 55.6% | 55.6% | 55.6% |
| **#4 短持标准** | 53.2% | 57.4% | **61.7%** |
| **#5 中持深值** | **62.6%** | 58.2% | 55.6% |
| 抄底 B | 48.4% | 54.7% | 51.6% |
| 避险 4 只合计（T+20）| — | — | **65.2%** |

> **#2 深超卖+累跌 / #3 深超卖+主力** 为生产 5 档策略，暂未纳入 `rolling_report` 口径（候选池来自独立深跌池，命中规模小于其他档），生产端仍启用，持仓窗口沿用 T+2 / T+1 死持。

### 关键洞察

- **#1 短持深度是长窗收益王**：T+10 WR **62.9%** / AVG **+4.93%** / PL **3.04**（全时段第一）
- **#4 短持标准**：T+10 WR 61.3% / AVG +3.05% / PL 1.81，T+10 滑窗稳定性 **61.7%**（最稳）
- **#5 中持深值**：日均 1.89（全集最高），T+3 滑窗稳定性 **62.6%** 填补"每日有命中"
- **s_block（大宗交易活跃）在 #1/#2/#3/#4 作为反指过滤**；#5 中持深值不剔（温和超卖+大宗=机构吸筹）
- **避险白名单（农行/建行/工行/长电 4 只）**：T+20 WR **64.2%** / AVG +2.02% / PL 1.57
- **熊市禁抄底**：rise_ratio_5d < 30% 或沪指 5 日跌 > 3% 时，7.3 抄底禁用
- **A 股结构性限制**：普涨日次日基线 WR 45.6%（均值回归），追涨型技术信号 WR 均低于基线；当前 5 档全为"反转/价值"系，无"追涨"系

### 日均命中

| 策略 | 日均 |
|---|---|
| #1 短持深度 | 0.51 |
| #4 短持标准 | 0.55 |
| #5 中持深值 | 1.89（全集）|
| 抄底 B（兜底）| 2.35 |
| 避险 4 只（兜底）| 触发日约 9%（rise_ratio<20% 或沪指 5 日累跌>3%）|

---

## 怎么复跑回测

### 1. 准备数据仓（首次）

```bash
# 元数据：股票列表 + 交易日历
python -m src.backtest.data_warehouse.cli phase1

# K 线 + 资金流（最慢，~2.5 小时，3195 只主板股）
python -m src.backtest.data_warehouse.cli phase2

# 龙虎榜 + 大宗 + 估值 + 板块资金流合成 + 行业映射
python -m src.backtest.data_warehouse.cli phase3
```

### 2. 扩窗口（前推 X 个月历史）

改 `src/backtest/data_warehouse/config.py`：
- `BACKTEST_START_DATE` → 新回测起点
- `FETCH_START_DATE` → 比 BACKTEST_START 早约 2 个月（给 MA20 / cum_pct_5d 的滑窗 buffer）
- `BLOCK_TRADE_FETCH_START` → 比 BACKTEST_START 早约 3 个月

然后重新跑 phase2 + phase3。kline **增量前推**（hfq 口径可拼接）：

```bash
python -m src.backtest.data_warehouse.cli kline  # 只补前段，不重拉
```

### 3. 跑 scorer（算每日每股的信号 + T+N 收益）

```bash
python -m src.backtest.scorer.full_window  # ~60 分钟
# 产出：backtest_data/results/scores/YYYYMMDD.parquet（每日一个）
# 已存在的日子会 skip，前推时只跑新加的日子
```

### 4. 生成报告

```bash
python -m src.backtest.report.rolling_report
# 产出:
# - backtest_data/results/report/rolling_report.md  （四策略全时段 + 2 周滑窗汇总）
# - backtest_data/results/report/hits_*.csv         （每策略命中明细）
```

### 回测口径说明

- **无前瞻偏差**：信号日 D 的所有信号/veto/估值/资金流/板块/大宗数据都取自 **D-1 收盘后**（生产 10:45 扫股与之对齐）
- **撮合口径**：买入 = D 日 **open**，卖出 = D+N 日 **open**；`r_N = (D+N open − D open) / D open × 100%`
- **全时段统计**：按每条命中 (symbol, signal_date) 算 T+N 收益，open→open 死持（不含止盈止损动态退出）
- **2 周滑动窗口**：窗口 = 10 交易日，步长 5 日（半重叠）；每窗口算 WR/AVG/PL，看跨窗口稳定性
- **短持 / 中持 / 抄底**：从 `scores/*.parquet` 筛，收益用 `r_3d / r_5d / r_10d` 字段
- **避险**：独立逻辑，模拟白名单股每日 T 日 open 买入、T+20 open 卖出 OR 期间 low ≤ -8% 止损
- **复权**：kline 走后复权（hfq），因为前复权（qfq）的 close 随拉取终点动态调整，无法增量；hfq 和 qfq 的涨跌幅/振幅/MA 比值完全一致，对策略结论无影响

**注意**：`backtest_data/` 目录被 `.gitignore`，不随代码分发。首次运行必须自己跑 phase1-3 建仓。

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
